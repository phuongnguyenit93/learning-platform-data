# Xác thực tăng cường, thời gian hiệu lực và ghi nhớ thiết bị

Người dùng hoàn thành MFA lúc 08:00 để đăng nhập. Đến 14:00, họ vẫn đang sử dụng một phiên hợp lệ và muốn đổi khóa khôi phục. Dịch vụ có nên cho phép ngay vì “đã MFA”, hay yêu cầu xác thực lại? Nếu trình duyệt được đánh dấu **“Ghi nhớ thiết bị này”**, hệ thống có thể bỏ qua mọi yêu cầu MFA về sau không? Và nếu đăng nhập được thực hiện ở một nhà cung cấp danh tính (IdP), ứng dụng nhận xác thực biết lần MFA gần nhất xảy ra khi nào?

Các câu hỏi này thuộc **quản lý mức và độ mới của xác thực trong suốt vòng đời phiên**. Một phiên còn hoạt động không đồng nghĩa bằng chứng MFA của nó đủ mới cho mọi hành động. Một thiết bị được nhận diện cũng không mặc nhiên chứng minh người hiện tại là chủ tài khoản.

Bài thuộc chương **Phiên xác thực và liên kết định danh** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, có mục tiêu hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Nội dung tập trung vào **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình, framework hay nhà cung cấp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phiên còn hiệu lực**, **xác thực gần đây**, **xác thực tăng cường (step-up)** và **thiết bị được ghi nhớ**.
2. Thiết kế chính sách xác thực lại theo **mức bảo đảm, thời điểm xác thực, loại hành động và tín hiệu rủi ro**.
3. Giải thích và áp dụng đúng **idle timeout, absolute timeout, access-token lifetime, thời hạn MFA freshness và thời hạn ghi nhớ thiết bị**.
4. Xác định trách nhiệm của **IdP** và **ứng dụng nhận xác thực (RP)** khi đăng nhập liên kết qua OIDC/SSO.
5. Nhận diện rủi ro khi ghi nhớ trình duyệt hoặc tin thiết bị đã từng được dùng.
6. Xây dựng kiểm tra phía tin cậy, thu hồi, kiểm thử và quy trình ứng cứu cho những chính sách này.

## 1. Bốn trạng thái khác nhau phải được quản lý riêng

| Trạng thái | Câu hỏi mà nó trả lời | Không tự bảo đảm |
| --- | --- | --- |
| **Phiên đăng nhập còn hiệu lực** | Ứng dụng có đang chấp nhận bằng chứng phiên đã cấp không? | MFA vẫn đủ mới hoặc đủ mạnh cho hành động hiện tại |
| **Độ mới xác thực (*authentication freshness*)** | Lần xác thực đạt mức yêu cầu gần đây đến đâu? | Người dùng được phân quyền hành động hoặc thiết bị không bị chiếm |
| **Mức bảo đảm của lần xác thực** | Có phương thức/yếu tố nào thực sự được xác minh, theo chính sách nào? | Bằng chứng có thể dùng cho tất cả hành động và tài nguyên |
| **Thiết bị/trình duyệt được ghi nhớ** | Dịch vụ đã ghi nhận một client từng được tin cậy theo quy tắc nào đó chưa? | Đây chắc chắn là chủ tài khoản hoặc một trình xác thực sở hữu độc lập |

Ví dụ: một browser giữ session cookie hợp lệ trong 8 giờ, trong khi hành động thay MFA yêu cầu **một lần xác thực lại đủ mạnh xảy ra gần đây**. Sau 6 giờ, người dùng vẫn có thể xem dashboard nhưng chưa được đổi yếu tố bảo mật.

**Đừng biểu diễn mọi trạng thái bằng một cờ `mfa_passed=true` không có thời gian, phương thức, phạm vi và nguồn tin cậy.** Cờ ấy không trả lời được lần xác thực nào đã xảy ra, được áp dụng cho hành động nào và khi nào cần kiểm tra lại.

### Thuật ngữ

- **Reauthentication:** kiểm tra lại bằng chứng xác thực khi phiên đã tồn tại, chẳng hạn yêu cầu dùng lại passkey.
- **Step-up authentication:** nâng mức bảo đảm của phiên hoặc của quyết định truy cập khi hành động hiện tại đòi hỏi mạnh hơn mức đang có.
- **Fresh authentication:** xác thực đủ gần về thời gian theo chính sách, không nhất thiết thay đổi loại yếu tố.
- **Remembered device/browser:** trạng thái ghi nhận client để điều chỉnh trải nghiệm hoặc rủi ro; không đồng nghĩa một credential FIDO2 mới.

Step-up và reauthentication có thể xảy ra cùng lúc, nhưng **không phải từ đồng nghĩa**. Ví dụ đăng nhập bằng một yếu tố rồi dùng khóa bảo mật là *step-up*; đã đăng nhập bằng khóa bảo mật nhưng cần dùng lại khóa để đổi yếu tố sau nhiều giờ là *reauthentication* để đạt yêu cầu độ mới.

## 2. Vì sao MFA tại lúc đăng nhập không đủ cho mọi thao tác?

Trong ứng dụng thông thường:

1. Người dùng xác thực thành công, có thể bằng nhiều yếu tố.
2. Ứng dụng cấp một session cookie/token.
3. Những yêu cầu tiếp theo dùng phiên đã cấp, không thực hiện lại MFA ở từng trang.
4. Khi quyền hoặc rủi ro thay đổi, dịch vụ có thể yêu cầu xác thực bổ sung.

```mermaid
flowchart TD
    A["Người dùng mở ứng dụng"] --> B["Đăng nhập và MFA theo chính sách"]
    B --> C["Tạo phiên ứng dụng, ghi mức và thời điểm xác thực"]
    C --> D["Yêu cầu thao tác"]
    D --> E{"Phiên còn hiệu lực và đủ quyền?"}
    E -->|Không| F["Từ chối / yêu cầu đăng nhập"]
    E -->|Có| G{"Mức + độ mới có đủ cho hành động?"}
    G -->|Có| H["Cho phép sau kiểm tra authorization"]
    G -->|Không| I["Step-up hoặc reauthentication"]
    I --> J{"Bằng chứng mới đạt chính sách?"}
    J -->|Không| K["Từ chối, giữ quyền ở mức cũ nếu phù hợp"]
    J -->|Có| L["Cập nhật ngữ cảnh xác thực có bảo vệ"]
    L --> G
```

Ví dụ hành động thường cần xem xét xác thực lại:

- Đổi mật khẩu, email khôi phục, passkey hoặc phương thức MFA.
- Tạo token/API key có đặc quyền, đổi nhóm quyền hoặc nâng quyền quản trị.
- Xuất dữ liệu nhạy cảm, thay người thụ hưởng hoặc thực hiện giao dịch rủi ro cao.
- Tắt cảnh báo bảo mật, thay thiết lập tài khoản hoặc đóng phiên khác.

**Xác thực lại không thay thế phân quyền.** Một người chứng minh rất mạnh rằng họ là chủ tài khoản vẫn không được thực hiện hành động mà tài khoản ấy không có quyền.

