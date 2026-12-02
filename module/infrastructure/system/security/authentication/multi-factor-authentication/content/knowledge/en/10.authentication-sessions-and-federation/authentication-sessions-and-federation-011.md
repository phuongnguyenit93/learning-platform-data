# Phân biệt đăng xuất, thu hồi phiên và vô hiệu hóa phương tiện

> **Chương:** Phiên xác thực và liên kết định danh  
> **Phạm vi:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA), các yếu tố liên quan và cách duy trì mức bảo đảm trong quá trình truy cập. Đây là kiến thức **an toàn thông tin nói chung**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc nhà cung cấp dịch vụ.

## 1. Ba thao tác có vẻ giống nhau nhưng kết quả rất khác

Một nhân viên đăng nhập bằng mật khẩu và khóa bảo mật FIDO2 để truy cập hai ứng dụng qua hệ thống đăng nhập một lần (SSO). Khi kết thúc công việc, họ nhấn **Đăng xuất** ở ứng dụng thứ nhất. Sau đó họ phát hiện mất khóa bảo mật và nhờ bộ phận hỗ trợ **vô hiệu hóa khóa**. Cuối cùng, quản trị viên thấy một phiên đăng nhập lạ và chọn **Thu hồi tất cả phiên**.

Ba hành động trên **không tương đương**:

- **Đăng xuất (logout/sign-out)** nhằm kết thúc một phiên đang sử dụng, thường bắt đầu từ người dùng và có thể chỉ ảnh hưởng một ứng dụng hoặc một trình duyệt.
- **Thu hồi phiên (session revocation/termination)** là quyết định của hệ thống làm cho **một hoặc nhiều phiên đã cấp không còn được chấp nhận**, kể cả khi chủ phiên không nhấn nút đăng xuất.
- **Vô hiệu hóa phương tiện xác thực (authenticator disablement/revocation)** làm cho **một authenticator/credential đã liên kết không còn được dùng trong các lần xác thực tiếp theo**. Hành động này **không mặc nhiên hủy những phiên đã được tạo trước đó**.

Trong hệ thống liên kết định danh (federation), còn có các lớp khác nhau: phiên tại **Identity Provider (IdP/OpenID Provider)**, phiên tại từng **Relying Party (RP/ứng dụng)** và **OAuth tokens** được cấp cho các tài nguyên API. Bấm Logout trong một ứng dụng không đảm bảo tất cả những lớp này đều được thu hồi.

**Nguyên tắc thiết kế:** mỗi thao tác phải nói rõ **đối tượng bị tác động**, **phạm vi**, **thời điểm có hiệu lực**, **bằng chứng kiểm tra được** và **những thứ vẫn còn hợp lệ**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả vòng đời của authenticator, sự kiện xác thực, phiên và token mà không trộn lẫn chúng.
2. Phân biệt logout một phiên, logout trên tất cả thiết bị, quản trị viên thu hồi phiên và vô hiệu hóa một yếu tố MFA.
3. Giải thích tại sao **xóa cookie trên trình duyệt** không luôn đủ để vô hiệu hóa quyền truy cập phía máy chủ.
4. Phân biệt phiên của **IdP**, phiên của **RP**, refresh token và access token trong SSO/OIDC/OAuth.
5. Đánh giá hiệu lực và giới hạn của **OIDC front-channel/back-channel logout**, **OAuth token revocation** và **token introspection**.
6. Lập chính sách khi mất thiết bị, lộ seed TOTP, bị SIM swap hoặc nghi session hijacking.
7. Giải thích vì sao mức bảo đảm AAL phải phản ánh **sự kiện xác thực thực tế và độ mới của nó**, không chỉ tên phương thức đã đăng ký.
8. Viết checklist và thử nghiệm chứng minh logout/revoke/disable không tạo khoảng trống bảo mật.

## 2. Tách các thực thể bảo mật trước khi thao tác

| Đối tượng | Được tạo/duy trì bởi ai? | Chứng minh/đảm nhiệm điều gì? |
|---|---|---|
| **Tài khoản** | CSP/IdP hoặc dịch vụ | Chủ thể, trạng thái và các authenticator được liên kết |
| **Authenticator** | Thiết bị/token/ứng dụng và CSP/verifier | Quyền kiểm soát yếu tố: TOTP seed, khóa FIDO2, số OOB đã đăng ký… |
| **Sự kiện xác thực** | Verifier và IdP/RP | Một lần kiểm tra bằng chứng đạt mức bảo đảm cụ thể tại thời điểm cụ thể |
| **Phiên tại IdP** | Identity Provider | Tiếp tục tương tác với IdP; có thể tạo đăng nhập SSO cho ứng dụng khác |
| **Phiên tại RP** | Từng ứng dụng | Cho người dùng tiếp tục truy cập ứng dụng mà không xác thực lại ở mọi request |
| **Session cookie / session secret** | Máy chủ phiên cấp cho client | Bằng chứng sở hữu phiên, **không phải authenticator gốc** |
| **ID token** (OIDC) | IdP/OP phát hành cho client | Thông điệp danh tính của một lần xác thực; không mặc định là khóa truy cập API |
| **Access token** (OAuth) | Authorization Server | Quyền yêu cầu tài nguyên API theo audience/scope/hạn dùng |
| **Refresh token** | Authorization Server | Quyền xin token mới theo grant/policy; thường có vòng đời dài hơn access token |
| **Quyền truy cập (authorization)** | Ứng dụng và hệ thống policy | Cho phép thao tác cụ thể; độc lập với việc người dùng đã xác thực |

Một authenticator đã bị thu hồi **không làm một access token trước đó tự biến mất**. Một access token hết hạn **không làm người dùng mất khóa bảo mật**. Một RP logout **không nhất thiết xóa phiên IdP hoặc các RP khác**.

### 2.1. Sơ đồ ranh giới tin cậy

~~~mermaid
flowchart TB
    U["Người dùng và authenticator MFA"] -->|"Xác thực ban đầu"| IDP["IdP / CSP / verifier"]
    IDP -->|"Phiên IdP"| IS["IdP session"]
    IDP -->|"OIDC assertion / token"| RP1["Ứng dụng RP A"]
    IDP -->|"OIDC assertion / token"| RP2["Ứng dụng RP B"]
    RP1 --> SA["RP A session/cookie"]
    RP2 --> SB["RP B session/cookie"]
    IDP --> AS["OAuth Authorization Server"]
    AS --> RT["Refresh token / grant"]
    AS --> AT["Access token"]
    AT --> API["Resource server / API"]

    X["Disable authenticator"] -.->|"Tác động xác thực tương lai"| U
    Y["Revoke RP A session"] -.-> SA
    Z["Revoke tokens"] -.-> RT
~~~

Các mũi tên nét đứt chỉ những **đối tượng mục tiêu**, không có nghĩa một thao tác tự động lan sang tất cả các đối tượng còn lại. IdP và Authorization Server có thể là cùng một hệ thống hoặc các thành phần khác nhau; kết quả cuối cùng phụ thuộc kiến trúc và hợp đồng liên kết.

### 2.2. Phân biệt “thiết bị đăng nhập” với “authenticator”

Trên cùng một điện thoại có thể đồng thời tồn tại:

- Một **passkey** dùng để đăng nhập.
- Một **ứng dụng TOTP** tạo mã.
- Một **session cookie** của trình duyệt.
- Một **refresh token** trong ứng dụng di động.
- Một **access token** còn hạn để gọi API.

