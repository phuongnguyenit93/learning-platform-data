# Đặt MFA tại nhà cung cấp danh tính hay tại ứng dụng

Khi một tổ chức có nhiều ứng dụng, câu hỏi thiết kế thường không phải chỉ là **“có bật xác thực đa yếu tố (MFA) không?”**, mà còn là **“MFA được kiểm chứng ở đâu, ai quyết định lúc nào bắt buộc và ứng dụng nhận kết quả bằng cách nào?”**.

Có ba cách triển khai chính:

- **MFA tập trung tại nhà cung cấp danh tính (Identity Provider – IdP):** người dùng chứng minh các yếu tố với hệ thống đăng nhập chung; các ứng dụng tin kết quả xác thực do IdP phát hành.
- **MFA tại ứng dụng (Relying Party – RP):** ứng dụng tự quản lý hoặc gọi một bộ xác minh MFA của riêng mình, chẳng hạn yêu cầu khóa bảo mật trước khi duyệt giao dịch.
- **Kết hợp:** IdP bảo vệ đăng nhập ban đầu, còn ứng dụng yêu cầu xác thực bổ sung (*step-up*) tại IdP hoặc kiểm chứng một yếu tố/giao dịch riêng khi mức rủi ro tăng.

Không có lựa chọn tốt nhất cho mọi hệ thống. MFA ở IdP giúp áp dụng chính sách nhất quán trên nhiều ứng dụng và giảm số lần người dùng phải đăng ký thiết bị; MFA tại ứng dụng giúp bám sát hành động nghiệp vụ nhưng dễ phân tán chính sách, dữ liệu credential và quy trình khôi phục. Mô hình kết hợp có thể phù hợp khi được thiết kế có chủ đích, **không phải cứ hỏi MFA hai lần thì tự động an toàn hơn**.

Bài thuộc chương **Tích hợp hệ thống định danh** của mô-đun bảo mật **xác thực đa yếu tố**. Nội dung là kiến thức an ninh hệ thống chung, không phụ thuộc ngôn ngữ lập trình hoặc sản phẩm thương mại.

## 1. Xác định rõ các vai trò

| Vai trò | Nhiệm vụ chính | Ví dụ |
| --- | --- | --- |
| **Người dùng và authenticator** | Cung cấp bằng chứng xác thực: mật khẩu, thiết bị giữ khóa, mã OTP hoặc phương thức phù hợp. | Một người dùng với passkey trên điện thoại. |
| **Identity Provider (IdP)** | Xác minh danh tính, quản lý phiên đăng nhập chung, có thể thực thi MFA và phát hành kết quả xác thực. | Dịch vụ đăng nhập SSO của tổ chức. |
| **MFA verifier** | Kiểm tra bằng chứng từ authenticator và áp dụng các quy tắc kỹ thuật như chống replay, TTL và giới hạn thử. | Bộ xác minh WebAuthn hoặc TOTP. |
| **Relying Party (RP)** | Ứng dụng sử dụng kết quả IdP để tạo phiên, đồng thời bảo vệ tài nguyên và phân quyền. | Cổng nhân sự, ứng dụng tài chính. |
| **Resource server/API** | Kiểm tra token và quyền truy cập khi cung cấp dữ liệu hay thực hiện thao tác. | API xuất báo cáo. |
| **Policy engine** | Quyết định yếu tố/mức xác thực cần thiết theo người dùng, tài nguyên, hành động và rủi ro. | Bắt buộc phương thức chống phishing cho quản trị viên. |

**Vị trí đặt MFA** là nơi **quyết định và kiểm chứng yếu tố xác thực**, không phải nơi hiển thị nút “Xác nhận”. Một ứng dụng có thể hiển thị màn hình chờ MFA nhưng bằng chứng thực tế được IdP xác minh. Ngược lại, một ứng dụng dùng SSO vẫn có thể tự yêu cầu passkey cho hành động riêng.

### Phân biệt authentication với authorization

- **Authentication:** xác minh ai đang yêu cầu truy cập và với mức tin cậy nào.
- **Authorization:** xác định người đó có quyền xem dữ liệu, cấp quyền hay duyệt giao dịch không.

Dù MFA đặt ở đâu, **RP và API vẫn phải kiểm tra quyền truy cập**. Một lần MFA thành công không tự cấp quyền quản trị.

## 2. Ba kiến trúc MFA phổ biến

```mermaid
flowchart TB
    subgraph CENTRAL["A. MFA tập trung tại IdP"]
      U1["Người dùng"] --> I1["IdP + MFA verifier"]
      I1 --> A1["Ứng dụng A"]
      I1 --> B1["Ứng dụng B"]
    end
    subgraph LOCAL["B. MFA tại ứng dụng"]
      U2["Người dùng"] --> I2["IdP hoặc đăng nhập cơ sở"]
      I2 --> A2["Ứng dụng A + MFA riêng"]
      I2 --> B2["Ứng dụng B + MFA riêng"]
    end
    subgraph HYBRID["C. Kết hợp"]
      U3["Người dùng"] --> I3["IdP + MFA cơ sở"]
      I3 --> A3["Ứng dụng thông thường"]
      I3 --> B3["Ứng dụng nhạy cảm"]
      B3 --> S3["Step-up tại IdP<br/>hoặc xác minh giao dịch tại RP"]
    end
```

| Tiêu chí | MFA tại IdP | MFA tại ứng dụng | Kết hợp |
| --- | --- | --- | --- |
| **Phạm vi chính sách** | Tập trung cho nhiều ứng dụng liên kết. | Riêng từng ứng dụng. | Nền tảng chung và chính sách chuyên biệt. |
| **Đăng ký authenticator** | Có thể sử dụng một danh sách credential chung. | Có thể cần đăng ký riêng. | Cần phân biệt credential IdP và credential RP. |
| **Trải nghiệm SSO** | Thường thuận tiện hơn, ít lời nhắc trùng. | Có thể hỏi thêm dù đã SSO. | MFA cơ sở được tái sử dụng; yêu cầu mạnh hơn khi cần. |
| **Hiểu nội dung giao dịch** | Thường chỉ biết ngữ cảnh xác thực, trừ khi có tích hợp cụ thể. | Có thể biết chính xác tác vụ và dữ liệu nghiệp vụ. | RP quyết định hành động, IdP có thể thực hiện step-up. |
| **Kiểm toán và vận hành** | Có điểm trung tâm để theo dõi. | Nhật ký và chính sách phân tán. | Cần tương quan sự kiện ở hai bên. |
| **Tác động sự cố** | Lỗi/chiếm IdP có thể ảnh hưởng nhiều ứng dụng. | Lỗi MFA của một RP có thể có phạm vi hẹp hơn. | Phụ thuộc cách các lớp liên kết và đường dự phòng. |
| **Rủi ro chính** | RP tin nhầm mức xác thực, SSO quá cũ hoặc IdP bị chiếm. | Bypass ở ứng dụng, recovery yếu, chính sách không nhất quán. | Downgrade hoặc nhầm trách nhiệm giữa IdP và RP. |

