# Phương án khi nhà cung cấp MFA không khả dụng mà không mở đường vòng mặc định

> **Chương:** Lựa chọn phương thức và chính sách  
> **Module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA), các yếu tố và mức bảo đảm liên quan. Bài học thuộc **an toàn thông tin nói chung**, không phụ thuộc ngôn ngữ lập trình, sản phẩm hay nhà cung cấp cụ thể.

## 1. Bài toán: dịch vụ MFA lỗi, có nên tạm bỏ MFA?

Một tổ chức dùng mật khẩu và thông báo đẩy (*push*) từ nhà cung cấp MFA bên ngoài. Sáng đầu tuần, dịch vụ push gặp lỗi diện rộng. Người dùng vẫn nhập được mật khẩu nhưng không nhận được yêu cầu phê duyệt. Bộ phận vận hành đề xuất: “Tắt yêu cầu MFA trong hai giờ để mọi người làm việc”.

Đây là một **đề xuất rủi ro cao**. Trong thời gian tắt MFA, bất kỳ kẻ nào đã có mật khẩu bị lộ cũng có thể đi qua đường đăng nhập mới mà trước đó bị chặn. Kẻ tấn công cũng có thể **cố tình gây nghẽn hoặc lợi dụng sự cố** để tạo áp lực yêu cầu tổ chức nới lỏng kiểm soát.

Mục tiêu đúng không phải “khôi phục đăng nhập bằng mọi giá” mà là:

> **Duy trì khả năng thực hiện công việc cần thiết bằng đường xác thực đã được thiết kế, kiểm thử và phê duyệt trước — không tự động thay yêu cầu đa yếu tố bằng mật khẩu đơn lẻ.**

Bài học hướng dẫn chọn phương án trước, trong và sau khi nhà cung cấp MFA không khả dụng. Trọng tâm là chính sách, tính độc lập của phương thức dự phòng, quy trình khẩn cấp và bảo vệ tài khoản; **không phải** hướng dẫn vô hiệu hóa MFA hay cấu hình một sản phẩm cụ thể.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lỗi **kênh gửi mã/push**, lỗi **bộ xác minh MFA** và lỗi **toàn bộ nhà cung cấp danh tính (IdP)**.
2. Giải thích vì sao **fail secure** không đồng nghĩa bỏ mặc tính sẵn sàng, và **fail operational** không có nghĩa bỏ xác thực.
3. Đánh giá tính độc lập của một phương thức dự phòng: thiết bị, mạng, verifier, IdP, kho khóa, đăng ký và khôi phục.
4. Thiết kế phương thức MFA dự phòng **được liên kết trước sự cố** và vẫn đáp ứng yêu cầu bảo đảm của hành động.
5. Phân biệt **đăng nhập dự phòng**, **khôi phục tài khoản** và **quyền truy cập khẩn cấp/break-glass**.
6. Lập ma trận quyết định cho người dùng thường, giao dịch nhạy cảm và tài khoản đặc quyền.
7. Xây dựng quy trình kích hoạt, giám sát, kết thúc tình trạng khẩn cấp và kiểm thử định kỳ.
8. Phát hiện những “đường vòng mặc định” như tắt MFA toàn tổ chức, tự chuyển về SMS hoặc cấp quyền qua helpdesk không có kiểm chứng.

## 2. Xác định đúng lớp sự cố trước khi chọn phương án

Tên gọi “MFA bị lỗi” quá rộng. Một hệ thống xác thực có nhiều thành phần; phương án dự phòng chỉ hữu ích nếu **không phụ thuộc vào chính thành phần đang hỏng**.

| Lớp gặp lỗi | Ví dụ triệu chứng | Thành phần còn có thể hoạt động | Nhận định cần kiểm tra |
|---|---|---|---|
| **Kênh chuyển phát** | Push không tới điện thoại; SMS/voice bị trễ | Verifier và IdP vẫn xử lý yêu cầu; TOTP hoặc khóa mật mã có thể còn dùng được | Có phương thức khác được liên kết và xác minh độc lập với kênh hỏng không? |
| **Ứng dụng MFA/SDK** | Push được gửi nhưng xác minh thất bại; lỗi xác nhận thiết bị | Một verifier khác hoặc phương thức có luồng kiểm tra khác, nếu đã tích hợp | Phương thức “dự phòng” có thật sự dùng đường xử lý độc lập không? |
| **Dịch vụ xác minh MFA** | Không thể xác minh mã hoặc kiểm tra trạng thái authenticator | Có thể còn IdP, nhưng bước MFA đang thiếu | Không được tự phát hành phiên đủ AAL bằng cách bỏ kết quả MFA |
| **IdP/SSO toàn bộ** | Không phát hành token/assertion; redirect đăng nhập lỗi | Có thể còn ứng dụng và phiên hiện hành, nhưng không có xác thực mới | Chỉ đổi từ push sang TOTP trong **cùng IdP** có giải quyết được không? |
| **Mạng/DNS/TLS/đường định tuyến** | Chỉ một vùng hoặc site không nối được IdP | Vùng khác, đường mạng dự phòng có thể hoạt động | Có thể chuyển tuyến mà vẫn duy trì xác thực và kiểm tra chứng chỉ không? |
| **Tài khoản/thiết bị cá nhân** | Một người mất điện thoại hoặc khóa bảo mật | Nhà cung cấp vẫn bình thường | Đây là **mất authenticator**, thường dùng backup hoặc recovery; không phải outage diện rộng |
| **Sự cố bảo mật** | Nhà cung cấp bị nghi bị xâm nhập hoặc khóa ký bị lộ | Có thể một phần hệ thống vẫn phản hồi | Không được coi endpoint “còn hoạt động” là đủ đáng tin để tiếp tục xác thực |

### 2.1. Sơ đồ phụ thuộc

~~~mermaid
flowchart LR
    U["Người dùng"] --> RP["Ứng dụng / Relying Party"]
    RP --> IDP["IdP / SSO"]
    IDP --> V["MFA verifier"]
    V --> P["Push gateway"]
    V --> S["SMS / PSTN provider"]
    V --> T["TOTP / mật mã khóa công khai"]
    IDP --> A["Phát hành token / assertion"]
    A --> RP
~~~

Sơ đồ chỉ mô tả một kiến trúc điển hình, không phải mọi sản phẩm. **TOTP hoạt động offline ở ứng dụng tạo mã** nhưng verifier vẫn phải kiểm tra mã; **FIDO2/WebAuthn không cần push** nhưng RP/IdP vẫn cần xử lý challenge, chữ ký, phiên và chính sách. Vì vậy nếu **IdP chết hoàn toàn**, một khóa bảo mật hay ứng dụng TOTP vẫn còn trong tay người dùng **không tự làm cho đăng nhập mới hoạt động**.

### 2.2. Đừng nhầm lỗi khả dụng với lỗi tin cậy

Một timeout có thể do mạng, quá tải hoặc dịch vụ bị tấn công. Một lỗi “không nhận được phản hồi MFA” **không phải bằng chứng rằng người dùng đã xác thực thành công**.

