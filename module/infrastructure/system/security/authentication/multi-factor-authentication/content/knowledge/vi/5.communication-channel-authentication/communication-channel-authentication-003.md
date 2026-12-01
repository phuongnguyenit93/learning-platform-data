# Phê duyệt qua thông báo đẩy và ràng buộc thiết bị

**Phê duyệt qua thông báo đẩy (push approval)** là hình thức xác thực trong đó một yêu cầu đăng nhập hoặc hành động nhạy cảm được gửi tới **ứng dụng xác thực trên thiết bị đã đăng ký**. Người dùng xem yêu cầu và chọn chấp thuận hoặc từ chối. Cách này giúp giảm thao tác nhập mã thủ công, nhưng một thông báo “Approve” đơn giản **không tự chứng minh** rằng người dùng đã kiểm soát đúng thiết bị hoặc thật sự hiểu mình đang phê duyệt điều gì.

Để xác thực có ý nghĩa, hệ thống phải liên kết **tài khoản – thiết bị/authenticator – yêu cầu cụ thể – bằng chứng phản hồi – phiên đăng nhập**. Đây là bài toán **ràng buộc thiết bị (device binding)** và **ràng buộc giao dịch (transaction binding)**.

Bài thuộc chương **Xác thực qua kênh liên lạc** của mô-đun xác thực đa yếu tố (MFA). Nội dung trình bày cơ chế push, đăng ký thiết bị, luồng phê duyệt, chống **MFA fatigue/push bombing**, cách thay hoặc thu hồi thiết bị và những giới hạn bảo mật. Đây là kiến thức bảo mật **không phụ thuộc ngôn ngữ lập trình**.

Sau bài học, bạn có thể giải thích vì sao **gửi push thành công không phải xác thực thành công**, phân biệt push token với khóa ràng buộc thiết bị, mô tả điều kiện để verifier chấp nhận một phản hồi và thiết kế các phép kiểm thử an toàn.

## 1. Push approval khác OTP và khác thông báo thông thường

Một số dịch vụ xác thực bằng cách gửi mã qua SMS/email. Với **push approval**, người dùng thường thao tác trong **ứng dụng xác thực** trên thiết bị, thay vì đọc mã rồi nhập vào website.

| Cơ chế | Người dùng thực hiện | Bằng chứng mà bộ xác minh cần kiểm tra |
| --- | --- | --- |
| **SMS/email OTP** | Đọc mã và nhập vào phiên đăng nhập. | Mã hợp lệ, đúng giao dịch, còn thời hạn, chưa dùng lại; chất lượng kênh cần được đánh giá. |
| **TOTP** | Mở ứng dụng sinh mã rồi nhập mã. | Mã suy ra từ seed đã đăng ký và bước thời gian được chấp nhận. |
| **Push approval đơn giản** | Nhấn “Approve” trong ứng dụng. | Phản hồi phải đến từ kênh/app được xác thực, đúng tài khoản, thiết bị và yêu cầu; không chỉ tin một click trên client. |
| **Push + number matching** | Nhập/chọn số hiển thị ở màn hình đăng nhập trong ứng dụng xác thực. | Phản hồi hợp lệ từ thiết bị đăng ký, số khớp yêu cầu đang chờ, chính sách đạt. |
| **Push có bằng chứng mật mã từ thiết bị** | Mở ứng dụng, xác minh cục bộ khi cần, chấp thuận. | Chữ ký/MAC hoặc bằng chứng tương đương của credential đã đăng ký, gắn với challenge/giao dịch. |
| **WebAuthn/FIDO2** | Xác nhận trên authenticator theo luồng giao thức. | Chữ ký, challenge, RP ID/origin, user presence/verification và các điều kiện WebAuthn. |

**Push approval không mặc nhiên là phishing-resistant MFA.** Number matching, hiển thị vị trí/thiết bị hoặc yêu cầu mở khóa ứng dụng có thể giảm phê duyệt nhầm, nhưng không giống cơ chế ràng buộc **origin/RP ID** của WebAuthn. Nếu kẻ tấn công đánh lừa người dùng chấp thuận chính giao dịch đăng nhập của kẻ tấn công, một luồng push thông thường vẫn có thể bị vượt qua.

### Khi nào push là một yếu tố MFA?

Push thường biểu diễn **bằng chứng sở hữu** thiết bị/authenticator đã được đăng ký. Nếu hệ thống trước đó kiểm tra một yếu tố độc lập, chẳng hạn mật khẩu, và verifier kiểm chứng được bằng chứng sở hữu, đây **có thể** là quy trình MFA.

Tuy nhiên, một thông báo được gửi tới điện thoại **không tự là yếu tố**. Một lời nhấn “Đồng ý” trên giao diện giả hoặc một request JSON do client tự khai `approved=true` không có giá trị nếu server không xác thực thiết bị và giao dịch. Nếu thao tác chỉ mở lại phiên đã có mà không kiểm tra yếu tố độc lập mới, cũng không được tự gọi nó là “MFA vừa được thực hiện”.

## 2. Các thành phần và ranh giới tin cậy