## 3. Thiết kế chính sách step-up theo hành động

Một chính sách thực tế nên xác định ít nhất bốn yếu tố của quyết định:

| Thành phần | Ví dụ câu hỏi |
| --- | --- |
| **Tài nguyên/hành động** | Đang xem hồ sơ hay tạo tài khoản quản trị? |
| **Mức bảo đảm** | Chỉ cần MFA thông thường hay phải chống phishing? |
| **Độ mới** | Lần xác thực đạt mức này cách đây bao lâu? |
| **Ngữ cảnh rủi ro** | Thiết bị lạ, phiên đáng ngờ, thay quyền gần đây hoặc yêu cầu khôi phục? |

Chính sách có thể là:

| Hành động | Yêu cầu minh họa | Khi không đạt |
| --- | --- | --- |
| Xem trang thông thường | Phiên còn hiệu lực, quyền phù hợp | Yêu cầu đăng nhập nếu phiên hết hiệu lực |
| Xem dữ liệu nhạy cảm | Phiên đủ mức, xác thực không quá cũ | Yêu cầu xác thực lại |
| Thêm/gỡ MFA | Xác thực đủ mới và đủ mạnh; kiểm tra quyền thay đổi yếu tố | Step-up rồi kiểm tra lại đối tượng thay đổi |
| Tạo API key đặc quyền | Phương thức chống phishing và quyền quản trị phù hợp | Từ chối nếu không có phương thức đáp ứng |
| Phê duyệt chuyển tiền | Xác thực mới, kiểm tra giao dịch và có thể xác nhận đúng thông số | Không dùng lại phê duyệt cho giao dịch khác |

Bảng là **mẫu tư duy**, không phải tiêu chuẩn áp dụng giống nhau cho mọi ứng dụng. Với hệ thống được quản lý bởi quy định hoặc yêu cầu ngành, ngưỡng và phương thức phải đối chiếu tiêu chuẩn đang có hiệu lực.

### Độ mới phải gắn với mức xác thực

Một người hoàn thành TOTP gần đây không mặc nhiên đáp ứng yêu cầu **phishing-resistant**. Một passkey được dùng nhiều giờ trước có thể đủ về phương thức nhưng không đủ mới cho thao tác hiện tại.

Nên đánh giá theo ý tưởng:

```text
Phiên còn hiệu lực?
    Có quyền thực hiện hành động?
        Mức xác thực đã đạt yêu cầu?
            Lần xác thực đạt mức đó còn đủ mới?
                Các điều kiện rủi ro đang cho phép?
                    -> Chấp nhận
                Ngược lại -> Kiểm tra bổ sung/từ chối
            Ngược lại -> Xác thực lại đủ mức
        Ngược lại -> Step-up bằng phương thức đạt yêu cầu
```

Đừng đánh dấu một phiên “đã đạt MFA mạnh” chỉ vì có một phản hồi OTP mới nếu lần xác thực mới không thực sự đáp ứng thuộc tính mà hành động đòi hỏi.

## 4. Nhiều loại thời gian hiệu lực khác nhau

Một ứng dụng có thể có **nhiều đồng hồ bảo mật**, mỗi đồng hồ trả lời câu hỏi riêng.

| Thời gian | Bắt đầu từ đâu? | Khi hết hạn thì sao? |
| --- | --- | --- |
| **Idle timeout** | Lần hoạt động được máy chủ chấp nhận theo chính sách | Phiên kết thúc sau khi không hoạt động đủ lâu |
| **Absolute session timeout** | Thời điểm tạo/thiết lập phiên hoặc mốc chính sách xác định | Phiên không được kéo dài vô hạn chỉ vì liên tục có request |
| **Authentication freshness window** | Thời điểm xác thực thành công ở **mức cần thiết** | Thao tác nhạy cảm cần xác thực lại, dù phiên vẫn còn |
| **Step-up challenge expiry** | Thời điểm phát thử thách cụ thể | Thử thách cũ không được dùng để hoàn tất step-up |
| **Access-token lifetime** | Thời điểm token được phát | Token hết hạn phải bị từ chối; có thể có luồng cấp token mới |
| **Refresh-token/session lifetime** | Trạng thái phiên hoặc token family liên quan | Không được xin tiếp quyền khi token/phiên đã bị thu hồi/hết hạn |
| **Remembered-device lifetime** | Thời điểm xác lập trạng thái ghi nhớ | Không còn được miễn/giảm challenge theo chính sách |

**Một cookie còn trong trình duyệt không đồng nghĩa phiên còn hiệu lực ở máy chủ.** Tương tự, access token còn hiệu lực không đồng nghĩa người dùng đã MFA đủ mới. Nếu refresh token được dùng để cấp access token mới, thời điểm cấp access token **không phải** thời điểm người dùng vừa xác thực lại.

### Ví dụ dòng thời gian

```text
08:00  Đăng nhập và hoàn thành MFA
09:30  Xem dashboard
13:00  Phiên vẫn hoạt động theo chính sách
13:01  Yêu cầu thay recovery method
13:01  Kiểm tra freshness cho thay recovery -> không đủ mới
13:02  Yêu cầu xác thực lại bằng phương thức đạt mức cần thiết
13:03  Xác thực lại thành công, cập nhật thời điểm đạt mức
13:04  Thực hiện đúng thay đổi được duyệt
```

Đây là **ví dụ tương quan thời gian**, không đặt một ngưỡng bắt buộc. Tổ chức phải quyết định thời hạn theo mức rủi ro, khả năng sử dụng và tiêu chuẩn áp dụng. Một lần **nhấn “Tiếp tục” hoặc tải lại trang không được làm mới `auth_time`** nếu không có xác thực thực sự.

### Idle timeout khác absolute timeout

Với idle timeout, hoạt động hợp lệ có thể cập nhật mốc hoạt động cuối. Với absolute timeout, phiên có giới hạn tổng thời gian dù người dùng liên tục sử dụng. Hai cơ chế này bổ sung nhau:

- Chỉ có **idle timeout** có thể để phiên hoạt động rất lâu nếu liên tục phát request.
- Chỉ có **absolute timeout** có thể giữ phiên bỏ quên trên máy dùng chung trong thời gian dài cho tới hạn tuyệt đối.
- Một session cookie chỉ tồn tại trong browser session không thay thế kiểm tra timeout từ bên xác minh.

**Tránh để polling tự động hoặc request nền kéo dài phiên vô hạn ngoài ý định.** Định nghĩa rõ hoạt động nào được coi là tương tác hợp lệ cho chính sách idle.

## 5. Vòng đời phiên khi xác thực lại

Sau khi step-up thành công, ứng dụng cần quyết định **kết quả áp dụng ở đâu**:

1. Chỉ cho phép **một hành động cụ thể** rồi tiêu thụ kết quả.
2. Nâng mức tin cậy của **phiên hiện tại** trong khoảng thời gian xác định.
3. Tạo **phiên mới** hoặc xoay định danh phiên khi thay đổi trạng thái xác thực/quyền.

