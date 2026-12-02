# Audience, Recipient, Destination và thời gian hiệu lực

Một assertion SAML có chữ ký hợp lệ vẫn có thể không được phép sử dụng tại ứng dụng đang nhận nó. Assertion đó có thể được phát hành cho một SP khác, gửi tới endpoint khác, đã hết hạn hoặc đã từng được sử dụng.

Vì vậy, xác minh SAML phải trả lời đồng thời nhiều câu hỏi: thông điệp đến từ ai, dành cho hệ thống nào, được chuyển đến đâu, còn hiệu lực vào lúc này không và có thuộc đúng lần đăng nhập đang chờ không.

Bài học tập trung vào **Audience**, **Recipient**, **Destination** và các điều kiện thời gian trong tích hợp Keycloak. Các ví dụ áp dụng cho hệ thống SAML nói chung, không phụ thuộc ngôn ngữ hay framework ứng dụng.

## 1. Bốn ràng buộc khác nhau

| Ràng buộc | Câu hỏi được trả lời | Giá trị điển hình |
|---|---|---|
| Audience | Assertion dành cho thực thể nào? | Entity ID của SP |
| Recipient | Subject confirmation này được dành để trình tại đâu? | ACS của SP trong luồng bearer qua trình duyệt |
| Destination | Thông điệp protocol được gửi tới endpoint nào? | SSO endpoint của IdP hoặc ACS của SP, tùy thông điệp |
| Thời gian hiệu lực | Assertion hoặc subject confirmation được chấp nhận trong khoảng nào? | `NotBefore`, `NotOnOrAfter` theo vị trí tương ứng |

Các giá trị có thể liên quan chặt chẽ nhưng không thay thế cho nhau.

Ví dụ:

```text
SP Entity ID:
urn:example:applications:expense:prod

SP ACS:
https://expense.example.org/saml/acs

IdP Entity ID:
https://sso.example.org/realms/workforce

IdP SSO endpoint:
https://sso.example.org/realms/workforce/protocol/saml
```

Trong một response gửi từ Keycloak IdP tới Expense SP:

- Audience dự kiến là Entity ID của Expense.
- Recipient của bearer subject confirmation thường là ACS của Expense.
- Destination của Response là endpoint tiếp nhận response theo luồng, trong ví dụ là ACS đó.
- Issuer là danh tính IdP phát hành theo cấu hình tin cậy.

Nếu AuthnRequest đi theo chiều ngược lại, Destination của nó là SSO endpoint IdP. Không có một giá trị Destination chung cho tất cả thông điệp của một quan hệ SAML.

## 2. Audience: giới hạn đối tượng được dùng assertion

Audience xuất hiện bên trong điều kiện của assertion, thường qua cấu trúc:

```xml
<saml:Conditions
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    NotBefore="2026-11-30T04:00:00Z"
    NotOnOrAfter="2026-11-30T04:05:00Z">
  <saml:AudienceRestriction>
    <saml:Audience>urn:example:applications:expense:prod</saml:Audience>
  </saml:AudienceRestriction>
</saml:Conditions>
```

Audience không phải danh sách người dùng hoặc role. Nó giới hạn những thực thể được phép dựa vào assertion.

Nếu một SP nhận assertion có Audience dành cho ứng dụng khác, việc chữ ký đúng không làm assertion đó trở thành hợp lệ cho SP hiện tại. Đây là ràng buộc quan trọng để tránh dùng kết quả xác thực của một ứng dụng tại ứng dụng khác ngoài ý định của IdP.

### 2.1. Audience thường là Entity ID, không phải URL nhận response

Nếu SP Entity ID là một URN, Audience có thể là URN đó dù ACS là URL HTTPS.

Sai lầm thường gặp:

```text
SP Entity ID:
urn:example:applications:expense:prod

Giá trị được cấu hình nhầm làm Audience:
https://expense.example.org/saml/acs
```

Hai giá trị chỉ có thể được xem là giống nhau nếu thiết kế thật sự sử dụng cùng một chuỗi cho Entity ID và endpoint. Không suy ra sự tương đương chỉ vì chúng cùng thuộc một ứng dụng.

Không dùng phép so sánh chứa chuỗi, tiền tố tên miền hoặc bỏ tùy ý dấu gạch chéo để xác định Audience khớp. Hãy sử dụng chính xác định danh đã thống nhất trong cấu hình tin cậy.