Mất điện thoại vì vậy có thể đặt ra **nhiều thao tác cần thực hiện**, không chỉ “xóa thiết bị khỏi danh sách MFA”. Từng đối tượng có vòng đời riêng.

## 3. Đăng xuất: kết thúc một phiên đang sử dụng

**Logout** thường là sự kiện người dùng hoặc phần mềm client yêu cầu kết thúc phiên hiện tại. Đối với ứng dụng web có session cookie, luồng an toàn điển hình:

1. Người dùng nhấn **Đăng xuất** trên ứng dụng thật.
2. Ứng dụng xác định phiên được yêu cầu kết thúc từ cookie/session secret đã kiểm tra.
3. **Máy chủ đánh dấu phiên không còn hợp lệ**, hoặc thu hồi bản ghi/khóa phiên theo thiết kế.
4. Ứng dụng xóa cookie phía trình duyệt bằng thuộc tính phù hợp; giảm khả năng phiên bị dùng lại tại client đó.
5. Những request tiếp theo dùng session cũ phải bị **từ chối** ở backend.
6. Nếu sử dụng SSO/OAuth, hệ thống thực hiện **những bước logout/revocation bổ sung được chính sách yêu cầu**, không giả định chúng tự xảy ra.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant RP as Ứng dụng / RP
    participant DB as Session store
    U->>B: Nhấn Đăng xuất
    B->>RP: Logout cùng session cookie
    RP->>DB: Hủy phiên đang dùng
    DB-->>RP: Phiên không còn hợp lệ
    RP-->>B: Xóa cookie và trả trang đã logout
    B->>RP: Request khác mang session cũ (nếu bị replay)
    RP->>DB: Kiểm tra trạng thái
    DB-->>RP: Revoked / inactive
    RP-->>B: Từ chối, cần xác thực lại
~~~

### 3.1. Xóa cookie ≠ thu hồi phía máy chủ

Nếu ứng dụng chỉ trả lệnh “xóa cookie” nhưng **session ID vẫn còn hoạt động trong kho server**, một bản sao cookie đã bị đánh cắp **có thể tiếp tục được dùng**. Tương tự, xóa dữ liệu ứng dụng hoặc xóa cache trình duyệt không nhất thiết làm các token ở hệ thống khác mất hiệu lực.

OWASP khuyến nghị logout phải **vô hiệu phiên ít nhất ở server**, đồng thời xử lý cookie/token phía client. Với cơ chế lưu trạng thái phiên khác nhau, cách thực hiện có thể là xóa record, đưa vào denylist hoặc thay phiên bản trạng thái — điều kiện nghiệm thu là **backend từ chối bí mật phiên cũ**.

### 3.2. Đóng tab/trình duyệt ≠ đăng xuất

Không thể dựa vào sự kiện **đóng tab, tắt ứng dụng hoặc mất kết nối** để đảm bảo server được báo hủy phiên. Một số callback của trình duyệt có thể không chạy khi ứng dụng bị dừng, mất mạng hoặc trình duyệt bị buộc đóng.

Cần có:

- **Logout chủ động** dễ tìm.
- **Inactivity timeout** và **overall/absolute timeout** thực thi phía server.
- Bảo vệ session secret/cookie bằng kênh an toàn, thuộc tính cookie thích hợp và chống CSRF.
- Chính sách quản lý nhiều phiên/thiết bị và cơ chế báo mất thiết bị.

### 3.3. Đăng xuất khỏi một tab có thể ảnh hưởng tab khác

Nhiều tab cùng domain thường dùng chung cookie. Khi server thu hồi session gắn với cookie đó, các tab khác dùng cùng session **cũng phải hết quyền** khi gửi request tiếp theo. Nhưng ứng dụng cần chủ động cập nhật UI đã mở ở tab khác; một tab đang hiển thị dữ liệu đã tải từ trước không thể được “xóa khỏi mắt người dùng” bằng một lệnh thu hồi server.

**Không tuyên bố “đã xóa mọi dữ liệu khỏi mọi thiết bị”** chỉ vì logout thành công. Dữ liệu đã tải xuống, ảnh chụp màn hình và bản sao lưu cần chính sách quản lý dữ liệu riêng.

## 4. Thu hồi phiên: chủ động vô hiệu quyền truy cập đang tồn tại

**Session revocation** là hành động đưa một hoặc nhiều session đang hợp lệ sang trạng thái **không còn được chấp nhận**. Hành động có thể do người dùng, quản trị viên hoặc cơ chế phát hiện rủi ro thực hiện, không nhất thiết từ trình duyệt đang giữ session.

### 4.1. Các phạm vi thường dùng

| Phạm vi | Ví dụ | Điều cần xác minh |
|---|---|---|
| **Phiên hiện tại** | Đăng xuất khỏi ứng dụng trên máy này | Session ID hiện tại bị từ chối |
| **Một phiên/thiết bị cụ thể** | “Đăng xuất thiết bị lạ” | Đúng session bị thu hồi, các session hợp lệ khác theo policy |
| **Tất cả phiên của tài khoản tại RP** | Người dùng chọn “Đăng xuất khỏi mọi thiết bị” trong ứng dụng | Mọi RP session của tài khoản thực sự không dùng lại được |
| **Tất cả phiên tại IdP** | Quản trị viên thu hồi SSO sessions | IdP không còn chấp nhận IdP sessions cũ; RP phải được xử lý riêng |
| **Phiên của nhiều ứng dụng** | Incident-response toàn tổ chức | Có cơ chế lan truyền logout tới từng RP/tài nguyên và theo dõi kết quả |
| **Tokens/grants** | Thu hồi refresh token hoặc grant | Không được dùng grant đó để lấy token mới; kiểm tra access-token còn hạn |

Thu hồi ở **RP A** không mặc định thu hồi ở **RP B**. Thu hồi ở **IdP** có thể ngăn đăng nhập SSO mới, nhưng **RP A/B vẫn có session local còn hiệu lực** nếu không nhận/sử dụng tín hiệu logout hoặc kiểm tra trạng thái.

### 4.2. Thiết kế với session store có trạng thái

Một mô hình thường gặp:

~~~text
Session record:
  session_id
  account_id
  created_at
  authenticated_at
  aal_achieved
  last_activity_at
  expires_at
  revoked_at
  identity_provider_session_reference  (nếu có)

Khi xử lý request:
  - Xác thực session secret / session ID.
  - Kiểm tra signature/format nếu định dạng có yêu cầu.
  - Kiểm tra session còn tồn tại và chưa revoked.
  - Kiểm tra expiry và inactivity/reauthentication policy.
  - Kiểm tra quyền và trạng thái tài khoản cho hành động.
  - Từ chối nếu không đáp ứng bất kỳ kiểm tra bắt buộc nào.
~~~

Đây là mô hình logic, **không phải lệnh hoặc công thức để triển khai trực tiếp**. Một hệ thống dùng session stateless vẫn cần cơ chế kiểm soát thu hồi nếu yêu cầu “logout mọi thiết bị” phải có hiệu lực trước khi token hết hạn.

### 4.3. Thu hồi toàn tài khoản và xử lý đồng thời

Khi nhiều request đang chạy, cần quy tắc về **thời điểm thu hồi có hiệu lực**:

- Sau khi ghi nhận `revoked_at` hoặc tăng `session_version`, các request **bắt đầu kiểm tra sau mốc đó** không được chấp nhận phiên cũ.
- Các request nhạy cảm đang xử lý cần được thiết kế kiểm tra quyền/trạng thái phù hợp trước khi commit thay đổi; không dựa duy nhất vào việc chúng đã được cho phép ở đầu request.
- Các node/region phải nhìn thấy trạng thái thu hồi trong **độ trễ được chấp nhận và giám sát**.
- Nếu cache session quá lâu, “thu hồi ngay” trên giao diện có thể **không đồng nghĩa thực tế ngừng quyền ngay** tại mọi node.

**Không hứa khả năng cắt ngang tuyệt đối một hành động đã hoàn tất trước thời điểm thu hồi.** Mục tiêu cần được định nghĩa theo mô hình nhất quán, độ trễ và các kiểm soát giao dịch.

## 5. Vô hiệu hóa authenticator: chặn lần xác thực tương lai

**Disable/unbind/revoke authenticator** là thay đổi trạng thái của **yếu tố đã liên kết với tài khoản**. CSP/verifier không còn chấp nhận nó để tạo một **sự kiện xác thực mới**.

Ví dụ:

- Vô hiệu **TOTP seed** bị lộ hoặc không còn tin cậy.
- Gỡ số điện thoại dùng cho **SMS/voice OOB** khi SIM bị chuyển trái phép.
- Thu hồi đăng ký **push device** hoặc credential push cũ.
- Gỡ **passkey/khóa bảo mật WebAuthn** khỏi danh sách credential hợp lệ.
- Thu hồi **recovery code** đã lộ hoặc đang bị sử dụng sai.

### 5.1. Những điều vô hiệu authenticator không tự giải quyết

| Hành động | Tác động trực tiếp | Những thứ có thể vẫn tồn tại |
|---|---|---|
| Thu hồi TOTP seed | Mã sinh từ seed đó không còn tạo sự kiện MFA mới | Session cookie, refresh token, access token đã cấp |
| Gỡ khóa WebAuthn | Assertion từ credential đó bị từ chối ở lần xác thực mới | Phiên tạo trước khi gỡ khóa |
| Gỡ số SMS | Số không còn là kênh OOB của tài khoản | Phiên thiết bị khác; dữ liệu đã gửi qua SMS |
| Vô hiệu app push | Thiết bị cũ không còn được duyệt MFA | Token/phiên trước đây và những phương thức MFA khác |
| Vô hiệu toàn tài khoản | Hạn chế truy cập tùy hệ thống, thường mạnh hơn gỡ một yếu tố | Token tự chứa chưa hết hạn nếu RP/API không kiểm trạng thái tài khoản |

**Vô hiệu authenticator không phải thao tác “đăng xuất tất cả nơi đã từng dùng nó”.** Nếu tài khoản bị chiếm, thường phải kết hợp **thu hồi phiên/tokens, bảo vệ yếu tố còn lại, phục hồi tài khoản và rà soát thay đổi trái phép**.

### 5.2. Binding, revocation và phương thức dự phòng

Theo **NIST SP 800-63B-4**, CSP cần quản lý hồ sơ authenticator liên kết với tài khoản và các sự kiện vòng đời như thêm mới, mất, bị đánh cắp, xâm phạm và thu hồi. Việc liên kết authenticator mới sau khi tài khoản đã được tạo cần xác thực ở mức phù hợp và thông báo độc lập với giao dịch liên kết.

Khi thiết bị bị mất:

1. Đánh giá thiết bị/secret nào bị ảnh hưởng và khả năng kẻ khác sử dụng.
2. Thu hồi authenticator đó **tại dịch vụ/verifier**, không chỉ xóa ứng dụng trên máy.
3. Kiểm tra những phiên/token đã cấp và thu hồi theo đánh giá rủi ro.
4. Đăng ký phương thức mới bằng authenticator dự phòng đủ điều kiện hoặc **account recovery** chính thức.
5. Thông báo thay đổi, ghi nhật ký và kiểm tra các sự kiện bất thường.

**Không để người chỉ biết mật khẩu tự thêm số điện thoại/khóa mới** nhằm “phục hồi nhanh” nếu chính sách yêu cầu thêm bằng chứng. Đó có thể là đường vòng chiếm tài khoản.

### 5.3. Khác biệt giữa “disable MFA” và “disable một authenticator”

- **Disable MFA requirement:** bỏ yêu cầu đa yếu tố khỏi chính sách đăng nhập. Nếu không có biện pháp thay thế được phê duyệt, có thể hạ mức bảo vệ của nhiều phiên **trong tương lai**.
- **Disable one authenticator:** không còn chấp nhận thiết bị hoặc credential cụ thể nhưng vẫn yêu cầu **một phương thức MFA đủ điều kiện khác**.
- **Disable account:** tạm khóa hoặc vô hiệu tài khoản theo chính sách, cần đi kèm quản lý session/token đã có.

Khi một khóa mất, lựa chọn phù hợp thường là **thu hồi đúng khóa**, giữ nguyên yêu cầu MFA của tài khoản và dùng phương thức dự phòng/recovery. Không coi “xóa yếu tố bị mất” là lý do bắt buộc chuyển toàn tài khoản về password-only.

## 6. SSO/federation: một người có thể có nhiều phiên cùng lúc

Trong liên kết định danh, **OpenID Provider (OP)/IdP** xác thực người dùng, còn **Relying Party (RP)** dựa vào kết quả đó để tạo phiên riêng. Có thể có:

1. **IdP session** — trình duyệt còn đăng nhập IdP.
2. **RP A session** — ứng dụng A chấp nhận cookie riêng.
3. **RP B session** — ứng dụng B chấp nhận cookie khác.
4. **Access token/refresh token** — dùng cho API hoặc tiếp tục cấp token.
5. **Authenticator đã liên kết** — vẫn dùng để thực hiện MFA trong tương lai.

### 6.1. Vì sao logout ứng dụng A đôi khi vào lại không cần MFA?

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as RP A
    participant I as IdP / OP
    participant B as RP B
    U->>I: Xác thực MFA thành công
    I-->>U: IdP session còn hiệu lực
    U->>A: Truy cập A
    A->>I: Yêu cầu xác thực qua OIDC
    I-->>A: Kết quả đăng nhập/ID token
    A-->>U: RP A session
    U->>B: Truy cập B
    B->>I: Yêu cầu xác thực qua OIDC
    I-->>B: Kết quả từ IdP session còn hiệu lực
    B-->>U: RP B session
    U->>A: Đăng xuất A
    A-->>U: RP A session hết hiệu lực
    U->>A: Truy cập lại A
    A->>I: Đăng nhập qua IdP
    I-->>A: Có thể SSO lại nếu IdP session còn hợp lệ
~~~

**Không có lỗi bảo mật mặc định chỉ vì IdP cho SSO lại.** Đây có thể là hành vi thiết kế bình thường. Vấn đề là **ứng dụng đang hứa điều gì**: “Đăng xuất ứng dụng A” khác “Đăng xuất khỏi tất cả dịch vụ trên tất cả thiết bị”.

Đối với máy dùng chung hoặc sự cố chiếm tài khoản, chính sách có thể yêu cầu **logout IdP và lan truyền logout tới các RP**, kèm thu hồi tokens. Cần triển khai giao thức thực sự, không chỉ đổi dòng chữ trên UI.

### 6.2. Local logout, SSO logout và global revoke

