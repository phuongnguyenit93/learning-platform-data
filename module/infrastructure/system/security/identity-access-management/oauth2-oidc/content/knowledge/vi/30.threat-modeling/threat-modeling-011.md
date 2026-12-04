# Client đặc quyền bị lộ và leo thang qua token exchange

OAuth 2.0 Token Exchange cho phép một client đổi token đầu vào lấy token mới phù hợp với ngữ cảnh truy cập khác, chẳng hạn token có audience dành cho dịch vụ downstream hoặc token đại diện cho một subject mà workload đang hành động thay mặt. Cơ chế này hữu ích trong kiến trúc nhiều dịch vụ, nhưng tạo ra một ranh giới quyền lực mới: client được phép exchange có thể yêu cầu authorization server (AS) phát hành credential cho tài nguyên khác.

Nếu một client đặc quyền bị lộ, attacker có thể dùng chính quyền exchange của client để mở rộng phạm vi truy cập. Rủi ro tăng mạnh khi AS cho phép client tự chọn audience và scope quá rộng, chấp nhận subject token không đúng issuer hoặc không đúng ngữ cảnh, hoặc không ràng buộc subject với actor. Khi đó, token exchange có thể trở thành đường leo thang quyền, di chuyển ngang giữa dịch vụ hoặc truy cập dữ liệu tenant khác.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, cần xem token exchange là một quyết định ủy quyền có policy riêng. Client authentication chỉ chứng minh client nào đang gọi AS; nó không tự chứng minh client được phép hành động thay mặt mọi subject hoặc truy cập mọi resource. Bài học này áp dụng cho ứng dụng web, mobile và dịch vụ, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Token exchange tạo ra ranh giới tin cậy mới

RFC 8693 định nghĩa OAuth 2.0 Token Exchange. Client gửi một token đầu vào, thường là `subject_token`, và có thể gửi thêm `actor_token`, đến token endpoint của AS. Client yêu cầu một loại token đầu ra, resource/audience hoặc scope phù hợp với thao tác downstream. AS xác minh các token và danh tính client, áp dụng policy rồi quyết định có phát hành token mới hay không.

Ví dụ kiến trúc:

```text
Người dùng -> Orders API -> Inventory API
                  |
                  +---- Token Exchange ----> Authorization Server
```

Client ban đầu có token dành cho Orders API. Orders API cần gọi Inventory API thay mặt người dùng. Nó có thể yêu cầu AS đổi token đầu vào thành token mới có audience của Inventory API và scope `inventory.read`. Inventory API sau đó xác minh token dành cho chính nó.

Token exchange không phải thao tác “đổi chuỗi token” đơn thuần. AS đang đưa ra quyết định rằng một actor cụ thể được phép hành động thay mặt một subject, trong phạm vi resource và quyền được yêu cầu. Nếu policy của AS quá rộng, client có thể đổi một token có quyền hạn chế thành token có quyền lớn hơn.

## 2. Thành phần và tài sản cần bảo vệ

Một threat model nên xác định các thành phần có quyền hoặc dữ liệu nhạy cảm:

| Thành phần/tài sản | Giá trị cần bảo vệ | Hậu quả khi bị kiểm soát |
| --- | --- | --- |
| Client đặc quyền / workload identity | Client ID, private key, client secret, chứng thư hoặc workload credential. | Attacker mạo danh client hợp lệ để gọi token endpoint. |
| Subject token | Danh tính người dùng hoặc workload được đại diện, audience và scope hiện có. | Attacker có thể yêu cầu exchange bằng ngữ cảnh subject bị đánh cắp. |
| Actor token / actor identity | Danh tính dịch vụ thực hiện hành động thay mặt subject. | Attacker giả mạo actor hoặc làm sai lệch chuỗi delegation. |
| Token endpoint và exchange policy | Quy tắc xác minh, giới hạn audience, scope, tenant và quan hệ delegation. | Policy quá rộng có thể phát hành token vượt quyền. |
| Signing keys và JWKS | Khả năng phát hành và xác minh token. | Khóa ký bị lộ có thể làm giả token trên phạm vi rộng. |
| Downstream resource server | API, dữ liệu và hành động được bảo vệ. | Token sai audience hoặc quyền rộng có thể được chấp nhận. |
| Tenant và object data | Dữ liệu của từng tổ chức, người dùng hoặc khách hàng. | Rò rỉ dữ liệu chéo tenant, sửa/xóa trái phép. |
| Audit, log và trace | Bằng chứng về ai yêu cầu token nào và vì sao. | Token bị lộ hoặc không thể điều tra chuỗi delegation. |