| Thành phần | Vai trò | Điều cần tránh |
| --- | --- | --- |
| **Người dùng** | Khởi tạo đăng nhập hoặc xét duyệt thao tác trên thiết bị. | Cho rằng người dùng đã nhìn thấy request chỉ vì push được gửi. |
| **Ứng dụng / Relying Party (RP)** | Yêu cầu xác thực, quyết định quyền truy cập sau kết quả đáng tin cậy. | Tin một cờ “MFA passed” do trình duyệt gửi. |
| **Identity Provider (IdP) / Authentication Server** | Quản lý tài khoản, yêu cầu đăng nhập, chính sách và phiên xác thực. | Cấp session đầy đủ khi còn chờ phê duyệt. |
| **MFA Verifier** | Quản lý challenge, credential và kiểm tra phản hồi. | Chỉ kiểm tra request ID mà bỏ xác thực thiết bị. |
| **Ứng dụng authenticator trên thiết bị** | Nhận yêu cầu, hiển thị ngữ cảnh, thu xác nhận và tạo phản hồi có thể kiểm chứng. | Tự chấp thuận âm thầm chỉ vì nhận thông báo. |
| **Hệ thống chuyển push** | Ví dụ Apple Push Notification service hoặc Firebase Cloud Messaging: phân phối tín hiệu tới ứng dụng. | Xem delivery token hoặc callback “delivered” là bằng chứng người dùng đã đồng ý. |
| **Credential / Device Registry** | Lưu liên kết account–authenticator, khóa công khai/metadata, trạng thái active/revoked. | Dùng mỗi số điện thoại hoặc tên thiết bị làm căn cứ duy nhất. |
| **Session & Audit Services** | Hoàn tất đúng phiên, ghi sự kiện và hỗ trợ thu hồi. | Lưu nội dung secret hoặc cho phép replay kết quả phê duyệt. |

```mermaid
flowchart LR
    B["Trình duyệt / Client đăng nhập"] --> RP["Ứng dụng RP"]
    RP --> IDP["IdP / Authentication Service"]
    IDP --> V["MFA Verifier + Policy"]
    V <--> R["Credential & Device Registry"]
    V --> P["Dịch vụ chuyển push"]
    P --> A["Authenticator đã đăng ký<br/>trên thiết bị"]
    A -. "Bằng chứng phê duyệt<br/>qua kênh đã bảo vệ" .-> V
    V --> IDP
    IDP -. "Kết quả có thể xác minh" .-> RP
    RP --> S["Phiên ứng dụng"]
```

Sơ đồ thể hiện **vai trò chức năng**: IdP, verifier và registry có thể là một dịch vụ; phản hồi từ authenticator có thể đi tới API của IdP/verifier qua TLS, không nhất thiết đi ngược qua hệ thống chuyển push.

### Ba đường cần phân biệt

1. **Đường gửi thông báo:** verifier → dịch vụ push → ứng dụng thiết bị. Đây là **đường báo có công việc cần xem**, có thể chậm, trùng, thất lạc hoặc không được hiển thị.
2. **Đường tạo bằng chứng:** người dùng → ứng dụng authenticator → khóa/credential đã đăng ký. Đây là nơi xác nhận sự hiện diện/ý định người dùng theo chính sách.
3. **Đường trả kết quả:** authenticator → verifier → IdP/RP. Chỉ kết quả được verifier kiểm tra, đúng phiên và đúng yêu cầu mới được phép thay đổi trạng thái xác thực.

Không được đồng nhất ba đường này.

## 3. “Ràng buộc thiết bị” thực chất ràng buộc điều gì?

Từ “thiết bị tin cậy” có thể chỉ nhiều cơ chế khác nhau. Chúng **không có sức bảo vệ tương đương**.

| Dữ liệu hoặc cơ chế | Chứng minh được gì? | Không chứng minh được gì? |
| --- | --- | --- |
| **Push delivery token** | Hệ thống đẩy có địa chỉ để gửi thông báo đến một bản cài ứng dụng. | Người nào nhấn Approve, thiết bị có giữ khóa xác thực hay không, request có hợp lệ không. |
| **Device ID/installation ID** | Giúp định danh hoặc quản lý bản cài/thiết bị trong registry. | Có thể được sao chép/giả mạo tùy cách sinh và lưu; không tự là bằng chứng sở hữu. |
| **“Remember this device” cookie** | Client từng có phiên/trạng thái được ghi nhận. | Không tự chứng minh hiện tại người dùng kiểm soát một authenticator độc lập. |
| **Khóa riêng được bảo vệ trên thiết bị + khóa công khai tại verifier** | Thiết bị nắm khóa có thể tạo chữ ký cho challenge, theo chính sách bảo vệ khóa. | Không tự chứng minh người dùng hiểu yêu cầu; thiết bị bị chiếm vẫn là rủi ro. |
| **Xác minh người dùng cục bộ** | PIN, sinh trắc hoặc cơ chế mở khóa thiết bị được áp dụng trước khi sử dụng credential. | Không tự gửi bằng chứng sinh trắc tới server hoặc tự ràng buộc kết quả với một website. |
| **Attestation/đánh giá tính toàn vẹn thiết bị** | Cung cấp tín hiệu về phần cứng, môi trường hoặc xuất xứ credential tùy nền tảng. | Không bảo đảm thiết bị không có malware và không thay thế xác minh giao dịch. |

**Thiết kế nên ưu tiên:** cấp một **credential riêng cho mỗi authenticator**, với khóa riêng được bảo vệ bằng khả năng nền tảng và khóa công khai được registry lưu. Khi phê duyệt, authenticator tạo bằng chứng gắn với challenge và chi tiết giao dịch. Đây là mẫu ràng buộc mật mã mạnh hơn việc chỉ tin một delivery token.

Hệ thống có thể hỗ trợ kiểu ràng buộc khác, nhưng phải **công bố rõ mức bảo đảm và rủi ro**. Không gọi một push token hoặc fingerprint thiết bị là “khóa mật mã” nếu bản thân nó không có khả năng chứng minh sở hữu một bí mật/khóa.

## 4. Luồng đăng ký thiết bị (*enrollment/binding*)

Thiết bị phải được **đăng ký an toàn trước** khi dùng phê duyệt. Nếu người đã biết mật khẩu có thể tự thêm điện thoại của họ mà không bị kiểm tra, hệ thống đã tạo một **đường vượt MFA**.

### Các bước đăng ký được khuyến nghị