### 2.2. Nhiều AudienceRestriction có ý nghĩa cụ thể

Trong cùng một `AudienceRestriction`, nhiều giá trị Audience thể hiện những lựa chọn đối tượng được phép theo điều kiện đó. Khi có nhiều `AudienceRestriction`, các điều kiện restriction phải được thỏa mãn đồng thời.

Có thể hình dung:

```text
Một AudienceRestriction chứa A và B:
  đối tượng phải thỏa A hoặc B theo điều kiện này.

Hai AudienceRestriction, một chứa A và một chứa B:
  đối tượng phải thỏa cả restriction thứ nhất và restriction thứ hai.
```

Không ghép tất cả Audience của mọi restriction thành một danh sách rồi chấp nhận nếu khớp bất kỳ phần tử nào. Cách làm đó có thể làm yếu điều kiện mà IdP đã biểu diễn.

Việc chấp nhận nhiều định danh hoặc bí danh cho một SP phải được thiết kế rõ ràng. Không tự thêm Audience của hệ thống khác để làm một lỗi cấu hình biến mất.

## 3. Recipient: ràng buộc của subject confirmation

Trong Web Browser SSO sử dụng bearer confirmation, Recipient thường nằm ở `SubjectConfirmationData`:

```xml
<saml:SubjectConfirmation
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
  <saml:SubjectConfirmationData
      Recipient="https://expense.example.org/saml/acs"
      InResponseTo="_request-001"
      NotOnOrAfter="2026-11-30T04:05:00Z" />
</saml:SubjectConfirmation>
```

Recipient không phải Entity ID của IdP và cũng không phải email của người dùng. Nó là một phần ràng buộc để bên nhận biết confirmation này có được trình tại endpoint hiện tại hay không.

Khi xác minh, cần kiểm tra một subject confirmation phù hợp và đầy đủ theo profile. Không lấy Recipient hợp lệ từ confirmation thứ nhất rồi lấy thời hạn hợp lệ từ confirmation thứ hai để tạo ra một kết quả mà không confirmation nào thực sự đáp ứng.

### 3.1. Recipient và ACS phải nhất quán

Nếu ACS được đăng ký là:

```text
https://expense.example.org/saml/acs
```

nhưng Recipient là:

```text
https://expense.example.org/saml/acs-old
```

thì phải điều tra cấu hình thay vì tắt kiểm tra Recipient. Có thể IdP đang dùng metadata cũ, SP công bố endpoint sai hoặc proxy làm địa chỉ công khai khác với địa chỉ được cấu hình.

### 3.2. InResponseTo không thay thế Recipient

`InResponseTo` giúp liên hệ confirmation hoặc response với AuthnRequest đang chờ. Nó trả lời một câu hỏi khác với Recipient.

Một request ID khớp không có nghĩa mọi endpoint đều được quyền nhận assertion. Ngược lại, Recipient đúng không chứng minh response thuộc lần đăng nhập mà trình duyệt đang thực hiện.

Đối với luồng SP khởi tạo, cần kiểm tra mối liên hệ với request theo chính sách và profile. Đối với luồng IdP khởi tạo không có request tương ứng, phải có cấu hình và biện pháp kiểm soát riêng; không tạo một request ID giả hoặc bỏ toàn bộ kiểm tra khác để chấp nhận response.

## 4. Destination: đích của thông điệp protocol

Destination thường xuất hiện trên thông điệp protocol như AuthnRequest hoặc Response:

```xml
<samlp:Response
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    ID="_response-001"
    Version="2.0"
    IssueInstant="2026-11-30T04:00:10Z"
    Destination="https://expense.example.org/saml/acs"
    InResponseTo="_request-001">
  <!-- Nội dung được lược bỏ -->
</samlp:Response>
```

Destination giúp bên nhận phát hiện thông điệp được gửi tới một địa chỉ không đúng với ý định của bên phát hành.

Cần phân biệt:

- Destination của AuthnRequest hướng đến endpoint IdP.
- Destination của Response hướng đến endpoint SP nhận response.
- Recipient thuộc subject confirmation bên trong assertion.

Trong luồng đơn giản, Destination của Response và Recipient có thể cùng là ACS. Dù cùng giá trị, chúng nằm ở các lớp khác nhau và không phải lý do để bỏ một kiểm tra mà profile hoặc chính sách yêu cầu.