**Không chọn kiến trúc dựa duy nhất trên số lần người dùng phải chạm điện thoại.** Cần đánh giá hậu quả chiếm tài khoản, khả năng kiểm chứng mức xác thực, độ sẵn sàng và quy trình phục hồi.

## 3. MFA tập trung tại IdP hoạt động như thế nào?

Một ứng dụng dùng **OpenID Connect (OIDC)** hoặc **SAML 2.0** có thể chuyển người dùng đến IdP để đăng nhập. IdP xác minh mật khẩu, passkey hoặc các yếu tố khác theo chính sách rồi phát hành kết quả liên kết định danh cho RP.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt
    participant RP as Ứng dụng (RP)
    participant I as Identity Provider
    participant V as MFA Verifier
    U->>C: Mở ứng dụng
    C->>RP: Yêu cầu truy cập
    RP-->>C: Bắt đầu đăng nhập liên kết
    C->>I: Yêu cầu xác thực của RP
    I->>V: Thực thi chính sách MFA
    V->>U: Yêu cầu bằng chứng từ authenticator
    U->>V: Hoàn tất bằng chứng hợp lệ
    V-->>I: Kết quả cho đúng giao dịch
    I-->>C: Phản hồi federation theo giao thức
    C->>RP: Chuyển phản hồi về ứng dụng
    RP->>RP: Xác minh kết quả, assurance và quyền
    RP-->>C: Tạo phiên ứng dụng nếu đạt chính sách
```

Sơ đồ thể hiện **vai trò** chứ không phải chính xác mọi thông điệp mạng. Trong OIDC, ứng dụng thường sử dụng authorization code và trao đổi token qua endpoint phù hợp; trong WebAuthn, tương tác với authenticator diễn ra qua client và verifier.

### Ưu điểm

1. **Chính sách nhất quán:** có thể yêu cầu MFA cho toàn bộ tập ứng dụng SSO hoặc cho các client/nhóm rủi ro cao.
2. **Quản lý vòng đời tập trung:** thêm, thay, thu hồi authenticator và cảnh báo bảo mật tại một nơi.
3. **Giảm phân tán seed/khóa và logic xác minh:** RP không cần tự giữ TOTP seed hoặc xây verifier WebAuthn riêng.
4. **Giám sát có tính tổng hợp:** phát hiện credential stuffing, MFA fatigue hoặc khôi phục tài khoản bất thường ở nhiều ứng dụng.
5. **Trải nghiệm thuận tiện:** người dùng có thể tái sử dụng lần xác thực đã đủ mới/đủ mạnh qua SSO theo chính sách.

### Giới hạn

- IdP có thể **không biết chi tiết hành động trong ứng dụng**: người dùng đang xem trang chủ hay đang đổi tài khoản thụ hưởng?
- RP có thể **nhận SSO từ phiên IdP cũ**. Token phát hành mới không có nghĩa người dùng vừa làm MFA.
- **Sự cố IdP, khôi phục tài khoản sai hoặc chiếm quyền quản trị IdP** có thể ảnh hưởng nhiều RP.
- Một ứng dụng dùng đăng nhập phụ hoặc API ngoài IdP có thể **đi vòng chính sách tập trung**.

**Nguyên tắc:** đặt MFA tại IdP không có nghĩa chuyển hết trách nhiệm bảo mật cho IdP. RP phải kiểm tra kết quả liên kết định danh, mức xác thực, độ mới và quyền của phiên **trước khi cấp tài nguyên**.

## 4. MFA tại ứng dụng hoạt động như thế nào?

Ứng dụng có thể xác thực yếu tố thứ hai **sau khi người dùng đã đăng nhập qua IdP** hoặc khi ứng dụng có hệ thống danh tính độc lập.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt
    participant I as IdP
    participant RP as Ứng dụng nhạy cảm
    participant V as MFA Verifier của RP
    U->>C: Mở ứng dụng
    C->>I: Hoàn tất SSO cơ sở
    I-->>C: Kết quả xác thực cơ sở
    C->>RP: Callback được kiểm chứng
    RP->>RP: Có phiên cơ sở, chưa cấp quyền nhạy cảm
    U->>RP: Yêu cầu thao tác quan trọng
    RP->>V: Tạo challenge gắn tài khoản, phiên và mục đích
    V->>U: Yêu cầu passkey/OTP/phê duyệt theo policy
    U->>V: Bằng chứng từ authenticator
    V-->>RP: Kết quả xác minh riêng cho giao dịch
    RP->>RP: Kiểm quyền, trạng thái và độ mới
    RP-->>C: Cho phép đúng thao tác đã được duyệt
```

### Khi nào hữu ích?

- Ứng dụng xử lý **giao dịch nhạy cảm** và cần biết nội dung được xác nhận.
- IdP không hỗ trợ mức xác thực, độ mới hoặc **phương thức cụ thể** mà ứng dụng bắt buộc.
- Ứng dụng có yêu cầu tuân thủ riêng hoặc người dùng ngoài phạm vi IdP doanh nghiệp.
- Cần phân tách một số đường truy cập đặc biệt khỏi phiên SSO cơ sở.

### Những chi phí phải tính

