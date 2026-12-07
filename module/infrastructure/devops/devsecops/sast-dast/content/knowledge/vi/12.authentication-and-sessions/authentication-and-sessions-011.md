# Kiểm soát đăng xuất, khóa tài khoản và giới hạn số lần đăng nhập

## 1. Vì sao ba cơ chế này phải được thiết kế cùng nhau?

Đăng nhập không kết thúc khi người dùng nhập đúng mật khẩu. Một ứng dụng web còn phải quyết định **bao nhiêu lần có thể thử xác thực**, **khi nào tài khoản hoặc yêu cầu cần bị hạn chế** và **làm thế nào vô hiệu hóa quyền truy cập sau khi người dùng đăng xuất**. Nếu chỉ bảo vệ mật khẩu nhưng không thu hồi phiên cũ, kẻ có bản sao session ID vẫn có thể truy cập. Nếu khóa tài khoản vĩnh viễn sau vài lần nhập sai, người khác có thể cố ý gây từ chối dịch vụ (DoS) cho chủ tài khoản. Nếu chỉ giới hạn theo IP, kẻ tấn công phân tán có thể tránh cơ chế giới hạn; ngược lại, nhiều người dùng sau một NAT có thể vô tình bị ảnh hưởng.

Trong module `DEVSECOPS_SAST_DAST`, chủ đề thuộc chương **Đăng nhập và phiên**. Người học dùng kiến thức nền tảng này để chọn **SAST** (Semgrep, CodeQL hoặc rà soát mã) nhằm kiểm tra logic xác thực và cấu hình, kết hợp **DAST** (ví dụ OWASP ZAP) cùng API/integration test để kiểm chứng hành vi thực tế, phân loại cảnh báo sai và duy trì các phép kiểm tra quan trọng trong CI/CD.

**Mục tiêu học tập:** sau bài này, bạn có thể:

1. Phân biệt vô hiệu hóa cookie ở trình duyệt và **thu hồi phiên/token phía máy chủ**.
2. Mô tả vòng đời đăng nhập–đăng xuất, khóa tạm thời, mở khóa và khôi phục quyền truy cập.
3. Phân biệt **account lockout**, **rate limiting**, **backoff**, **chống credential stuffing** và **MFA**.
4. Thiết kế bộ đếm lần đăng nhập sai không dễ gây khóa tài khoản hàng loạt hoặc bị vượt qua bằng nhiều nút ứng dụng.
5. Kiểm thử tính đúng đắn của session revocation, timeout, lỗi cạnh tranh và giới hạn đăng nhập trong môi trường được phép.
6. Giải thích SAST/DAST có thể phát hiện gì, không thể kết luận gì và cách đưa chúng vào CI/CD.

## 2. Mô hình đe dọa: bảo vệ khỏi điều gì?

| Mối đe dọa | Mục tiêu của đối phương | Biểu hiện có thể thấy | Kiểm soát cần cân nhắc |
| --- | --- | --- | --- |
| **Brute-force password guessing** | Thử nhiều mật khẩu cho một tài khoản | Nhiều lần đăng nhập thất bại | Throttling theo tài khoản, IP/nguồn, cảnh báo, MFA |
| **Credential stuffing** | Dùng danh sách cặp tài khoản–mật khẩu đã rò rỉ từ nơi khác | Nhiều tài khoản được thử với thông tin có sẵn | Giới hạn phân tán, kiểm soát rủi ro, MFA/passkey, giám sát |
| **Password spraying** | Thử ít mật khẩu phổ biến trên nhiều tài khoản | Số lần sai trên mỗi tài khoản thấp, tổng yêu cầu cao | Thống kê theo IP/mạng/thiết bị và dịch vụ, phát hiện bất thường |
| **Account enumeration** | Xác định tên đăng nhập có tồn tại không | Khác biệt thông báo, status, độ trễ, khóa tài khoản | Phản hồi không tiết lộ trạng thái nhạy cảm, kiểm soát timing/rate |
| **Session hijacking** | Sử dụng session/token đã bị lấy cắp | ID phiên còn hiệu lực sau khi nạn nhân logout | Thu hồi phía máy chủ, HTTPS, cookie an toàn, hạn phiên, giám sát |
| **Logout CSRF hoặc forced logout** | Khiến trình duyệt người khác đăng xuất ngoài ý muốn | Endpoint đăng xuất bị gọi bởi yêu cầu không mong đợi | Bảo vệ thao tác thay đổi trạng thái, CSRF token khi phù hợp |
| **Account lockout DoS** | Cố ý khóa tài khoản người khác | Chủ tài khoản không thể đăng nhập dù đúng mật khẩu | Khóa tạm thời có giới hạn, điều tiết nhiều lớp, đường khôi phục an toàn |
| **Replay của token đã thu hồi** | Tái sử dụng thông tin xác thực cũ | Request bằng token/phiên cũ vẫn được chấp nhận | Session store, revocation, refresh-token rotation, kiểm tra hạn |

**Phạm vi:** các nguyên tắc áp dụng cho ứng dụng web, API và hệ thống xác thực nội bộ. Việc chọn ngưỡng đếm, thời gian khóa hoặc phương pháp thu hồi phụ thuộc dữ liệu, quy mô, khả năng phục hồi và chính sách tổ chức; các con số trong bài chỉ là **ví dụ thực hành**, không phải chuẩn bắt buộc.

## 3. Phân biệt ba cơ chế cốt lõi

| Cơ chế | Đối tượng bị tác động | Khi nào áp dụng? | Có giải quyết được gì? | Không thay thế cho gì? |
| --- | --- | --- | --- | --- |
| **Logout / session revocation** | Một phiên, nhiều phiên hoặc họ token cụ thể | Người dùng đăng xuất, đổi mật khẩu, thiết bị bị mất, sự cố | Vô hiệu hóa quyền truy cập đã cấp | Không ngăn việc thử mật khẩu mới |
| **Account lockout** | Khả năng xác thực của một tài khoản trong một giai đoạn | Sai nhiều lần, rủi ro cao, quản trị vô hiệu hóa | Giảm cơ hội tiếp tục thử hoặc buộc xác minh bổ sung | Không tự chấm dứt các phiên cũ trừ khi chính sách thu hồi riêng thực hiện |
| **Login rate limiting / throttling** | Lưu lượng hoặc số lần thử theo khóa/nhóm | Trước và trong quá trình xác thực | Giới hạn tốc độ và chi phí thử thông tin đăng nhập | Không chứng minh thông tin xác thực là đúng và không thu hồi session |

**Điểm dễ nhầm:** khóa tài khoản vì nhập sai mật khẩu không nhất thiết là hành động khóa **mọi phiên đang hoạt động**. Trong nhiều thiết kế, việc hạn chế lần thử xác thực và việc thu hồi phiên hiện hữu được quản lý bằng các chính sách khác nhau. Khi nghi ngờ tài khoản bị chiếm, hệ thống có thể cần cả hai, nhưng không được suy diễn chỉ từ cờ `locked` trong cơ sở dữ liệu.

## 4. Vòng đời xác thực và trạng thái tài khoản

### 4.1. Hai state machine khác nhau

**Trạng thái tài khoản** thường mô tả:

- `ACTIVE`: được phép xác thực nếu cung cấp thông tin đúng và đáp ứng chính sách.
- `TEMPORARILY_LOCKED`: tạm không cho thử/hoàn thành đăng nhập trong khoảng thời gian hoặc cần xác minh bổ sung.
- `DISABLED`: bị vô hiệu hóa theo quyết định quản trị/chính sách; không tự mở sau vài phút.
- `PENDING_VERIFICATION`: chưa hoàn tất xác minh email, MFA enrollment hoặc quy trình bắt buộc.