1. Người dùng vào phần quản lý yếu tố xác thực từ một **phiên đủ tin cậy**.
2. Dịch vụ yêu cầu **xác thực lại hoặc step-up** phù hợp với rủi ro thêm authenticator mới.
3. Server tạo **enrollment transaction** gắn account, thời hạn và nonce/challenge.
4. Ứng dụng authenticator cài trên thiết bị tạo hoặc kích hoạt một **credential riêng**, ví dụ cặp khóa được bảo vệ trong kho khóa an toàn của nền tảng khi khả dụng.
5. Thiết bị gửi dữ liệu đăng ký như **khóa công khai**, credential ID và bằng chứng cần thiết qua kênh được xác thực.
6. Verifier kiểm chứng challenge, quyền đăng ký, nguồn credential và bằng chứng theo chính sách; nếu áp dụng, đánh giá attestation hoặc trạng thái bảo vệ khóa.
7. Registry liên kết credential với **đúng tài khoản**, trạng thái **active**, thông tin thiết bị và chính sách sử dụng.
8. Hệ thống thử một thao tác xác minh thiết bị khi cần, **thông báo việc thêm thiết bị** qua kênh đã tin cậy và ghi audit.
9. Người dùng được hướng dẫn thiết lập **phương thức dự phòng/khôi phục** phù hợp.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Phiên quản lý tài khoản
    participant IDP as IdP / MFA Policy
    participant A as App xác thực trên thiết bị
    participant V as MFA Verifier / Registry
    U->>C: Yêu cầu thêm thiết bị
    C->>IDP: Enrollment request
    IDP->>IDP: Xác thực lại / step-up và kiểm quyền
    IDP->>V: Tạo challenge đăng ký có thời hạn
    V-->>C: Enrollment challenge
    U->>A: Xác nhận đăng ký thiết bị
    A->>A: Tạo/bảo vệ credential riêng
    A->>V: Khóa công khai + bằng chứng đăng ký
    V->>V: Kiểm challenge, account binding, policy
    V-->>IDP: Credential đã được liên kết
    IDP-->>U: Thông báo thiết bị mới được thêm
```

Sơ đồ chỉ là **mô hình luồng**, không phải protocol hoàn chỉnh. Khi thiết bị đăng ký qua QR hoặc mã ghép nối, mã này cần **ngẫu nhiên, có thời hạn, dùng một lần và gắn với giao dịch/tài khoản đúng**; không thể dùng một QR tĩnh hoặc mã dễ đoán để tự gắn thiết bị vào tài khoản.

### Những câu hỏi cần trả lời khi enrollment

- Ai có quyền thêm thiết bị? Một kẻ chỉ biết mật khẩu có đủ không?
- Khóa được tạo và bảo vệ ở đâu? Có sao lưu/đồng bộ sang thiết bị khác không, và mức bảo đảm có thay đổi không?
- Registry có credential ID riêng cho **từng thiết bị** không?
- Delivery token thay đổi khi cài lại ứng dụng hoặc OS rotation thì cập nhật thế nào mà **không tái đăng ký quyền**?
- Khi thay điện thoại, chứng minh quyền sở hữu tài khoản bằng phương thức nào nếu thiết bị cũ đã mất?
- Người dùng có nhận thông báo an toàn khi thêm/xóa thiết bị không?

**Khóa riêng tốt nhất không rời thiết bị** khi chính sách yêu cầu device-bound credential. Nếu một cơ chế cho phép đồng bộ hoặc sao lưu khóa, cần ghi rõ đây không còn là bảo đảm “một khóa chỉ nằm trên một thiết bị vật lý” như trước; chính sách phải dựa trên **đặc tính credential thực tế**, không chỉ tên gọi thiết bị.

## 5. Luồng phê duyệt đăng nhập qua push

Xét ví dụ: người dùng nhập đúng mật khẩu ở trình duyệt và IdP yêu cầu xác thực thứ hai trên điện thoại đã đăng ký.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant IDP as IdP / Login Service
    participant V as MFA Verifier
    participant P as Push Gateway
    participant A as Thiết bị đã đăng ký
    U->>B: Đăng nhập bằng yếu tố đầu
    B->>IDP: Gửi bằng chứng đầu tiên
    IDP->>IDP: Primary verified, chưa cấp phiên đầy đủ
    IDP->>V: Tạo request MFA cho account + session
    V->>V: Sinh request ID, nonce, TTL, số ghép (nếu dùng)
    V->>P: Gửi tín hiệu push tới thiết bị đã đăng ký
    P-->>A: Thông báo có yêu cầu đang chờ
    V-->>B: Hiển thị màn hình chờ / số cần đối chiếu
    U->>A: Mở app, xem chi tiết, chấp thuận hoặc từ chối
    A->>A: Xác minh người dùng cục bộ theo policy
    A->>V: Phản hồi có bằng chứng và ràng buộc giao dịch
    V->>V: Kiểm khóa, challenge, trạng thái, TTL, chống replay
    V-->>IDP: Kết quả cho đúng authentication transaction
    IDP->>IDP: Hoàn tất mức xác thực yêu cầu
    IDP-->>B: Tiếp tục luồng đăng nhập hợp lệ
```

**Những điều phải đúng trước khi cấp phiên:**

- **Yếu tố đầu tiên** đã đạt, nếu chính sách yêu cầu mật khẩu cộng push.
- Authenticator được đăng ký cho **đúng tài khoản**, còn active, chưa bị thu hồi.
- Kết quả phê duyệt đúng **request ID/challenge**, còn hạn, chưa bị tiêu thụ.
- Bằng chứng được kiểm tra theo credential của **đúng thiết bị được phép dùng**.
- Nếu chính sách yêu cầu user presence/verification, authenticator phải cung cấp bằng chứng hoặc bảo đảm tương ứng.
- **Một request chỉ được hoàn tất một lần**, không bị phê duyệt trùng qua retry hoặc kết nối song song.
- IdP/RP chỉ cấp session sau khi nhận **kết quả đáng tin cậy** từ verifier, không vì trình duyệt tự báo `approved=true`.

### Phê duyệt trong app khác việc bấm nút trên thông báo