| Cách áp dụng | Phù hợp | Kiểm soát quan trọng |
| --- | --- | --- |
| One-action approval | Gỡ MFA, thay thông tin khôi phục, thao tác rất nhạy cảm | Gắn hành động, đối tượng, phiên; tiêu thụ một lần |
| Freshness window | Một chuỗi hành động cùng mức rủi ro | Mức xác thực, thời điểm, phạm vi quyền và giới hạn thời gian |
| Session elevation | Khu vực quản trị riêng | Chống session fixation, hạn thời gian nâng quyền, audit và hạ quyền |

Nếu chỉ lưu `step_up_ok=true` không có account, session, action hoặc thời điểm, một phản hồi đúng có thể được áp sang **yêu cầu khác**. Xác thực tăng cường phải được ràng buộc với đúng ngữ cảnh ban đầu.

### Các kiểm tra phía đáng tin

- Phiên gốc thuộc đúng account và chưa bị thu hồi.
- Challenge step-up thuộc đúng phiên, mục đích, đối tượng và thời hạn.
- Authenticator được dùng đã đăng ký cho account, còn hiệu lực và đáp ứng phương thức yêu cầu.
- Bằng chứng hợp lệ và **được tiêu thụ một lần** khi chính sách/giao thức đòi hỏi.
- Thời điểm xác thực được ghi nhận từ thành phần đáng tin; không lấy từ client.
- Quyền thực hiện hành động được kiểm tra **lại sau khi step-up**, bởi quyền có thể thay đổi trong lúc chờ.
- Token/session được cấp hoặc nâng cấp theo chính sách; không tự tin kết quả đã truyền tới mọi ứng dụng liên kết.

## 6. Thiết bị được ghi nhớ là gì?

Khi người dùng chọn **“Ghi nhớ thiết bị này”**, dịch vụ có thể lưu một dấu hiệu để nhận ra trình duyệt/client đã từng hoàn thành quy trình đăng nhập đáng tin trong một khoảng thời gian. Nếu chính sách cho phép, lần đăng nhập sau có thể ít bị yêu cầu MFA hơn.

**Điều này thường là quyết định giảm yêu cầu thử thách dựa trên trạng thái tin cậy của client, không mặc nhiên là một yếu tố sở hữu độc lập.** Một cookie nhớ browser không tự có đặc tính của khóa bảo mật FIDO2.

### Phân biệt các cách gọi dễ nhầm

| Khái niệm | Thực chất | Không được suy ra |
| --- | --- | --- |
| **Remember this browser/device** | Dấu hiệu tin cậy được lưu/kiểm tra có thời hạn | Đã xác minh lại chủ tài khoản ở thời điểm hiện tại |
| **Managed/compliant device** | Thiết bị đáp ứng chính sách quản lý tổ chức | Mọi yếu tố MFA đã được thực hiện |
| **Registered authenticator** | Trình xác thực có credential ràng buộc với tài khoản | Client hiện tại tự động an toàn hoặc tài khoản không bị chiếm |
| **Passkey trên thiết bị** | Credential mật mã được trình xác thực sử dụng | Giống một cookie ghi nhớ có thể sao chép tùy ý |
| **Browser session** | Trạng thái truy cập ứng dụng đã cấp | Đồng nhất với thời hạn ghi nhớ thiết bị |

### Ghi nhớ client có nên bỏ qua MFA hoàn toàn?

Không nên mặc định. Tùy chính sách, thiết bị được ghi nhớ có thể:

- Giảm tần suất yêu cầu MFA khi đăng nhập thông thường ít rủi ro.
- Giữ yêu cầu MFA với tài khoản đặc quyền hoặc thao tác nhạy cảm.
- Yêu cầu step-up khi có tín hiệu bất thường hoặc độ mới xác thực không đạt.
- Bị vô hiệu khi thiết bị mất, tài khoản bị nghi chiếm, thay yếu tố MFA hoặc hết hạn ghi nhớ.

Với chính sách yêu cầu **phishing-resistant authentication**, chỉ có cookie ghi nhớ browser **không tự chứng minh** một lần xác thực chống phishing mới đã diễn ra.

## 7. Thiết kế cơ chế ghi nhớ thiết bị an toàn hơn

Một dấu hiệu ghi nhớ nên có **vòng đời riêng** với session đăng nhập.

### Cấp dấu hiệu ghi nhớ

1. Người dùng hoàn thành xác thực đủ mạnh cho việc **đăng ký client đáng tin**.
2. Dịch vụ kiểm tra có cho phép ghi nhớ đối với account, loại thiết bị và rủi ro hiện tại không.
3. Dịch vụ tạo một **token ngẫu nhiên khó đoán** hoặc bằng chứng được bảo vệ tương đương, liên kết với account và đăng ký client.
4. Token được lưu phù hợp với nền tảng; ở web có thể dùng cookie với `Secure`, `HttpOnly`, `SameSite` và phạm vi host/path hạn chế khi phù hợp.
5. Máy chủ giữ bản ghi/định danh dẫn xuất an toàn cùng **thời hạn, trạng thái thu hồi, nguồn đăng ký và mục đích**.
6. Cho phép người dùng xem và thu hồi các đăng ký client được ghi nhớ; thông báo cho thay đổi có rủi ro.

**Không dùng địa chỉ IP, User-Agent hoặc một tập thuộc tính fingerprint dễ sao chép làm bằng chứng sở hữu duy nhất.** IP thay đổi bình thường; User-Agent có thể bị giả; fingerprint còn đặt ra vấn đề riêng tư và không được coi là một trình xác thực mật mã.

### Ví dụ cookie minh họa

```http
Set-Cookie: __Host-remember_client=<unguessable-random-token>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=<policy-defined-seconds>
```

Đây là **cú pháp minh họa**, không dùng giá trị trong dấu ngoặc làm token thật. Tiền tố `__Host-` yêu cầu `Secure`, `Path=/` và không có `Domain` trên các browser hỗ trợ. `Max-Age` chỉ hạn chế phía client; **máy chủ vẫn phải kiểm tra hạn dùng và khả năng thu hồi**.

### Bản ghi máy chủ

```yaml
# Hợp đồng dữ liệu minh họa, KHÔNG phải cấu hình có thể triển khai ngay
record_id: remembered-42
account_id: account-A
client_label: laptop-ca-nhan
credential_reference: opaque-token-verifier
created_after_authentication: validated-server-event
created_at: server-time
expires_at: policy-time
revoked_at: null
allowed_use: reduce_mfa_prompt_for_low_risk_login
privileged_step_up_exemption: false
```

Các giá trị là ký hiệu, không phải token thật. **Không lưu plaintext token trong log, không đưa token vào URL**. Máy chủ có thể lưu giá trị dẫn xuất an toàn để kiểm tra token client theo kiến trúc; cần phòng đoán, replay và lộ dữ liệu.

### Khi nào phải từ chối trạng thái ghi nhớ?

- Bản ghi hết hạn, bị thu hồi hoặc không còn phù hợp account.
- Client không cung cấp bằng chứng ghi nhớ hợp lệ.
- Tài khoản đổi mật khẩu/yếu tố, xảy ra sự cố hoặc phát hiện thiết bị bị mất theo chính sách.
- Phiên hoặc thiết bị có tín hiệu rủi ro cao vượt ngưỡng cho phép miễn challenge.
- Hành động đang đòi mức xác thực hoặc độ mới mà ghi nhớ thiết bị **không thay thế được**.
- Tổ chức vô hiệu chính sách ghi nhớ cho nhóm tài khoản hoặc ứng dụng cụ thể.

