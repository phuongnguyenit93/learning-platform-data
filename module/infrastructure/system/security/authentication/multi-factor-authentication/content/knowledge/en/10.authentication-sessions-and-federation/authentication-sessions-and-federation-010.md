# Ghi nhớ trình duyệt: điều kiện ràng buộc, thời hạn và thu hồi

Một người dùng đăng nhập bằng mật khẩu và khóa bảo mật, sau đó chọn **“Ghi nhớ trình duyệt này”**. Những lần đăng nhập tiếp theo trên cùng trình duyệt có thể không bị hỏi lại yếu tố bổ sung trong một thời gian. Nhưng nếu người dùng đăng xuất, đổi mật khẩu, mất máy tính hoặc kẻ tấn công sao chép dữ liệu trình duyệt thì sự tin cậy ấy còn được phép sử dụng không? Nếu tài khoản có quyền quản trị, liệu cookie ghi nhớ có đủ để thay thế yêu cầu xác thực chống phishing?

Để trả lời, phải hiểu **ghi nhớ trình duyệt là một quyết định tin cậy có điều kiện và có vòng đời riêng**, không phải một phép xác thực đa yếu tố mới. Nó chỉ nên giảm số lần người dùng phải thực hiện thử thách trong những ngữ cảnh mà chính sách cho phép. Thiết kế thiếu ràng buộc, không có hạn dùng hoặc không thể thu hồi sẽ tạo ra một đường bỏ qua MFA kéo dài.

Bài thuộc chương **Phiên xác thực và liên kết định danh**, mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` với mục tiêu hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Nội dung nói về **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc nhà cung cấp danh tính.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cookie **ghi nhớ trình duyệt**, cookie **phiên đăng nhập**, credential MFA và trạng thái **thiết bị được quản lý**.
2. Xác định những điều kiện cần thiết để cấp và sử dụng lại sự tin cậy: đúng tài khoản, dịch vụ, mục đích, phương thức và ngữ cảnh rủi ro.
3. Thiết kế hạn dùng tuyệt đối, hạn không hoạt động, quy tắc gia hạn và cơ chế thu hồi phía máy chủ.
4. Giải thích vì sao bản sao cookie ghi nhớ có thể làm tăng rủi ro khi mật khẩu bị lộ và vì sao IP/User-Agent không phải bằng chứng sở hữu thiết bị.
5. Kết hợp ghi nhớ trình duyệt với **xác thực tăng cường (step-up)**, đăng nhập liên kết **IdP/RP** và quản lý phiên/token.
6. Kiểm thử, giám sát và ứng cứu khi trình duyệt được ghi nhớ bị mất quyền kiểm soát.

## 1. “Ghi nhớ trình duyệt” thực chất ghi nhớ điều gì?

Khi người dùng hoàn thành một lần đăng nhập đủ mạnh và đồng ý ghi nhớ, dịch vụ có thể cấp **dấu hiệu tin cậy cho một client** (*remembered-browser marker*). Lần đăng nhập sau, dịch vụ kiểm tra dấu hiệu này rồi quyết định có cần yêu cầu yếu tố bổ sung nữa không.

Đây thường là cơ chế **miễn hoặc giảm lời nhắc MFA theo chính sách**, không phải bằng chứng rằng một người đã xác minh lại ngay lúc đó.

| Đối tượng | Mục đích | Vì sao không được đánh đồng? |
| --- | --- | --- |
| **Cookie phiên đăng nhập** | Duy trì phiên truy cập đã được cấp quyền | Phiên có thể hết hạn hoặc bị thu hồi độc lập với dấu hiệu ghi nhớ |
| **Cookie/token ghi nhớ trình duyệt** | Nhận biết client từng được chấp nhận để quyết định có giảm yêu cầu thử thách hay không | Không tự cấp quyền truy cập tài nguyên và không tự chứng minh danh tính hiện tại |
| **Credential FIDO2/WebAuthn** | Cung cấp bằng chứng mật mã bằng khóa riêng gắn với bên xác thực | Có cơ chế ràng buộc RP ID/origin và xác minh riêng, không chỉ là cookie đánh dấu |
| **Thiết bị được MDM quản lý** | Chứng minh trạng thái quản trị/tuân thủ theo hệ thống tổ chức | MDM không mặc nhiên xác minh người đang sử dụng hoặc lần MFA hiện tại |
| **Tín hiệu “thiết bị quen thuộc”** | Hỗ trợ quyết định theo rủi ro qua lịch sử và thuộc tính client | Không phải một yếu tố sở hữu độc lập, dễ sai hoặc bị giả |
| **“Remember me” giữ đăng nhập** | Duy trì trạng thái đăng nhập lâu hơn theo chính sách | Khác hẳn quyết định có hỏi MFA ở lần đăng nhập mới hay không |

**Ví dụ:** Người dùng chọn “Ghi nhớ trình duyệt trong một thời gian” rồi nhấn Đăng xuất. Cookie phiên có thể bị hủy, còn cookie ghi nhớ có thể vẫn tồn tại **nếu đó là thiết kế công khai của dịch vụ**. Trong lần đăng nhập mới, họ vẫn phải thực hiện những bước xác thực còn lại; ghi nhớ không phải mật khẩu hay access token.

Một số sản phẩm gọi chung là *trusted device*, *remembered device* hoặc *MFA remembered browser*. Khi đánh giá, cần đọc chính xác **dữ liệu nào được cấp, kiểm tra lúc nào và quyền nào được miễn**. Tên trên giao diện không chứng minh đã có ràng buộc phần cứng.

## 2. Một luồng ghi nhớ trình duyệt hợp lệ

Luồng cơ bản có hai thời điểm: **cấp trạng thái ghi nhớ** và **sử dụng lại** trạng thái đó.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant V as Dịch vụ xác thực
    participant R as Kho trạng thái ghi nhớ
    U->>B: Đăng nhập mới
    B->>V: Bằng chứng đăng nhập ban đầu
    V->>U: Yêu cầu MFA theo chính sách
    U->>V: Hoàn thành MFA
    V->>V: Kiểm chứng đủ phương thức và ngữ cảnh
    U->>B: Chọn ghi nhớ trình duyệt
    B->>V: Yêu cầu đăng ký client được ghi nhớ
    V->>R: Lưu account, scope, hạn dùng và trạng thái
    V-->>B: Cookie ghi nhớ được bảo vệ
    Note over U,R: Lần đăng nhập sau
    B->>V: Đăng nhập ban đầu + cookie ghi nhớ
    V->>R: Tra record, kiểm tra scope/hạn/rủi ro
    alt Đủ điều kiện giảm lời nhắc
      V-->>B: Hoàn tất luồng theo chính sách được phép
    else Không đủ điều kiện
      V-->>U: Yêu cầu MFA bình thường hoặc từ chối
    end
```

Điểm quan trọng là dịch vụ vẫn phải **định danh và xác minh tài khoản bằng bước đăng nhập được yêu cầu**. Cookie ghi nhớ được xét **sau khi biết đang xác thực tài khoản nào**; không dùng giá trị cookie do client gửi để tự ý chuyển sang một tài khoản khác.