| Hành động người dùng nhìn thấy | Thường ảnh hưởng | Không mặc định đảm bảo |
|---|---|---|
| **Đăng xuất khỏi A** | Phiên local RP A | IdP session, RP B, OAuth tokens |
| **Đăng xuất khỏi IdP** | Phiên tại IdP | Mọi RP session hiện có nếu không phối hợp logout |
| **Đăng xuất SSO trong một trình duyệt** | Những RP hỗ trợ giao thức logout và nhận tín hiệu | Phiên thiết bị khác hoặc app offline |
| **Đăng xuất mọi thiết bị** | Những session/token thuộc phạm vi quản trị đã triển khai | Access token tự chứa chưa hết hạn nếu API chưa kiểm trạng thái revocation |
| **Vô hiệu khóa MFA** | Bằng chứng từ khóa trong tương lai | RP session/IdP session đã tạo trước |
| **Vô hiệu tài khoản** | Khả năng truy cập tùy policy ở các hệ thống đã kiểm tra | Token/cached permissions chưa đồng bộ |

**Global logout là một mục tiêu và quy trình phân tán**, không phải một nút có bảo đảm tuyệt đối mà không cần sự hợp tác của các RP, resource servers và nền tảng thiết bị.

## 7. OIDC Logout: giao thức và giới hạn truyền trạng thái

OpenID Connect có nhiều cơ chế hỗ trợ logout; các thành phần chỉ hoạt động phối hợp nếu **IdP/OP và RP cùng hỗ trợ, được cấu hình và kiểm thử**.

### 7.1. RP-initiated logout

RP có thể khởi tạo logout tại OP thông qua cơ chế **RP-Initiated Logout** để người dùng chủ động rời phiên SSO. Thao tác này không phải API tổng quát để xóa mọi phiên mọi thiết bị. RP vẫn cần **tự hủy session local** và xác định các token/grant nào cần thu hồi theo chính sách.

### 7.2. Front-channel logout

IdP/OP phát tín hiệu logout **qua trình duyệt (user agent)** tới các RP tham gia. Điều này có thể giúp đóng phiên ở những ứng dụng liên quan, nhưng phụ thuộc điều kiện trình duyệt, tab, cookie, chính sách cross-site và kết nối.

Nếu trình duyệt không thể tải yêu cầu logout cho RP B, **RP B có thể còn session local**. Không thể chỉ dựa vào redirect trình duyệt rồi tuyên bố “mọi nơi đã đăng xuất”.

### 7.3. Back-channel logout

Trong **OpenID Connect Back-Channel Logout 1.0**, OP gửi trực tiếp yêu cầu server-to-server đến `backchannel_logout_uri` đã đăng ký của RP. Yêu cầu mang một **Logout Token** được ký, giúp RP xác định phiên cần kết thúc. Phương pháp này ít phụ thuộc trình duyệt hơn, nhưng vẫn chịu ảnh hưởng của mạng, khả năng xử lý ở RP và retry.

~~~mermaid
sequenceDiagram
    participant U as Người dùng / quản trị viên
    participant OP as OpenID Provider
    participant RA as RP A
    participant RB as RP B
    U->>OP: Yêu cầu kết thúc phiên SSO
    OP->>OP: Đánh dấu IdP session inactive
    OP->>RA: Back-channel Logout Token
    OP->>RB: Back-channel Logout Token
    RA->>RA: Xác minh token, định vị và hủy RP session
    RB->>RB: Xác minh token, định vị và hủy RP session
    RA-->>OP: Kết quả xử lý
    RB-->>OP: Kết quả xử lý
~~~

### 7.4. Logout Token phải được xác minh như một thông điệp bảo mật

Theo đặc tả OIDC back-channel, RP cần kiểm tra những điều kiện phù hợp, bao gồm:

- Chữ ký, issuer (`iss`), audience (`aud`), thời gian phát hành (`iat`), loại sự kiện logout trong `events` và các yêu cầu của đặc tả.
- Định danh phiên `sid` và/hoặc định danh chủ thể `sub` theo cách được OP và RP hỗ trợ; **không trộn `sub` của hai issuer khác nhau**.
- Chống xử lý sai hoặc lạm dụng message cũ, ví dụ xử lý lặp idempotent và chính sách replay theo đặc tả.
- Thao tác thu hồi đúng **RP session liên quan**, không hủy tùy ý phiên của người khác.
- Từ chối Logout Token không hợp lệ thay vì hành động theo bất kỳ JSON tự gửi tới endpoint.

**`sid`** giúp định vị một phiên liên quan khi được cung cấp/hỗ trợ; **`sub`** có thể định vị tất cả phiên của cùng người dùng tại RP theo ngữ cảnh `iss`. Không coi một `sid` trùng chuỗi giữa hai IdP là cùng phiên.

**Không mặc định có logout toàn cục ngay lập tức.** Nếu RP B đang ngắt kết nối, callback có thể không đến hoặc được retry; cần giám sát tỷ lệ thành công, thời gian lan truyền và chính sách xử lý khi một RP không phản hồi.

## 8. OAuth tokens: revoke khác với xóa phiên ứng dụng

OAuth thường xuất hiện cạnh OIDC nhưng có ngữ nghĩa riêng. Cần phân biệt rõ các loại token:

| Loại | Vai trò | Tác động khi muốn chấm dứt truy cập |
|---|---|---|
| **ID token** | Thông báo kết quả xác thực tới client OIDC | Không dùng như access token; xóa nó không tự hủy RP session |
| **Access token** | Cho phép resource server truy cập API theo scope/audience và thời hạn | Phải xác định token có thể bị resource server từ chối sớm hay chỉ hết hạn tự nhiên |
| **Refresh token** | Cấp token mới mà không cần người dùng đăng nhập lại ngay | Thu hồi sẽ ngăn việc cấp token mới từ grant/token đó theo chính sách |
| **RP session cookie** | Cho phép ứng dụng RP tiếp tục phiên | RP phải tự kết thúc session riêng |
| **IdP session cookie** | Cho phép OP nhận ra phiên SSO | Cần logout/terminate ở OP; không tự thu hồi API token |

### 8.1. Token revocation theo RFC 7009

**RFC 7009 — OAuth 2.0 Token Revocation** định nghĩa một endpoint để client yêu cầu Authorization Server hủy token không còn cần thiết. Tùy loại token và chính sách máy chủ, thao tác có thể ảnh hưởng token cùng grant.

Đặc biệt:

- **Revoke refresh token** thường nhằm ngăn cấp **access token mới**.
- **Access token hiện tại** có thể vẫn được resource server chấp nhận cho đến khi hết `exp` nếu nó tự xác minh token mà không hỏi trạng thái revocation.
- **Revoke access token** có ý nghĩa khi hạ tầng hỗ trợ token state, introspection hoặc cơ chế lan truyền/denylist phù hợp.
- Không được suy ra một phản hồi “revocation request accepted” nghĩa là mọi API trong hệ thống đã ngừng chấp nhận token trước đó cùng thời điểm.

**Không nhầm việc ngăn cấp token tương lai với việc ngay lập tức chặn mọi request mang token đã cấp.**

### 8.2. JWT access token tự chứa và độ trễ thu hồi

Một **JWT access token tự chứa** có thể được API xác minh bằng chữ ký, `iss`, `aud`, `exp`, scope mà **không gọi Authorization Server**. Ưu điểm là hiệu năng và tính sẵn sàng; nhược điểm là API **không tự biết** rằng tài khoản hoặc refresh token đã bị khóa sau khi access token được phát hành.