Một thông báo trên màn hình khóa có thể bị nhìn thấy hoặc thao tác khi thiết bị chưa được mở; trải nghiệm này có rủi ro tùy nền tảng và chính sách. Với tài khoản nhạy cảm, nên đưa người dùng **vào ứng dụng authenticator**, hiển thị chi tiết yêu cầu và thực hiện xác minh cục bộ phù hợp trước khi tạo bằng chứng. Không đặt secret, token phiên hoặc dữ liệu cá nhân không cần thiết ngay trong nội dung push.

## 6. Number matching và thông tin ngữ cảnh

**Number matching** buộc người dùng đối chiếu một số ngắn ở màn hình đăng nhập với ứng dụng xác thực. Ví dụ:

1. Trình duyệt của giao dịch hợp lệ hiển thị **42**.
2. Ứng dụng authenticator hỏi “Hãy nhập hoặc chọn số đang hiển thị tại nơi bạn đăng nhập”.
3. Verifier chỉ chấp nhận nếu phản hồi từ thiết bị đăng ký khớp với **số của đúng transaction** còn hiệu lực.

Số **42** ở đây chỉ là minh họa, không phải một mã có thể dùng lại cho nhiều giao dịch.

### Number matching giúp gì?

- Buộc người dùng **liên hệ** yêu cầu push với một màn hình đang đăng nhập.
- Giảm hành vi nhấn “Approve” theo phản xạ trước một push bất ngờ.
- Tạo thêm tín hiệu để phát hiện một lời yêu cầu không thuộc hoạt động hiện tại.

### Number matching không làm được gì?

- Không tự xác minh rằng **website đang mở là website thật**.
- Không ngăn kẻ tấn công **chuyển số sang nạn nhân qua điện thoại/chat/trang phishing** để lừa họ phê duyệt một phiên của kẻ tấn công.
- Không thay thế chữ ký/bằng chứng thiết bị, chống replay hay giới hạn thử.
- Không bảo vệ session token đã bị đánh cắp sau khi MFA.

**Phân biệt:** *transaction ID/nonce* dùng để ràng buộc mật mã và trạng thái **ở server**, còn **số hiển thị** thường chỉ là yếu tố hỗ trợ người dùng nhận biết giao dịch. Số hiển thị ngắn **không nên được dùng làm bí mật xác thực duy nhất**.

### Hiển thị ngữ cảnh nào?

Ứng dụng xác thực nên trình bày đủ thông tin để người dùng đánh giá:

| Dữ liệu trên màn hình duyệt | Lợi ích | Giới hạn |
| --- | --- | --- |
| Tên dịch vụ/ứng dụng yêu cầu đăng nhập | Nhận ra dịch vụ không mong muốn. | Tên hiển thị phải do hệ thống đáng tin cậy xác định, không chỉ tin chuỗi client gửi. |
| Hành động “Đăng nhập”, “Thêm thiết bị” hoặc “Xác nhận giao dịch” | Phân biệt mức rủi ro. | Nhãn quá chung chung dễ dẫn đến nhấn nhầm. |
| Thiết bị/trình duyệt và vị trí tương đối | Gợi ý phát hiện hành vi lạ. | IP geolocation không chính xác tuyệt đối, VPN/proxy có thể làm sai. |
| Thời điểm và số matching | Giúp đối chiếu đúng yêu cầu. | Cần hạn dùng và chống yêu cầu đến muộn. |
| Nội dung giao dịch quan trọng (nếu có) | Người dùng biết **mình sắp phê duyệt điều gì**. | Dữ liệu phải được server ràng buộc nguyên vẹn với giao dịch. |

Không yêu cầu người dùng **tiết lộ mã matching cho nhân viên hỗ trợ hoặc người lạ**. Quy tắc an toàn cho người dùng là: **nếu bạn không chủ động đăng nhập hoặc không nhận ra giao dịch, hãy từ chối và báo cáo**.

## 7. Ràng buộc phản hồi với thiết bị và giao dịch

Một phản hồi phê duyệt nên có các trường hoặc tính chất tương đương:

| Trường/thuộc tính | Mục đích |
| --- | --- |
| **Account ID / subject** | Xác định tài khoản nào có quyền đăng nhập. |
| **Credential/device ID** | Chọn credential đã đăng ký, trạng thái active/revoked. |
| **Authentication transaction ID** | Gắn với yêu cầu đăng nhập cụ thể đang chờ. |
| **Challenge/nonce** | Chống tái sử dụng một phản hồi từ yêu cầu khác. |
| **Expires at / issued at** | Giới hạn thời gian chấp thuận. |
| **Action/context digest** | Gắn với “đăng nhập” hoặc chi tiết hành động nhạy cảm được chuẩn hóa tại server. |
| **User verification/presence evidence** | Cho verifier biết chính sách xác minh người dùng tại authenticator đã đạt hay chưa. |
| **Cryptographic proof** | Chứng minh thiết bị/credential sở hữu khóa và xác nhận nội dung cần bảo vệ. |
| **State transition** | Đảm bảo challenge chỉ được tiêu thụ một lần. |

### Pseudocode kiểm tra ở mức khái niệm

```text
verify_push_approval(transaction_id, device_id, proof):
    txn = load_pending_authentication_transaction(transaction_id)
    if txn is missing or expired or already_consumed:
        return DENIED

    if rate_limit_exceeded(txn.account, txn.device_id):
        return DENIED

    credential = load_active_credential(txn.account, device_id)
    if credential is missing or not_allowed_by_policy:
        return DENIED

    if not verify_cryptographic_proof(
        credential.public_key,
        txn.challenge,
        txn.account_id,
        txn.action_digest,
        proof
    ):
        return DENIED

    if not verify_user_intent_and_local_verification(txn.policy, proof):
        return DENIED

    if not atomically_consume_challenge_and_mark_transaction_verified(txn):
        return DENIED

    record_audit_without_secrets(txn)
    return VERIFIED_FOR_THIS_TRANSACTION_ONLY
```