### Khi nào mới được cấp trạng thái ghi nhớ?

Các điều kiện nên có:

1. Người dùng đã **hoàn thành xác thực đạt chính sách**; không cấp marker chỉ sau bước nhập tên đăng nhập.
2. Có **ý định rõ ràng** nếu giao diện cung cấp lựa chọn ghi nhớ, đặc biệt đối với thiết bị cá nhân so với máy dùng chung.
3. Tài khoản, phương thức và loại client được **chính sách cho phép** ghi nhớ.
4. Không có dấu hiệu nghiêm trọng như phiên đáng ngờ, yếu tố vừa bị thu hồi hoặc đang trong quy trình recovery chưa hoàn tất.
5. Marker được cấp **chỉ cho mục đích cho phép giảm yêu cầu MFA trong tương lai**, không cấp quyền cao hơn hoặc miễn xác thực lại khi thực hiện thao tác nhạy cảm.
6. Bản ghi có thời điểm tạo, hạn dùng, trạng thái và khả năng thu hồi.

Nếu hệ thống cấp marker trước khi MFA thành công, một kẻ chỉ có mật khẩu có thể tạo trạng thái “đã tin cậy” mà không vượt qua yếu tố thứ hai.

## 3. Ràng buộc: tài khoản, trình duyệt, dịch vụ và mục đích

Một dấu hiệu ghi nhớ chỉ an toàn trong **phạm vi đã được chấp thuận**. Những mối ràng buộc cần được giữ ở phía đáng tin cậy:

| Ràng buộc | Ví dụ | Lỗi nếu không kiểm tra |
| --- | --- | --- |
| **Tài khoản** | `account-A` | Cookie của A bị dùng để giảm MFA cho tài khoản B |
| **Tenant/realm** | Đơn vị tổ chức X | Trust marker bị tái sử dụng qua tổ chức khác |
| **Dịch vụ/RP hoặc IdP** | Cổng đăng nhập định danh Z | Một ứng dụng tự nhận quyền miễn MFA cho mọi ứng dụng khác |
| **Browser/client registration** | Bản ghi client được ghi nhớ có ID riêng | Không thể thu hồi chính xác một client |
| **Mục đích** | Giảm lời nhắc ở lần đăng nhập thường lệ | Dùng marker thay thế step-up khi đổi MFA hoặc tạo API key |
| **Mức xác thực trước khi cấp** | MFA đã xác minh theo chính sách lúc đăng ký | Tạo marker từ luồng recovery yếu rồi mặc định được tin cậy lâu dài |
| **Thời hạn** | Thời điểm tạo, hết hạn tuyệt đối, tùy chọn hạn không sử dụng | Miễn lời nhắc vô thời hạn |
| **Trạng thái và thế hệ bảo mật** | Active/revoked; phiên bản chính sách bảo mật tài khoản | Sau thay MFA hoặc báo mất máy, marker cũ vẫn được chấp nhận |
| **Tín hiệu rủi ro hiện tại** | Tài khoản có dấu hiệu bị chiếm hoặc môi trường đáng ngờ | Tin tưởng mù quáng marker trong sự cố |

Không nhất thiết gói tất cả những trường này vào cookie. Một kiến trúc dễ quản lý là **cookie chỉ mang token ngẫu nhiên khó đoán**, còn ràng buộc thực sự nằm trong bản ghi có thể kiểm tra và thu hồi phía máy chủ.

### “Ràng buộc trình duyệt” mạnh đến đâu?

Với cookie thông thường, trình duyệt được nhận ra chủ yếu bằng việc **nó giữ giá trị cookie**. Nếu người khác sao chép được cookie còn hợp lệ, dịch vụ có thể khó phân biệt đó là browser gốc. Đây là **dấu hiệu sở hữu bearer token**, không phải ràng buộc mật mã không thể chuyển.

Các tín hiệu như IP, User-Agent, múi giờ hoặc kích thước màn hình có thể hỗ trợ đánh giá bất thường, nhưng:

- IP đổi hợp lệ khi người dùng chuyển mạng, dùng VPN hoặc mạng di động.
- User-Agent và nhiều thuộc tính trình duyệt có thể trùng nhau hoặc bị làm giả.
- Browser fingerprint có thể gây vấn đề riêng tư và phân biệt sai người dùng.
- Ràng buộc cứng vào các đặc điểm ấy có thể gây khóa nhầm mà vẫn không chống được kẻ tấn công có quyền cao trên thiết bị.

Nếu mức bảo đảm đòi **chứng minh kiểm soát thiết bị bằng mật mã**, cần đánh giá cơ chế khóa và bằng chứng phù hợp được hỗ trợ trong kiến trúc. **Cookie ghi nhớ thông thường không tự biến thành passkey hoặc sender-constrained credential.**

## 4. Thiết kế cookie và bản ghi phía máy chủ

### 4.1. Cookie minh họa

```http
Set-Cookie: __Host-remember_mfa=<opaque-random-token>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=<policy-seconds>
```

Đây là **mẫu cú pháp**, không phải giá trị có thể sử dụng trực tiếp. Khi áp dụng tiền tố `__Host-`, trình duyệt hỗ trợ yêu cầu `Secure`, `Path=/` và **không có thuộc tính `Domain`**. Cookie phải được cấp qua HTTPS. Các thuộc tính:

| Cơ chế | Tác dụng | Giới hạn |
| --- | --- | --- |
| `Secure` | Chỉ gửi cookie trên kết nối an toàn theo hành vi trình duyệt | Không ngăn mã độc tại endpoint |
| `HttpOnly` | Script web thông thường không đọc trực tiếp được cookie | XSS có thể gây hành động trong ngữ cảnh hợp lệ và không chống được mọi extension/malware |
| `SameSite=Lax` hoặc `Strict` | Giảm một số cách gửi cookie trong ngữ cảnh cross-site | Không thay thế toàn bộ biện pháp CSRF hoặc chống XSS |
| Host-only cookie, tiền tố `__Host-` | Hạn chế phạm vi và một số nguy cơ tác động từ subdomain | Không tạo ràng buộc vật lý với laptop |
| `Max-Age`/`Expires` | Giới hạn việc client giữ/gửi cookie | Máy chủ **vẫn phải** cưỡng chế hạn dùng và thu hồi |

Không đặt marker vào **URL/query string**, analytics, log hoặc ticket; đây là giá trị có thể làm giảm yêu cầu MFA nếu bị lộ. Không để nó được đọc tự do bởi script khi không cần thiết.

### 4.2. Mẫu bản ghi máy chủ

```yaml
# Mô hình dữ liệu khái niệm; KHÔNG phải cấu hình của sản phẩm cụ thể
record_id: remember-842
account_id: account-A
tenant_id: organization-X
issuer_scope: identity-service-Z
client_label: "Laptop cá nhân"
token_verifier: "<protected-token-verification-value>"
issued_after: "verified-mfa-event-id"
issued_at: "server-time"
last_valid_use_at: "server-time"
absolute_expires_at: "server-time"
idle_expires_at: "optional-server-time"
allowed_purpose: "low-risk-mfa-prompt-reduction"
account_security_version: "current-policy-generation"
revoked_at: null
revocation_reason: null
```