Trong mọi trường hợp, hệ thống nên phân biệt ít nhất:

~~~text
AUTHENTICATED: Có bằng chứng xác thực hợp lệ theo chính sách.
DENIED: Đã xác định không đáp ứng chính sách hoặc xác thực thất bại.
UNAVAILABLE: Không thể đưa ra quyết định xác thực tin cậy.
~~~

**`UNAVAILABLE` không được tự chuyển thành `AUTHENTICATED`.** Kết quả “không biết” khác với “đã chứng minh đúng người”.

## 3. Các nguyên tắc không được phá vỡ khi khôi phục dịch vụ

### 3.1. Bất biến bảo mật

Một chính sách dự phòng phải giữ các điều kiện:

1. **Không có phiên mới vượt mức bảo đảm thực đạt.** AAL của lần đăng nhập phụ thuộc phương thức đã dùng, không phụ thuộc mức người dùng đăng ký được trong tài khoản.
2. **Không thay kết quả MFA thiếu bằng `allow`.** Timeout, HTTP lỗi hoặc callback không tới phải được xử lý như trạng thái chưa xác thực.
3. **Không tự thay đổi chính sách cho toàn bộ người dùng.** Quyền truy cập khẩn cấp chỉ dành cho đối tượng và phạm vi đã được duyệt.
4. **Không thay bước thứ hai bằng một thử thách cùng yếu tố.** Mật khẩu + câu hỏi bí mật không tạo hai yếu tố.
5. **Không dùng khôi phục tài khoản như đường đăng nhập nhanh cho mọi lần outage.** Recovery có mục tiêu, bằng chứng và kiểm soát riêng.
6. **Không nâng quyền chỉ vì xác thực thành công.** Authorization và phê duyệt giao dịch vẫn áp dụng.
7. **Mọi ngoại lệ phải có chủ sở hữu, thời gian, mục đích, nhật ký và bước thu hồi.**

### 3.2. Fail secure và fail operational

- **Fail secure (thất bại an toàn):** nếu không xác minh đủ yếu tố thì không cấp **quyền truy cập mới** vào tài nguyên yêu cầu MFA. Đây là hành vi mặc định cho hành động nhạy cảm.
- **Fail operational (duy trì vận hành):** vẫn có một **con đường được chuẩn bị trước** để khôi phục chức năng quan trọng trong lúc thành phần gặp lỗi, nhưng phải có xác thực/ủy quyền phù hợp và cơ chế kiểm soát bổ sung.

Ví dụ **fail operational đúng**: quản trị viên trực ca dùng tài khoản khẩn cấp riêng với khóa bảo mật phần cứng chống phishing, đi qua đường xác minh không phụ thuộc IdP đang hỏng, để khôi phục IdP; sự kiện được cảnh báo và kiểm toán.

Ví dụ **fail open không được chấp nhận làm mặc định**: mọi tài khoản chỉ cần mật khẩu trong lúc push lỗi, không cần bằng chứng khác, không giới hạn tài nguyên hoặc thời gian.

Trong hệ thống có yêu cầu an toàn tính mạng, dịch vụ thiết yếu hoặc nghĩa vụ đặc biệt, tổ chức có thể cần **phương án tiếp tục hoạt động theo quy trình đã đánh giá pháp lý/rủi ro**. Không từ đó suy ra MFA được miễn trừ tự động; phải thiết kế riêng quyền truy cập khẩn cấp và ghi nhận rủi ro còn lại.

## 4. Thế nào là một phương thức dự phòng thật sự độc lập?

Hai biểu tượng “Push” và “TOTP” trong màn hình đăng nhập chưa đủ để chứng minh hai phương án độc lập. Cần kiểm tra **nhiều trục phụ thuộc**.

| Trục độc lập | Câu hỏi đánh giá | Ví dụ phụ thuộc chung |
|---|---|---|
| **Authenticator** | Người dùng còn thiết bị/khóa thứ hai độc lập không? | Cả passkey và mã TOTP chỉ có trên điện thoại vừa bị mất |
| **Kênh chuyển phát** | Phương thức thay thế có cần cùng push/SMS gateway không? | Chuyển từ push sang SMS nhưng cùng nhà cung cấp trung gian bị lỗi |
| **Verifier** | Ai kiểm mã/chữ ký và trạng thái đã liên kết? | Cả hai phương thức vẫn gọi cùng API MFA đang sập |
| **IdP / phát hành phiên** | Có đường tạo phiên khác được thiết kế và tin cậy không? | TOTP vẫn đúng nhưng IdP không thể phát hành token |
| **Hạ tầng vận hành** | Có phụ thuộc chung DNS, region, database, secret store, mạng không? | Hai vùng nhưng cùng kho khóa không khả dụng |
| **Khôi phục/đăng ký** | Có thể dùng authenticator dự phòng **đã liên kết trước sự cố**? | Cần đăng ký mới nhưng hệ thống binding cũng đang lỗi |
| **Con người/quy trình** | Có người được ủy quyền, thiết bị và runbook khi khẩn cấp? | Người giữ khóa dự phòng không liên lạc được hoặc nghỉ việc |
| **Nhật ký/giám sát** | Có thể ghi nhận và điều tra sử dụng dự phòng không? | Kênh alert cùng phụ thuộc nhà cung cấp đang lỗi |

**Độc lập tuyệt đối thường khó đạt.** Đánh giá phải nêu rõ **common-mode failure** chấp nhận được và những phụ thuộc cần tách trước khi gọi giải pháp là “backup”.

### 4.1. Ma trận phương án theo loại outage

| Phương án | Push/SMS không tới nhưng verifier còn tốt | MFA verifier không hoạt động | IdP toàn bộ không hoạt động |
|---|---|---|---|
| **TOTP đã đăng ký** | **Có thể** nếu verifier còn xác minh TOTP | Thường **không**, nếu dùng cùng verifier | **Không** nếu vẫn phụ thuộc IdP đó |
| **Khóa bảo mật WebAuthn đã đăng ký** | **Có thể** nếu luồng WebAuthn/IdP còn hoạt động | **Chỉ khi** được xác minh qua đường độc lập | **Không** nếu IdP là nơi duy nhất phát hành phiên |
| **Một kênh SMS khác** | **Chỉ khi** sự cố và rủi ro PSTN cho phép | Thường không giải quyết lỗi verifier | Không giải quyết IdP lỗi |
| **IdP thứ hai có federation/failover đã cấu hình** | Có thể nhưng thường không cần | **Có thể** nếu thật sự độc lập và RP chấp nhận có kiểm soát | **Có thể** nếu có sẵn trust, binding, policies và route hoạt động |
| **Tài khoản quản trị khẩn cấp riêng** | Có thể giúp sửa lỗi | Có thể giúp sửa lỗi nếu đường xác thực độc lập | **Chỉ khi** nơi cấp quyền khẩn cấp không phụ thuộc IdP đã hỏng |
| **Recovery code** | Hữu ích trong quy trình recovery hợp lệ khi hệ thống còn xử lý | **Không giúp** nếu CSP/verifier không thể kiểm tra | **Không giúp** nếu toàn bộ IdP/CSP không hoạt động |