Các hướng thiết kế gồm:

- Access token sống ngắn, refresh token được quản lý/rotate/revoke phù hợp.
- Dùng **token introspection** hoặc tra trạng thái phiên/grant tại API cho tài nguyên nhạy cảm.
- Áp **denylist**, token version hoặc session version được cập nhật/phân phối nhất quán.
- Dùng cơ chế thông báo sự kiện bảo mật/thu hồi tới downstream services.
- Giới hạn độ trễ cache, diễn giải chính xác mức bảo đảm “revoke có hiệu lực trong N giây/phút” theo kiến trúc thực tế.

**Mỗi lựa chọn có đánh đổi** giữa độ trễ thu hồi, tính sẵn sàng, hiệu năng và bảo vệ dữ liệu; không có phép xóa ở một nơi làm JWT đã phát hành tự đổi nội dung.

### 8.3. Introspection theo RFC 7662

**RFC 7662** quy định cơ chế để resource server hỏi Authorization Server về **trạng thái active** của một OAuth token và metadata liên quan. Điều này giúp API từ chối token đã bị thu hồi, khi có hạ tầng và quyền truy cập tới introspection endpoint.

Nhưng cần xét:

- Cache kết quả introspection bao lâu? Cache active quá lâu làm thu hồi chậm.
- Khi endpoint lỗi, API xử lý **không xác minh được** thế nào? Tài nguyên nhạy cảm không được tự coi là active.
- Metadata có được dùng đúng audience/scope/issuer không?
- Introspection endpoint được bảo vệ khỏi bên không có quyền, tránh lộ thông tin token?

**Không coi `active = true` là bằng chứng người dùng vừa hoàn tất MFA.** Tính hợp lệ của token và **mức AAL/độ mới của xác thực** là những thuộc tính khác nhau.

### 8.4. Offline access và phạm vi thu hồi

Một số OAuth/OIDC deployments phát hành refresh token cho **offline access**, để ứng dụng tiếp tục hoạt động khi phiên trình duyệt IdP đã kết thúc. OIDC Back-Channel Logout có phân biệt refresh token có hoặc không có thuộc tính `offline_access` trong các khuyến nghị liên quan.

Vì vậy, chính sách cần nói rõ **khi nào offline grant vẫn còn hợp lệ, khi nào sự cố bảo mật yêu cầu revoke cả offline grant**. Không kết luận cứ logout một phiên web là mọi quyền offline đã bị xóa; cũng không để offline grants tồn tại trái với quy trình ứng phó tài khoản bị chiếm.

## 9. NIST: session secret, thời hạn và tái xác thực

Theo **NIST SP 800-63B-4** (bản cuối tháng 7/2025), sau một sự kiện xác thực, hệ thống có thể thiết lập **session** để tránh buộc người dùng lặp lại MFA ở từng thao tác. Tính liên tục của phiên dựa trên **session secret do session host cấp**, không phải vì OTP hoặc khóa FIDO2 được đưa vào lại ở mỗi request.

NIST nêu rõ **session không được coi ở AAL cao hơn sự kiện xác thực đã tạo nó**. Một cookie còn sống không tự có AAL3 chỉ vì tài khoản đã đăng ký khóa AAL3.

### 9.1. Những giới hạn phiên cần phân biệt

| Khái niệm | Ý nghĩa | Điều không được suy luận |
|---|---|---|
| **Overall timeout** | Giới hạn thời gian sau lần xác thực/tái xác thực thành công | Có tương tác liên tục thì được dùng vô hạn |
| **Inactivity timeout** | Giới hạn thời gian không có hoạt động được chấp nhận | Chỉ dùng đồng hồ phía client để bảo đảm |
| **Reauthentication** | Xác thực lại để xác nhận người dùng tiếp tục hiện diện/đủ mức | Nhấn “refresh” trang là MFA mới |
| **Authentication freshness** | Thời điểm xác thực thực tế đủ gần với hành động | Session cookie mới phát hành đồng nghĩa vừa có UV |
| **Session termination** | Session secret không còn được chấp nhận | Authenticator gốc bị xóa khỏi tài khoản |

**Các giới hạn trong NIST SP 800-63B-4:**

| Mức | Overall timeout | Inactivity timeout |
|---|---|---|
| **AAL1** | **SHOULD** không quá 30 ngày | Không có mức bắt buộc riêng tương đương các AAL cao hơn |
| **AAL2** | **SHOULD** không quá 24 giờ | **SHOULD** không quá 1 giờ |
| **AAL3** | **SHALL** không quá 12 giờ | **SHOULD** không quá 15 phút |

`SHALL` và `SHOULD` có giá trị chuẩn tắc khác nhau. Doanh nghiệp áp dụng khung NIST tham chiếu phải cân nhắc phạm vi yêu cầu pháp lý, rủi ro, khả năng tiếp cận và chính sách riêng; bảng tóm tắt không thay thế toàn bộ điều khoản.

Khi một timeout có hiệu lực kết thúc, ứng dụng phải **ngừng chấp nhận session** theo chính sách. Với thao tác nhạy cảm có thể yêu cầu **step-up** hoặc reauthentication mạnh hơn thời hạn thông thường.

### 9.2. Reauthentication không thay thế revocation

Yêu cầu người dùng xác thực lại khi thao tác nhạy cảm là biện pháp **freshness**. Nó không tự vô hiệu hóa một session bị đánh cắp trên thiết bị khác nếu session đó vẫn đang hợp lệ.

Tương tự, tăng yêu cầu MFA cho những lần đăng nhập mới là tốt, nhưng **không tự sửa những phiên/token đã cấp trong thời gian tài khoản bị chiếm**. Cần xem xét thu hồi phiên, token và trạng thái tài khoản một cách độc lập.

## 10. Bảng quyết định: trong tình huống nào cần thao tác nào?

| Tình huống | Logout phiên hiện tại | Revoke sessions/tokens | Disable/rebind authenticator | Biện pháp bổ sung |
|---|---|---|---|---|
| **Người dùng dùng máy chung, kết thúc công việc** | **Có** | Theo chính sách SSO/RP, ít nhất phiên dùng chung | Không cần nếu không có dấu hiệu lộ yếu tố | Xóa dữ liệu nhạy cảm đã lưu theo quy định |
| **Người dùng nhấn “Đăng xuất thiết bị lạ”** | Không nhất thiết | **Revoke phiên của thiết bị lạ** | Khi có dấu hiệu authenticator trên thiết bị bị lộ | Xem audit và thông báo |
| **Nghi session cookie bị đánh cắp** | Chỉ logout phiên đang dùng **không đủ** | **Ưu tiên revoke các phiên liên quan**, kiểm tra tokens | Chỉ khi có bằng chứng/yếu tố bị ảnh hưởng | Điều tra nguồn lộ, bảo vệ endpoint |
| **Mất khóa FIDO2, không có dấu hiệu phiên bị chiếm** | Không nhất thiết | Xem xét theo rủi ro thiết bị và phiên liên quan | **Thu hồi đúng credential khóa mất** | Đăng ký khóa mới/recovery hợp lệ |
| **TOTP seed bị chụp/sao chép** | Có thể hữu ích nhưng **không đủ** | Đánh giá revoke phiên/token nghi ngờ | **Bắt buộc rotate/revoke seed nghi lộ** | Rà soát các lần đăng nhập |
| **SIM swap, số nhận OTP bị chiếm** | Không đủ | Xem xét revoke phiên/token và hạn chế giao dịch | **Ngừng tin số bị chiếm**, rebind an toàn | Xử lý nhà mạng, recovery độc lập |
| **Nhân viên rời tổ chức** | Không đủ | Revoke phiên, grants, tokens theo phạm vi | Thu hồi authenticator/credentials thuộc tổ chức | Vô hiệu account, rút quyền ở các RP |
| **Phát hiện IdP bị xâm nhập** | Không đủ | Revoke IdP/RP sessions và tokens theo kế hoạch sự cố | Xem xét ảnh hưởng tới khóa/binding; không tự xóa bừa | Điều tra, thay khóa ký nếu cần, kiểm tra trust |
| **Đổi mật khẩu** | Tùy chính sách | Nên cân nhắc revoke phiên khác, đặc biệt khi nghi compromise | Không mặc định phải xóa mọi passkey/TOTP | Thông báo, kiểm tra dấu hiệu chiếm account |
| **Người dùng chỉ muốn thoát ứng dụng A** | **Có, tại A** | Revoke RP A session; IdP/RP khác theo lựa chọn logout | Không | Diễn đạt rõ phạm vi logout |

