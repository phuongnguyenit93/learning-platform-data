# Ngăn confused deputy khi gọi dịch vụ phía sau

**Confused deputy** là tình huống một thành phần có quyền cao hơn bị lợi dụng để thực hiện hành động thay cho một bên không có đủ quyền. Trong kiến trúc nhiều dịch vụ, lỗi thường xuất hiện khi Service A nhận yêu cầu từ người dùng hoặc client, sau đó gọi Service B bằng credential rộng của chính Service A mà không chuyển tiếp hoặc kiểm tra đúng ngữ cảnh ủy quyền ban đầu. Service B nhìn thấy một service principal đáng tin cậy và thực hiện hành động, dù người dùng khởi tạo yêu cầu không có quyền đó.

OAuth 2.0 giúp giảm rủi ro này bằng cách ràng buộc access token với resource/audience, scope và chủ thể/actor phù hợp. Khi một dịch vụ cần gọi dịch vụ phía sau thay mặt người dùng, kiến trúc có thể dùng token exchange/delegation để tạo token mới có audience đúng và quyền hẹp hơn. Nếu chỉ cần danh tính của workload, service token có thể phù hợp, nhưng Service A vẫn phải kiểm tra quyền của người gọi và Service B phải giới hạn hành động mà service principal được phép thực hiện.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này kết nối phân quyền API với audience, scope, access token, client identity, token exchange và kiểm tra quyền tại từng resource server. Các ví dụ áp dụng cho web, mobile, API gateway và microservice nói chung; không phụ thuộc Java, Spring hay Spring Security.

## 1. Confused deputy trong hệ thống dịch vụ là gì?

Một deputy là thành phần có quyền hợp lệ để truy cập tài nguyên. Nó trở thành “confused” khi không phân biệt đúng ai đang yêu cầu hành động, quyền nào được ủy quyền và tài nguyên nào được phép tác động. Kẻ gọi có thể khiến deputy dùng quyền của chính nó để vượt qua giới hạn mà kẻ gọi phải chịu.

Ví dụ có ba thành phần:

- Người dùng Alice chỉ được xem hồ sơ của chính mình.
- Service A là API hồ sơ, có credential để gọi Service B.
- Service B là kho tài liệu, cho phép Service A đọc nhiều tài liệu để phục vụ nghiệp vụ.

Alice gửi yêu cầu đến Service A để lấy hồ sơ. Nếu Service A gọi Service B bằng service token có quyền đọc mọi hồ sơ nhưng không kiểm tra Alice được phép xem tài liệu nào, Service B sẽ thấy một client đáng tin cậy và trả dữ liệu. Service A đã dùng quyền rộng của mình để thực hiện một yêu cầu mà Alice không được phép thực hiện.

```mermaid
flowchart LR
    U[Người dùng Alice] -->|Yêu cầu đọc tài liệu X| A[Service A: API hồ sơ]
    A -->|Service token quyền rộng| B[Service B: kho tài liệu]
    B -->|Trả tài liệu X| A
    A -->|Trả dữ liệu| U
    R[Thiếu kiểm tra quyền của Alice] -.-> A
    R -.-> B
```

Vấn đề không nhất thiết nằm ở việc Service A có credential hợp lệ hay Service B xác minh token sai. Cả hai có thể hoạt động đúng theo credential mà chúng nhận được, nhưng thiết kế đã làm mất ngữ cảnh của người yêu cầu ban đầu.

## 2. Vì sao credential của service có thể trở thành deputy?

Một service thường cần quyền riêng để hoàn thành công việc nền hoặc truy cập dữ liệu dùng chung. Ví dụ, Service A có `documents.read` cho một tập tài liệu rộng để thực hiện quy trình tổng hợp. Quyền này hợp lệ đối với trách nhiệm của Service A, nhưng không tự động có nghĩa mọi người dùng gọi A đều được hưởng toàn bộ quyền đó.

Các nguyên nhân thường gặp:

- Service A dùng cùng một service token cho mọi request người dùng.
- Service A không kiểm tra quyền của subject trước khi gọi downstream.
- Service B chỉ kiểm tra client/service identity mà không kiểm tra delegated context cần thiết.
- API gateway xóa hoặc thay thế thông tin subject/tenant nhưng downstream vẫn tin request.
- Client có thể tự gửi `user_id`, `role`, `tenant_id` hoặc header quyền để Service A chuyển tiếp.
- Token có audience quá rộng nên nhiều API chấp nhận cùng một bearer token.
- Service A dùng quyền quản trị của chính nó để thực hiện hành động theo yêu cầu chưa được ủy quyền.
- Service B hiểu service principal là bằng chứng người dùng cuối đã đồng ý hoặc có quyền.

Quy tắc quan trọng: **quyền của service và quyền của người dùng là hai ngữ cảnh khác nhau**. Một service được phép gọi API không có nghĩa mọi caller của service đó đều được phép yêu cầu mọi thao tác mà service có thể thực hiện.

## 3. Phân biệt subject, actor, client và resource

Khi một yêu cầu đi qua nhiều dịch vụ, cần phân biệt các danh tính và đích nhận:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Subject | Chủ thể mà quyền hoặc dữ liệu đang được xét | Alice, người yêu cầu đọc tài liệu |
| Actor | Thành phần thực sự thực hiện lời gọi hiện tại | Service A |
| Client | OAuth client đã yêu cầu token | `profile-api` hoặc `report-worker` |
| Resource / audience | API được phép nhận access token | Service B: `https://api.example.org/documents` |
| Scope | Quyền được cấp cho token trong phạm vi resource | `documents.read` |
| Resource owner | Chủ thể có quyền quyết định đối với tài nguyên theo mô hình | Alice hoặc tổ chức sở hữu tài liệu |

Subject và actor có thể là cùng một thực thể trong một lời gọi đơn giản, nhưng khác nhau trong delegation. Trong ví dụ trên, Alice là subject còn Service A là actor. Service B cần biết ai là người được đại diện và service nào đang thực hiện hành động nếu policy yêu cầu cả hai thông tin.

Một số token profile biểu diễn actor bằng claim `act` hoặc các claim liên quan theo hợp đồng. Không tự suy luận rằng `sub` luôn là người dùng hoặc luôn là client; ý nghĩa phải theo profile token mà issuer công bố. Resource server phải xác minh issuer, audience, token type và claims trước khi sử dụng.

## 4. Audience restriction: token chỉ dành cho đúng API

Audience là một ranh giới quan trọng để ngăn token bị dùng ở dịch vụ không phải bên nhận. Nếu Service A nhận token có `aud` dành cho chính A, A không nên chuyển nguyên token đó cho Service B rồi kỳ vọng B chấp nhận. Service B phải từ chối token có audience không dành cho B.

Ví dụ:

| Token | Audience | Bên nhận hợp lệ |
|---|---|---|
| Token người dùng gửi Service A | `https://api.example.org/profile` | Service A |
| Token dành cho Service B | `https://api.example.org/documents` | Service B |
| Token service dùng cho API báo cáo | `https://api.example.org/reports` | API báo cáo |

Service A không được tự sửa claim `aud` trong JWT hoặc chuyển token sang API khác bằng cách thay header. Chữ ký token ràng buộc payload; sửa audience làm chữ ký không hợp lệ. Nếu cần token cho Service B, A phải xin token mới từ AS theo flow được hỗ trợ, chẳng hạn token exchange hoặc một client credential riêng được giới hạn đúng resource.

### Một token cho nhiều API làm tăng rủi ro

Nếu một access token có nhiều audience, mọi resource server nằm trong audience theo profile có thể là bên nhận hợp lệ. Điều này có thể cần thiết trong một số hệ thống, nhưng làm tăng nơi token có thể được sử dụng khi bị lộ. Ưu tiên token riêng theo resource; chỉ dùng multi-audience khi các API có cùng ranh giới tin cậy, cùng chính sách và đã đánh giá tác động.

## 5. Scope không thay thế kiểm tra quyền trên tài nguyên

