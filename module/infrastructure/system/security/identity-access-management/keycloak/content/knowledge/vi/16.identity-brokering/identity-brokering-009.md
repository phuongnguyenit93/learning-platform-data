# Lưu và truy cập token ngoài với quyền được giới hạn

## Mục tiêu và bối cảnh

Trong **Identity brokering**, Keycloak có thể nhận token hoặc phản hồi xác thực từ một nhà cung cấp danh tính bên ngoài. Ứng dụng thông thường chỉ cần token do Keycloak phát hành để sử dụng nền tảng. Một số nghiệp vụ đặc biệt còn cần gọi API của hệ thống ngoài thay mặt người dùng; khi đó có thể phát sinh nhu cầu lưu và lấy lại token của IdP ngoài.

Tính năng này mở rộng phạm vi bảo vệ. Token bên ngoài có thể cho phép đọc hồ sơ, lịch, tài liệu hoặc dữ liệu doanh nghiệp ngoài Keycloak. Nếu token được lưu hoặc trả cho quá nhiều client, một lỗi trong ứng dụng nội bộ có thể lan thành sự cố ở hệ thống khác.

Bài học trình bày cách cân nhắc lưu token, hiểu quyền đọc trong Keycloak, giới hạn client được truy cập và quản lý vòng đời token ngoài. Nội dung áp dụng cho kiến trúc OIDC/SAML nói chung, không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

Sau bài học, người học có thể:

- Phân biệt token Keycloak với token/assertion từ IdP bên ngoài.
- Xác định khi nào thật sự cần `Store Tokens`.
- Hiểu vai trò của client `broker`, role `read-token`, scope và audience.
- Thiết kế backend truy cập token với quyền tối thiểu, không phát token ngoài tràn lan.
- Kiểm thử token hết hạn, thu hồi, liên kết nhiều IdP và lỗi phân quyền.

## 1. Phân biệt các loại token

```mermaid
flowchart LR
    I[IdP bên ngoài] -->|Token hoặc assertion ngoài| K[Keycloak broker]
    K -->|Token Keycloak| B[Backend được phép]
    B -->|Dùng token Keycloak để xin token đã lưu| K
    K -->|Token ngoài theo quyền đọc| B
    B -->|Token ngoài đúng audience/scope| X[API của hệ thống ngoài]
```

| Dữ liệu | Bên phát hành | Mục đích |
|---|---|---|
| Access token của Keycloak | Realm Keycloak | Gọi API/endpoint chấp nhận issuer và audience đó |
| ID token của Keycloak | Realm Keycloak | Cung cấp kết quả xác thực cho OIDC client theo luồng |
| Access token của IdP ngoài | Nhà cung cấp ngoài | Gọi resource server chấp nhận token đó, đúng audience/scope |
| Refresh token của IdP ngoài | Nhà cung cấp ngoài nếu được cấp | Xin token ngoài mới theo chính sách của provider |
| ID token của IdP ngoài | Nhà cung cấp ngoài | Phục vụ quan hệ xác thực với OIDC client của broker |
| SAML assertion ngoài | SAML IdP | Phản hồi xác thực/thuộc tính trong ngữ cảnh SAML tương ứng |

Không dùng ID token như access token chỉ vì nó có dạng JWT. Không gửi token Keycloak tới API ngoài nếu API đó chỉ tin issuer của IdP doanh nghiệp. Không mặc định một SAML assertion đã lưu có thể được dùng như OAuth bearer token để gọi mọi API.

Cả token ngoài và token Keycloak có thể liên quan tới cùng một người nhưng có issuer, audience, phạm vi quyền và thời hạn khác nhau.

## 2. Chỉ lưu token khi có nhu cầu cụ thể

Một ứng dụng chỉ cần đăng nhập qua IdP ngoài rồi dùng dịch vụ nội bộ thường không cần lấy token ngoài. Keycloak có thể xử lý quan hệ broker và cấp token của mình mà ứng dụng không tiếp xúc với credential của IdP ngoài.