Quy tắc hiện diện bắt buộc và cách kiểm tra Destination phụ thuộc loại thông điệp, binding, profile và chính sách áp dụng. Không xem một giá trị bị thiếu là ký hiệu “được gửi tới bất kỳ đâu”. Phải dùng hành vi được sản phẩm hỗ trợ và đáp ứng chính sách tích hợp.

## 5. Một Response minh họa đầy đủ ngữ cảnh

Ví dụ dưới đây mô tả các vị trí cần đọc. Chữ ký và một số chi tiết đã được lược bỏ nên đây không phải thông điệp để chấp nhận trong hệ thống thật.

```xml
<samlp:Response
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_response-001"
    Version="2.0"
    IssueInstant="2026-11-30T04:00:10Z"
    Destination="https://expense.example.org/saml/acs"
    InResponseTo="_request-001">
  <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>
  <samlp:Status>
    <samlp:StatusCode Value="urn:oasis:names:tc:SAML:2.0:status:Success" />
  </samlp:Status>
  <saml:Assertion
      ID="_assertion-001"
      Version="2.0"
      IssueInstant="2026-11-30T04:00:10Z">
    <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>
    <saml:Subject>
      <saml:NameID Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">
        opaque-user-reference
      </saml:NameID>
      <saml:SubjectConfirmation Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
        <saml:SubjectConfirmationData
            Recipient="https://expense.example.org/saml/acs"
            InResponseTo="_request-001"
            NotOnOrAfter="2026-11-30T04:05:10Z" />
      </saml:SubjectConfirmation>
    </saml:Subject>
    <saml:Conditions
        NotBefore="2026-11-30T03:59:40Z"
        NotOnOrAfter="2026-11-30T04:05:10Z">
      <saml:AudienceRestriction>
        <saml:Audience>urn:example:applications:expense:prod</saml:Audience>
      </saml:AudienceRestriction>
    </saml:Conditions>
    <saml:AuthnStatement
        AuthnInstant="2026-11-30T03:57:00Z"
        SessionIndex="_idp-session-example"
        SessionNotOnOrAfter="2026-11-30T12:00:00Z">
      <saml:AuthnContext>
        <saml:AuthnContextClassRef>
          urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport
        </saml:AuthnContextClassRef>
      </saml:AuthnContext>
    </saml:AuthnStatement>
  </saml:Assertion>
</samlp:Response>
```

Ví dụ có những mốc thời gian khác nhau vì chúng mô tả những sự kiện và giới hạn khác nhau. Không lấy một mốc còn ở tương lai để bỏ qua một điều kiện khác đã hết hạn.

## 6. Hiểu đúng các trường thời gian

| Trường | Ý nghĩa | Không nên hiểu thành |
|---|---|---|
| Response hoặc Assertion `IssueInstant` | Thời điểm phát hành thông điệp tương ứng | Hạn hết hiệu lực mặc định của mọi thành phần |
| Conditions `NotBefore` | Mốc trước đó assertion chưa được dùng theo điều kiện này | Thời điểm người dùng nhập mật khẩu |
| Conditions `NotOnOrAfter` | Mốc từ đó assertion không còn hợp lệ theo điều kiện này | Giới hạn có bao gồm đúng thời điểm kết thúc |
| SubjectConfirmationData `NotOnOrAfter` | Giới hạn thời gian của confirmation tương ứng | Giá trị tự động thay thế toàn bộ Conditions |
| AuthnStatement `AuthnInstant` | Thời điểm sự kiện xác thực được mô tả xảy ra | Thời điểm assertion vừa được phát hành |
| AuthnStatement `SessionNotOnOrAfter` | Giới hạn liên quan phiên được mô tả khi áp dụng | Quyền dùng lại assertion đến thời điểm đó |

Trong ví dụ, người dùng được xác thực lúc 03:57 nhưng assertion được phát hành lúc 04:00:10. Điều này có thể xảy ra khi IdP sử dụng phiên đã tồn tại. Không được tự suy ra rằng việc phát hành assertion mới luôn đồng nghĩa người dùng vừa thực hiện MFA mới.

Nếu ứng dụng yêu cầu xác thực gần đây hoặc một mức bảo đảm cụ thể, cần thiết kế yêu cầu và kiểm tra authentication context, thời điểm xác thực cùng chính sách liên quan. Tuổi của assertion và tuổi của sự kiện xác thực là hai khái niệm khác nhau.

### 6.1. Khoảng thời gian có điểm kết thúc loại trừ