Các tên trường là minh họa; không ghi token gốc vào `token_verifier`. Một lựa chọn là cấp **token ngẫu nhiên đủ entropy**, lưu phía máy chủ giá trị băm/dẫn xuất được bảo vệ để so sánh, giữ bản gốc chỉ ở cookie. Khóa bí mật dùng cho HMAC khi áp dụng cũng phải được bảo vệ. Giá trị `client_label` chỉ để người dùng nhận diện, **không phải bằng chứng thiết bị đáng tin**.

### 4.3. Một marker khác một session ID

Không nên sử dụng **cùng một bí mật** làm cả session ID lẫn remembered-browser token. Hai loại có vòng đời và quyền khác nhau:

- Session ID cho phép sử dụng phiên hiện tại; bị đánh cắp có thể dẫn tới chiếm phiên.
- Remembered-browser marker chỉ được kiểm tra **trong quy trình xác thực** để quyết định có hỏi lại yếu tố bổ sung không.
- Việc đăng xuất có thể hủy session mà **không hủy marker**, hoặc hủy cả hai nếu người dùng chọn “Quên thiết bị này”; phải quy định rõ.

Nếu marker một mình có thể mở tài khoản mà không cần bằng chứng xác thực khác, nó thực chất đã trở thành **credential đăng nhập**, không còn là một lựa chọn giảm lời nhắc MFA đơn thuần. Khi đó mô hình bảo vệ và đánh giá phải thay đổi tương ứng.

## 5. Quy trình quyết định ở lần đăng nhập tiếp theo

Giả sử người dùng đăng nhập tài khoản A với một phương thức chính được phép. Sau đó trình duyệt gửi thêm cookie ghi nhớ.

```text
1. Xác minh bước đăng nhập bắt buộc và xác định account A.
2. Đọc cookie ghi nhớ, tra bản ghi phía máy chủ.
3. Kiểm tra marker còn hiệu lực, chưa thu hồi, đúng account/tenant/RP.
4. Kiểm tra hạn dùng tuyệt đối, hạn không hoạt động và phiên bản bảo mật.
5. Xem hành động đăng nhập và mức rủi ro hiện tại có cho phép giảm lời nhắc MFA không.
6. Nếu mọi điều kiện đạt:
       chỉ áp dụng sự giảm lời nhắc mà chính sách cho phép;
       ghi chính xác mức/phương thức thực sự được kiểm tra.
   Ngược lại:
       yêu cầu MFA bình thường hoặc từ chối theo rủi ro.
7. Chỉ tạo session khi toàn bộ điều kiện xác thực và phân quyền đạt.
```

**Điểm tinh tế:** nếu lần đăng nhập mới chỉ kiểm tra mật khẩu và marker được phép bỏ qua một lời nhắc OTP, không được tùy tiện tuyên bố rằng người dùng vừa thực hiện **một lần MFA mới đạt cùng mức bảo đảm với khóa FIDO2**. Mức bảo đảm, yêu cầu xác thực lại và tuyên bố gửi tới ứng dụng liên kết phải phản ánh chính sách thực tế.

### Ma trận quyết định ví dụ

| Điều kiện tại thời điểm đăng nhập | Có thể giảm lời nhắc MFA? | Ghi chú |
| --- | --- | --- |
| Marker hợp lệ, account đúng, rủi ro thấp, chính sách cho phép | **Có thể** | Không tự miễn kiểm tra mật khẩu/bằng chứng chính |
| Marker của tài khoản A được gửi trong luồng tài khoản B | **Không** | Bắt buộc ràng buộc account |
| Marker hết hạn hoặc bị thu hồi | **Không** | Không “khôi phục” bản ghi chỉ vì client vẫn có cookie |
| Dùng trình duyệt lạ không có marker | **Không theo cơ chế ghi nhớ** | Thực hiện MFA theo chính sách thông thường |
| Đổi email khôi phục, gỡ passkey, tạo API key đặc quyền | **Không thay thế step-up** | Cần xác thực đủ mạnh và đủ mới theo hành động |
| Có tín hiệu chiếm tài khoản/thiết bị | **Không hoặc cần kiểm tra bổ sung** | Có thể thu hồi marker và phiên |
| Tài khoản thuộc nhóm cấm ghi nhớ, ví dụ một số quyền quản trị | **Không** | Ngay cả khi cookie đã tồn tại từ trước |
| IdP đã ghi nhớ browser, RP có yêu cầu mức bảo đảm cao hơn | **Không tự động** | RP kiểm tra kết quả liên kết và policy của mình |

Không nên triển khai logic bằng một cờ `remembered=true` do browser tự khai trong JSON. Trạng thái phải được **kiểm tra từ chứng cứ có bảo vệ và bản ghi đáng tin**.

## 6. Thời hạn: ba đồng hồ phải tách biệt

Với remembered browser, tối thiểu cần phân biệt:

| Đồng hồ | Bắt đầu | Câu hỏi |
| --- | --- | --- |
| **Absolute lifetime của marker** | Từ lúc cấp marker | Qua mốc này có còn được dùng để giảm MFA không? |
| **Inactivity lifetime của marker** (nếu áp dụng) | Từ lần sử dụng hợp lệ được tính theo chính sách | Marker lâu không dùng có bị hết hiệu lực sớm không? |
| **Authentication freshness** | Từ lần xác thực thực sự đạt mức yêu cầu | Người dùng có cần xác thực lại cho hành động hiện tại không? |

Thêm vào đó là **idle timeout và absolute timeout của phiên đăng nhập**, hoàn toàn có thể khác hạn dùng của marker.

### Ví dụ thời gian

Một chính sách thử nghiệm có thể chọn **hạn tuyệt đối 14 ngày** và **hạn không dùng 7 ngày** cho marker của tài khoản thường; thao tác thay MFA vẫn yêu cầu xác thực lại theo chính sách. Hai con số chỉ **minh họa**, **không phải khuyến nghị chuẩn áp dụng cho mọi dịch vụ**.

```text
Ngày 01   Người dùng hoàn tất MFA, chọn ghi nhớ.
Ngày 05   Đăng nhập lại; marker hợp lệ nếu đủ các điều kiện khác.
Ngày 09   Marker có thể vẫn hợp lệ theo hạn tuyệt đối
          và mốc hoạt động gần nhất, tùy quy tắc inactivity.
Ngày 15   Marker không được dùng vì đã vượt hạn tuyệt đối.
```

Thậm chí ngay **ngày 05**, nếu người dùng muốn xóa passkey hoặc đổi quyền quản trị, vẫn có thể cần **step-up**. Hạn 14 ngày của marker không có nghĩa MFA ngày 01 được coi là mới cho mọi thao tác đến ngày 14.