Các bên tham gia gồm người dùng/subject, client đặc quyền/actor, AS hoặc Security Token Service (STS), resource server downstream và nền tảng vận hành như KMS, secret manager, CI/CD, container platform cùng hệ thống quan sát.

## 3. Luồng token exchange và các điểm quyết định

Luồng khái quát theo RFC 8693:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Orders API / privileged client
    participant AS as Authorization Server
    participant B as Inventory API
    U->>A: Yêu cầu đặt hàng + token dành cho A
    A->>A: Xác minh subject token và quyền tại A
    A->>AS: Token Exchange + client authentication
    Note over A,AS: subject_token, actor context, audience=B, scope hẹp
    AS->>AS: Xác minh client, subject, actor và delegation policy
    AS-->>A: Token mới dành cho B hoặc từ chối
    A->>B: API request + token mới
    B->>B: Xác minh issuer, audience, scope và object policy
    B-->>A: Kết quả
    A-->>U: Kết quả nghiệp vụ
```

Các điểm quyết định bảo mật:

1. A có được phép gọi token endpoint và sử dụng grant Token Exchange không?
2. Subject token có hợp lệ, đúng issuer, còn hạn và có ngữ cảnh phù hợp không?
3. Actor là ai? Client authentication có đại diện đúng workload không?
4. Actor có được phép hành động thay mặt subject này không?
5. Resource/audience được yêu cầu có nằm trong tập resource mà actor được phép truy cập không?
6. Scope yêu cầu có nằm trong quyền tối đa mà subject, actor và policy cho phép không?
7. Token đầu ra có bị giới hạn về thời hạn, loại token và sender constraint không?
8. Downstream API có xác minh token đầu ra và kiểm tra quyền nghiệp vụ riêng không?

Mỗi câu hỏi cần có policy rõ ràng. Không để AS mặc định chấp nhận mọi audience hoặc scope do client gửi.

## 4. Các tham số Token Exchange và cách hiểu an toàn

Request Token Exchange thường sử dụng các tham số được định nghĩa trong RFC 8693:

| Tham số | Ý nghĩa | Rủi ro cần kiểm soát |
| --- | --- | --- |
| `grant_type` | Giá trị `urn:ietf:params:oauth:grant-type:token-exchange`. | Chỉ client được đăng ký và policy cho phép mới được dùng grant. |
| `subject_token` | Token đại diện cho subject. | Phải xác minh issuer, chữ ký/introspection, audience, thời hạn, loại token và mục đích sử dụng. |
| `subject_token_type` | URI định danh loại subject token. | Không tin loại token do client khai báo nếu nội dung và profile không khớp. |
| `actor_token` | Token đại diện cho actor thực hiện delegation, nếu flow sử dụng. | Phải xác minh danh tính actor và quan hệ với client đang xác thực. |
| `actor_token_type` | URI định danh loại actor token. | Áp dụng allowlist loại token được hỗ trợ. |
| `requested_token_type` | Loại token đầu ra được yêu cầu. | Chỉ cấp loại token AS hỗ trợ và phù hợp với resource server đích. |
| `audience` | Định danh người nhận dự kiến của token đầu ra. | Không cho client chọn resource bất kỳ chỉ vì resource tồn tại. |
| `resource` | Định danh resource theo cơ chế resource indicator. | Kiểm tra resource thuộc policy và client registration được phép. |
| `scope` | Quyền yêu cầu cho token đầu ra. | Giao với quyền subject, actor, client và resource; không nâng quyền tùy ý. |

Ví dụ request minh họa:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<subject-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=https%3A%2F%2Finventory.api.example&
scope=inventory.read
```