Scope thường mô tả nhóm quyền mà access token được cấp, ví dụ `documents.read`. Scope không nhất thiết thể hiện đầy đủ người dùng có quyền đọc tài liệu cụ thể nào.

Ví dụ token có:

```json
{
  "iss": "https://id.example.org",
  "sub": "alice-123",
  "aud": "https://api.example.org/documents",
  "scope": "documents.read",
  "exp": 1796375700
}
```

Token có thể cho phép gọi nhóm API đọc tài liệu, nhưng Service B vẫn cần kiểm tra Alice có quyền đọc tài liệu `doc-77` hay không, tài liệu có thuộc tenant phù hợp không và trạng thái tài nguyên có cho phép không. Scope là điều kiện cần theo policy, không phải giấy phép truy cập mọi object.

Với delegated token, AS có thể cấp scope hẹp hơn quyền service A sở hữu. Ví dụ Service A có quyền đọc nhiều tài liệu, nhưng token đổi cho Alice chỉ mang `documents.read` trong phạm vi mà Alice được phép. Nếu scope không thể biểu diễn đầy đủ phạm vi tài nguyên, Service B cần policy/ACL bổ sung.

## 6. Các kiểu gọi downstream và rủi ro

Không phải mọi lời gọi từ service này sang service khác đều cần đại diện người dùng. Trước khi chọn token, cần xác định mục đích của request.

| Kiểu lời gọi | Token/identity phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| Công việc nền thuần service | Client Credentials token của workload | Scope/resource của service phải tối thiểu; không gắn giả user identity |
| API xử lý thay mặt người dùng | Delegated token hoặc token exchange theo policy | Giữ đúng subject, actor, audience và quyền được ủy quyền |
| Service gọi API nội bộ bằng quyền vận hành | Service token có audience riêng | Không để request người dùng tùy ý kích hoạt quyền vận hành vượt policy |
| Gateway chuyển tiếp request | Token dành cho downstream hoặc context được bảo vệ | Không tin header do client tự gửi; xác thực gateway và tính toàn vẹn context |
| Service cần quyền tổng hợp dữ liệu rộng | Service principal riêng và policy nghiệp vụ chặt | Không dùng quyền rộng để thay cho authorization của caller |

## 7. Token exchange để gọi downstream thay mặt người dùng

OAuth 2.0 Token Exchange (RFC 8693) cung cấp giao thức để một client đổi một security token hiện có lấy token khác. Trong kiến trúc nhiều dịch vụ, Service A có thể gửi subject token đại diện cho Alice và danh tính actor của chính Service A đến AS. AS kiểm tra policy rồi cấp token mới dành cho Service B với scope/audience giới hạn.

Các khái niệm thường gặp trong token exchange:

- `subject_token`: token thể hiện subject mà client muốn đại diện.
- `subject_token_type`: loại token của subject token.
- `actor_token`: token thể hiện actor đang thực hiện việc trao đổi nếu flow/policy sử dụng.
- `actor_token_type`: loại token của actor token.
- `requested_token_type`: loại token đầu ra mà client yêu cầu.
- `audience` hoặc `resource`: resource server mà token đầu ra dành cho, theo profile/khả năng AS.
- `scope`: quyền mà client yêu cầu cho token mới, luôn bị giới hạn bởi policy AS.