- Ứng dụng phải quản lý **đăng ký, thu hồi, khóa dự phòng, recovery và audit** cho credential riêng.
- Người dùng có thể phải cài nhiều authenticator hoặc trả lời MFA ở nhiều nơi, tăng nhu cầu hỗ trợ và khả năng nhấn nhầm.
- Mỗi verifier cục bộ cần **chống replay, rate limit, challenge TTL, kiểm trạng thái và cập nhật nguyên tử**.
- Nếu nhiều ứng dụng tự triển khai khác nhau, một ứng dụng có thể trở thành **mắt xích yếu**.
- Bước MFA tại RP **không sửa** lỗi issuer/audience, account linking hoặc xác thực cơ sở thiếu an toàn tại IdP.

**Lưu ý:** MFA cục bộ của RP vẫn phải gắn với **đúng tài khoản đã được federation xác nhận**. Không được cho client tùy ý chỉ định tài khoản khác lúc đăng ký hoặc hoàn tất yếu tố.

## 5. Mô hình kết hợp: đăng nhập chung và step-up theo hành động

Mô hình kết hợp có thể được tổ chức theo hai cách khác nhau:

- **Step-up tại IdP:** RP yêu cầu IdP cung cấp kết quả xác thực **mới hơn hoặc mạnh hơn**; IdP quản lý authenticator và thực hiện MFA.
- **Step-up tại RP:** RP giữ kết quả SSO ban đầu nhưng kiểm chứng thêm một authenticator riêng trước một hành động cụ thể.

Cả hai cần **một điểm quyết định cuối cùng ở RP**: chỉ cho phép hành động khi bằng chứng và quyền truy cập thực sự đáp ứng chính sách.

### Ví dụ

Ứng dụng A là cổng thông tin; ứng dụng B là hệ thống tài chính. Hai ứng dụng cùng dùng IdP.

1. Người dùng xác thực tại IdP để truy cập A; phiên IdP tiếp tục có hiệu lực.
2. Người dùng mở B, IdP hoàn tất SSO mà **không bắt buộc MFA mới**.
3. B cho xem dữ liệu ít nhạy cảm nếu chính sách cho phép.
4. Khi người dùng yêu cầu **thay người thụ hưởng**, B kiểm tra mức và thời điểm xác thực gần nhất.
5. Nếu không đạt, B yêu cầu **FIDO2/WebAuthn mới tại IdP** hoặc một **phê duyệt giao dịch riêng** ở RP.
6. Sau bước xác minh, B kiểm tra quyền, liên kết kết quả với đúng giao dịch và chỉ áp thay đổi khi tất cả điều kiện đạt.

### Không tự đồng nhất hai bước xác minh

Đăng nhập tại IdP rồi nhập TOTP tại RP **không tự chứng minh mức bảo đảm cao hơn** nếu hai bước dùng cùng một yếu tố không độc lập, hoặc RP chỉ tin một mã mà không quản lý credential và giao dịch an toàn.

Tương tự, yêu cầu người dùng phê duyệt push hai lần có thể tạo **MFA fatigue** thay vì bảo vệ tốt hơn. Cần xác định **điều kiện bảo mật bổ sung** của mỗi bước: freshness, phishing resistance, device-bound key hoặc phê duyệt nội dung giao dịch cụ thể.

## 6. Ranh giới tin cậy: RP cần kiểm tra gì từ IdP?

Một RP không thể dựa trên thông điệp “MFA đã bật” trong hồ sơ người dùng. Điều quan trọng là **phương thức thực sự được dùng cho lần xác thực liên quan đến phiên hiện tại**, cùng thời điểm và mức bảo đảm.

### Với OIDC

| Dữ liệu/cơ chế | Ý nghĩa | Điều RP phải chú ý |
| --- | --- | --- |
| `iss` và `sub` | Issuer và định danh người dùng trong phạm vi issuer. | Dùng cặp `(iss, sub)` để gắn tài khoản, không chỉ email trùng. |
| `aud` | Đối tượng được phát hành ID token. | Không chấp nhận token dành cho RP khác. |
| `exp` / `iat` | Hạn token và thời điểm phát hành. | `iat` không phải thời điểm MFA được thực hiện. |
| `auth_time` | Thời điểm người dùng được xác thực. | Dùng để kiểm **độ mới** khi có yêu cầu. |
| `acr` | Lớp/ngữ cảnh xác thực đã đạt. | Ý nghĩa phải được IdP–RP thống nhất theo hợp đồng. |
| `amr` | Các phương thức xác thực được IdP báo cáo. | Giá trị chung “mfa” không tự chứng minh WebAuthn hay phishing resistance. |
| `max_age` | Yêu cầu về độ tuổi tối đa của lần xác thực. | Khi sử dụng, RP cần nhận và kiểm `auth_time` theo chuẩn. |
| `acr_values` | Các lớp xác thực mà RP đề nghị IdP áp dụng. | Gửi tham số **không chứng minh** IdP đã thực hiện đúng lớp. |

Ngoài authentication context, RP phải **xác minh ID token đầy đủ**: chữ ký, thuật toán cho phép, nguồn khóa/issuer tin cậy, audience, thời hạn, `nonce` theo luồng và ràng buộc authorization response với phiên đã tạo bằng `state`/PKCE, redirect URI theo profile triển khai.

**Không lấy `amr=mfa` làm bằng chứng mặc định rằng một phiên đạt mức chống phishing**. Nếu ứng dụng cần mức như vậy, phải có hợp đồng với IdP về `acr`/chính sách và kiểm được kết quả tương ứng.

### Với SAML 2.0

Một ứng dụng SAML (Service Provider – SP) có thể nhận:

- `AuthnStatement` / `AuthnInstant` cho biết ngữ cảnh và thời điểm xác thực.
- `AuthnContextClassRef` để mô tả lớp xác thực được IdP công bố.
- `RequestedAuthnContext` để đề nghị mức phù hợp.
- `ForceAuthn` để yêu cầu xác thực lại khi cần.

SP phải kiểm assertion được ký, issuer, audience, recipient, destination, time conditions, `InResponseTo` khi áp dụng và các điều kiện khác theo giao thức. **ForceAuthn không tự có nghĩa MFA mạnh**, còn AuthnContext cần thỏa thuận cách ánh xạ.

### Vấn đề ở điểm kết nối

Một IdP có thể kiểm MFA đúng, nhưng RP vẫn cấp quyền sai nếu:

- Không yêu cầu hoặc không kiểm chứng `auth_time` khi cần xác thực mới.
- Chấp nhận `acr` không đáp ứng mức bắt buộc.
- Xem MFA **đã đăng ký** như MFA **đã dùng** cho phiên.
- Lẫn ID token với access token hoặc nhận token sai audience.
- Dùng header/cookie `mfa_passed` do client có thể sửa.
- Gắn nhầm account do chỉ so email hoặc không kiểm issuer.

Đó là lý do **kiểm chứng phía RP** là một lớp bắt buộc trong kiến trúc MFA tập trung.

## 7. Ai quyết định chính sách và thời điểm yêu cầu lại?

Có hai loại quyết định:

1. **Chính sách danh tính chung:** IdP yêu cầu MFA khi đăng nhập, với nhóm quản trị, thiết bị mới hoặc tín hiệu đăng nhập bất thường.
2. **Chính sách tài nguyên/nghiệp vụ:** RP biết rằng thao tác như **xuất dữ liệu, cấp quyền hoặc đổi tài khoản ngân hàng** đòi mức bảo đảm cao và vừa được xác thực lại.

Thực tế, RP hiểu rõ **hành động và dữ liệu** hơn IdP. IdP thường hiểu rõ **authenticator đã đăng ký, lịch sử xác thực và rủi ro danh tính** hơn RP. Kiến trúc hiệu quả phân công hai bên theo thế mạnh.

### Ví dụ ma trận quyết định

| Tình huống | Nơi thực thi MFA ưu tiên | Vai trò không được bỏ |
| --- | --- | --- |
| Đăng nhập thường cho nhiều ứng dụng SSO | **IdP** | RP kiểm token/assertion và quyền. |
| Bắt buộc WebAuthn cho toàn bộ quản trị viên | **IdP**, kết hợp chính sách RP | RP từ chối phiên không đạt assurance. |
| Xác thực lại trước khi vào ứng dụng rủi ro cao | **IdP step-up** nếu hỗ trợ | RP yêu cầu và kiểm thời điểm/mức mới. |
| Phê duyệt nội dung giao dịch cụ thể | **RP** điều phối nội dung; có thể sử dụng IdP hoặc verifier riêng | Dữ liệu được duyệt phải được gắn với giao dịch thật. |
| Ứng dụng không tích hợp IdP | **Verifier riêng tại RP** hoặc tích hợp lại | Có đủ enrollment/recovery/rate limit/session security. |
| Mất kết nối IdP trong môi trường nhạy cảm | Theo **kế hoạch dự phòng đã phê duyệt** | Không tự tắt MFA hoặc cấp phiên chỉ vì IdP lỗi. |

### Bài toán reauthentication

Nếu phiên IdP tạo lúc 08:00, người dùng mở ứng dụng B lúc 11:00, việc IdP phát hành **token mới lúc 11:00 không làm `auth_time` đổi thành 11:00** nếu không có một lần xác thực mới.

Đối với một thao tác yêu cầu xác thực trong 10 phút gần nhất (ngưỡng **chỉ minh họa**), B cần đề nghị IdP xác thực lại và **kiểm kết quả `auth_time`**. Với OIDC, có thể dùng `max_age`; `max_age=0` yêu cầu xác thực lại chủ động. Nếu cần phương thức mạnh hơn, phải xác minh cả authentication context, không chỉ freshness.

## 8. Phiên IdP, phiên ứng dụng và token là ba phạm vi riêng

```mermaid
flowchart TB
    U["Người dùng"] --> IDP["IdP session<br/>đăng nhập chung"]
    IDP --> RA["Ứng dụng A<br/>RP session A"]
    IDP --> RB["Ứng dụng B<br/>RP session B"]
    RB --> API["API / Resource Server<br/>kiểm token và quyền"]
    RB -. "Cần step-up<br/>hoặc auth mới" .-> IDP
```

Một người dùng có thể đồng thời có **phiên IdP, phiên A và phiên B**, với thời hạn độc lập.

- Logout A **không mặc nhiên** logout IdP hoặc B.
- Logout IdP **không bảo đảm** phiên A/B đã cấp biến mất ngay; cần cơ chế liên kết logout/thu hồi.
- ID token mới không chứng minh MFA mới.
- Access token/API token phải được kiểm đúng audience/scope/quyền và vòng đời; không dùng ID token thay thế cho access token.
- Refresh token có thể làm mới token mà **không cần người dùng thực hiện lại MFA**.
- Khi B nâng mức xác thực, B phải quản lý session fixation, độ mới và thời điểm kết quả không còn đủ cho thao tác nhạy cảm.

**MFA tại IdP không tự bảo vệ session cookie hoặc token đã bị đánh cắp sau xác thực.** RP/API vẫn cần session security, TLS, phân quyền, thu hồi, giới hạn thời gian và xác thực lại cho hành động nhạy cảm.

## 9. Kiến trúc chọn thế nào theo mô hình đe dọa?

| Nguy cơ | MFA tại IdP | MFA tại RP | Quy tắc chung |
| --- | --- | --- | --- |
| **Phishing mật khẩu/OTP** | Có thể bảo vệ tập trung bằng WebAuthn/FIDO2. | Có thể bảo vệ ứng dụng riêng bằng WebAuthn. | Phân biệt phương thức chống phishing thật với TOTP/push thông thường. |
| **Chiếm IdP hoặc recovery IdP** | Ảnh hưởng có thể lan tới nhiều RP. | Một lớp RP độc lập **có thể** giảm một số đường tấn công nếu không thể bypass. | Bảo vệ IdP/admin/recovery và kiểm chứng policy RP. |
| **RP có lỗi bỏ qua MFA** | RP có thể chấp nhận session/token thiếu assurance. | RP có thể bỏ bước local MFA. | Test mọi đường tạo phiên và điểm quyết định tài nguyên. |
| **Chiếm phiên sau MFA** | MFA ở IdP không tự thu hồi session RP. | MFA tại RP cũng không tự bảo vệ session sau step-up. | Session security, reauth, token lifecycle và risk detection. |
| **Authenticator bị mất** | Recovery tập trung; một sai sót có thể ảnh hưởng nhiều ứng dụng. | Mỗi RP có thể có recovery riêng và không đồng nhất. | Phục hồi phải tương xứng mức bảo đảm, có audit và thông báo. |
| **Ứng dụng không hiểu assurance** | Có thể tin SSO quá mức. | Tự biết kết quả local nhưng vẫn cần xác thực cơ sở đúng. | Ánh xạ IdP–RP chính xác, fail closed khi thiếu bằng chứng bắt buộc. |
| **Tấn công liên quan giao dịch** | IdP thường không biết toàn bộ chi tiết nghiệp vụ. | RP có thể liên kết bằng chứng với đúng dữ liệu. | Transaction binding và authorization ở điểm thực hiện tác vụ. |
| **IdP bị gián đoạn** | Đăng nhập/step-up cho nhiều RP có thể bị ảnh hưởng. | Có thể tiếp tục một số luồng local tùy cấu trúc. | Thiết kế khả năng phục hồi, không mặc định fallback yếu hơn. |