Đây là **ma trận thiết kế minh họa**, không phải quy tắc bắt buộc bất biến cho mọi ngành. Yêu cầu quản trị đặc quyền, pháp luật và hệ thống đang dùng có thể dẫn tới phạm vi thu hồi rộng hơn.

### 10.1. Không dùng “logout tất cả” thay cho phản ứng sự cố

Một nút “logout tất cả thiết bị” có thể chỉ thu hồi **session cookies của ứng dụng**; nó không nhất thiết:

- Thu hồi refresh token của ứng dụng di động.
- Hủy access token API còn hiệu lực.
- Gỡ passkey/TOTP đã bị kẻ gian liên kết thêm.
- Vô hiệu SSO session ở IdP.
- Đóng phiên ở các RP khác chưa hỗ trợ global logout.
- Thu hồi quyền truy cập được cấp ở một ứng dụng bên thứ ba.

Hành động khẩn cấp phải dựa trên **sơ đồ token/session/authenticator** thực tế, không dựa vào tên nút.

## 11. Runbook khi nghi tài khoản bị chiếm

Một trường hợp có dấu hiệu kẻ gian đăng nhập thành công cần xử lý nhiều đối tượng theo thứ tự quản trị rủi ro. Ví dụ quy trình:

### Giai đoạn 1 — Cô lập quyền truy cập có nguy cơ

1. Xác nhận dấu hiệu lạm dụng bằng nguồn đáng tin: IP/thiết bị lạ, thay MFA, giao dịch, cảnh báo đăng nhập.
2. Đưa tài khoản/hoạt động nhạy cảm vào trạng thái hạn chế phù hợp **tránh làm mất bằng chứng**.
3. Thu hồi **sessions và refresh tokens/grants** liên quan theo phạm vi đã xác định; ngăn tạo phiên mới trái phép.
4. Xác định access tokens có thể tiếp tục hoạt động do expiry/cache; áp biện pháp ở API như denylist/introspection nếu thiết kế hỗ trợ.
5. Nếu có federation, phát yêu cầu **IdP + RP logout** và theo dõi kết quả từng ứng dụng.
6. Giám sát các thao tác bất thường đang thực hiện; chặn giao dịch nhạy cảm chưa hoàn tất theo quy trình.

### Giai đoạn 2 — Bảo vệ các yếu tố xác thực

1. Xác định authenticator nào đã bị mất, sao chép hoặc liên kết trái phép.
2. Thu hồi **đúng authenticator không còn tin cậy**, giữ lại những authenticator vẫn đủ an toàn nếu chính sách cho phép.
3. Nếu TOTP seed bị lộ, cấp seed mới qua **binding an toàn**; chỉ xóa app trên điện thoại không đủ.
4. Nếu số SMS bị SIM swap, không gửi thêm mã tới số đó để phục hồi; dùng kênh độc lập.
5. Nếu không còn yếu tố đủ điều kiện, dùng **account recovery** theo chính sách, không password-only bypass.
6. Thông báo sự kiện thay credential và thu hồi qua kênh phù hợp.

### Giai đoạn 3 — Khôi phục và kiểm chứng

1. Reauthenticate chủ tài khoản với phương thức đủ mức.
2. Kiểm tra danh sách phiên/thiết bị, grants, RP sessions, authenticator bindings và recovery contacts.
3. Rà soát thay đổi quyền, địa chỉ nhận tin, người thụ hưởng, giao dịch và các dữ liệu nhạy cảm khác.
4. Kiểm tra session/token/credential cũ **thực sự bị từ chối** ở backend.
5. Lưu chứng cứ, hoàn thiện báo cáo incident và phân tích nguyên nhân gốc.

**Không luôn luôn disable mọi authenticator trước khi có kế hoạch recovery.** Có trường hợp không còn yếu tố nào để người dùng thật khôi phục; có trường hợp cần ngừng ngay mọi yếu tố do rủi ro nghiêm trọng. Quyết định phải gắn với bằng chứng, mức ảnh hưởng và phương án phục hồi đã được kiểm soát.

## 12. Chính sách và cơ chế kỹ thuật để tránh “thu hồi trên giấy”

### 12.1. Định danh sự kiện và đối tượng

Để thực hiện các thao tác chính xác, hệ thống cần ít nhất khả năng định vị:

~~~text
account_id              Người dùng / tài khoản
authenticator_id        Phương tiện đã được liên kết
authentication_event_id Sự kiện xác thực, AAL và timestamp
idp_session_id          Phiên tại nhà cung cấp danh tính
rp_session_id           Phiên tại từng ứng dụng
token_id / grant_id     Token hoặc quyền OAuth đã cấp
device_id               Định danh thiết bị nếu đáng tin và cần thiết
revoked_at              Mốc trạng thái vô hiệu tương ứng
reason / initiated_by   Lý do và tác nhân thực hiện
~~~

**Không dùng cùng một `session_id` cho mọi lớp** nếu hệ thống không có định nghĩa thống nhất về ánh xạ. `sid` của OIDC là opaque theo issuer; session ID nội bộ của RP có thể khác hoàn toàn.

### 12.2. Kiểm soát phiên và cookie

- Tạo session secret khó đoán bằng nguồn ngẫu nhiên mật mã.
- Sử dụng HTTPS/TLS; với cookie cần lựa chọn `Secure`, `HttpOnly`, `SameSite` và phạm vi `Path/Domain` phù hợp.
- Có kiểm soát CSRF cho các thao tác đổi trạng thái, logout và quản lý phiên.
- Xoay session ID sau bước xác thực/nâng quyền khi phù hợp để giảm session fixation.
- Enforce inactivity và overall timeout **ở server**.
- Khi revoke, ngừng chấp nhận mọi phiên/phiên bản session ID liên quan, kể cả ID còn trong thời gian chuyển đổi.
- Không để mã OTP, seed, PIN hay token thực trong URL, log, screenshot hỗ trợ hoặc analytics.

### 12.3. Kết thúc phiên và token cần tính đến tính phân tán