Ví dụ token request minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Authorization: Basic SERVICE_A_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=USER_ACCESS_TOKEN_FOR_SERVICE_A&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=SERVICE_A_IDENTITY_TOKEN&
actor_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fapi.example.org%2Fdocuments&
scope=documents.read
```

Đây là ví dụ khái niệm. AS có thể yêu cầu hoặc không yêu cầu actor token, hỗ trợ `audience` thay cho `resource`, và áp dụng quy tắc riêng về token type. Client phải tuân theo hợp đồng AS; không giả định mọi authorization server hỗ trợ mọi tham số hoặc mọi kiểu subject token.

### Token đầu ra cần giữ ngữ cảnh delegation

Token đầu ra nên thể hiện đúng subject, actor và audience theo profile đã thống nhất. Ví dụ khái niệm:

```json
{
  "iss": "https://id.example.org",
  "sub": "alice-123",
  "aud": "https://api.example.org/documents",
  "scope": "documents.read",
  "act": {
    "sub": "service-a"
  },
  "exp": 1796375100
}
```

Trong ví dụ, Alice là subject và Service A là actor. Claim `act` được dùng theo semantics của token profile/AS; resource server chỉ được tin khi token đã xác minh và hợp đồng phát hành xác định rõ ý nghĩa. Không tự thêm `act` vào JWT rồi coi nó là delegation hợp lệ.

## 8. AS phải kiểm tra gì khi exchange token?

Token exchange không phải thao tác đổi chuỗi token một cách máy móc. AS cần quyết định liệu actor có quyền đại diện subject để truy cập resource được yêu cầu hay không.

Các kiểm tra quan trọng:

1. Xác thực client/actor đang gọi token endpoint.
2. Xác minh subject token: issuer, chữ ký hoặc trạng thái, audience, thời hạn và loại token.
3. Nếu có actor token, xác minh token và liên kết actor với client đang thực hiện exchange.
4. Kiểm tra client/actor được phép exchange loại subject token đó.
5. Kiểm tra subject có quyền hoặc consent phù hợp cho hành động/resource.
6. Kiểm tra audience/resource được yêu cầu có nằm trong policy cho phép.
7. Chỉ cấp scope giao giữa quyền subject, quyền actor/client và policy của resource.
8. Áp dụng thời hạn token phù hợp; token downstream thường không nên sống lâu hơn mức cần thiết.
9. Giữ lại thông tin subject/actor cần cho audit và policy, không làm mất ngữ cảnh delegation.
10. Ghi audit event mà không lưu token thô.

AS không nên cấp token đầu ra rộng hơn subject token hoặc quyền delegation được cho phép chỉ vì Service A có client credential mạnh. Client authentication chứng minh Service A là ai; nó không tự chứng minh Alice đồng ý hoặc được phép truy cập mọi tài nguyên.

## 9. Kiểm tra quyền ở cả Service A và Service B

Token exchange không thay thế authorization ở từng dịch vụ. Service A là điểm tiếp nhận yêu cầu ban đầu và cần kiểm tra caller được phép yêu cầu hành động. Service B là resource server của tài nguyên phía sau và cần tự kiểm tra token cùng policy của mình.

### Service A cần kiểm tra

- Access token đầu vào dành cho Service A: issuer, audience, thời hạn, chữ ký/trạng thái và token type.
- Subject/user có được phép gọi chức năng này không.
- Tài nguyên được yêu cầu có thuộc phạm vi subject/tenant không.
- Service A có được phép gọi Service B cho mục đích này không.
- Scope/audience đầu ra có được giảm xuống đúng mức cần thiết không.
- Các tham số nhạy cảm như tenant, owner, record ID có được lấy từ nguồn đáng tin cậy và kiểm tra không.

### Service B cần kiểm tra

- Token đầu vào được phát hành bởi AS tin cậy và dành cho chính Service B.
- Chữ ký/introspection, issuer, audience, thời hạn và token type hợp lệ.
- Scope đủ cho endpoint/hành động.
- Subject và actor được diễn giải theo profile đã thống nhất.
- Actor có được phép thực hiện hành động thay mặt subject không.
- Subject có quyền trên tài nguyên cụ thể không.
- Tenant/resource ownership và trạng thái nghiệp vụ có hợp lệ không.

Không nên tin rằng Service A đã kiểm tra mọi thứ nên Service B có thể bỏ qua authorization. Service B là ranh giới bảo vệ cuối cùng của dữ liệu mà nó quản lý.

## 10. Quyền của service và quyền delegated cần giao nhau

Một mô hình policy an toàn có thể xem quyền hiệu lực là giao của nhiều giới hạn:

```text
Effective permission =
    subject permission
  ∩ actor/client delegation permission
  ∩ target resource policy
  ∩ requested scope
  ∩ tenant/resource constraints