Trước khi bật lưu, cần trả lời:

1. Ứng dụng nào cần token ngoài và để gọi API nào?
2. API đó chấp nhận loại token nào, issuer nào và audience nào?
3. Người dùng có đồng ý cho phạm vi truy cập cần thiết theo cơ chế của nhà cung cấp không?
4. Token cần dùng ngay trong phiên hay phục vụ tác vụ nền dài hạn?
5. Có cách tích hợp khác với phạm vi nhỏ hơn không?
6. Ai có trách nhiệm thu hồi quyền và xử lý khi tài khoản mất liên kết?

Không bật lưu cho mọi IdP để “sau này có thể cần”. Việc giảm số token tồn tại trong database, backup và đường truyền ứng dụng giúp giảm phạm vi ảnh hưởng khi có sự cố.

### Nhu cầu đọc dữ liệu không đồng nghĩa cần mọi scope

Nếu backend chỉ đọc lịch học, không tự yêu cầu scope gửi email hoặc quản lý hồ sơ. Nếu chỉ dùng trong một phiên tương tác, không mặc định xin quyền duy trì truy cập dài hạn.

Refresh token và các scope cho truy cập khi người dùng vắng mặt có ý nghĩa riêng theo provider. Không thêm `offline_access` theo thói quen hoặc coi việc provider chấp nhận scope là đã giải quyết đầy đủ chính sách đồng ý và thu hồi.

## 3. Cấu hình lưu token ở identity provider

Trong cấu hình identity provider của realm, Keycloak có tùy chọn **Store Tokens** cho các provider hỗ trợ. Khi sử dụng, dữ liệu xác thực ngoài có thể được lưu cùng quan hệ danh tính liên kết theo cơ chế của provider.

Dữ liệu lưu và định dạng trả về phụ thuộc giao thức/provider và phiên bản. Với OIDC, có thể liên quan phản hồi token, bao gồm access token và những token khác mà IdP đã cấp. Với SAML, dữ liệu có thể là assertion/phản hồi tương ứng. Không viết ứng dụng dựa trên giả định mọi provider trả cùng một JSON.

Một số cấu hình còn có **Stored Tokens Readable**. Đây là tùy chọn liên quan đến việc cấp khả năng đọc token đã lưu cho người dùng theo cơ chế của broker. Không bật hàng loạt chỉ để thử kết nối; cần hiểu tác động cấp quyền của tùy chọn trên phiên bản đang triển khai và kiểm tra role thực tế của người dùng sau các luồng nhập/liên kết.

Bật `Store Tokens` và cấp quyền đọc là hai quyết định khác nhau:

| Quyết định | Câu hỏi cần trả lời |
|---|---|
| Lưu token | Có chấp nhận giữ credential ngoài trong hệ thống và backup không? |
| Cho người dùng có quyền đọc | Những tài khoản nào có nhu cầu hợp lệ? |
| Cho client nhận quyền đó trong token | Ứng dụng nào được phép thực hiện việc đọc? |
| Cho backend trả dữ liệu tiếp | Backend được phép làm nghiệp vụ gì với token ngoài? |

Sau khi thay đổi cấu hình, thử cả người dùng mới, người dùng cũ và tài khoản vừa liên kết thêm IdP. Không giả định bật một công tắc sẽ cập nhật tức thời mọi quan hệ liên kết đã tồn tại hoặc mọi token ngoài đã được lưu trước đó.

## 4. Endpoint đọc token ngoài và ngữ cảnh người dùng

Dạng endpoint broker thường dùng để lấy token đã lưu là:

```http
GET /realms/{realm}/broker/{provider-alias}/token
Authorization: Bearer {keycloak-access-token}
```

Host, tiền tố đường dẫn và yêu cầu cụ thể phải theo bản triển khai. Ví dụ trên không chứa credential thật và không đại diện cho lời gọi đã được thực hiện.

Điểm quan trọng: bearer token ở header là **access token Keycloak phù hợp để gọi endpoint**, không phải token của IdP ngoài đang muốn lấy.