~~~mermaid
flowchart TD
    A["Yêu cầu revoke account/session"] --> B["Xác định phạm vi: RP, IdP, tokens, device"]
    B --> C["Ghi trạng thái revocation nguồn tin cậy"]
    C --> D["Phân phối tới các RP / resource servers"]
    D --> E{"Từng thành phần đã ngừng chấp nhận?"}
    E -->|Có| F["Ghi nghiệm thu và mốc hiệu lực"]
    E -->|Chưa / không biết| G["Retry, giới hạn truy cập nhạy cảm, cảnh báo"]
    G --> E
~~~

Nếu một RP hoặc API tạm mất kết nối, không thể chỉ ghi `revoked_at` ở IdP rồi mặc định mọi hệ thống đã xử lý. Cần mô hình delivery, retry, cache invalidation và **bằng chứng về độ trễ**. Tài nguyên đặc biệt nhạy cảm có thể yêu cầu kiểm trạng thái gần thời gian thực hoặc hủy/giới hạn thêm quyền.

### 12.4. Chính sách logout phải tránh mơ hồ

Một giao diện nên phân biệt:

- **Đăng xuất khỏi ứng dụng này.**
- **Đăng xuất khỏi hệ thống SSO trên trình duyệt này** (nếu được hỗ trợ).
- **Đăng xuất khỏi mọi thiết bị của ứng dụng này.**
- **Thu hồi những phiên và token được quản lý trên toàn hệ thống** (chức năng an ninh có điều kiện).
- **Xóa/vô hiệu một phương thức xác thực** (thao tác nhạy cảm, cần xác thực lại hoặc recovery).

Nếu tính năng không đảm bảo được phạm vi mô tả, **không dùng nhãn “đăng xuất ở mọi nơi”** khi thực tế chỉ xóa cookie hiện tại.

## 13. Các lỗi phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Xóa cookie ở trình duyệt nhưng không invalid server session | Cookie bị đánh cắp vẫn dùng được | Revoke phía server, test replay |
| Đóng tab được coi là logout bảo đảm | Phiên tồn tại trên server | Timeout server-side và logout rõ ràng |
| Logout RP A được quảng cáo là logout toàn SSO | IdP/RP B còn session, có thể SSO lại | Phân biệt scope, triển khai OIDC logout khi cần |
| Chỉ logout IdP, không gửi tín hiệu RP | RP local session tiếp tục hoạt động | Back-channel/front-channel phù hợp, theo dõi kết quả |
| Chỉ revoke refresh token rồi tuyên bố mọi API đã khóa | Access token còn hạn vẫn hoạt động | TTL ngắn, introspection/denylist, giám sát propagation |
| API chỉ kiểm chữ ký JWT, không kiểm `exp`/`aud` | Token sai phạm vi hoặc hết hạn được dùng | Xác minh toàn bộ claims và policy |
| Nhận Logout Token OIDC nhưng không xác minh chữ ký/issuer | Bị tác động bởi thông điệp giả | Kiểm tra đặc tả Logout Token trước khi hủy |
| Gỡ khóa FIDO2 rồi coi mọi session đã đóng | Kẻ có session cookie vẫn truy cập | Kết hợp revoke session/token khi rủi ro |
| Chỉ thu hồi phiên nhưng giữ TOTP seed đã lộ | Kẻ có seed đăng nhập lại được | Revoke/rotate seed và recovery hợp lệ |
| Disable MFA toàn tài khoản để thay khóa mất | Hạ bảo mật cho đăng nhập tương lai | Thu hồi đúng authenticator và bind mới |
| Không có audit cho đổi MFA và revoke | Khó điều tra, không chứng minh phạm vi | Audit tối thiểu với RBAC/retention |
| “Logout mọi nơi” nhưng token cache vẫn active nhiều giờ | Sai kỳ vọng an ninh | Xác định SLA/độ trễ thực tế và kiểm thử |
| Giữ mọi phiên khi đổi mật khẩu nghi compromise | Kẻ đang đăng nhập có thể tiếp tục | Chính sách revoke phiên/token liên quan |
| Cho logout/revoke thao tác admin không có phân quyền | Kẻ gian làm gián đoạn người dùng | Authorization, bảo vệ CSRF và audit |

## 14. Ma trận kiểm thử nghiệm thu

### 14.1. Các trường hợp bắt buộc

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T01 | Người dùng logout phiên hiện tại ở RP A | Backend RP A từ chối session cũ |
| T02 | Chỉ xóa cookie trình duyệt nhưng backend còn session | Kiểm thử báo **fail** nếu cookie bị đánh cắp vẫn được chấp nhận |
| T03 | Đóng tab khi chưa logout | Phiên không bị giả định đã thu hồi; timeout đúng policy |
| T04 | Hai tab dùng chung session, tab A logout | Request mới từ tab B không được phép |
| T05 | RP A logout nhưng IdP session còn | Tài liệu/UI phải phản ánh khả năng SSO lại |
| T06 | RP A logout nhưng RP B còn session | Không tuyên bố logout toàn hệ thống |
| T07 | Người dùng yêu cầu logout mọi thiết bị tại RP | Tất cả phiên RP trong phạm vi đã chọn bị từ chối |
| T08 | Admin revoke một session từ thiết bị lạ | Chỉ đúng session mục tiêu bị thu hồi, theo policy |
| T09 | Revoke toàn tài khoản, các node có cache | Kiểm tra thời gian lan truyền và node không nhận tín hiệu |
| T10 | OP gửi Back-Channel Logout Token hợp lệ cho RP | RP định vị và hủy đúng session |
| T11 | Logout Token sai chữ ký/issuer/audience | RP từ chối, không hủy phiên của người khác |
| T12 | Logout Token lặp/retry | Xử lý idempotent, không tạo tác động ngoài dự kiến |
| T13 | Front-channel RP B không nhận logout | Hệ thống giám sát/ghi nhận phạm vi chưa hoàn tất |
| T14 | Thu hồi refresh token | Không thể tiếp tục cấp access token mới từ token/grant bị thu hồi |
| T15 | Access token JWT cũ còn `exp` hợp lệ | Test xác định nó có bị chặn sớm hay vẫn sống đến expiry |
| T16 | API dùng introspection và token đã revoked | Phản hồi inactive hoặc bị từ chối theo chính sách |
| T17 | Introspection không khả dụng | API không tự chấp nhận token chưa được xác minh cho tài nguyên nhạy cảm |
| T18 | Vô hiệu TOTP seed | Mã TOTP từ seed cũ không tạo được lần xác thực mới |
| T19 | Vô hiệu khóa FIDO2 | Assertion mới từ credential đã gỡ bị từ chối |
| T20 | Vô hiệu yếu tố nhưng RP session cũ còn | Hệ thống nhận diện đây là **hai lớp khác nhau**; policy compromise có thể yêu cầu revoke |
| T21 | Mất thiết bị chứa session và refresh token | Thu hồi đúng phiên/token, không chỉ xóa passkey |
| T22 | SIM swap, số OOB bị chiếm | Ngừng chấp nhận authenticator đó, recovery an toàn và xem phiên liên quan |
| T23 | Người dùng vẫn có AAL1 session nhưng hành động cần AAL2 | Step-up phù hợp; không tự nâng AAL |
| T24 | Session hết overall hoặc inactivity timeout | Backend từ chối theo quy tắc áp dụng |
| T25 | Account bị vô hiệu tại IdP nhưng access token vẫn được API cache | Test xác định cửa sổ còn hiệu lực và kiểm soát bù đắp |
| T26 | Nhiều request nhạy cảm đồng thời với thao tác revoke | Không có quyết định sau revoke trái policy/không hoàn tất trái phép |
| T27 | User thêm authenticator mới rồi revoke cái cũ | Có xác thực binding đủ mức, kiểm chứng, thông báo và audit |
| T28 | Helpdesk chỉ biết thông tin cá nhân xin gỡ MFA | Không tự bypass theo yêu cầu, đi recovery chính thức |
| T29 | “Logout mọi nơi” nhưng app offline còn refresh grant | Ghi nhận rõ phạm vi và thu hồi theo chính sách |
| T30 | Kiểm tra log | Không lưu OTP, private key, refresh token hay session cookie thô |