Nếu không xét clock skew, một khoảng Conditions được kiểm tra theo ý nghĩa:

```text
NotBefore <= thời gian hiện tại < NotOnOrAfter
```

Tại đúng thời điểm `NotOnOrAfter`, điều kiện đã không còn hợp lệ.

Ví dụ:

```text
NotBefore:     2026-11-30T04:00:00Z
NotOnOrAfter:  2026-11-30T04:05:00Z
```

| Thời gian bên nhận | Kết quả riêng cho khoảng trên, chưa xét skew |
|---|---|
| 03:59:59Z | Chưa hợp lệ |
| 04:00:00Z | Trong khoảng |
| 04:04:59Z | Trong khoảng |
| 04:05:00Z | Đã hết hiệu lực |

### 6.2. Phải thỏa mọi giới hạn áp dụng

Nếu Conditions cho phép tới 04:05 nhưng confirmation chỉ cho phép tới 04:03, không thể dùng mốc 04:05 để chấp nhận confirmation ở 04:04.

Ngược lại, confirmation còn hiệu lực không thể kéo dài Conditions đã hết hạn. Bên nhận cần kiểm tra đầy đủ các điều kiện áp dụng cho assertion và confirmation mà nó sử dụng.

Đối với bearer subject confirmation trong Web Browser SSO, không tự thêm `NotBefore` vào SubjectConfirmationData để sao chép cấu trúc Conditions. Profile có những quy tắc riêng về các trường của bearer confirmation; cấu trúc XML tổng quát không có nghĩa mọi thuộc tính đều phù hợp trong mọi profile.

## 7. Clock skew: dung sai đồng hồ có kiểm soát

Các máy có thể lệch thời gian. Bên nhận có thể hỗ trợ một mức dung sai nhỏ, gọi là **clock skew**.

Một cách mô tả kiểm tra khái niệm với dung sai `δ` là:

```text
thời gian hiện tại + δ >= NotBefore
và
thời gian hiện tại - δ < NotOnOrAfter
```

Đây là mô hình để hiểu tác động của dung sai. Cách áp dụng chi tiết phải được xác minh theo sản phẩm và phiên bản đang sử dụng.

Với khoảng 04:00 đến trước 04:05 và dung sai 30 giây, cửa sổ chấp nhận có thể được mở rộng về hai phía theo cơ chế đó. Điều này giúp hấp thụ sai lệch nhỏ nhưng cũng mở rộng thời gian một thông điệp có thể được chấp nhận.

### 7.1. Không dùng skew lớn để che vấn đề hạ tầng

Một response thường xuyên bị từ chối vì đã cũ có thể do:

- Đồng hồ IdP hoặc SP sai.
- Máy chưa đồng bộ thời gian đúng.
- Người dùng giữ trang trung gian quá lâu.
- Hàng đợi hoặc mạng gây chậm.
- Công cụ kiểm thử dùng lại thông điệp cũ.
- Giá trị thời gian được tạo hoặc diễn giải sai.

Tăng skew lên nhiều phút hoặc nhiều giờ có thể che nguyên nhân và làm yếu chính sách thời gian. Cần sửa đồng bộ đồng hồ, độ trễ hoặc cấu hình tuổi thọ trước khi cân nhắc dung sai.

### 7.2. Dùng UTC khi đối chiếu

Ký hiệu `Z` trong ví dụ biểu thị UTC. Giao diện vận hành có thể hiển thị giờ địa phương, còn assertion dùng UTC.

Khi so sánh, chuyển về cùng chuẩn thời gian và dùng kiểu dữ liệu có thông tin múi giờ. Không so sánh các chuỗi giờ địa phương hoặc tự cộng trừ một số giờ cố định trong mã xử lý SAML.

Với cụm nhiều node, kiểm tra thời gian trên toàn cụm. Một node lệch có thể làm lỗi xuất hiện ngẫu nhiên theo request được load balancer phân phối.

## 8. Thời hạn assertion không phải thời hạn mọi phiên

Một lần đăng nhập có thể liên quan nhiều vòng đời:

```mermaid
flowchart LR
    A[Phiên tại IdP Keycloak] --> B[Phát hành assertion SAML]
    B --> C[SP kiểm tra assertion trong cửa sổ hiệu lực]
    C --> D[Tạo phiên ứng dụng]
    D --> E[Áp dụng chính sách idle, max và đăng xuất của SP]
```