Đây là **sơ đồ logic**, không phải code có thể triển khai trực tiếp. Trong hệ thống thật, định dạng bằng chứng, thuật toán, kiểm tra chữ ký, xử lý thiết bị và trạng thái phải được thiết kế theo một giao thức đã được đánh giá và thư viện được bảo trì. Nếu sản phẩm push không dùng khóa bất đối xứng, cần mô tả **cách bằng chứng được xác thực tương đương**; không được xem thông báo đẩy đã gửi hoặc chuỗi `device_id` là đủ.

### Ràng buộc giao dịch khi step-up

Giả sử người dùng muốn **đổi tài khoản ngân hàng nhận tiền**, **thay số điện thoại khôi phục** hoặc **thêm khóa bảo mật**. Một yêu cầu push chỉ ghi “Xác nhận” là khó đánh giá.

Thiết kế phù hợp phải gắn phản hồi với **chi tiết hành động đã chuẩn hóa tại server**; ví dụ thao tác, đích thay đổi và transaction ID. Nếu dữ liệu giao dịch thay đổi sau phê duyệt, hệ thống phải **yêu cầu xác thực lại** hoặc từ chối, không sử dụng lại phê duyệt trước đó cho giao dịch mới.

Không gửi chi tiết nhạy cảm không cần thiết qua hạ tầng push; có thể gửi thông báo tối giản để ứng dụng authenticator **tải nội dung giao dịch từ backend qua kênh bảo vệ**.

## 8. Trạng thái yêu cầu và xử lý bất đồng bộ

Push không bảo đảm đến ngay, đúng thứ tự hoặc chỉ một lần. Verifier phải quản lý **trạng thái trên server**, không quyết định theo trạng thái UI.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: Bằng chứng hợp lệ, transaction còn hạn
    PENDING --> DENIED: Người dùng từ chối
    PENDING --> EXPIRED: Hết thời hạn
    PENDING --> CANCELLED: Phiên đăng nhập bị hủy
    PENDING --> LOCKED: Abuse / quá số lần thử
    APPROVED --> CONSUMED: Hoàn tất đúng phiên và policy
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    LOCKED --> [*]
    CONSUMED --> [*]
```

Các trạng thái chỉ minh họa. Khi hiện thực:

- **Approved** phải là kết quả kiểm chứng từ verifier, không phải push gateway báo “delivered”.
- **Đến muộn:** phản hồi hợp lệ nhưng giao dịch đã hết hạn → **từ chối**; không tự mở phiên mới.
- **Đến trùng:** cùng một bằng chứng gửi hai lần → tối đa **một lần tiêu thụ thành công**.
- **Đến sai thứ tự:** “Deny” từ yêu cầu cũ không làm thay đổi giao dịch mới.
- **Đồng thời:** hai thiết bị được phép phê duyệt cùng một transaction → chính sách phải xác định ai được phép hoàn tất, chuyển trạng thái nguyên tử, tránh cấp nhiều phiên ngoài ý định.
- **Hủy login:** người dùng đóng hoặc hủy màn hình đăng nhập → hủy transaction còn chờ, không để phản hồi sau đó mở lại quyền truy cập.
- **Push không đến:** có retry có giới hạn hoặc cơ chế mở ứng dụng kiểm tra yêu cầu đang chờ; không bỏ MFA để “giữ trải nghiệm”.

Nếu dùng nhiều instance verifier, lưu trạng thái challenge trong một hệ thống **có tính nhất quán phù hợp**. Không để từng instance giữ riêng `PENDING/APPROVED` không đồng bộ rồi cùng chấp nhận một yêu cầu.

## 9. Mối đe dọa chính: MFA fatigue / push bombing

**MFA fatigue** xảy ra khi kẻ tấn công kích hoạt liên tục yêu cầu phê duyệt, hy vọng nạn nhân chán nản, mất tập trung hoặc tưởng đó là yêu cầu hợp lệ rồi chấp thuận. Đôi khi kẻ tấn công còn tự xưng nhân viên hỗ trợ để yêu cầu người dùng duyệt.

```mermaid
flowchart TD
    A["Kẻ tấn công biết yếu tố đầu tiên<br/>hoặc khai thác đường khởi tạo push"] --> B["Tạo nhiều yêu cầu MFA"]
    B --> C["Điện thoại liên tục hiện thông báo"]
    C --> D{"Người dùng có nhận ra<br/>yêu cầu không do mình tạo?"}
    D -->|Có| E["Từ chối, báo cáo, tăng cảnh báo"]
    D -->|Không| F["Nguy cơ nhấn Approve nhầm"]
    F --> G["Verifier chấp nhận phản hồi nếu các lớp bảo vệ yếu"]
    G --> H["Nguy cơ chiếm phiên"]
    I["Rate limit + number matching + hiển thị ngữ cảnh<br/>+ bằng chứng thiết bị + phát hiện abuse"] -.-> B