**Trạng thái phiên/token** có thể độc lập:

- `ISSUED`: được cấp sau khi xác thực thành công.
- `ACTIVE`: chưa hết hạn, chưa bị thu hồi và được máy chủ chấp nhận.
- `EXPIRED`: quá thời hạn idle hoặc absolute, hoặc token `exp` đã qua.
- `REVOKED`: đã bị vô hiệu hóa do logout, đổi mật khẩu, phản ứng sự cố hoặc quyết định khác.

```mermaid
flowchart LR
    A["Đăng nhập / kiểm soát giới hạn"] --> B{"Thông tin xác thực hợp lệ<br/>và tài khoản được phép?"}
    B -->|"Không"| C["Ghi nhận thất bại an toàn<br/>throttling / tạm khóa khi cần"]
    B -->|"Có"| D["Tạo session/token mới"]
    D --> E["Mỗi request: kiểm tra hiệu lực<br/>và ủy quyền"]
    E --> F{"Logout / hết hạn / bị thu hồi?"}
    F -->|"Không"| E
    F -->|"Có"| G["Không chấp nhận<br/>session/token cũ"]
    C --> A
```

Một tài khoản có thể bị tạm khóa để chống thử mật khẩu trong khi các phiên hợp lệ trước đó vẫn còn hoạt động, **nếu chính sách cho phép**. Nếu tổ chức yêu cầu “đóng băng” toàn bộ quyền truy cập khi phát hiện sự cố, phải bổ sung cơ chế thu hồi phiên/tokens và kiểm tra quyền trên mọi request; không chỉ sửa bảng tài khoản.

### 4.2. Invariant bảo mật nên diễn đạt rõ

**Invariant** là một điều kiện hệ thống phải giữ đúng:

1. Sau khi một phiên bị thu hồi, mọi request xác thực bằng phiên đó đều bị từ chối sau khi cơ chế thu hồi có hiệu lực theo thiết kế.
2. Session ID cũ không được nâng quyền nhờ người dùng đăng nhập lại; cần xoay hoặc tạo mới phiên khi chuyển trạng thái xác thực.
3. Các lần đăng nhập thất bại không được cho phép tăng vô hạn tốc độ thử trên một tài khoản hoặc một nguồn.
4. Người không sở hữu tài khoản không thể dễ dàng khóa vĩnh viễn tài khoản đó chỉ bằng cách gửi yêu cầu thất bại.
5. Hành động mở khóa, đặt lại mật khẩu hoặc thay đổi MFA không được bỏ qua kiểm tra danh tính và chính sách.
6. Kết quả kiểm thử phải phân biệt **login bị từ chối vì sai thông tin**, **bị throttle**, **tài khoản bị vô hiệu hóa**, **phiên đã hết hạn** và **quyền đối tượng không hợp lệ**, dù response công khai có thể cố ý giống nhau để tránh lộ thông tin.

## 5. Kiểm soát đăng xuất: xóa cookie không đủ

### 5.1. Session phía máy chủ

Với mô hình session ID trong cookie:

```http
POST /logout HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=<opaque-test-session-id>
X-CSRF-Token: <valid-test-csrf-token>
```

Khi request hợp lệ, máy chủ nên làm rõ các bước:

1. Xác định phiên hiện tại từ kênh xác thực được framework quản lý.
2. **Vô hiệu hóa phiên trong session store** hoặc cơ chế tương đương, bao gồm phiên được lưu trên cụm máy chủ.
3. Xóa thông tin xác thực trong security context cho request hiện tại theo cơ chế framework.
4. Trả cookie hết hạn hoặc xóa cookie theo tên, `Path` và `Domain` phù hợp để trình duyệt không tiếp tục gửi.
5. Trả phản hồi rõ ràng, không đưa session ID vào log hoặc báo cáo.
6. Ở request tiếp theo, **từ chối ID cũ**, dù người thử nghiệm tự gắn lại giá trị cookie đã sao chép trước logout.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant W as Web/API
    participant S as Session Store
    B->>W: POST /logout + cookie + CSRF (nếu áp dụng)
    W->>S: Thu hồi/invalidate phiên
    S-->>W: Xác nhận
    W-->>B: Xóa cookie đúng phạm vi
    B->>W: GET /api/me dùng ID cũ (test)
    W->>S: Kiểm tra ID
    S-->>W: Không còn hiệu lực
    W-->>B: 401 hoặc chuyển tới login