Endpoint xử lý trong ngữ cảnh chủ thể đã được xác thực. Người dùng phải có liên kết với provider tương ứng và có dữ liệu token phù hợp để đọc. Việc đoán được alias không cấp quyền truy cập, và endpoint này không phải một API chung để tùy ý truyền user ID rồi lấy token của bất kỳ người nào.

Một service account dùng client credentials đại diện cho chính service account đó. Không mặc định chỉ cần cấp quyền cho service account là nó có thể lấy token ngoài của tất cả người dùng. Nếu nghiệp vụ cần hoạt động thay mặt người dùng, phải thiết kế luồng và cơ chế ủy quyền được hỗ trợ một cách rõ ràng.

## 5. Hiểu `broker` và `read-token`

Keycloak dùng client hệ thống `broker` và client role `read-token` trong cơ chế kiểm soát việc đọc token ngoài. Đây là **client role thuộc client `broker`**, không phải một realm role tùy ý trùng tên.

Để một lời gọi hợp lệ, cần xét đồng thời quyền người dùng, client được phép mang quyền đó, token thực tế và các kiểm tra khác của endpoint trong phiên bản đang dùng.

| Lớp kiểm soát | Nội dung |
|---|---|
| Người dùng | Có quyền đọc token theo chính sách và có danh tính liên kết phù hợp |
| Client role | Role `read-token` thuộc client `broker` được cấp/hiệu lực đúng |
| Scope của client gọi | Chỉ client được phê duyệt mới được nhận quyền liên quan trong access token |
| Audience | Token đáp ứng yêu cầu audience của endpoint/triển khai, không chỉ có một chuỗi role |
| Phiên và thời hạn | Access token còn hiệu lực và đáp ứng các điều kiện kiểm tra |
| Provider | Đúng alias, có lưu dữ liệu và có liên kết/token tương ứng |

Một cấu trúc token minh họa cho thấy quyền có thể nằm trong `resource_access`:

```json
{
  "iss": "https://sso.example.org/realms/learning",
  "sub": "keycloak-user-example",
  "aud": ["broker"],
  "resource_access": {
    "broker": {
      "roles": ["read-token"]
    }
  }
}
```

Đây là trích đoạn khái niệm, không phải token có thể sử dụng hoặc cấu hình đảm bảo đầy đủ cho mọi phiên bản. Kiểm tra token phát hành thực tế, cấu hình audience và yêu cầu của endpoint. Không sửa trực tiếp payload JWT để thêm role; quyền phải được cấp thông qua cấu hình hợp lệ và token được Keycloak ký.

### Vì sao client scope quan trọng?

Nếu người dùng có `broker.read-token` và mọi client đều được nhận toàn bộ role của người dùng, một ứng dụng không liên quan cũng có thể nhận khả năng gọi endpoint đọc token ngoài. Vì vậy cần rà soát role scope mapping, cấu hình phạm vi đầy đủ và audience mapper theo mô hình client đang dùng.

Cấp role cho người dùng không tự giới hạn quyền đó cho một ứng dụng duy nhất. Phải kiểm tra access token của cả client được phép và client không được phép.

Không thêm `broker.read-token` vào default role/default scope diện rộng để giải quyết nhanh một lỗi quyền. Cách đó có thể mở khả năng đọc token cho nhiều client và nhiều người hơn dự kiến.

## 6. Quyền đọc không đồng nghĩa token đã được thu hẹp

Có ít nhất bốn hệ quyền độc lập:

| Hệ quyền | Quyết định điều gì? |
|---|---|
| Role/scope ở Keycloak | Ai/client nào có thể lấy token đã lưu |
| Scope/consent ở IdP ngoài | Token ngoài được cấp phạm vi gì |
| Audience của token ngoài | Resource server nào nên chấp nhận token |
| Phân quyền nghiệp vụ ở API ngoài | Người dùng được làm gì với tài nguyên cụ thể |