“Có thể” là **điều kiện cần kiểm chứng bằng thử nghiệm**, không phải cam kết dịch vụ dự phòng luôn hoạt động.

### 4.2. Chọn dự phòng bằng sức kháng phishing, không chỉ độ tiện

- **Khóa bảo mật FIDO2/WebAuthn:** tốt cho phishing resistance nếu RP ID/origin và toàn bộ giao thức được xác minh đúng; phải xét verifier và IdP có sẵn hay không.
- **Passkey gắn thiết bị hoặc đồng bộ có UV:** có thể hỗ trợ AAL2 nếu đáp ứng tiêu chuẩn; đồng bộ có rủi ro recovery của hệ sinh thái khác với khóa không thể xuất.
- **TOTP:** có thể tạo MFA với mật khẩu, không cần kênh push/SMS để sinh mã; **không chống phishing** khi người dùng nhập mã tay.
- **SMS/voice:** có thể dùng trong giới hạn chính sách phù hợp; mạng PSTN là phương thức **restricted** theo NIST và bị ảnh hưởng bởi SIM swap, chuyển số hoặc nghẽn mạng.
- **Mã khôi phục:** phục vụ quy trình recovery do CSP quản lý, không phải chứng cứ tự động rằng một lần đăng nhập vẫn đạt AAL trước đó.

**Không chuyển sang phương thức yếu hơn chỉ vì “nút đó còn chạy”.** Phải kiểm tra AAL yêu cầu, các điều kiện của phương thức thay thế và đường khôi phục.

## 5. Chuẩn bị từ trước: phương thức dự phòng phải được liên kết khi hệ thống bình thường

### 5.1. Đăng ký nhiều authenticator trước khi có sự cố

NIST SP 800-63B-4 khuyến khích người dùng có **ít nhất hai phương thức xác thực riêng biệt**, và yêu cầu nhà cung cấp quản lý tài khoản cho phép liên kết nhiều authenticator. Việc thêm authenticator phải được bảo vệ bằng xác thực phù hợp và gửi **thông báo độc lập** để người dùng nhận biết thay đổi trái phép.

Một chương trình chuẩn bị nên:

1. **Phân loại người dùng:** phổ thông, nghiệp vụ quan trọng, vận hành dịch vụ, quản trị đặc quyền.
2. **Chọn phương thức chính:** ưu tiên chống phishing nếu rủi ro cao.
3. **Chọn phương thức dự phòng:** khác thiết bị hoặc khác đường xác minh khi mô hình đe dọa yêu cầu.
4. **Liên kết khi hệ thống bình thường:** xác minh quyền tài khoản và bằng chứng authenticator mới, không đợi tới sự cố mới cấp.
5. **Thử cả hai đường:** xác minh thực tế với các tài khoản kiểm thử.
6. **Theo dõi độ phủ:** số tài khoản có phương thức dự phòng thực sự dùng được, không chỉ số nút đã bật trên giao diện.
7. **Quản lý vòng đời:** thay người phụ trách, mất thiết bị, hết hạn chứng chỉ, rotate khóa, thay nhà cung cấp và revoke.

Ví dụ: quản trị viên có passkey chính trên laptop công việc và **một khóa bảo mật dự phòng độc lập** lưu ở nơi an toàn. Nhưng nếu cả hai vẫn phụ thuộc **cùng IdP đã sập**, chúng chỉ giải quyết **mất thiết bị/phương thức**, không giải quyết **IdP outage**.

### 5.2. Không dựa vào đăng ký nhanh trong tình trạng khẩn cấp

Khi provider đang lỗi, việc “cho phép thêm TOTP bằng mật khẩu” sẽ vô tình tạo đường tấn công: bất kỳ ai có mật khẩu bị rò rỉ cũng có thể liên kết thiết bị của chính mình.

**Quy trình đăng ký mới là thao tác nhạy cảm**, phải duy trì mức xác thực thích hợp hoặc quy trình recovery riêng đã được thiết kế. Dù mục đích là phục hồi vận hành, không biến lỗi MFA thành lý do hạ yêu cầu binding.

### 5.3. Khả năng tiếp cận là một phần của chính sách dự phòng

Không phải người dùng nào cũng có smartphone, sóng di động, cảm biến sinh trắc hoặc khóa bảo mật rời. Tổ chức nên hỗ trợ các phương thức thay thế **đạt mức bảo đảm cần thiết**, và dự trù thiết bị/chi phí/đào tạo trước sự cố.

Việc cho phép sử dụng một phương thức thay thế **không** nên đồng nghĩa mọi người buộc phải chấp nhận SMS hoặc nhờ helpdesk tắt MFA.

## 6. Ma trận chính sách theo tài nguyên và trạng thái

Một chính sách tốt trả lời **ai được làm gì, trong trạng thái sự cố nào, với bằng chứng xác thực nào**. Dưới đây là **ví dụ minh họa**, không phải quy định AAL cố định cho mọi ngành.

| Nhóm hành động | Khi MFA hoạt động | Khi kênh push/SMS lỗi, verifier vẫn tốt | Khi không xác minh MFA/IdP được |
|---|---|---|---|
| **Nội dung công khai** | Cho truy cập theo chính sách thông thường | Không cần MFA nếu vốn không cần đăng nhập | Có thể tiếp tục cung cấp nội dung công khai |
| **Người dùng đăng nhập xem dữ liệu riêng tư** | Yêu cầu AAL phù hợp dữ liệu | Dùng authenticator dự phòng **đã liên kết**, đủ AAL | Không cấp phiên mới thiếu bằng chứng; thông báo lỗi |
| **Thay email/số, thêm MFA, đổi recovery** | Step-up và bảo vệ binding | Chỉ dùng phương thức thay thế đủ bảo đảm | **Tạm dừng** thao tác cho tới khi có xác thực hợp lệ |
| **Thanh toán/thao tác giá trị cao** | Xác thực và kiểm soát giao dịch theo rủi ro | Chỉ phương thức đạt chính sách, có thể yêu cầu chống phishing | **Không** mặc định chuyển sang mật khẩu đơn lẻ |
| **Quản trị hệ thống/IdP** | Phương thức đặc quyền mạnh, audit | Phương thức quản trị dự phòng đã kiểm thử | Chỉ đường **break-glass** độc lập đã phê duyệt, giới hạn mục tiêu khôi phục |
| **Người dùng đã có phiên hợp lệ** | Theo giới hạn phiên và authorization | Có thể tiếp tục tác vụ đang được phép **trong thời hạn phiên hiện hữu** | Không tự kéo dài phiên hoặc nâng AAL; hành động cần step-up phải chờ |

### 6.1. Phiên đang tồn tại không phải giấy phép “dùng mãi”

Nếu verifier mất kết nối, ứng dụng có thể tiếp tục nhận **phiên đã được xác thực hợp lệ trước đó** cho những thao tác mà chính sách vẫn cho phép. Nhưng cần giữ:

- **Thời hạn phiên** và inactivity timeout đã thiết kế; không kéo dài vô hạn để tránh đăng nhập lại.
- **Mức AAL và thời điểm xác thực** đã thực sự đạt; không nâng ngầm lên AAL2/AAL3.
- **Authorization, giới hạn quyền và kiểm soát giao dịch** như khi bình thường.
- **Khả năng vô hiệu hóa** phiên nếu có dấu hiệu chiếm quyền hoặc yêu cầu thu hồi.

Nếu hệ thống còn cần IdP để kiểm chứng session/ủy quyền mỗi request và IdP không khả dụng, **không được tự chấp nhận token chưa xác minh**. Có thể đánh giá cơ chế xác minh chữ ký/caching chính sách đã được thiết kế trước, nhưng không bỏ kiểm tra issuer, audience, signature, hạn dùng hoặc trạng thái thu hồi khi chúng là điều kiện bắt buộc.

### 6.2. Read-only không đồng nghĩa được bỏ xác thực

Một màn hình “chỉ đọc” vẫn có thể chứa dữ liệu cá nhân, tài chính hoặc bí mật. Việc chỉ cho **public status page** hoạt động khi IdP lỗi có thể an toàn; cho mọi người truy cập “read-only database” mà không xác thực thì không.

## 7. Quyền truy cập khẩn cấp (break-glass): phục hồi có giới hạn, không phải MFA bypass

**Break-glass** là một **cơ chế đặc biệt dành cho hoạt động khôi phục**, được chuẩn bị để dùng khi các đường quản trị bình thường không hoạt động. Nó **khác với** phương thức dự phòng cho tất cả người dùng.

Ví dụ: IdP liên kết qua hệ thống federation bên ngoài không khả dụng. Một tổ chức có **tài khoản quản trị khẩn cấp thuộc hệ thống còn sống**, dùng khóa bảo mật chống phishing, từ máy trạm quản trị đã duyệt, nhằm sửa liên kết hoặc chính sách làm nghẽn xác thực.

### 7.1. Các kiểm soát cần có trước khi gọi là “break-glass an toàn”

| Kiểm soát | Mục đích |
|---|---|
| **Tài khoản riêng** | Không phụ thuộc tài khoản cá nhân bị khóa hoặc vòng đời nhân sự thường ngày |
| **Đường xác thực khác phụ thuộc** | Có thể hoạt động khi phương thức/IdP thông thường lỗi |
| **Xác thực mạnh, ưu tiên chống phishing** | Tránh biến tài khoản cứu hộ thành password-only backdoor |
| **Số lượng dự phòng vừa đủ** | Tránh một khóa/một người/một vị trí là điểm lỗi đơn |
| **Nơi lưu thiết bị/credential bảo vệ** | Chỉ người được ủy quyền truy cập; tránh phụ thuộc smartphone cá nhân |
| **Quyền phù hợp mục đích khôi phục** | Giới hạn thao tác cần phục hồi; phân tách nhiệm vụ khi có thể |
| **Kích hoạt có điều kiện và phê duyệt** | Có incident ID, người chịu trách nhiệm, lý do và phạm vi |
| **Giám sát mọi lần sử dụng** | Alert và audit độc lập với hệ thống lỗi nếu khả thi |
| **Rà soát sau sự cố** | Xác nhận hành động, thay credential/thu hồi quyền nếu cần |
| **Diễn tập định kỳ** | Chứng minh tài khoản, thiết bị, đường mạng và người trực vẫn dùng được |

**Lưu ý kiến trúc:** trong một số nền tảng, tài khoản khẩn cấp cần được **loại khỏi chính sách Conditional Access gây phụ thuộc lỗi**, nhưng bản thân nó vẫn cần **phương thức xác thực mạnh khác**. Loại trừ một chính sách có thể cần thiết để tránh self-lockout, **không phải** giấy phép tạo tài khoản không MFA để dùng thường xuyên.

Hướng dẫn hiện hành của Microsoft Entra khuyến nghị ít nhất hai tài khoản khẩn cấp có đường phụ thuộc khác, dùng phương thức chống phishing như FIDO2 hoặc chứng chỉ, cảnh báo mọi lần sử dụng và kiểm tra chức năng định kỳ **ít nhất mỗi 90 ngày**. Đây là **ví dụ theo một nền tảng**, không phải số lượng/chu kỳ bắt buộc cho mọi sản phẩm.

### 7.2. Điều kiện kích hoạt và kết thúc

~~~mermaid
flowchart TD
    A["IdP/MFA quản trị không khả dụng"] --> B["Xác nhận incident, mức ảnh hưởng và đường thường thất bại"]
    B --> C{"Có dự phòng đã liên kết và đủ bảo đảm?"}
    C -->|Có| D["Dùng đường dự phòng thông thường"]
    C -->|Không| E{"Có nhiệm vụ khôi phục thiết yếu, được duyệt?"}
    E -->|Không| F["Giữ fail secure; thông báo và chờ phục hồi"]
    E -->|Có| G["Kích hoạt break-glass có giám sát"]
    G --> H["Chỉ thực hiện hành động khôi phục đã định"]
    H --> I["Xác minh dịch vụ bình thường hoạt động"]
    I --> J["Kết thúc ngoại lệ, rà soát và lưu bằng chứng"]
~~~

Một tài khoản break-glass **không nên** trở thành lối đăng nhập mặc định cho nhân viên kế toán, hỗ trợ khách hàng hoặc người dùng cuối. Nếu cần quyền truy cập khẩn cấp ở ứng dụng nghiệp vụ, phải có **mô hình riêng** về đối tượng, dữ liệu, thời hạn, xác thực và kiểm toán.

### 7.3. Quyền tối thiểu và đặc quyền khẩn cấp có thể mâu thuẫn như thế nào?

Khôi phục một IdP có thể đòi quyền quản trị rất rộng. Không nên hứa rằng mọi tài khoản break-glass luôn có role tối thiểu. Điều cần là:

- **Giới hạn phạm vi dùng** vào các tình huống khôi phục đã định.
- **Hạn chế người được phép kích hoạt** và cách lưu giữ credential.
- **Giám sát nghiêm ngặt** vì quyền có thể rộng.
- **Không tích hợp vào tự động hóa thường ngày**, không chia sẻ tùy tiện.
- **Không phụ thuộc dịch vụ đang lỗi để cấp role tạm thời**, nếu điều đó sẽ làm nó vô dụng đúng lúc khẩn cấp.

Với hệ thống có cơ chế cấp quyền tạm thời độc lập, có thể thiết kế kích hoạt trong thời gian ngắn; với nền tảng yêu cầu quyền khẩn cấp thường trực, phải dùng biện pháp bù đắp mạnh về bảo vệ, cảnh báo và review.

## 8. Khôi phục tài khoản không phải cách vượt MFA trong outage

Có ba khái niệm khác nhau:

| Khái niệm | Khi dùng | Phải kiểm tra |
|---|---|---|
| **Authenticator dự phòng** | Người dùng còn một phương thức đã liên kết phù hợp | Sự kiện xác thực mới có đạt AAL yêu cầu không? |
| **Account recovery** | Người dùng mất quyền kiểm soát authenticator cần thiết | Bằng chứng khôi phục có đủ theo chính sách/NIST không, và có được binding mới an toàn không? |
| **Break-glass** | Nhân sự được giao khôi phục hệ thống xác thực/đặc quyền trọng yếu | Có tài khoản, đường xác thực, phê duyệt và mục tiêu khôi phục riêng không? |