### Phân biệt hai mức bảo vệ

**Phishing-resistant authentication** bảo vệ **luồng xác thực** bằng ràng buộc mật mã với verifier/RP ID (ví dụ WebAuthn triển khai đúng). **Transaction authorization** xác nhận người dùng chấp thuận **một hành động cụ thể** như số tiền/người nhận. Đăng nhập WebAuthn tại IdP không tự chứng minh người dùng đã duyệt một giao dịch tại RP. Tùy rủi ro, RP có thể cần phê duyệt giao dịch riêng.

## 10. Enrollment và recovery: yếu tố nào thuộc về ai?

Khi MFA đặt ở **IdP**, credential thường được đăng ký trong hệ thống IdP. Khi MFA đặt ở **RP**, credential được quản lý bởi RP hoặc một verifier mà RP tin cậy.

| Vòng đời | MFA tại IdP | MFA tại ứng dụng |
| --- | --- | --- |
| **Đăng ký** | Một quy trình ở IdP có thể phục vụ nhiều RP. | Mỗi RP xác định quyền thêm credential riêng. |
| **Cấu hình chính sách** | Nhóm/tài khoản/SSO client theo cơ chế IdP. | Hành động/tài nguyên của ứng dụng. |
| **Thay thiết bị** | Thay ở IdP có thể ảnh hưởng quyền đăng nhập nhiều ứng dụng. | Thường tác động chính ứng dụng đó. |
| **Thu hồi** | IdP chặn credential; cần cân nhắc phiên RP còn hiệu lực. | RP chặn credential local; phiên IdP không tự thay đổi. |
| **Recovery** | Một đường có thể khôi phục quyền đăng nhập ở nhiều RP. | Nhiều quy trình hỗ trợ, dễ không thống nhất. |
| **Audit** | Nhật ký xác thực trung tâm. | Nhật ký tác vụ và xác minh riêng theo ứng dụng. |

### Các quy tắc an toàn

1. **Thêm authenticator là thao tác nhạy cảm.** Không cho kẻ chỉ biết mật khẩu bị lộ dễ dàng tự thêm thiết bị mới.
2. **Khôi phục không được trở thành bypass.** Nếu IdP yêu cầu WebAuthn nhưng hỗ trợ reset qua email yếu, toàn bộ RP có thể bị ảnh hưởng.
3. **Credential phải gắn đúng account và purpose**, có challenge, thời hạn, kiểm chứng sở hữu, chống replay và trạng thái active/revoked.
4. **Thay thiết bị phải có thông báo tin cậy và audit**, đặc biệt với tài khoản đặc quyền.
5. **Nếu RP có MFA riêng**, cần quy trình recovery tương xứng; đừng cho RP bỏ MFA chỉ vì IdP đã xác thực bằng một yếu tố yếu.
6. **Thu hồi authenticator không đồng nghĩa mọi phiên biến mất**; đánh giá và thu hồi session/token đáng ngờ theo chính sách.

### Một điểm dễ bị bỏ qua

Nếu passkey dùng để đăng nhập **vào IdP** qua WebAuthn, RP **không nhận trực tiếp assertion WebAuthn gắn với RP ID của ứng dụng**. RP nhận một **kết quả xác thực liên kết** từ IdP. Đây vẫn có thể là kiến trúc chống phishing khi IdP thực thi WebAuthn đúng và RP tin cậy/kiểm chứng kết quả; tuy nhiên không được nói rằng cùng chữ ký đó “đã được RP tự xác minh cho origin của RP”.

## 11. Các đường đi vòng thường xảy ra

Một chính sách MFA tốt phải áp ở **tất cả đường có thể cấp quyền**.

- **Legacy login:** hệ thống còn endpoint đăng nhập mật khẩu mà không đi qua IdP hoặc chính sách MFA mới.
- **API/mobile riêng:** ứng dụng web yêu cầu MFA nhưng API phát session/token từ mật khẩu hoặc một cổng yếu khác.
- **SSO từ nhiều IdP/tenant:** RP tin issuer không được phép hoặc ánh xạ subject nhầm tài khoản.
- **Fallback:** khi IdP không khả dụng, ứng dụng tự động chuyển sang OTP/email hoặc “bỏ MFA tạm”.
- **Remembered device:** cookie thiết bị quen thuộc được dùng để vượt chính sách dành cho tài nguyên nhạy cảm.
- **Recovery:** helpdesk hoặc quy trình đặt lại thiết bị được phép gắn credential mới với quá ít kiểm tra.
- **Phiên trước khi bật chính sách:** RP giữ session cũ mà không áp mức MFA mới tại điểm truy cập nhạy cảm.
- **Tài khoản ngoại lệ và tài khoản dịch vụ:** được miễn MFA nhưng vẫn truy cập tài nguyên đặc quyền.
- **Token dài hạn:** token API hoặc refresh token tiếp tục hoạt động sau khi yêu cầu MFA mới được áp dụng.

**MFA bắt buộc tại IdP không tự bảo vệ những đường chưa đi qua IdP**. Ngược lại, một màn hình MFA cục bộ ở RP không ngăn được đường API đi vòng nếu API không kiểm cùng trạng thái.

## 12. Chính sách minh họa cho tổ chức có nhiều ứng dụng

Giả sử tổ chức có cổng nhân viên A, hệ thống tài chính B và hệ thống quản trị C.