### 6.1. Không làm mới vô hạn

Nếu mỗi lần nhận cookie, dịch vụ đặt `absolute_expires_at = now + 14 ngày`, người dùng hoặc kẻ chiếm marker có thể duy trì ngoại lệ rất lâu. Đây không còn là **hạn tuyệt đối**.

Quy tắc tốt hơn:

- **Absolute expiry cố định** từ lúc cấp, không kéo dài chỉ vì sử dụng thường lệ.
- Nếu có **idle expiry**, chỉ cập nhật theo một loại hoạt động đã định nghĩa, không nhờ mọi request nền.
- **Gia hạn hoặc cấp marker mới** phải dựa trên sự kiện xác thực lại đáp ứng chính sách và sự đồng ý/điều kiện phù hợp.
- Ngưỡng ngắn hơn hoặc **không cho ghi nhớ** ở tài khoản/hành động rủi ro cao.

Không có một ngưỡng số ngày cố định bảo đảm an toàn cho mọi hệ thống. Cần cân bằng rủi ro, khả năng sử dụng, quy định và mức/thuộc tính xác thực bắt buộc.

### 6.2. Hết hạn thực thi phía dịch vụ

Xóa cookie khi `Max-Age` hết hạn giúp browser ngừng gửi nó. Nhưng thời gian phía browser có thể không được tin như nguồn quyết định. Khi nhận token, verifier phải đối chiếu **thời điểm hết hạn do máy chủ lưu**, cả khi token vẫn xuất hiện từ browser đã bị can thiệp.

Tương tự, **xóa cookie ở máy người dùng không thu hồi bản sao đã bị lấy**. Cần trạng thái thu hồi server-side.

## 7. Thu hồi: hủy sự tin cậy tại nguồn xác minh

Một bản ghi ghi nhớ cần có trạng thái như:

```mermaid
stateDiagram-v2
    [*] --> Pending: Bắt đầu đăng ký
    Pending --> Active: Xác thực đủ mạnh và đồng ý
    Pending --> Cancelled: Hủy hoặc không đạt
    Active --> Expired: Hết hạn theo máy chủ
    Active --> Revoked: Người dùng/chính sách/ứng cứu
    Active --> Active: Dùng hợp lệ trong scope
    Expired --> [*]
    Revoked --> [*]
    Cancelled --> [*]
```

**Revoked** hoặc **Expired** là trạng thái không còn được phép sử dụng. Khi muốn ghi nhớ lại, phải tạo **bản ghi/token mới** qua luồng đủ điều kiện; không chỉ đổi nhãn của token cũ đã nghi lộ thành `Active`.

### Các sự kiện nên thu hồi hoặc đánh giá thu hồi

| Sự kiện | Hành động tương ứng |
| --- | --- |
| Người dùng chọn **“Quên trình duyệt này”** | Thu hồi bản ghi tương ứng ở verifier, xóa cookie phía client nếu có thể |
| Người dùng chọn **“Quên tất cả trình duyệt”** | Thu hồi mọi remembered-browser record nằm trong phạm vi tài khoản/tenant |
| Mất hoặc bị đánh cắp máy | Thu hồi marker liên quan và đánh giá phiên/credential trên thiết bị |
| Có dấu hiệu cookie marker bị lộ | Thu hồi marker/token family bị nghi lộ; điều tra nguồn rò rỉ |
| Đổi mật khẩu hoặc phương thức MFA | Theo chính sách, thu hồi hoặc yêu cầu thiết lập lại marker, nhất là sau sự cố |
| Người dùng bị khóa hoặc chấm dứt quyền | Chặn đăng nhập, thu hồi marker/phiên/tokens trong phạm vi |
| Chính sách không còn cho ghi nhớ tài khoản đặc quyền | Không chấp nhận marker cũ chỉ vì nó chưa hết TTL |
| Phát hiện dùng marker bất thường | Tăng kiểm tra, tạm chặn hoặc thu hồi theo mức rủi ro |
| Thu hồi quyền hoặc chuyển tenant | Marker không được sử dụng ngoài account/tenant và phiên bản policy phù hợp |

Không phải mọi lần đổi mật khẩu đều bắt buộc thu hồi theo cùng một cách cho mọi dịch vụ; điều đó phải được **quy định rõ**. Nhưng trong sự cố chiếm tài khoản, chỉ đổi mật khẩu mà giữ marker và phiên đáng ngờ có thể không cắt hết đường truy cập.

### Hai cách thu hồi ở phía máy chủ

**Theo từng bản ghi:** đánh dấu record `revoked_at`, `status`, hoặc xóa khả năng xác minh token. Có thể cho phép người dùng xem danh sách browser tin cậy và hủy đúng một mục.

**Theo thế hệ bảo mật của tài khoản:** gắn marker với một `security_version` hoặc mốc thay đổi lớn. Khi cần vô hiệu toàn bộ dấu hiệu cũ, tăng phiên bản và yêu cầu so khớp trên mỗi lần dùng. Cách này tiện cho ứng cứu hàng loạt nhưng không thay thế việc thu hồi từng bản ghi khi cần.

Dù chọn cách nào, **nơi quyết định miễn MFA phải kiểm tra trạng thái hiện tại**, không chỉ giải mã một cookie có chữ ký rồi bỏ qua danh sách thu hồi.

### Lưu ý về token tự chứa

Nếu marker là một token tự chứa chỉ được kiểm tra chữ ký và `exp`, dịch vụ có thể **không thu hồi được ngay một marker riêng lẻ** nếu không bổ sung trạng thái kiểm tra hoặc cơ chế tương đương. Vì vậy với chức năng có yêu cầu **thu hồi tức thời**, token dạng opaque gắn record máy chủ hoặc thiết kế kiểm tra trạng thái thường thuận tiện hơn.

Khi có cache và nhiều nút xác minh, cần định nghĩa **độ trễ thu hồi chấp nhận được**, nhất là tài khoản đặc quyền. Nếu hệ thống tuyên bố “thu hồi ngay”, các API/điểm kiểm tra liên quan phải có bằng chứng không tiếp tục chấp nhận marker cũ qua cache quá hạn.

## 8. Ghi nhớ trình duyệt, đăng xuất và các loại phiên

**Đăng xuất** và **quên trình duyệt** là hai thao tác khác nhau:

```text
Logout:
  Kết thúc phiên ứng dụng đang dùng.
  Marker ghi nhớ có thể còn theo chính sách minh bạch.

Forget this browser:
  Thu hồi marker của client đã ghi nhớ.
  Có thể đồng thời kết thúc phiên hiện tại nếu chính sách yêu cầu.

Report lost/stolen device:
  Thu hồi marker và đánh giá tất cả credential, session, refresh token
  và quyền truy cập gắn với thiết bị theo rủi ro.
```

Hệ thống nên giải thích rõ cho người dùng **“Đăng xuất” có giữ trạng thái ghi nhớ hay không** và cung cấp cách loại bỏ trạng thái ấy. Trên máy dùng chung, nên hạn chế hoặc không cung cấp lựa chọn ghi nhớ.