### 8.1. Mã khôi phục không tự thay kết quả MFA cho mọi lần đăng nhập

NIST SP 800-63B-4 nhận diện các phương thức khôi phục như **saved recovery codes**, **issued recovery codes**, **recovery contacts** và **thực hiện lại identity proofing**. Với tài khoản có mức cao nhất AAL2, tài liệu quy định những tổ hợp bằng chứng cụ thể, ví dụ:

- **Hai recovery codes từ hai phương thức khác nhau** thuộc các nhóm được cho phép;
- **Một recovery code và một authenticator một yếu tố đã liên kết** với tài khoản;
- Hoặc **thực hiện lại identity proofing** đối với tài khoản đã được proofing, theo các điều kiện tương ứng.

Các trường hợp AAL3 có thể có yêu cầu bổ sung tùy mức proofing trước đó. Khi recovery thành công, cần **liên kết authenticator mới** và gửi thông báo thích hợp.

Đừng viết chính sách “Ai có một mã khôi phục thì được đăng nhập mọi lúc ở AAL2”. **Recovery có hợp đồng và các bước kiểm soát khác với một lượt xác thực thông thường**. Việc phát hành/cất giữ mã khôi phục cũng phải bảo đảm bí mật và chống dùng lại.

### 8.2. Nếu verifier/CSP cũng bị sập thì recovery code có giúp được không?

**Không tự giúp được.** Mã khôi phục phải được **một hệ thống còn hoạt động xác minh**, gắn với đúng tài khoản, trạng thái chưa dùng và chính sách. Khi IdP/CSP hoàn toàn không thể xử lý, người dùng có mã giấy trong ví vẫn không thể tự tạo một phiên đăng nhập hợp lệ.

Đó là lý do thiết kế khôi phục dịch vụ phải xét **đường quản trị hạ tầng** và **đường khôi phục tài khoản** như hai bài toán khác nhau.

### 8.3. Đừng dùng helpdesk làm “yếu tố thứ hai”

Tên, ngày sinh, phòng ban hoặc email có thể dễ đoán/bị lộ; một cuộc gọi xác nhận “đúng giọng quen” cũng không mặc định là phương thức xác thực đạt yêu cầu. Nhân viên hỗ trợ không được tự **gỡ MFA hàng loạt** để giải quyết backlog.

Nếu cần quy trình hỗ trợ, phải có kiểm chứng và phê duyệt theo rủi ro, giới hạn người thực hiện, lưu vết và thông báo tới chủ tài khoản. Không để một kênh bị chiếm (email/số điện thoại) tự xác nhận việc đổi authenticator sang kênh mới do kẻ tấn công kiểm soát.

## 9. Runbook xử lý outage không hạ cấp xác thực

Một runbook phải được **viết và diễn tập trước sự cố**. Khi sự cố xảy ra, không nên vừa quyết định chính sách, vừa cấp quyền admin và vừa thay cấu hình nền tảng trong áp lực thời gian.

### Giai đoạn 1 — Phát hiện và phân loại

1. Xác nhận **nguồn sự cố** bằng quan sát thực tế và thông tin trạng thái nhà cung cấp; không dựa vào một dòng “timeout”.
2. Phân biệt kênh push/SMS, API verifier, IdP/SSO, mạng nội bộ hay sự cố bảo mật.
3. Kiểm tra mức ảnh hưởng: nhóm người dùng, ứng dụng, vùng, chức năng yêu cầu step-up.
4. Ghi incident ID, mốc thời gian, người phụ trách, trạng thái provider và quyết định ban đầu.
5. Bảo đảm **thất bại xác thực không được diễn giải thành thành công** trong tất cả tích hợp ứng dụng.

### Giai đoạn 2 — Chọn con đường tiếp tục

1. Ưu tiên **authenticator đã đăng ký khác** nếu verifier/IdP còn hoạt động và kết quả đủ AAL.
2. Nếu là lỗi hạ tầng, dùng **failover kỹ thuật đã kiểm chứng** như vùng phụ hoặc kênh mạng phụ, không phá kiểm tra chữ ký/certificate.
3. Nếu IdP không hoạt động, đánh giá **đường quản trị khẩn cấp thực sự độc lập** cho nhiệm vụ khôi phục.
4. Với người dùng thông thường không có đường xác thực đủ điều kiện, **tạm dừng việc cấp phiên mới** vào tài nguyên bảo vệ; ưu tiên cập nhật trạng thái, hỗ trợ và kênh liên lạc.
5. Không bật lựa chọn “Skip MFA” mặc định cho toàn bộ tenant/nhóm ứng dụng.

### Giai đoạn 3 — Phê duyệt, kích hoạt và theo dõi

- Xác định **lý do**, chức năng được phép và mức rủi ro được người có thẩm quyền chấp nhận.
- Ghi **phê duyệt** theo quy trình (có thể có cơ chế khẩn cấp ngoài băng đã định).
- Chỉ cho phép **tài khoản/đường truy cập** thuộc danh sách đã chuẩn bị.
- Bảo vệ bằng xác thực mạnh phù hợp, máy trạm an toàn, cảnh báo và audit.
- Đặt **điểm kiểm tra/đánh giá lại**; không để ngoại lệ sống mãi.
- Theo dõi số đăng nhập/đổi quyền/thêm authenticator và hành động nhạy cảm trong suốt sự cố.

### Giai đoạn 4 — Khôi phục và kết thúc

1. Xác minh lại đường chính cho cả người dùng thường và admin: login, step-up, recovery và đăng ký authenticator.
2. Ngừng dùng đường khẩn cấp và **thu hồi quyền/credential tạm** hoặc đưa tài khoản cứu hộ về chế độ bảo quản bình thường theo thiết kế.
3. Kiểm tra phiên đã cấp, thay đổi chính sách, quyền đặc quyền, account bindings, tokens và audit events.
4. Ghi **thời điểm kết thúc**, người xác nhận và hành động còn tồn đọng.
5. Thực hiện post-incident review: nguyên nhân, sự cố phụ thuộc chung, khối lượng người bị khóa, trường hợp ngoại lệ, thời gian hồi phục, cải thiện cần làm.

### 9.1. Những câu không nên có trong runbook

~~~text
SAI: Nếu dịch vụ MFA không trả lời trong 10 giây, tự động bỏ MFA.
SAI: Đổi mọi người sang password-only cho đến khi nhà cung cấp phục hồi.
SAI: Helpdesk được quyền tắt MFA nếu người dùng biết tên và ngày sinh.
SAI: Nếu IdP lỗi, ứng dụng chấp nhận token chưa kiểm chữ ký.
SAI: Cho tất cả nhân viên dùng tài khoản quản trị khẩn cấp chung.

