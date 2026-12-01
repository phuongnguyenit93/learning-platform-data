# Tích hợp MFA cho ứng dụng cũ không hỗ trợ giao thức xác thực hiện đại

## 1. Bài toán: ứng dụng vẫn chạy nhưng cơ chế đăng nhập đã lạc hậu

Một doanh nghiệp có ứng dụng quản lý hồ sơ chỉ hỗ trợ **tài khoản nội bộ và mật khẩu**. Ứng dụng vẫn đáp ứng nghiệp vụ, nhưng không biết OpenID Connect (OIDC), SAML hoặc WebAuthn, cũng không có giao diện để thêm yếu tố xác thực thứ hai. Doanh nghiệp muốn bắt buộc MFA mà không thể thay ứng dụng ngay.

Một phương án là đặt **cổng truy cập có xác thực (identity-aware proxy)** phía trước. Người dùng đăng nhập vào cổng bằng phương thức MFA đáp ứng chính sách, rồi mới được gửi yêu cầu đến ứng dụng. Phương án này có ích, nhưng một cấu hình sai có thể chỉ tạo ra *màn hình MFA trang trí*: nếu máy chủ ứng dụng vẫn truy cập trực tiếp được từ mạng khác hoặc đường API cũ, kẻ tấn công có thể bỏ qua cổng.

Đây là bài thuộc chương **Tích hợp hệ thống định danh** của kiến thức **xác thực đa yếu tố (MFA)** nói chung, không gắn với ngôn ngữ lập trình, hệ điều hành hoặc một nhà cung cấp cụ thể.

**Mục tiêu học tập:**

- Nhận diện ứng dụng “legacy” thiếu hỗ trợ xác thực hiện đại và các đường truy cập thực tế.
- So sánh reverse proxy, cổng SSO, ZTNA/VPN, RADIUS, PAM/jump host, agent và nâng cấp ứng dụng.
- Thiết kế **điểm cưỡng chế chính sách** không thể đi vòng và ràng buộc đúng danh tính người dùng.
- Phân biệt MFA ở cổng mạng với **MFA cho danh tính và quyền của ứng dụng**.
- Xử lý phiên, cookie, tài khoản dịch vụ, đăng xuất, khôi phục và sự cố nhà cung cấp danh tính.
- Lập kế hoạch triển khai theo giai đoạn và ma trận kiểm thử chống bypass.

> **Luận điểm chính:** không bắt buộc mọi ứng dụng cũ phải tự nói OIDC hoặc SAML mới có thể được bảo vệ bằng MFA. Nhưng **mọi đường dẫn tới tài nguyên cần bảo vệ** phải đi qua cơ chế cưỡng chế đáng tin, và **người dùng đã xác thực** phải được liên kết với **quyền truy cập thực tế** một cách chính xác.

## 2. “Không hỗ trợ giao thức hiện đại” có thể có nhiều nghĩa

Ứng dụng cũ không phải một loại duy nhất. Có thể là:

| Loại hệ thống | Cách xác thực hiện tại | Hạn chế tích hợp |
| --- | --- | --- |
| Website nội bộ | Form đăng nhập riêng, cookie phiên | Không có OIDC/SAML, không nhận identity header hay token. |
| Website dùng HTTP Basic hoặc Integrated Authentication | Mật khẩu, NTLM/Kerberos qua trình duyệt | Có thể tích hợp qua proxy hoặc delegation, nhưng phải xác minh kỹ đường đi và quyền. |
| Ứng dụng desktop (*thick client*) | Giao thức TCP riêng, kết nối trực tiếp server | HTTP reverse proxy không áp dụng nếu lưu lượng không phải HTTP. |
| VPN hoặc thiết bị mạng đời cũ | RADIUS/PAP/CHAP hoặc cơ chế nhà sản xuất | Một số client không hỗ trợ challenge hoặc hiển thị yêu cầu MFA. |
| RDP/SSH và giao diện quản trị | Đăng nhập hệ điều hành/host | Cần chính sách xác thực ở gateway, PAM hoặc host; không thể chỉ gắn form web ngoài. |
| API hoặc tích hợp chạy nền | API key, mật khẩu kỹ thuật, client certificate | Không có người dùng để nhập OTP tương tác; cần mô hình xác thực workload. |
| Dịch vụ email/giao thức cũ | IMAP, POP, SMTP AUTH hoặc cơ chế mật khẩu cũ | Có thể không hỗ trợ MFA tương tác; cần giao thức thay thế hoặc chặn đường yếu. |

**LDAP, Kerberos, RADIUS hay một kết nối TLS không tự là MFA.** Chúng có thể tham gia định danh/xác thực hoặc vận chuyển bằng chứng, nhưng phải xác định **yếu tố nào thực sự được xác minh** và **dịch vụ nào cưỡng chế quyết định**.

Trước khi chọn giải pháp, phải biết ít nhất: ứng dụng là **web hay non-web**, người dùng đăng nhập ở đâu, có các API/đường truy cập phụ nào, ứng dụng có nhận danh tính từ bên ngoài không, cơ chế quyền nội bộ hoạt động ra sao, và có thể chặn truy cập trực tiếp tới server gốc hay không.

## 3. Ranh giới tin cậy: MFA phải chặn đường nào?

Một kiến trúc điển hình có các vai trò:

- **Người dùng và thiết bị:** tạo yêu cầu truy cập, thực hiện xác thực.
- **IdP / dịch vụ MFA:** xác minh danh tính và các yếu tố, phát kết quả có ngữ cảnh xác thực.
- **PEP (Policy Enforcement Point):** cổng/proxy/gateway chặn hoặc cho phép lưu lượng theo kết quả chính sách.
- **PDP (Policy Decision Point):** thành phần quyết định yêu cầu mức xác thực, điều kiện thiết bị/ngữ cảnh và quyền.
- **Ứng dụng gốc (origin):** xử lý nghiệp vụ, có thể vẫn không hiểu MFA.
- **Kho danh tính/quyền:** ánh xạ tài khoản, trạng thái người dùng và nhóm quyền.

```mermaid
flowchart LR
    U["Người dùng"] --> P["Identity-aware proxy / gateway (PEP)"]
    P <-->|"Xác thực MFA và ngữ cảnh"| I["IdP / MFA"]
    P -->|"Đường được kiểm soát"| A["Ứng dụng legacy"]
    D["Truy cập trực tiếp từ mạng khác"] -.->|"Phải bị chặn"| A
    P --> L["Audit / policy"]
    A --> R["Dữ liệu nghiệp vụ"]
```

**Điểm cưỡng chế** chỉ bảo vệ được tài nguyên nếu **mọi đường có thể dùng để truy cập chức năng đó** đều buộc đi qua nó hoặc một cơ chế kiểm soát tương đương.

Ví dụ việc khóa URL `https://legacy.example.test` sau proxy là chưa đủ nếu:

- Server origin vẫn mở cổng HTTP khác cho máy nội bộ.
- API ở `/api`, WebSocket, đường tải tệp hoặc tác vụ quản trị đi theo tuyến khác.
- Máy trạm kết nối thẳng bằng địa chỉ IP.
- Có tài khoản kỹ thuật hoặc giao thức cũ bypass proxy.
- Mạng VPN cho truy cập trực tiếp origin sau một lần đăng nhập yếu.
- Reverse proxy chỉ kiểm tra lúc vào trang chủ, không kiểm tra các endpoint quan trọng.

**MFA ở lớp mạng không tự thay thế phân quyền ứng dụng.** Một người vào được VPN bằng MFA không có nghĩa họ được phép xem toàn bộ dữ liệu của tất cả người dùng trên mạng đó.

## 4. Kiểm kê trước triển khai: tìm toàn bộ đường đi vòng

Bước đầu không phải “cài một plugin OTP”, mà là **kiểm kê kiến trúc xác thực và tài nguyên**.

| Câu hỏi | Ví dụ bằng chứng cần xác nhận | Quyết định ảnh hưởng |
| --- | --- | --- |
| Ai là người sử dụng? | Nhân viên, quản trị viên, đối tác, API tự động. | Cơ chế MFA tương tác hay workload identity. |
| Có bao nhiêu giao diện? | Browser, mobile, thick client, REST API, RDP. | Phải có PEP tương ứng cho từng đường. |
| Origin nghe ở đâu? | DNS, IP, port, subnet, NAT, ingress, VPN. | Có thể chặn direct access không? |
| Ứng dụng đăng nhập ra sao? | Form local, Basic, LDAP bind, Kerberos, chứng thư. | Proxy có chuyển danh tính vào đúng phiên ứng dụng không? |
| Ai quản lý quyền? | Database user, nhóm directory, role trong app. | Cần ánh xạ IdP ↔ tài khoản legacy nào? |
| Có tài khoản chung? | Một tài khoản dịch vụ được nhiều người dùng. | Khó truy vết/phân quyền cá nhân; không được bỏ qua. |
| Phiên tồn tại bao lâu? | Cookie, session store, token API, remember-device. | Có thu hồi/step-up được sau thay đổi bảo mật không? |
| Có yêu cầu mức mạnh? | Quản trị, thay quyền, duyệt thanh toán. | MFA bất kỳ hay phải chống phishing/reauthentication? |
| Khi IdP không hoạt động? | Sự cố mạng/nhà cung cấp, mất thiết bị. | Phương thức dự phòng và fail-closed thế nào? |

Không tự kết luận hệ thống bảo vệ đủ chỉ vì **đã có MFA ở VPN**. Người dùng sau VPN có thể truy cập nhiều tài nguyên khác nhau; quyền tối thiểu và xác minh từng truy cập vẫn cần được thiết kế.

## 5. Các mô hình tích hợp và phạm vi phù hợp

| Phương án | Thích hợp khi | Điểm mạnh | Giới hạn và rủi ro |
| --- | --- | --- | --- |
| **Nâng cấp/thay ứng dụng** để hỗ trợ OIDC/SAML | Có thể sửa sản phẩm hoặc chuyển sang bản mới. | Identity và session được xử lý trực tiếp; dễ áp step-up ở mức thao tác. | Chi phí, tương thích và kế hoạch di trú. |
| **Identity-aware reverse proxy / SSO gateway** | Ứng dụng web truy cập HTTP(S), origin có thể cô lập. | Chặn truy cập trước origin, tận dụng IdP và MFA hiện có. | Direct-origin bypass, giả mạo header, rủi ro phiên và mapping tài khoản. |
| **Application publishing / ZTNA gateway** | Ứng dụng nội bộ cần truy cập từ xa theo danh tính/thiết bị. | Thu hẹp mạng công khai, kiểm soát tuyến và policy. | Không tự xác minh quyền nghiệp vụ bên trong app; khó với giao thức đặc thù. |
| **VPN + MFA** | Cần bảo vệ truy cập mạng đến hệ thống legacy. | Bảo vệ lối vào mạng, có thể triển khai tương đối nhanh. | Sau khi kết nối, ứng dụng vẫn có thể yêu cầu mật khẩu cũ; phạm vi mạng quá rộng tạo rủi ro. |
| **RADIUS MFA bridge** | Thiết bị/VPN/ứng dụng hỗ trợ RADIUS và chuỗi challenge tương thích. | Có thể bổ sung xác thực thứ hai vào điểm tích hợp sẵn. | Chế độ client và giao thức khác nhau; không mặc nhiên hỗ trợ push/challenge hoặc chống phishing. |
| **PAM / bastion / jump host / VDI** | RDP, SSH, quản trị host và ứng dụng desktop khó tích hợp. | Đặt MFA trước phiên quản trị, có thể giới hạn/lưu vết phiên. | Phải chặn đường truy cập host trực tiếp; tài khoản trên host vẫn cần quản trị. |
| **Agent hoặc connector được hỗ trợ** | Hệ điều hành/ứng dụng có điểm móc xác thực được nhà sản xuất duy trì. | Có thể kiểm soát trực tiếp giao diện đăng nhập. | Phụ thuộc bản cập nhật, lifecycle agent, tương thích khi lỗi. |
| **Giải pháp bọc tùy biến** | Không còn phương án chuẩn, app có điểm tích hợp rõ. | Linh hoạt cho trường hợp đặc biệt. | Dễ tạo lỗi bảo mật, khó kiểm toán/bảo trì; cần review và test sâu. |

Ưu tiên **hỗ trợ native hoặc giao thức chuẩn** khi khả thi. Một gateway là **kiểm soát bù trừ** hữu ích, nhưng không biến một giao thức có thiết kế cũ thành giao thức hiện đại, không tự khắc phục mọi thiếu sót của ứng dụng.

## 6. Phương án web: identity-aware reverse proxy

Đối với website legacy, một cách triển khai thường gặp là đặt reverse proxy tại lối vào duy nhất, tích hợp proxy với IdP. Luồng tham khảo:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Reverse proxy / PEP
    participant I as IdP / MFA
    participant O as Legacy origin
    U->>P: Mở ứng dụng legacy
    P->>P: Kiểm tra session và policy
    alt Chưa đủ xác thực
        P->>I: Chuyển đến luồng OIDC/SAML phù hợp
        I->>U: Yêu cầu MFA
        U-->>I: Bằng chứng xác thực
        I-->>P: Kết quả đăng nhập đã bảo vệ
        P->>P: Kiểm tra issuer, signature, audience, ngữ cảnh và freshness
    end
    P->>P: Quyết định quyền tới ứng dụng
    P->>O: Chuyển request qua đường chỉ proxy được phép
    O-->>P: Dữ liệu / phiên ứng dụng
    P-->>U: Trả phản hồi