`broker.read-token` không tự biến một token có quyền rộng thành token chỉ đọc một loại dữ liệu. Việc lấy token từ storage thường trả dữ liệu đã được lưu theo cơ chế provider; nó không mặc định tạo một access token mới được downscope cho từng lời gọi của backend.

Nếu cần token hẹp hơn, đánh giá khả năng cấp token, resource/audience, scope hoặc cơ chế trao đổi được cả hai bên hỗ trợ. Không mặc định tính năng token exchange ở một phiên bản Keycloak bao phủ mọi tình huống lấy token từ IdP ngoài. Phạm vi hỗ trợ và chính sách của từng cơ chế phải được kiểm tra riêng.

Tương tự, không xem role đọc là một chính sách tự động giới hạn theo từng provider alias hoặc từng API bên ngoài. Nếu cần phân tách mạnh theo IdP, tenant hoặc nghiệp vụ, thiết kế và kiểm thử cơ chế kiểm soát tương ứng. Alias là định danh cấu hình, không phải một bí mật bảo mật.

## 7. Mẫu kiến trúc backend giữ token

Một mẫu phù hợp cho nghiệp vụ cần token ngoài là backend hoặc backend-for-frontend giữ credential và chỉ trả kết quả nghiệp vụ cho trình duyệt.

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant B as Backend được phê duyệt
    participant K as Keycloak
    participant X as API ngoài
    U->>B: Yêu cầu xem lịch học
    B->>B: Kiểm tra phiên và quyền nghiệp vụ
    B->>K: Lấy token ngoài bằng ngữ cảnh người dùng được phép
    K-->>B: Token ngoài theo provider
    B->>X: Gọi API với token ngoài đúng audience/scope
    X-->>B: Dữ liệu lịch
    B->>B: Lọc dữ liệu theo nhu cầu
    B-->>U: Kết quả nghiệp vụ
