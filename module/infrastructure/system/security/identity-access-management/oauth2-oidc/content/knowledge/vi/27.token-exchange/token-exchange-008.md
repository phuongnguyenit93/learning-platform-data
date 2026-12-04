# Giữ dấu vết người dùng, ứng dụng và tác nhân trung gian

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi cho ứng dụng web, mobile và dịch vụ. Bài này tập trung vào một tình huống trong hệ thống nhiều dịch vụ: một người dùng khởi tạo hành động, ứng dụng gửi yêu cầu thay mặt người dùng, rồi một hoặc nhiều dịch vụ trung gian gọi API phía sau. Khi đổi token cho từng chặng, hệ thống phải giữ được ai là chủ thể, client nào khởi tạo yêu cầu và dịch vụ nào đang hành động.

OAuth 2.0 Token Exchange được mô tả trong RFC 8693. Cơ chế này cho phép một client gửi token đại diện cho chủ thể và, khi phù hợp, token đại diện cho tác nhân đang hành động để authorization server phát hành một token mới theo resource, audience, scope và chính sách đích. Token mới có thể mang thông tin về chủ thể và tác nhân để resource server đưa ra quyết định và ghi audit chính xác.

Các khái niệm trong bài áp dụng cho mọi ngôn ngữ, framework và nền tảng. Cấu trúc claim cụ thể và chính sách tin cậy cần được thống nhất giữa authorization server, client và resource server.

## Vì sao cần giữ cả danh tính người dùng và dịch vụ?

Giả sử người dùng Alice chọn xem đơn hàng trong ứng dụng. Ứng dụng gọi Orders Service; dịch vụ này tiếp tục gọi Billing Service để lấy trạng thái thanh toán. Có ít nhất ba danh tính cần phân biệt:

- **Chủ thể (subject):** Alice, người mà hành động hoặc quyền truy cập đang được thực hiện thay mặt.
- **Client:** ứng dụng đã xin token hoặc đang tương tác với authorization server, chẳng hạn `mobile-app`.
- **Tác nhân (actor):** dịch vụ hoặc thành phần hiện đang thực hiện lời gọi thay mặt chủ thể, chẳng hạn `orders-service`.

Nếu Orders Service chuyển tiếp access token ban đầu của Alice đến mọi dịch vụ, token đó có thể có audience quá rộng, scope không phù hợp và không thể hiện rõ dịch vụ trung gian đang gọi. Nếu Orders Service dùng client credentials của chính nó, Billing Service có thể chỉ thấy danh tính dịch vụ mà mất ngữ cảnh người dùng đã khởi tạo thao tác. Hai cách này đều làm giảm khả năng áp dụng quyền tối thiểu và điều tra sự cố.

Token Exchange cho phép Orders Service yêu cầu một access token mới dành riêng cho Billing Service, với quyền phù hợp và dấu vết chủ thể/tác nhân được authorization server xác nhận. Billing Service có thể kiểm tra cả quyền của Alice lẫn danh tính dịch vụ đang gọi.

## Phân biệt subject, client và actor

Ba khái niệm này có liên quan nhưng không thể thay thế cho nhau:

| Danh tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `sub` (subject) | Chủ thể mà token đại diện hoặc quyền truy cập được thực hiện thay mặt. | `alice` trong phạm vi issuer đã xác định. |
| OAuth `client_id` | Ứng dụng đăng ký với authorization server và yêu cầu token. | `mobile-app` hoặc `orders-service`. |
| Actor | Thành phần hiện đang hành động thay mặt subject. | `orders-service` gọi Billing API thay Alice. |

`sub` không phải lúc nào cũng là người dùng cuối. Trong luồng machine-to-machine, subject có thể là workload hoặc service account tùy mô hình cấp quyền. Khi có người dùng cuối, cần giữ danh tính người dùng riêng với danh tính client/service.

`client_id` cho biết client nào được authorization server xác thực tại token endpoint. Nó không tự chứng minh người dùng nào đang được đại diện hoặc dịch vụ nào đang thực hiện lời gọi ở một chặng sau. `azp` trong ID token OIDC có ý nghĩa về authorized party trong ngữ cảnh OIDC; không dùng nó như một thay thế tổng quát cho actor của access token.

Khi đối chiếu subject, phải xét cặp issuer và subject. Giá trị `sub=12345` từ hai issuer khác nhau có thể chỉ hai danh tính khác nhau. Không gộp subject giữa issuer hoặc tenant chỉ dựa vào chuỗi `sub`.