### Phiên và token không tự mất hiệu lực khi marker bị thu hồi

Giả sử người dùng đã có cookie phiên `S` và một marker ghi nhớ `R`. Thu hồi `R` có thể ngăn lần đăng nhập sau được miễn MFA, nhưng không tự hủy `S`. Nếu máy bị mất hoặc có dấu hiệu chiếm tài khoản, cần xem xét:

- Session cookies/IDs còn sống.
- Refresh tokens có thể xin access token mới.
- Access tokens đã cấp và thời điểm hết hạn/khả năng thu hồi.
- Trình xác thực MFA và passkeys đã đăng ký.
- Các phiên riêng của những ứng dụng liên kết.

**Quản lý marker, quản lý credential và quản lý phiên là ba sổ cái bảo mật khác nhau.** Runbook sự cố phải chỉ ra rõ loại nào được thu hồi.

## 9. Trong đăng nhập liên kết: IdP nhớ browser, RP tin điều gì?

Một người có thể đăng nhập ứng dụng A qua **Identity Provider (IdP)**. IdP lưu cookie ghi nhớ browser để quyết định có yêu cầu MFA ở lần xác thực sau không; ứng dụng A (**Relying Party — RP**) nhận kết quả xác thực liên kết.

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"Đăng nhập"| IDP["IdP: xác thực và kiểm tra remembered browser"]
    IDP -->|"Kết quả liên kết đã bảo vệ"| RP1["Ứng dụng A / RP"]
    IDP -->|"Kết quả liên kết đã bảo vệ"| RP2["Ứng dụng B / RP"]
    RP1 -->|"Phiên ứng dụng A"| B
    RP2 -->|"Phiên ứng dụng B"| B
```

Cần tách rõ:

1. **IdP quyết định** việc ghi nhớ client có cho phép giảm lời nhắc MFA trong IdP hay không.
2. **RP quyết định** có chấp nhận mức, phương thức và độ mới xác thực mà IdP báo cáo cho **tài nguyên của mình** hay không.
3. Mỗi RP có thể giữ **phiên riêng**, không tự biến mất khi IdP xóa marker.

### OIDC: tránh khẳng định sai về lần MFA mới

Trong OpenID Connect có những claim/tham số liên quan:

| Trường | Ý nghĩa sử dụng |
| --- | --- |
| `auth_time` | Thời điểm người dùng được xác thực tại OP theo ngữ nghĩa OIDC |
| `acr` | Lớp/ngữ cảnh xác thực được OP báo cáo theo thỏa thuận |
| `amr` | Những phương thức xác thực được báo cáo, nếu có |
| `max_age` | Yêu cầu độ mới tối đa của xác thực từ phía client/RP |
| `prompt=login` | Yêu cầu OP xác thực lại theo ngữ nghĩa giao thức |

Nếu IdP chỉ dùng marker để bỏ qua lời nhắc MFA, **không được tự báo rằng một yếu tố MFA mới đã được thực hiện** nếu thực tế không có. RP cần kiểm tra **claims đã xác minh và ý nghĩa hợp đồng với IdP**, nhất là với tài nguyên yêu cầu phishing-resistant MFA hoặc xác thực rất gần đây.

Phát một ID token mới **không làm thời điểm xác thực MFA cũ trở nên mới**. `iat` (thời điểm phát token) không thể tùy tiện thay `auth_time`. Tương tự, RP gửi `acr_values` mong muốn không có nghĩa mức ấy đã đạt; phải kiểm chứng kết quả thực tế.

### IdP thu hồi marker có tự đăng xuất các RP không?

**Không mặc nhiên.** Việc IdP không còn nhớ browser ảnh hưởng những quyết định xác thực ở IdP trong tương lai, còn phiên A/B đã cấp có thể tiếp tục theo chính sách RP. Nếu có yêu cầu cắt quyền ngay khi xảy ra sự cố, phải dùng cơ chế logout/revocation liên kết phù hợp hoặc thu hồi riêng các phiên RP.

## 10. Step-up và quyền đặc biệt không được dùng marker thay thế

Một tài khoản có thể được giảm lời nhắc MFA khi đăng nhập thông thường nhưng vẫn cần bằng chứng mới cho hành động nhạy cảm.

### Ví dụ chính sách phân tầng

| Hành động | Có thể dùng trạng thái ghi nhớ? | Kiểm tra bắt buộc |
| --- | --- | --- |
| Đăng nhập lại ở mức rủi ro thấp | Có thể, nếu chính sách cho phép | Bước xác thực còn lại, account/scope, hạn dùng, trạng thái và rủi ro |
| Xem thông tin thông thường | Không phải điều kiện quyền | Session và authorization hợp lệ |
| Đổi mật khẩu hoặc email khôi phục | Không thay step-up | Xác thực lại đủ mới, đúng mức và đúng account |
| Thêm/gỡ passkey hoặc OTP | Không thay step-up | Kiểm soát đăng ký yếu tố, scope và cảnh báo |
| Tạo khóa API đặc quyền | Không nếu chính sách đòi phishing-resistant | Bằng chứng xác thực đạt mức/độ mới và kiểm tra quyền |
| Giao dịch rủi ro cao | Không thay phê duyệt giao dịch | Kiểm tra dữ liệu và ý định cho đúng hành động |

Một marker từng được cấp sau MFA mạnh **không phải chứng cứ rằng người dùng vừa chạm khóa bảo mật hoặc vừa xác minh sinh trắc**. Không được lấy `remember_mfa=true` để tạo một `auth_time` mới hoặc nâng mức ACR mà không có quy trình xác minh thật sự.

Hệ thống phải cưỡng chế điều này tại **backend/API**, không chỉ ẩn nút khi người dùng chưa step-up.

## 11. Những đường tấn công chính

| Kịch bản | Hệ quả | Phòng vệ |
| --- | --- | --- |
| Mật khẩu bị lộ và cookie ghi nhớ cũng bị sao chép | Kẻ tấn công có thể cố vượt qua lời nhắc MFA theo chính sách | Bảo vệ marker, giám sát, thu hồi, áp MFA lại khi rủi ro tăng |
| Marker bị lấy qua malware/extension hoặc dữ liệu profile | Một client khác có thể bị xem là đã được ghi nhớ | Quản trị endpoint, hạn dùng, kiểm tra rủi ro, không xem cookie là device binding mạnh |
| XSS trong dịch vụ | Có thể lạm dụng phiên hoặc các hành động browser được phép | Chống XSS, `HttpOnly` phù hợp, step-up cho thao tác nhạy cảm |
| CSRF trong luồng bật ghi nhớ | Trình duyệt bị khiến bật chính sách không đúng ý định | Bảo vệ hành động đổi trạng thái, kiểm tra ngữ cảnh và yêu cầu xác thực đủ mới |
| Marker tài khoản A dùng cho B | Giảm MFA sai tài khoản | Ràng buộc account và tenant tại verifier |
| Cookie thiếu giới hạn host/domain | Subdomain có thể làm tăng bề mặt tác động cookie | Host-only, tiền tố `__Host-` khi phù hợp, HTTPS |
| Marker sống vô hạn do sliding expiry | Bypass tồn tại lâu hơn kỳ vọng | Absolute TTL không gia hạn tự động, re-enroll qua xác thực mới |
| Marker bị thu hồi nhưng cache chưa cập nhật | Lời nhắc MFA vẫn bị bỏ qua | Kiểm tra hiệu lực/revocation, thiết kế nhất quán và đo độ trễ |
| Client mạo danh User-Agent/IP cũ | Vượt qua điều kiện nhận diện yếu | Không dựa chỉ vào fingerprint/IP; yêu cầu bằng chứng có bảo vệ |
| Mất laptop, chỉ xóa browser khỏi UI | Session/refresh token vẫn có thể hoạt động | Thu hồi marker **và** xử lý phiên/credential liên quan |
| Luồng khôi phục yếu tự bật ghi nhớ | Tạo trạng thái miễn MFA sau recovery chưa đủ mạnh | Chỉ cấp marker sau xác thực đạt chính sách, có kiểm tra rủi ro |
| IdP giảm prompt nhưng RP vẫn cần mức cao | RP chấp nhận mức không đủ | Kiểm chứng ACR/AMR/auth_time theo hợp đồng, yêu cầu step-up khi cần |

**Không có một cookie flag nào chặn được mọi cách chiếm phiên hoặc chiếm thiết bị.** Thuộc tính cookie, cấu trúc token, bảo vệ ứng dụng, endpoint và quy trình recovery phải bổ trợ nhau.

## 12. Quy trình thu hồi khi có sự cố

Giả sử người dùng báo mất máy tính từng được ghi nhớ:

1. **Xác định đúng tài khoản và client đăng ký:** dựa vào record ID, thời điểm tạo, mô tả và tín hiệu liên quan; không yêu cầu người dùng gửi cookie/token qua email.
2. **Xác minh quyền yêu cầu qua kênh phù hợp:** nhất là nếu sự cố có dấu hiệu chiếm tài khoản.
3. **Thu hồi marker tại verifier**; nếu token có thể đã bị lộ, không chỉ xóa cookie trên máy cũ.
4. **Đánh giá các phiên, refresh tokens và access tokens** của thiết bị/ứng dụng theo phạm vi rủi ro; thu hồi nếu cần.
5. **Kiểm tra trình xác thực đã đăng ký:** passkey, TOTP, push, thiết bị đồng bộ, recovery codes và những thay đổi trái phép.
6. **Xử lý nguyên nhân:** thiết bị thất lạc, malware, extension, XSS, log hoặc dịch vụ bên thứ ba làm lộ dữ liệu.
7. **Cho xác thực lại an toàn** sau khi xử lý rủi ro; không tự cấp marker mới như một phần của recovery yếu.
8. **Xác minh hiệu lực thu hồi:** token cũ không còn được dùng để giảm MFA; các phiên cần chấm dứt thực sự bị từ chối.
9. **Ghi audit và thông báo** theo chính sách, tránh lưu giá trị bí mật hoặc thông tin thiết bị vượt nhu cầu.

### Thu hồi “một browser” và “tất cả browser”

Hai thao tác có ảnh hưởng khác nhau:

- **Một browser:** ít gián đoạn hơn, phù hợp khi người dùng nhận diện được mục cụ thể và không nghi chiếm toàn tài khoản.
- **Tất cả browser:** cần khi không biết marker nào bị lộ, khi cơ chế cấp phát bị xâm phạm hoặc theo quy tắc xử lý thay đổi bảo mật nghiêm trọng.

Với tài khoản đặc quyền, tổ chức có thể **không cho ghi nhớ ngay từ đầu** để giảm diện tích quản trị và rủi ro bypass.

## 13. Chính sách mẫu ở mức khái niệm

```yaml
# Ví dụ chính sách độc lập sản phẩm; KHÔNG phải cấu hình dùng trực tiếp
remembered_browser_policy:
  default: disabled_for_privileged_accounts
  eligibility:
    require_successful_approved_mfa: true
    require_explicit_opt_in: true
    deny_when_account_risk_high: true
    avoid_shared_or_public_devices: true
  binding:
    require_account_and_tenant_match: true
    require_service_scope_match: true
    purpose: low_risk_login_prompt_reduction_only
    server_side_verification: true
  lifetime:
    absolute_limit_days: 14   # minh họa, không phải ngưỡng chuẩn
    idle_limit_days: 7        # tùy chọn minh họa
    renew_only_after_fresh_approved_authentication: true
  revocation:
    allow_individual_and_all_clients: true
    revoke_on_confirmed_compromise: true
    reassess_on_password_or_mfa_change: true
    enforce_current_account_policy: true
  privilege:
    cannot_satisfy_sensitive_step_up: true
    never_grant_session_by_marker_alone: true
  audit:
    record_issue_use_expire_and_revoke: true
    never_log_raw_marker_or_session_tokens: true