Đây là ví dụ rút gọn. Cách xác thực client, audience/resource, actor token và token type phụ thuộc profile cùng policy của AS. Một số nền tảng dùng tên gọi “on-behalf-of” cho cơ chế riêng; cần xác định semantics thực tế, không suy luận rằng mọi triển khai có hành vi giống nhau.

## 5. Mô hình subject, actor và client

Ba danh tính này có thể khác nhau:

- **Subject:** chủ thể mà quyền truy cập đại diện, thường là người dùng cuối.
- **Actor:** dịch vụ hoặc workload đang thực hiện hành động thay mặt subject.
- **OAuth client:** client đã xác thực với AS để gửi yêu cầu token exchange.

Trong một số kiến trúc, client và actor là cùng một workload. Trong kiến trúc khác, một gateway hoặc token broker xác thực thay cho workload thực hiện hành động. AS cần biết chính xác quan hệ này và không gộp ba khái niệm thành một định danh không rõ nguồn.

Token đầu ra có thể thể hiện subject trong `sub` và actor trong claim `act` theo RFC 8693/profile tương ứng. Actor chain có thể được biểu diễn lồng nhau khi nhiều dịch vụ lần lượt delegation. Không tự tạo hoặc tin claim actor tùy ý nếu issuer/profile không định nghĩa; resource server phải xác minh token và chỉ tin claim từ issuer được cấu hình.

Ví dụ ngữ cảnh:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "https://inventory.api.example",
  "scope": "inventory.read",
  "act": {
    "sub": "orders-service"
  }
}
```

Payload trên chỉ minh họa subject và actor. Không nên coi `act.sub` là dữ liệu tự xác thực; toàn bộ token phải được xác minh chữ ký, issuer, audience và các điều kiện khác.

## 6. Threat scenario: credential của client đặc quyền bị đánh cắp

Giả sử `orders-service` có private key dùng để xác thực với AS và được phép exchange token cho một số API. Private key bị lộ qua image build, secret store cấu hình sai, CI log hoặc máy chạy workload bị xâm nhập.

Attacker có thể:

1. Mạo danh `orders-service` để xác thực với token endpoint.
2. Gửi subject token mà attacker lấy được hoặc token của một người dùng bị xâm nhập.
3. Yêu cầu audience là Payment API, Admin API hoặc resource khác ngoài nhu cầu ban đầu.
4. Yêu cầu scope rộng hơn như `payments.refund` hoặc `tenant.admin`.
5. Lặp lại exchange để tạo nhiều access token trước khi credential bị thu hồi.
6. Dùng token đầu ra để truy cập downstream API hoặc di chuyển ngang sang dịch vụ khác.

Rủi ro không chỉ phụ thuộc private key có bị lộ hay không. Nếu AS đã cấu hình `orders-service` được exchange sang nhiều resource với scope rộng, một sự cố credential nhỏ có thể trở thành sự cố toàn hệ thống.

```mermaid
flowchart TD
    A[Credential của client đặc quyền bị lộ] --> B[Attacker mạo danh client với AS]
    B --> C[Gửi subject token và yêu cầu exchange]
    C --> D{AS policy có giới hạn actor, audience, scope?}
    D -->|Không| E[AS phát token vượt quyền]
    E --> F[Truy cập API downstream / tenant khác]
    D -->|Có| G[Từ chối hoặc chỉ cấp token phạm vi hẹp]