```

### 6.1. Ba yêu cầu bắt buộc

**Thứ nhất – Không có đường đi thẳng tới origin.** Chặn truy cập vào server bằng firewall, security group, routing, private network hoặc biện pháp tương đương. Origin chỉ nhận kết nối từ proxy/connector được ủy quyền (và các đường quản trị riêng đã được bảo vệ). Không coi việc ẩn IP trong DNS là một tường lửa.

**Thứ hai – Proxy xác minh đầy đủ kết quả IdP.** Đối với OIDC, cần kiểm tra chữ ký, issuer, audience, ràng buộc giao dịch và ngữ cảnh `acr`/`amr`/`auth_time` khi policy yêu cầu. Với SAML, kiểm tra chữ ký đúng phần dữ liệu, issuer, audience, thời hạn, recipient và ngữ cảnh. **Có một token không đồng nghĩa đã đạt MFA cần thiết**.

**Thứ ba – Danh tính được truyền đến origin một cách đáng tin.** Nếu origin nhận HTTP header chứa username, phải xóa/ghi đè mọi header danh tính từ client, bảo vệ đường proxy–origin và chỉ cho origin tin header đến từ proxy đã xác thực.

### 6.2. Không tin header do client tự gửi

Ví dụ origin được cấu hình đọc `X-Authenticated-User`. Nếu người dùng ngoài Internet có thể gửi header:

```http
GET /admin HTTP/1.1
Host: legacy.example.test
X-Authenticated-User: administrator
```

và origin chấp nhận, attacker có thể **tự khai là quản trị viên**. Khắc phục không chỉ là “đặt header mới ở proxy”:

1. Loại bỏ **mọi header danh tính có thể do client điều khiển** ở ranh giới proxy.
2. Chỉ sinh thông tin danh tính từ **kết quả xác thực đã xác minh**.
3. Chặn direct access và chỉ nhận traffic từ thành phần được tin cậy, bảo vệ kết nối nội bộ (ví dụ TLS/mTLS khi phù hợp).
4. Dùng danh tính bất biến/ID nội bộ tin cậy để ánh xạ, không chỉ tên hiển thị hay email có thể đổi.
5. Nếu sử dụng **assertion có chữ ký hoặc token nội bộ**, origin phải kiểm tra issuer/audience, thời hạn và nguồn phù hợp; không chỉ base64-decode rồi tin.
6. Áp phân quyền thật tại origin hoặc tại PEP được thiết kế để bao phủ đầy đủ chức năng.

**Không phải ứng dụng legacy nào cũng có hỗ trợ nhận identity header.** Nếu nó vẫn đòi mật khẩu local sau proxy, đừng tuyên bố đã tích hợp SSO danh tính chỉ vì người dùng đi qua MFA trước khi thấy form cũ.

### 6.3. “Proxy xác thực” khác “proxy đăng nhập hộ”

Một số sản phẩm gateway có thể chuyển danh tính vào origin bằng header, cơ chế Integrated Authentication hay delegation theo cơ sở được hỗ trợ. Một số khác chỉ kiểm tra ở cổng rồi để người dùng đăng nhập **lần nữa bằng tài khoản legacy**.

Hai trường hợp cần đánh giá khác nhau:

- **Có identity propagation an toàn:** origin thực sự gắn hành động với đúng tài khoản; có thể audit và phân quyền từng người.
- **Chỉ có lớp MFA ở cửa trước:** proxy kiểm soát truy cập origin, nhưng login và quyền nội bộ vẫn phụ thuộc cơ chế cũ. Đây có thể là giải pháp chuyển tiếp; vẫn cần xử lý mật khẩu cũ, session và đường bypass.

Hạn chế dùng **một tài khoản chung ở origin** chỉ vì gateway đã biết người dùng. Nếu nhiều người được ánh xạ vào một tài khoản chung, audit và phân quyền theo cá nhân có thể mất ý nghĩa. Trường hợp bắt buộc phải dùng tài khoản kỹ thuật cần phạm vi, quản lý bí mật, giám sát và cơ chế nhận diện hành động riêng.

## 7. Ứng dụng dùng Windows/Kerberos hoặc cơ chế delegation

Một số ứng dụng nội bộ đã hỗ trợ Integrated Windows Authentication hoặc Kerberos nhưng không có OIDC/SAML. Gateway/proxy tương thích có thể:

1. Xác thực người dùng bằng MFA ở IdP.
2. Ánh xạ người dùng với danh tính directory đáng tin.
3. Dùng **delegation được giới hạn** để trình bày danh tính với dịch vụ legacy, nếu hạ tầng Kerberos và ứng dụng cho phép.

Cơ chế như **Kerberos constrained delegation (KCD)** có yêu cầu về SPN, danh tính dịch vụ, giới hạn delegation, trust và cấu hình môi trường. Đây là **một lựa chọn tùy nền tảng**, không phải khả năng tự động của mọi proxy hoặc mọi ứng dụng NTLM.

Các giới hạn cần nhớ:

- KCD không có nghĩa thẻ Kerberos tự là một yếu tố MFA; **MFA được cưỡng chế ở gateway/IdP**, còn delegation là cơ chế đưa danh tính vào backend.
- Không cho delegation không giới hạn đến mọi dịch vụ.
- Chặn đường trực tiếp tới tài nguyên nếu nó cho phép đăng nhập không qua MFA.
- Kiểm tra ánh xạ principal, quyền của service account, lỗi khi proxy fallback và dấu vết kiểm toán.
- Không chuyển mật khẩu người dùng dưới dạng plaintext qua thành phần trung gian chỉ để “giả lập SSO”.

Khi hệ thống không hỗ trợ delegation an toàn, hãy coi việc nhập lại mật khẩu ở origin là một **hạn chế còn tồn tại**, không sửa bằng cách lưu mật khẩu của mọi người dùng tại proxy.

## 8. Ứng dụng non-web và giao thức đời cũ

Không thể áp một HTTP reverse proxy cho mọi chương trình. Một phần mềm desktop gửi gói TCP riêng hoặc giao thức RDP cần **điểm cưỡng chế tương ứng**.

### 8.1. RADIUS và thiết bị mạng/VPN

Một số gateway hoặc thiết bị hỗ trợ RADIUS để hỏi máy chủ xác thực. Có thể tích hợp dịch vụ MFA tại **RADIUS server/bridge**; nhưng phải kiểm tra kỹ:

- Thiết bị có hỗ trợ `Access-Challenge` và quy trình thử thách nhiều bước không?
- Nó gửi thông tin ở dạng PAP/CHAP/EAP nào; MFA adapter thực sự hỗ trợ chế độ đó không?
- Có chấp nhận push approval, OTP nối mật khẩu hoặc challenge tương tác không?
- Timeout/retry có gây nhiều push hoặc vô tình cho phép fail-open không?
- Kết nối RADIUS và bí mật chia sẻ được bảo vệ như thế nào? Với mô hình mới, cân nhắc bảo vệ kênh và giải pháp phù hợp thay vì tin cậy mạng nội bộ tuyệt đối.
- Có đường xác thực local trên thiết bị bypass RADIUS không?

**RADIUS `Access-Accept` không tự chứng minh có MFA**. Nó chỉ là quyết định của server xác thực theo cấu hình thực tế; phải chứng minh adapter đã kiểm tra phương thức thứ hai phù hợp cho đúng người dùng và đúng phiên.

### 8.2. RDP/SSH và phiên quản trị

Có thể đặt **bastion/PAM/remote desktop gateway** trước server legacy và yêu cầu MFA tại cổng.

Nhưng phải tiếp tục kiểm tra:

- Người dùng có truy cập thẳng cổng RDP/SSH của host từ mạng khác không?
- Backend dùng tài khoản riêng hay tài khoản chung? Ai chịu trách nhiệm audit lệnh/tác vụ?
- Phiên mở trước khi revoke tài khoản có còn hoạt động?
- Tài khoản đặc quyền và phương thức khôi phục có đáp ứng chính sách mạnh?
- Có cơ chế session recording/command controls phù hợp quyền riêng tư và rủi ro không?

MFA tại jump host **không tự thay thế** cập nhật bảo mật, giới hạn quyền hoặc cấu hình xác thực trên từng host.

### 8.3. Ứng dụng dùng tài khoản máy–máy

Một dịch vụ chạy theo lịch không thể bấm nút push hoặc nhập OTP như người dùng. Không dùng **mã OTP tự động lưu cứng** hay “tài khoản kỹ thuật được miễn MFA vô thời hạn” mà không kiểm soát.

Hãy tách danh tính con người và **workload identity**:

- Khóa/chứng thư hoặc giao thức client authentication phù hợp.
- Quản lý vòng đời credential, rotation và thu hồi.
- Giới hạn quyền, nguồn gọi và tài nguyên được phép.
- Ghi audit riêng cho hoạt động tự động và tương tác.
- Không cấp quyền quản trị người dùng rộng cho service account.

Đối với giao thức như IMAP/POP/SMTP AUTH chỉ chấp nhận mật khẩu, cách an toàn dài hạn thường là **chuyển sang cơ chế hiện đại được hỗ trợ** hoặc hạn chế/loại bỏ đường yếu. Đặt MFA ở webmail không tự bảo vệ một client cũ vẫn có thể đăng nhập bằng mật khẩu qua giao thức khác.

## 9. Ánh xạ danh tính IdP sang tài khoản của ứng dụng cũ

Một proxy có thể biết người dùng là `idp-user-271` nhưng ứng dụng legacy chỉ biết `nvan`. Nếu ánh xạ sai, người dùng đã qua MFA đúng vẫn có thể vào **tài khoản khác** hoặc nhận quyền quá rộng.

| Dữ liệu | Điều cần kiểm tra | Hậu quả nếu bỏ sót |
| --- | --- | --- |
| **Issuer / IdP** | Chỉ tin nhà phát hành được cấu hình. | Token từ IdP khác được chấp nhận nhầm. |
| **Subject ổn định** | OIDC dùng cặp `(iss, sub)`; SAML dùng định danh theo profile đáng tin. | Trùng tên, đổi email hoặc gộp tài khoản sai. |
| **Tài khoản legacy** | Ánh xạ duy nhất tới danh tính đã xác thực. | Người A nhận quyền của B. |
| **Trạng thái tài khoản** | Đang hoạt động, chưa bị vô hiệu hoặc chấm dứt quyền. | Người nghỉ việc vẫn còn quyền ở backend. |
| **Vai trò/nhóm** | Mapping từ nguồn có thẩm quyền và kiểm tra quyền tại tài nguyên. | MFA thành công bị nhầm là quyền quản trị. |
| **Vòng đời** | Phân quyền, thay vai trò, rời tổ chức, thu hồi session. | Quyền và phiên cũ tồn tại sau khi thay đổi. |

**Không dùng email làm khóa định danh toàn cục mặc định**: email có thể đổi, được cấp lại hoặc trùng giữa các issuer. Quy trình mapping phải được quản trị, có audit và cơ chế xử lý xung đột.

### 9.1. Provisioning khác authentication

Đăng nhập bằng MFA trả lời “người này đã được xác thực thế nào?”. Provisioning/deprovisioning trả lời “người đó có **tài khoản và quyền gì** trong ứng dụng?”. Nếu ứng dụng không hỗ trợ SCIM hoặc API đồng bộ, cần quy trình quản lý vòng đời phù hợp và đối soát định kỳ:

- Không để tài khoản mồ côi khi nhân viên nghỉ việc.
- Không cấp role từ thuộc tính người dùng có thể tự sửa.
- Không tự động nâng quyền vì tên nhóm của IdP giống tên role của ứng dụng.
- Không bỏ qua lỗi đồng bộ tài khoản/quyền khi vẫn cho đăng nhập.
- Khi một tài khoản có nhiều định danh, xác định rõ ai được phép liên kết/huỷ liên kết.

### 9.2. Nếu origin chỉ chấp nhận tài khoản chung

Gateway có thể biết ai mở ứng dụng, nhưng nếu tất cả người dùng vào origin bằng một shared account:

- Audit của gateway có thể ghi **ai kết nối, khi nào**, nhưng log nghiệp vụ ở origin có thể không xác định **ai sửa hồ sơ nào**.
- Quyền per-user bên trong app không tự có, dù gateway đã xác thực từng người.
- Không thể khẳng định mức bảo vệ của từng giao dịch được giữ nguyên nếu backend cho tài khoản chung thực hiện mọi hành động.

Với ứng dụng nhạy cảm, đây là **giới hạn cần ghi nhận và khắc phục bằng cải tiến quyền/kiến trúc**, không phải chỉ bằng thêm OTP tại cổng.

## 10. Mức bảo đảm và step-up khi proxy thay mặt ứng dụng

MFA không đơn giản là hai màn hình. Một tài nguyên có thể yêu cầu đồng thời:

- **Mức bảo đảm xác thực (AAL)** phù hợp.
- **Khả năng chống phishing** khi rủi ro cao, không chỉ OTP có thể bị relay.
- **Độ mới của lần xác thực**, ví dụ trước khi đổi quyền quản trị.
- Điều kiện thiết bị, nguồn kết nối hoặc rủi ro nếu chính sách có quy định.
- Quyền được cấp cho **đúng danh tính**.

Gateway dùng OIDC có thể kiểm tra `acr`, `amr`, `auth_time` theo hợp đồng IdP. Với SAML có thể kiểm tra `AuthnContext` và `AuthnInstant`. Phải tin **kết quả xác thực đã được xác minh** chứ không chỉ tin việc gateway từng yêu cầu phương thức mạnh.

| Hành động | Chính sách minh họa | Điều kiện tại PEP và backend |
| --- | --- | --- |
| Xem dữ liệu ít nhạy cảm | Phiên đạt policy cho nhân viên. | Cổng kiểm tra phiên, app kiểm tra quyền. |
| Xem dữ liệu khách hàng | MFA theo mức bảo đảm đã đánh giá. | Đúng authenticator và tài khoản được ủy quyền. |
| Thay vai trò quản trị | MFA **chống phishing**, xác thực lại đủ mới. | Không cho phương thức yếu hơn hoặc phiên quá cũ cấp quyền. |
| Phê duyệt giao dịch quan trọng | Xác thực mạnh và, khi cần, ràng buộc giao dịch. | MFA lúc mở cổng không tự là bằng chứng đã duyệt giao dịch. |

### 10.1. Giới hạn step-up ở ứng dụng không hiểu nghiệp vụ

Nếu mọi thao tác đều đi qua một URL hoặc giao thức không biểu diễn rõ hành động, gateway **không thể luôn phân biệt** “xem hồ sơ” và “chuyển tiền”. Khi đó cần:

1. Áp mức mạnh cho **toàn bộ phiên/ứng dụng**; hoặc
2. Sửa ứng dụng để cung cấp điểm step-up ở hành động quan trọng; hoặc
3. Hạn chế chức năng nguy cơ cao cho đến khi nâng cấp.

Không nên quảng cáo rằng MFA tại gateway đã bảo vệ từng hành động nhạy cảm nếu gateway **không nhìn thấy hoặc không kiểm soát được** hành động đó.

### 10.2. MFA ở VPN không tự thay chính sách ứng dụng

MFA có thể chứng minh người được vào mạng, nhưng ứng dụng phía sau vẫn có thể chấp nhận tài khoản legacy riêng, cookie cũ, hoặc quyền chung. Cần đánh giá **đường chuyển danh tính và chính sách quyền ở ứng dụng**, thay vì coi mọi người trong VPN đều được truy cập mọi dịch vụ.

## 11. Session, cookie và token sau xác thực tại gateway

Một người dùng có thể có **ba phiên khác nhau**:

```text
IdP session (SSO)
    |
    +-- Proxy/gateway session (đã kiểm tra MFA và policy)
            |
            +-- Legacy application session (cookie, server state)