Conditions giới hạn việc sử dụng assertion, đặc biệt tại bước tiếp nhận xác thực. Nó không tự đặt lại toàn bộ chính sách phiên của ứng dụng theo cùng một mốc.

`SessionNotOnOrAfter`, nếu có và được áp dụng, cung cấp ràng buộc liên quan phiên trong authentication statement. Ứng dụng vẫn phải xử lý theo profile và chính sách của mình.

Những hệ quả cần nhớ:

- Assertion đã hết hạn không được dùng lại để tạo một phiên mới.
- Một phiên ứng dụng được tạo hợp lệ không nhất thiết bị xóa đúng lúc Conditions hết hạn.
- Phiên Keycloak và phiên ứng dụng là hai trạng thái khác nhau.
- Thay tuổi thọ assertion không tự triển khai đăng xuất toàn cục hoặc thu hồi quyền ở ứng dụng.

Cần thiết kế riêng idle timeout, thời hạn tối đa, Single Logout nếu dùng, và xử lý thu hồi quyền theo yêu cầu của hệ thống.

## 9. Chống phát lại cần nhiều hơn một thời hạn ngắn

Một assertion còn hiệu lực vẫn có thể bị gửi lại trong cửa sổ cho phép. Vì vậy, thời gian ngắn giúp giảm phạm vi nhưng không thay thế chống replay.

Trong luồng SP khởi tạo, các cơ chế thường cần phối hợp gồm:

- Request ID khó đoán và được lưu trong trạng thái đăng nhập đang chờ.
- Kiểm tra `InResponseTo` phù hợp request và ngữ cảnh trình duyệt.
- Xác minh một response hoặc assertion chỉ được dùng theo chính sách.
- Lưu dấu đã sử dụng với phạm vi issuer và ID phù hợp.
- Xử lý nguyên tử để hai request đồng thời không cùng chấp nhận một thông điệp.

Cache chống replay phải hoạt động đúng trong cụm. Nếu hai node lưu hoàn toàn riêng mà không có thiết kế bù đắp, cùng một thông điệp có thể được thử tại những node khác nhau.

Thời gian giữ dấu cần bao phủ cửa sổ mà thông điệp có thể còn được chấp nhận, kể cả dung sai theo chính sách. Không xóa dấu quá sớm trong khi assertion vẫn có thể hợp lệ.

Không đánh dấu một tài khoản đã đăng nhập chỉ vì request ID khớp trước khi hoàn tất xác minh. Việc tiêu thụ trạng thái và tạo phiên cần được thiết kế để vừa chống phát lại vừa tránh trạng thái không nhất quán khi kiểm tra thất bại.

## 10. Trách nhiệm kiểm tra khi dùng Keycloak

### 10.1. Keycloak là IdP cho một ứng dụng

Keycloak tạo response theo client SAML và chính sách của realm. Ứng dụng SP là nơi xác minh những điều kiện của thông điệp nhận được.

Cần kiểm tra:

- Entity ID của SP trong cấu hình client có đúng Audience dự kiến không.
- ACS, binding và URL công khai có đúng Destination và Recipient không.
- Các thiết lập tuổi thọ liên quan tạo ra mốc thời gian nào trong XML thực tế.
- SP có dung sai đồng hồ phù hợp và đồng hồ đúng không.
- SP có chống replay và quản lý pending request không.

Không giả định một tùy chọn tên gần giống thời hạn token hoặc phiên sẽ tác động đến mọi trường SAML. Tên cấu hình và cách ánh xạ sang thông điệp có thể khác theo phiên bản; cần đối chiếu tài liệu đúng bản triển khai và quan sát XML thử nghiệm.

### 10.2. Keycloak là SP khi làm broker tới IdP bên ngoài

Keycloak tiếp nhận response tại ACS của quan hệ broker. Khi đó cần xác nhận:

- IdP bên ngoài dùng đúng Entity ID mà Keycloak công bố trong vai SP của quan hệ đó.
- Recipient và Destination trỏ về endpoint broker công khai đúng alias.
- Chính sách xác minh chữ ký và issuer được cấu hình đúng.
- Clock skew, nếu có tùy chọn, được đặt với đơn vị và phạm vi rõ ràng.
- Các node Keycloak có thời gian nhất quán.

Một lỗi Audience ở quan hệ broker không nên được sửa bằng cách thay Entity ID của một client SAML không liên quan trong realm. Trước tiên phải xác định đúng chiều và đúng quan hệ tin cậy.