## Token Exchange hoạt động như thế nào?

Trong RFC 8693, client gửi yêu cầu tới token endpoint bằng grant type:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Các tham số cốt lõi gồm:

| Tham số | Vai trò |
|---|---|
| `grant_type` | Chỉ định Token Exchange grant. |
| `subject_token` | Token đại diện cho chủ thể mà client muốn hành động thay mặt. |
| `subject_token_type` | URI định danh loại của subject token. |
| `actor_token` | Token đại diện cho tác nhân đang hành động thay mặt subject; là tùy chọn theo giao thức. |
| `actor_token_type` | URI định danh loại actor token; cần có khi gửi `actor_token`. |
| `requested_token_type` | Loại token client mong muốn nhận; nếu bỏ qua, authorization server áp dụng loại mặc định theo RFC/chính sách. |
| `resource` | Protected resource mà token mới được yêu cầu sử dụng. Có thể lặp theo cú pháp và chính sách giao thức. |
| `audience` | Bên nhận dự kiến của token mới; có thể lặp theo cú pháp và chính sách giao thức. |
| `scope` | Các quyền client yêu cầu cho token mới. |

`subject_token_type` và `actor_token_type` dùng các URI token type đã được chuẩn hóa hoặc được hệ thống hỗ trợ. Ví dụ thường gặp là access token, JWT, ID token hoặc SAML 2.0 assertion theo URI định danh tương ứng. Không giả định authorization server chấp nhận mọi loại token; chỉ gửi loại mà server đã công bố và cấu hình hỗ trợ.

Client cũng phải xác thực tại token endpoint theo phương thức đã đăng ký. Việc có subject token không loại bỏ yêu cầu xác thực client. Nếu actor token được dùng, authorization server phải xác minh nguồn phát hành, chữ ký/trạng thái, thời hạn và quan hệ giữa actor với subject theo chính sách tin cậy.

## Ví dụ: dịch vụ đổi token cho API tiếp theo

Alice đăng nhập vào ứng dụng và nhận access token dành cho Orders API. Orders Service xác minh token đầu vào, xác định Alice là subject và dùng danh tính workload của chính nó để xin token mới dành cho Billing API.