```

**Lỗi điển hình:** ứng dụng chỉ trả `Set-Cookie: JSESSIONID=; Max-Age=0` nhưng không xóa phiên trong kho. Một bản sao ID cũ vẫn có thể được dùng lại để truy cập. Đây là lỗi **revocation**, không phải chỉ thiếu thuộc tính cookie.

### 5.2. Spring Security: sử dụng logout handler do framework quản lý

Với ứng dụng Spring Security Servlet dùng session (ví dụ Spring Boot với `SecurityFilterChain`), cấu hình minh họa:

```java
@Configuration
@EnableWebSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            // Giữ CSRF khi dùng cookie phiên với form đăng nhập.
            .csrf(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
                .logoutSuccessUrl("/login?logout")
            );

        return http.build();
    }
}
```

Đây là **ví dụ cấu hình**, không phải bản sao chép không đổi cho mọi dự án. Cần các import và phiên bản Spring Security phù hợp. Tên cookie thật có thể là `JSESSIONID` hoặc `SESSION` nếu dùng Spring Session; đặt `deleteCookies` theo cách quản lý session/cookie thực tế. Nếu cookie có phạm vi `Path`/`Domain` khác, không thể chỉ dựa vào lệnh xóa tên cookie để bảo đảm trình duyệt xóa đúng bản. Đối với session được lưu phân tán, xác minh cấu hình kho phiên và cách invalidate trên các node.

Khi CSRF được bật, logout thay đổi trạng thái thường được thực hiện qua **POST có token hợp lệ**, không nên thiết kế một GET logout có thể bị một trang ngoài ý muốn kích hoạt. Nếu chọn cấu hình stateless API, chiến lược xác thực và CSRF khác: cần xác định nguồn credential có **được trình duyệt tự gửi** hay không, thay vì vô hiệu hóa CSRF tùy tiện.

### 5.3. Cookie, trình duyệt và trạng thái UI

| Biện pháp | Mục đích | Giới hạn |
| --- | --- | --- |
| Cookie `Secure` | Chỉ gửi qua kênh an toàn như HTTPS | Không tự thu hồi session |
| Cookie `HttpOnly` | Ngăn JavaScript trực tiếp đọc cookie | Không ngăn XSS gửi request bằng phiên hiện có |
| Cookie `SameSite` | Giảm một số tình huống gửi cookie cross-site | Không phải lớp chống CSRF duy nhất |
| Xóa cookie khi logout | Giúp trình duyệt ngừng gửi phiên | Không bảo vệ nếu ID đã bị sao chép và server chưa thu hồi |
| Xóa cache/client state | Giảm hiện dữ liệu cũ trên UI | Không tương đương thu hồi session/token |
| `Cache-Control: no-store` cho phản hồi nhạy cảm | Hạn chế lưu phản hồi nhạy cảm ở cache hỗ trợ | Không thay thế authorization hoặc session invalidation |

Trình duyệt có thể hiển thị nội dung trang cũ khi bấm Back hoặc khôi phục từ bộ nhớ/cache. Không được đánh đồng việc giao diện còn hiện văn bản cũ với việc **API còn chấp nhận phiên**. Cần kiểm tra request mới tới tài nguyên riêng tư, đồng thời áp dụng chính sách cache phù hợp với dữ liệu nhạy cảm.

### 5.4. Đăng xuất phiên hiện tại và đăng xuất mọi thiết bị

Đây là hai yêu cầu nghiệp vụ khác nhau:

- **Current-session logout:** chỉ thu hồi phiên của thiết bị/trình duyệt hiện tại; một phiên đăng nhập độc lập ở thiết bị B có thể vẫn tồn tại.
- **Global logout:** thu hồi tất cả session/refresh token được liên kết với người dùng hoặc với phạm vi chính sách đã định; kiểm tra cả những node trong cụm và token đã phát hành.

Đừng viết test “logout phải xóa mọi phiên” khi hợp đồng hệ thống chỉ yêu cầu current-session logout. Với hành động bảo mật như đổi mật khẩu, phát hiện truy cập đáng ngờ hoặc người dùng chọn “đăng xuất mọi thiết bị”, thường cần một chính sách thu hồi rộng hơn.

### 5.5. Bearer token, JWT và refresh token

Trong API dùng bearer token, “logout” không nhất thiết có một cookie phiên để xóa:

| Cơ chế | Thu hồi ra sao? | Giới hạn đáng lưu ý |
| --- | --- | --- |
| Opaque access token với token store/introspection | Xóa/đánh dấu thu hồi trong kho hoặc introspection | API phải kiểm tra trạng thái thu hồi đúng cách |
| JWT access token tự xác minh bằng chữ ký | Thường phụ thuộc thời hạn ngắn, denylist/phiên bản quyền/kiểm tra trạng thái nếu cần thu hồi tức thì | Chỉ xóa token phía client **không** thu hồi token đã bị sao chép |
| Refresh token | Thu hồi token/họ token, xoay vòng khi sử dụng, phát hiện tái sử dụng theo thiết kế | Access token đã phát hành có thể còn hiệu lực đến khi hết hạn nếu không có cơ chế thu hồi |
| OIDC/SSO | Tích hợp luồng logout của RP/IdP theo đặc tả và cấu hình sản phẩm | Logout ứng dụng, logout IdP và logout ở các ứng dụng khác **không mặc định là một** |

Với OAuth/OIDC, phân biệt **ID token**, **access token** và **refresh token**. Không dùng ID token để truy cập API tùy tiện; không lưu access/refresh token trong log. Khi dùng JWT, `exp` chỉ kiểm tra hạn token, không tự phản ánh việc người dùng vừa logout nếu resource server không có cơ chế thu hồi bổ sung.

### 5.6. Thời gian và lỗi cạnh tranh

Đăng xuất có thể diễn ra cùng lúc với một request trước đó đã qua bước xác thực. Cần làm rõ **ngữ nghĩa bảo đảm**: những request bắt đầu **sau khi revocation được xác nhận** phải bị từ chối; một request đã xử lý một phần trước đó có thể cần kiểm tra quyền thêm trước thao tác nhạy cảm. Với hệ thống phân tán, độ trễ đồng bộ kho phiên, cache token và các vùng triển khai có thể tạo khoảng chờ; cần có chính sách nhất quán và test phù hợp.

## 6. Khóa tài khoản: giảm thử mật khẩu nhưng không mở cửa DoS

### 6.1. Phân biệt các trạng thái hạn chế

| Trạng thái | Nguyên nhân | Điều kiện mở | Có nhất thiết thu hồi phiên cũ không? |
| --- | --- | --- | --- |
| **Temporary login lock** | Thử sai vượt ngưỡng theo chính sách | Thời hạn hết hoặc xác minh phục hồi | Theo chính sách, **không mặc định** |
| **Administrative disable** | Nhân sự/quy định bảo mật quyết định | Quản trị viên/quy trình được phê duyệt | Thường cần thu hồi nhưng phải được cài đặt rõ |
| **Suspicious activity hold** | Hệ thống nhận thấy rủi ro cao | MFA/re-authentication hoặc review | Có thể thu hồi/phân cấp theo tác động |
| **MFA challenge hold** | Sai mã/thiết bị nhiều lần | Thời gian chờ hoặc quy trình MFA riêng | Không giống hệt khóa bằng mật khẩu |
| **Password reset required** | Đổi/khôi phục tài khoản theo chính sách | Hoàn tất đặt lại và kiểm tra danh tính | Cần xem xét thu hồi các phiên trước |

Nếu mọi lần nhập sai đều có thể khóa vĩnh viễn một tài khoản, kẻ tấn công có thể gửi thử sai để làm chủ tài khoản không đăng nhập được. Thiết kế tốt thường kết hợp **throttling thích ứng, chờ tăng dần, khóa tạm thời có giới hạn**, hỗ trợ mở khóa an toàn và theo dõi dấu hiệu tấn công có chủ đích.

### 6.2. Bộ đếm sai phải phản ánh sự kiện nào?

Định nghĩa tường minh:

- Lần thử **mật khẩu sai** là một sự kiện của kiểm soát password login.
- Lỗi do mạng, timeout, máy chủ `500` hay request không đúng cấu trúc thường **không nên tự động tính như nhập sai mật khẩu**.
- Sai OTP/MFA cần bộ đếm/chính sách riêng phù hợp; không dùng bừa bộ đếm password.
- Một request bị rate limiter chặn trước xác thực không nhất thiết là một lần đoán mật khẩu mới.
- Thành công xác thực có thể reset hoặc giảm một số bộ đếm theo chính sách; nhưng hành vi này cần chống lạm dụng và không xóa lịch sử/risk signal quan trọng.

Trong hệ thống có nhiều điểm đăng nhập (`/login`, API auth, mobile, legacy SSO bridge), cơ chế đếm phải có phạm vi rõ. Nếu chỉ gắn handler cho `/login` mà API token endpoint vẫn cho thử không giới hạn, chính sách đã có lỗ hổng bao phủ.

### 6.3. Dùng khóa bền vững và tránh race condition

Đối với hệ thống nhiều node, bộ đếm và trạng thái khóa cần lưu ở cơ chế **chia sẻ, nguyên tử và có thời hạn** (ví dụ kho dữ liệu hỗ trợ cập nhật atomic cùng TTL) thay vì biến `static int` hoặc `ConcurrentHashMap` riêng ở từng JVM. Nếu hai yêu cầu sai đến đồng thời, tăng bộ đếm phải được đồng bộ để tránh mất sự kiện.

Ví dụ mô hình dữ liệu:

```text
account_id                  [định danh đã chuẩn hóa/không lộ trong log]
failed_password_count       [đếm trong phạm vi chính sách]
window_started_at
locked_until                [mốc thời gian hết khóa tạm]
last_failed_at
lock_reason
updated_at
```

Cần xác định clock source, xử lý TTL, rollback đồng hồ hoặc nhiều vùng thời gian nhất quán, và trường hợp hệ thống cache/DB không sẵn sàng. Quyết định `fail-open` hoặc `fail-closed` khi rate limiter lỗi phải dựa trên rủi ro, trải nghiệm và SLO, không tự áp dụng mù quáng.

### 6.4. Tránh tiết lộ trạng thái tài khoản

Đừng công khai “email này không tồn tại” hoặc “tài khoản này có đúng ba lần sai, còn hai lần nữa bị khóa” nếu thông tin đó giúp người ngoài liệt kê tài khoản. Phản hồi lỗi đăng nhập nên được thiết kế **không tiết lộ tồn tại tài khoản hoặc trạng thái bảo mật nhạy cảm** qua message, status hoặc timing dễ phân biệt.

Tuy vậy, trải nghiệm người dùng hợp lệ vẫn cần đường khôi phục. Có thể đưa thông tin chi tiết qua **kênh đã xác minh** như phiên đã xác thực, thông báo bảo mật gửi tới người sở hữu với kiểm soát chống lạm dụng, hoặc quy trình hỗ trợ. Không coi “message chung” là đủ nếu đường xử lý tài khoản tồn tại nhanh/chậm khác biệt lớn; cần rà cả timing và rate-limit behavior ở mức phù hợp.

## 7. Giới hạn số lần đăng nhập: theo nhiều chiều, không chỉ theo IP

### 7.1. Rate limiting khác account lockout

**Rate limiting/throttling** quy định mức yêu cầu hoặc số lần thử được chấp nhận trong một đơn vị thời gian, có thể dùng token bucket, sliding window hoặc cơ chế tương tự. **Account lockout** quyết định tài khoản tạm thời không thể đăng nhập dù có cung cấp mật khẩu đúng (hoặc buộc bước xác minh khác). Hai cơ chế có thể phối hợp nhưng cần có ngữ nghĩa khác nhau.

| Khóa giới hạn | Ngăn kiểu lạm dụng nào? | Rủi ro nếu chỉ dùng một khóa |
| --- | --- | --- |
| **Theo danh tính tài khoản** | Thử nhiều mật khẩu cho một username/email | Bên ngoài có thể cố tình làm tài khoản bị khóa |
| **Theo IP nguồn đáng tin** | Thử nhiều tài khoản từ một nguồn mạng | Người dùng chung NAT/proxy có thể bị ảnh hưởng |
| **Theo IP + tài khoản** | Cân bằng tốc độ trên một cặp cụ thể | Có thể bị vượt qua khi đổi IP hoặc danh tính |
| **Theo mạng/ASN/thiết bị/risk signal** | Phát hiện chiến dịch phân tán bất thường | Dễ gây false positive khi tín hiệu không đủ tin cậy |
| **Theo endpoint/ứng dụng toàn cục** | Bảo vệ backend và tài nguyên tính toán | Có thể ảnh hưởng tất cả người dùng nếu ngưỡng quá thấp |

**Không lấy địa chỉ từ header `X-Forwarded-For` tùy ý**. Chỉ sử dụng dữ liệu IP do proxy/load balancer **được tin cậy và cấu hình đúng** cung cấp, vì client có thể tự đặt header giả nếu môi trường không kiểm soát chuỗi proxy.

### 7.2. Ví dụ chính sách nhiều lớp (chỉ để thực hành)

Một ứng dụng staging giả định có thể áp dụng:

1. **Per-account:** tối đa 5 lần sai mật khẩu trong cửa sổ 10 phút, sau đó chờ tăng dần hoặc khóa tạm ngắn.
2. **Per-trusted-IP:** giới hạn tổng số request auth trong khoảng thời gian phù hợp để giảm lạm dụng và bảo vệ CPU/password hashing.
3. **Per-account + IP:** giám sát một cặp cụ thể để hỗ trợ điều tra.
4. **Global/auth service:** áp dụng ngưỡng chống nghẽn và giám sát bất thường.
5. **Risk-based step-up:** yêu cầu MFA hoặc xác minh bổ sung khi dấu hiệu cho thấy rủi ro tăng, theo chính sách sản phẩm.

**Các con số 5 và 10 phút chỉ là kịch bản kiểm thử**, không phải yêu cầu của OWASP/NIST hay cấu hình khuyến nghị áp cho mọi hệ thống. Môi trường thực phải hiệu chỉnh theo tỷ lệ đăng nhập hợp lệ, mức lạm dụng, số người dùng sau NAT, thời gian tính hash mật khẩu, khả năng phục hồi và chính sách hỗ trợ.

### 7.3. Phản hồi khi bị giới hạn

Đối với API, HTTP `429 Too Many Requests` và `Retry-After` có thể hữu ích khi chính sách cho phép công khai việc throttling. Nhưng trả `429` **chỉ cho tài khoản tồn tại** và `401` cho tài khoản không tồn tại có thể tạo tín hiệu **account enumeration**. Thiết kế cần cân bằng thông tin hữu ích cho client với quyền riêng tư và chống phân biệt trạng thái; có thể chuẩn hóa phản hồi công khai và thông báo chi tiết qua kênh đã xác minh.

Mã lỗi `401` thường dùng cho yêu cầu cần thông tin xác thực hợp lệ, `403` cho quyền bị từ chối và `429` cho giới hạn tốc độ. **Test nên kiểm tra hành vi bảo mật và hợp đồng API thực tế**, không cứng nhắc buộc mọi ứng dụng dùng cùng status nếu chính sách chống enumeration quy định khác.

### 7.4. CAPTCHA và MFA không phải lớp bảo vệ duy nhất

CAPTCHA có thể giảm một số hoạt động tự động nhưng có khả năng bị vượt qua và tạo rào cản tiếp cận. Không dùng CAPTCHA làm biện pháp duy nhất chống credential stuffing, và không coi việc scanner không giải CAPTCHA là kết quả “ứng dụng an toàn”. MFA/passkey giúp giảm tác động khi mật khẩu bị lộ, nhưng **đăng nhập bằng mật khẩu bước đầu và khôi phục tài khoản vẫn cần chính sách chống lạm dụng**, cùng giới hạn riêng cho MFA challenge và mã dự phòng.

## 8. Quy trình minh họa ở tầng xác thực

### 8.1. Pseudocode an toàn về mặt mô hình

```text
POST /login(username, password):
    normalized_id = normalize_login_identifier(username)
    trusted_ip = get_client_ip_from_trusted_proxy_configuration()

    if global_or_source_budget_exhausted(trusted_ip):
        return generic_throttled_response()

    record = find_user_record(normalized_id)
    account_key = opaque_account_bucket_key(normalized_id)

    if account_temporarily_locked(account_key):
        return generic_authentication_failure()

    # Tránh khác biệt xử lý hiển nhiên giữa tài khoản tồn tại
    # và không tồn tại; dùng luồng kiểm tra mật khẩu thích hợp.
    verified = verify_password_or_dummy_hash(record, password)

    if not verified or not account_allowed_to_login(record):
        atomic_record_failed_attempt(account_key, trusted_ip)
        maybe_apply_progressive_delay_or_temporary_lock()
        return generic_authentication_failure()

    if additional_authentication_required(record):
        return start_mfa_challenge_with_separate_rate_limits()

    clear_or_update_counters_according_to_policy()
    rotate_anonymous_session_id()
    create_server_session_or_issue_tokens()
    return authenticated_response()