## 11. Proxy và nhiều ACS tạo ra những lỗi tinh vi

Giả sử người dùng truy cập:

```text
https://expense.example.org/saml/acs
```

nhưng ứng dụng phía sau proxy tự nhìn thấy:

```text
http://expense-internal:8080/saml/acs
```

Nếu bộ xử lý dùng sai URL để kiểm tra Recipient hoặc Destination, một response đúng theo địa chỉ công khai có thể bị từ chối.

Cách xử lý là cấu hình đúng địa chỉ công khai, hostname và cơ chế tin proxy theo nền tảng. Chỉ tin header từ proxy đã được phép; không dùng mọi header do client tùy ý gửi để dựng URL kiểm tra.

Nếu SP có nhiều ACS, mỗi endpoint phải được đăng ký có chủ đích cùng binding tương ứng. Không biến kiểm tra thành “cùng tên miền là được”, vì các đường dẫn khác có thể thuộc ứng dụng hoặc mức tin cậy khác.

Redirect từ ACS cũ sang ACS mới cũng không tự làm thông điệp hợp lệ cho địa chỉ mới. Cần cập nhật metadata và cấu hình đối tác thay vì dựa vào chuyển hướng ngoài giao thức.

## 12. Quy trình kiểm tra một response bị từ chối

### Bước 1: Xác định bên đang từ chối

Ứng dụng từ chối response của Keycloak khác với Keycloak broker từ chối response của IdP ngoài. Ghi nhận realm, client hoặc alias, phiên bản và endpoint thực tế.

### Bước 2: Đọc thông điệp bằng dữ liệu được phép

Thu thập thông điệp thử và log phù hợp. Bảo vệ SAML Response vì nó có thể chứa thông tin cá nhân và dữ liệu xác thực còn hiệu lực. Không đưa thông điệp thật lên công cụ giải mã công khai không được phê duyệt.

### Bước 3: Đối chiếu định danh và endpoint

Lập một bảng nhỏ:

```text
Issuer nhận được      ↔ IdP Entity ID tin cậy
Audience nhận được    ↔ SP Entity ID được chấp nhận
Recipient nhận được   ↔ ACS hợp lệ của confirmation
Destination nhận được ↔ endpoint nhận theo luồng
InResponseTo          ↔ AuthnRequest đang chờ, khi áp dụng
```

So sánh chính xác giá trị, bao gồm scheme, hostname và đường dẫn theo chính sách. Không tự bỏ phần chuỗi đang gây lỗi để làm chúng trông giống nhau.

### Bước 4: Đối chiếu thời gian

Ghi lại IssueInstant, Conditions, SubjectConfirmationData và thời gian UTC tại node nhận. Xác định dung sai thực sự đang áp dụng.

Nếu có nhiều confirmation, kiểm tra một confirmation hoàn chỉnh theo profile. Nếu có nhiều điều kiện, không bỏ qua những điều kiện chưa được công cụ hiển thị nổi bật.

### Bước 5: Xem liên hệ request và replay

Kiểm tra request có còn chờ không, có bị tiêu thụ trước đó không, phiên trình duyệt có đúng không và cùng assertion đã xuất hiện trên node khác chưa.

### Bước 6: Sửa đúng nguyên nhân rồi kiểm thử lại

Cập nhật metadata, endpoint, Entity ID, đồng bộ đồng hồ hoặc cấu hình đúng lớp. Không bỏ kiểm tra Audience, Recipient, Destination hay thời gian như một cách sửa chung.

## 13. Thiết kế kiểm thử độc lập cho từng ràng buộc

| Trường hợp thử | Kết quả cần đạt |
|---|---|
| Đúng chữ ký, Audience, endpoint, thời gian và request | Chấp nhận theo chính sách và tạo phiên đúng người dùng |
| Audience thuộc SP khác | Từ chối |
| Recipient không thuộc ACS được phép | Từ chối theo profile và chính sách |
| Destination không đúng endpoint | Từ chối theo ràng buộc áp dụng |
| Thời gian trước NotBefore ngoài skew | Từ chối |
| Thời gian tại hoặc sau NotOnOrAfter ngoài skew | Từ chối |
| Conditions còn hạn nhưng confirmation hết hạn | Từ chối confirmation không hợp lệ |
| Confirmation còn hạn nhưng Conditions hết hạn | Từ chối assertion |
| InResponseTo không khớp request trong luồng SP khởi tạo | Từ chối |
| Gửi lại cùng thông điệp đã dùng | Không tạo thêm phiên trái chính sách |
| Cùng thông điệp đến hai node đồng thời | Không vượt qua kiểm soát chống replay do khác node |
| IdP khởi tạo khi hệ thống chưa cho phép | Không tự coi là response của một request hợp lệ |