Yêu cầu minh họa:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-service-client-credentials>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<alice-access-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=<orders-service-identity-token>&
actor_token_type=urn:ietf:params:oauth:token-type:jwt&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fapi.example.test%2Fbilling&
scope=billing.read
```

Đây là ví dụ khái niệm. Cách lấy và xác thực actor token phụ thuộc kiến trúc; một số hệ thống dùng token workload, một số dùng client authentication hoặc cơ chế tin cậy khác để xác định actor. Nếu gửi `actor_token`, `actor_token_type` phải mô tả đúng loại token. Không dùng một chuỗi định danh tự khai trong request làm bằng chứng danh tính actor.

Authorization server kiểm tra subject token, actor token nếu có, client đã xác thực, quyền được ủy quyền và chính sách cho Billing API. Nếu được phép, server phát hành token mới. Token response thường có `access_token`, `issued_token_type`, `token_type` và các trường thời hạn/phạm vi theo đặc tả.

Billing Service xác minh token mới, kiểm tra issuer, audience/resource, thời hạn, scope và thông tin actor/subject mà nó cần. Ví dụ, API chỉ chấp nhận `billing.read` nếu token dành cho Billing API và actor được phép thực hiện hành động đó thay mặt Alice.

## Impersonation và delegation

Hai mô hình phổ biến cần được phân biệt rõ:

**Impersonation (mạo danh theo chính sách):** dịch vụ được phép hành động với danh tính subject như thể là subject. Hệ thống nhận request có thể chỉ thấy subject và không nhất thiết phân biệt actor trong quyết định nghiệp vụ. Mô hình này có thể làm mất dấu vết dịch vụ trung gian nếu actor không được giữ riêng trong token hoặc audit. Chỉ dùng khi authorization server và resource server có chính sách rõ ràng, quyền impersonation được cấp rất hạn chế và audit vẫn ghi nhận dịch vụ thực hiện.

**Delegation (ủy quyền hành động):** subject vẫn là chủ thể được đại diện, nhưng token thể hiện thêm actor đang hành động thay mặt subject. Resource server có thể áp dụng chính sách kết hợp: Alice có quyền gì, Orders Service được phép làm gì thay Alice, và thao tác nào được phép ở Billing API.

RFC 8693 cung cấp các thành phần để biểu diễn subject và actor, nhưng không tự định nghĩa chính sách nghiệp vụ cho mọi hệ thống. Tổ chức phải quy định khi nào được impersonate, khi nào cần delegation, actor nào được phép, quyền nào được chuyển tiếp và cách ghi audit.

Ví dụ:

| Tình huống | Subject | Actor | Quyết định cần xem xét |
|---|---|---|---|
| Alice tự xem đơn hàng qua ứng dụng | Alice | Ứng dụng hoặc backend đang thực hiện lời gọi | Alice có `orders.read`; client được phép yêu cầu quyền này. |
| Orders Service lấy trạng thái thanh toán thay Alice | Alice | Orders Service | Alice có quyền xem trạng thái; Orders Service được phép gọi Billing API cho mục đích đó. |
| Tác vụ nền do scheduler khởi tạo | Service account hoặc người dùng được ủy quyền theo thiết kế | Scheduler/worker | Kiểm tra quyền workload và chủ thể liên quan; không gán giả một người dùng nếu không có. |

Không nên dùng impersonation chỉ vì nó đơn giản hơn. Nếu cần truy vết tác nhân trung gian hoặc phân biệt quyền của dịch vụ với quyền người dùng, delegation thường thể hiện ngữ cảnh tốt hơn.

## Giữ dấu vết trong JWT: `sub` và `act`

RFC 8693 định nghĩa claim `act` để biểu diễn actor trong JWT. `sub` tiếp tục biểu diễn subject. Claim `act` có dạng JSON object; trường `sub` bên trong object xác định actor. Ví dụ access token mới có thể chứa:

```json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": "https://api.example.test/billing",
  "scope": "billing.read",
  "act": {
    "sub": "orders-service"
  }
}
```

Trong ví dụ, `sub` là Alice, còn `act.sub` là Orders Service đang hành động thay mặt Alice. Resource server phải diễn giải claim theo issuer tin cậy và chính sách đã thống nhất; không coi một claim `act` tự khai trong token chưa xác minh là bằng chứng.

Claim `act` có thể được lồng nhau để biểu diễn chuỗi tác nhân. Ví dụ, một dịch vụ tổng hợp gọi Orders Service, rồi Orders Service gọi Billing Service. Token ở chặng cuối có thể biểu diễn actor hiện tại và chuỗi actor trước đó theo cấu trúc `act` lồng nhau mà authorization server phát hành. Cần thống nhất cách đọc chuỗi này giữa các dịch vụ; không tự ghép hoặc sửa claim actor ở phía client.

RFC 8693 cũng mô tả claim `may_act` để thể hiện một actor được phép hành động thay mặt subject theo chính sách. Nếu dùng claim này, authorization server phải kiểm tra quan hệ được ủy quyền trước khi phát token. Sự hiện diện của `may_act` không phải giấy phép để bất kỳ client nào tự nhận actor tương ứng.

Không phải mọi access token đều là JWT hoặc chứa `act`. Với opaque token, resource server có thể lấy thông tin tương ứng qua introspection nếu authorization server hỗ trợ. Nếu token không cung cấp actor context mà API cần để ra quyết định, API không nên tự suy ra actor từ header tùy ý hoặc từ tên service trong request; hãy bổ sung cơ chế xác thực workload và hợp đồng claim rõ ràng.

## Giữ dấu vết qua nhiều chặng dịch vụ

Trong hệ thống nhiều dịch vụ, mỗi chặng nên nhận token có audience phù hợp với chính nó. Ví dụ:

```text
Alice
  |
  | access token: sub=alice, aud=Orders API
  v
Orders Service
  |
  | token exchange: subject=Alice, actor=Orders Service
  | resource=Billing API, scope=billing.read
  v
Billing Service
  |
  | token exchange tiếp nếu cần, với subject và actor chain được bảo toàn
  v
