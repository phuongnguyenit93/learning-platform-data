# Giới hạn thời gian xác thực tăng cường và yêu cầu xác thực lại

Một nhân viên đăng nhập bằng MFA lúc 08:00 và giữ phiên làm việc đến 16:00. Nếu lúc 15:58 họ muốn thêm passkey mới, thay email khôi phục hoặc xuất dữ liệu mật, hệ thống có nên cho phép ngay vì “tài khoản đã từng dùng MFA” không? **Không nhất thiết.** Phiên đăng nhập vẫn còn hiệu lực chỉ chứng minh hệ thống tiếp tục chấp nhận một trạng thái đã xác thực; nó không tự bảo đảm **lần xác thực mạnh gần nhất còn đủ mới** cho hành động có rủi ro cao.

**Xác thực tăng cường (step-up authentication)** là yêu cầu cung cấp bằng chứng xác thực phù hợp hơn khi hành động, tài nguyên hoặc bối cảnh cần mức bảo vệ cao hơn. **Xác thực lại (reauthentication)** là việc thực hiện một nghi thức xác thực mới thay vì chỉ dựa vào phiên cũ. Hai cơ chế liên quan nhưng không đồng nhất: reauthentication có thể chỉ làm mới bằng chứng ở mức cũ; step-up phải đạt mức bảo đảm mà hành động yêu cầu.

Bài thuộc chương **Phiên xác thực và liên kết định danh** của kiến thức **bảo mật xác thực đa yếu tố (MFA)** nói chung. Trọng tâm là thời hạn phiên, thời gian “còn mới” của MFA, khi nào phải yêu cầu lại bằng chứng, và cách ứng dụng xác minh điều đó khi đăng nhập qua hệ thống danh tính liên kết (**federation/SSO**). Nội dung độc lập với ngôn ngữ lập trình, framework và nhà cung cấp.

> **Nguyên tắc cốt lõi:** Quyết định cho phép thao tác nhạy cảm phải dựa trên **mức bảo đảm thực sự được chứng minh, thời điểm xác thực tương ứng, tài khoản/phiên hiện tại, mục đích và chính sách của hành động**. Một cookie còn sống, token vừa được làm mới hoặc nút “Remember me” không thay thế bằng chứng MFA vừa thực hiện.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **phiên đăng nhập**, **idle timeout**, **absolute timeout**, **token lifetime**, **authentication age** và **step-up freshness**.
- Xác định các thao tác cần step-up, cần reauthentication hoặc phải chặn hẳn dù người dùng xác thực lại thành công.
- Thiết kế chính sách thời gian theo **mức độ rủi ro và mức bảo đảm**, không dùng một thời hạn chung cho mọi hành động.
- Giải thích vì sao **làm mới access token** hay mở khóa màn hình không mặc nhiên chứng minh người dùng vừa thực hiện MFA.
- Quản lý bằng chứng xác thực lại có ràng buộc **account, session, assurance, method, purpose, thời gian và giao dịch**.
- Hiểu vai trò `auth_time`, `max_age`, `acr`, `amr` trong OpenID Connect và `ForceAuthn`, `AuthnInstant`, `AuthnContext` trong SAML.
- Nhận biết sự khác biệt giữa **phiên tại IdP** và **phiên tại ứng dụng phụ thuộc (RP/SP)**, bao gồm đăng xuất, thu hồi và timeout.
- Kiểm thử các lỗi vượt quá thời hạn, sử dụng bằng chứng MFA cũ, downgrade phương thức, nhầm phiên và vượt qua step-up.

## 2. Sáu đồng hồ không được nhầm với nhau

| Khái niệm | Đo cái gì? | Khi hết hạn thì sao? |
| --- | --- | --- |
| **Idle timeout** | Khoảng thời gian phiên không có hoạt động được hệ thống tính là hợp lệ | Phiên có thể bị kết thúc hoặc yêu cầu xác thực lại |
| **Absolute/overall session timeout** | Thời gian tối đa từ mốc tạo/xác thực phiên theo chính sách, không kéo dài vô hạn chỉ do hoạt động | Phải tái xác thực hoặc khởi tạo phiên mới phù hợp |
| **Access token lifetime** | Thời gian token truy cập còn được bên nhận chấp nhận | Token hết hạn; có thể được đổi bằng refresh token nếu hợp lệ |
| **Refresh token lifetime** | Thời gian/điều kiện token có thể xin access token mới | Cần quy trình cấp token hoặc xác thực mới tùy chính sách |
| **Authentication age** | Thời gian kể từ **sự kiện xác thực người dùng thực tế** được tin cậy | Có thể vượt ngưỡng để làm thao tác đòi xác thực mới |
| **Step-up freshness** | Thời gian kể từ **sự kiện đạt đúng mức bảo đảm/phương thức** cần cho hành động | Phải step-up lại trước hành động liên quan |

**Ví dụ:** access token được phát lúc 15:55 từ refresh token, nhưng lần người dùng trực tiếp dùng khóa FIDO2 là 08:00. Thời điểm token mới được phát **không làm lần xác thực FIDO2 tự trở nên mới hơn**.

Ngược lại, một người có thể vừa hoàn tất step-up lúc 15:58 trong phiên đã tạo từ 08:00. Việc đó có thể đáp ứng yêu cầu “MFA gần đây” cho hành động được phép, nhưng **không được coi là tự động xóa mọi giới hạn tuyệt đối của phiên**. Cách tái xác thực tương tác với giới hạn phiên phải tuân theo chính sách và tiêu chuẩn áp dụng.

## 3. Step-up, reauthentication và authorization có vai trò khác nhau

| Cơ chế | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người đang đăng nhập chứng minh quyền đối với danh tính nào? | Đăng nhập bằng passkey |
| **Reauthentication** | Danh tính có vừa được xác thực lại theo yêu cầu không? | Yêu cầu người dùng thực hiện assertion WebAuthn mới |
| **Step-up** | Có đủ mức bảo đảm cao hơn hoặc phương thức bắt buộc không? | Chuyển từ phiên mật khẩu sang FIDO2 có UV |
| **Transaction confirmation** | Người dùng có phê duyệt **nội dung hành động cụ thể** không? | Xác nhận người nhận và số tiền của lệnh chuyển |
| **Authorization** | Người dùng có quyền làm thao tác đó không? | Kiểm tra vai trò được phép thêm quản trị viên |

Người dùng vừa thực hiện FIDO2 thành công **vẫn không được** cấp quyền quản trị nếu họ không có quyền theo chính sách. Cùng lúc, một phiên quản trị hợp lệ có thể phải xác thực lại trước khi đổi phương tiện MFA hoặc truy xuất bí mật.

**Một lần nhập lại mật khẩu** có thể là reauthentication nhưng không phải step-up đạt chuẩn nếu chính sách yêu cầu **phishing-resistant MFA**. Hệ thống phải kiểm tra **phương thức và mức bảo đảm**, không chỉ cờ “vừa đăng nhập lại”.

## 4. Khi nào cần yêu cầu xác thực tăng cường?

Có thể nhóm các sự kiện theo rủi ro:

| Tình huống | Quyết định điển hình | Lý do |
| --- | --- | --- |
| Xem nội dung thông thường trong phiên còn hợp lệ | Chấp nhận phiên hiện tại nếu chính sách cho phép | Tránh yêu cầu MFA quá thường xuyên |
| Xuất lượng lớn dữ liệu nhạy cảm | Step-up mạnh và đủ mới; kiểm tra quyền riêng | Giảm nguy cơ lạm dụng phiên cũ |
| Thêm/xóa passkey, đổi số hoặc email khôi phục | Reauthentication/step-up trước thay đổi | Bảo vệ vòng đời yếu tố |
| Cấp quyền quản trị hoặc đổi policy xác thực | Phương thức chống phishing, độ mới cao, phê duyệt bổ sung nếu cần | Hậu quả có thể lan rộng |
| Thao tác tài chính có giá trị lớn | Step-up và xác nhận giao dịch đúng nội dung | Không chỉ cần đúng người mà còn đúng giao dịch |
| Phiên xuất hiện dấu hiệu bất thường | Yêu cầu xác thực lại, giảm quyền hoặc chặn theo mức rủi ro | Có thể có chiếm phiên |
| Tài khoản bị khóa hoặc bị thu hồi quyền | **Chặn** dù MFA còn mới | Xác thực không thay thế authorization |
| Nghi kênh recovery/authenticator bị chiếm | Hạn chế truy cập và vào quy trình ứng cứu/khôi phục | Không nên tin vào bằng chứng bị nghi ngờ |

**Tín hiệu rủi ro** như IP, vị trí hoặc dấu vân tay thiết bị chỉ là dữ liệu hỗ trợ. Chúng **không tự là yếu tố xác thực** và có thể bị giả mạo hoặc thay đổi hợp lệ.

## 5. Thiết lập thời hạn theo chính sách, không theo cảm tính

Một chính sách thực tế thường gắn **tập hành động → mức bảo đảm tối thiểu → độ mới tối đa → giới hạn phiên → cách xử lý khi hết hạn**.

### Ví dụ bảng chính sách minh họa

| Nhóm hành động | Mức bảo đảm yêu cầu | Độ mới được chấp nhận | Khi vượt ngưỡng |
| --- | --- | --- | --- |
| Đọc dữ liệu không nhạy cảm | Mức xác thực cơ sở của phiên | Theo giới hạn phiên | Đăng nhập/xác thực lại nếu phiên hết hạn |
| Xem dữ liệu nhạy cảm | MFA được chính sách chấp nhận | Ví dụ trong **15 phút** gần nhất | Reauthentication hoặc step-up |
| Thêm/xóa phương tiện MFA | Phương thức mạnh được quy định | Ví dụ trong **5 phút** gần nhất | Yêu cầu thử thách mới |
| Đổi quyền quản trị | Phương thức chống phishing, đúng role | Ví dụ trong **3 phút** gần nhất | Step-up và kiểm tra/phê duyệt quyền |
| Phê duyệt giao dịch giá trị cao | Bảo đảm mạnh, gắn giao dịch | Theo **một yêu cầu/giao dịch ngắn hạn** | Hủy phê duyệt, lập yêu cầu mới |

**Các số 15/5/3 phút hoàn toàn là ví dụ thiết kế, không phải yêu cầu số phút của NIST hoặc quy định chung.** Hệ thống thực tế phải xác định thời hạn dựa trên **threat model, yêu cầu nghiệp vụ, khả năng sử dụng, AAL/pháp lý và tiêu chuẩn áp dụng**.

### Cần định nghĩa rõ ngưỡng thời gian

Giả sử quy tắc là “MFA trong 5 phút gần nhất”:

- **Mốc bắt đầu:** thời điểm verifier/IdP chấp nhận bằng chứng đúng mức bảo đảm, không phải lúc phát token mới.
- **Đồng hồ:** dùng thời gian đáng tin cậy ở server, xử lý lệch đồng hồ có giới hạn.
- **Biên:** quy định rõ `age ≤ 5 phút` hay `age < 5 phút`; không để mỗi service hiểu khác nhau.
- **Thời điểm so sánh:** trước khi cấp quyền cho **hành động nhạy cảm**, và kiểm tra lại tại cổng thực thi nếu nghiệp vụ yêu cầu.
- **Phiên/thiết bị:** xác định bằng chứng có được phép tái sử dụng trong một phiên cụ thể hay phải hoàn toàn mới cho từng giao dịch.

**Độ mới và thời hạn phiên là hai điều kiện kết hợp.** Ví dụ: cả “session hợp lệ” **và** “step-up đạt mức yêu cầu, còn mới” đều phải đúng.

## 6. Session timeout: idle và absolute

Một phiên đăng nhập nên có chính sách rõ cho **không hoạt động** và **thời gian tồn tại tổng thể**.

**Idle timeout** giảm rủi ro từ một phiên bị bỏ quên trên thiết bị. **Absolute timeout** giới hạn việc kéo dài phiên vô hạn dù người dùng thường xuyên nhấp hoặc ứng dụng gửi yêu cầu nền.

Những điểm cần quy định:

- “Hoạt động” có nghĩa là **tương tác của người dùng** hay mọi request, kể cả polling/refresh chạy nền?
- Request nền **không nên tự kéo dài phiên mãi mãi** khi chính sách đòi thời gian không hoạt động của người dùng.
- Phiên hết hạn phải bị kiểm tra tại **server**, không chỉ chuyển sang màn hình login ở client.
- Sau khi xác thực lại, có tạo/luân chuyển session ID hoặc cập nhật mốc phiên hay không?
- Người dùng có thể đăng xuất khỏi mọi thiết bị và thu hồi session hiện hữu không?
- Giới hạn của phiên tại ứng dụng có phù hợp với phiên IdP hay không?

### Tương tác với tiêu chuẩn AAL

NIST SP 800-63B-4 đưa ra các yêu cầu về **reauthentication và session management** theo mức bảo đảm. Khi một hệ thống tuyên bố đạt một AAL cụ thể, cần tuân thủ **giới hạn thời gian, điều kiện xác thực lại và thuộc tính session** của chính phiên bản tiêu chuẩn đó.

**Không tự áp một cặp số timeout “phổ biến” cho mọi AAL, mọi ngành hoặc mọi sản phẩm.** Bảng ví dụ trong bài chỉ giúp diễn giải chính sách, không thay các ngưỡng quy phạm áp dụng.

## 7. Bằng chứng “MFA vừa thực hiện” phải có nội dung gì?

Ứng dụng không nên dùng cờ toàn cục `mfa_completed = true` mà không biết **khi nào, ở đâu và bằng phương thức nào**.

Một bản ghi khái niệm phía verifier:

```yaml
subject_id: "account-42"
session_ref: "opaque-session-reference"
authentication_event_id: "auth-event-902"
authenticated_at: "2030-05-06T09:10:00Z"
assurance_level: "organization-defined-strong"
methods:
  - "webauthn"
user_verification: true
phishing_resistant: true
purpose: "CHANGE_RECOVERY_CONTACT"
valid_for_action_until: "2030-05-06T09:15:00Z"
status: "VALID"
```

*Đây là ví dụ cấu trúc dữ liệu, không phải một token hay chuẩn trao đổi bắt buộc.*

