# Step-up authentication cùng ACR và mức xác thực

Một phiên đăng nhập đủ để xem khóa học chưa chắc đủ để xuất dữ liệu người học, thay đổi thông tin khôi phục hoặc phát hành chứng chỉ. **Step-up authentication** cho phép hệ thống yêu cầu mức xác thực cao hơn hoặc một lần xác thực mới hơn khi người dùng thực hiện hành động nhạy cảm.

Trong Keycloak, step-up có thể phối hợp các authentication flow, mức xác thực nội bộ **LoA**, giá trị **ACR** của giao thức và chính sách kiểm tra tại ứng dụng/API. Chỉ thêm OTP vào một màn hình hoặc gửi `acr_values` trong URL chưa tạo thành một cơ chế kiểm soát hoàn chỉnh.

Bài học dùng OIDC làm ví dụ chính, với cấu hình quản trị và HTTP/JavaScript phổ thông. Các nguyên tắc không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt step-up, MFA, tái xác thực và phân quyền.
- Giải thích ACR, AMR, LoA và các mốc thời gian trong token.
- Ánh xạ ACR sang LoA và xây dựng cấu trúc Browser flow hỗ trợ step-up.
- Gửi yêu cầu ACR bắt buộc bằng `claims` và hiểu giới hạn của `acr_values`.
- Kiểm tra kết quả tại RP và thực thi chính sách ở API.
- Kiểm thử tuổi của mức xác thực, SSO, refresh và các đường IdP liên quan.

## 2. Step-up giải quyết vấn đề gì?

Giả sử nền tảng học tập có chính sách:

| Hành động | Quyền nghiệp vụ | Điều kiện xác thực |
| --- | --- | --- |
| Xem nội dung khóa học | Có quyền truy cập khóa học | Mức cơ bản |
| Xuất danh sách kết quả của học viên | Có quyền xuất dữ liệu | Mức mạnh, đáp ứng chính sách độ mới |
| Phát hành chứng chỉ | Có quyền phát hành | Mức mạnh và hoàn tất xác nhận thao tác |

Có quyền nghiệp vụ và đạt mức xác thực là hai điều kiện riêng. Một người không có quyền phát hành chứng chỉ không được quyền đó chỉ vì vừa nhập OTP thành công.

Step-up có thể tái sử dụng phần xác thực còn hợp lệ. Ví dụ, người dùng đã đăng nhập bằng mật khẩu và còn hiệu lực ở mức cơ bản; khi yêu cầu mức mạnh, Keycloak có thể chỉ yêu cầu yếu tố bổ sung còn thiếu thay vì bắt nhập lại tất cả.

### 2.1. Phân biệt các khái niệm gần nhau

| Khái niệm | Ý nghĩa |
| --- | --- |
| MFA | Xác thực bằng nhiều yếu tố theo chính sách |
| Step-up | Nâng ngữ cảnh xác thực để đáp ứng yêu cầu của một hoạt động |
| Tái xác thực | Yêu cầu người dùng chứng minh danh tính lại vì chính sách hoặc độ mới |
| Phân quyền | Quyết định người dùng có được thực hiện hành động trên tài nguyên hay không |
| Xác nhận giao dịch | Gắn sự đồng ý/xác nhận với nội dung thao tác cụ thể |

Step-up có thể yêu cầu MFA, nhưng không phải mọi step-up đều chỉ là thêm OTP. Một hệ thống có thể yêu cầu xác thực lại gần đây, một phương thức khác hoặc một ngữ cảnh đảm bảo cụ thể. Đồng thời, nhập OTP không tự ràng buộc token với nội dung của một giao dịch duy nhất.

## 3. ACR, AMR và LoA có vai trò khác nhau

### 3.1. ACR: tên của ngữ cảnh xác thực

`acr` là **Authentication Context Class Reference**. Nó biểu diễn lớp/ngữ cảnh mà sự kiện xác thực đã đáp ứng theo thỏa thuận giữa bên phát hành và bên sử dụng.

Ví dụ hai giá trị do hệ thống tự định nghĩa:

```text
urn:training:acr:basic
urn:training:acr:strong
```

Các chuỗi trên không phải giá trị chuẩn có sẵn với ý nghĩa toàn cầu. Tổ chức phải quy định rõ từng giá trị yêu cầu những cơ chế và điều kiện nào.