```

Các nguyên tắc quan trọng:

- Chỉ backend/client được phê duyệt có khả năng nhận quyền đọc token.
- Không trả nguyên phản hồi token ngoài cho frontend nếu nghiệp vụ chỉ cần dữ liệu lịch.
- Không lưu token ngoài vào `localStorage`, URL, analytics hoặc thông báo lỗi.
- Backend kiểm tra quyền nghiệp vụ cho từng yêu cầu; có token không đồng nghĩa được bỏ kiểm tra tài nguyên.
- Không để một endpoint proxy nhận URL tùy ý rồi gắn token ngoài vào bất kỳ đích nào.
- Cache token nếu thật sự cần và bảo vệ như credential, với thời hạn và phạm vi truy cập rõ ràng.

Nếu frontend vẫn được phát access token có quyền `broker.read-token`, việc giấu một nút trên giao diện hoặc chỉ giới hạn route của backend không ngăn frontend gọi thẳng endpoint Keycloak. Kiểm soát phải nằm trong token và chính sách thực tế, không chỉ trong đường đi giao diện.

Tương tự, một gateway chỉ cho phép một alias không phải lớp bảo vệ đầy đủ nếu cùng bearer token có thể gọi trực tiếp Keycloak qua đường khác. Cần xem toàn bộ bề mặt truy cập trước khi kết luận đã phân tách theo provider.

## 8. Bảo vệ dữ liệu token khi lưu và truyền

Token ngoài là credential dù có định dạng JWT, chuỗi opaque hay assertion. Một JWT được ký thường có payload đọc được; chữ ký không mã hóa nội dung.

Cần bảo vệ:

- Kết nối từ backend tới Keycloak bằng TLS được xác minh.
- Kết nối tới IdP/API ngoài bằng TLS và đúng hostname.
- Database, bản sao, export, gói hỗ trợ và backup có thể chứa dữ liệu token.
- Bộ nhớ, cache ứng dụng và công cụ quan sát.
- Quyền quản trị cấu hình IdP và quyền truy cập kho dữ liệu.

Không suy ra token đã lưu luôn được mã hóa theo mọi đường lưu trữ chỉ vì giao diện không hiển thị nó. Hành vi mã hóa/redaction phụ thuộc phiên bản, cấu hình và công cụ. Xác nhận bằng dữ liệu thử, bảo vệ các bản sao và quản lý khóa mã hóa nếu có.

Ví dụ log nên ghi kết quả đã lọc:

```json
{
  "correlation_id": "external-call-example-001",
  "provider_alias": "workforce",
  "operation": "read_schedule",
  "token_lookup_result": "success",
  "external_api_result": "accepted"
}
```

Không ghi trường `access_token`, `refresh_token`, `id_token`, assertion, header `Authorization` hoặc toàn bộ response từ endpoint broker. Error tracker và APM cũng cần lọc vì chúng có thể tự thu request/response.

Không gửi token tới công cụ giải mã công khai hoặc kênh chat hỗ trợ. Khi cần kiểm tra claim, dùng token thử và công cụ phù hợp trong môi trường được kiểm soát.

## 9. Token hết hạn và refresh: hai vòng đời khác nhau

Access token Keycloak dùng để gọi endpoint broker có thời hạn riêng. Token ngoài được trả về có thời hạn và khả năng gia hạn riêng do provider quyết định.

| Tình huống | Không được suy ra |
|---|---|
| Access token Keycloak còn hiệu lực | Token ngoài cũng còn hiệu lực |
| Endpoint broker trả token thành công | API ngoài chắc chắn sẽ chấp nhận token |
| Refresh token Keycloak thành công | Token ngoài đã được refresh |
| Có một refresh token ngoài trong dữ liệu lưu | Keycloak/backend tự động dùng nó đúng chính sách |
| Người dùng đăng nhập lại vào ứng dụng | Luôn có một lần xác thực mới tại IdP ngoài |

Hành vi cập nhật/làm mới token ngoài phụ thuộc provider và phiên bản. Không giả định mỗi lần gọi endpoint đọc sẽ tự gia hạn token, cũng không giả định đọc token đã lưu tương đương với xin một token mới từ IdP.

Backend cần xử lý các trạng thái rõ ràng:

1. Không có liên kết/token phù hợp.
2. Có token nhưng API ngoài từ chối do hết hạn hoặc thu hồi.
3. Cần người dùng thực hiện lại ủy quyền/xác thực theo cơ chế hỗ trợ.
4. Có lỗi kết nối tạm thời không nên chuyển thành vòng lặp đăng nhập.
5. Có thay đổi scope/consent yêu cầu xử lý mới.

Nếu refresh token ngoài có cơ chế rotation, việc dùng đồng thời nhiều bản sao có thể khiến một bản bị vô hiệu hóa hoặc kích hoạt bảo vệ của provider. Không để nhiều worker cùng refresh mà không có thiết kế đồng bộ và quyền sở hữu rõ ràng.

## 10. Đăng xuất, gỡ liên kết và thu hồi

Các hành động sau không tương đương:

| Hành động | Phạm vi cần đánh giá |
|---|---|
| Đăng xuất khỏi ứng dụng | Phiên cục bộ của ứng dụng |
| Đăng xuất khỏi Keycloak | Phiên Keycloak và các cơ chế logout tích hợp |
| Đăng xuất tại IdP ngoài | Phiên SSO phía nhà cung cấp theo khả năng hỗ trợ |
| Xóa/gỡ liên kết danh tính | Quan hệ và dữ liệu liên quan trong Keycloak theo cơ chế triển khai |
| Thu hồi token ngoài | Khả năng sử dụng token tại hệ thống ngoài theo chính sách provider |
| Thu hồi consent/quyền ứng dụng ngoài | Quyền tiếp tục cấp/sử dụng credential theo nhà cung cấp |

Không mặc định logout Keycloak sẽ thu hồi mọi access token hoặc refresh token ngoài đã bị sao chép. Xóa bản lưu trong Keycloak cũng không tự vô hiệu hóa một bản token đang nằm trong cache backend hoặc đã bị đánh cắp.

Thiết kế cần chỉ rõ khi nào gọi cơ chế thu hồi của provider nếu có, khi nào xóa cache, khi nào yêu cầu người dùng ủy quyền lại và ứng phó thế nào nếu nghi token đã lộ.

Khi đổi cấu hình hoặc tắt `Store Tokens`, kiểm tra trạng thái dữ liệu đã tồn tại theo phiên bản. Không tuyên bố mọi token cũ đã bị xóa/thu hồi chỉ dựa trên trạng thái một công tắc.

Bản backup có thể giữ credential đã bị thu hồi hoặc dữ liệu quan hệ cũ. Quy trình phục hồi phải xét việc làm sạch/cập nhật dữ liệu, tránh vô tình tái kích hoạt tích hợp không còn được phép.

## 11. Nhiều IdP, nhiều client và nhiều tenant

Một người dùng có thể liên kết nhiều IdP. Mỗi provider có loại token, scope và vòng đời khác nhau. Backend cần biết rõ nghiệp vụ nào dùng alias nào và API đích nào.

Tránh các thiết kế:

```text
Người dùng gửi providerAlias và targetUrl bất kỳ.
Backend lấy token tương ứng rồi gửi tới targetUrl đó.
```

Thiết kế này có thể trở thành công cụ lấy hoặc phát tán token. Thay vào đó, backend định nghĩa sẵn một tập nghiệp vụ:

```text
read_schedule
    -> provider được phê duyệt
    -> API lịch đã cấu hình
    -> scope/audience cần thiết
    -> kiểm tra quyền người dùng