```

## 7. Threat scenario: confused deputy và delegation giả mạo

Một client có thể được phép gọi AS và có quyền truy cập resource B trong một số tác vụ. Attacker gửi cho client một subject token hoặc yêu cầu có nội dung do attacker kiểm soát, khiến client dùng quyền của chính nó để exchange token cho hành động mà người dùng không được phép.

Đây là dạng confused deputy: dịch vụ hợp lệ bị dụ sử dụng quyền của nó trong ngữ cảnh không được chủ thể ủy quyền. Các dấu hiệu:

- Client không kiểm tra subject token có liên quan đến request nghiệp vụ hay không.
- AS chỉ kiểm tra client authentication mà không xét subject/actor relationship.
- Client cho phép người dùng chỉ định audience hoặc scope tùy ý.
- Token exchange được thực hiện trước khi kiểm tra quyền của subject tại API nguồn.
- Token đầu ra không ghi nhận hoặc không ràng buộc actor.

Biện pháp là kiểm tra quyền tại API nguồn trước khi exchange, ràng buộc subject với actor và transaction, giới hạn resource/scope theo policy server-side, đồng thời yêu cầu downstream API xác minh lại quyền object/tenant.

## 8. Threat scenario: leo thang audience và scope

Nếu AS chấp nhận mọi `audience` và `scope` mà client yêu cầu, client đặc quyền có thể đổi một token `orders.read` thành token `admin-api` với scope `admin.write`. Chữ ký token đầu ra vẫn hợp lệ vì AS đã phát hành nó; lỗi nằm ở quyết định authorization trước khi phát hành.

AS cần tính quyền đầu ra từ giao của nhiều tập quyền:

```text
allowed = policy(
    authenticated_client,
    subject,
    actor,
    requested_resource,
    requested_scope,
    tenant,
    business_context
)
```

Một nguyên tắc bảo thủ là:

```text
granted_scope <= intersection(
    subject_permissions,
    actor_permissions,
    client_allowed_scopes,
    resource_allowed_scopes,
    delegation_policy
)
```

Đây là mô hình tư duy, không phải thuật toán chuẩn bắt buộc của RFC 8693. Policy thực tế có thể phức tạp hơn, nhưng phải bảo đảm token exchange không tự tạo quyền mà subject, actor, client hoặc resource policy không cho phép.

## 9. Threat scenario: subject token sai ngữ cảnh

Một subject token hợp lệ về chữ ký vẫn có thể không phù hợp để exchange. Ví dụ token được cấp cho một API khác, token dành cho authentication, token của issuer không được tin cậy hoặc token đã hết hạn.

AS cần kiểm tra:

- Issuer thuộc trust configuration của AS.
- Chữ ký hoặc trạng thái opaque token được xác minh bằng cơ chế phù hợp.
- Token chưa hết hạn, chưa bị thu hồi và đáp ứng `nbf` nếu có.
- Token type đúng với `subject_token_type` được yêu cầu.
- Audience và resource phù hợp với mục đích delegation.
- Subject có quyền hoặc grant cho phép hành động cần thực hiện.
- Tenant context và membership không bị suy diễn từ dữ liệu client tùy ý.

Không chấp nhận ID Token như subject access token chỉ vì cả hai đều có dạng JWT. ID Token dành cho OIDC client xác minh authentication; access token dành cho resource server. Token exchange phải kiểm tra token type và mục đích theo profile.

## 10. Thiết kế policy Token Exchange theo allowlist

Không nên cho client tự do yêu cầu mọi resource. Mỗi client đặc quyền cần policy cụ thể:

| Policy dimension | Câu hỏi cần trả lời |
| --- | --- |
| Client identity | Client ID/workload nào được phép exchange? |
| Subject token issuer/type | Issuer và loại subject token nào được chấp nhận? |
| Actor identity | Actor nào được phép thực hiện delegation? |
| Subject constraints | Subject nào, tenant nào hoặc nhóm subject nào được phép? |
| Target resource | Client được exchange tới audience/resource nào? |
| Scope ceiling | Scope tối đa cho từng target là gì? |
| Token type | Loại token đầu ra nào được phép? |
| Lifetime | Token đầu ra có TTL tối đa bao lâu? |
| Sender constraint | Token đầu ra có cần gắn với mTLS certificate hoặc DPoP key không? |
| Context | Có cần transaction ID, approval, amount limit hoặc purpose cụ thể không? |

Ví dụ policy minh họa:

```yaml
client: orders-service
subject_token_issuers:
  - https://identity.example.com
allowed_targets:
  - resource: https://inventory.api.example
    scopes:
      - inventory.read
      - inventory.reserve
  - resource: https://payments.api.example
    scopes:
      - payments.authorize