ĐÚNG: Lỗi xác minh không tạo bằng chứng xác thực.
ĐÚNG: Chỉ dùng đường đã đăng ký/kiểm thử, đáp ứng chính sách.
ĐÚNG: Khẩn cấp có phạm vi, phê duyệt, giám sát, thời hạn và hậu kiểm.
~~~

## 10. Chính sách kích hoạt: mẫu quyết định bằng lời, không phụ thuộc sản phẩm

Một quy tắc có thể viết thành **hợp đồng quyết định** để người vận hành và đội phát triển cùng hiểu:

~~~text
INPUT:
  requested_action
  required_AAL
  current_authenticated_session
  available_authentication_paths
  provider_health
  incident_approval

QUY TẮC:
  Nếu có xác thực hợp lệ đạt required_AAL và còn hiệu lực:
      Tiếp tục kiểm tra authorization và chính sách của hành động.

  Nếu một yếu tố/kênh không khả dụng nhưng còn phương thức
  đã liên kết trước đó, được verifier đang hoạt động xác minh:
      Cho phép thử phương thức đó.
      Chỉ cấp quyền nếu lần xác thực mới đạt required_AAL.

  Nếu không thể xác minh required_AAL:
      Không cấp phiên/quyền mới cho hành động đó.

  Nếu là nhiệm vụ khôi phục hạ tầng thiết yếu:
      Xem xét đường break-glass riêng đã được phê duyệt.
      Đường này vẫn cần xác thực và ủy quyền riêng.

  KHÔNG BAO GIỜ:
      Biến timeout/error/unavailable thành authenticated=true.
~~~

Điểm thiết yếu của hợp đồng là **AAL sau xác thực phải phản ánh bằng chứng thực tế**, và **đường dự phòng phải tồn tại trước khi sự cố xảy ra**. Một lựa chọn fallback có thể đúng trong lỗi push nhưng **không** đúng trong lỗi toàn bộ IdP.

### 10.1. Mẫu hồ sơ phê duyệt ngoại lệ

| Trường | Ví dụ điền |
|---|---|
| Incident ID | `INC-MFA-EXAMPLE` |
| Lớp lỗi | Push provider lỗi; verifier/IdP còn hoạt động |
| Tài nguyên tác động | Ứng dụng quản trị vận hành nội bộ |
| AAL/chính sách bắt buộc | AAL2 có phương thức chống phishing được phép |
| Phương thức chính lỗi | Push qua dịch vụ bên ngoài |
| Phương thức thay thế | Khóa bảo mật đã liên kết, verifier còn xác minh được |
| Đường khẩn cấp nếu cần | Tài khoản recovery riêng, chỉ phục hồi cấu hình MFA |
| Điều bị cấm | Password-only; tắt MFA tenant-wide; helpdesk bypass |
| Người phê duyệt | Trưởng vận hành và chủ sở hữu rủi ro được chỉ định |
| Giới hạn/đánh giá lại | Theo thời gian, phạm vi và mục tiêu trong runbook |
| Logging | Alert mọi lần dùng đường khẩn cấp, kiểm toán thay đổi |
| Tiêu chí kết thúc | Push/IdP trở lại, thử end-to-end, rà soát phiên và chính sách |

Đây là **mẫu minh họa**, không phải một sự cố thật hoặc quyết định đã được phê duyệt.

## 11. Kiểm thử resilience trước khi nhà cung cấp lỗi

Hệ thống không được gọi là có phương án dự phòng chỉ vì tồn tại sơ đồ đẹp hoặc hướng dẫn “chuyển qua khóa dự phòng”. Cần **diễn tập có kiểm soát** để kiểm tra cả đường kỹ thuật lẫn người chịu trách nhiệm.

### 11.1. Ma trận nghiệm thu

| Mã | Kịch bản thử trong môi trường được phép | Kết quả mong đợi |
|---|---|---|
| T01 | Push gateway lỗi, verifier/IdP còn hoạt động, người dùng có khóa FIDO2 dự phòng | Có thể đăng nhập bằng khóa đủ chính sách; không cần tắt MFA |
| T02 | SMS provider lỗi, người dùng có TOTP đã liên kết | Có thể dùng TOTP nếu verifier còn hoạt động và AAL phù hợp |
| T03 | Push lỗi, người dùng **không** có authenticator khác | Không cấp phiên mới thiếu bằng chứng; hướng dẫn khôi phục đúng |
| T04 | API MFA trả timeout | Trạng thái **unavailable**, không tự đánh dấu success |
| T05 | Verifier toàn bộ lỗi nhưng app hiển thị nút TOTP | TOTP không thể cấp login nếu không có đường xác minh độc lập |
| T06 | IdP không phát hành token, khóa FIDO vẫn hoạt động trên thiết bị | Không được tự tạo phiên mới chỉ vì khóa ký được |
| T07 | Region chính lỗi, region phụ còn hoạt động và share state đúng chính sách | Đường failover không giảm xác thực hoặc lỗi replay |
| T08 | Dữ liệu phiên cũ, đã hết overall timeout | Bị yêu cầu xác thực lại theo policy; không gia hạn vô hạn |
| T09 | Phiên AAL1 yêu cầu hành động AAL2 lúc MFA lỗi | Không cho hành động; không nâng mức bằng giả định |
| T10 | Đổi số/thiết bị MFA trong lúc outage | Không tự cho đổi bằng password-only |
| T11 | Dùng một recovery code như nút “Skip MFA” | Bị từ chối nếu không đáp ứng quy trình recovery hợp lệ |
| T12 | Thêm authenticator mới sau recovery thành công | Kiểm tra binding và thông báo độc lập |
| T13 | Tài khoản break-glass thử đăng nhập từ máy/địa điểm chưa cho phép | Chặn hoặc cảnh báo theo policy khẩn cấp |
| T14 | Break-glass được kích hoạt hợp lệ | Có alert, audit và chỉ hành động khôi phục đã duyệt |
| T15 | Nhà cung cấp phục hồi | Đường chính hoạt động, ngoại lệ được kết thúc |
| T16 | Một người giữ khóa khẩn cấp vắng mặt | Người và khóa dự phòng độc lập vẫn sử dụng được |
| T17 | Hai phương thức dự phòng cùng dùng một API xác minh bị lỗi | Thất bại như mong đợi của dependency test; không tuyên bố độc lập |
| T18 | Tài khoản thường cố dùng đường quản trị khẩn cấp | Không có quyền hoặc không có credential |
| T19 | Một tích hợp RP nhận token/assertion không hợp lệ lúc IdP timeout | Vẫn kiểm chữ ký, audience, expiry và chính sách |
| T20 | Kênh alert chính trùng provider gặp lỗi | Có cách ghi nhận/cảnh báo độc lập theo thiết kế và tình trạng được nêu rõ |

**Chỉ thử trên tài khoản, ứng dụng và môi trường đã được phép**; diễn tập chặn kết nối hoặc giả lập lỗi không được gây gián đoạn production ngoài phạm vi được phê duyệt.

### 11.2. Diễn tập con người và thiết bị

Một lần test kỹ thuật thành công khi kỹ sư cầm sẵn khóa không chứng minh rằng ca trực đêm có thể làm tương tự. Cần thử:

- Người trực tìm được runbook và danh sách liên hệ khi SSO/cổng tài liệu nội bộ lỗi.
- Thiết bị khẩn cấp, PIN và nơi cất giữ còn tiếp cận được với người có quyền.
- Có đường mạng và DNS khác nếu đường chính nằm trong phạm vi sự cố.
- Có đủ người phê duyệt trong khung thời gian cần thiết.
- Tài khoản cứu hộ không bị vô hiệu hóa tự động do lâu không đăng nhập, hết hạn credential hay thay nhân sự.
- Cảnh báo kích hoạt thật sự đến bộ phận giám sát.
- Người vận hành biết **khi nào phải từ chối**, không chỉ biết cách bấm nút.

### 11.3. Chỉ số cần đo

| Chỉ số | Câu hỏi |
|---|---|
| **Coverage của backup authenticator** | Bao nhiêu tài khoản có ít nhất một phương thức khác thực sự dùng được? |
| **Dependency independence** | Bao nhiêu phương thức vẫn hoạt động khi từng thành phần riêng lẻ lỗi? |
| **Thời gian phát hiện/phân loại** | Có nhận diện đúng Push vs MFA verifier vs IdP không? |
| **Thời gian khôi phục (RTO)** | Dịch vụ và chức năng quan trọng trở lại trong bao lâu? |
| **Tỷ lệ vi phạm chính sách** | Có login không đạt AAL, token không xác minh hoặc override không được duyệt? |
| **Break-glass exercises** | Những đường khẩn cấp nào đã được thực hành và có audit? |
| **Thất bại khôi phục tài khoản** | Bao nhiêu người bị khóa và bao nhiêu cuộc gọi hỗ trợ phát sinh? |
| **Trường hợp accessibility** | Nhóm người dùng nào không thể dùng phương thức dự phòng được cung cấp? |
| **Giám sát ngoại lệ** | Có quyền/phương thức nào còn mở sau khi hết incident không? |

**RTO chỉ có ý nghĩa khi không phá các bất biến bảo mật.** “Phục hồi trong 30 giây bằng cách tắt MFA” không phải kết quả diễn tập đáng chấp nhận.

## 12. Các tình huống thực tế để phân tích

### Tình huống A — Push provider lỗi, người dùng có TOTP dự phòng

Đội vận hành kiểm tra thấy IdP vẫn phát hành token, verifier vẫn xác minh TOTP, còn chỉ push gateway lỗi. TOTP đã được liên kết trước sự cố và chính sách của tài nguyên cho phép password + TOTP.

**Phương án:** chuyển người dùng sang TOTP **trong chính luồng xác thực có kiểm soát**. Không tắt MFA. Ghi nhận số người đã dùng phương thức dự phòng và điều tra các tài khoản chỉ có push.

**Giới hạn:** TOTP nhập tay không chống phishing; nếu tài nguyên yêu cầu phishing resistance cho mọi lượt, **không được hạ xuống TOTP** chỉ vì đây là phương thức còn hoạt động.

### Tình huống B — IdP sập nhưng mọi người vẫn có khóa bảo mật

Cả ứng dụng chính và admin portal đều chuyển hướng tới một IdP duy nhất. IdP ngừng phát hành token. Người dùng có khóa bảo mật FIDO2, nhưng không có hệ thống độc lập nào xác minh assertion và cấp quyền truy cập.

**Phương án:** không thể “đăng nhập bằng khóa ngoại tuyến” chỉ vì khóa còn tạo chữ ký. Tập trung vào **khôi phục IdP** qua đường quản trị break-glass được chuẩn bị hoặc chuyển sang **IdP thứ hai đã cấu hình trước** nếu RP, claim mapping, user binding và policy đã được kiểm thử.

**Giới hạn:** tạo IdP thay thế trong lúc sự cố mà không quản lý liên kết tài khoản có thể mở nguy cơ đăng nhập nhầm người hoặc nâng quyền.

### Tình huống C — Helpdesk yêu cầu tắt MFA vì 40% nhân viên không truy cập được

Phần lớn nhân viên chỉ đăng ký push trên một ứng dụng. Bộ phận hỗ trợ đề xuất gỡ MFA cho toàn công ty trong hai giờ.

**Phương án:** từ chối bypass mặc định, phân loại lỗi và cung cấp phương thức đã đăng ký cho nhóm đủ điều kiện. Nhân sự chưa có phương thức phù hợp được thông báo lịch khôi phục/kênh hỗ trợ; chức năng nhạy cảm chờ xác thực hợp lệ. Về dài hạn, tổ chức phải **nâng độ phủ phương thức dự phòng** thay vì biến helpdesk thành MFA bypass.

### Tình huống D — Tài khoản khẩn cấp bị khóa bởi chính chính sách MFA đang lỗi

Một tài khoản cứu hộ dùng cùng ứng dụng push, nằm dưới cùng chính sách Conditional Access đang từ chối đăng nhập. Khi IdP cần sửa, người trực không thể truy cập.

**Phương án:** đây là **thiết kế dự phòng không độc lập**. Phải sửa kiến trúc trước sự cố tiếp theo: đường xác thực mạnh độc lập, kiểm soát quyền khẩn cấp riêng, bảo vệ credential, diễn tập và cảnh báo. Không hợp lý khi phải đợi incident thật rồi “tắt toàn bộ Conditional Access” bằng một thủ thuật không được duyệt.

### Tình huống E — Hệ thống bệnh viện cần tiếp tục xử lý khẩn cấp

Một hệ thống nghiệp vụ thiết yếu yêu cầu bác sĩ đang trực truy cập một chức năng trong sự cố danh tính. Rủi ro trì hoãn có thể gây hậu quả nghiêm trọng, nhưng dữ liệu bệnh nhân vẫn cần bảo vệ.

**Phương án:** tổ chức cần **mô hình emergency access chuyên ngành được thiết kế và phê duyệt trước**, gồm xác thực/định danh hợp lệ qua đường khác, phân quyền tối thiểu tương thích nhiệm vụ, lý do truy cập, ghi nhận, hậu kiểm và các yêu cầu luật áp dụng. Không suy ra “vì khẩn cấp nên ai cũng được dùng mật khẩu chung”.

**Giới hạn:** bảo đảm khả dụng trong bối cảnh an toàn tính mạng là bài toán riêng, cần chuyên gia pháp chế, an toàn thông tin và nghiệp vụ phối hợp; một chính sách MFA tổng quát không tự giải quyết hết.

## 13. Những hiểu nhầm và dấu hiệu chính sách yếu