```

Trong môi trường nhiều tenant, xác nhận realm, issuer của bearer token, liên kết người dùng và cấu hình provider thuộc đúng tenant. Không dùng alias hoặc email làm bằng chứng duy nhất rằng một yêu cầu thuộc tenant đó.

Nếu dùng chung backend, cache phải phân tách đúng ngữ cảnh người dùng/realm/provider; không chỉ dùng alias làm khóa cache. Lỗi khóa cache có thể trả token của người khác dù endpoint broker phía Keycloak đã kiểm tra đúng.

## 12. Ví dụ giới hạn quyền cho chức năng xem lịch

Cổng học tập cần gọi API lịch doanh nghiệp cho giảng viên đã liên kết IdP `workforce`. Các ứng dụng xem bài giảng khác không có nhu cầu đọc token ngoài.

Thiết kế:

1. Đăng ký client broker tại IdP với scope/audience chỉ đáp ứng API lịch cần thiết.
2. Bật lưu token cho provider này sau khi chấp nhận mô hình lưu trữ và vòng đời dữ liệu.
3. Chỉ cấp quyền đọc cho tập người dùng có nhu cầu và chỉ cho backend lịch nhận quyền trong token theo cấu hình scope/audience phù hợp.
4. Frontend dùng phiên và API nghiệp vụ; không nhận token có quyền đọc token ngoài nếu không cần.
5. Backend kiểm tra người dùng được xem lịch, lấy token trong ngữ cảnh đúng người, gọi API lịch đã cấu hình.
6. Backend trả dữ liệu lịch đã lọc, không trả phản hồi token của broker.
7. Token ngoài bị API từ chối thì backend yêu cầu kết nối lại theo luồng được hỗ trợ, không tự mở rộng scope hoặc dùng token của người khác.
8. Khi gỡ tích hợp, thu hồi/xóa dữ liệu theo chính sách của cả Keycloak, backend và provider.

Một client khác dùng cùng người dùng phải không nhận `broker.read-token` trong access token nếu không được phê duyệt. Đây là kiểm thử thiết yếu: user có quyền ở một nghiệp vụ không nên khiến mọi ứng dụng của user được đọc token ngoài.

## 13. Kiểm thử phân quyền và vòng đời

### Kiểm thử quyền Keycloak

- Client được phép với người dùng được phép đọc thành công khi có token lưu hợp lệ.
- Người dùng không có quyền bị từ chối.
- Client không được phép không nhận khả năng đọc trong token, dù cùng người dùng.
- Token hết hạn, sai issuer hoặc không đáp ứng audience bị từ chối theo kiểm tra áp dụng.
- Một realm role trùng tên không bị hiểu nhầm là quyền broker hợp lệ.
- Service account không tự lấy được token của một người dùng tùy ý.

### Kiểm thử provider và dữ liệu

- Alias không tồn tại, chưa liên kết hoặc chưa có token lưu được xử lý rõ ràng.
- Hai provider cùng người dùng không bị trả nhầm token.
- OIDC và SAML không bị giả định cùng định dạng phản hồi.
- Thay đổi cấu hình lưu/readable được thử với cả người dùng mới và cũ.
- API ngoài từ chối token sai audience, hết hạn hoặc đã thu hồi; backend không bỏ qua.

### Kiểm thử phạm vi ứng dụng

- Frontend không nhận token ngoài trong response, URL hoặc dữ liệu debug.
- Backend không chấp nhận target URL tùy ý để gắn credential.
- Log/APM/error tracker không chứa token hoặc header nhạy cảm.
- Cache phân tách đúng realm/người dùng/provider và hết hạn theo chính sách.
- Logout, gỡ liên kết, xóa cache và thu hồi được kiểm thử như các thao tác riêng.
- Refresh đồng thời và token rotation không dẫn tới việc sử dụng lặp credential sai cách.

Ghi kết quả cùng phiên bản Keycloak, provider, loại client, cấu hình role scope/audience và trạng thái token. Một lần gọi thành công bằng tài khoản quản trị không thay thế kiểm thử quyền tối thiểu cho người dùng thực tế.

## 14. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nội dung cần đối chiếu |
|---|---|
| Endpoint báo không đủ quyền | Client role `broker/read-token`, quyền user, scope client và audience trong token thực tế |
| User có role nhưng client vẫn không gọi được | Role có được phát hành trong access token của client đó không; token có đúng loại và còn hạn không |
| Lấy được dữ liệu nhưng API ngoài trả 401/403 | Loại token, issuer, audience, scope, thời hạn, thu hồi và quyền nghiệp vụ tại API ngoài |
| Lỗi chỉ với một provider | Alias, liên kết, Store Tokens, định dạng và hành vi provider |
| Có token Keycloak mới nhưng token ngoài vẫn cũ | Vòng đời refresh tách biệt và hành vi lưu/cập nhật của provider |
| Sau logout token ngoài vẫn dùng được | Logout và thu hồi token ngoài không phải cùng một thao tác |
| Client không liên quan cũng đọc được | Cấp role quá rộng, scope/audience hoặc cấu hình mặc định chưa giới hạn |
| Một người nhận dữ liệu của người khác | Ngữ cảnh phiên/backend và khóa cache, không chỉ endpoint Keycloak |

Không giải quyết lỗi quyền bằng cách cấp hàng loạt role quản trị hoặc mở toàn bộ scope. Xác định lớp lỗi trước: quyền đọc broker, dữ liệu lưu, vòng đời token hay quyền tại API ngoài.

## 15. Những nguyên tắc cần nhớ

- Đăng nhập qua broker không tự tạo nhu cầu phát token ngoài cho ứng dụng.
- Lưu token, cho user quyền đọc và cho client mang quyền đó là các quyết định riêng.
- `read-token` là client role của `broker`; phải xét token thực tế, scope và audience.
- Quyền đọc token không tự thu hẹp scope/audience của token ngoài và không tự giới hạn nghiệp vụ.
- Ưu tiên backend giữ credential và trả kết quả nghiệp vụ, tránh đưa token ngoài tới trình duyệt khi không cần.
- Token Keycloak và token ngoài có vòng đời refresh/thu hồi khác nhau.
- Logout, gỡ liên kết, xóa dữ liệu lưu và thu hồi ở provider phải được thiết kế riêng.
- Kiểm thử cả client không được phép, nhiều provider, cache và log là điều kiện để xác nhận quyền đã được giới hạn.