```

Đây là mô hình khái niệm, không phải công thức giao thức bắt buộc. Ý nghĩa là không thành phần nào được mở rộng quyền vượt quá giới hạn còn lại. Nếu Alice chỉ được đọc tài liệu của tenant A, Service A có quyền đọc toàn hệ thống và Service B hỗ trợ `documents.read`, token downstream vẫn chỉ nên cho phép đọc trong tenant A theo policy.

Nếu không thể chứng minh một điều kiện bắt buộc, hãy từ chối thao tác hoặc yêu cầu một luồng cấp quyền rõ ràng. Không dùng giá trị mặc định rộng khi subject, actor hoặc tenant bị thiếu.

## 11. Khi nào dùng Client Credentials, khi nào dùng delegation?

### Client Credentials phù hợp khi

- Tác vụ do chính workload thực hiện, không đại diện người dùng.
- API cần biết service nào đang gọi và chỉ cấp quyền cho service đó.
- Quy trình nền có quyền được quản trị trước, ví dụ worker tổng hợp số liệu công khai nội bộ.
- Không cần quyết định dựa trên quyền cá nhân của người dùng.

Ví dụ: worker chạy lúc nửa đêm tổng hợp metric hệ thống và ghi kết quả vào API báo cáo. Token có `sub`/client identity của worker và audience API báo cáo.

### Delegated token/token exchange phù hợp khi

- Người dùng khởi tạo hành động và quyền của họ phải được giữ qua các service.
- Downstream cần kiểm tra subject thực tế, không chỉ service gọi nó.
- Service A cần token có audience riêng cho Service B.
- Cần giảm scope theo thao tác hoặc tài nguyên được yêu cầu.
- Audit phải ghi cả người dùng và service thực hiện.

Ví dụ: Alice chọn tải tài liệu của mình. Service A xác minh quyền của Alice rồi exchange token để Service B chỉ đọc tài liệu trong phạm vi cho phép. Service B kiểm tra lại subject/actor, scope, audience và ACL của tài liệu.

Không nên dùng token exchange chỉ vì kiến trúc có nhiều hop. Nếu một tác vụ hoàn toàn thuộc quyền của service và không có user context, Client Credentials với scope/resource hẹp có thể đơn giản và phù hợp hơn.

## 12. Không tin header do caller tự khai

Một lỗi phổ biến là Service A nhận các header như:

```http
X-User-Id: alice-123
X-Role: administrator
X-Tenant-Id: tenant-42
```

Nếu caller bên ngoài có thể tự đặt các header này và Service A chuyển tiếp chúng đến Service B, kẻ tấn công có thể giả mạo subject, role hoặc tenant. Header không tự trở thành bằng chứng danh tính chỉ vì nó nằm trong request nội bộ.

Các biện pháp:

- Xóa hoặc ghi đè header identity do caller gửi tại trust boundary.
- Chỉ tạo context từ token đã xác minh hoặc nguồn nội bộ có xác thực.
- Nếu chuyển tiếp context ngoài token, dùng kênh service-to-service được xác thực và bảo vệ tính toàn vẹn; downstream phải biết chính xác gateway/service nào được phép phát hành context.
- Không tin địa chỉ IP nội bộ là bằng chứng duy nhất.
- Tránh để nhiều proxy có thể tự thêm header cùng tên mà không có quy tắc chuẩn hóa.
- Audit nguồn của subject/actor/tenant context.

Nếu có thể, dùng access token có audience và claim được AS ký thay vì tự xây dựng một header quyền tùy ý. Nếu phải dùng assertion nội bộ, cần một hợp đồng riêng về issuer, chữ ký, audience, thời hạn, chống replay và quyền phát hành.

## 13. API gateway và chuỗi microservice

API gateway thường xác minh token đầu vào và định tuyến đến các dịch vụ. Gateway có thể là resource server hoặc điểm thực thi policy đầu tiên, nhưng không mặc nhiên có quyền biến token của client thành token hợp lệ cho mọi downstream.

Một số mô hình:

| Mô hình | Cách hoạt động | Điều kiện bảo vệ |
|---|---|---|
| Mỗi service xác minh token riêng | Client gửi token có audience phù hợp đến service đích | Token audience/scope đúng từng service; service tự xác minh |
| Gateway exchange token | Gateway đổi token đầu vào thành token dành cho downstream | AS kiểm tra subject/actor, audience và scope; gateway được phép exchange |
| Gateway tạo context nội bộ | Gateway xác minh token rồi gửi assertion/context đã bảo vệ | Downstream xác minh nguồn và tính toàn vẹn; header không thể bị caller giả mạo |
| Service Credentials thuần | Gateway/service gọi downstream bằng danh tính workload | Chỉ dùng khi hành động thuộc quyền service, không giả danh user |

Trong chuỗi A → B → C, mỗi hop cần có ranh giới rõ: token hiện tại dành cho ai, subject là ai, actor là service nào, scope nào được giữ và API tiếp theo cần kiểm tra gì. Không truyền một bearer token không giới hạn qua toàn bộ hệ thống chỉ vì thuận tiện.

## 14. Token exchange và downscoping

**Downscoping** là giảm quyền của token mới so với quyền đầu vào hoặc quyền mà client có thể xin. Ví dụ, token đầu vào cho phép `documents.read documents.share`, nhưng thao tác hiện tại chỉ cần `documents.read`; token gửi Service B chỉ nên mang scope đọc.

AS có thể áp dụng downscoping theo:

- Scope được yêu cầu trong token exchange.
- Resource/audience downstream.
- Subject token và quyền gốc.
- Actor/client delegation policy.
- Tenant hoặc resource cụ thể nếu AS có đủ ngữ cảnh và hỗ trợ.
- Thời hạn ngắn hơn cho token downstream.

Không phải mọi AS đều hỗ trợ giới hạn theo từng object trong token. Khi đó, Service B vẫn phải kiểm tra ACL/policy tại thời điểm xử lý. Không đặt thông tin tài nguyên vào claim rồi bỏ qua kiểm tra nguồn dữ liệu.

## 15. Bảo vệ token và ràng buộc sender

Token downstream vẫn là credential. Nếu dùng bearer token, bên có token có thể sử dụng nó trong thời gian hiệu lực nếu không có cơ chế ràng buộc khác. Các biện pháp:

- Dùng access token thời hạn ngắn và audience hẹp.
- Truyền token qua TLS, không đặt trong URL hoặc log.
- Không gửi token đến host không nằm trong allowlist resource.
- Dùng mTLS-bound hoặc DPoP-bound access token khi phù hợp để ràng buộc token với khóa/chứng thư của client.
- Lưu token trong bộ nhớ/kho an toàn, giới hạn quyền đọc.
- Không chia sẻ token giữa workload không liên quan.
- Thu hồi token/family khi phát hiện compromise theo khả năng AS.

Sender constraint không thay thế audience, scope hay authorization. Nó giúp chứng minh bên gửi có khóa/chứng thư liên quan, nhưng resource server vẫn phải kiểm tra subject, actor và quyền trên tài nguyên.

## 16. Audit: ghi nhận ai yêu cầu và service nào thực hiện

Trong hệ thống nhiều hop, audit chỉ ghi “Service A gọi Service B” là chưa đủ nếu hành động được thực hiện thay mặt người dùng. Log nên phân biệt:

- Subject: người dùng hoặc workload mà hành động tác động đến.
- Actor: service trực tiếp thực hiện lời gọi.
- Client: OAuth client xin token.
- Audience/resource: API nhận token.
- Scope/permission: quyền đã được dùng.
- Resource ID và tenant đã được kiểm tra.
- Correlation/trace ID để liên kết các hop.
- Kết quả authorization và lý do từ chối ở dạng mã an toàn.

Không ghi access token, refresh token, client secret hoặc assertion thô. Nếu cần liên kết token trong audit, dùng `jti` hoặc fingerprint đã bảo vệ theo policy. Log cần có kiểm soát truy cập, thời hạn lưu và chống sửa đổi phù hợp.

## 17. Ví dụ end-to-end: Service A gọi Service B thay mặt Alice

Giả sử Alice đăng nhập vào cổng tài liệu và muốn tải `doc-77`. Cổng gọi Service A; Service A cần lấy nội dung từ Service B.

1. Client gửi access token có audience Service A.
2. Service A xác minh token: issuer, chữ ký/trạng thái, audience, thời hạn và scope.
3. Service A xác định subject là Alice từ token đã xác minh, không dùng `X-User-Id` do client gửi.
4. Service A kiểm tra Alice có quyền tải `doc-77` trong tenant tương ứng không.
5. Service A xác định thao tác downstream chỉ cần `documents.read`.
6. Service A gọi AS token exchange với subject token, actor identity và resource Service B theo policy.
7. AS xác minh token đầu vào, client/actor, quyền delegation và yêu cầu resource/scope; cấp token mới dành cho Service B.
8. Service A gửi token mới đến Service B qua TLS.
9. Service B xác minh issuer, audience, thời hạn, token type, scope và subject/actor theo profile.
10. Service B kiểm tra Alice có quyền trên `doc-77` và tenant đó không; sau đó mới trả nội dung.
11. Audit ghi Alice là subject, Service A là actor, Service B là resource server và kết quả.

```mermaid
sequenceDiagram
    participant U as Alice
    participant C as Client
    participant A as Service A
    participant AS as Authorization Server
    participant B as Service B
    C->>A: Request doc-77 + token audience Service A
    A->>A: Verify token và kiểm tra quyền Alice trên doc-77
    A->>AS: Token exchange: subject token + actor + resource B + scope documents.read
    AS->>AS: Verify subject/actor, delegation policy và audience/scope
    AS-->>A: Access token audience Service B, quyền đã giới hạn
    A->>B: Request doc-77 + delegated access token
    B->>B: Verify token, audience, scope, subject/actor và ACL
    B-->>A: Nội dung nếu được phép
    A-->>C: Kết quả