| Trường | Vì sao cần? |
| --- | --- |
| `subject_id` | Chứng minh sự kiện thuộc đúng danh tính |
| `session_ref` | Giảm rủi ro lấy bằng chứng từ phiên khác |
| `authentication_event_id` | Phân biệt các lần xác thực, hỗ trợ audit và chống dùng trùng |
| `authenticated_at` | Tính tuổi của bằng chứng |
| `assurance_level / methods` | Quyết định có đáp ứng chính sách không |
| `user_verification` | Biết có xác minh người dùng khi phương thức yêu cầu |
| `purpose` | Ngăn dùng xác thực đổi hồ sơ để thực hiện thao tác khác |
| `valid_for_action_until` | Giới hạn độ mới cho phạm vi được phép |
| `status` | Hủy hoặc tiêu thụ bằng chứng khi cần |

**Mức bảo đảm không được quyết định bằng tên gọi ở client.** Ví dụ một WebAuthn assertion chỉ có UP nhưng thiếu UV không được coi là đã đạt yêu cầu UV chỉ vì ứng dụng gọi nó là passkey.

Một phiên có thể lưu nhiều sự kiện xác thực, nhưng quyết định thao tác phải tham chiếu **đúng sự kiện phù hợp nhất còn hiệu lực**.

## 8. Reauthentication thật sự phải có sự kiện xác thực mới

Để bảo đảm “vừa xác thực lại”, cần phân biệt **hành động của người dùng** và **cập nhật trạng thái kỹ thuật**.

| Sự kiện | Có chứng minh reauthentication vừa xảy ra? |
| --- | --- |
| Người dùng hoàn tất assertion WebAuthn mới theo policy | **Có thể**, nếu verifier xác minh đúng và ghi thời điểm |
| Người dùng thực hiện lại MFA qua IdP, RP nhận bằng chứng mới | **Có thể**, nếu RP kiểm tra thời gian và mức bảo đảm |
| Trang được tải lại | **Không** |
| Access token được phát từ refresh token | **Không tự động** |
| Phiên SSO còn hoạt động và IdP cấp token mới không hỏi người dùng | **Không tự động** |
| Ứng dụng nhớ thiết bị và bỏ qua thử thách | **Không mặc nhiên** |
| Người dùng mở khóa màn hình điện thoại | **Không tự chứng minh** RP đã được xác thực lại |
| Người dùng nhập lại mật khẩu khi policy đòi FIDO2 UV | Là xác thực lại ở **mức khác**, chưa chắc đủ |
| Người dùng vừa bấm “Xác nhận” trên hộp thoại không được bảo vệ | **Không đủ** làm bằng chứng xác thực mạnh |

Một quy trình có thể **tái sử dụng kết quả MFA đủ mới** theo chính sách. Nhưng khi tác vụ **bắt buộc sự kiện xác thực mới**, hệ thống phải bảo đảm sự kiện mới thật sự diễn ra và **không chấp nhận việc IdP phát lại phiên cũ** như thể vừa có một tương tác người dùng mới.

## 9. Vòng đời yêu cầu step-up

```mermaid
flowchart TD
    A["Yêu cầu thao tác nhạy cảm"] --> B{"Phiên còn hiệu lực?"}
    B -->|"Không"| C["Đăng nhập/xác thực lại"]
    B -->|"Có"| D{"Mức bảo đảm và độ mới đủ?"}
    C --> D
    D -->|"Đủ"| E["Kiểm tra quyền và giao dịch"]
    D -->|"Thiếu / đã cũ"| F["Tạo step-up request riêng"]
    F --> G["Người dùng xác thực bằng phương thức được phép"]
    G --> H{"Bằng chứng hợp lệ, đủ mới, đúng request?"}
    H -->|"Không"| I["Từ chối / thử lại có giới hạn"]
    H -->|"Có"| E
    E --> J{"Quyền và trạng thái còn đúng?"}
    J -->|"Có"| K["Thực hiện đúng hành động"]
    J -->|"Không"| I
```

### Những ràng buộc phải có

Một step-up request mới nên được gắn với:

- **Account** đang được xác thực.
- **Phiên/yêu cầu** đã khởi tạo step-up.
- **Mức bảo đảm và phương thức** được phép.
- **Purpose**: đổi MFA, truy cập dữ liệu, cấp quyền hoặc phê duyệt giao dịch.
- **Challenge mới**, hạn và trạng thái dùng một lần khi giao thức yêu cầu.
- **Transaction ID/version/snapshot** nếu đang xác nhận một giao dịch cụ thể.

Khi yêu cầu **hết hạn, bị hủy, quyền bị thu hồi hoặc dữ liệu giao dịch thay đổi**, bằng chứng pending phải không còn được phép dùng để hoàn tất hành động cũ.

**Phân biệt lại:** Một step-up xác minh danh tính cho phép tiếp tục luồng nghiệp vụ; nó **không tự thay kiểm tra phân quyền hoặc sự đồng ý với đúng nội dung giao dịch**.

## 10. Độ mới của step-up trong hệ thống nhiều phiên

Một người có thể đăng nhập đồng thời từ laptop, điện thoại và hai tab khác nhau. Nếu tài khoản vừa thực hiện MFA trên điện thoại, liệu laptop có được hưởng kết quả đó?

**Không có đáp án mặc định cho mọi hệ thống.** Chính sách cần chỉ rõ phạm vi sử dụng:

- **Theo yêu cầu/giao dịch:** bằng chứng chỉ hoàn tất một request cụ thể.
- **Theo phiên:** cho phép một tập hành động trong cùng session cho đến khi hết hạn.
- **Theo thiết bị:** có thể xem xét bằng chứng từ một thiết bị nếu hệ thống có cơ chế liên kết đủ tin cậy.
- **Theo tài khoản:** phạm vi rộng hơn, dễ mắc lỗi dùng lại bằng chứng sai phiên; chỉ cân nhắc khi có thiết kế và kiểm soát rõ ràng.

Với thao tác nhạy cảm như thêm passkey hoặc thay kênh khôi phục, **nên ưu tiên ràng buộc step-up với phiên và mục đích hiện tại**, thay vì gắn một cờ MFA còn hiệu lực chung cho toàn bộ tài khoản.

### Hai tab có thể gây lỗi gì?

1. Tab A yêu cầu step-up để xem tài liệu mật.
2. Tab B chuẩn bị xóa một khóa FIDO2.
3. Tab A hoàn thành MFA.
4. Nếu tab B thấy `mfa_ok=true` toàn tài khoản và tự hoàn tất việc xóa khóa, hệ thống đã mắc lỗi **cross-purpose/cross-request**.

Biện pháp: yêu cầu riêng, challenge riêng hoặc phạm vi tái sử dụng được định nghĩa chặt, kiểm tra **độ mới + mức bảo đảm + đúng mục đích** tại server.

## 11. Liên kết định danh: IdP và ứng dụng có hai phiên khác nhau

Trong hệ thống **single sign-on (SSO)**:

- **Identity Provider (IdP)** thực hiện xác thực người dùng và có thể duy trì phiên SSO của riêng mình.
- **Relying Party (RP)/Service Provider (SP)** tin vào kết quả từ IdP rồi **tạo phiên ứng dụng riêng**.
- **Ứng dụng/API** có thể phát access token hoặc session cookie khác với phiên IdP.
- **Cơ chế federation** chuyển những khẳng định cần thiết về danh tính và ngữ cảnh xác thực, nhưng không tự bảo đảm mọi phiên hết hạn cùng lúc.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Ứng dụng RP
    participant IDP as IdP
    U->>APP: Xin thao tác nhạy cảm
    APP->>APP: Phiên RP còn hiệu lực nhưng step-up đã cũ
    APP->>IDP: Yêu cầu xác thực đủ mới + mức bảo đảm
    IDP->>U: Yêu cầu phương thức xác thực phù hợp
    U->>IDP: Hoàn tất xác thực
    IDP-->>APP: Assertion / ID Token chứa ngữ cảnh xác thực
    APP->>APP: Kiểm tra signature, issuer, audience, time, assurance, request
    APP->>APP: Kiểm tra quyền, purpose và trạng thái giao dịch
    APP-->>U: Cho phép / từ chối thao tác
```

**Lỗi cần tránh:** RP gửi người dùng sang IdP rồi nhận về một token mới, nhưng IdP chỉ tận dụng **phiên SSO cũ** và không yêu cầu chứng thực mới. Nếu RP chỉ nhìn **thời điểm token phát hành**, nó có thể cho rằng MFA vừa xảy ra trong khi lần xác thực thật đã cũ.

## 12. OpenID Connect: `auth_time` và `max_age`

**OpenID Connect (OIDC)** cung cấp cơ chế chuẩn để bên phụ thuộc yêu cầu và đọc thông tin về thời gian xác thực:

| Tham số/claim | Vai trò |
| --- | --- |
| `max_age` | Khoảng thời gian xác thực tối đa mà RP muốn chấp nhận trong yêu cầu xác thực |
| `auth_time` | Thời điểm **người dùng được xác thực** do IdP khẳng định, không phải thời điểm phát token |
| `prompt=login` | Yêu cầu IdP nhắc người dùng xác thực lại; **không tự yêu cầu MFA ở một mức cụ thể** |
| `acr_values` | Các giá trị/mức ngữ cảnh xác thực RP muốn IdP đáp ứng; cần xem hợp đồng/hỗ trợ của IdP |
| `acr` | Ngữ cảnh/mức xác thực mà IdP khẳng định đã đạt theo hệ thống giá trị tương ứng |
| `amr` | Thông tin về các phương thức đã sử dụng nếu IdP phát hành; không thay chính sách bảo đảm |
| `iat` | Thời điểm phát ID Token; **khác** thời điểm người dùng xác thực |
| `nonce` | Giá trị giúp gắn phản hồi ID Token với yêu cầu và giảm nguy cơ replay, theo đúng luồng OIDC |

### Luồng yêu cầu xác thực đủ mới

1. RP xác định hành động yêu cầu mức bảo đảm cụ thể và độ mới tối đa.
2. RP tạo **yêu cầu OIDC mới** kèm `max_age` theo chính sách, và các tham số ngữ cảnh như `acr_values` nếu cần.
3. IdP kiểm tra tình trạng phiên và **phải thực hiện xác thực lại nếu thời điểm xác thực cũ vượt `max_age`** theo ngữ nghĩa OIDC.
4. RP nhận ID Token qua luồng được bảo vệ, kiểm tra chữ ký, issuer, audience, hạn, nonce/state và các kiểm soát liên quan.
5. RP kiểm tra `auth_time` có đủ mới cho yêu cầu, cùng `acr`/`amr` khi có và được tin cậy theo hợp đồng.
6. RP ghi nhận kết quả **cho đúng session/purpose** rồi mới tiếp tục kiểm tra phân quyền.

Theo OIDC Core, khi RP sử dụng `max_age`, ID Token phản hồi **phải có `auth_time`** để RP biết thời điểm xác thực được IdP khẳng định. Nếu thiếu claim bắt buộc hoặc IdP không đáp ứng yêu cầu, RP **không nên mặc định cấp quyền nhạy cảm**.

### `max_age=0` và `prompt=login`

- `max_age=0` thường được dùng để yêu cầu IdP thực hiện **xác thực ngay ở yêu cầu này**.
- `prompt=login` yêu cầu hiển thị luồng đăng nhập lại, nhưng **không tự chứng minh** đã dùng đúng phương thức/mức MFA cần thiết.
- RP vẫn phải **kiểm tra ngữ cảnh thực tế trong phản hồi** và quan hệ với chính sách của mình; không coi việc gửi tham số là bằng chứng đủ.

**Quan trọng:** `auth_time` mô tả thời điểm xác thực mà IdP công bố; nó **không tự có nghĩa là thời điểm step-up đạt một mức MFA cụ thể**, đặc biệt khi IdP cho nhiều loại xác thực. RP cần hợp đồng nhất quán về `acr`, sự kiện step-up và ý nghĩa timestamp tương ứng.

Tài liệu: [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).

## 13. `acr` và `amr`: đừng tin giá trị chỉ vì nó có tên đẹp

Giả sử ứng dụng cần **MFA chống phishing có UV** trước khi đổi quyền quản trị. IdP trả:

```json
{
  "auth_time": 1904298000,
  "acr": "urn:example:assurance:strong",
  "amr": ["webauthn"]
}
```

Đây chỉ là **ví dụ minh họa**, không phải token thật hay cách đặt tên bắt buộc.

Các câu hỏi mà RP cần được trả lời:

- `acr = strong` ở IdP cụ thể **được định nghĩa chính xác là gì**?
- Nó bảo đảm **phishing-resistant**, **UV**, MFA hay chỉ một mật khẩu mạnh?
- `amr = webauthn` có thể biểu thị WebAuthn, nhưng có chứng minh **UV được enforce** không?
- IdP phát biểu thời điểm xác thực nào? Có phải **lần step-up mới nhất đạt mức yêu cầu**?
- IdP nào được RP tin để đưa ra mức bảo đảm này? Các IdP khác có thể dùng cùng một chuỗi với ý nghĩa khác nhau.

**Không tự quy đổi `amr` hay `acr` sang AAL chỉ bằng tên.** Tổ chức phải định nghĩa **assurance mapping** và hợp đồng tin cậy giữa RP–IdP, cùng kiểm soát thay đổi cấu hình.

Một ID Token được ký hợp lệ chỉ chứng minh **IdP đã phát biểu điều đó**, không đảm bảo nội dung khẳng định phù hợp với chính sách nếu RP chưa đánh giá sự tin cậy và ngữ nghĩa.

## 14. SAML: `ForceAuthn`, `AuthnInstant` và `AuthnContext`

Với hệ thống liên kết sử dụng **SAML 2.0**, những khái niệm tương ứng:

| Thuộc tính/cơ chế | Vai trò |
| --- | --- |
| `ForceAuthn="true"` trong AuthnRequest | Yêu cầu IdP **xác thực lại** người dùng thay vì chỉ dựa vào phiên trước theo ngữ nghĩa SAML |
| `AuthnInstant` trong AuthnStatement | Thời điểm IdP khẳng định sự kiện xác thực người dùng |
| `AuthnContext` / `AuthnContextClassRef` | Ngữ cảnh hoặc lớp xác thực đã thực hiện theo profile/thoả thuận tin cậy |
| `InResponseTo` | Liên kết phản hồi với yêu cầu SAML mà SP phát |
| `NotBefore` / `NotOnOrAfter` | Các giới hạn hiệu lực của assertion theo phần tử áp dụng; **khác** độ mới của xác thực |
| `SessionIndex` và các cơ chế logout | Liên quan phiên SAML và quy trình logout khi được triển khai |

**`ForceAuthn=true` không tự động buộc IdP thực hiện FIDO2/MFA**; nó nói về yêu cầu **xác thực lại**, còn mức bảo đảm phải được xác định từ chính sách và `AuthnContext` đã được xác minh.

SP cần xác minh chữ ký, issuer, audience, recipient/destination, điều kiện thời gian, `InResponseTo` khi áp dụng và ánh xạ subject, trước khi dùng `AuthnInstant` hay `AuthnContext`.

**Không lấy thời điểm phát assertion** thay cho thời điểm xác thực người dùng. Việc tạo một SAML assertion mới từ phiên IdP cũ không mặc nhiên làm mới mức bảo đảm.

## 15. SSO làm bài toán thời hạn khó hơn thế nào?

Ba trường hợp khác nhau:

### Trường hợp A – Phiên RP hết hạn, phiên IdP vẫn còn

Người dùng quay lại ứng dụng. RP chuyển sang IdP, IdP có thể cấp assertion mới dựa vào SSO session. Đây có thể là **đăng nhập liên kết lại**, nhưng **không nhất thiết là tương tác MFA mới**.

Nếu RP chỉ cần xác thực cơ bản và chính sách cho phép, điều đó có thể đủ. Nếu RP yêu cầu step-up **vừa thực hiện**, phải xem thời gian và bảo đảm được IdP khẳng định.

### Trường hợp B – Phiên RP còn sống, IdP đã logout

RP vẫn có cookie ứng dụng còn hiệu lực. **Đăng xuất IdP không tự chấm dứt phiên RP** nếu hệ thống không hỗ trợ/cấu hình lan truyền logout hoặc thu hồi. RP phải có **giới hạn phiên và cơ chế revocation riêng**.

### Trường hợp C – Một ứng dụng đã step-up, ứng dụng khác chưa

Ứng dụng A yêu cầu xác thực bằng passkey; IdP ghi nhận người dùng đã hoàn tất. Ứng dụng B không được tự coi **mọi hành động** của mình đều được duyệt chỉ vì IdP có một sự kiện step-up.

B vẫn phải kiểm tra mức bảo đảm, độ mới, chính sách hành động, phiên và **giao dịch cụ thể** của B.

**Kết luận:** Federation giúp chia sẻ **kết quả xác thực**, không thay thế **trách nhiệm authorization và session management của từng RP**.

## 16. Refresh token và “Remember this device” không làm mới MFA

Một số cơ chế giúp trải nghiệm mượt hơn:

- **Refresh token:** xin access token mới mà không yêu cầu người dùng nhập lại yếu tố.
- **Silent SSO:** IdP tận dụng phiên hiện hữu để cấp phản hồi mà không hiển thị thử thách.
- **Remember device:** ghi nhớ một thiết bị theo chính sách và có thể bỏ qua một số bước.
- **Persistent login:** duy trì phiên giữa những lần mở trình duyệt.

Những cơ chế này không nhất thiết sai; tuy nhiên **không được đổi thời điểm xác thực thật chỉ vì token mới xuất hiện**.

### Sai lầm điển hình

```text
08:00  User thực hiện MFA
11:00  Refresh token cấp access token mới
14:00  Refresh token cấp access token mới
15:00  Ứng dụng kiểm tra "token.iat > 14:55" => coi MFA vừa thực hiện
15:01  Cho đổi email khôi phục không hỏi lại yếu tố