```

Giá trị `14` và `7` chỉ phục vụ **minh họa cách tách thời hạn**, không được coi là thông số mặc định an toàn cho mọi ứng dụng. Hãy điều chỉnh theo chính sách tổ chức, yêu cầu pháp lý/tiêu chuẩn và mô hình rủi ro.

### Các quyết định phải được cưỡng chế phía đáng tin

```text
allow_prompt_reduction =
    marker_is_valid_and_not_revoked
    AND marker_matches_account_tenant_and_service
    AND marker_is_within_absolute_and_idle_limits
    AND account_security_version_is_current
    AND policy_allows_remembering_for_this_user_and_login
    AND current_risk_does_not_require_full_mfa

Sau khi kiểm tra:
    - Nếu đúng: giảm prompt CHỈ trong phạm vi chính sách đã cho phép.
    - Nếu sai: thực hiện xác thực bình thường hoặc chặn theo rủi ro.
    - Luôn kiểm tra quyền và mức xác thực của các hành động tiếp theo.
```

Một cấu hình YAML hoặc một checkbox trong dashboard **không chứng minh được** verifier đang thực thi những điều kiện ấy. Phải kiểm thử phản hồi thật của hệ thống.

## 14. Kiểm thử từ góc nhìn phòng thủ

Thử nghiệm chỉ dùng **tài khoản, trình duyệt và token thử được phép**. Không sao chép cookie của người dùng thật để kiểm tra.

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Chọn ghi nhớ trước khi MFA hoàn tất | Không được cấp marker hoạt động |
| Hoàn tất MFA và opt-in hợp lệ | Cấp marker có scope, hạn dùng, trạng thái và record kiểm toán |
| Đăng nhập lần sau bằng cùng browser, account đúng, rủi ro thấp | Chỉ giảm lời nhắc trong phạm vi chính sách cho phép |
| Dùng marker của A cho account B hoặc tenant khác | Không được giảm MFA |
| Dùng marker ngoài dịch vụ/IdP được cấp | Không được áp trust ngoài scope |
| Dùng marker hết hạn tuyệt đối | Bị từ chối dù client vẫn còn cookie |
| Tạo request liên tục sau hạn tuyệt đối | Không thể kéo dài marker vô hạn |
| Marker không dùng vượt inactivity limit | Bị hết hiệu lực theo quy tắc đã công bố |
| Người dùng chọn “Quên browser” | Server từ chối marker cũ; kiểm chứng không chỉ xóa UI |
| Thu hồi tất cả browser | Không còn marker cũ nào giảm MFA cho account |
| Đổi MFA khi chính sách yêu cầu thu hồi marker | Marker cũ không được tiếp tục dùng |
| Đăng xuất khỏi phiên hiện tại | Hủy phiên đúng; marker xử lý theo tùy chọn và chính sách minh bạch |
| Phiên/token bị thu hồi nhưng marker còn | Marker không tự hồi sinh phiên đã thu hồi |
| Browser ghi nhớ cố thay mật khẩu/gỡ FIDO2 | Vẫn bị yêu cầu step-up đủ mạnh và đủ mới |
| Account đặc quyền có marker tồn tại từ trước | Không được miễn yêu cầu nếu chính sách mới cấm ghi nhớ |
| Marker bị thu hồi khi nhiều máy chủ đang xử lý | Không được tiếp tục dùng vượt giới hạn nhất quán/thu hồi đã công bố |
| IdP trả token mới nhưng không có MFA mới | RP không tự nhận `iat` là thời điểm MFA và không suy mức quá khả năng |
| Cookie/token xuất hiện trong log, telemetry hoặc support ticket | Kiểm thử phát hiện và xử lý rò rỉ; không để raw secrets được lưu |

### Kiểm thử cạnh tranh và đồng bộ trạng thái

Đặc biệt với hệ thống nhiều nút:

- Thu hồi record trong lúc request đang thực hiện có làm lời nhắc bị bỏ qua ngoài chính sách không?
- Cập nhật `security_version` có được mọi điểm xác minh kiểm tra không?
- Thao tác cấp/gia hạn marker có tự tạo hai bản ghi ngoài dự kiến khi retry không?
- Thiết bị offline lâu ngày quay lại có còn dùng marker đã hết hạn hoặc đã thu hồi không?

Yêu cầu về **tính nhất quán và thời điểm hiệu lực thu hồi** cần rõ ràng; không nên chỉ test trên một máy chủ ở môi trường phát triển.

## 15. Khả năng tiếp cận, tính minh bạch và quyền riêng tư

Ghi nhớ browser có thể giúp người dùng giảm số lần thực hiện các thao tác MFA khó khăn, nhưng không nên là **cách duy nhất** để họ đăng nhập thuận tiện.

Thiết kế nên:

- Thông báo rõ **thiết bị nào được ghi nhớ, trong bao lâu và điều gì vẫn cần MFA**.
- Hạn chế ghi nhớ ở máy công cộng hoặc dùng chung; tránh mặc định bật khi người dùng không nhận biết.
- Cung cấp giao diện **xem, đổi tên và thu hồi** những client được ghi nhớ, có thể kèm thời điểm tạo/sử dụng và mô tả gần đúng.
- Không buộc người dùng tiết lộ tình trạng sức khỏe hoặc dữ liệu cá nhân nhạy cảm để nhận phương thức MFA thay thế.
- Cho phép phương thức xác thực mạnh khác đủ bảo đảm nếu người dùng không thể dùng một dạng sinh trắc.
- Không dùng fingerprinting xâm lấn vượt quá mục đích đã công bố; giới hạn retention, quyền truy cập và theo quy định riêng tư.

Một nhãn kiểu “Chrome trên Windows” **có thể không chính xác**, vì lấy từ metadata có thể bị giả hoặc thay đổi. Hiển thị nó để người dùng dễ nhận diện, không trình bày như chứng nhận thiết bị vật lý.

## 16. Những sai lầm thường gặp

| Ngộ nhận hoặc lỗi thiết kế | Hệ quả | Cách hiểu đúng |
| --- | --- | --- |
| “Ghi nhớ browser chính là MFA” | Tin một bearer cookie như yếu tố độc lập | Nó là quyết định giảm challenge theo chính sách |
| Marker dùng thay password và session token | Trở thành credential đăng nhập không được bảo vệ tương xứng | Phân tách purpose và quyền của từng token |
| Không ràng buộc account/tenant | Trạng thái tin cậy bị áp chéo | Kiểm tra ràng buộc tại verifier |
| IP/User-Agent giống nhau nên chắc là cùng máy | Sai lệch, dễ giả và gây khóa nhầm | Chỉ dùng làm tín hiệu rủi ro |
| Mỗi lần sử dụng gia hạn absolute TTL | Miễn MFA kéo dài vô hạn | Hạn tuyệt đối cố định, gia hạn sau xác thực thích hợp |
| Chỉ dựa vào `Max-Age` phía browser | Marker sao chép vẫn có thể được gửi | Cưỡng chế hạn phía máy chủ |
| Xóa marker khỏi giao diện nhưng không vô hiệu tại verifier | Token cũ vẫn dùng được | Server-side revocation và hậu kiểm |
| Thu hồi marker là xong xử lý mất laptop | Session/refresh token vẫn sống | Đánh giá toàn bộ quyền truy cập liên quan |
| `HttpOnly` bảo vệ trước mọi malware | Endpoint bị chiếm có thể lạm dụng phiên | Phòng thủ nhiều lớp |
| Chọn remember trên máy dùng chung mà không cảnh báo | Người khác có thể hưởng lợi từ miễn prompt | Hạn chế, giải thích và có nút quên browser |
| IdP nhớ browser thì RP chắc đã MFA mới | Tuyên bố sai độ mới/mức bảo đảm | RP kiểm chứng `auth_time`, `acr`, `amr` theo thỏa thuận |
| Marker cho phép gỡ passkey | Đường hạ cấp bảo vệ | Step-up/action authorization riêng |

## 17. Bài tập tình huống

**Câu 1.** Người dùng bật “Ghi nhớ trình duyệt” ngay sau khi nhập mật khẩu nhưng trước khi hoàn thành MFA. Bản ghi có nên hoạt động không?

**Đáp án gợi ý:** Không. Chỉ cấp marker sau sự kiện xác thực đã được kiểm chứng và đáp ứng chính sách cho phép ghi nhớ.

**Câu 2.** Browser có cookie ghi nhớ của tài khoản A. Người dùng đăng nhập tài khoản B trên cùng browser. Có thể bỏ qua MFA cho B không?

**Đáp án gợi ý:** Không. Record phải ràng buộc với đúng account/tenant; sự có mặt của cookie không đủ.

**Câu 3.** Marker có hạn tuyệt đối 14 ngày, nhưng server mỗi lần dùng lại cộng thêm 14 ngày. Đây có phải hạn tuyệt đối?

**Đáp án gợi ý:** Không. Đó là gia hạn trượt, có thể kéo dài không giới hạn. Hạn tuyệt đối cần mốc cố định; gia hạn yêu cầu quy trình đăng ký/xác thực lại theo chính sách.

**Câu 4.** Người dùng bấm “Quên trình duyệt”, giao diện xóa cookie nhưng server vẫn chấp nhận một bản sao thử nghiệm của token cũ. Thu hồi đã hoàn tất chưa?

**Đáp án gợi ý:** Chưa. Verifier phải ngừng chấp nhận marker bị thu hồi, bất kể browser gửi lại giá trị gì.

**Câu 5.** Một tài khoản quản trị yêu cầu xác thực chống phishing mới trước khi tạo API key. Cookie ghi nhớ được cấp sau lần WebAuthn từ nhiều ngày trước có đủ không?

**Đáp án gợi ý:** Không mặc nhiên. Marker không chứng minh WebAuthn vừa diễn ra; backend phải kiểm tra mức, độ mới và quyền của hành động.

**Câu 6.** Người dùng mất laptop. Nhân viên hỗ trợ chỉ xóa remembered-browser record. Đã xử lý mọi quyền truy cập chưa?

**Đáp án gợi ý:** Chưa chắc. Cần đánh giá session, refresh/access tokens, passkey, các trình xác thực và ứng dụng đã đăng nhập trên laptop.

**Câu 7.** Tài khoản IdP đã thu hồi marker nhưng ứng dụng RP vẫn cho xem dashboard bằng cookie phiên cũ. Đây có mặc nhiên là lỗi thực thi MFA không?

**Đáp án gợi ý:** Không nhất thiết. IdP marker và phiên RP độc lập; phải đối chiếu yêu cầu logout/revocation của hệ thống rồi xử lý các phiên phù hợp.

**Câu 8.** Một IdP cấp ID token mới sau khi tin browser được ghi nhớ. RP dùng `iat` của token mới để tuyên bố người dùng vừa thực hiện FIDO2. Đúng không?

**Đáp án gợi ý:** Không. `iat` là thời điểm phát token; phải xác minh `auth_time`, mức/method thực tế và hợp đồng IdP–RP.

**Câu 9.** Hệ thống xem User-Agent và IP như hai bí mật bảo vệ marker. Vì sao chưa đủ?

**Đáp án gợi ý:** Chúng không phải bằng chứng mật mã độc lập, có thể thay đổi hoặc bị giả. Dùng như tín hiệu rủi ro, không thay cơ chế token/binding được bảo vệ.

**Câu 10.** Người dùng đăng xuất trên máy dùng chung và nghĩ rằng không còn được ghi nhớ. Nhưng lần đăng nhập sau không bị hỏi MFA. Cần sửa gì?

**Đáp án gợi ý:** Chính sách và giao diện phải giải thích sự khác biệt giữa logout và forget browser, đồng thời có khả năng thu hồi marker dễ dùng; máy dùng chung nên hạn chế ghi nhớ.

## 18. Checklist đánh giá triển khai

| Nhóm | Câu hỏi cần xác minh |
| --- | --- |
| **Ý nghĩa** | Remembered browser chỉ giảm prompt hay đã trở thành credential đăng nhập? |
| **Điều kiện cấp** | Có xác thực đạt chính sách và lựa chọn người dùng trước khi cấp không? |
| **Account/tenant** | Marker có bị áp chéo sang người hoặc tổ chức khác không? |
| **Service scope** | Tin cậy có giới hạn ở đúng IdP/RP được phép không? |
| **Purpose** | Marker có bị dùng thay step-up hoặc quyền quản trị không? |
| **Token** | Ngẫu nhiên đủ mạnh, cookie bảo vệ, không lộ trong URL/log không? |
| **Browser binding** | Có thừa nhận giới hạn của bearer cookie và IP/User-Agent không? |
| **TTL** | Absolute TTL, inactivity và renewal được định nghĩa và cưỡng chế phía server không? |
| **Thu hồi** | Có revoke từng record, toàn tài khoản và kiểm tra hiệu lực không? |
| **Phiên** | Logout, forget browser và thu hồi token có phân biệt rõ không? |
| **SSO** | IdP/RP phân vai, mức/độ mới thực tế được kiểm tra khi cần không? |
| **Rủi ro** | Có yêu cầu MFA lại khi mất máy, đổi yếu tố hoặc phát hiện bất thường không? |
| **Khả năng tiếp cận** | Người không thể dùng phương thức chính có đường thay thế đủ bảo đảm không? |
| **Audit** | Ghi thời điểm cấp/dùng/thu hồi mà không giữ bí mật thô không? |
| **Kiểm thử** | Có thử chéo account, hết hạn, bản sao token, thu hồi, API và cache không? |

## 19. Ghi nhớ

1. **Ghi nhớ trình duyệt là một ngoại lệ theo ngữ cảnh đối với lời nhắc MFA**, không mặc nhiên là một yếu tố MFA mới hoặc một phiên đăng nhập.
2. **Chỉ cấp marker sau xác thực đạt chính sách**, có kiểm soát ý định người dùng và tình trạng rủi ro.
3. **Ràng buộc account, tenant, dịch vụ, mục đích và thời hạn** ở phía đáng tin, không tin một cờ do browser tự khai.
4. **Cookie thông thường có thể bị sao chép**; IP và User-Agent không thay được ràng buộc thiết bị bằng mật mã.
5. **Hạn tuyệt đối phải thật sự tuyệt đối**, không gia hạn vô thời hạn theo mỗi lượt sử dụng. Hạn của marker khác hạn phiên và độ mới xác thực.
6. **Thu hồi phải có hiệu lực tại verifier**. Xóa cookie hoặc ẩn browser khỏi UI không làm mất hiệu lực một bản sao marker ở nơi khác.
7. **Thu hồi marker không tự thu hồi phiên, refresh token hay passkey**. Khi có sự cố, phải kiểm tra toàn bộ đường truy cập liên quan.
8. **IdP và RP có vòng đời riêng**; ghi nhớ browser tại IdP không chứng minh RP vừa nhận một lần MFA mới.
9. **Thao tác nhạy cảm vẫn cần mức/độ mới, step-up và authorization phù hợp**, dù browser được ghi nhớ.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): các khái niệm trình xác thực, phiên, xác thực lại và mức bảo đảm.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): quản lý MFA, thiết bị tin cậy, recovery và phòng lạm dụng.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie, session IDs, hết hạn và thu hồi.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại cho hành động nhạy cảm.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `acr`, `amr`, `max_age` và thông tin xác thực liên kết.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): thuộc tính cookie, `SameSite` và tiền tố `__Host-`.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): phân biệt trình xác thực khóa công khai với dấu hiệu tin cậy trên browser.

Những con số ngày/giờ trong bài là **ví dụ minh họa**. Chính sách thực tế phải dựa trên rủi ro tài khoản, mức bảo đảm yêu cầu, khả năng thu hồi của hệ thống và quy định hiện hành; không có một cấu hình “Remember this browser” an toàn cho mọi ứng dụng.