```

Đây là **mô tả logic**, không phải cài đặt production. Không tự viết bộ xác thực mật khẩu thay thư viện/bộ xác thực được duy trì. Trong triển khai thật, việc khóa có thể cần được kiểm tra cả **sau khi hoàn tất kiểm tra mật khẩu** nếu nhiều request xử lý đồng thời; khóa tăng và cập nhật phải atomic, đồng thời xác định thứ tự thực thi để không cho phép request vượt ngưỡng đi qua do race.

Việc lưu khóa `account_key` trong bộ đếm có thể dùng định danh ổn định hoặc HMAC/khóa riêng cho hệ thống giám sát khi cần bảo vệ thông tin đăng nhập trong telemetry; không biến email thành dữ liệu công khai trong metrics/log.

### 8.2. Ba tình huống cần kiểm tra riêng

| Tình huống | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Đăng nhập đúng ngay sau một lần sai | Tài khoản chưa vượt ngưỡng, mật khẩu đúng | Thành công sau khi đáp ứng mọi bước bảo mật; xử lý bộ đếm theo chính sách |
| Nhập đúng trong thời gian tài khoản đang bị tạm khóa | Tài khoản đang `TEMPORARILY_LOCKED` | Không bỏ qua khóa nếu chính sách yêu cầu chờ hoặc xác minh thêm |
| Hết thời gian khóa, nhập đúng | Clock/test fixture đưa sang thời điểm mở khóa | Được kiểm tra thông tin bình thường; không bị khóa vô hạn |

Những hành vi này phải được mô tả từ trước; tránh viết test chỉ biết “đăng nhập thất bại” mà không kiểm chứng lý do nội bộ và trạng thái bộ đếm.

## 9. Spring Security: tích hợp trạng thái khóa và sự kiện xác thực

### 9.1. Các cơ chế framework có và không tự làm

Spring Security hỗ trợ khái niệm trạng thái tài khoản qua `UserDetails` như `isAccountNonLocked()`, `isEnabled()`, `isAccountNonExpired()` và `isCredentialsNonExpired()`, cùng các filter/handler của quá trình xác thực. Điều đó **không có nghĩa framework tự đếm số lần sai, tạo chính sách tạm khóa hay rate limit phân tán cho mọi ứng dụng**.

Đội phát triển cần định nghĩa rõ:

- Nguồn lưu trạng thái tài khoản và hạn khóa.
- Cách ghi nhận **thất bại thật** từ luồng xác thực có hiệu lực, kể cả các provider khác nhau.
- Cách đảm bảo cập nhật atomic/có TTL và chia sẻ giữa node.
- Phân biệt password failure, MFA failure, lỗi backend và request bị chặn.
- Cách account state ảnh hưởng tới phiên đã cấp và những endpoint nhạy cảm.
- Cách mở khóa/quản trị mà không tạo đường bypass.

### 9.2. Lỗi mã thường đáng review

```java
// Chỉ để nhận diện anti-pattern, không triển khai.
private static final Map<String, Integer> FAILURES =
        new ConcurrentHashMap<>();