**Tái nhận diện client không đồng nghĩa đăng nhập.** Bằng chứng ghi nhớ chỉ được dùng theo **mục đích đã thiết kế**; không tự biến nó thành access token hoặc bằng chứng có thể đổi yếu tố MFA.

## 8. Mối đe dọa khi tin thiết bị quá mức

| Tình huống | Vì sao nguy hiểm? | Kiểm soát phù hợp |
| --- | --- | --- |
| Cookie ghi nhớ bị sao chép | Bản sao có thể khiến client khác nhận được mức tin cậy tương tự nếu là bearer token | Bảo vệ cookie, giới hạn hạn dùng, thu hồi, cân nhắc bằng chứng ràng buộc client phù hợp |
| Thiết bị đã nhớ bị đánh cắp | Người có thiết bị có thể hưởng lợi từ việc ít bị hỏi MFA | Khóa thiết bị, thu hồi bản ghi và phiên, xác thực lại khi rủi ro tăng |
| Máy tính dùng chung được ghi nhớ | Người kế tiếp có thể được giảm yêu cầu xác thực | Không khuyến khích trên thiết bị công cộng, giới hạn tùy chính sách |
| Browser bị nhiễm mã độc/extension | Có thể lạm dụng phiên, cookie hoặc chính client hợp lệ | Bảo vệ endpoint, quyền extension và thu hồi |
| Ghi nhớ không có ngày hết hạn | Một quyết định cũ tạo miễn trừ lâu dài | TTL phía máy chủ, nhắc tái xác thực và review |
| Dựa vào IP/UA như “thiết bị” | Dễ đổi, trùng hoặc giả; không phải sở hữu mật mã | Chỉ dùng làm tín hiệu rủi ro, không làm authenticator duy nhất |
| Chấp nhận ghi nhớ để gỡ MFA | Biến ngoại lệ tiện lợi thành bypass chính sách | Kiểm tra độ mới, phương thức và mục đích riêng |
| Không liên kết account | Trust marker của account A có thể ảnh hưởng account B | Ràng buộc account/tenant rõ ràng |
| Không thu hồi sau sự cố | Client từng được tin cậy tiếp tục miễn challenge | Quản lý bản ghi, thiết bị, phiên và recovery đồng bộ theo chính sách |

Một hệ thống có thể dùng **sender-constrained tokens hoặc bảo vệ khóa phần cứng** để tăng khả năng ràng buộc với client, nhưng không phải mọi browser/kiến trúc đều hỗ trợ tương đương. Ngay cả khi khóa không bị trích xuất, mã độc chạy trong client hợp lệ vẫn có thể **gây ra các hành động qua client**. Vì vậy ràng buộc thiết bị không thay thế quản lý phiên và phát hiện bất thường.

## 9. Đăng nhập liên kết: IdP và ứng dụng nhận xác thực có phiên riêng

Trong **federation/SSO**, người dùng có thể xác thực ở **Identity Provider (IdP)**, sau đó sử dụng **Relying Party (RP)/ứng dụng**. Hai bên không nhất thiết chia sẻ một session cookie hay cùng thời hạn phiên.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Ứng dụng (RP)
    participant IDP as Nhà cung cấp danh tính
    U->>RP: Mở ứng dụng
    RP->>IDP: Yêu cầu xác thực (mức/độ mới khi cần)
    IDP->>U: Đăng nhập/MFA theo chính sách
    U->>IDP: Hoàn thành xác thực
    IDP-->>RP: Kết quả liên kết đã được bảo vệ
    RP->>RP: Kiểm chứng token/claims và tạo phiên RP
    U->>RP: Xem tài nguyên bằng phiên ứng dụng
    U->>RP: Yêu cầu thao tác nhạy cảm
    RP->>RP: Kiểm tra quyền, mức, độ mới và trạng thái
    RP->>IDP: Yêu cầu step-up/reauth nếu cần
    IDP-->>RP: Kết quả sau xác thực đáp ứng hoặc không đáp ứng
    RP->>RP: Kiểm chứng lần nữa trước khi thực hiện thao tác