=> Sai: token vừa phát không chứng minh xác thực lại vừa diễn ra.
```

Kiểm tra đúng phải dựa trên **thời điểm sự kiện xác thực** và thông tin bảo đảm được tin cậy, cùng policy step-up.

**Trusted device** là thông tin về thiết bị/đánh giá rủi ro, không tự tạo yếu tố thứ hai. Một kẻ tấn công chiếm phiên trên thiết bị đã tin cậy vẫn có thể gây hại nếu thao tác nhạy cảm không yêu cầu xác thực lại đúng mức.

## 17. Step-up cần giới hạn theo mục đích và phiên

Ngay cả khi người dùng vừa hoàn tất MFA mạnh, ứng dụng phải hạn chế **điều nó cho phép**.

### Một mô hình tốt

1. Tạo yêu cầu step-up cụ thể, gắn `subject_id`, `session_ref`, `purpose` và mức bảo đảm cần thiết.
2. Phát challenge hoặc yêu cầu federation **mới**, giới hạn thời gian.
3. Verifier/IdP xác thực người dùng theo chính sách, trả kết quả có thể kiểm chứng.
4. RP đối chiếu **đúng account, đúng phiên, mức bảo đảm, thời điểm, mục đích**.
5. Ghi nhận một **step-up grant** theo phạm vi và thời hạn đã định.
6. Trước khi thực hiện thao tác, kiểm tra lại grant **còn hợp lệ** và quyền người dùng không bị thu hồi.
7. Hủy grant khi phiên logout, chính sách thay đổi, thiết bị bị nghi xâm phạm hoặc yêu cầu hết hạn.

### Tránh cờ toàn cục

Không nên lưu một biến như:

```text
user.has_recent_mfa = true
```

rồi cho mọi tab, mọi ứng dụng và mọi thao tác dùng lại không giới hạn. Thay vào đó, lưu bằng chứng có **phạm vi rõ** và chỉ mở rộng phạm vi tái sử dụng nếu policy thực sự cho phép.

**Ví dụ:** step-up để xem bảng lương không phải bằng chứng phê duyệt thay quyền quản trị. Một lần xác thực lại cho thao tác thêm passkey cũng không tự xác nhận người dùng đồng ý với giao dịch tài chính khác.

## 18. Giao dịch nhạy cảm: giới hạn thời gian chưa đủ

Giả sử người dùng xác thực bằng FIDO2 lúc 10:00, rồi duyệt một giao dịch lúc 10:02. Về **độ mới**, MFA có thể đủ. Nhưng nếu số tiền hoặc người nhận đã thay đổi, bằng chứng đó **không chứng minh đã chấp thuận đúng giao dịch mới**.

Để bảo vệ các thao tác đòi đồng ý với nội dung:

- Gắn yêu cầu xác thực/approval với **transaction ID, version và dữ liệu quan trọng**.
- Hiển thị cho người dùng những trường phải kiểm tra: người nhận, số tiền, đồng tiền, quyền được cấp, hậu quả.
- Nếu dữ liệu giao dịch thay đổi, **vô hiệu hóa phê duyệt cũ** và cần xác nhận lại.
- Kiểm tra authorization và trạng thái giao dịch **ngay trước khi thực thi**.
- Bảo đảm giao dịch chỉ được thực hiện một lần dù client gửi lại sau timeout.

**WebAuthn xác thực một challenge cho RP**, không tự chứng minh người dùng đã nhìn thấy và ký duyệt mọi nội dung giao dịch trong giao diện. Khi cần bảo đảm đồng ý với chi tiết giao dịch, phải có **cơ chế transaction authorization** đáng tin riêng.

## 19. Chống lỗi thời gian và xử lý cạnh tranh

Một hệ thống có nhiều máy chủ cần nhất quán về **đồng hồ và trạng thái xác thực**.

### Các lỗi thường gặp

- Hai service dùng múi giờ hoặc clock lệch khiến cùng bằng chứng lúc được chấp nhận, lúc bị từ chối.
- Bằng chứng hết hạn trong khoảng từ kiểm tra đến thực thi (**TOCTOU**).
- Hai request đồng thời tiêu thụ một grant chỉ được dùng một lần.
- Trạng thái xác thực lại được cập nhật ở IdP nhưng RP nhận trễ rồi dùng sai ngữ cảnh.
- Revoke phiên hoặc authenticator xảy ra **ngay khi** ứng dụng đang chuẩn bị thực thi.
- Client tự gửi `authenticated_at` hoặc `step_up_valid_until` và server tin nguyên.

### Kiểm soát cần có

1. Sử dụng **thời gian server** từ nguồn được quản lý, đồng bộ giờ và xác định quy tắc xử lý lệch.
2. Lưu timestamp ở dạng nhất quán, ví dụ UTC, dùng múi giờ hiển thị chỉ ở giao diện.
3. Phân biệt **thời gian phát token** với **thời gian hoàn tất yếu tố xác thực**.
4. Nếu bằng chứng chỉ dùng một lần, chuyển trạng thái **pending → consumed** một cách nguyên tử.
5. Với giao dịch nhạy cảm, kiểm tra lại **độ mới, trạng thái phiên và dữ liệu giao dịch** ngay tại cổng thực thi.
6. Ghi lại sự kiện thu hồi hoặc thay đổi chính sách, hủy grant pending có liên quan.
7. Không kéo dài `valid_until` chỉ vì người dùng refresh trang hoặc token được quay vòng.

**Một lần reauthentication được xử lý hợp lệ không được tự động kéo dài mãi chỉ vì các dịch vụ khác tiếp tục cấp token mới.**

## 20. Bảo vệ chống chiếm phiên và thay đổi trạng thái tài khoản

Step-up giúp giảm rủi ro lạm dụng một phiên cũ, nhưng **không chữa toàn bộ vấn đề chiếm phiên**.

Những kiểm soát bổ sung:

- Session cookie/token được bảo vệ khi truyền và khi lưu; cookie flags phù hợp như `Secure`, `HttpOnly` và `SameSite`.
- Chống XSS, CSRF, session fixation và kiểm tra phân quyền tại từng hành động.
- Cơ chế **logout all devices**, thu hồi refresh token và session khi nghi ngờ chiếm tài khoản.
- Khi thêm/xóa yếu tố, đổi email/số khôi phục, reset MFA hoặc khóa tài khoản, đánh giá việc **vô hiệu hóa những session/grant cũ**.
- Có cảnh báo khi phát sinh xác thực lại, thêm authenticator hoặc thay đổi recovery trái phép.
- Phát hiện hoạt động bất thường nhưng không phụ thuộc duy nhất vào vị trí IP hay user agent.

Nếu thiết bị đang bị mã độc điều khiển, kẻ tấn công có thể lạm dụng **phiên hợp lệ hoặc hành động người dùng vừa cho phép**. Trong các hệ thống rủi ro cao, cần kết hợp bảo vệ endpoint, xác nhận giao dịch, hạn chế quyền và giám sát.

## 21. Khôi phục tài khoản không được là đường vòng của step-up

**Tình huống:** màn hình thêm passkey yêu cầu MFA vừa thực hiện, nhưng màn hình “Không còn thiết bị?” cho phép reset bằng email rồi thêm khóa mới.

Đây là điểm yếu ở **quy trình recovery**, không phải bằng chứng rằng quy tắc step-up tại màn hình chính đã được thực thi đầy đủ.

Nguyên tắc:

- Đường recovery phải được thiết kế theo **mức rủi ro của quyền sẽ được khôi phục**.
- Nhân viên hỗ trợ có quyền reset MFA cần xác minh đúng người, tuân thủ phân quyền và ghi log/phê duyệt theo chính sách.
- Sau recovery, đánh giá hủy phiên/token hiện có, thay đổi yếu tố đáng ngờ và thông báo qua kênh tin cậy.
- Không tự hạ yêu cầu xác thực tăng cường xuống chỉ mật khẩu hoặc email **mà không có một quyết định bảo mật riêng, hợp lệ**.
- Có phương án dự phòng và hỗ trợ tiếp cận cho người không dùng được sinh trắc hoặc mất thiết bị.

**Bảo vệ step-up phải nhất quán trên mọi đường thay đổi cùng một tài sản**, bao gồm ứng dụng web, mobile, API, giao diện quản trị và help desk.

## 22. Tình huống A: nhân viên thay phương tiện MFA

Một nhân viên đăng nhập ứng dụng lúc 08:15 bằng mật khẩu và TOTP; đến 15:20 muốn thêm passkey mới. Ứng dụng yêu cầu **phishing-resistant step-up** để thêm phương tiện.

### Luồng đúng

1. Ứng dụng kiểm tra session còn hiệu lực.
2. Xác định yêu cầu `ADD_AUTHENTICATOR` cần **mức bảo đảm mạnh hơn và xác thực gần đây**.
3. Không lấy cờ “đã dùng TOTP sáng nay” làm đủ.
4. Nếu dùng IdP, gửi yêu cầu mới đòi phương thức và độ mới phù hợp.
5. Kiểm tra phản hồi về **đúng subject, auth_time, ngữ cảnh/mức bảo đảm, request/phiên**.
6. Thực hiện **WebAuthn registration challenge riêng** cho passkey mới, xác minh đúng RP và liên kết tài khoản.
7. Ghi sự kiện, gửi thông báo qua kênh trước thay đổi và cập nhật danh sách phương tiện.

### Các kết luận sai cần tránh

- “Phiên ứng dụng chưa hết hạn nên được thêm passkey.”
- “IdP vừa phát token lúc 15:20 nên MFA vừa được thực hiện.”
- “Đã có TOTP trước đó nên luôn đáp ứng yêu cầu chống phishing.”
- “Vừa step-up xong nên bỏ qua kiểm tra đăng ký credential.”

**Step-up chứng minh quyền yêu cầu; enrollment chứng minh phương tiện mới được gắn đúng.** Hai bước cần ràng buộc và kiểm tra riêng.

## 23. Tình huống B: ứng dụng liên kết và phiên SSO cũ

Một cổng quản trị dùng OIDC. Người dùng đã đăng nhập IdP từ buổi sáng và vẫn có phiên SSO. Đến chiều, cổng cần xác thực lại trong khoảng thời gian được chính sách cho phép trước khi cấp quyền mới.

**Luồng cần kiểm tra:**

- RP biết thời điểm xác thực mạnh gần nhất có còn đủ mới không?
- Nếu chưa đủ, RP yêu cầu IdP thực hiện xác thực lại, ví dụ dùng `max_age` và yêu cầu mức xác thực phù hợp.
- IdP có thực sự thực hiện phương thức cần thiết hay chỉ tận dụng SSO session?
- ID Token có `auth_time` và thông tin bảo đảm đủ tin cậy không?
- RP xác minh token và **không dùng `iat` thay `auth_time`**?
- Quyền cấp mới có được kiểm tra riêng và đã có phê duyệt nếu chính sách yêu cầu không?

### Kết quả cần đạt

Khi IdP chỉ trả một assertion từ phiên cũ **không đáp ứng độ mới hoặc mức bảo đảm**, cổng quản trị phải **yêu cầu xác thực lại đúng cách hoặc từ chối thao tác**, không âm thầm tiếp tục.

## 24. Bảng lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng khắc phục |
| --- | --- | --- |
| Lấy access token `iat` làm thời điểm MFA | Token mới khiến bằng chứng cũ trông còn mới | Dùng sự kiện xác thực/`auth_time` được tin cậy |
| Một cờ `mfa_ok` chung cho tài khoản | Dùng sai phiên và mục đích | Ràng buộc account, session, purpose, assurance và thời hạn |
| Chỉ gửi `prompt=login` rồi mặc định đạt MFA | Có thể chỉ xác thực lại mật khẩu | Kiểm tra mức/phương thức IdP thực sự xác nhận |
| Nhìn `amr=webauthn` rồi coi đủ UV | Không biết UV có được enforce hay không | Hợp đồng IdP/RP về assurance và kiểm tra tương ứng |
| Không kiểm tra `auth_time` | RP có thể chấp nhận SSO cũ | Yêu cầu/kiểm tra freshness đúng chính sách |
| Mỗi service dùng timeout khác nhau không chủ đích | Hành vi truy cập thiếu nhất quán | Chính sách chung và test tại từng RP |
| Polling nền làm phiên sống mãi | Idle timeout mất ý nghĩa | Phân biệt user activity với request nền |
| Reauthentication chỉ hiển thị hộp thoại | Không có chứng cứ xác thực mới | Nghi thức có bằng chứng được verifier kiểm tra |
| Cho dùng grant step-up sau logout/revoke | Lạm dụng kết quả cũ | Hủy grant theo phiên/trạng thái tài khoản |
| Giao dịch đổi nội dung nhưng giữ phê duyệt | Duyệt sai đối tượng/số tiền | Transaction binding và kiểm tra trước thực thi |
| Dùng SAML assertion vừa phát như MFA vừa xảy ra | Nhầm `IssueInstant` với `AuthnInstant` | Kiểm tra ngữ cảnh và thời gian xác thực |
| Logout IdP nhưng RP không thu hồi phiên | Truy cập còn hoạt động | Chính sách logout/revocation rõ giữa các hệ thống |
| Recovery được bỏ qua step-up | Chiếm account qua đường vòng | Kiểm soát recovery và help desk tương xứng |
| Bắt MFA ở mọi thao tác nhỏ | Tăng mệt mỏi, người dùng né tránh | Phân tầng rủi ro, thời gian đủ mới, usability |

## 25. Kiểm thử chấp nhận: thời hạn, mức bảo đảm và federation

Thực hiện trong **môi trường/tài khoản được ủy quyền**, không kiểm thử trái phép trên tài khoản khác.

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Session còn hiệu lực, bằng chứng step-up đúng mức và trong ngưỡng | Cho phép **nếu có quyền** |
| Session còn hiệu lực, MFA vượt ngưỡng cho thao tác nhạy cảm | Yêu cầu step-up mới |
| Session tuyệt đối đã hết hạn, MFA có vẻ còn mới | Áp dụng chính sách phiên; không bỏ qua timeout |
| Refresh token cấp access token mới | Không tự làm mới `authenticated_at` |
| Silent SSO cấp ID Token mới nhưng `auth_time` cũ | Không chấp nhận như reauthentication vừa xảy ra |
| OIDC yêu cầu `max_age`, phản hồi thiếu `auth_time` | Từ chối hoặc xử lý lỗi theo chuẩn/chính sách |
| IdP xác thực lại bằng mật khẩu khi cần FIDO2 UV | Không chấp nhận đạt mức cao |
| RP gửi `prompt=login` nhưng chỉ nhìn `iat` | Bị phát hiện là kiểm tra thiếu, không cấp quyền |
| SAML `ForceAuthn` trả xác thực cũ hoặc `AuthnContext` không đạt | Từ chối thao tác cần mức bảo đảm |
| Phản hồi federation sai issuer/audience/signature | Từ chối |
| Step-up của account A được gắn sang account B | Từ chối |
| Step-up của phiên/tab A dùng cho phiên/tab B khi policy không cho | Từ chối |
| Step-up xem dữ liệu dùng để xóa passkey | Từ chối nếu purpose không phù hợp |
| Step-up challenge đã dùng hoặc hết hạn | Từ chối |
| Credential bị revoke giữa khi bắt đầu và hoàn tất step-up | Từ chối |
| Request đến đúng sát ranh giới hạn | Hành vi đúng quy tắc biên đã định |
| Client tự sửa `authenticated_at` | Không ảnh hưởng quyết định phía server |
| Hai request đồng thời tiêu thụ grant dùng một lần | Không cùng thành công |
| Giao dịch thay người nhận/số tiền sau xác thực | Hủy phê duyệt, yêu cầu mới |
| Logout IdP nhưng RP còn cookie | Áp dụng chính sách RP, kiểm tra khả năng lan truyền logout |
| Reset MFA/recovery qua giao diện khác | Không bypass yêu cầu bảo vệ tương ứng |
| Người dùng hủy hoặc không có phương thức đạt yêu cầu | Không tự hạ bảo đảm; có đường hỗ trợ an toàn |
| Bằng chứng đã bị thu hồi, nhưng trình duyệt vẫn hiện UI “đã xác thực” | Server từ chối thao tác |
| Nhiều RP dùng chung IdP nhưng mức bảo đảm khác nhau | Mỗi RP enforce đúng chính sách riêng |

**Kiểm tra cả thời điểm bắt đầu và thời điểm thực thi**. Một lần step-up hợp lệ lúc người dùng mở form không tự hợp lệ sau nhiều giờ khi họ mới gửi thao tác.

## 26. Bài tập tình huống có đáp án

### Bài 1 – Token mới, MFA cũ

Lúc 09:00 người dùng đăng nhập bằng MFA; lúc 16:00 token truy cập được làm mới. Ứng dụng kiểm tra `iat` trong vòng 5 phút và cho đổi email khôi phục.

**Đáp án:** Sai. `iat` chỉ cho biết thời điểm phát token. Cần dựa vào **sự kiện xác thực thực** và mức bảo đảm, yêu cầu reauthentication/step-up theo chính sách.

### Bài 2 – Còn phiên nhưng mất độ mới

Session có thời hạn tổng thể theo chính sách và vẫn hợp lệ. Lần WebAuthn UV gần nhất đã vượt quá giới hạn dành cho việc cấp quyền quản trị.

**Đáp án:** Giữ phiên cho những hành động cơ sở được phép nhưng **không cấp quyền quản trị** trước khi người dùng xác thực lại đúng mức.

### Bài 3 – OIDC SSO quay về không hỏi mật khẩu

Ứng dụng yêu cầu `prompt=login`, IdP quay về với token có `acr` không đạt mức yêu cầu và `auth_time` cũ.

**Đáp án:** Không chấp nhận step-up. Ứng dụng phải kiểm tra **assurance + freshness** thực tế, không chỉ việc đã chuyển hướng qua IdP.

### Bài 4 – Hai tab với mục đích khác nhau

Tab A step-up để xem dữ liệu nhân sự; tab B cùng tài khoản xóa khóa FIDO ngay sau đó.

**Đáp án:** Không nên dùng cờ MFA toàn cục. Phải kiểm tra **phiên/yêu cầu/mục đích và thời hạn grant**, cùng chính sách riêng cho việc xóa authenticator.

### Bài 5 – SAML và thời gian

IdP phát SAML assertion lúc 15:00 từ phiên xác thực lúc 08:00.

**Đáp án:** `IssueInstant` (thời điểm assertion) khác **`AuthnInstant`** (thời điểm xác thực do IdP khẳng định). Nếu hành động yêu cầu xác thực gần đây, SP cần kiểm tra đúng thời gian/ngữ cảnh hoặc yêu cầu xác thực lại theo SAML.

### Bài 6 – Đã MFA nhưng không đủ quyền

Người dùng vừa dùng passkey có UV nhưng không có quyền xuất dữ liệu tài chính.

**Đáp án:** Từ chối. **MFA chỉ xác thực**, không cấp quyền theo nghiệp vụ. Authorization phải được kiểm tra riêng.

### Bài 7 – Tài khoản bị chiếm qua recovery

Màn hình thêm passkey yêu cầu reauthentication mạnh, nhưng help desk có thể reset yếu tố chỉ bằng ngày sinh.

**Đáp án:** Phải sửa quy trình **khôi phục/reset**, vì đó là đường vòng làm suy yếu step-up. Cần xác minh độc lập, phân quyền, audit và thông báo thay đổi.

## 27. Checklist thiết kế và vận hành

- [ ] Đã phân biệt **session lifetime, idle timeout, token lifetime, authentication age và step-up freshness**.
- [ ] Mỗi hành động nhạy cảm có **mức bảo đảm yêu cầu và giới hạn độ mới**.
- [ ] Các thời hạn minh họa không bị nhầm thành ngưỡng quy phạm; đã đối chiếu tiêu chuẩn áp dụng.
- [ ] Mốc thời gian được lấy từ **sự kiện xác thực đáng tin**, không dùng token `iat` để giả làm MFA mới.
- [ ] Reauthentication thực sự yêu cầu một nghi thức xác thực khi chính sách đòi, không chỉ mở lại trang.
- [ ] Step-up kiểm tra **phương thức/mức bảo đảm**, không chỉ “người dùng đã nhập lại gì đó”.
- [ ] Bằng chứng được gắn với **subject, session, purpose, assurance, timestamp và trạng thái**.
- [ ] Khi cần, thử thách mới được ràng buộc với **request/giao dịch cụ thể** và chống replay.
- [ ] RP xác minh **issuer, audience, chữ ký, thời hạn và request correlation** của assertion/token.
- [ ] Với OIDC, dùng `max_age`/`auth_time` đúng ngữ nghĩa và kiểm tra `acr`/`amr` theo hợp đồng IdP.
- [ ] Với SAML, kiểm tra `ForceAuthn`, `AuthnInstant` và `AuthnContext` đúng yêu cầu.
- [ ] Không coi `prompt=login`, `ForceAuthn` hay việc gửi yêu cầu là **bằng chứng** rằng mức MFA đã được đáp ứng.
- [ ] Phiên IdP và RP có **chính sách timeout/logout/revocation riêng và phối hợp rõ**.
- [ ] Refresh token, remember device, silent SSO không tự làm mới bằng chứng xác thực người dùng.
- [ ] Khi session/authenticator bị revoke, grant step-up liên quan bị hủy theo chính sách.
- [ ] Chỉ hoạt động của người dùng được tính là hoạt động duy trì phiên nếu policy yêu cầu như vậy.
- [ ] Các thao tác nhạy cảm được kiểm tra **độ mới và quyền tại server**, không dựa vào UI.
- [ ] Giao dịch thay đổi nội dung làm mất hiệu lực phê duyệt, có kiểm tra ngay trước thực thi.
- [ ] Các cập nhật grant và chống dùng lại có tính **nguyên tử** trong hệ thống nhiều node.
- [ ] Có kiểm soát đường recovery/help desk để không bỏ qua step-up.
- [ ] Có phương thức dự phòng hợp lệ, hạn chế MFA fatigue và hỗ trợ khả năng tiếp cận.
- [ ] Log ghi sự kiện xác thực/step-up nhưng **không tiết lộ OTP, khóa riêng, token phiên**.
- [ ] Đã kiểm thử các ca **token mới/MFA cũ, sai AAL, cross-session, cross-purpose, timeout, revoke, federation và TOCTOU**.

## Ghi nhớ

- **Phiên còn hiệu lực không đồng nghĩa MFA còn đủ mới** cho mọi thao tác.
- **Reauthentication** tạo/kiểm tra lại bằng chứng; **step-up** đòi mức bảo đảm phù hợp hơn; **authorization** quyết định được làm gì.
- **Thời hạn token không phải thời hạn xác thực.** Token vừa phát từ refresh token có thể dựa trên MFA cũ.
- **Mỗi hành động nhạy cảm cần chính sách độ mới, mức bảo đảm, phiên và mục đích**, không dùng cờ MFA toàn cục.
- Trong OIDC, **`auth_time` khác `iat`**; `max_age` giúp yêu cầu độ mới, nhưng RP còn phải xác minh ngữ cảnh và mức MFA.
- Trong SAML, **`AuthnInstant` khác thời điểm phát assertion**; `ForceAuthn` yêu cầu xác thực lại nhưng không tự buộc phương thức MFA cụ thể.
- **IdP và RP có phiên riêng**, và đăng xuất/thu hồi không tự lan truyền nếu hệ thống không hỗ trợ.
- **Bảo vệ giao dịch và vòng đời MFA** còn cần kiểm tra quyền, nội dung giao dịch, recovery và session, không chỉ một lần step-up.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): mức bảo đảm, xác thực lại, quản lý phiên và vòng đời authenticator.
- [NIST SP 800-63B-4 – Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session, reauthentication và các giới hạn theo mức bảo đảm.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `max_age`, `auth_time`, `prompt`, `acr`, `amr`, xác minh ID Token.
- [OASIS – SAML 2.0 Standard](https://www.oasis-open.org/standard/saml/): AuthnRequest, `ForceAuthn`, `AuthnInstant`, `AuthnContext`, khẳng định liên kết.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): khi nào xác thực lại, cơ chế xác thực mạnh và bảo vệ đăng nhập.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): idle/absolute timeout, session fixation, logout và token.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, thay phương tiện, khôi phục và điều kiện bảo đảm.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): phê duyệt giao dịch theo nội dung và chống thay đổi sau xác thực.

**Lưu ý phạm vi:** Các bảng chính sách, mốc thời gian và cấu trúc bản ghi trong bài là ví dụ học thuật, không phải tuyên bố tuân thủ cho một dịch vụ cụ thể. Khi áp dụng, hãy đối chiếu phiên bản tiêu chuẩn có hiệu lực, yêu cầu pháp lý, năng lực IdP/RP và kết quả kiểm thử trong phạm vi được ủy quyền.