void onBadPassword(String username) {
    FAILURES.merge(username, 1, Integer::sum);
}
```

Biến `static` trong một JVM không chia sẻ với node khác, thường không có TTL hoặc quy trình giải phóng trạng thái, và không đủ chống hành vi phân tán. Trong một ứng dụng nhiều node, mỗi node có thể thấy bộ đếm khác nhau; dữ liệu cũng mất khi restart. Thêm `ConcurrentHashMap` chỉ giải quyết một phần vấn đề tranh chấp trong JVM, không thay cho chính sách bảo vệ đăng nhập ở hệ thống phân tán.

### 9.3. Mẫu kiểm soát phân tầng

```mermaid
flowchart TD
    R["Yêu cầu đăng nhập HTTPS"] --> G["Gateway/WAF giới hạn tốc độ tổng quan"]
    G --> L["Bộ kiểm soát tài khoản + nguồn<br/>lưu chia sẻ, cập nhật atomic"]
    L --> P["Spring Security Authentication Provider<br/>xác minh mật khẩu và trạng thái"]
    P --> M{"Cần MFA/risk step-up?"}
    M -->|"Có"| C["Kiểm tra MFA với policy riêng"]
    M -->|"Không"| S["Cấp session/token"]
    C --> S
    S --> A["Mỗi request: authn + authz"]
    A --> O["Logout/revocation + timeout"]
```

Rate limiting ở API gateway có ích nhưng không thay bộ đếm theo tài khoản/nhận diện hành vi ở ứng dụng; cơ chế ở ứng dụng cũng không thay yêu cầu bảo vệ tài nguyên và hạn chế tải ở gateway.

## 10. Kiểm thử thực hành: logout và trạng thái phiên

Giả sử ứng dụng staging `https://app.example.test` có `POST /login`, `GET /api/me`, `POST /logout` và hai tài khoản `studentA`, `studentB` do nhóm tạo. Chỉ kiểm thử tài khoản, môi trường và phiên **đã được cấp phép**.

### 10.1. Ma trận kiểm tra logout

| Case | Tiền điều kiện | Thao tác | Kỳ vọng | Lý do |
| --- | --- | --- | --- | --- |
| **LO-01** | A đăng nhập, phiên `S1` còn hiệu lực | `POST /logout` | Phản hồi thành công theo hợp đồng; S1 bị thu hồi | Kiểm tra chức năng chính |
| **LO-02** | A có bản sao S1 trước logout | Sau logout, gọi `GET /api/me` bằng S1 | Không nhận được dữ liệu A | Chứng minh server-side revocation |
| **LO-03** | A đồng thời có S1 (trình duyệt 1), S2 (trình duyệt 2) | Logout từ S1 | S1 bị thu hồi; S2 theo chính sách current-session | Phân biệt logout một phiên |
| **LO-04** | A có S1, S2 và chức năng “logout all” | Gọi logout all | Cả S1 và S2 bị thu hồi theo chính sách | Thu hồi nhiều thiết bị |
| **LO-05** | S1 hết hạn idle/absolute | Gọi `GET /api/me` | Bị từ chối dù cookie còn | Kiểm tra hạn phía server |
| **LO-06** | Phiên S1 đã logout | Logout lại bằng S1 hoặc không có session | Không hồi sinh phiên; hành vi ổn định | Idempotency/robustness |
| **LO-07** | Trình duyệt giữ trang riêng tư trong cache | Logout rồi reload API | API bị từ chối; UI/cache xử lý phù hợp | Phân biệt cache với quyền API |
| **LO-08** | Dùng cookie auth và CSRF protection | Gọi logout thiếu/sai CSRF theo thiết kế | Không có hành động logout ngoài ý muốn | Bảo vệ CSRF/logout |
| **LO-09** | A và B có phiên độc lập | A logout | Không làm mất hoặc nâng quyền của B | Cô lập danh tính |
| **LO-10** | Kho phiên nhiều node | Logout qua node X, request qua node Y | ID cũ không còn hiệu lực sau khi thu hồi có hiệu lực | Nhất quán phân tán |

### 10.2. Vì sao phải dùng lại ID cũ trong test?

Nếu sau logout trình duyệt tự xóa cookie, các request mới tự nhiên bị từ chối vì **thiếu cookie**. Điều đó chưa chứng minh session store đã vô hiệu hóa session. Trong staging, hãy tạo một phiên thử nghiệm và lưu **tạm thời trong môi trường kiểm thử an toàn** giá trị opaque ID để gửi lại sau logout, rồi so sánh phản hồi; không ghi giá trị đó vào báo cáo.

Một ví dụ request để minh họa ý tưởng:

```http
GET /api/me HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=<previously-issued-test-session-id>
```

Kết quả mong đợi là `401` hoặc redirect yêu cầu đăng nhập theo hợp đồng ứng dụng; **không** phải `200` kèm dữ liệu riêng tư. Phải đảm bảo mục tiêu thuộc quyền nhóm; tuyệt đối không thử lại session lấy từ người dùng khác.

### 10.3. Test trạng thái phiên ở server

Kiểm tra bằng integration test nếu có quyền nội bộ:

- Session store không còn nhận ID sau invalidate/logout.
- Phiên có mốc idle và absolute timeout và được so sánh bằng nguồn thời gian đáng tin.
- Logout không tái tạo session vô tình khi trả response/cập nhật security context.
- Thao tác đổi mật khẩu hoặc “logout all” thu hồi đúng phạm vi, kể cả refresh token nếu có.
- Các request bắt đầu **sau thời điểm thu hồi có hiệu lực** không được xác thực thành công bằng ID cũ.

Không kiểm tra “cookie có `Max-Age=0`” thay cho tất cả các assertion trên.