```

Nếu AS không hỗ trợ token exchange, có thể dùng một thiết kế delegation khác đã được bảo vệ, hoặc để Service B nhận context đã ký từ Service A theo hợp đồng riêng. Không được chuyển tiếp token audience Service A rồi sửa `aud`, hoặc dùng service token rộng mà không kiểm tra quyền subject.

## 18. Từ chối an toàn và lỗi thường gặp

| Tình huống | Hành vi đúng |
|---|---|
| Token đầu vào dành cho Service A nhưng gửi trực tiếp Service B | Service B từ chối do audience mismatch |
| Service A không xác định được subject tin cậy | Không thực hiện hành động thay mặt người dùng |
| Subject không có quyền trên resource | Từ chối trước khi gọi downstream hoặc downstream từ chối theo policy |
| Actor không được phép exchange subject token | AS từ chối token exchange |
| Scope yêu cầu rộng hơn delegation cho phép | AS chỉ cấp tập quyền được policy cho phép hoặc từ chối |
| Token exchange trả audience khác Service B | Service A không gửi token đó đến B; báo lỗi cấu hình/policy |
| Header user/role do caller tự gửi | Bỏ qua hoặc xóa tại trust boundary; chỉ dùng context đã xác minh |
| Service B không hiểu actor claim | Từ chối hoặc dùng policy service identity rõ ràng; không tự suy diễn |
| Downstream không truy cập được AS | Không bỏ qua kiểm tra token; áp dụng cache/policy fail-closed phù hợp |

Không phản hồi quá chi tiết cho caller về tài nguyên tồn tại hay quyền nội bộ nếu điều đó làm lộ dữ liệu. Dùng 401 cho token không hợp lệ, 403 cho token hợp lệ nhưng không đủ quyền, hoặc phản hồi che giấu tài nguyên theo chính sách API.

## 19. Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Dùng service token rộng cho mọi request người dùng | Service trở thành deputy dùng quyền của nó thay user | Kiểm tra subject và dùng delegated token/downscoping khi cần |
| Chuyển tiếp nguyên access token của client đến mọi service | Audience và scope có thể không dành cho downstream | Token exchange hoặc token riêng cho resource |
| Sửa `aud` trong JWT | Chữ ký không còn hợp lệ; nếu bỏ verify sẽ tạo lỗ hổng | Xin token mới từ AS |
| Tin `X-User`, `X-Role`, `X-Tenant` từ Internet | Caller có thể giả mạo ngữ cảnh | Xác minh token/assertion và xóa header không tin cậy |
| Chỉ kiểm tra client ID, không xét subject | Mất quyền cá nhân của người dùng | Giữ subject/actor context và policy delegation |
| Cho rằng scope `documents.read` cho phép đọc mọi tài liệu | Scope không thay thế object-level authorization | Kiểm tra ACL, tenant, ownership và trạng thái resource |
| Để API B tin rằng API A đã kiểm tra tất cả | Lỗi tại A có thể làm lộ dữ liệu B | B tự xác minh token và policy của mình |
| Cấp token downstream với quyền bằng toàn bộ quyền service | Downstream được trao quyền rộng không cần thiết | Downscope theo thao tác/resource |
| Gộp user và service identity vào một claim không rõ nghĩa | Audit và policy không phân biệt được ai làm gì | Dùng subject/actor theo profile đã thống nhất |
| Dùng token exchange không kiểm tra policy | AS trở thành máy phát token rộng | Xác minh subject, actor, resource, scope và delegation |
| Log token để truy vết | Log trở thành kho credential | Ghi `jti`/fingerprint và correlation ID đã bảo vệ |

## 20. Checklist thiết kế chống confused deputy

- Hệ thống có phân biệt subject, actor, client và resource không?
- Service A có xác minh token đầu vào và audience dành cho chính A không?
- Service A có kiểm tra quyền subject trên hành động/tài nguyên trước khi gọi downstream không?
- Service B có xác minh token dành cho chính B, không nhận token của A không?
- Scope có được giới hạn theo hành động cần thiết không?
- Audience/resource có hẹp và canonical theo từng API không?
- Nếu cần delegation, có token exchange hoặc cơ chế assertion tin cậy không?
- AS có kiểm tra subject token, actor, client registration và delegation policy không?
- Token đầu ra có giữ subject/actor đúng semantics và có thời hạn phù hợp không?
- Service B có kiểm tra object-level authorization, tenant và ownership không?
- Header identity do caller gửi có bị xóa/ghi đè tại trust boundary không?
- Có tránh chuyển tiếp bearer token sang API không phải audience không?
- Có phân biệt Client Credentials cho tác vụ service với delegated access thay mặt người dùng không?
- API gateway/downstream có hợp đồng identity context và xác thực kênh rõ ràng không?
- Sender constraint, token TTL ngắn và secret protection có được cân nhắc theo rủi ro không?
- Audit có ghi subject, actor, client, resource, scope và correlation ID mà không lưu token thô không?
- Đã kiểm thử audience mismatch, subject không đủ quyền, actor không được delegate, scope rộng, tenant sai và header giả mạo chưa?

## 21. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** access token, client authentication, scope và authorization framework.
- **OAuth 2.0 Token Exchange – RFC 8693:** subject token, actor token, token type, delegation và token exchange.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** chỉ rõ resource server mà access token được phát hành cho.
- **JWT – RFC 7519:** claim và audience trong token JWT.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** profile JWT access token và quy tắc xác minh tại resource server.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** giới hạn token, bảo vệ client và giảm rủi ro token substitution.
- **Bearer Token Usage – RFC 6750:** cách gửi bearer token và xử lý lỗi resource access.

Confused deputy xuất hiện khi một service dùng quyền của chính nó mà không giữ đúng ngữ cảnh subject và giới hạn ủy quyền của caller. Để ngăn lỗi, mỗi service phải xác minh token dành cho chính nó, kiểm tra quyền trên tài nguyên cụ thể và chỉ gọi downstream bằng token có audience/scope phù hợp. Khi cần hành động thay mặt người dùng, token exchange hoặc một cơ chế delegation có kiểm chứng giúp giữ subject và actor rõ ràng; service credential rộng không được dùng để thay thế quyền của người dùng.