```

Các phiên không nhất thiết hết hạn hoặc bị thu hồi cùng lúc. Vì vậy:

- Cookie gateway cần `Secure`, `HttpOnly` và `SameSite` thích hợp, kèm bảo vệ CSRF khi cần.
- Thay session ID sau khi xác thực/nâng mức nếu không sẽ tạo nguy cơ **session fixation**.
- Kiểm tra policy ở mọi đường request, kể cả API, file download, deep link và WebSocket upgrade.
- Quản lý thời gian sống và reauthentication theo mức bảo đảm của tài nguyên.
- Khi logout hoặc tài khoản bị vô hiệu, xác định rõ **IdP session, gateway session và origin session** nào phải thu hồi.
- Không để cookie hoặc identity header từ client tự khai mức MFA.
- Tránh ghi session ID, access/refresh token vào log và analytics.

### 11.1. JWT tự chứa và giới hạn thu hồi

Một JWT còn hạn có thể vẫn được resource server chấp nhận nếu API chỉ kiểm tra chữ ký và `exp` mà không hỏi trạng thái phiên. Vì vậy **xóa authenticator** hoặc **logout ở IdP** không tự bảo đảm chặn mọi token đã cấp.

Thiết kế tùy mức rủi ro có thể dùng token ngắn hạn, introspection, denylist hoặc kiểm tra phiên theo chính sách. Cần biết rõ **khoảng thời gian tối đa token có thể còn hợp lệ sau thu hồi**.

### 11.2. Backend còn màn hình login riêng

Nếu ứng dụng legacy không hỗ trợ nhận danh tính từ gateway, người dùng có thể cần đăng nhập hai lần. Đây là một **giới hạn của tích hợp**, không phải một dạng SSO hoàn chỉnh. Phải tiếp tục bảo vệ mật khẩu, phân quyền và session của app cũ; không ghi nhớ mật khẩu người dùng tại proxy chỉ để tạo cảm giác “một lần đăng nhập”.

## 12. Mô hình đe dọa của giải pháp bọc MFA

| Mối đe dọa | Lỗi thiết kế thường gặp | Biện pháp |
| --- | --- | --- |
| **Direct-origin bypass** | IP/cổng gốc vẫn mở qua VPN hoặc mạng khác. | Cô lập origin, chặn đường trực tiếp và thử mọi ingress. |
| **API/đường phụ không được bảo vệ** | Rule chỉ bao phủ trang chủ, bỏ `/api`, tải file, WebSocket. | Phân tích và áp policy cho toàn bộ route/protocol. |
| **Header spoofing** | Backend tin `X-User` do client gửi. | Strip/overwrite, kết nối proxy–origin tin cậy, xác minh identity. |
| **Sai ánh xạ tài khoản** | Mapping theo tên/email dễ thay đổi. | Issuer+subject/định danh ổn định và quản lý quyền. |
| **Tài khoản dùng chung** | Proxy biết người dùng, origin chỉ thấy một admin. | Loại bỏ shared admin hoặc ghi rõ giới hạn và đổi kiến trúc. |
| **Phương thức dự phòng yếu** | Dùng SMS/mật khẩu cũ thay cơ chế đòi chống phishing. | Policy floor theo hành động; không downgrade. |
| **Chiếm cookie/session** | Phiên vẫn còn quyền sau khi MFA credential bị thu hồi. | Bảo vệ và thu hồi các lớp phiên/token. |
| **Fail-open** | IdP lỗi → proxy cho vào tạm. | Không cấp quyền khi chưa đủ bằng chứng; phương thức dự phòng hợp lệ. |
| **MFA fatigue/phishing** | Push chấp nhận nhầm hoặc OTP bị chuyển tiếp. | Giới hạn thử và ưu tiên phishing-resistant MFA khi cần. |
| **Bí mật backend bị tập trung** | Gateway giữ mật khẩu admin dùng cho mọi user. | Secret management, quyền tối thiểu, audit và cách thay thế. |
| **Lỗ hổng origin** | Tin rằng MFA ngăn được SQL injection/IDOR. | Vẫn cần bảo mật ứng dụng, kiểm tra quyền và vá lỗi. |
| **Recovery yếu** | Helpdesk gỡ MFA bằng thông tin công khai. | Quy trình recovery có xác minh, phân quyền và audit. |

**Lưu ý:** khóa bảo mật chống phishing bảo vệ tốt hơn đối với một số kiểu chiếm thông tin đăng nhập, nhưng không làm ứng dụng miễn nhiễm mã độc thiết bị, lộ session hoặc lỗ hổng nghiệp vụ.

## 13. Khi IdP không khả dụng: không biến sự cố thành đường bỏ MFA

Ứng dụng cũ có thể quan trọng với vận hành. Khi IdP, dịch vụ MFA hoặc gateway lỗi, lựa chọn **“cho vào nếu không kiểm tra được MFA”** biến sự cố khả dụng thành lỗ hổng xác thực.

| Tình huống | Xử lý nguyên tắc |
| --- | --- |
| IdP timeout, chưa có bằng chứng MFA | Không cấp phiên với mức bảo đảm yêu cầu. |
| Có phương tiện dự phòng đủ mạnh | Cho sử dụng qua luồng đã đăng ký và đáp ứng policy. |
| Gateway chính lỗi, có gateway dự phòng | Chuyển tuyến đã được thử, vẫn thực thi cùng policy. |
| Mất tất cả phương tiện | Áp account recovery có kiểm soát, không tự gỡ MFA. |
| Cần truy cập khẩn cấp | Dùng quy trình **break-glass** đã phê duyệt, giới hạn quyền và giám sát. |
| Tài nguyên ít rủi ro có thể truy cập mức thấp | Chỉ cấp quyền thấp nếu đủ bằng chứng; không nâng nhãn phiên. |

**Break-glass** phải có người được phép, điều kiện kích hoạt, thời hạn, phê duyệt, kiểm toán và hậu kiểm. Không được vận hành như một tài khoản “không cần MFA” thường trực, không ai giám sát.

Cũng cần hỗ trợ người dùng không có smartphone hoặc không thể dùng sinh trắc: phương thức dự phòng có thể là khóa bảo mật/thẻ hoặc giải pháp khác **đạt cùng yêu cầu bảo đảm**.

## 14. Ba kiến trúc mẫu và giới hạn cụ thể

### Tình huống A – Website hồ sơ chỉ có mật khẩu

**Hiện trạng:** web HTTP(S), form login cũ, cookie nội bộ.

**Phương án chuyển tiếp:**

- Đặt identity-aware reverse proxy dùng IdP/MFA ở lối vào.
- Chặn origin và mọi endpoint phụ; bảo vệ session ở proxy.
- Nếu app nhận identity an toàn, ánh xạ per-user; nếu không, xác định rõ **login legacy vẫn tồn tại**.
- Quản lý quyền và tài khoản ở cả hai phía, lập lộ trình nâng cấp native SSO.

**Không nên làm:** chỉ bảo vệ `/login` rồi để API/admin port hoặc IP origin còn truy cập trực tiếp.

### Tình huống B – Ứng dụng desktop dùng TCP riêng

**Hiện trạng:** client kết nối một server qua giao thức riêng, không có luồng web.

**Phương án:** ZTNA/private-access gateway, VDI hoặc cơ chế được nhà cung cấp ứng dụng hỗ trợ; yêu cầu MFA tại PEP và giới hạn mạng đích. Phải chặn client→server trực tiếp, kiểm tra quyền ứng dụng và xử lý shared account nếu có.

**Giới hạn:** cổng mạng không tự nhìn thấy những thao tác nghiệp vụ trong giao thức độc quyền.

### Tình huống C – Quản trị host qua RDP/SSH

**Hiện trạng:** quản trị viên mở phiên trực tiếp tới máy chủ và dùng credential hệ điều hành.

**Phương án:** bastion/PAM/RDP gateway yêu cầu MFA mạnh, giới hạn host chỉ nhận kết nối qua đường quản trị được phép, phân quyền tối thiểu và audit phiên. Thu hồi credential/phiên và bảo vệ tài khoản đặc quyền vẫn là bắt buộc.

**Không nên làm:** trang “đăng ký phiên” có MFA nhưng host vẫn mở RDP/SSH trực tiếp bằng shared password.

## 15. Lộ trình triển khai MFA cho ứng dụng legacy

Không nên chuyển ngay một ứng dụng quan trọng sang gateway mới chỉ vì đã thử đăng nhập thành công trên trình duyệt của một quản trị viên. Một quy trình theo giai đoạn giúp xác minh **an toàn, khả năng tương thích và vận hành**.

### Giai đoạn 1 – Xác định bảo đảm cần đạt

- Liệt kê tài nguyên, người dùng, tài khoản kỹ thuật, API, dữ liệu và chức năng có rủi ro cao.
- Quy định yêu cầu MFA, khả năng chống phishing, thời gian xác thực lại và bảo đảm thiết bị khi cần.
- Xác định rõ **trách nhiệm của IdP, PEP và ứng dụng**; ai quyết định danh tính và quyền.
- Chọn đường xử lý khi người dùng mất phương tiện, IdP gặp sự cố và khi cần truy cập khẩn cấp.

**Đầu ra:** bảng yêu cầu theo tài nguyên, không chỉ một ô chọn `MFA=true`.

### Giai đoạn 2 – Khảo sát luồng truy cập và phương án tích hợp

- Lập sơ đồ các tên miền, IP, cổng, đường API, giao thức và phiên.
- Kiểm tra ứng dụng có hỗ trợ federation, trusted header, Kerberos delegation, RADIUS hay cơ chế khác không.
- Chọn PEP phù hợp với **loại lưu lượng**; HTTP proxy không tự bảo vệ TCP/RDP.
- Xác định khả năng **cô lập origin** khỏi mọi đường không qua PEP.
- Đánh giá cách mapping tài khoản, đồng bộ quyền và tài khoản dùng chung.

**Điều kiện dừng:** nếu không thể chặn đường trực tiếp đến origin và không có biện pháp tương đương, không được tuyên bố gateway đã cưỡng chế MFA đầy đủ.

### Giai đoạn 3 – Thử nghiệm với tài khoản và môi trường riêng

- Tích hợp PEP với IdP theo giao thức an toàn được hỗ trợ.
- Kiểm tra MFA thực tế, issuer, audience, chữ ký, ngữ cảnh và thời gian xác thực.
- Kiểm tra mapping từng danh tính tới đúng user/role legacy.
- Thử deep links, POST/upload, API, WebSocket, timeout, file download và đăng xuất.
- Thử mọi đường bypass/legacy protocol, không chỉ giao diện web.

**Đầu ra:** ma trận kết quả và danh sách rủi ro chưa giải quyết, không chỉ ảnh chụp màn hình login.

### Giai đoạn 4 – Chuyển đổi có kiểm soát

- Chuẩn bị danh sách người dùng, phương tiện MFA chính/dự phòng và kênh hỗ trợ.
- Phân đoạn nhóm pilot và theo dõi lỗi, thời gian xác thực, tác động nghiệp vụ.
- Công bố thay đổi đường truy cập, quy trình reset MFA và kịch bản khi hệ thống ngừng hoạt động.
- Chỉ mở rộng khi policy, quyền và đường mạng đã được xác minh.
- Kiểm soát rollback: **không khôi phục một đường đăng nhập yếu trực tiếp** như phương án quay lại mặc định.

Nếu cần rollback vì lỗi ứng dụng, phải dùng phương án duy trì kiểm soát được phê duyệt hoặc hạn chế truy cập; không được mở lại cổng origin công khai “trong vài giờ” rồi quên khóa.

### Giai đoạn 5 – Vận hành, đo lường và di trú dài hạn

- Giám sát đăng nhập thất bại, bypass attempts, phiên, độ trễ và lỗi IdP/proxy.
- Rà soát định kỳ firewall/routing, nhóm quyền, tài khoản mồ côi, credential và phiên.
- Kiểm thử sau nâng cấp proxy, IdP, hệ điều hành hoặc ứng dụng.
- Đặt mốc chuyển dần từ **kiểm soát bù trừ** sang xác thực và phân quyền native khi khả thi.
- Lưu hồ sơ về phần nào **đã được bảo vệ**, phần nào còn rủi ro; không biến giải pháp tạm thành mặc định vĩnh viễn mà không tái đánh giá.

## 16. Ma trận kiểm thử an toàn và tương thích

Dùng **tài khoản lab, thiết bị test và mạng được cấp phép**. Những phép thử từ chối bên dưới không phải hướng dẫn kiểm tra ứng dụng của tổ chức khác.

| Kịch bản | Điều cần thử | Kết quả mong đợi |
| --- | --- | --- |
| **Truy cập lần đầu** | Người dùng chưa có phiên yêu cầu URL ứng dụng. | Bị đưa qua xác thực IdP/MFA đúng policy trước khi tới origin. |
| **Không có MFA đủ mạnh** | IdP xác thực bằng phương thức yếu hơn yêu cầu. | Không cấp quyền cao; step-up hoặc từ chối. |
| **Sai issuer/audience** | Dùng token test từ IdP hoặc client khác. | PEP từ chối; không đọc claim chưa xác minh. |
| **Origin theo IP trực tiếp** | Kết nối IP/port gốc trong lab. | Không thể đi vòng PEP. |
| **Đường VPN/đường quản trị phụ** | Thử từ các phân vùng mạng khác nhau được phép. | Không tồn tại đường legacy bypass ngoài các ngoại lệ đã quản trị. |
| **API, WebSocket và file download** | Truy cập endpoint không đi qua trang chủ. | Cùng ranh giới xác thực/ủy quyền thích hợp. |
| **Deep link sau login** | Mở URL sâu rồi hoàn tất xác thực. | Quay lại đích hợp lệ; không tạo open redirect hoặc bypass. |
| **Header giả mạo danh tính** | Client gửi header `X-Authenticated-User` thử nghiệm. | Proxy loại bỏ; origin chỉ tin danh tính proxy phát có xác minh. |
| **Mapping hai tài khoản** | Hai user khác nhau đăng nhập app legacy. | Không trộn tài khoản/quyền/phiên, audit phân biệt đúng người. |
| **Người dùng bị vô hiệu** | Ngừng quyền ở nguồn danh tính. | Không còn truy cập trong phạm vi và thời hạn chính sách. |
| **Sai role backend** | User chỉ có quyền đọc thử vào chức năng quản trị. | Bị từ chối dù đã qua MFA. |
| **Session fixation** | Bắt đầu từ session chưa xác thực rồi login. | Không thể nâng session ID chưa tin thành phiên đã xác thực ngoài chính sách. |
| **Logout và session revocation** | Logout/thu hồi ở IdP, gateway và app. | Mỗi lớp phiên được xử lý theo phạm vi cam kết; không còn đường dùng token bị thu hồi. |
| **IdP/MFA timeout** | Mô phỏng ngắt kết nối. | Không fail-open; thông báo an toàn và phương thức dự phòng đúng policy nếu có. |
| **RADIUS challenge không tương thích** | Client test không hỗ trợ quy trình challenge. | Không coi timeout là thành công; có thông báo/lựa chọn kiến trúc khác. |
| **Kerberos/delegation** | Dùng tài khoản có giới hạn ở backend. | Chỉ delegation tới dịch vụ được phép, ánh xạ và quyền chính xác. |
| **Legacy client mật khẩu cũ** | Thử client/giao thức cũ trong lab. | Không bypass yêu cầu MFA của đường truy cập con người. |
| **Service account** | Chạy workload không tương tác. | Có danh tính, quyền và credential riêng; không cần OTP cứng trong script. |
| **Khóa bảo mật bị thu hồi** | Dùng credential đã thu hồi để login mới. | Bị từ chối; phiên/token còn lại được xử lý theo chính sách. |
| **Phương thức dự phòng** | Mất authenticator chính nhưng còn backup đủ mức. | Khôi phục quyền hợp lệ, không hạ policy. |
| **Thay đổi cấu hình/proxy upgrade** | Đổi bản proxy/IdP hoặc thêm route mới. | Tất cả phép thử cưỡng chế chính còn đạt trước khi mở rộng. |

### Tiêu chí nghiệm thu nên được viết rõ

Một hệ thống chỉ được xem là **đã bổ sung kiểm soát MFA vào lối vào legacy** khi:

1. Tất cả **đường truy cập nằm trong phạm vi yêu cầu** đều phải đi qua điểm cưỡng chế hoặc lớp tương đương.
2. Có bằng chứng **MFA thực sự được xác minh**, không dựa vào tên màn hình hay nút bấm.
3. User sau MFA được **gắn đúng danh tính và quyền** tới ứng dụng.
4. Phiên, đăng xuất, thu hồi và khôi phục có chính sách được kiểm thử.
5. Không có nhánh **fail-open hoặc fallback yếu** cấp quyền vượt yêu cầu.
6. Các giới hạn còn lại của backend được **ghi nhận minh bạch**.

Nếu chỉ đạt các điều kiện ở **cổng mạng** mà chưa giải quyết phân quyền chi tiết, nên báo cáo “đã bảo vệ lối truy cập bằng MFA” thay vì “ứng dụng đã hỗ trợ MFA đầy đủ ở mọi tác vụ”.

## 17. Giám sát và runbook khi có sự cố

### 17.1. Các tín hiệu nên theo dõi

| Chỉ số/sự kiện | Câu hỏi vận hành |
| --- | --- |
| Tỷ lệ truy cập được chặn trước khi vào origin | Có yêu cầu bất hợp lệ hoặc bypass cố gắng đi qua không? |
| MFA success/failure theo phương thức | Phương thức nào lỗi hoặc bị lạm dụng? |
| Tỷ lệ step-up đạt/không đạt | Chính sách bảo đảm có được thi hành ở hành động nhạy cảm không? |
| Lỗi ánh xạ danh tính/nhóm quyền | Có user nào nhận sai tài khoản hoặc không có quyền cần thiết? |
| Độ trễ IdP, PEP, origin | Lỗi nằm ở xác thực, gateway hay ứng dụng? |
| Phiên bị thu hồi nhưng vẫn còn hiệu lực | Có chậm đồng bộ token, cookie hoặc RP session không? |
| Số đường legacy chưa được bảo vệ | Có endpoint/giao thức mới phát sinh mà chưa qua PEP không? |
| Tài khoản dùng chung và tài khoản mồ côi | Có tồn tại rủi ro audit/phân quyền? |
| Lần dùng break-glass | Ngoại lệ có trở thành cách đăng nhập thường xuyên không? |

**Ghi log an toàn:** định danh tham chiếu, issuer, policy đã dùng, kết quả, thời gian và correlation ID; không ghi mật khẩu, OTP, seed, khóa riêng, authorization header hoặc session cookie nguyên văn.

### 17.2. Khi người dùng không vào được ứng dụng

1. Xác định lỗi ở **MFA/IdP**, **policy gateway**, **mapping tài khoản**, **đường mạng origin** hay **đăng nhập riêng của app**.
2. Kiểm tra ngữ cảnh và thời gian xác thực từ kết quả IdP đã được xác minh, không yêu cầu người dùng gửi mã OTP.
3. Xem log và correlation ID; phân biệt bị từ chối theo policy với timeout hạ tầng.
4. Nếu đường proxy hợp lệ nhưng origin login thất bại, kiểm tra mapping/delegation/account lifecycle; **không tắt MFA** để làm mất dấu lỗi.
5. Nếu IdP outage, dùng gateway/authenticator dự phòng được duyệt hoặc quy trình khẩn cấp có kiểm toán.
6. Sau sửa lỗi, thử lại đường trực tiếp, API, session và fallback để bảo đảm không xuất hiện bypass mới.

### 17.3. Khi phát hiện có đường đi vòng

Nếu origin hoặc API legacy đang truy cập trực tiếp được mà không qua PEP:

- **Giới hạn/chặn tuyến yếu** theo quy trình ứng cứu, ưu tiên bảo vệ dữ liệu.
- Xác định phiên/credential đã dùng tuyến đó và phạm vi ảnh hưởng.
- Sửa firewall/routing/proxy rule hoặc logic backend; không chỉ thêm banner cảnh báo.
- Thu hồi quyền/phiên có nguy cơ và điều tra thay đổi dữ liệu nếu phù hợp.
- Kiểm thử lại từ nhiều phân đoạn mạng, cập nhật ma trận tài nguyên và cảnh báo.
- Báo cáo rõ khoảng thời gian chưa được bảo vệ và biện pháp kiểm soát bù trừ đã áp dụng.

## 18. Bài tập và checklist tự đánh giá

### Tình huống A – Proxy có MFA nhưng port gốc vẫn mở

Ứng dụng web chạy ở `legacy.internal:8080`. Người dùng bên ngoài phải đi qua proxy có FIDO2, nhưng các máy trong VPN có thể kết nối `:8080` trực tiếp bằng mật khẩu cũ.

**Câu hỏi:** hệ thống đã cưỡng chế MFA cho tất cả truy cập chưa? Cần kiểm tra tuyến nào? Nếu một API khác chạy trên cổng `8443` thì sao?

**Gợi ý:** bảo vệ URL công khai không đủ; mọi đường đến origin nằm trong phạm vi phải đi qua PEP hoặc cơ chế tương đương.

### Tình huống B – MFA đúng người nhưng vào sai tài khoản

IdP định danh người dùng qua email. Ứng dụng legacy có tài khoản `nvan`, trong khi email công việc vừa được đổi cho nhân viên mới. Proxy tự ghép tài khoản chỉ bằng email trùng.

**Câu hỏi:** người dùng có thể nhận quyền không thuộc về mình không? Vì sao nên dùng issuer + subject/định danh bền vững và quy trình mapping được phê duyệt?

### Tình huống C – Cổng MFA mạnh, backend chỉ có một admin

Mỗi quản trị viên đăng nhập cổng bằng khóa bảo mật riêng. Sau đó gateway dùng **một mật khẩu admin** để mở ứng dụng cũ cho mọi người.

**Câu hỏi:** hệ thống có biết ai đã thay đổi dữ liệu không? MFA ở cổng đã khắc phục vấn đề phân quyền chưa? Đề xuất biện pháp ngắn hạn và kế hoạch dài hạn.

### Tình huống D – Nhà cung cấp MFA mất kết nối

Gateway không liên hệ được IdP. Đội hỗ trợ đề xuất “tạm cho toàn bộ người dùng đã vào VPN xem như đã qua MFA”.

**Câu hỏi:** đâu là rủi ro fail-open? Có thể thiết kế phương tiện dự phòng hoặc break-glass theo cách nào để vẫn đáp ứng vận hành mà không cấp quyền vượt chính sách?

### Checklist

- [ ] Đã biết toàn bộ loại client, giao thức, port, API và đường truy cập trực tiếp đến ứng dụng.
- [ ] Đã chọn PEP phù hợp (web proxy, ZTNA, gateway, PAM hoặc phương án native) theo thực tế.
- [ ] Không có tuyến origin nằm trong phạm vi bắt buộc MFA mà có thể đi vòng PEP.
- [ ] IdP được xác minh đúng issuer, chữ ký, audience, phiên và ngữ cảnh MFA cần thiết.
- [ ] Ràng buộc danh tính IdP với tài khoản legacy **duy nhất và tin cậy**.
- [ ] Header nhận dạng do client gửi không thể giả mạo danh tính ở backend.
- [ ] Quyền nghiệp vụ, tài khoản chung và tài khoản kỹ thuật được quản trị riêng.
- [ ] Chính sách AAL/phishing resistance/freshness và step-up được áp dụng ở cấp chức năng phù hợp.
- [ ] Phiên IdP, gateway, origin và token có vòng đời/thu hồi rõ ràng.
- [ ] Đường legacy protocol và ứng dụng client cũ đã bị loại bỏ hoặc được bảo vệ tương đương.
- [ ] Không fail-open khi IdP/MFA lỗi; có phương án khôi phục đã phê duyệt.
- [ ] Có ma trận test âm tính sau mỗi thay đổi kiến trúc, không chỉ test đăng nhập thành công.
- [ ] Có kế hoạch nâng cấp/thay ứng dụng khi các giới hạn bảo mật không thể được kiểm soát ở gateway.

## 19. Tài liệu tham khảo và kết luận

Các tài liệu nền tảng để đối chiếu khi thiết kế triển khai thực tế:

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator, mức bảo đảm, xác thực lại, session và khôi phục.
- [NIST SP 800-63C – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): trust boundary, federation, IdP–RP và khẳng định xác thực.
- [NIST SP 800-207 – Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): policy decision/enforcement, quyền truy cập có điều kiện và không tin cậy chỉ dựa vào vị trí mạng.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, quản lý tài khoản và chống brute force.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn MFA, phishing, fallback và recovery.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời session, cookie, timeout và thu hồi.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): cách truyền ngữ cảnh xác thực qua OIDC và kiểm tra ID Token.
- [OASIS SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0-cd-02.pdf): nguyên lý SAML trong SSO.
- [IETF RFC 2865 – Remote Authentication Dial In User Service (RADIUS)](https://datatracker.ietf.org/doc/html/rfc2865): RADIUS và cơ chế Access-Challenge.
- [IETF RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://datatracker.ietf.org/doc/html/rfc9700): những ranh giới bảo vệ token/flow trong tích hợp.

**Kết luận:** MFA có thể được bổ sung cho ứng dụng cũ thông qua **một điểm cưỡng chế đáng tin** như reverse proxy, access gateway, PAM hoặc tích hợp RADIUS phù hợp. Nhưng tính an toàn không đến từ việc “đã có thêm màn hình OTP”: nó phụ thuộc vào **khả năng chặn mọi đường đi vòng, liên kết đúng người với tài khoản và quyền, xác minh ngữ cảnh thực tế và quản lý phiên sau đăng nhập**.

Khi backend không thể phân quyền per-user, không thể thực hiện step-up ở mức nghiệp vụ hoặc vẫn cho client cũ truy cập không qua gateway, phải ghi nhận đó là **giới hạn chưa được giải quyết** và có lộ trình nâng cấp. Một lớp MFA ở cửa trước chỉ đáng tin khi **cửa sau cũng được kiểm soát**.