## 11. Kiểm thử thực hành: giới hạn và khóa đăng nhập

### 11.1. Kiểm thử có ngưỡng nhỏ và dữ liệu cô lập

Đối với chính sách **minh họa** “5 lần mật khẩu sai trong 10 phút, tạm khóa 10 phút”, không cần tạo hàng nghìn request. Dùng **test clock/fake clock** và bộ đếm giả lập/Redis test instance có TTL để kiểm tra ranh giới thời gian mà không chờ thật hoặc tạo tải.

| Case | Điều kiện test | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| **AT-01** | Tài khoản test chưa có lần sai | Nhập mật khẩu sai 1 lần | Không xác thực; số lần sai tăng đúng |
| **AT-02** | Đã có 4 lần sai trong cửa sổ | Nhập sai lần thứ 5 | Kích hoạt hạn chế theo chính sách, không cấp phiên |
| **AT-03** | Đang bị tạm khóa | Nhập mật khẩu đúng | Không vượt qua khóa nếu chính sách yêu cầu |
| **AT-04** | Fake clock qua `locked_until` | Nhập mật khẩu đúng | Cho đăng nhập theo policy; không khóa vĩnh viễn |
| **AT-05** | Đã có số lần sai dưới ngưỡng | Nhập đúng | Xử lý counter theo policy, cấp session mới |
| **AT-06** | Một IP chung cho nhiều tài khoản test | Gửi ít request hợp lệ | Không tạo từ chối diện rộng ngoài ý muốn |
| **AT-07** | Nhiều IP/sources giả lập trong test unit | Cùng thử một tài khoản test | Per-account limit vẫn có hiệu lực |
| **AT-08** | Nhiều tài khoản test, một nguồn | Số lượng yêu cầu nhỏ nhưng có pattern | Source/global budget phản ứng theo policy |
| **AT-09** | Hai request sai đồng thời | Cập nhật bộ đếm tại ranh giới ngưỡng | Tăng atomic, không mất update |
| **AT-10** | Hai node xác thực dùng chung store | Thử sai phân bố trên hai node | Cùng nhìn trạng thái hạn chế nhất quán |
| **AT-11** | Một account không tồn tại và một account có thật | Gửi lỗi tương đương | Không tiết lộ sự tồn tại qua response/timing dễ quan sát |
| **AT-12** | Lỗi timeout tới kho rate-limit | Kiểm tra nhánh lỗi đã mô phỏng | Có hành vi đã thiết kế và có giám sát, không âm thầm bypass |

### 11.2. Lưu ý về thời điểm áp dụng ngưỡng

Chính sách cần quy định rõ “**vượt quá** 5 lần” hay “**đến** lần thứ 5” và liệu lần thứ 5 chỉ bị ghi nhận rồi lần tiếp theo bị chặn hay bị chặn ngay. Nếu tài liệu và code hiểu khác nhau, test dễ pass nhưng không khớp mục tiêu an ninh. Ghi cụ thể điều kiện `count >= threshold` hay `count > threshold` theo chính sách đã duyệt.

Đối với `Retry-After` hoặc hạn khóa, kiểm thử cần kiểm tra **có thể phục hồi sau thời hạn** và không tiết lộ thông tin tài khoản qua response công khai. Đồng hồ giả lập nên áp dụng cho cả bộ đếm, logic khóa và kiểm tra thời điểm để tránh test không ổn định.

### 11.3. Không dùng production để thử brute force

Để kiểm chứng chính sách, **không** cần chạy dictionary attack, credential stuffing trên dịch vụ thật hoặc thử tài khoản người khác. Dùng tài khoản test, số lần thử nhỏ được chấp thuận và test unit/integration giả lập counter để xác minh ngưỡng, cửa sổ, TTL và tính nguyên tử. Nếu DAST active scan có thể tự gửi nhiều request login, phải cấu hình rate, phạm vi và số lần thử để không khóa người dùng thật hoặc tạo sự cố.

## 12. SAST: tìm mã và cấu hình cần rà soát

### 12.1. Các tín hiệu SAST có ích

| Chủ đề | Dấu hiệu trong code/config | Cần xác minh trước khi kết luận |
| --- | --- | --- |
| Logout không thu hồi session | Handler tự xóa cookie nhưng thiếu invalidate hoặc revoke | Framework có xử lý mặc định ở filter khác không? |
| Logout qua GET | Route `@GetMapping("/logout")` hoặc custom logout method GET | Có CSRF protection/điều kiện khác không? Có phải route thực sự được dùng? |
| CSRF bị tắt trong web session app | `csrf(...disable())` | API chỉ dùng bearer token không tự gửi có mô hình rủi ro khác |
| Session ID yếu | Tạo ID từ thời gian/`Math.random()` | Giá trị đó có thực sự là bí mật cấp quyền? Có thư viện session quản lý? |
| Bộ đếm login sai trong process | `static int`/`HashMap` trong handler đăng nhập | Có nhiều node, TTL và store khác không? |
| Hạn/lock logic sai | So sánh `lockedUntil` không đúng, cập nhật counter không atomic | Cần test clock, các nhánh race và runtime |
| Lộ thông tin tài khoản | Thông báo khác nhau cho user tồn tại/không tồn tại | Có lớp phản hồi chung làm đồng nhất thông báo không? |
| Log credential | `logger.info(password/token/sessionId)` | Luồng dữ liệu có thật và giá trị có bị mask đúng không? |
| Không kiểm tra revocation | JWT chỉ kiểm `signature`/`exp` ở hệ thống yêu cầu logout tức thì | Chính sách access-token TTL và denylist/version có phù hợp không? |
| Login bypass | Endpoint/token grant khác không dùng rate-limit | Có thể được giới hạn tại gateway hoặc lớp chung khác |

SAST mạnh ở phân tích mã nguồn nhưng **khó chứng minh** rằng cụm triển khai chia sẻ counter và store thực sự, hoặc một người dùng bị khóa do cấu hình CDN/WAF trong runtime. Vì vậy cần kết hợp test trạng thái, observability có quyền và đánh giá cấu hình triển khai.

### 12.2. Semgrep: chạy ruleset và hiểu giới hạn

Trên repository được phép, chạy bộ rule phù hợp ngôn ngữ:

```bash
semgrep scan --config auto --json --output semgrep-auth-results.json .
```

Đây chỉ là cách khởi đầu. `--config auto` không bảo đảm phát hiện mọi lỗi logout, khóa tài khoản hoặc distributed throttling; nguồn rule và phạm vi có thể thay đổi theo phiên bản/cấu hình. Với ứng dụng Java/Spring, chọn rule đã được nhóm duyệt cho Spring Security, session management và logging; bổ sung test logic chuyên biệt ở Service/security filters.

Ví dụ một rule **cảnh báo cấu hình** Java minh họa:

```yaml
rules:
  - id: spring.csrf-disabled-review
    languages: [java]
    severity: WARNING
    message: >-
      CSRF protection is disabled. Review whether this application
      uses browser-automatically-sent credentials such as session cookies.
    metadata:
      category: security
      cwe: "CWE-352"
    pattern: $HTTP.csrf($C -> $C.disable())
```

Quy tắc này chỉ tìm **một cách viết cụ thể** của cấu hình Spring Security. Nó có thể bỏ sót cấu hình `csrf(AbstractHttpConfigurer::disable)` hoặc code qua helper, và có thể báo nhầm nếu API hoàn toàn stateless dùng bearer token được gửi chủ động theo cơ chế thiết kế, không dùng cookie xác thực tự động. **Không xem rule là bằng chứng CSRF tồn tại**. Muốn dùng vào gate cần bổ sung test rule dương/âm và xem xét cách xác thực thực tế.