### 3.2. LoA: mức số dùng trong điều kiện flow của Keycloak

**Level of Authentication**, viết tắt LoA, là mức số Keycloak sử dụng trong logic step-up. Một ánh xạ minh họa:

| ACR | LoA | Ý nghĩa nội bộ ví dụ |
| --- | --- | --- |
| `urn:training:acr:basic` | 1 | Xác thực nền bằng mật khẩu trong flow đã thiết kế |
| `urn:training:acr:strong` | 2 | Hoàn tất nền và yếu tố OTP bổ sung theo chính sách |

Keycloak cho phép cấu hình ánh xạ ở cấp realm và có khả năng cấu hình liên quan ở cấp client. Giữ ý nghĩa nhất quán trong realm giúp tránh việc cùng mức số lại đại diện cho các điều kiện khác nhau giữa các ứng dụng. [Hướng dẫn Keycloak về ACR to LoA mapping](https://www.keycloak.org/docs/latest/server_admin/index.html#_acr-to-loa-mapping).

Không suy ra “LoA 2” tự động là NIST AAL2 hoặc một mức chứng nhận tiêu chuẩn khác. Tên và số chỉ có giá trị khi cấu hình xác thực, vòng đời credential và các điều kiện vận hành thực sự đáp ứng hồ sơ được công bố.

### 3.3. AMR: các phương thức đã sử dụng

`amr` là **Authentication Methods References**, thường là một mảng định danh phương thức. Nó có thể giúp mô tả những cơ chế đã tham gia xác thực.

Ví dụ payload minh họa:

```json
{
  "acr": "urn:training:acr:strong",
  "amr": ["pwd", "otp"]
}
```

Không giả định mọi token Keycloak mặc định luôn chứa mảng này hoặc dùng đúng các nhãn trong ví dụ. Cần kiểm tra mapper và cấu hình claim thực tế.

`acr` diễn đạt ngữ cảnh đáp ứng chính sách; `amr` mô tả phương thức. Không nên chỉ đếm số phần tử `amr` rồi tự kết luận mức đảm bảo đã đạt.

### 3.4. ACR không có thứ tự từ vựng

Các chuỗi ACR không được so sánh bằng ký tự hoặc chuyển tùy tiện thành số. `strong` không tự “lớn hơn” `basic` ở giao thức.

RP/API nên có tập giá trị chấp nhận được theo issuer và chính sách. Nếu có nhiều ACR tương đương hoặc cao hơn yêu cầu, phải khai báo chúng một cách có chủ đích.

## 4. Thiết kế hợp đồng mức xác thực trước khi tạo flow

Một hợp đồng giữa Keycloak, RP và API nên trả lời:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Ai phát hành ACR được tin cậy? | Realm `training` tại issuer đã cấu hình |
| Mức mạnh yêu cầu gì? | Mật khẩu nền và OTP đã được quản lý theo chính sách |
| Có yêu cầu chống phishing không? | Nếu có, phải chọn phương thức và cấu hình đáp ứng mục tiêu đó |
| Mức mạnh được tái sử dụng bao lâu? | 300 giây cho các yêu cầu xác thực tiếp theo |
| API dựa vào claim nào? | ACR và dữ liệu độ mới đã được issuer cung cấp với ý nghĩa rõ ràng |
| User chưa có credential phải làm gì? | Đăng ký qua quy trình được cho phép hoặc bị từ chối theo chính sách |
| Đăng nhập qua IdP được đánh giá thế nào? | Có quy tắc riêng cho ngữ cảnh upstream và bước bổ sung |

Không gắn ACR mạnh bằng một hardcoded claim cho mọi token chỉ để API vượt qua kiểm tra. Chữ ký hợp lệ xác nhận issuer đã phát biểu claim đó; nó không sửa được một cấu hình issuer gán nhãn sai.

Tương tự, một OTP mới được thiết lập trong cùng lần đăng nhập không tự chứng minh user đã có yếu tố đó từ trước. Quy trình đăng ký và khôi phục credential là một phần của ý nghĩa mức xác thực.

## 5. Cấu trúc Browser flow hỗ trợ step-up

Ví dụ cho tài khoản cục bộ sử dụng mật khẩu và OTP:

```text
Browser step-up training                         Top-level
├── Cookie                                       Alternative
└── Auth Flow                                    Alternative
    ├── Level 1                                  Conditional
    │   ├── Conditional - Level Of Authentication Required
    │   │   ├── LoA = 1
    │   │   └── Max Age = 3600 giây
    │   └── Username Password Form               Required
    └── Level 2                                  Conditional
        ├── Conditional - Level Of Authentication Required
        │   ├── LoA = 2
        │   └── Max Age = 300 giây
        └── OTP Form                             Required
```

Đây là ví dụ hai mức có phạm vi rõ ràng, không phải bản thay thế đầy đủ cho mọi Browser flow trong một realm có Kerberos, passkey, organizations và nhiều IdP.

Các bước cấu hình chính:

1. Tạo một Browser flow tùy chỉnh trong môi trường thử nghiệm.
2. Tạo nhánh mức cơ bản trước, chứa cơ chế xác thực đầu tiên phù hợp.
3. Tạo nhánh mức cao hơn sau, chứa yếu tố bổ sung cần thiết.
4. Đặt các subflow mức ở Conditional và điều kiện LoA ở Required.
5. Đặt các bước xác thực cần thiết bên trong ở requirement đúng ý định.
6. Cấu hình Max Age của từng mức.
7. Gắn flow vào Browser binding hoặc phạm vi client thử nghiệm phù hợp.

Keycloak có hướng dẫn cấu trúc step-up với Cookie, các Conditional LoA subflow và việc tái sử dụng mức đã đạt. Cần đối chiếu đúng tên execution và giao diện của phiên bản triển khai. [Hướng dẫn step-up authentication của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_step-up-flow).

### 5.1. Sắp xếp từ mức thấp tới mức cao

Nhánh đầu tiên phải chứa mức nền tối thiểu cần cho việc xác thực user. Keycloak mô tả việc nhánh LoA đầu tiên được chạy trong lần xác thực đầu khi user chưa có mức nào, vì vậy thứ tự không chỉ là cách trình bày trên giao diện.

Đặt nhánh mức cao lên trước có thể khiến người dùng luôn bị yêu cầu mức cao ngay trong lần đầu, kể cả hành vi mong muốn chỉ cần mức cơ bản.

### 5.2. Không thay điều kiện LoA bằng “user đã cấu hình OTP”

Hai điều kiện phục vụ hai câu hỏi khác nhau:

```text
Conditional LoA: yêu cầu hiện tại và mức đã đạt có cần bước này không?
User Configured: user đã có credential liên quan chưa?
```

Nếu một nhánh mạnh chỉ chạy khi user đã có OTP, người chưa có OTP có thể bỏ qua nó tùy cấu trúc. Điều đó không được dùng để đáp ứng yêu cầu mức mạnh bắt buộc.

### 5.3. Cookie SSO và mức đã đạt phải được phối hợp đúng

Trong flow step-up đúng, SSO hỗ trợ tái sử dụng ngữ cảnh đã có trong giới hạn chính sách. User ở LoA 1 yêu cầu LoA 2 vẫn cần đáp ứng phần còn thiếu.

Không tự ghép Cookie với một nhánh OTP thông thường rồi giả định toàn bộ cơ chế đạt mức và tuổi của từng mức đã được thiết lập. Cần dùng đúng logic step-up và kiểm tra ACR thực sự phát ra.

## 6. Yêu cầu mức xác thực qua OIDC

### 6.1. `acr_values` là yêu cầu tự nguyện theo OIDC Core

Ví dụ:

```text
acr_values=urn:training:acr:strong
```

Theo OIDC Core, tham số này yêu cầu ACR dưới dạng Voluntary Claim. Nó không phải lời bảo đảm rằng OP luôn từ chối nếu không đáp ứng mức mong muốn.

Vì vậy, ứng dụng không được xem việc đã gửi `acr_values` là bằng chứng mức mạnh đã đạt.

### 6.2. `claims` với ACR essential

Khi hoạt động yêu cầu một ACR cụ thể, yêu cầu có thể dùng:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:training:acr:strong"]
    }
  }
}
```

Với OP hỗ trợ tham số `claims`, quy tắc riêng cho ACR essential yêu cầu giá trị được đáp ứng; nếu không đáp ứng, kết quả phải được xem là xác thực thất bại. RP vẫn cần xác minh token và kiểm tra claim trả về. [OIDC Core, Requesting the acr Claim](https://openid.net/specs/openid-connect-core-1_0.html#acrSemantics).

Không đồng thời gửi yêu cầu ACR cụ thể bằng cả `acr_values` và `claims` rồi dựa vào một thứ tự ưu tiên tự suy ra. Hợp đồng tích hợp nên chọn một cách rõ ràng cho yêu cầu đó.

### 6.3. Danh sách nhiều giá trị là danh sách chấp nhận

Ví dụ:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": [
        "urn:training:acr:strong",
        "urn:training:acr:basic"
      ]
    }
  }
}
```