Khi sửa một trường trong XML đã ký, chữ ký cũng có thể trở nên sai. Một lần từ chối vì chữ ký không chứng minh bộ kiểm tra Audience hoặc thời gian đã được thử riêng.

Để kiểm thử từng điều kiện, dùng môi trường và công cụ kiểm thử được phép, tạo thông điệp được ký hợp lệ cho kịch bản tương ứng hoặc dùng khả năng kiểm thử của sản phẩm. Không lấy việc tắt chữ ký trong production làm cách tạo điều kiện thử.

Các kiểm thử ở biên thời gian cần kiểm soát đồng hồ hoặc thời gian kiểm tra theo công cụ phù hợp. Không chỉnh đồng hồ máy chủ production để thử một assertion hết hạn.

## 14. Những nhầm lẫn thường gặp

### “Chữ ký đúng thì các trường khác không quan trọng”

Chữ ký chứng minh thông điệp không bị thay đổi ngoài ý định của bên ký trong mô hình tin cậy đã chọn. Nó không chứng minh thông điệp dành cho mọi SP hoặc còn hiệu lực mãi.

### “Audience và Recipient phải luôn bằng nhau”

Audience thường là Entity ID, Recipient thường là endpoint. Chúng chỉ giống nhau khi thiết kế tình cờ dùng cùng một chuỗi.

### “Hết hạn assertion là người dùng bị đăng xuất”

Hạn assertion và vòng đời phiên ứng dụng có vai trò khác nhau. Chính sách phiên và đăng xuất cần được triển khai riêng.

### “IssueInstant mới nghĩa là người dùng vừa nhập mật khẩu”

IdP có thể phát hành assertion dựa trên phiên xác thực đã có. Phải xét AuthnInstant và authentication context nếu cần độ mới hoặc mức bảo đảm xác thực.

### “Tăng skew sẽ giải quyết mọi lỗi hết hạn”

Skew lớn mở rộng cửa sổ chấp nhận và có thể che lỗi đồng hồ hoặc replay. Cần đo và sửa nguyên nhân trước.

### “Redirect đến endpoint mới là đủ sau khi đổi ACS”

Endpoint trong thông điệp vẫn cần khớp chính sách và cấu hình mới. Chuyển hướng HTTP không thay thế cập nhật quan hệ SAML.

## 15. Bài tập đọc và đánh giá điều kiện

Một SP có Entity ID `urn:example:reporting:prod` và ACS `https://reports.example.org/saml/acs`. Nó nhận một assertion có:

```text
Audience:                         urn:example:reporting:prod
Recipient:                        https://reports.example.org/saml/acs
Response Destination:             https://reports.example.org/saml/acs
Conditions NotBefore:             2026-11-30T08:00:00Z
Conditions NotOnOrAfter:          2026-11-30T08:05:00Z
Confirmation NotOnOrAfter:        2026-11-30T08:03:00Z
AuthnInstant:                     2026-11-30T07:30:00Z
SessionNotOnOrAfter:              2026-11-30T16:00:00Z
Thời gian hiện tại tại SP:        2026-11-30T08:04:00Z
Clock skew:                      30 giây
```

Giả sử chữ ký đúng và request correlation phù hợp, hãy trả lời:

1. Audience có khớp SP không? Vì sao không so sánh nó với ACS?
2. Confirmation còn hiệu lực vào thời gian hiện tại không?
3. SessionNotOnOrAfter còn xa có làm assertion được chấp nhận lại không?
4. IssueInstant mới, nếu có, có chứng minh người dùng vừa xác thực lúc 08:04 không?
5. Những kiểm tra nào cần thực hiện nếu cùng thông điệp đã được dùng trước đó?
6. Nếu proxy làm ứng dụng nhìn thấy một hostname nội bộ, cần sửa lớp nào?

Kết quả đánh giá phải dựa trên toàn bộ điều kiện áp dụng. Một thông điệp chỉ nên được dùng để tạo phiên khi đúng bên phát hành, đúng đối tượng nhận, đúng endpoint, đúng thời điểm và đúng ngữ cảnh đăng nhập.