**Giới hạn kiểm thử:** chỉ dùng tài khoản/test credentials được phép; không thử đánh cắp session của người khác. Có thể dùng cookie/token giả trong môi trường lab để chứng minh backend từ chối sau khi thu hồi.

### 14.2. Ba tình huống race condition cần kiểm tra

~~~text
R1 — Logout và request song song:
  A gửi logout.
  B đang chuẩn bị thay thông tin tài khoản.
  Mong đợi: quyết định theo thứ tự/trạng thái đã định;
            request nhạy cảm không được commit sai chính sách sau revoke.

R2 — Revoke refresh token và refresh đồng thời:
  A yêu cầu thu hồi token/grant.
  B yêu cầu dùng token đó để cấp access token mới.
  Mong đợi: hệ thống có quy tắc nguyên tử/nhất quán;
            không cấp token mới sau mốc revoke đã có hiệu lực.

R3 — Disable authenticator và MFA challenge đang chờ:
  A thu hồi credential/seed.
  B nộp OTP/assertion dùng credential đó.
  Mong đợi: verifier từ chối bằng chứng khi authenticator đã bị thu hồi,
            theo trình tự quyết định nhất quán.
~~~

Không yêu cầu mọi request đều dừng tức thì khi thao tác revoke mới **đang bắt đầu**. Cần xác định thời điểm commit, độ trễ, chính sách request đang chạy và chứng cứ thực thi để kiểm tra chính xác.

## 15. Bài tập thực hành tư duy

**Bối cảnh:** một công ty có IdP dùng MFA bằng passkey và TOTP; ba ứng dụng web RP (A, B, C), ứng dụng di động có refresh token và một API dùng JWT access token sống ngắn. Nhân viên báo bị mất điện thoại, trên đó có app TOTP, session của RP B và refresh token.

### Nhiệm vụ

1. Vẽ tất cả **authenticators, IdP/RP sessions và tokens** có thể nằm trên điện thoại hoặc liên quan tài khoản.
2. Phân biệt hậu quả khi người dùng nhấn **logout ở RP B** với **thu hồi toàn bộ phiên tại IdP**.
3. Phân biệt hậu quả khi vô hiệu **TOTP seed** với thu hồi **refresh token di động**.
4. Giải thích vì sao một JWT access token còn hạn có thể tồn tại sau khi thu hồi refresh token.
5. Chọn thứ tự ứng phó nếu điện thoại chỉ bị mất nhưng không có bằng chứng truy cập trái phép; sau đó thay đổi quyết định nếu phát hiện session hijacking.
6. Thiết kế đường liên kết authenticator mới không dùng mật khẩu đơn lẻ để gỡ MFA khi chính sách yêu cầu nhiều yếu tố.
7. Xác định cần dùng OIDC back-channel/front-channel logout trong trường hợp nào và cách nhận biết RP C chưa xử lý.
8. Đề xuất chính sách quản lý offline_access grants nếu ứng dụng di động dùng quyền truy cập ngoại tuyến.
9. Mô tả cách API có thể kiểm tra thu hồi sớm hơn `exp`, đồng thời nêu ảnh hưởng của caching.
10. Viết tiêu chí nghiệm thu cho **“đăng xuất khỏi mọi thiết bị”** với phạm vi và giới hạn rõ ràng.
11. Tạo ba test race condition tương ứng logout, revoke refresh token và disable TOTP.
12. Lập bảng thông báo và audit theo đối tượng bị thay đổi, **không lưu token/seed**.
13. Giải thích tại sao AAL của phiên phải dựa trên sự kiện xác thực và cần xem độ mới khi step-up.
14. Đề xuất phương thức dự phòng để người dùng hợp lệ có thể phục hồi sau khi mất điện thoại.
15. Phân tích vì sao **“nút Đăng xuất thành công”** không phải bằng chứng toàn hệ thống đã ngừng mọi quyền.

### Câu hỏi tự kiểm tra

- Logout một phiên và revoke mọi phiên khác nhau ở đối tượng nào?
- Nếu xóa cookie trên máy, bản sao cookie bị đánh cắp có còn dùng được không?
- Vô hiệu khóa FIDO2 có tự hủy những session đã đăng nhập bằng khóa đó trước đây không?
- IdP session có thể tiếp tục sau khi RP A logout không?
- Vì sao RP B có thể còn session sau khi IdP logout?
- Front-channel và back-channel logout khác nhau ở đường truyền nào?
- Logout Token OIDC phải kiểm chứng những thông tin nào trước khi hành động?
- Refresh token bị thu hồi có đảm bảo access token đã cấp hết hiệu lực tức thì không?
- API dùng JWT offline verification có biết token đã bị thu hồi không?
- Tại sao account recovery khác với vô hiệu hóa một authenticator?
- AAL của session có được cao hơn lần xác thực khởi tạo session không?
- Với tài khoản bị chiếm, vì sao phải xét **cả session, token, yếu tố MFA và quyền**?

**Tiêu chí đạt:** người học chỉ ra được chính xác **đối tượng, phạm vi và giới hạn** của logout, session/token revocation và authenticator revocation; hiểu RP/IdP SSO logout, JWT/offline access, các rủi ro lan truyền và có thể đề xuất phương án ứng phó cùng bài kiểm thử.

## 16. Tổng kết và nguồn tham khảo

**Ba khái niệm phải luôn được giữ riêng:**

- **Logout** là yêu cầu kết thúc phiên đang dùng, thường từ người dùng và có phạm vi local hoặc SSO được xác định.
- **Session/token revocation** làm các quyền truy cập đã cấp không còn hợp lệ theo cơ chế và độ trễ đã triển khai.
- **Authenticator revocation** ngăn một phương thức/credential bị mất hoặc bị xâm phạm được dùng trong **các sự kiện xác thực tương lai**.

Đối với một sự cố chiếm tài khoản, thường **cần kết hợp nhiều thao tác**. Một RP logout không mặc định hủy IdP session, một refresh token bị thu hồi không mặc định chặn JWT access token đã cấp, và một khóa MFA bị gỡ không mặc định hủy session cookie của người đăng nhập từ trước.

**Các nguồn tiêu chuẩn và hướng dẫn chính thức:**

- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session secret, logout, reauthentication và thời hạn phiên.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): quản lý binding, mất, xâm phạm và thu hồi authenticator.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 và mức bảo đảm thực tế.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): bảo đảm liên kết IdP/RP và quản lý phiên federation.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): logout server-side, timeout, cookie và session fixation.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): logout do RP khởi tạo.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): thông báo logout qua trình duyệt.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Token và hủy phiên RP qua kênh server-to-server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): cơ chế thu hồi access/refresh tokens và grant liên quan.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): kiểm tra trạng thái active của token tại resource server.