Yêu cầu này cho phép một trong các giá trị được liệt kê. Nó không có nghĩa “luôn lấy giá trị mạnh nhất”. Nếu hành động chỉ chấp nhận strong, không thêm basic như một phương án dự phòng rồi vẫn cho thực hiện hành động.

### 6.4. Ví dụ bằng keycloak-js

Adapter hỗ trợ option `acr` để tạo yêu cầu claim tương ứng:

```javascript
await keycloak.login({
  redirectUri: 'https://learn.example.test/auth/step-up/callback',
  acr: {
    essential: true,
    values: ['urn:training:acr:strong']
  }
});
```

Đây là yêu cầu bắt đầu một luồng tương tác qua trình duyệt. Ứng dụng cần cấu hình redirect URI hợp lệ và để cơ chế tích hợp xử lý state, nonce, PKCE và trao đổi code theo thiết kế.

Các option `acr`, `acrValues` và `maxAge` có mục đích khác nhau; tên option JavaScript không phải lý do để trộn các yêu cầu ACR mâu thuẫn. [Tài liệu Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

## 7. Mức xác thực và độ mới là hai chiều riêng

Một token có thể mô tả mức mạnh nhưng sự kiện xác thực liên quan đã diễn ra từ lâu. Ngược lại, user vừa nhập mật khẩu nhưng chưa đạt phương thức mà chính sách mạnh yêu cầu.

Cần phân biệt các mốc:

| Thuộc tính/cấu hình | Vai trò |
| --- | --- |
| `acr` | Lớp/ngữ cảnh xác thực được khẳng định |
| `auth_time` | Thời điểm xác thực người dùng theo ngữ nghĩa mà OP cung cấp |
| `iat` | Thời điểm token được phát hành |
| `exp` | Thời hạn chấp nhận token |
| `max_age` trong request OIDC | Giới hạn tuổi sự kiện xác thực cho yêu cầu tương ứng |
| Max Age của điều kiện LoA | Thời gian một mức được tái sử dụng trong logic step-up của Keycloak |

Không dùng `iat` thay cho `auth_time`: một token vừa được refresh có thể có `iat` mới mà không có lần nhập credential mới.

### 7.1. Max Age của LoA

Trong ví dụ, LoA 2 có Max Age 300 giây. Khi một yêu cầu xác thực mới cần mức này, Keycloak xem mức đó còn đủ mới để tái sử dụng hay phải yêu cầu lại.

Đặt Max Age bằng 0 có ý nghĩa mức đó chỉ dùng cho lần xác thực hiện tại, không được tái sử dụng cho những yêu cầu xác thực SSO tiếp theo theo cơ chế này.

**Cấu hình này không tự biến mỗi request API thành một lần yêu cầu người dùng nhập OTP.** Nó điều khiển xử lý xác thực, không phải một bộ đếm giao dịch tại API.

### 7.2. `max_age` trong yêu cầu OIDC

Ứng dụng có thể yêu cầu sự kiện xác thực đủ mới bằng `max_age`. Trong `keycloak-js`, option tương ứng là `maxAge`.

Nếu đồng thời yêu cầu mức mạnh và một giới hạn thời gian, cần kiểm thử chính xác bước nào bị yêu cầu lại. Không giả định `max_age=300` chỉ yêu cầu lại OTP nhưng luôn giữ nguyên mọi yếu tố khác.

`prompt=login` yêu cầu tái xác thực; nó không tự định nghĩa một mức ACR mạnh. Muốn kiểm soát cả hai chiều, phải thiết kế cả mức và độ mới.

### 7.3. Không suy ra thời điểm OTP từ mọi `auth_time`

OIDC `auth_time` biểu diễn thời điểm xác thực user; nó không phải mặc nhiên một trường timestamp riêng cho mỗi yếu tố trong mọi flow. Keycloak còn có trạng thái tuổi của từng LoA để điều phối flow.

Nếu API cần chứng minh “yếu tố mạnh được thực hiện trong 300 giây gần đây”, phải kiểm chứng hợp đồng về timestamp hoặc trạng thái mà API dựa vào. Nếu `auth_time` trong mô hình đang dùng không biểu diễn đúng sự kiện cần đo, cần một cơ chế tin cậy phù hợp, chẳng hạn ngữ cảnh step-up được backend quản lý hoặc claim có ngữ nghĩa đã thiết kế và kiểm chứng.

Không tự gán thời điểm hiện tại khi claim độ mới bị thiếu.

### 7.4. Max Age không viết lại token đã cấp

LoA hết thời gian tái sử dụng trong Keycloak không có nghĩa mọi access token đã phát hành lập tức thay đổi claim hoặc bị thu hồi. Một API chỉ kiểm tra `acr=strong` và `exp` có thể chấp nhận token đó lâu hơn cửa sổ step-up mong muốn.

Chính sách tại API cần xét độ mới theo hợp đồng đã thiết kế, tuổi thọ token hoặc một ngữ cảnh step-up phía server. Các lớp này phải được phối hợp thay vì dựa vào một ô Max Age duy nhất trong Admin Console.

## 8. Luồng step-up từ ứng dụng tới API

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant RP as Ứng dụng
    participant API as API được bảo vệ
    participant KC as Keycloak
    U->>RP: Chọn xuất dữ liệu
    RP->>API: Gửi yêu cầu với access token hiện tại
    API->>API: Kiểm tra quyền và ngữ cảnh xác thực
    API-->>RP: Cần mức mạnh hoặc xác thực mới hơn
    RP->>RP: Lưu giao dịch step-up và hành động chờ
    RP->>KC: Authorization request yêu cầu ACR phù hợp
    KC-->>U: Yêu cầu phần xác thực còn thiếu
    U->>KC: Hoàn tất credential cần thiết
    KC-->>RP: Authorization response
    RP->>RP: Kiểm tra giao dịch, token và ACR
    RP->>API: Gửi lại hành động bằng ngữ cảnh đạt chính sách
    API->>API: Kiểm tra lại mọi điều kiện trước khi thực hiện
    API-->>RP: Kết quả
```

API là nơi bảo vệ tài nguyên. Một nút bị ẩn trên giao diện không đủ: người dùng hoặc một client khác vẫn có thể gọi endpoint trực tiếp.

### 8.1. Challenge theo RFC 9470

Nếu client và API hỗ trợ, API có thể báo yêu cầu step-up theo OAuth 2.0 Step Up Authentication Challenge Protocol:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:training:acr:strong", max_age="300"
Cache-Control: no-store
```

Header minh họa yêu cầu cả ngữ cảnh và độ mới. RFC này mô tả cách API phát challenge và client tạo authorization request tiếp theo. Nó không tự cài chính sách kiểm tra cho mọi API dùng Keycloak. [RFC 9470](https://www.rfc-editor.org/rfc/rfc9470.html).

Ứng dụng cần kiểm soát số lần lặp step-up. Nếu người dùng hủy hoặc ACR yêu cầu không thể đáp ứng, không tiếp tục chuyển hướng vô hạn và không tự hạ chính sách để hoàn tất hành động.

### 8.2. Không tự tin cậy mọi challenge để chọn issuer

Thông tin challenge giúp chọn yêu cầu trong hợp đồng đã biết. Nó không cho phép API response tùy ý thay issuer, client hoặc redirect URI của ứng dụng. Các điểm tin cậy đó vẫn phải lấy từ cấu hình.

## 9. Kiểm tra kết quả tại RP và API

### 9.1. RP kiểm tra ID Token sau authorization

Sau khi hoàn tất luồng OIDC, RP cần dùng thư viện phù hợp để xác minh token và các ràng buộc như issuer, audience, thời hạn, nonce cùng giao dịch state/PKCE liên quan.

Sau đó mới kiểm tra ACR theo chính sách của hành động đã lưu. Đừng chỉ giải mã JWT ở trình duyệt rồi tin payload.

Cần xác minh danh tính sau step-up vẫn là user được phép thực hiện hành động đang chờ. Nếu người dùng chọn tài khoản khác trong quá trình xác thực, ứng dụng không được âm thầm tiếp tục thao tác của tài khoản ban đầu.

### 9.2. API kiểm tra access token hoặc ngữ cảnh tin cậy của mình

API dùng access token phù hợp, không lấy ID Token làm bearer credential cho tài nguyên chỉ vì ID Token có `acr`.

Nếu API cần các claim ACR hoặc độ mới, phải bảo đảm chúng được cung cấp trong access token/introspection hoặc được truyền qua một cơ chế backend tin cậy đã thiết kế. `claims.id_token.acr` không phải một chỉ thị chung buộc mọi token dành cho mọi API có cùng bộ claim.

Pseudocode:

```text
authorizeSensitiveOperation(request):
    tokenContext = validateAccessTokenForThisApi(request)
    requirePermission(tokenContext, request.target, request.operation)

    policy = policyFor(request.operation)
    requireTrustedIssuer(tokenContext.issuer)
    requireAcceptedAcr(tokenContext.acr, policy.acceptedAcrs)
    requireFreshAuthenticationIfNeeded(tokenContext, policy)

    requireOperationStillMatchesApprovedContext(request)
    executeOperationAccordingToBusinessRules(request)
```

Các hàm ở đây diễn tả điều kiện chính sách, không phải API có sẵn của Keycloak. Nếu claim bắt buộc thiếu, không xác định hoặc không có ý nghĩa tin cậy, xử lý theo chính sách từ chối/challenge thay vì mặc định đạt.

### 9.3. Chính sách phải dựa trên issuer và ý nghĩa ACR

Ví dụ chính sách riêng của API:

```json
{
  "operation": "EXPORT_LEARNER_RESULTS",
  "trustedIssuer": "https://sso.example.test/realms/training",
  "acceptedAcrs": ["urn:training:acr:strong"],
  "freshAuthenticationRequired": true
}
```

Đây là ví dụ cấu hình nghiệp vụ, không phải định dạng import Keycloak. Cách tính độ mới cần theo hợp đồng dữ liệu cụ thể của hệ thống.

Không chấp nhận cùng chuỗi `strong` từ một issuer khác chỉ vì nó trùng tên.

## 10. Gắn step-up với hành động đang chờ

Ứng dụng nên lưu giao dịch step-up có thời hạn, gắn với:

```text
User và phiên ứng dụng
Hành động cần thực hiện
Tài nguyên mục tiêu
Chính sách ACR/độ mới yêu cầu
Giá trị liên kết với lần điều hướng xác thực
Thời hạn và trạng thái đã sử dụng
```

Sau callback, không lấy một URL hay target tùy ý từ query rồi thực hiện bằng quyền đã nâng. Dùng bản ghi giao dịch đã được ứng dụng kiểm soát và kiểm tra lại quyền hiện tại.

Nếu thao tác nhạy cảm có nội dung có thể thay đổi, cần kiểm tra lại nội dung trước khi commit. Một lần step-up cho việc xuất kết quả lớp A không mặc nhiên phê duyệt việc xuất mọi lớp khác.

Với thao tác có tác dụng phụ, cần xử lý việc gửi lại, idempotency và xác nhận nghiệp vụ phù hợp. Max Age bằng 0 không tự làm access token thành token chỉ dùng một lần.

## 11. Refresh token không thay cho bước tương tác mới

Refresh giúp xin token mới từ ngữ cảnh đang có. Nó không tạo một lần người dùng nhập OTP hoặc dùng passkey mới để đáp ứng yêu cầu tăng mức.

Không dùng vòng lặp refresh để cố chuyển một token basic thành strong khi chưa hoàn thành step-up. Đồng thời, không giả định mọi token sau refresh luôn giữ nguyên ACR hoặc luôn tự phản ánh việc LoA hết tuổi theo cùng cách trên mọi cấu hình.

Cần kiểm tra token thực tế sau refresh, vẫn thực thi chính sách tại API và bắt đầu authorization request tương tác khi cần điều kiện mà refresh không cung cấp được.

Các token cũ đã cấp và các tab khác cũng cần được xem xét. Một tab vừa step-up không tự biến dữ liệu trạng thái chưa cập nhật ở mọi tab thành bằng chứng xác thực mạnh cho mọi hành động.

## 12. SSO, nhiều client và IdP liên kết

### 12.1. Ý nghĩa LoA phải nhất quán trong realm

Nếu client A cho đạt LoA 2 bằng một đường yếu hơn chính sách của client B, việc B tái sử dụng mức 2 từ phiên SSO có thể tạo sai lệch bảo mật.

Quản trị viên cần quản lý mức số như một hợp đồng chung, không đặt lại ý nghĩa tùy từng flow mà không xét SSO. Những cấu hình client riêng chỉ nên được dùng khi tổ chức hiểu rõ cách chúng tương tác với mức đã đạt trong phiên.

### 12.2. Đăng nhập qua IdP không tự thừa hưởng mọi bước của form

Một Browser flow chuyển sang IdP có đường xử lý broker riêng. Nếu yêu cầu yếu tố bổ sung sau IdP, cần thiết kế post broker flow hoặc cơ chế chọn flow phù hợp và kiểm tra mức cuối cùng được ghi nhận.

Không tin một claim upstream chỉ vì tên của nó giống ACR nội bộ. Cần có thỏa thuận tin cậy, ánh xạ và kiểm tra giá trị/phương thức phù hợp.

### 12.3. Phương thức mạnh hơn không chỉ là số yếu tố

Nếu nghiệp vụ yêu cầu chống phishing, mật khẩu cộng OTP không tự đạt mục tiêu đó. Cần lựa chọn phương thức phù hợp và cấu hình chính sách WebAuthn/passkey hoặc cơ chế khác có khả năng cần thiết.

Trong bài này, nhãn `strong` chỉ mang ý nghĩa minh họa đã khai báo; không đại diện cho một chứng nhận hay mọi tính chất của tất cả phương thức MFA.

### 12.4. SAML sử dụng thông điệp ngữ cảnh riêng

SAML có các khái niệm AuthnContext, RequestedAuthnContext và yêu cầu tái xác thực theo giao thức của nó. Không thêm `acr_values` vào một SAML request rồi kỳ vọng có cùng hiệu lực.

Nếu triển khai step-up cho SAML bằng Keycloak, cần kiểm tra hỗ trợ của phiên bản, tính năng được bật và ánh xạ URI ngữ cảnh sang LoA. Chính sách nhất quán về mức và kiểm tra kết quả vẫn cần được duy trì ở service provider.

## 13. Những lỗi dễ gây đánh giá sai

| Lỗi | Vì sao không đáp ứng mục tiêu |
| --- | --- |
| Chỉ gửi `acr_values` rồi tin chắc mức đã đạt | Đây là yêu cầu voluntary; cần kiểm tra kết quả |
| Thêm cả basic vào danh sách ACR essential cho hành động chỉ chấp nhận strong | Cho phép một giá trị thấp hơn trở thành kết quả hợp lệ |
| Chỉ ẩn nút trên giao diện | Endpoint vẫn có thể bị gọi trực tiếp |
| Gán `acr=strong` cố định qua mapper | Nhãn không phản ánh cơ chế thực sự đã chạy |
| Dùng `iat` để đo lần nhập OTP gần nhất | Token có thể vừa được cấp lại mà không có tương tác mới |
| Đặt LoA Max Age 300 rồi bỏ mọi kiểm tra độ mới ở API | Token đã cấp không tự được viết lại khi cửa sổ tái sử dụng kết thúc |
| Coi LoA 2 là cùng ý nghĩa ở mọi flow tùy chỉnh | Có thể tái sử dụng sai mức qua SSO |
| Dùng ID Token để gọi API | Nhầm mục đích và đối tượng sử dụng token |
| User có OTP thì hỏi, chưa có thì bỏ qua dù yêu cầu strong bắt buộc | Điều kiện credential không thay thế điều kiện đạt mức |
| Tự giảm yêu cầu khi user hủy step-up | Làm mất điều kiện bảo vệ của hành động |
| Tự refresh nhiều lần để nâng ACR | Không tạo được yếu tố tương tác mới |

Tham số yêu cầu đi qua trình duyệt có thể bị thay đổi. Các cơ chế như PAR hoặc request object có thể giúp bảo vệ yêu cầu theo khả năng triển khai, nhưng RP/API vẫn phải kiểm tra kết quả và chính sách của mình.

## 14. Ma trận kiểm thử

| Ca | Trạng thái ban đầu và yêu cầu | Kết quả cần kiểm chứng |
| --- | --- | --- |
| A | Chưa có phiên, yêu cầu basic | Hoàn tất nền theo flow, ACR đúng hợp đồng |
| B | Chưa có phiên, yêu cầu strong essential | Hoàn tất các bước cần thiết; không có đường bỏ qua mức mạnh |
| C | Có basic còn hiệu lực, yêu cầu strong | Yêu cầu phần còn thiếu và phát ngữ cảnh đúng |
| D | Có strong còn đủ mới | Tái sử dụng hoặc yêu cầu lại theo cấu hình đã đặt |
| E | Strong quá Max Age LoA | Yêu cầu lại mức tương ứng khi bắt đầu xác thực mới |
| F | Max Age LoA bằng 0 | Không tái sử dụng mức đó cho yêu cầu xác thực SSO tiếp theo |
| G | ACR không tồn tại, essential true | Không cấp kết quả được xem là đạt chính sách mạnh |
| H | ACR chỉ yêu cầu bằng `acr_values` | RP phát hiện kết quả thấp hơn/thiếu và không thực hiện hành động |
| I | User chưa có OTP | Hành vi thiết lập/từ chối phù hợp chính sách, không nhầm thành bằng chứng sở hữu từ trước |
| J | Sửa hoặc bỏ yêu cầu ACR trong URL | API vẫn bảo vệ hành động bằng chính sách server |
| K | Token strong đã cấp nhưng quá cửa sổ độ mới của API | API từ chối/challenge theo hợp đồng độ mới |
| L | Refresh token basic | Không được mặc nhiên vượt qua chính sách strong |
| M | Hai client có flow khác nhau nhưng cùng LoA | Không có bất nhất về ý nghĩa mức được tái sử dụng |
| N | Người dùng hủy hoặc đổi tài khoản khi step-up | Không thực hiện hành động chờ dưới sai danh tính |
| O | Đăng nhập qua IdP | Ánh xạ và bước bổ sung đáp ứng đúng ACR cuối cùng |

Khi kiểm thử, quan sát cả màn hình lẫn token và quyết định tại API. Một lần thấy OTP không chứng minh claim và kiểm soát tài nguyên đúng; một token có claim strong cũng chưa đủ nếu flow gán mức sai.

## 15. Bài thực hành hoàn chỉnh

Trong realm thử nghiệm:

1. Định nghĩa hai ACR nội bộ và ánh xạ tới LoA 1, 2.
2. Chuẩn bị user có mật khẩu và OTP theo chính sách thử nghiệm.
3. Tạo Browser flow step-up với thứ tự mức thấp tới cao.
4. Đặt cửa sổ tái sử dụng của từng mức và bind vào phạm vi thử nghiệm.
5. Đăng nhập yêu cầu basic rồi kiểm tra token bằng công cụ/thư viện xác minh phù hợp.
6. Bắt đầu một yêu cầu strong essential từ ứng dụng.
7. Xác minh callback, danh tính, ACR và chính sách độ mới đã thiết kế.
8. Thử gọi một API nhạy cảm bằng token basic và token đáp ứng strong.
9. Chờ quá cửa sổ tái sử dụng hoặc điều khiển thời gian trong bộ kiểm thử, rồi thử lại.
10. Thử hủy, ACR không hợp lệ, refresh và các đường SSO/IdP liên quan.

Báo cáo thực hành cần ghi phiên bản Keycloak, flow/binding có hiệu lực, ánh xạ ACR–LoA, chính sách thời gian và quyết định của API cho từng ca. Một thiết kế step-up đầy đủ phải nối được ba phần: yêu cầu mức xác thực, bằng chứng do issuer trả về và điều kiện thực thi tại tài nguyên được bảo vệ.