| Tài nguyên/hành động | Quyết định MFA | Nơi thực thi và xác minh |
| --- | --- | --- |
| Đăng nhập A | MFA theo chính sách tổ chức; ưu tiên passkey. | **IdP** xác thực; A kiểm kết quả và quyền. |
| Xem trang thông tin B ít nhạy cảm | Có thể dùng phiên SSO còn đủ mạnh/đủ mới. | IdP phát kết quả; B kiểm `auth_time`/assurance khi cần. |
| Duyệt thanh toán tại B | Xác thực mới và đủ mạnh; có thể cần phê duyệt nội dung giao dịch. | B quyết định theo tác vụ, yêu cầu IdP step-up **và/hoặc** xác minh giao dịch riêng. |
| Vào C với quyền quản trị | Bắt buộc phương thức **phishing-resistant** đã được xác minh. | IdP thực thi; C từ chối kết quả không đạt. |
| C thêm quản trị viên khác | Reauthentication mạnh và kiểm quyền; có thể yêu cầu hai người phê duyệt. | C quyết định nghiệp vụ, IdP/verifier cung cấp bằng chứng. |
| Bất kỳ ứng dụng nào đổi yếu tố MFA | Step-up hoặc quy trình recovery đủ mạnh. | Chủ thể quản lý credential (IdP/RP) phải kiểm quyền, audit và thông báo. |

**Đây là ví dụ chính sách**, không phải ngưỡng hay quy định áp dụng mặc định cho mọi tổ chức. Những yêu cầu về độ mới, AAL, phương thức và session lifetime phải được lựa chọn theo rủi ro thực tế.

### Logic quyết định độc lập công nghệ

```text
authorize_sensitive_request(user, rp, action, session):
    policy = resolve_policy(user.roles, rp, action)

    if not session.valid or session.revoked:
        return REQUIRE_AUTHENTICATION

    auth = session.verified_authentication_context

    if auth is missing or auth.subject != user:
        return REQUIRE_AUTHENTICATION

    if auth.issuer_not_trusted or auth.assurance_below(policy.minimum):
        return REQUIRE_STEP_UP_OR_DENY

    if policy.requires_phishing_resistant and not auth.proven_phishing_resistant:
        return REQUIRE_APPROVED_AUTHENTICATOR

    if auth.age_exceeds(policy.maximum_auth_age):
        return REQUIRE_REAUTHENTICATION

    if policy.requires_transaction_approval:
        if not approved_exact_transaction(user, session, action):
            return REQUIRE_TRANSACTION_APPROVAL

    if not authorization_allows(user, rp, action):
        return DENY

    return ALLOW_WITH_AUDIT
```

Đây là **pseudocode mô tả nguyên tắc**, không phải đoạn mã production. `verified_authentication_context` phải được tạo từ dữ liệu **đã xác minh ở phía server**, không nhận nguyên vẹn từ browser; các trường hợp policy thay đổi, credential bị thu hồi và token cũ cần được kiểm soát trong vận hành.

## 13. Quy trình chọn kiến trúc theo sáu câu hỏi

Một nhóm thiết kế có thể ra quyết định tuần tự như sau.

### Câu hỏi 1: Ứng dụng có tích hợp SSO đáng tin cậy không?

Nếu có IdP hỗ trợ OIDC/SAML, cơ chế quản lý MFA phù hợp và truyền thông tin assurance, **MFA tập trung** thường là điểm khởi đầu hợp lý. Nếu ứng dụng chưa hỗ trợ, cần đánh giá khả năng **tích hợp lại** trước khi xây một verifier riêng.

### Câu hỏi 2: RP có cần biết nội dung hành động để phê duyệt không?

Nếu chỉ là đăng nhập, IdP thường biết đủ ngữ cảnh. Nếu là **chuyển tiền, cấp quyền, đổi tài khoản thụ hưởng**, RP phải điều phối transaction binding; IdP có thể được yêu cầu xác thực mạnh, nhưng RP phải kiểm dữ liệu nghiệp vụ.

### Câu hỏi 3: IdP có thể cung cấp bằng chứng mức xác thực không?

Đối với chính sách cao, RP cần biết **phương thức đã dùng và thời điểm xác thực**, thông qua claim/hợp đồng federation được kiểm chứng. Nếu IdP chỉ báo một cờ MFA mơ hồ, phải cải thiện tích hợp, chọn profile phù hợp hoặc bổ sung kiểm chứng tại RP. **Không tự nâng mức bằng suy đoán**.

### Câu hỏi 4: Tác động khi IdP bị lỗi hoặc bị chiếm là gì?

Cần có dự phòng, giám sát, tài khoản khẩn cấp theo kế hoạch, bảo vệ quản trị IdP và recovery. **Không tự động hạ chính sách MFA** khi IdP gặp sự cố. Một verifier tại RP chỉ có giá trị bổ sung khi nó **thực sự độc lập và không có đường bypass**.

### Câu hỏi 5: Ai vận hành credential và khôi phục?

Nếu nhiều ứng dụng tự quản lý cùng người dùng, tổ chức phải chịu chi phí cấp phát, revoke, audit và hỗ trợ nhiều vòng đời authenticator. Đối với người dùng phổ thông, thống nhất vòng đời ở IdP thường giảm sai khác. Ứng dụng nhạy cảm có thể cần kiểm soát bổ sung có mục đích rõ.

### Câu hỏi 6: Đã kiểm đủ các đường cấp phiên và token chưa?

Trước khi quyết định “MFA an toàn”, cần kiểm tra **website, mobile, API, legacy login, phiên cũ, SSO, recovery và các tài khoản đặc biệt**. Kết luận chỉ có giá trị nếu mọi đường có thể vào tài nguyên nhạy cảm thực sự áp cùng chính sách.

```mermaid
flowchart TD
    A["Ứng dụng cần MFA"] --> B{"Có IdP/SSO phù hợp?"}
    B -->|Có| C["Ưu tiên MFA cơ sở tại IdP"]
    B -->|Không| D["Đánh giá tích hợp IdP<br/>hoặc verifier riêng tại RP"]
    C --> E{"RP có hành động rất nhạy cảm<br/>hoặc policy khác IdP?"}
    E -->|Không| F["RP kiểm assertion + assurance<br/>và authorization"]
    E -->|Có| G["Yêu cầu IdP step-up<br/>hoặc xác minh tại RP"]
    G --> H["Ràng buộc kết quả với<br/>đúng phiên/giao dịch"]
    D --> H
    F --> I["Kiểm toàn bộ đường truy cập,<br/>recovery, session và logout"]
    H --> I
```