```

### Các biện pháp phòng vệ

1. **Giới hạn số yêu cầu push** theo tài khoản, credential, transaction và các tín hiệu nguồn. Tránh để một đối tượng ngoài ý muốn liên tục làm phiền một người dùng.
2. **Number matching** hoặc cơ chế yêu cầu thao tác có ý thức, không chỉ nhấn một nút mù.
3. Hiển thị **dịch vụ, hành động và ngữ cảnh** dễ hiểu trong authenticator.
4. Có nút **Deny / “Đây không phải tôi”** nổi bật, xử lý như sự kiện đáng ngờ khi thích hợp.
5. Yêu cầu **mở ứng dụng và xác minh cục bộ** cho tài khoản/hoạt động có rủi ro cao.
6. Dùng **challenge có thời hạn, dùng một lần**, từ chối mọi phản hồi không ràng buộc đúng.
7. Không để đường **fallback yếu hơn** được kích hoạt dễ dàng khi push bị từ chối hoặc timeout.
8. Cảnh báo khi một tài khoản liên tục **đúng mật khẩu nhưng không vượt MFA**; xem khả năng credential đầu tiên đã bị lộ.

**Lưu ý:** rate limit cần tính cả nguy cơ **từ chối dịch vụ (DoS)**. Một chính sách khóa cứng ngay sau vài request do người ngoài tạo có thể khiến nạn nhân không thể đăng nhập. Cần cân bằng giữa giảm spam, chống đoán và khả năng phục hồi hợp pháp.

## 10. Những cuộc tấn công mà push không tự ngăn được

| Đe dọa | Kịch bản | Lớp bảo vệ cần thêm |
| --- | --- | --- |
| **Phishing/social engineering** | Nạn nhân bị thuyết phục duyệt một phiên của kẻ tấn công. | Phương thức phishing-resistant như WebAuthn/FIDO2; hướng dẫn, transaction context và đánh giá rủi ro. |
| **Push fatigue** | Yêu cầu đến dồn dập cho tới khi nạn nhân nhấn nhầm. | Rate limit, number matching, hiển thị ngữ cảnh, deny/report. |
| **Thiết bị bị đánh cắp** | Điện thoại bị mất, ứng dụng vẫn mở/không khóa đủ mạnh. | Khóa ứng dụng/thiết bị, local verification, thu hồi credential. |
| **Malware hoặc app bị xâm nhập** | Thiết bị/app có thể bị điều khiển hoặc thông tin giao dịch bị thay đổi. | Bảo vệ khóa, integrity signals khi phù hợp, cảnh báo, revoke và kiểm tra giao dịch. |
| **Chiếm kênh recovery** | Kẻ tấn công thêm thiết bị của mình bằng thủ tục reset yếu. | Step-up, identity verification, quy trình hỗ trợ được phê duyệt, audit. |
| **Đánh cắp session sau MFA** | Cookie/token đã xác thực bị lấy cắp. | Session protection, token rotation/revocation, reauthentication cho hành động nhạy cảm. |
| **Replay/race** | Một phản hồi dùng để hoàn tất nhiều request. | Nonce, expiration, state transition nguyên tử, transaction binding. |
| **Push token lộ hoặc thay đổi** | Hệ thống phân phối bị lỗi hoặc token bị sao chép. | Không dùng push token làm bằng chứng; credential mật mã và cập nhật token an toàn. |
| **Lỗi ở API/legacy auth** | Một đường đăng nhập khác bỏ qua yêu cầu MFA. | Chính sách MFA áp dụng nhất quán ở IdP và mọi đường cấp phiên. |

### Push approval và phishing resistance

Number matching có thể khiến hành vi nhấn nhầm khó hơn, nhưng kẻ tấn công vẫn có thể **dùng một trang giả hoặc cuộc gọi lừa đảo để yêu cầu người dùng đọc và nhập số tương ứng**. Một chữ ký từ thiết bị chứng minh một credential đã phê duyệt dữ liệu nó được cung cấp; nếu người dùng bị lừa phê duyệt sai ngữ cảnh, chữ ký **không tự chứng minh ý định hợp lệ của người dùng**.

Với tài khoản quản trị hoặc giao dịch rủi ro cao, cân nhắc **WebAuthn/FIDO2** đáp ứng yêu cầu chống phishing theo tiêu chuẩn, kết hợp session security và quy trình recovery tương xứng.

## 11. Thay điện thoại, mất thiết bị và thu hồi

**Device binding** chỉ có ý nghĩa nếu hệ thống quản lý được toàn bộ vòng đời của authenticator.

### Khi người dùng đổi điện thoại

Một quy trình an toàn có thể là:

1. Dùng **thiết bị cũ hoặc yếu tố dự phòng đủ mạnh** để xác minh yêu cầu thêm thiết bị mới.
2. Thực hiện enrollment mới với credential riêng cho điện thoại mới.
3. Xác minh thử thành công, sau đó quyết định giữ cả hai thiết bị hay thu hồi thiết bị cũ theo chính sách.
4. Ghi audit, thông báo qua kênh đã đăng ký và cho phép người dùng xem danh sách thiết bị active.

Không **sao chép thẳng push token** hoặc giả định cài lại ứng dụng đồng nghĩa còn sở hữu credential cũ. Khóa có thể bị xóa khi cài lại hoặc có chính sách backup/sync riêng; phải xác minh tình trạng credential thay vì dựa trên tên thiết bị.

### Khi mất hoặc nghi bị chiếm thiết bị

- Cho người dùng **báo mất**, khóa/thu hồi credential của thiết bị đó bằng một đường có xác minh danh tính.
- Không chấp nhận bằng chứng mới từ credential đã bị revoke.
- Xem xét **các giao dịch và session đang chờ**, hủy yêu cầu push cũ và đánh giá có cần thu hồi session không.
- Thông báo việc xóa/thêm thiết bị bằng kênh tin cậy; ghi dấu vết quản trị.
- Hướng dẫn đăng ký lại qua phương thức dự phòng hoặc quy trình recovery thích hợp.

### Recovery là đường có rủi ro cao

Nếu người dùng chỉ cần biết mật khẩu để bấm “Không có điện thoại” rồi thêm authenticator mới, kẻ tấn công đã biết mật khẩu có thể **đi vòng MFA**.

Phải phân tách **quyền sử dụng phiên đã xác thực**, **quyền thay đổi authenticator** và **quyền thực hiện recovery**. Các hành động có rủi ro cao cần reauthentication/step-up hoặc xác minh danh tính theo chính sách, có giới hạn thử, audit và thông báo.

Không coi **số điện thoại, SMS hoặc email** là bằng chứng danh tính đủ mạnh cho mọi tình huống. Các kênh này có thể bị chuyển tiếp, chiếm hộp thư hoặc SIM swap.

## 12. Push approval trong hệ thống dùng IdP và SSO

Một ứng dụng RP có thể không tự phát push. Thường **IdP** quản lý đăng nhập, MFA verifier và credential registry, rồi phát hành một **assertion/token** theo giao thức như OpenID Connect (OIDC) hoặc SAML.

Đường trách nhiệm:

1. RP bắt đầu một yêu cầu xác thực hợp lệ với IdP.
2. IdP thực hiện yếu tố đầu tiên và yêu cầu push theo chính sách.
3. Verifier nhận và kiểm tra bằng chứng từ authenticator đã đăng ký.
4. IdP hoàn tất transaction, phát hành kết quả xác thực.
5. RP kiểm tra chữ ký, issuer, audience, thời hạn và các ràng buộc giao thức tương ứng, rồi mới tạo phiên ứng dụng.
6. RP áp dụng **authorization** cho tài nguyên; MFA không tự trao quyền quản trị.

Nếu IdP phát hành `acr`, `amr` hoặc `auth_time`, RP có thể sử dụng các claim này theo **hợp đồng tin cậy đã thiết kế** để xác định mức/phương thức xác thực và thời điểm xác thực. Không giả định mọi IdP đều dùng cùng giá trị `amr` hoặc rằng một chuỗi “push” tự bảo đảm đủ mức bảo vệ.

### Đừng nhầm việc phê duyệt đăng nhập với phê duyệt giao dịch

Một push “Bạn đang đăng nhập?” không tự cho phép sau đó đổi tài khoản thanh toán, thêm credential hay xuất dữ liệu nhạy cảm. Với hành động có rủi ro cao, cần **step-up/freshness** và có thể cần **transaction-specific approval** được ràng buộc với nội dung hành động. Kết quả xác thực cũ không nên được dùng mãi cho một thao tác mới.

## 13. Quan sát, cảnh báo và bảo vệ dữ liệu

Những log hữu ích cho việc điều tra MFA bao gồm:

- **Request ID**, account/credential ID đã tối thiểu hóa, trạng thái tạo – gửi – chờ – approve – deny – expired – consumed.
- Thời điểm, phương thức, trạng thái thiết bị active/revoked, số lần retry và lý do lỗi tổng quát.
- Tần suất push theo tài khoản và thời gian, các trường hợp **deny** hoặc “not me”.
- Sự kiện thêm/xóa/đổi thiết bị và recovery, cùng actor/phê duyệt liên quan.
- Tỷ lệ delivery failure, lỗi verifier, số request được phê duyệt nhưng transaction đã hết hạn.
- Hoạt động đăng nhập trái phép sau khi primary factor đã đạt.

**Không ghi:** private key, token phiên, mã recovery, seed OTP, raw biometric, nội dung challenge nhạy cảm hoặc push payload có dữ liệu cá nhân không cần thiết. Push delivery token cũng phải được bảo vệ như định danh nhạy cảm của ứng dụng/thiết bị, dù nó **không phải yếu tố xác thực**.

### Một số chỉ số chất lượng

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| Tỷ lệ phê duyệt hợp lệ / request | Người dùng có hoàn tất được luồng không? |
| Deny / “not me” tăng đột biến | Có dấu hiệu push fatigue, credential đầu tiên bị lộ hoặc lỗi sản phẩm? |
| Push mỗi tài khoản trên một khoảng thời gian | Có request bombing hoặc lặp thông báo ngoài ý muốn? |
| Thời gian từ request đến xác minh | Có sự cố đường push hay trải nghiệm khó hiểu? |
| Tỷ lệ approve sai transaction/hết hạn | Có lỗi trạng thái hoặc replay/race? |
| Số lần thay/reset authenticator | Recovery có trở thành đường khai thác yếu? |
| Số tài khoản dùng WebAuthn/FIDO2 | Độ bao phủ phương thức chống phishing cho các nhóm rủi ro? |

Không đặt mục tiêu “tỷ lệ Approve càng cao càng tốt” mà bỏ qua yêu cầu đáng ngờ; **Deny đúng** cũng là một kết quả bảo mật thành công.

## 14. Ví dụ phân tích một lần đăng nhập bị từ chối

Giả sử người dùng đang làm việc trên máy tính, chưa hề yêu cầu đăng nhập mới, nhưng điện thoại nhận push:

```text
Dịch vụ: Cổng quản trị tổ chức
Hành động: Đăng nhập từ trình duyệt mới
Thời gian: 14:32
Yêu cầu: Vui lòng xác nhận
```

**Người dùng nên:** không phê duyệt, chọn **Deny / Not me** và báo qua kênh hỗ trợ bảo mật chính thức. Không đọc số number matching cho người gọi tự xưng nhân viên hỗ trợ.

**Hệ thống nên:**

1. Đóng yêu cầu đăng nhập tương ứng, không tạo phiên.
2. Ghi sự kiện từ chối và điều tra xem yếu tố đầu tiên có bị lộ không.
3. Giới hạn các yêu cầu push tiếp theo nếu có dấu hiệu spam.
4. Cảnh báo người dùng về các hoạt động liên quan và hỗ trợ đổi credential nếu có căn cứ.
5. Kiểm tra xem có đường đăng nhập khác hoặc session cũ đang bị lạm dụng không.

**Không kết luận ngay:** “có push lạ chắc chắn mật khẩu bị lộ”. Một số hệ thống cho tạo yêu cầu push ở những trạng thái khác nhau hoặc có lỗi tích hợp. Nhưng đây là **tín hiệu đáng điều tra**, không được coi là bình thường.

## 15. Ma trận kiểm thử chức năng và bảo mật

| Tình huống | Điều kiện kiểm thử | Kỳ vọng |
| --- | --- | --- |
| **Luồng hợp lệ** | Primary đạt, thiết bị đã đăng ký nhận push, người dùng phê duyệt đúng request. | Verifier xác nhận bằng chứng và cấp kết quả cho **đúng transaction**. |
| **Push chỉ được gửi** | Gateway báo delivered nhưng chưa có phản hồi thiết bị. | Transaction vẫn **PENDING**, không cấp phiên. |
| **Sai thiết bị** | Phản hồi dùng credential không thuộc tài khoản. | Từ chối. |
| **Thiết bị bị thu hồi** | Chữ ký từ credential đã revoked. | Từ chối dù bằng chứng có thể kiểm tra mật mã. |
| **Sai number matching** | Số đối chiếu không thuộc transaction. | Không phê duyệt; xử lý theo chính sách giới hạn thử. |
| **Replay** | Gửi lại bằng chứng đã được chấp nhận. | Từ chối lần sau; không tạo thêm phiên. |
| **Yêu cầu hết hạn** | Approve đến sau TTL. | Từ chối, không tự khôi phục request cũ. |
| **Đăng nhập bị hủy** | Người dùng hủy ở trình duyệt trước khi approve. | Không cho phản hồi đến muộn hoàn tất login. |
| **Hai phản hồi đồng thời** | Hai thiết bị/instance xử lý một transaction. | Tối đa một chuyển trạng thái thành công. |
| **Push bị gửi trùng** | Gateway gửi cùng thông báo nhiều lần. | Một transaction duy nhất, không có nhiều cơ hội cấp phiên. |
| **Người dùng chọn Deny** | Có phản hồi từ chối hợp lệ. | Transaction không thể được phê duyệt lại bằng response cũ. |
| **Push bombing** | Nhiều request trong khoảng ngắn. | Rate limit/cảnh báo, không làm phiền người dùng vô hạn. |
| **Thay/cài lại ứng dụng** | Delivery token đổi hoặc credential không còn. | Không tự tin rằng đó là thiết bị đã ràng buộc; cần xác minh/đăng ký lại phù hợp. |
| **Lộ push delivery token** | Có thể gửi thông báo nhưng không giữ khóa authenticator. | Không được giả mạo được approval hợp lệ chỉ bằng token. |
| **Recovery không đủ quyền** | Kẻ chỉ biết mật khẩu cố thêm authenticator mới. | Bị chặn bởi chính sách step-up/recovery. |
| **Đăng nhập từ phiên khác** | Phản hồi của transaction A được gửi cho B. | Từ chối vì sai challenge/transaction binding. |
| **Thao tác nhạy cảm bị đổi sau approval** | Đích giao dịch thay đổi giữa yêu cầu và lúc áp dụng. | Phê duyệt cũ không có hiệu lực cho dữ liệu mới. |
| **Kênh push offline** | Thiết bị không nhận thông báo. | Có retry/fallback được kiểm soát, không tự bỏ qua MFA. |

**Cách thử:** dùng tài khoản, thiết bị và hệ thống **staging** thuộc quyền kiểm thử. Không dùng thông tin đăng nhập thật của người khác, không tạo spam push cho tài khoản người dùng ngoài phạm vi được cho phép.

## 16. Checklist thiết kế và vận hành

- [ ] Phân biệt rõ **push delivery** với **bằng chứng phê duyệt từ authenticator**.
- [ ] Không dùng push token, device ID hoặc trusted-device cookie làm bằng chứng sở hữu duy nhất.
- [ ] Enrollment gắn credential **riêng cho từng authenticator** với tài khoản sau xác thực lại/step-up thích hợp.
- [ ] Credential và khóa được bảo vệ trong suốt vòng đời; registry hỗ trợ active/revoked.
- [ ] Challenge/transaction có ID, nonce, thời hạn, account binding và hành động cần xác nhận.
- [ ] Verifier chỉ chấp nhận phản hồi đã kiểm tra thiết bị, đúng transaction và chính sách.
- [ ] Sử dụng number matching hoặc cách thể hiện ý định người dùng rõ ràng, biết **giới hạn chống phishing** của nó.
- [ ] Hiển thị tên dịch vụ, hành động, thời điểm và ngữ cảnh đáng tin cậy cho người dùng.
- [ ] Không phê duyệt âm thầm chỉ vì push đã đến; xem xét local user verification cho hoạt động nhạy cảm.
- [ ] Mọi request chỉ được tiêu thụ một lần, cập nhật trạng thái nguyên tử khi có retry/đồng thời.
- [ ] Hủy, hết hạn và từ chối đều không để lại quyền đăng nhập ngoài ý định.
- [ ] Có rate limit cho push bombing, chính sách xử lý Deny/Not me và cảnh báo bất thường.
- [ ] Có quy trình thay/mất/thu hồi thiết bị, recovery không yếu hơn yêu cầu bảo mật tài khoản.
- [ ] Kết quả MFA tới RP phải đi qua giao thức đáng tin cậy, gắn đúng phiên; RP kiểm tra authorization riêng.
- [ ] Giao dịch nhạy cảm dùng step-up và transaction binding thay vì dùng lại push xác thực cũ.
- [ ] Các logs không chứa secret, dữ liệu sinh trắc thô hoặc token phiên; có giới hạn quyền xem và thời gian lưu.
- [ ] Đã kiểm thử replay, race, sai thiết bị, sai transaction, push đến muộn, recovery bypass và thiết bị bị revoke.
- [ ] Các nhóm rủi ro cao được đánh giá nhu cầu **phishing-resistant MFA** như WebAuthn/FIDO2.

**Kết luận:** Push approval chỉ an toàn khi một **yêu cầu xác thực có giới hạn** được gắn với **thiết bị/authenticator đã đăng ký**, và verifier kiểm chứng được **bằng chứng phản hồi cho đúng tài khoản, đúng giao dịch, đúng thời điểm**. Push delivery token chỉ giúp chuyển thông báo; nó không phải yếu tố xác thực. Number matching và ngữ cảnh giúp giảm phê duyệt nhầm, nhưng không loại bỏ phishing hoặc chiếm phiên. Hệ thống cần kết hợp đăng ký thiết bị an toàn, chứng minh sở hữu credential, kiểm soát ý định người dùng, chống replay, giới hạn lạm dụng và recovery chặt chẽ.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management (out-of-band authentication)](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/)
- [OpenID Connect Core — Authentication and ID Tokens](https://openid.net/specs/openid-connect-core-1_0.html)