Invoice Service
```

Mỗi lần đổi token cần trả lời các câu hỏi:

1. Chủ thể gốc là ai và được xác định bởi issuer nào?
2. Client nào đang yêu cầu token exchange và đã xác thực ra sao?
3. Dịch vụ nào hiện đang hành động thay mặt subject?
4. Actor có được phép hành động thay mặt subject trong luồng này không?
5. Resource đích là gì và scope tối thiểu cần cấp là gì?
6. Token mới hết hạn khi nào và có cần sender constraint không?

Khi chuyển từ Orders Service sang Billing Service, không đổi `sub` thành `orders-service` chỉ để ghi nhận caller. Giữ Alice ở vai trò subject và biểu diễn Orders Service ở actor context. Nếu API cần cả thông tin client, giữ thông tin client theo claim hoặc audit field phù hợp với hợp đồng token; không nhồi mọi danh tính vào một trường.

Nếu chặng sau tiếp tục đổi token, authorization server phải xây dựng actor chain từ thông tin đã xác minh và chính sách tin cậy. Dịch vụ trung gian không được tự chèn `act` giả vào JWT, sửa token đã ký hoặc sao chép claim actor từ input không tin cậy.

## Nguyên tắc tin cậy và giới hạn quyền

Token Exchange là điểm quyết định bảo mật quan trọng. Authorization server cần:

- Xác minh subject token bằng issuer và loại token được tin cậy; kiểm tra chữ ký hoặc introspection, audience, thời hạn, trạng thái và các ràng buộc cần thiết.
- Xác thực client đang gọi token endpoint và áp dụng chính sách riêng cho client đó.
- Nếu có actor token, xác minh actor token và kiểm tra actor có quyền đại diện subject hay không.
- Kiểm tra `may_act` hoặc quan hệ delegation theo chính sách nếu hệ thống dùng cơ chế này.
- Chỉ cấp resource/audience mà client và subject được phép truy cập.
- Giới hạn scope của token mới trong quyền đã được cấp và mục đích của chặng tiếp theo; không nâng quyền chỉ vì đổi token.
- Chọn thời hạn ngắn phù hợp với tác vụ và xem xét sender-constrained token khi cần.
- Không phát hành token chỉ dựa vào một `sub`, `actor` hoặc resource URI do client tự khai mà không có bằng chứng tin cậy.

Token Exchange không phải cách biến token đầu vào thành token có quyền rộng hơn. Token mới nên được thu hẹp theo API đích, scope và thời hạn. Nếu cần thêm quyền, phải có quy trình cấp quyền/consent phù hợp; không xem token exchange là con đường bỏ qua consent hoặc authorization policy.

## Resource server kiểm tra gì?

Resource server phải xác minh token mới trước khi xử lý request:

| Kiểm tra | Mục đích |
|---|---|
| Issuer và chữ ký/trạng thái | Xác nhận token đến từ authorization server được tin cậy và còn hợp lệ. |
| Audience/resource | Đảm bảo token dành cho API hiện tại. |
| Thời hạn và các claim thời gian | Ngăn dùng token hết hạn hoặc chưa có hiệu lực. |
| Scope/permission | Kiểm tra quyền của thao tác cụ thể. |
| Subject (`sub`) | Xác định người dùng hoặc workload mà quyền đang đại diện, trong phạm vi issuer. |
| Actor (`act`) nếu được dùng | Kiểm tra dịch vụ nào đang hành động thay mặt subject và actor có được phép hay không. |
| Client context nếu chính sách yêu cầu | Phân biệt ứng dụng đã xin token với subject và actor. |
| Sender constraint nếu có | Xác nhận token được trình bày bởi đúng client/khóa ràng buộc, chẳng hạn mTLS hoặc DPoP. |

Không phải mọi API đều cần tự áp dụng toàn bộ chính sách delegation. Tuy nhiên, nếu actor ảnh hưởng đến quyết định truy cập, API phải yêu cầu actor context đáng tin và từ chối khi thiếu hoặc sai. Không suy luận rằng subject có quyền thì mọi service trung gian cũng được quyền thực hiện mọi thao tác.

## Audit: ghi lại ai đã làm gì thay mặt ai

Audit log cần cho phép điều tra cả chủ thể lẫn chuỗi tác nhân. Tùy hệ thống, một bản ghi có thể gồm:

- Thời điểm, request/correlation ID và API đích.
- Issuer và subject identifier đã xác minh.
- Client ID đã xác thực tại chặng liên quan.
- Actor hiện tại và actor chain đã xác minh nếu có.
- Audience/resource và scope/permission được sử dụng.
- Kết quả quyết định truy cập và hành động nghiệp vụ.
- `jti` hoặc mã định danh token khi có và phù hợp để đối chiếu.

Không ghi access token, refresh token, subject token, actor token, client secret hoặc private key nguyên vẹn vào log. Nếu cần liên kết sự kiện với token, dùng định danh hoặc dấu vân tay được thiết kế cho audit, hạn chế quyền đọc log và áp dụng thời hạn lưu giữ phù hợp.

Audit phải phân biệt người yêu cầu và dịch vụ thực thi. Ví dụ, log chỉ ghi `orders-service updated invoice` sẽ thiếu ngữ cảnh Alice đã khởi tạo yêu cầu. Log chỉ ghi `alice updated invoice` lại che mất dịch vụ trung gian thực hiện hành động. Khi có delegation, lưu cả hai theo trường riêng.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng client ID thay cho subject | Mất danh tính người dùng được đại diện. | Giữ subject theo issuer và subject identifier đã xác minh. |
| Dùng `sub` để ghi tên dịch vụ trung gian | Ghi đè danh tính người dùng hoặc workload gốc. | Dùng actor context riêng như `act` theo RFC 8693. |
| Chỉ chuyển tiếp access token ban đầu | Audience/scope có thể quá rộng và không phản ánh chặng dịch vụ mới. | Đổi token cho resource đích với quyền tối thiểu. |
| Dùng client credentials mà bỏ ngữ cảnh người dùng | API phía sau chỉ thấy service account, khó áp dụng quyền theo người dùng. | Dùng Token Exchange với subject và actor context khi nghiệp vụ cần delegation. |
| Tin actor do client tự khai | Client có thể giả mạo service khác. | Xác thực client/actor token và kiểm tra quan hệ delegation tại authorization server. |
| Tự chèn claim `act` vào token | Actor chain không còn đáng tin hoặc chữ ký không hợp lệ. | Để authorization server phát hành claim actor từ bằng chứng đã xác minh. |
| Cấp token mới với scope rộng hơn | Token exchange trở thành đường nâng quyền. | Giới hạn token mới theo grant, scope, audience và chính sách. |
| Không kiểm tra audience ở API đích | Token của API khác có thể bị chấp nhận. | Mỗi resource server xác minh audience/resource của chính mình. |
| Chỉ ghi actor hoặc chỉ ghi subject trong audit | Không thể tái dựng ai khởi tạo và ai thực thi hành động. | Ghi subject, client, actor và request context thành trường riêng. |
| Ghi token thô vào log | Credential có thể bị đánh cắp qua hệ thống quan sát. | Redact token; dùng định danh audit an toàn. |

## Checklist triển khai Token Exchange

- [ ] Xác định rõ subject, client và actor trong từng luồng nghiệp vụ.
- [ ] Chỉ dùng RFC 8693 khi authorization server và resource server hỗ trợ đúng loại token cùng chính sách cần thiết.
- [ ] Xác thực client tại token endpoint; xác minh subject token và actor token nếu có.
- [ ] Dùng đúng `subject_token_type` và `actor_token_type`; không giả định mọi định dạng token đều được chấp nhận.
- [ ] Kiểm tra quyền actor được hành động thay mặt subject; không tin actor do request tự khai.
- [ ] Giữ `sub` của subject và biểu diễn actor riêng; xác định rõ cách xử lý actor chain.
- [ ] Cấp token mới cho resource/audience đích với scope và thời hạn tối thiểu.
- [ ] Resource server xác minh issuer, audience, thời hạn, scope, subject và actor theo chính sách.
- [ ] Không chuyển ID token thành access token theo cách tùy tiện; chỉ dùng token type được authorization server hỗ trợ và có chính sách rõ.
- [ ] Không cho token exchange vượt qua consent, grant hoặc authorization policy.
- [ ] Ghi audit đủ subject, client, actor, resource, quyền và kết quả nhưng không ghi token thô.
- [ ] Kiểm thử actor không được ủy quyền, subject token sai audience, token hết hạn, scope vượt quyền và chuỗi dịch vụ nhiều chặng.

Token Exchange giúp giữ ngữ cảnh người dùng và dịch vụ trong kiến trúc nhiều tầng. Khi subject, client và actor được xác minh và biểu diễn riêng, hệ thống có thể cấp token đúng API, giới hạn quyền cho từng chặng và ghi lại đầy đủ ai đã thực hiện hành động thay mặt ai.