## 14. Ba tình huống phân tích

### Tình huống A — IdP đã bật MFA, ứng dụng B vẫn bị chiếm

B dùng SSO nhưng vẫn có một endpoint API chấp nhận đăng nhập bằng mật khẩu đơn lẻ rồi cấp token cho cùng tài nguyên.

**Phân tích:** MFA tại IdP đã bảo vệ đường SSO, **không bảo vệ đường API đi vòng**. Trách nhiệm thuộc cả kiến trúc tích hợp lẫn điểm cấp quyền của B.

**Cần làm:** đóng hoặc kiểm soát đường đăng nhập riêng, áp policy tại API/resource server, thu hồi token có rủi ro và kiểm thử tất cả cơ chế cấp phiên.

### Tình huống B — MFA tại IdP và RP đều yêu cầu TOTP

Người dùng đăng nhập A bằng mật khẩu + TOTP tại IdP. Khi mở B, RP lại yêu cầu một mã TOTP khác. Nhóm sản phẩm cho rằng “hai lần MFA thì mạnh gấp đôi”.

**Phân tích:** nếu hai lần chỉ kiểm cùng loại bằng chứng hoặc thậm chí cùng seed, việc lặp yêu cầu không tự nâng assurance hay chống phishing. Đổi lại, người dùng có thể quen với việc nhập mã liên tục.

**Cần làm:** xác định **mục đích của lớp bổ sung**. Nếu B cần lần xác thực mới, dùng IdP reauthentication; nếu cần chống phishing, yêu cầu WebAuthn/FIDO2; nếu cần xác nhận giao dịch, gắn bằng chứng với đúng dữ liệu nghiệp vụ. Không triển khai hai lời nhắc chỉ để “đủ hai lớp”.

### Tình huống C — Ứng dụng C yêu cầu FIDO2, IdP trả MFA chung

C là bảng điều khiển quản trị, đòi phương thức chống phishing. IdP xác thực bằng push thông thường rồi phát kết quả mang nhãn chung “MFA thành công”.

**Phân tích:** C **không thể kết luận** đã đạt phishing-resistant chỉ từ nhãn chung. Việc ứng dụng “có SSO + MFA” không chứng minh lần xác thực này đạt mức đã đặt.

**Cần làm:** thống nhất chính sách tại IdP, truyền mức bảo đảm bằng cơ chế tin cậy, kiểm `acr`/`amr` theo hợp đồng tích hợp và **fail closed** nếu kết quả không đủ.

## 15. Ma trận kiểm thử tích hợp MFA

| Tình huống | Kỳ vọng |
| --- | --- |
| IdP xác thực MFA hợp lệ và RP nhận assertion đúng | RP có thể tạo phiên nếu kiểm định danh, assurance và quyền đều đạt. |
| RP nhận token mới nhưng `auth_time` cũ | Không coi là MFA vừa thực hiện; yêu cầu lại nếu policy cần độ mới. |
| RP yêu cầu WebAuthn nhưng IdP thực hiện OTP-only | RP từ chối hoặc step-up, không tự giảm yêu cầu. |
| RP chỉ nhận `amr=mfa` mà policy cần phishing resistance | Không tự coi là đủ nếu không có chứng cứ/hợp đồng khác. |
| ID token có issuer/audience sai | RP từ chối. |
| OIDC callback có `state` hoặc `nonce` không hợp lệ | RP từ chối, không tạo session. |
| SAML assertion sai recipient/audience hoặc hết hạn | SP từ chối. |
| SAML `ForceAuthn` được gửi nhưng `AuthnInstant` không đủ mới | SP không coi đã đáp ứng reauthentication khi policy yêu cầu mới. |
| IdP session tồn tại nhưng B không có session | B vẫn phải chạy federation và kiểm kết quả trước khi tạo phiên riêng. |
| Đăng xuất tại A nhưng còn IdP session | Có thể SSO lại; giao diện/kiểm thử phản ánh đúng phạm vi logout. |
| RP tự xác minh TOTP nhưng sai tài khoản federated | Không hoàn tất MFA cho tài khoản khác. |
| RP tự xác minh push nhưng gateway chỉ báo delivered | Không coi đã có bằng chứng xác thực. |
| IdP MFA thành công nhưng người dùng không có role cần thiết | RP/API từ chối theo authorization. |
| Ứng dụng web bảo vệ MFA nhưng API phát token chỉ bằng mật khẩu | Bị phát hiện là đường bypass và phải chặn. |
| RP credential bị thu hồi nhưng phiên còn sống | Áp chính sách xử lý session/revocation, không tự suy rằng mọi phiên đã hết. |
| Người dùng thêm authenticator mới chỉ bằng mật khẩu bị lộ | Enrollment/recovery policy phải chặn khi không đủ assurance. |
| IdP gặp sự cố | Không tự mở fallback yếu; dùng quy trình đã được phê duyệt. |
| Phiên B cũ truy cập hành động mới yêu cầu step-up | B yêu cầu và kiểm kết quả mới trước thao tác. |
| Approval giao dịch cho số tiền A dùng lại với số tiền B | Từ chối do transaction binding. |
| Đổi IdP/tenant nhưng email vẫn giống | Không tự liên kết tài khoản khi `(iss, sub)` khác. |
| OAuth access token được gửi như ID token đăng nhập | RP từ chối sử dụng sai loại token. |
| Logout IdP nhưng access token vẫn còn hạn | Kiểm vòng đời/revocation tại resource server; không giả định token tự vô hiệu. |
| Có hai verifier xử lý cùng một mã/challenge | Chỉ một kết quả hợp lệ được tiêu thụ, không replay/race. |
| Bật mới chính sách MFA, phiên cũ vẫn tồn tại | Tài nguyên nhạy cảm kiểm lại assurance/freshness ở điểm truy cập. |
| Người dùng không có smartphone nhưng có khóa FIDO2/PIN phù hợp | Chính sách hỗ trợ phương thức tương đương khi đáp ứng bảo mật. |
| Credential recovery giúp truy cập ngay vào B ở mức quản trị | Bị chặn nếu chưa đáp ứng điều kiện khôi phục/mức xác thực yêu cầu. |