```

**IdP kiểm tra bằng chứng xác thực; RP vẫn phải quyết định phân quyền, độ mới, đối tượng và phạm vi hành động.** RP không thể kết luận “IdP đang còn session nên MFA vừa được thực hiện”.

### Hai vòng đời tách biệt

| Phần | Ai quản lý? | Lưu ý |
| --- | --- | --- |
| Phiên đăng nhập tại IdP | IdP | Có thể cho SSO mà không hỏi mật khẩu ở mỗi RP |
| Phiên ứng dụng RP | RP/ứng dụng | Có thể tiếp tục sau khi phiên IdP thay đổi nếu không có cơ chế đồng bộ logout |
| Lần xác thực MFA và mức bảo đảm | IdP hoặc bên xác thực thực tế, RP kiểm chứng kết quả | RP phải hiểu và tin ngữ nghĩa claims |
| Remembered device tại IdP | IdP | Không tự chứng minh RP đã nhận MFA đúng độ mới |
| Remembered browser tại RP | RP | Không tự thay thế xác thực đã hoặc chưa diễn ra ở IdP |
| Thu hồi và đăng xuất liên kết | Cơ chế phối hợp IdP/RP theo giao thức | Không được giả định logout ở một bên hủy tức thì mọi phiên bên còn lại |

Khi thiết kế yêu cầu xác thực lại, phải trả lời **hệ thống nào có thể yêu cầu người dùng làm lại MFA**, ai phát hành kết quả và RP xác minh thành công như thế nào.

## 10. OIDC: `auth_time`, `acr`, `amr`, `max_age` và `prompt`

Trong OpenID Connect, một số tham số/claim thường liên quan đến mức và độ mới xác thực:

| Trường | Vai trò thường gặp | Cần thận trọng |
| --- | --- | --- |
| **`auth_time`** | Thời điểm End-User được xác thực tại OP/IdP theo OIDC | Không đồng nghĩa thời điểm access token vừa được phát; cần kiểm chứng token và ý nghĩa của nhà cung cấp |
| **`acr`** | Authentication Context Class Reference: lớp/ngữ cảnh xác thực | Một chuỗi ACR chỉ có ý nghĩa khi IdP và RP thống nhất chính sách/mức bảo đảm |
| **`amr`** | Authentication Methods References: các phương thức xác thực được báo cáo | Không tự chứng minh đạt mức yêu cầu nếu thiếu quy ước và kiểm chứng |
| **`max_age`** | Thời gian tối đa từ lần xác thực được chấp nhận trong yêu cầu OIDC | Phải yêu cầu và kiểm tra `auth_time` theo luồng; không tin giả định “có redirect là vừa MFA” |
| **`prompt=login`** | Yêu cầu OP buộc người dùng xác thực lại theo ngữ nghĩa OIDC | Không tự quy định phương thức phải chống phishing |
| **`acr_values`** | Các giá trị ACR RP muốn OP cân nhắc/áp dụng theo hợp đồng | Không bảo đảm đạt mức yêu cầu chỉ vì đã gửi tham số; cần kiểm tra kết quả và chính sách IdP |

Trong OIDC, `max_age=0` là cách yêu cầu xác thực người dùng lại ngay theo ngữ nghĩa của tham số. Nhưng **xác thực lại chưa chắc là MFA mạnh hơn**: nếu RP cần mức chống phishing, phải yêu cầu và xác nhận mức đó theo thỏa thuận với IdP.

Ví dụ yêu cầu khái niệm:

```text
response_type=code
scope=openid
state=<random-transaction-state>
nonce=<nonce-when-applicable>
code_challenge=<pkce-challenge>
code_challenge_method=S256
max_age=<policy-freshness-seconds>
acr_values=<agreed-high-assurance-class>
```

Đây là **danh sách minh họa**, không phải URL/cấu hình chạy sẵn. Authorization request thực tế cần có client ID, redirect URI, quy tắc PKCE và dữ liệu còn lại theo giao thức. `state`, OIDC nonce và PKCE giải quyết các thuộc tính bảo vệ **khác nhau**, không phải ba tên của cùng một cơ chế MFA.

### Phía RP cần làm gì sau khi IdP trả kết quả?

1. Xác minh luồng liên kết (ví dụ `state` của đúng transaction, PKCE, các điều kiện OIDC áp dụng).
2. Kiểm chứng ID token và những trường bắt buộc: chữ ký/nguồn phát hành, audience, thời hạn, nonce khi áp dụng và các điều kiện giao thức.
3. Đối chiếu subject/tài khoản thật sự được xác thực với phiên và hành động đang chờ; không tự cấp quyền cho tài khoản client chỉ định.
4. Kiểm tra **`auth_time` thực tế** so với yêu cầu freshness; không thay nó bằng `iat` hoặc thời gian RP nhận token.
5. Kiểm tra `acr`/`amr` **theo hợp đồng IdP–RP**, không tự suy một chuỗi bất kỳ đã tương đương FIDO2.
6. Tiếp tục kiểm tra authorization và yêu cầu hành động, rồi nâng trạng thái phiên **đúng scope**.

**Không tin claim do browser gửi dưới dạng JSON tự khai**. Mức xác thực và thời điểm phải được lấy từ kết quả đã được kiểm chứng của bên có trách nhiệm.

### Nếu IdP không cung cấp mức/độ mới cần thiết

RP **không nên tự tuyên bố step-up thành công**. Các lựa chọn phù hợp gồm:

- Cấu hình tích hợp IdP có khả năng yêu cầu và báo cáo đúng mức xác thực.
- Sử dụng quy trình xác thực bổ sung được RP kiểm tra một cách an toàn.
- Hạn chế quyền thao tác cho tới khi đáp ứng yêu cầu.
- Nếu chính sách cho phép, xử lý qua cơ chế ngoại lệ có thời hạn và kiểm toán riêng.

Không nên suy luận freshness từ việc người dùng vừa nhìn thấy trang IdP: IdP có thể đã dùng một session đang tồn tại hoặc client chỉ thực hiện một redirect.

## 11. Ngữ cảnh rủi ro và xác thực thích ứng

Một chính sách **risk-based/adaptive authentication** có thể yêu cầu step-up khi:

- Có thiết bị hoặc trình duyệt mới chưa từng được ghi nhận.
- Có tín hiệu đăng nhập bất thường về vị trí, thiết bị hoặc hành vi.
- Người dùng bắt đầu hành động nhạy cảm hoặc được cấp quyền mới.
- Vừa có thay đổi ở phương thức MFA, email khôi phục hoặc thiết bị.
- Một phiên hoặc token có dấu hiệu bị sao chép/lạm dụng.

Những tín hiệu này giúp điều chỉnh **quyết định có cần challenge thêm không**; chúng không tự chứng minh một yếu tố xác thực mới.

### Đừng dùng IP và fingerprint như bằng chứng bất biến

IP có thể thay đổi khi dùng mạng di động, VPN hoặc NAT. User-Agent và nhiều thuộc tính thiết bị có thể giống nhau hoặc bị giả. Quy tắc “đổi IP = kẻ tấn công” gây cảnh báo nhầm; quy tắc “giống IP = người dùng cũ” lại bỏ qua nhiều rủi ro.

Cách làm thích hợp hơn là kết hợp tín hiệu với chính sách, cho phép xác minh thêm theo mức rủi ro và có phương thức thay thế tiếp cận được.

## 12. Xác thực mới và hành động đã phê duyệt: ngăn mở rộng quyền

Ví dụ người dùng xác thực lại để **đổi email khôi phục từ X sang Y**. Một kết quả step-up chỉ ghi “MFA vừa thành công” có thể bị dùng sai cho việc **gỡ khóa bảo mật** hoặc đổi email sang **Z** nếu backend không kiểm tra mục đích.

```mermaid
flowchart LR
    A["Yêu cầu hành động nhạy cảm"] --> B["Máy chủ lưu account, session, action, target, mức yêu cầu"]
    B --> C["Phát challenge step-up"]
    C --> D["Người dùng xác thực đúng phương thức"]
    D --> E{"Proof + ngữ cảnh + thời hạn hợp lệ?"}
    E -->|Không| F["Từ chối"]
    E -->|Có| G["Tiêu thụ kết quả theo scope"]
    G --> H{"Authorization và action còn đúng?"}
    H -->|Có| I["Thực hiện hành động một lần"]
    H -->|Không| F