### 12.3. CodeQL: tìm đường dữ liệu và điểm cấu hình

CodeQL có thể giúp rà **đường dữ liệu nhạy cảm** như input/credential đến log, API tạo ID không an toàn hoặc những cấu hình rủi ro khi có query hỗ trợ. Cần đảm bảo CodeQL database chứa đúng module Java/Kotlin, build/extractor thành công và query suite được chọn phù hợp.

Tuy nhiên, câu hỏi “**mỗi lần sai trên các node có được tính nguyên tử không?**” hoặc “**logout ở node X có thu hồi token mà node Y vẫn cache không?**” thường phụ thuộc trạng thái và hạ tầng runtime; SAST đơn thuần khó trả lời chắc chắn. Với các invariant đó, test phân tán và kiểm tra store/revocation mới mang tính quyết định.

## 13. DAST/ZAP: kiểm chứng hành vi nhưng không suy diễn quá khả năng

### 13.1. ZAP có thể hỗ trợ những gì?

- Quan sát header `Set-Cookie` để kiểm tra `Secure`, `HttpOnly`, `SameSite` trong phản hồi thực tế.
- Xác minh các endpoint bảo vệ yêu cầu phiên hợp lệ trong kịch bản có tài khoản test.
- Ghi nhận sự khác biệt phản hồi login ở những trường hợp đã được cấp phép, giúp nghi vấn enumeration.
- Kiểm tra logout bằng request hợp lệ, rồi dùng kịch bản API riêng để kiểm chứng ID cũ bị từ chối.
- Kiểm tra các luồng xác thực/CSRF, redirect, header, cache và trạng thái phiên ở một số tình huống.

### 13.2. ZAP không tự đảm bảo điều gì?

| Quan sát từ DAST | Điều chưa thể kết luận | Bổ sung phù hợp |
| --- | --- | --- |
| Trình duyệt không còn cookie sau logout | Session/token đã bị thu hồi trong store | Thử ID cũ của tài khoản test và kiểm tra store |
| Login trả `429` sau nhiều request | Per-account và per-source limiter đúng mọi node | Unit/integration test của bộ đếm, TTL, race |
| Không thấy phản hồi tiết lộ tài khoản | Không tồn tại mọi timing/error side channel | Review mã, test phân biệt có kiểm soát |
| Không có alert high về login | Không có credential stuffing vulnerability hoặc lockout DoS | Threat model, risk test và giám sát |
| Session A không truy cập được B trên một route | Toàn bộ API được phân quyền đúng | Test ma trận route/role/tenant/object |
| Logout ở một browser hoạt động | “Logout all” hoặc revocation JWT across services đúng | Test đa thiết bị, multi-node và token lifecycle |

ZAP passive scan không chủ động mô phỏng toàn bộ số lần nhập sai hoặc chính sách khóa; active scan có thể gây tải hay khóa tài khoản. Vì vậy cần thiết kế kịch bản xác thực bằng tài khoản thử nghiệm, giới hạn yêu cầu và state fixture, không dùng scanner như công cụ tạo nhiều lần thử đăng nhập trên production.

### 13.3. Kiểm chứng từng cảnh báo

Khi ZAP báo thiếu `HttpOnly` ở cookie, xác minh **cookie đó có dùng cho xác thực không**, có do reverse proxy/framework tạo ra, host và HTTPS thực tế là gì. Khi Semgrep cảnh báo vô hiệu hóa CSRF, kiểm tra API có dựa vào browser cookie hay không. Khi thấy login chưa có khóa, kiểm tra policy có dùng **throttling không khóa** ở gateway thay thế hay không. **Không** gắn nhãn false positive chỉ vì “vẫn đăng nhập được”, và không coi mọi phản hồi khác nhau là lỗ hổng đã xác nhận.

## 14. Phân biệt false positive, false negative và thiếu coverage

| Kết quả | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **True positive** | Handler logout chỉ xóa cookie, ID cũ vẫn truy cập `/api/me` trong test | Sửa thu hồi session, thêm regression test |
| **False positive** | Rule báo thiếu invalidate trong controller tùy chỉnh nhưng framework logout filter đã thu hồi đúng | Chứng minh bằng code path và test; ghi ngoại lệ cụ thể |
| **False negative** | Rule dự kiến bắt CSRF disable nhưng dùng syntax khác nên không báo | Bổ sung pattern/test rule phù hợp |
| **Coverage gap** | Không quét được đăng nhập vì SSO/MFA hoặc không có tài khoản test | Ghi blocked/not-tested, thêm script auth/fixture được duyệt |
| **Risk accepted** | Rủi ro có thật nhưng tạm chưa sửa theo quyết định đã phê duyệt | Ghi owner, biện pháp bù trừ, thời hạn xem lại; không gọi FP |
| **Needs investigation** | Không rõ limiter xử lý race khi Redis fail | Test thực tế hoặc mã cấu hình; chưa đóng finding |

Không suy luận từ một alert rằng cơ chế chống brute force chưa tồn tại: chức năng có thể đặt ở gateway, IdP hoặc một service riêng. Ngược lại, một rule không thấy lỗi không có nghĩa mọi đường đăng nhập và logout đã được bảo vệ. Cần đối chiếu **đường xác thực**, service chịu trách nhiệm, cấu hình triển khai và kết quả test.

## 15. Tích hợp vào CI/CD

### 15.1. Phân loại kiểm tra theo giai đoạn

| Giai đoạn | Công việc | Tiêu chí hoàn thành |
| --- | --- | --- |
| **Pull request** | Semgrep/CodeQL với rule phù hợp, unit test logout/lockout/rate limiter, kiểm tra khác biệt cấu hình bảo mật | Rule chạy đúng module; bất biến bảo mật quan trọng được kiểm tra |
| **Build/integration** | Test với session store hoặc token store thực, fake clock, concurrency, nhiều node giả lập | Hạn khóa, TTL, revocation và atomic counter hoạt động đúng |
| **Sau deploy staging** | ZAP baseline/passive, test authenticated flow, cookie flags, thử logout bằng tài khoản mẫu | Scanner đăng nhập được; ID cũ bị từ chối theo chính sách |
| **Security regression** | Test role–object, account enumeration, distributed limiter và hành vi mở khóa | Có assertion trên cả response và trạng thái server |
| **Theo lịch/trước phát hành** | Đối chiếu thay đổi hạ tầng gateway/IdP và chính sách, review alert và ngoại lệ | Không có thành phần auth mới thiếu coverage |
| **Sau sửa lỗi** | Chạy lại test tái hiện, SAST/DAST và kiểm tra trên release/commit cụ thể | Lỗi đã được khắc phục, không chỉ tắt cảnh báo |

### 15.2. Quality gate cần nhìn cả ba chiều

Một quality gate đáng tin phân biệt:

1. **Scan health:** công cụ có chạy thành công và phân tích/kiểm thử đúng commit, module, URL và role không?
2. **Control coverage:** logout revocation, khóa tạm, bộ đếm, mở khóa, đa node và vòng đời token có test theo hợp đồng hay chưa?
3. **Security findings:** có lỗi đã xác nhận mức ưu tiên cao chưa được sửa hoặc chưa có chấp nhận rủi ro hợp lệ không?

Nếu ZAP chỉ thấy trang login hoặc test bị CAPTCHA chặn, báo **coverage incomplete**. Nếu CodeQL chỉ phân tích frontend mà không có module xác thực Java, báo **SAST incomplete**; không gọi “pass” vì không có alert.

### 15.3. Mẫu báo cáo ca kiểm thử đã khử nhạy cảm