max_token_lifetime_seconds: 300
require_actor_context: true
require_sender_constraint: true
deny_cross_tenant: true
```

Đây là policy minh họa, không phải cấu trúc cấu hình chuẩn của mọi AS. Điều quan trọng là mỗi client chỉ được cấp tập target và scope cần thiết; không dùng một allowlist rộng như `*.internal.example` hoặc `admin.*`.

## 11. Bảo vệ client credential và workload identity

Client đặc quyền thường xác thực với AS bằng client secret, `private_key_jwt`, mTLS hoặc workload identity. Mức bảo vệ credential quyết định attacker có thể mạo danh client dễ đến đâu.

Các biện pháp:

- Ưu tiên private key hoặc workload identity có thể xoay vòng, có định danh và audit rõ ràng thay vì shared secret dài hạn.
- Lưu private key/secret trong KMS, HSM hoặc secret manager; giới hạn principal được phép đọc/sử dụng.
- Không đóng gói credential trong source code, container image, mobile binary, file cấu hình hoặc CI artifact.
- Dùng credential riêng cho từng workload và môi trường; không chia sẻ một key giữa production, staging và developer laptop.
- Hạn chế quyền đọc secret và quyền gọi token endpoint độc lập; người có thể deploy không nhất thiết được đọc private key.
- Xoay credential định kỳ và có quy trình khẩn cấp khi nghi ngờ compromise.
- Theo dõi việc sử dụng credential từ workload identity, network path và thời điểm bất thường.
- Nếu dùng mTLS, kiểm tra certificate binding và private-key possession, không chỉ dựa vào header do proxy tự khai.

Không dùng client authentication như bằng chứng duy nhất cho quyền delegation. Client authentication trả lời “ai đang gọi AS”; policy exchange còn phải trả lời “client này được hành động thay mặt subject nào, tới resource nào và với quyền gì”.

## 12. Giới hạn token đầu ra

Ngay cả khi policy cho phép exchange, token đầu ra nên có blast radius nhỏ:

- Audience chỉ chứa resource server đích.
- Scope chỉ đủ cho thao tác hiện tại.
- TTL ngắn theo mức rủi ro và thời gian thực hiện nghiệp vụ.
- Sender constraint bằng mTLS hoặc DPoP nếu hạ tầng hỗ trợ và phù hợp.
- Subject và actor context rõ ràng theo profile.
- Không cấp refresh token downstream nếu không có yêu cầu và policy riêng.
- Không cho token đầu ra tự động được exchange tiếp sang resource khác nếu actor chain/policy không cho phép.

Resource server downstream vẫn phải kiểm tra issuer, audience, thời hạn, scope và object-level authorization. Nó không nên tin rằng AS đã kiểm tra mọi điều kiện nghiệp vụ tại resource server.

## 13. Chặn delegation chain và vòng lặp không kiểm soát

Trong kiến trúc nhiều tầng, A có thể exchange token sang B, rồi B lại exchange sang C. Nếu không giới hạn actor chain, một credential bị compromise có thể lan qua nhiều dịch vụ.

Kiểm soát cần có:

- Định nghĩa dịch vụ nào được phép làm actor tiếp theo.
- Giới hạn độ sâu delegation chain hoặc chỉ cho phép các chuỗi đã phê duyệt.
- Không cho phép actor tự thêm chính mình hoặc một actor không được tin cậy vào chain.
- Ràng buộc mỗi lần exchange với resource và scope cụ thể.
- Kiểm tra `act`/actor context theo issuer và profile; không tin claim actor do client tự khai.
- Chặn vòng lặp A→B→A và exchange lặp để mở rộng quyền.
- Ghi audit toàn bộ actor chain nhưng không ghi token thô.

Một token được cấp cho B không nên tự động cho phép B đổi sang token quản trị C. Mỗi bước delegation cần một quyết định mới của AS theo policy riêng.

## 14. Tenant boundary trong token exchange

Nếu subject có quyền tại nhiều tenant, client không được tự chọn tenant tùy ý để yêu cầu token. Tenant phải được xác minh từ claim do issuer tin cậy phát hành, session/membership server-side hoặc hệ thống policy có thẩm quyền.

AS cần kiểm tra:

- Subject có membership đang hoạt động tại tenant được yêu cầu không?
- Client/actor có được phép thực hiện thao tác trong tenant đó không?
- Target resource có thuộc tenant hoặc vùng dữ liệu được phép không?
- Scope có bị giới hạn theo tenant và vai trò không?
- Token đầu ra có thể bị dùng ở tenant khác không?

Resource server downstream cũng phải kiểm tra tenant context và object-level authorization. Một token có `tenant_id` không thay thế việc kiểm tra object thuộc tenant đó và subject có quyền trên object hay không.

Không lấy tenant từ query parameter hoặc body request rồi chuyển thẳng thành claim trong token đầu ra. Đây là đường phổ biến để biến client đặc quyền thành confused deputy cross-tenant.

## 15. Giám sát token exchange và phát hiện bất thường

Token exchange tạo ra sự kiện có thể được giám sát mà không lưu token. AS và client nên ghi nhận:

- Client ID/workload identity đã xác thực.
- Issuer và loại subject token, không ghi token nguyên bản.
- Subject và actor identifier theo cách bảo vệ dữ liệu cá nhân.
- Target audience/resource và scope được yêu cầu/cấp.
- Tenant hoặc business context nếu được phép ghi.
- Kết quả allow/deny và policy rule ID.
- Thời điểm, request/correlation ID, token lifetime và sender-constraint type.
- Dấu hiệu replay, request rate, target mới hoặc scope bất thường.

Các tín hiệu cảnh báo:

- Client yêu cầu audience chưa từng sử dụng hoặc ngoài allowlist.
- Scope được yêu cầu tăng đột ngột hoặc vượt mẫu thông thường.
- Nhiều subject không liên quan được exchange bởi một workload.
- Một client exchange liên tục tới nhiều tenant hoặc resource.
- Token exchange tăng mạnh từ IP, region hoặc workload instance lạ.
- Credential bị sử dụng sau khi workload đã bị thu hồi hoặc thay thế.
- Actor chain dài bất thường hoặc có vòng lặp.

Không dùng token, refresh token, private key hoặc secret làm log field, metric label hay trace attribute. Nếu cần liên kết sự kiện, dùng request ID và fingerprint được tạo bằng cơ chế không để lộ credential.

## 16. Xử lý sự cố khi client đặc quyền bị compromise

Khi có dấu hiệu client credential bị lộ, cần giới hạn khả năng exchange càng sớm càng tốt:

1. **Disable hoặc suspend client registration** nếu có thể; chặn token exchange grant cho client bị ảnh hưởng.
2. **Thu hồi credential**: xoay private key/secret/certificate và loại bỏ credential cũ khỏi KMS, secret manager, CI/CD và workload.
3. **Giới hạn token đã phát hành**: dùng revocation/introspection/denylist hoặc session-version mechanism nếu được hỗ trợ; đánh giá access token còn hiệu lực theo TTL.
4. **Kiểm tra audit**: xác định subject, actor, audience, scope, tenant, thời điểm và token exchange bất thường.
5. **Thu hồi downstream grant/token** liên quan theo khả năng AS/resource server.
6. **Cô lập workload** hoặc pipeline bị xâm nhập; không chỉ đổi secret nếu attacker còn quyền deploy hoặc đọc secret mới.
7. **Khôi phục theo nguyên tắc least privilege**: tạo credential mới, policy exchange hẹp và kiểm thử negative cases trước khi bật lại.
8. **Thông báo và đánh giá dữ liệu** nếu token đã cho phép truy cập dữ liệu người dùng/tenant khác.

Không giả định thu hồi client secret sẽ tự động vô hiệu hóa mọi access token đã phát hành. Cần biết AS và resource server xử lý token hiện có như thế nào.

## 17. Ví dụ: Orders service bị compromise

Orders service được phép exchange token sang Inventory API với `inventory.read` và sang Payment API với `payments.authorize`. Credential của workload bị lộ từ CI log.

Nếu AS chỉ xác thực client và chấp nhận mọi audience/scope, attacker có thể yêu cầu token sang `payments.admin` hoặc một API nội bộ khác. Nếu policy allowlist giới hạn client này chỉ tới hai resource và scope đã định nghĩa, yêu cầu ngoài phạm vi bị từ chối.

Một policy tốt còn yêu cầu subject token hợp lệ, actor context là `orders-service`, tenant membership đang hoạt động và scope phải phù hợp với thao tác đặt hàng. Token đầu ra chỉ sống trong thời gian ngắn và được ràng buộc với workload key. Payment API tiếp tục xác minh audience, scope và giới hạn giao dịch.

Trong sự cố, đội vận hành disable client, xoay credential, rà soát audit token exchange, vô hiệu hóa token liên quan theo khả năng hệ thống và kiểm tra xem attacker có truy cập dữ liệu thanh toán hay không.

## 18. Ma trận kiểm thử threat model

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Client không được phép dùng Token Exchange | AS từ chối grant. |
| Client hợp lệ yêu cầu audience ngoài allowlist | AS từ chối. |
| Client yêu cầu scope vượt quyền tối đa | AS từ chối hoặc chỉ cấp tập quyền được policy cho phép theo semantics đã công bố. |
| Subject token sai issuer/audience/type hoặc hết hạn | AS từ chối. |
| Subject token là ID Token nhưng policy yêu cầu access token | AS từ chối. |
| Actor token không khớp client/workload đã xác thực | AS từ chối. |
| Subject không có membership trong tenant yêu cầu | AS từ chối. |
| Client gửi tenant tùy ý trong request body | AS không tin giá trị đó nếu chưa xác minh membership/policy. |
| Credential client bị thu hồi | Token endpoint từ chối exchange mới. |
| Token đầu ra có audience khác downstream API | Downstream API từ chối. |
| Token đầu ra thiếu scope hoặc object permission | Downstream API từ chối thao tác. |
| Actor chain vượt giới hạn hoặc tạo vòng lặp | AS từ chối exchange. |
| Request lặp/replay bất thường | Rate limit, replay control hoặc risk policy được kích hoạt. |
| Token exchange endpoint timeout | Client xử lý lỗi; không fallback sang chuyển token gốc cho resource khác. |
| Log/tracing thu thập request | Không có token hoặc client secret trong log. |

Kiểm thử cần bao gồm positive path lẫn negative path. Một test thành công với client hợp lệ không chứng minh policy an toàn; cần xác minh AS từ chối đúng các audience, scope, subject, actor và tenant ngoài phạm vi.

## 19. Checklist giảm rủi ro leo thang qua token exchange

- [ ] Chỉ bật Token Exchange cho client có nhu cầu rõ ràng và owner chịu trách nhiệm.
- [ ] Xác thực client bằng credential được bảo vệ, riêng biệt theo workload và có khả năng xoay vòng.
- [ ] Xác minh subject token theo issuer, chữ ký/introspection, type, audience, thời hạn và trạng thái.
- [ ] Ràng buộc actor token/actor identity với client đang xác thực.
- [ ] Xác định rõ subject, actor và client; không gộp các danh tính này.
- [ ] Dùng allowlist target resource/audience cho từng client.
- [ ] Giới hạn scope theo subject, actor, client, resource, tenant và nghiệp vụ.
- [ ] Giới hạn token type, lifetime và sender constraint của token đầu ra.
- [ ] Không cho client tự khai tenant hoặc subject mà không xác minh nguồn.
- [ ] Giới hạn độ sâu actor chain và chặn vòng lặp delegation.
- [ ] Downstream API tự xác minh issuer, audience, scope và object-level authorization.
- [ ] Không chuyển tiếp token đầu vào sang API khác để né policy exchange.
- [ ] Audit yêu cầu/cấp token bằng metadata, không ghi credential thô.
- [ ] Có cảnh báo cho audience/scope/tenant bất thường và tần suất exchange cao.
- [ ] Có kill switch, credential rotation và quy trình thu hồi token khi client compromise.
- [ ] Kiểm thử negative cases cho mọi ranh giới subject, actor, audience, scope và tenant.

Client đặc quyền bị lộ có thể biến token exchange thành đường leo thang quyền nếu AS chỉ xác thực client mà không giới hạn delegation. Thiết kế an toàn phải ràng buộc subject, actor và client; allowlist audience/resource; giới hạn scope, tenant và thời hạn; bảo vệ credential; đồng thời yêu cầu mỗi resource server tự xác minh token đầu ra. Khi phát hiện compromise, cần vô hiệu hóa khả năng exchange, xoay credential và rà soát token đã phát hành thay vì chỉ sửa secret rồi tiếp tục vận hành.

## Tài liệu tham khảo

- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 8707 – Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