```

Nếu xác thực là **action-bound**, cần gắn với đối tượng/hành động cụ thể và chống dùng lại. Nếu chính sách chấp nhận **freshness window**, phải ghi rõ những hành động nào cùng được bao phủ, thời gian bao lâu và kiểm tra lại quyền ở mỗi lần sử dụng.

**Không mặc định WebAuthn đã ký đúng nội dung giao dịch** chỉ vì assertion đã ký một challenge: nếu cần xác nhận số tiền/người nhận, ứng dụng phải thiết kế **ràng buộc dữ liệu giao dịch và giao diện xác nhận tin cậy** theo cơ chế tương ứng.

## 13. Thu hồi và những sự kiện cần hạ mức tin cậy

Một hệ thống cần xác định khi nào phải giảm hoặc xóa quyền đã có:

| Sự kiện | Điều cần xem xét |
| --- | --- |
| Người dùng logout | Kết thúc phiên RP; kiểm tra cần logout IdP hay ứng dụng khác theo chính sách |
| Phiên hết idle/absolute TTL | Từ chối request dựa vào phiên cũ |
| Đổi mật khẩu hoặc yếu tố MFA | Xem xét hủy/giới hạn remembered-device markers, session, refresh token và step-up grants |
| Báo mất thiết bị | Thu hồi credential/bản ghi tin cậy và phiên liên quan theo rủi ro |
| Phát hiện token/session bị lộ | Thu hồi token/phiên; xử lý nguồn lộ và giám sát |
| Thu hồi vai trò quản trị | Không để một phiên step-up cũ tiếp tục thực hiện quyền đã bị gỡ |
| Ngoại lệ MFA hết hạn | Dừng cấp quyền mới qua ngoại lệ; xử lý token/phiên đã cấp trong thời gian ngoại lệ |
| Tài khoản nghỉ việc/khóa | Chặn quyền tại RP/API, không chỉ ngăn đăng nhập mới ở IdP |

**Thu hồi credential xác thực, thu hồi remembered-device marker và thu hồi phiên/token là ba thao tác khác nhau.** Cần có phạm vi xử lý rõ, vì xóa một mục ở giao diện không tự chứng minh các phiên liên kết đã mất hiệu lực.

### Thu hồi trong hệ thống phân tán

Nếu có nhiều nút xác minh, cache, ứng dụng SSO hoặc access token tự chứa, sự kiện thu hồi có thể **không được nhìn thấy tức thì** ở mọi nơi nếu kiến trúc thiếu kiểm tra trạng thái phù hợp. Kiểm thử cần bao gồm:

- Request sau thu hồi có còn được chấp nhận do cache cũ không?
- Ứng dụng RP khác có phiên riêng vẫn hoạt động không?
- Refresh token bị thu hồi có còn được dùng cấp access token mới không?
- Access token đã phát còn hiệu lực đến hết TTL hay có cơ chế thu hồi sớm theo chính sách?

Không tuyên bố “logout all devices” đạt yêu cầu nếu mới chỉ xóa cookie trên một trình duyệt.

## 14. Ví dụ chính sách tổng thể

Một tổ chức có thể dùng bản mô tả độc lập sản phẩm:

```yaml
# Chính sách minh họa, không phải cấu hình của một IdP cụ thể
session_and_authentication_policy:
  default_session:
    idle_timeout: organization_defined
    absolute_timeout: organization_defined
    server_side_enforcement: true

  sensitive_operations:
    - operation: change_mfa
      require_recent_authentication: true
      required_method: phishing_resistant
      approval_scope: one_action
    - operation: create_privileged_credential
      require_recent_authentication: true
      required_method: phishing_resistant
      approval_scope: one_action

  remember_client:
    opt_in: true
    allow_for_privileged_accounts: false
    expires_at: organization_defined
    revocable: true
    permitted_effect: reduce_low_risk_login_prompts
    never_satisfies_privileged_step_up: true

  federation:
    check_verified_auth_time: true
    require_agreed_acr_when_needed: true
    validate_oidc_transaction_and_tokens: true
    review_idp_and_rp_sessions_separately: true

  incidents:
    revoke_affected_sessions: true
    revoke_affected_remembered_clients: true
    review_factor_registrations: true
```

`organization_defined` có nghĩa tổ chức phải thiết kế và phê duyệt các ngưỡng cụ thể. Mẫu chỉ cho thấy **các quyết định cần tồn tại**, không chứng minh chúng đã được thực thi hoặc đạt tiêu chuẩn bảo đảm nào.

### Đọc mẫu thành yêu cầu kiểm chứng

```text
Khi nhận một request:
  1. Kiểm tra session/token còn hiệu lực và đúng account.
  2. Kiểm tra authorization cho tài nguyên/action.
  3. Xác định mức và độ mới xác thực mà action đòi hỏi.
  4. Chỉ tin kết quả xác thực từ verifier/IdP đã kiểm chứng.
  5. Nếu chưa đạt: yêu cầu step-up hoặc từ chối.
  6. Nếu đạt: kiểm tra lại scope, trạng thái thu hồi, action/target.
  7. Ghi audit tối thiểu, không ghi mã OTP hay token gốc.