| Nhận định | Phản biện |
|---|---|
| “Provider không phản hồi tức là bỏ qua MFA cho tiện.” | Timeout là **không xác minh được**, không phải xác thực thành công |
| “Có TOTP thì không cần IdP nữa.” | Verifier/IdP vẫn phải xử lý mã và phát hành phiên |
| “Có hai nút Push và SMS nghĩa là đã có dự phòng độc lập.” | Có thể cùng phụ thuộc nhà cung cấp hoặc cùng thiết bị |
| “Bật SMS mặc định lúc sự cố luôn tốt hơn không đăng nhập được.” | PSTN bị hạn chế; có thể không đáp ứng AAL/phishing resistance cần thiết |
| “Mã recovery nào cũng thay được MFA.” | Recovery theo quy trình và bằng chứng riêng; không tự là phiên AAL cao |
| “Helpdesk nhận diện qua ngày sinh là một yếu tố mạnh.” | Dữ liệu có thể bị lộ/dễ đoán, không đủ để bind authenticator mới |
| “Break-glass là mật khẩu admin không có MFA.” | Nên có đường xác thực mạnh, độc lập và kiểm soát đặc biệt |
| “Tài khoản khẩn cấp được dùng thường xuyên để đỡ phiền.” | Làm mất ý nghĩa ngoại lệ và tăng bề mặt tấn công |
| “Có phiên cũ thì được kéo dài vô hạn trong outage.” | Vẫn phải tuân thủ timeout, mức bảo đảm và authorization |
| “Token chưa xác minh vẫn có thể đọc role rồi cho đăng nhập.” | Claim/role không đáng tin nếu token/assertion không hợp lệ |
| “Đường dự phòng được viết trong tài liệu nghĩa là chắc chắn chạy.” | Chỉ thử thực tế mới phát hiện lỗi dependency, thiết bị và quyền |
| “Dịch vụ hồi phục là xong.” | Cần kết thúc ngoại lệ, rà soát phiên/quyền, điều tra và hậu kiểm |

## 14. Bài tập thực hành thiết kế chính sách

**Bối cảnh:** một tổ chức có 2.000 nhân viên, 30 quản trị viên hạ tầng và ba ứng dụng: cổng thông tin, hệ thống tài chính và hệ thống quản lý danh tính. Đăng nhập chung qua IdP, MFA chính là push; một số người có TOTP, quản trị viên có khóa FIDO2. Một nhà cung cấp gửi push thông báo outage kéo dài, nhưng trạng thái IdP chưa được xác nhận.

### Nhiệm vụ

1. Vẽ sơ đồ phụ thuộc: ứng dụng, IdP, MFA verifier, push gateway, TOTP, khóa FIDO2, mạng và nơi phát hành phiên.
2. Nêu ít nhất **ba lớp lỗi** có thể gây cùng thông báo “MFA unavailable”.
3. Đề xuất cách phân biệt **push delivery fail** với **IdP token issuance fail** bằng bằng chứng vận hành.
4. Xây ma trận tài nguyên/nhóm người dùng/AAL mục tiêu và hành động được phép khi mỗi lớp lỗi xảy ra.
5. Giải thích trường hợp nào dùng TOTP được và trường hợp nào không đáp ứng yêu cầu phishing resistance.
6. Thiết kế chương trình pre-enrollment để người dùng thường có authenticator dự phòng hợp lệ.
7. Thiết kế hai đường bảo vệ cho quản trị viên khôi phục IdP nhưng tránh phụ thuộc chung.
8. Phân biệt trong chính sách: backup authenticator, account recovery và break-glass.
9. Viết tiêu chí để helpdesk **từ chối yêu cầu tắt MFA**, ngay cả khi có áp lực từ người dùng.
10. Xây đường phê duyệt sự cố: incident owner, security owner, hành động cho phép, thời hạn đánh giá lại và audit.
11. Mô tả điều kiện cho phép phiên có sẵn tiếp tục và điều kiện cần step-up lại.
12. Viết ba bài test chứng minh khi verifier timeout, hệ thống không cấp phiên mới.
13. Lập một cuộc diễn tập giả định IdP sập hoàn toàn; chứng minh phương án dự phòng có đường cấp quyền thực sự độc lập.
14. Thiết kế quy trình kết thúc ngoại lệ sau khi provider hồi phục.
15. Đề xuất cách đo tỷ lệ người dùng có dự phòng dùng được và thời gian phục hồi **mà không giảm bảo mật**.

### Câu hỏi tự kiểm tra

- Nhà cung cấp push lỗi có giống IdP lỗi không?
- Vì sao TOTP tạo offline vẫn phụ thuộc một verifier đang hoạt động?
- Đường xác thực dự phòng cần độc lập ở những lớp nào?
- Vì sao một phương thức đã đăng ký trước sự cố thường an toàn hơn thêm thiết bị giữa sự cố?
- Fail secure khác fail operational ở đâu?
- Vì sao một response `UNAVAILABLE` không được tự coi là `AUTHENTICATED`?
- Recovery code có giúp được khi chính CSP không thể xác minh mã không?
- Break-glass nên dành cho ai, giới hạn vào công việc gì?
- Có nên kéo dài TTL phiên vô hạn để tránh đăng nhập lại lúc outage không?
- Một tài khoản khẩn cấp không có push đã chắc chắn độc lập với IdP chưa?
- Vì sao cần kiểm thử cả đường mạng, credential storage, người trực và kênh audit?
- Sau khi nhà cung cấp hoạt động lại, những quyền/phiên/chính sách nào cần được rà soát?

**Tiêu chí đạt:** chọn được phương án theo **lớp lỗi và AAL**, có phương thức dự phòng đã đăng ký, không có password-only fallback mặc định, có đường break-glass độc lập và kiểm soát, có runbook/ma trận kiểm thử, phân biệt recovery với xác thực thông thường và chứng minh được việc kết thúc ngoại lệ an toàn.

## 15. Tổng kết và tài liệu tham khảo

**Khi nhà cung cấp MFA không khả dụng, yêu cầu bảo mật không tự biến mất.** Một phương án dự phòng tốt phải trả lời: thành phần nào hỏng, verifier/IdP nào còn tin cậy, authenticator thay thế đã được liên kết chưa, sự kiện xác thực có đáp ứng chính sách không và ai được phép khôi phục hạ tầng.

Ba quyết định cần nhớ:

1. **Dự phòng theo đúng lớp lỗi:** push lỗi có thể dùng TOTP/FIDO2 nếu verifier còn sống; IdP lỗi cần giải pháp phụ thuộc độc lập đã được thiết kế.
2. **Khẩn cấp có quản trị:** break-glass là đường quản trị đặc biệt có xác thực mạnh, người chịu trách nhiệm, ghi log và hậu kiểm — không phải tính năng “Skip MFA” cho mọi người.
3. **Không có quyền mới nếu không có bằng chứng:** timeout không thành `allow`, recovery không thành đăng nhập tự động, và phiên cũ không được vô hạn hóa.

**Nguồn tham khảo chính thức:**

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): liên kết nhiều authenticator, thông báo, thu hồi, account recovery và phương thức dự phòng.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): phân biệt AAL1–AAL3, phương thức được phép và yêu cầu phishing resistance.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): authenticators, rate limiting, OOB và phương thức bị hạn chế.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): thời hạn phiên và yêu cầu tái xác thực.
- [Microsoft Entra — Manage emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access): ví dụ thiết kế tài khoản break-glass, phương thức chống phishing độc lập, lưu trữ, cảnh báo và diễn tập.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf): hướng dẫn giá trị của MFA chống phishing và giới hạn của phương thức yếu.