**Thực hiện kiểm thử trong môi trường và với tài khoản được cấp quyền.** Không cần tấn công thực tế người dùng để kiểm tra các điều kiện logic và ranh giới tin cậy.

## 16. Vận hành và giám sát sau khi triển khai

### Theo dõi những gì?

- Tỷ lệ người dùng đã đăng ký yếu tố **phù hợp chính sách** tại IdP và tại RP (nếu có).
- Tỷ lệ phiên tại RP đạt mức assurance/thời điểm xác thực yêu cầu.
- Tỷ lệ login bị từ chối do `acr`, `auth_time`, issuer hoặc audience không đạt.
- Số yêu cầu step-up cho tài nguyên nhạy cảm và tỷ lệ thành công.
- Tần suất thêm/thu hồi authenticator, yêu cầu recovery và tình huống fallback.
- Sự kiện login bằng đường legacy/API không đi qua chính sách dự kiến.
- Tỷ lệ lỗi liên kết logout, refresh token còn hiệu lực sau sự kiện thu hồi.
- Tỷ lệ khóa oan, gián đoạn do IdP và nhu cầu hỗ trợ thay thiết bị.

**Audit giữa IdP–RP cần liên kết được sự kiện**, ví dụ correlation/transaction ID phù hợp và metadata đã tối thiểu hóa. Không ghi mật khẩu, OTP, TOTP seed, WebAuthn private key, cookie hay access/refresh token bản rõ vào log.

### Kế hoạch triển khai thực tế

1. **Kiểm kê ứng dụng, IdP và đường đăng nhập:** xác định tài nguyên rủi ro cao, API/legacy auth, quyền và các bên quản lý credential.
2. **Thống nhất chính sách:** chọn phương thức được phép, mức bảo đảm, reauthentication, recovery và phân công giữa IdP–RP.
3. **Kiểm thử giao thức:** ID token/assertion, `acr`/`amr`/`auth_time`, account linking, session và cả trường hợp IdP trả kết quả yếu hơn yêu cầu.
4. **Thử nghiệm với người dùng thật trong phạm vi cho phép:** trải nghiệm đăng ký, thay thiết bị, step-up, mất khóa và khả năng tiếp cận.
5. **Cưỡng chế theo nhóm:** bắt đầu từ ứng dụng/nhóm có rủi ro cao và đủ sẵn sàng; không để ngoại lệ vô thời hạn.
6. **Giám sát và rà soát:** đo bypass, recovery, session còn sót và độ chính xác của policy sau khi vai trò/tài nguyên thay đổi.

Một thay đổi trong IdP có thể ảnh hưởng đồng thời đến nhiều ứng dụng. Cần **quy trình quản lý thay đổi, rollback được kiểm soát và thông tin cho đội vận hành** trước khi siết chính sách trên diện rộng.

## 17. Checklist ra quyết định

- [ ] Đã phân biệt **IdP, MFA verifier, RP, API/resource server** và trách nhiệm của từng bên.
- [ ] Đã so sánh MFA tập trung, MFA tại RP và mô hình kết hợp dựa trên rủi ro thật.
- [ ] Không xem **SSO thành công** là bằng chứng người dùng vừa hoàn tất MFA mới.
- [ ] RP kiểm định danh, issuer/audience, chữ ký và các điều kiện giao thức của federation.
- [ ] RP kiểm mức xác thực và **`auth_time`** khi tài nguyên yêu cầu bảo đảm/độ mới cụ thể.
- [ ] `acr`/`amr` có **ngữ nghĩa đã thỏa thuận**; không tin nhãn `mfa` mơ hồ.
- [ ] IdP và RP thống nhất nhóm người dùng, ứng dụng, phương thức và yêu cầu phishing resistance.
- [ ] Đã xem xét **step-up tại IdP** trước khi tự xây một verifier riêng ở RP.
- [ ] Nếu RP cần phê duyệt giao dịch, bằng chứng phải gắn **đúng hành động và dữ liệu**.
- [ ] Không hỏi MFA hai lần chỉ để tăng số lời nhắc khi không có mục tiêu bảo mật rõ.
- [ ] Enrollment và recovery tại đúng chủ thể quản lý credential được bảo vệ theo mức rủi ro.
- [ ] Có thể thu hồi authenticator, session và token theo phạm vi phù hợp.
- [ ] Local logout, IdP logout và federated logout được mô tả và kiểm thử riêng.
- [ ] Mọi đường cấp quyền — web, mobile, API, legacy login, tài khoản ngoại lệ — đều chịu chính sách.
- [ ] Khi IdP/validator lỗi, không tự động **fail open** hay bỏ MFA.
- [ ] Session tại RP có kiểm soát độ mới, anti-fixation và authorization độc lập.
- [ ] Có phương án dự phòng và hỗ trợ tiếp cận cho người dùng không có smartphone.
- [ ] Nhật ký IdP–RP đủ tương quan để điều tra mà không làm lộ credential hoặc token.
- [ ] Đã kiểm thử token/issuer sai, phiên cũ, bypass API, recovery yếu và transaction mismatch.
- [ ] Chính sách được rà soát khi quyền, ứng dụng, phương thức hoặc kiến trúc danh tính thay đổi.

**Kết luận:** **MFA tại IdP thường phù hợp cho bảo vệ đăng nhập chung của các ứng dụng SSO** vì tập trung chính sách, credential và giám sát. **MFA tại ứng dụng phù hợp khi cần một mức xác thực hoặc phê duyệt giao dịch chuyên biệt** mà IdP chưa hoặc không thể đáp ứng. **Mô hình kết hợp** có thể tận dụng cả hai, miễn là phân định rõ ai yêu cầu, ai xác minh và ai quyết định cấp quyền. Chất lượng kiến trúc không nằm ở số màn hình xác nhận, mà ở việc **RP nhận được kết quả đáng tin cậy, áp đúng assurance/freshness, không có đường bypass và bảo vệ chặt enrollment, recovery, session lẫn giao dịch**.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)
- [OpenID Connect Core 1.0 – ID Tokens, Authentication Context, max_age](https://openid.net/specs/openid-connect-core-1_0.html)
- [OASIS SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html)
- [W3C WebAuthn Level 3 – Public Key Authentication](https://www.w3.org/TR/webauthn-3/)
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