```

Việc kiểm tra phải diễn ra ở **backend/API nơi bảo vệ tài nguyên**, không chỉ bằng cách ẩn nút trong giao diện. Nếu UI yêu cầu MFA nhưng API cho phép tạo API key bằng phiên cũ, chính sách đã bị vượt qua.

## 15. Ba tình huống phân tích

### Tình huống A — Đăng nhập sáng, thay MFA chiều

Người dùng đã đăng nhập bằng passkey lúc 08:00. Đến 15:00, phiên chưa hết hạn nhưng người dùng muốn thêm một khóa bảo mật khác.

**Cách xử lý phù hợp:** kiểm tra yêu cầu **freshness cho việc đăng ký yếu tố mới**. Nếu chưa đạt, yêu cầu xác thực lại bằng phương thức phù hợp. Kết quả được liên kết với **đúng account, phiên và thao tác thêm khóa**. Không cho kẻ đang giữ cookie cũ tự đăng ký trình xác thực mới.

### Tình huống B — Trình duyệt được ghi nhớ trên máy dùng chung

Người dùng đánh dấu “Ghi nhớ thiết bị này” trên máy tính dùng tại quầy. Người tiếp theo mở trình duyệt và thấy dịch vụ không hỏi MFA như thường lệ.

**Rủi ro:** token ghi nhớ là **bằng chứng client từng được tin cậy**, không chứng minh người đang ngồi máy là chủ tài khoản. Trên thiết bị chung nên hạn chế/không cho ghi nhớ, yêu cầu đăng nhập/reauth phù hợp, cho phép xem và thu hồi client đã ghi nhớ.

### Tình huống C — IdP vừa cấp token nhưng lần MFA đã cũ

Ứng dụng yêu cầu step-up, IdP sử dụng SSO session đang tồn tại để cấp token mới. `iat` của token là hiện tại, nhưng lần xác thực theo `auth_time` đã xảy ra nhiều giờ trước và không đạt ngưỡng độ mới mà RP yêu cầu.

**Kết luận:** token mới **không tự chứng minh xác thực mới**. RP phải sử dụng các claim đã kiểm chứng và yêu cầu tương ứng (`max_age`, `acr` theo thỏa thuận khi áp dụng), rồi từ chối thao tác nếu không đạt. Không nâng quyền dựa riêng vào thời điểm token phát hành.

## 16. Kiểm thử các đường thời gian và ghi nhớ

Nên thực hiện bằng **tài khoản và thiết bị thử được phép**, kết hợp đồng hồ/điều kiện test có kiểm soát. Không cần lấy token của người dùng khác để kiểm tra.

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Phiên còn sống nhưng freshness hết hạn | Chỉ thao tác nhạy cảm yêu cầu xác thực lại theo chính sách |
| Phiên vượt idle timeout | Request dùng phiên cũ bị từ chối |
| Phiên vượt absolute timeout dù có hoạt động liên tục | Không được tiếp tục vô hạn |
| Refresh access token mà không xác thực lại | `auth_time`/mức MFA không bị làm mới giả |
| Step-up bằng phương thức không đủ mạnh | Không qua gate của hành động đặc quyền |
| Một proof step-up dùng cho hai action khác nhau | Không được mở rộng ngoài scope thiết kế |
| Browser marker hết hạn | Không còn miễn/giảm prompt theo bản ghi cũ |
| Browser marker của account A được gửi trong yêu cầu account B | Không được áp trạng thái tin cậy cho B |
| Máy bị báo mất | Marker/credential/phiên liên quan được xử lý theo phạm vi rủi ro |
| Đăng xuất RP nhưng IdP session còn | Hệ thống xử lý đúng theo chính sách SSO; không tự tuyên bố logout toàn hệ sinh thái |
| Đăng xuất IdP nhưng RP có session riêng | RP tuân thủ đúng yêu cầu phối hợp logout/revocation |
| OIDC `max_age` không đạt theo `auth_time` | RP không cho hành động yêu cầu freshness |
| `acr`/`amr` thiếu hoặc sai thỏa thuận | Không tự suy thành MFA mạnh |
| UI chặn hành động nhưng API gọi trực tiếp | API vẫn bắt buộc quyền và step-up |
| Thu hồi remembered-device record | Các lần đăng nhập tiếp theo không hưởng miễn trừ từ marker đã thu hồi |
| Hai request step-up đồng thời | Không dùng cùng approval/challenge vượt giới hạn một lần |
| Đổi MFA trong khi phiên khác đang hoạt động | Xử lý các phiên và trust markers theo chính sách thay đổi yếu tố |

### Hai lỗi kiểm thử thường bỏ qua

**Request nền làm mới idle timeout.** Một browser tab bị bỏ quên nhưng vẫn polling có thể giữ phiên liên tục. Test phải xác định loại request nào được coi là hoạt động thực sự.

**Thu hồi sau cập nhật chính sách.** Nếu thay thời hạn ghi nhớ thiết bị nhưng không áp dụng ở verifier, token cũ có thể vẫn được chấp nhận quá thời gian mới. Kiểm tra cả bản ghi đang tồn tại, không chỉ việc cấp bản ghi mới.

## 17. Giám sát và ứng cứu

### Sự kiện nên ghi nhận

- Thời điểm và kết quả xác thực ban đầu, step-up và reauthentication.
- Mức/phương thức được xác minh, **không lưu mã OTP, private key hoặc token thô**.
- Lý do step-up được yêu cầu: hành động nhạy cảm, mức chưa đạt, freshness hết hạn hoặc tín hiệu rủi ro.
- Việc cấp, sử dụng, hết hạn và thu hồi remembered-client record.
- Sự kiện đổi MFA, thay email khôi phục, tạo API key hoặc gỡ phiên.
- Bất thường liên quan đến IdP/RP: thiếu `auth_time`, mức ACR không đáp ứng, logout/revoke không đồng bộ.

### Nếu nghi ngờ trạng thái ghi nhớ hoặc phiên bị chiếm

1. Xác định account, các client/phiên liên quan và hành động đã thực hiện.
2. Thu hồi marker ghi nhớ đáng ngờ **và** các phiên/token có nguy cơ; không chỉ xóa cookie trên một browser.
3. Kiểm tra phương thức MFA mới được thêm, quyền vừa cấp, recovery settings và API keys.
4. Điều tra nguồn gây lộ: thiết bị bị chiếm, extension, XSS, cookie/token trong log hoặc hỗ trợ người dùng thiếu kiểm soát.
5. Yêu cầu đăng nhập lại bằng phương thức đủ bảo đảm **sau khi** xử lý nguồn rủi ro.
6. Rà soát chính sách step-up/freshness và các ngoại lệ còn hiệu lực; xác minh audit và thông báo theo quy trình.

Không chỉ đổi mật khẩu rồi kết luận an toàn nếu session, refresh tokens hoặc các bản ghi ghi nhớ vẫn còn hiệu lực.

## 18. Những hiểu lầm thường gặp

| Nhận định sai hoặc thiếu | Cách hiểu đúng |
| --- | --- |
| “Phiên còn sống nghĩa MFA vẫn đủ mới” | Session lifetime và authentication freshness khác nhau |
| “Lúc nào cũng phải MFA ở mọi request” | Có thể dùng phiên an toàn, áp step-up khi mức/độ mới không đạt |
| “Đã MFA bằng phương thức bất kỳ là đủ cho quản trị” | Mức yêu cầu có thể đòi phương thức chống phishing |
| “Ghi nhớ thiết bị là một yếu tố sở hữu độc lập” | Một trust marker không tự có bảo đảm của trình xác thực mật mã |
| “Ghi nhớ thiết bị là miễn MFA vĩnh viễn” | Phải có scope, thời hạn, điều kiện thu hồi và chính sách rủi ro |
| “IP và User-Agent giống nhau nghĩa đúng thiết bị cũ” | Chúng là tín hiệu yếu, có thể giả hoặc thay đổi |
| “MFA được dùng sáng nay thì được gỡ MFA lúc tối” | Thao tác thay yếu tố có thể yêu cầu reauthentication mới hơn |
| “Token OIDC mới nghĩa IdP vừa xác thực lại” | Token issue time khác `auth_time` |
| “Có `amr` là chắc đạt phishing-resistant” | Cần thỏa thuận ngữ nghĩa và kiểm tra mức/thuộc tính thực tế |
| “`prompt=login` tự bảo đảm FIDO2” | Có thể yêu cầu đăng nhập lại nhưng không tự chỉ định phương thức chống phishing |
| “RP và IdP dùng chung một phiên duy nhất” | Vòng đời phiên và logout có thể độc lập |
| “Đổi mật khẩu xóa mọi remembered device” | Chỉ đúng nếu hệ thống đã thiết kế và thực thi thu hồi tương ứng |
| “Bật `HttpOnly` chống mọi hình thức dùng lại cookie” | Nó giảm JavaScript đọc cookie, không chống mọi endpoint compromise hoặc lạm dụng phiên |
| “Step-up thành công nghĩa mọi action được duyệt” | Phải giới hạn theo scope, action, target và quyền thực tế |

## 19. Bài tập tình huống

**Câu 1 — Phiên còn hiệu lực.** Người dùng đã xác thực MFA lúc 08:00, phiên vẫn còn lúc 16:00 nhưng hành động thay MFA yêu cầu bằng chứng đủ mới. Có thể cho phép thay ngay không?

**Gợi ý đáp án:** Không chỉ dựa vào phiên. Phải kiểm tra freshness và phương thức yêu cầu; nếu chưa đạt thì xác thực lại đúng mức.

**Câu 2 — Token mới.** IdP trả ID token vừa phát với `iat` hiện tại nhưng `auth_time` cũ. RP đang yêu cầu xác thực trong cửa sổ gần đây. Nên dùng thời điểm nào?

**Gợi ý đáp án:** Dùng `auth_time` đã được kiểm chứng theo hợp đồng OIDC; không coi `iat` là lần MFA vừa xảy ra.

**Câu 3 — Ghi nhớ browser.** Browser được ghi nhớ nhiều ngày trước, người dùng muốn tạo API key có quyền cao. Cookie ghi nhớ có đáp ứng step-up không?

**Gợi ý đáp án:** Không tự động. Chỉ dùng marker theo phạm vi cho phép; thao tác đặc quyền phải đạt mức/độ mới và phân quyền riêng.

**Câu 4 — Máy tính công cộng.** Người dùng tích chọn ghi nhớ trên thiết bị dùng chung. Chính sách nên làm gì?

**Gợi ý đáp án:** Hạn chế hoặc không hỗ trợ ghi nhớ trên thiết bị công cộng, thông báo rõ rủi ro và cho người dùng thu hồi client đã ghi nhớ.

**Câu 5 — Idle vs absolute.** Một tab liên tục polling nên không bao giờ chạm idle timeout; phiên kéo dài nhiều ngày. Kiểm soát nào còn thiếu?

**Gợi ý đáp án:** Cần absolute timeout và xác định hoạt động nào được tính là tương tác hợp lệ; không coi polling nền là sự hiện diện của người dùng theo mặc định.

**Câu 6 — Từ TOTP sang FIDO2.** Phiên đã xác thực TOTP rất gần đây; thao tác quản trị đòi phishing-resistant. Có đạt yêu cầu chưa?

**Gợi ý đáp án:** Chưa. Cần step-up bằng phương thức có thuộc tính chống phishing theo chính sách.

**Câu 7 — SSO.** Người dùng logout ở IdP nhưng vẫn mở được một ứng dụng đã cấp cookie riêng. Có nhất thiết là lỗi MFA không?

**Gợi ý đáp án:** Không nhất thiết; đây là quản lý phiên RP/IdP và chính sách single logout. Cần kiểm tra yêu cầu liên kết và thu hồi thực tế.

**Câu 8 — Marker của tài khoản khác.** Trình duyệt giữ cookie ghi nhớ account A nhưng request đăng nhập đang nhắm account B. Có được giảm MFA cho B không?

**Gợi ý đáp án:** Không. Marker phải liên kết đúng account/tenant và trạng thái đăng ký.

**Câu 9 — Đổi yếu tố.** Người dùng mất điện thoại, thu hồi TOTP trên server nhưng không thu hồi những phiên trên thiết bị mất. Vấn đề?

**Gợi ý đáp án:** Thu hồi yếu tố không tự thu hồi phiên đã cấp. Cần đánh giá cookie/refresh token, remembered markers và quyền truy cập đang tồn tại.

**Câu 10 — Step-up mở rộng mục đích.** Người dùng xác thực lại để đổi email nhưng hệ thống cho dùng cùng cờ `recent_mfa` tạo credential quản trị.

**Gợi ý đáp án:** Kiểm tra scope của freshness window; nếu chính sách yêu cầu action-bound, phải gắn và tiêu thụ kết quả đúng thao tác, không mở rộng vô hạn.

**Câu 11 — `acr_values`.** Ứng dụng gửi giá trị ACR mong muốn trong request nhưng không kiểm tra ACR thực tế mà IdP trả. Lỗi gì?

**Gợi ý đáp án:** Gửi yêu cầu không thay thế xác minh kết quả; RP phải đối chiếu `acr`/`amr` theo thỏa thuận bảo đảm.

**Câu 12 — Ngoại lệ hết hạn.** Một tài khoản được miễn MFA tạm thời nhưng token phát trong thời gian miễn vẫn cho thao tác đặc quyền sau khi hết hạn. Cần sửa gì?

**Gợi ý đáp án:** Hết hạn phải được cưỡng chế ở điểm cấp quyền; kiểm tra mức/độ mới của token, xử lý phiên/token đã cấp và ngoại lệ theo phạm vi quy định.

## 20. Checklist đánh giá chính sách

| Hạng mục | Câu hỏi bắt buộc |
| --- | --- |
| **Mức bảo đảm** | Mỗi hành động có yêu cầu phương thức và thuộc tính rõ ràng không? |
| **Freshness** | Thời điểm nào được coi là lần xác thực; có được kiểm chứng không? |
| **Idle timeout** | Có cưỡng chế phía máy chủ, kiểm soát request nền và session bỏ quên không? |
| **Absolute timeout** | Phiên có giới hạn tổng thời gian độc lập với hoạt động không? |
| **Step-up** | Có gắn đúng account, phiên, action, target và quyền không? |
| **Chống replay** | Challenge và approval có giới hạn thời gian, trạng thái một lần khi cần không? |
| **Remembered device** | Có opt-in/phạm vi, TTL, ràng buộc account và revoke không? |
| **Device trust** | Có tránh coi IP/UA/fingerprint là bằng chứng sở hữu mạnh không? |
| **Phiên/token** | Phân biệt thời hạn session, access token, refresh token và credential không? |
| **Federation** | RP kiểm chứng IdP, token, `auth_time`, ACR/AMR và yêu cầu độ mới khi cần không? |
| **SSO logout** | Có kiểm tra ranh giới giữa phiên IdP và phiên RP không? |
| **Tài khoản đặc quyền** | Có ngăn trust marker yếu thay thế phishing-resistant step-up không? |
| **Thay đổi yếu tố** | Có xử lý remembered clients và sessions khi đổi/lộ MFA không? |
| **Ứng cứu** | Có thể thu hồi đúng tài khoản, phiên, client marker và credential không? |
| **Audit** | Có sự kiện đủ điều tra mà không chứa OTP, token hay bí mật không? |
| **Kiểm thử** | Có thử thời hạn, token mới nhưng MFA cũ, API bypass, logout và thu hồi không? |

## 21. Ghi nhớ

1. **Phiên còn hiệu lực không đồng nghĩa MFA đủ mới**; thời hạn phiên và thời điểm xác thực là hai đồng hồ khác nhau.
2. **Step-up tăng mức bảo đảm; reauthentication làm mới bằng chứng theo chính sách.** Có thể cần cả hai trước một thao tác nhạy cảm.
3. **Mức và độ mới phải được kiểm tra tại điểm cấp quyền**, không chỉ bằng một boolean ở giao diện.
4. **Ghi nhớ thiết bị là trạng thái tin cậy có phạm vi và thời hạn**, không mặc nhiên là một yếu tố MFA hay chứng minh người dùng hiện tại.
5. **Idle, absolute, token và remembered-device TTL có mục đích khác nhau**; không dùng một thời hạn duy nhất để thay thế mọi kiểm soát.
6. **Trong OIDC, `auth_time` khác thời điểm token được phát.** `acr`, `amr`, `max_age` và `prompt` phải được hiểu và xác minh đúng giao thức/thỏa thuận.
7. **IdP và RP có vòng đời phiên khác nhau**; đăng xuất một bên không tự chứng minh mọi phiên/token bên kia đã bị thu hồi.
8. **Khi đổi MFA, mất thiết bị hoặc có sự cố, phải đánh giá cả phiên và bản ghi ghi nhớ**, không chỉ thu hồi một credential.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): phiên, xác thực lại và mức bảo đảm theo phiên bản tiêu chuẩn.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `acr`, `amr`, `max_age`, `prompt` và các điều kiện token.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý session IDs, timeout, rotation và logout.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại và các hành động nhạy cảm.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): các phương thức MFA, trusted devices và quản lý recovery.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ luồng liên kết và token.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): phương thức xác thực mật mã có khả năng chống phishing.

Các ngưỡng về freshness, thời hạn phiên và ghi nhớ client **phải do chính sách rủi ro và phiên bản tiêu chuẩn áp dụng xác định**. Không có một số phút/giờ hoặc một tùy chọn “Remember me” phù hợp cho mọi loại tài khoản.