```yaml
assessment_id: "AUTH-STAGING-EXAMPLE-001"
service: "learning-api-example"
environment: "staging"
commit: "commit-under-test"
cases:
  - id: "LO-02"
    control: "server-side logout revocation"
    role: "student-A-test"
    status: "verified"
    expected: "old session cannot access /api/me"
    observed: "authentication rejected"
    session_value_stored: false
  - id: "AT-09"
    control: "atomic failure counter"
    status: "needs-investigation"
    expected: "two concurrent failures counted correctly"
    observed: "distributed test not yet available"
limits:
  - "No real user accounts tested"
  - "MFA external provider covered by separate approved contract tests"
owner: "application-security-team"
```

Không dùng số liệu/thành công minh họa như kết quả dự án thật. Báo cáo production nên có phiên bản công cụ, ruleset, phạm vi chạy, thời điểm, người duyệt và liên kết bằng chứng, nhưng không chứa mật khẩu, access token, refresh token hoặc ID phiên có thể sử dụng.

## 16. Case study: khóa tài khoản nhưng session cũ vẫn sống

**Tình huống giả định:** nền tảng học tập có tài khoản `studentA`. Sau năm lần nhập sai, hệ thống đặt `locked_until` trong CSDL, chặn đăng nhập mới. Tuy nhiên, khi một người dùng đã đăng nhập trước đó qua trình duyệt khác, phiên S1 vẫn truy cập được `GET /api/me`. Đồng thời endpoint logout chỉ xóa cookie ở browser nhưng không invalidate session store.

### 16.1. Phân tích nguyên nhân

| Quan sát | Có thể là lỗi? | Cần xác minh |
| --- | --- | --- |
| Đăng nhập sai bị giới hạn | Có kiểm soát brute force ở một mức | Per-account/per-source, thời hạn, DoS và đa node |
| Phiên S1 còn hợp lệ khi tài khoản tạm khóa | **Phụ thuộc chính sách** | Temporary lock chỉ áp dụng login mới hay cần freeze all sessions? |
| Logout xóa cookie nhưng session store giữ S1 | **Nguy cơ thu hồi phiên không đúng** | Dùng lại S1 trên tài khoản test sau logout |
| Tất cả yêu cầu login từ một IP NAT bị chặn | Có thể gây tác động ngoài ý muốn | Ngưỡng, chính sách phân tầng, false positive |
| Sau hết hạn khóa vẫn không thể login | Có thể lỗi TTL/clock | Fake clock test, store state và đường mở khóa |

### 16.2. Hành động khắc phục

1. Định nghĩa rõ chính sách: khóa sau sai mật khẩu có thu hồi các phiên hiện hành không; trạng thái `DISABLED` có hiệu lực với mọi request không.
2. Sửa logout sử dụng invalidation/revocation phía server, không chỉ xóa cookie.
3. Dùng store chia sẻ với cập nhật atomic và TTL cho bộ đếm; không tin IP header chưa được xác minh.
4. Bổ sung current-session và global-logout test, test đa node, fake clock và tình huống NAT.
5. Dùng SAST rà các anti-pattern và cấu hình logout; dùng DAST/API test với tài khoản mẫu để xác minh hành vi.
6. Triage phát hiện: tách lỗi **revocation** khỏi quyết định chính sách **account lockout**, tránh một bản sửa che lấp nguyên nhân khác.

### 16.3. Câu hỏi luyện tập

**Câu 1.** Xóa cookie logout ở browser có đủ để chứng minh session bị thu hồi không? **Không.** Cần chứng minh server từ chối ID cũ.

**Câu 2.** Nếu S1 vẫn hoạt động sau khi tài khoản bị khóa tạm vì mật khẩu sai, có chắc là lỗ hổng không? **Không thể kết luận trước khi đọc chính sách.** Temporary lockout có thể chỉ ngăn xác thực mới; nếu mục tiêu là phong tỏa mọi quyền, cần kiểm tra/thu hồi phiên.

**Câu 3.** Một lớp gateway chỉ giới hạn theo IP đã đủ chống thử mật khẩu trên một tài khoản chưa? **Chưa chắc.** Nhiều nguồn có thể nhắm một tài khoản, trong khi người dùng chung NAT bị ảnh hưởng; cần policy phân tầng.

**Câu 4.** Vì sao không nên test 10.000 mật khẩu trên production để “kiểm tra rate limit”? **Vì có thể gây khóa tài khoản, tải cao và vượt phạm vi cho phép.** Tạo fixture, ngưỡng nhỏ và giả lập thời gian/tranh chấp.

**Câu 5.** Nếu Semgrep không phát hiện logout sai, còn API test cho thấy session cũ vẫn hoạt động, kết luận gì? **Có bằng chứng lỗi runtime**, nhưng chỉ gọi đó là FN của rule Semgrep khi quy tắc được thiết kế để phát hiện lỗi này trong đúng scope; còn lại ghi coverage gap và bổ sung test.

## 17. Checklist trước khi xác nhận cơ chế an toàn

- [ ] Đã xác định mô hình session (server-side, bearer token, JWT/refresh token, SSO/OIDC).
- [ ] Logout thu hồi session/token đúng phạm vi và không chỉ xóa cookie.
- [ ] Cookie xác thực có `Secure`, `HttpOnly`, `SameSite` và phạm vi phù hợp.
- [ ] Logout dùng phương thức/bảo vệ CSRF phù hợp với kiến trúc xác thực.
- [ ] ID session cũ không truy cập được sau thu hồi có hiệu lực; kiểm tra cả các node khác.
- [ ] Phân biệt logout phiên hiện tại, logout mọi thiết bị và sự kiện buộc thu hồi.
- [ ] Mốc idle/absolute expiration và refresh token rotation/revocation có test.
- [ ] Có rate limiting/throttling theo nhiều chiều phù hợp, không chỉ theo IP hoặc tài khoản.
- [ ] Bộ đếm thất bại cập nhật atomic, có TTL, chính sách xử lý lỗi store và test cạnh tranh.
- [ ] Chính sách khóa tạm/mở khóa không tạo DoS khóa vĩnh viễn từ input ngoài.
- [ ] Phản hồi public không để lộ sự tồn tại hoặc trạng thái nhạy cảm của tài khoản.
- [ ] MFA, reset password và recovery flow có giới hạn riêng và kiểm tra quyền phù hợp.
- [ ] Semgrep/CodeQL quét đúng module, framework và ruleset; finding được triage theo code path.
- [ ] ZAP/API test chỉ dùng staging được cấp phép, tài khoản mẫu, giới hạn request; không tạo credential stuffing thật.
- [ ] Đã kiểm chứng response **và** session store/counter/state với unit/integration test.
- [ ] CI/CD phân biệt lỗi bảo mật đã xác nhận với scan incomplete, coverage gap và cảnh báo sai.
- [ ] Bằng chứng đã khử nhạy cảm, có owner, release/commit, trường hợp kiểm thử và kết quả tái kiểm tra.

**Ghi nhớ:** Ba kiểm soát có mục tiêu khác nhau nhưng liên kết chặt: **throttling hạn chế tốc độ thử**, **khóa tài khoản quản lý rủi ro đăng nhập**, và **logout/revocation chấm dứt quyền đã cấp**. Để có cơ chế đáng tin, phải xác minh cả hành vi từ ngoài ứng dụng và trạng thái phía máy chủ; SAST hỗ trợ đọc logic và cấu hình, DAST/ZAP hỗ trợ quan sát runtime, còn integration/security test chứng minh bất biến và tính nhất quán trong các tình huống nhiều phiên, nhiều node và nhiều bước.
