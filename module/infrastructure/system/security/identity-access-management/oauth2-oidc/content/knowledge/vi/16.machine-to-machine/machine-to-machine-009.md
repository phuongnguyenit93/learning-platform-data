# Ràng buộc audience và tài nguyên cho từng dịch vụ

Trong mô hình machine-to-machine (M2M), một workload hoặc dịch vụ gọi API của dịch vụ khác bằng access token do authorization server cấp. Một token được phát hành cho dịch vụ A không nên tự động dùng được tại dịch vụ B, kể cả khi cùng một client đã lấy token đó. **Audience (`aud`) xác định resource server mà token được phát hành để sử dụng; resource indicator xác định tài nguyên mà client đang yêu cầu quyền truy cập.** Hai thông tin này giúp authorization server cấp token đúng đích và giúp từng API từ chối token dành cho dịch vụ khác.

Ví dụ, `billing-worker` cần gọi `https://billing.example.com` và `https://inventory.example.com`. Nếu client chỉ lấy một access token rộng rồi gửi token đó đến cả hai API, token bị lộ ở một dịch vụ có thể bị dùng để gọi dịch vụ còn lại. Thiết kế an toàn hơn là yêu cầu token riêng theo resource, với audience và scope giới hạn cho API đích. `billing-worker` chỉ nhận token dành cho Billing API khi cần thao tác thanh toán, và token dành cho Inventory API khi cần đọc tồn kho.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, nội dung này tập trung vào ủy quyền giữa các workload, không có người dùng tương tác trong từng request. OAuth 2.0 cung cấp access token cho API; OIDC phục vụ xác thực danh tính người dùng và không cần dùng ID token làm credential gọi API M2M. Các nguyên tắc áp dụng chung cho dịch vụ, container, job và ứng dụng web/mobile có backend, không phụ thuộc Java, Spring hay framework cụ thể.

## Audience và resource là gì?

**Resource** là API hoặc tài nguyên mà client muốn truy cập. **Audience** là đối tượng nhận token, thường là resource server/API có trách nhiệm chấp nhận token. Trong JWT access token, audience thường được thể hiện bằng claim `aud`. Với access token opaque, audience có thể được authorization server quản lý nội bộ và resource server kiểm tra qua introspection hoặc cơ chế tương đương.

OAuth 2.0 ban đầu để authorization server và resource server thỏa thuận cách diễn giải access token. RFC 8707 bổ sung tham số `resource` (Resource Indicators) để client chỉ rõ tài nguyên dự kiến nhận token trong authorization request hoặc token request. Authorization server có thể dùng thông tin đó để xác định audience, giới hạn quyền, chọn policy và phát hành token phù hợp.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Client/workload | Ai đang yêu cầu token? | `billing-worker` |
| Resource | Client muốn truy cập API/tài nguyên nào? | `https://billing.example.com` |
| Audience (`aud`) | Token được phát hành cho resource server nào? | `https://billing.example.com` |
| Scope | Client muốn thực hiện hành động nào trên resource? | `invoice.read`, `invoice.create` |
| Client identity trong token | Workload nào đã được authorization server xác thực? | `client_id=billing-worker` theo profile token của provider |

Audience và scope bổ sung cho nhau. Audience giới hạn **nơi** token được chấp nhận; scope giới hạn **loại hành động** mà token có thể cho phép. Một token có `aud` đúng nhưng scope không đủ vẫn phải bị từ chối đối với hành động đó. Một token có scope `invoice.read` nhưng audience dành cho Inventory API cũng không được Billing API chấp nhận.

## Vì sao cần audience riêng cho từng dịch vụ?

Trong hệ thống phân tán, một workload có thể gọi nhiều API qua mạng nội bộ, service mesh, API gateway hoặc message-driven workflow. Nếu tất cả API chấp nhận cùng một token audience rộng như `company-services`, token bị lộ ở một thành phần có thể mở rộng phạm vi tấn công sang nhiều dịch vụ.

Ràng buộc audience theo từng resource giúp:

- **Giảm phạm vi token bị lộ:** token dành cho API A không dùng được ở API B.
- **Ngăn token substitution:** resource server từ chối token có chữ ký hợp lệ nhưng được phát hành cho audience khác.
- **Giới hạn quyền theo dịch vụ:** scope được cấp theo chức năng của API đích, không gom quyền của toàn bộ hệ thống.
- **Tách vòng đời và policy:** mỗi resource có thể đặt TTL, yêu cầu xác thực client, sender constraint và chính sách thu hồi riêng.
- **Hỗ trợ audit:** log có thể xác định workload gọi resource nào và dùng quyền nào.
- **Giảm ảnh hưởng khi một dịch vụ bị xâm nhập:** kẻ tấn công khó dùng token đánh cắp để di chuyển ngang sang API khác.

Không nên xem mạng nội bộ là ranh giới tin cậy. Một request đến từ subnet nội bộ, cluster hoặc service mesh vẫn cần token có issuer, audience, thời hạn và quyền phù hợp. Mỗi resource server phải tự xác minh credential của request theo hợp đồng bảo mật của nó.

## Yêu cầu resource cụ thể khi lấy token

Với Client Credentials Grant, workload xác thực client với authorization server rồi yêu cầu access token cho một resource. Khi authorization server hỗ trợ RFC 8707, client có thể gửi tham số `resource` để chỉ rõ API đích.

Ví dụ request minh họa:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_CREDENTIALS

grant_type=client_credentials&
scope=invoice.read&
resource=https%3A%2F%2Fbilling.example.com
```

Trong thực tế, confidential client nên dùng phương thức client authentication mạnh đã đăng ký, chẳng hạn `private_key_jwt` hoặc mTLS nếu provider hỗ trợ; không nhất thiết dùng HTTP Basic. `resource` phải là URI nhận diện tài nguyên được authorization server chấp nhận. Client không được tự gửi một resource tùy ý rồi giả định server sẽ cấp token cho nó.

Authorization server cần:

1. Xác thực client và xác định đúng client registration.
2. Kiểm tra grant type `client_credentials` có được cho phép không.
3. Xác minh resource URI nằm trong tập resource mà client được phép yêu cầu.
4. Áp dụng policy để giới hạn scope theo client, resource, tenant và trạng thái hiện tại.
5. Phát hành access token được ràng buộc với resource đã chọn, bằng audience phù hợp hoặc cơ chế nội bộ tương đương.
6. Trả về token và scope thực tế được cấp; không âm thầm cấp thêm quyền ngoài yêu cầu và policy.

Ví dụ token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_FOR_BILLING",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoice.read"
}
```

Đây là response minh họa. Access token có thể là JWT hoặc opaque string; client không nên giả định định dạng hay tự giải mã token để quyết định quyền. Resource server và authorization server phải tuân theo profile token đã thống nhất.

## Một workload, nhiều resource: lấy token riêng

Giả sử `billing-worker` cần đọc hóa đơn và tra cứu tồn kho. Hai API là hai resource độc lập:

| Resource | Scope tối thiểu | Audience dự kiến |
| --- | --- | --- |
| Billing API | `invoice.read` | `https://billing.example.com` |
| Inventory API | `stock.read` | `https://inventory.example.com` |

Client thực hiện hai yêu cầu token riêng:

```http
POST /token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=invoice.read&
resource=https%3A%2F%2Fbilling.example.com
```

```http
POST /token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=stock.read&
resource=https%3A%2F%2Finventory.example.com
```

Authorization server có thể phát hành hai token khác nhau. Token thứ nhất chỉ được Billing API chấp nhận; token thứ hai chỉ được Inventory API chấp nhận. Client giữ token theo resource trong cache riêng và không dùng lẫn chúng.

```mermaid
flowchart TD
    W[billing-worker] -->|client credentials + resource Billing| AS[Authorization server]
    AS -->|Token: aud Billing, scope invoice.read| TB[Billing access token]
    W -->|client credentials + resource Inventory| AS
    AS -->|Token: aud Inventory, scope stock.read| TI[Inventory access token]
    TB -->|Authorization: Bearer| B[Billing API]
    TI -->|Authorization: Bearer| I[Inventory API]
    TB -.->|aud không khớp| I
    TI -.->|aud không khớp| B
```

Nếu provider không hỗ trợ `resource`, hai bên cần một quy ước khác để ràng buộc token với API, chẳng hạn client registration riêng theo resource hoặc audience mapping được cấu hình ở authorization server. Không nên bỏ qua audience chỉ vì provider không hỗ trợ tham số `resource`.

## Audience trong JWT access token

Nếu authorization server phát hành JWT access token theo profile phù hợp, resource server có thể nhận diện audience qua claim `aud`. Ví dụ payload minh họa theo hướng access token cho Billing API:

```json
{
  "iss": "https://id.example.com/",
  "sub": "billing-worker",
  "client_id": "billing-worker",
  "aud": ["https://billing.example.com"],
  "scope": "invoice.read",
  "iat": 1796385000,
  "exp": 1796385300,
  "jti": "at-9f3b2d"
}
```

Claim và cấu trúc thực tế phụ thuộc profile access token và provider. RFC 9068 mô tả JWT Profile for OAuth 2.0 Access Tokens; một số provider dùng tên claim hoặc cấu trúc khác. Resource server phải áp dụng đúng hợp đồng đã thống nhất thay vì giả định mọi access token đều có cùng payload.

Khi nhận JWT access token, Billing API cần kiểm tra tối thiểu:

- Chữ ký hợp lệ theo khóa và thuật toán tin cậy của issuer.
- `iss` khớp authorization server được cấu hình.
- `aud` chứa đúng định danh Billing API; không chấp nhận chỉ vì token có audience khác cùng tổ chức.
- `exp` chưa hết hạn; kiểm tra `nbf` nếu có và xử lý clock skew nhỏ.
- Scope chứa `invoice.read` cho endpoint đọc hóa đơn.
- Client/workload được phép dùng grant và resource đó theo policy; kiểm tra tenant hoặc claim bổ sung nếu hợp đồng yêu cầu.
- Các ràng buộc sender-constrained như mTLS hoặc DPoP được xác minh nếu token được cấp theo cơ chế đó.

Không chỉ kiểm tra `aud` bằng cách tìm chuỗi con. Hãy so sánh với định danh resource đã cấu hình, theo đúng cách biểu diễn mà authorization server và resource server thống nhất. Nếu `aud` là mảng, ít nhất một phần tử phải khớp audience được chấp nhận; các quy tắc bổ sung phải được định nghĩa rõ.

## Audience của access token opaque

OAuth không bắt buộc access token phải là JWT. Với token opaque, client thường không thể đọc claim; resource server cần xác minh token qua introspection endpoint hoặc một cơ chế xác minh nội bộ do authorization server cung cấp.

Ví dụ introspection response minh họa:

```json
{
  "active": true,
  "client_id": "billing-worker",
  "scope": "invoice.read",
  "aud": ["https://billing.example.com"],
  "exp": 1796385300,
  "iss": "https://id.example.com/"
}
```

Định dạng response phụ thuộc authorization server và profile triển khai. Nếu introspection không trả `aud`, resource server phải dựa vào hợp đồng tin cậy khác để xác định token có dành cho nó hay không; không tự suy ra từ client ID hoặc scope. Resource server cũng phải xác minh endpoint introspection là endpoint tin cậy, xác thực chính nó theo yêu cầu và xử lý kết quả `active=false` bằng cách từ chối request.

Introspection có thể tạo thêm độ trễ và phụ thuộc vào khả năng sẵn sàng của authorization server. Có thể cache kết quả trong thời gian ngắn theo policy, nhưng cache quá lâu làm chậm hiệu lực thu hồi. Với token opaque, cache key phải bảo vệ giá trị token và không đưa token vào log.

## Resource Indicators và cách chuẩn hóa resource URI

RFC 8707 định nghĩa tham số `resource` như một URI tuyệt đối nhận diện tài nguyên. Một authorization request hoặc token request có thể chứa một hay nhiều giá trị `resource`, tùy hỗ trợ của provider và policy. Authorization server có thể dùng các giá trị này để phát hành token với audience phù hợp.

Một số điểm cần thống nhất:

- Dùng định danh resource ổn định, không dùng URL endpoint tùy ý do người gọi cung cấp.
- Đăng ký hoặc allowlist resource mà từng client được phép yêu cầu.
- Quy định chính xác scheme, host, port, path và cách xử lý dấu `/` cuối; tránh so khớp bằng chuỗi con hoặc chuẩn hóa mơ hồ.
- Không coi mọi URL cùng domain là cùng một resource nếu chúng thuộc các API có ranh giới bảo mật khác nhau.
- Nếu một API có nhiều phiên bản hoặc tenant, xác định rõ audience đại diện cho toàn API hay cho từng resource/tenant; không để client tự chọn audience nhằm vượt tenant boundary.
- Không dùng `resource` làm scope. Resource xác định đích; scope xác định quyền.

Ví dụ, `https://api.example.com/billing` và `https://api.example.com/admin` có thể thuộc hai vùng quyền khác nhau. Nếu tổ chức dùng cùng một audience cho cả hai, API phải kiểm tra scope và policy endpoint đủ chặt. Nếu cần cô lập mạnh hơn, có thể đăng ký resource/audience riêng. Quyết định phụ thuộc threat model và cách tổ chức ranh giới API.

## Resource server phải tự kiểm tra token

Việc authorization server phát hành token không có nghĩa mọi API trong hệ thống đều được phép chấp nhận nó. Mỗi resource server phải xác minh token ở ranh giới nhận request, kể cả khi request đến từ API gateway hoặc mạng nội bộ.

Quy trình kiểm tra tham khảo:

1. Xác định loại credential được endpoint chấp nhận; API không nhận ID token thay access token.
2. Xác minh token theo profile đã thống nhất: chữ ký/JWKS đối với JWT hoặc introspection đối với opaque token.
3. Kiểm tra issuer và trạng thái hoạt động.
4. Kiểm tra audience có bao gồm resource server hiện tại.
5. Kiểm tra thời hạn và các ràng buộc thời gian.
6. Kiểm tra scope/permission cần thiết cho endpoint.
7. Kiểm tra client/workload identity, tenant, subject hoặc sender constraint nếu policy yêu cầu.
8. Kiểm tra quyền trên tài nguyên cụ thể, ví dụ hóa đơn thuộc tenant nào và workload có được đọc hóa đơn đó không.
9. Ghi audit tối thiểu với client identity, audience, scope và kết quả; không ghi token.

Audience đúng chỉ là một điều kiện. Token có `aud` đúng và `scope=invoice.read` vẫn không nhất thiết cho phép đọc mọi hóa đơn. API cần kiểm tra tenant, ownership, trạng thái nghiệp vụ và policy truy cập dữ liệu.

## Chuỗi gọi qua nhiều dịch vụ

Một kiến trúc phổ biến có service A gọi service B, sau đó B gọi service C. Không nên mặc định chuyển tiếp cùng một bearer token qua toàn bộ chuỗi. Token ban đầu có thể được cấp cho B; C cần token có audience dành cho C và scope phù hợp.

Có hai mẫu thường gặp:

- **Workload identity riêng:** B xác thực chính nó với authorization server và lấy token dành cho C. Đây là lựa chọn phù hợp khi C cần biết B là caller trực tiếp.
- **Token exchange/delegation:** nếu cần chuyển tiếp ngữ cảnh caller ban đầu, hệ thống có thể dùng OAuth Token Exchange theo RFC 8693 để đổi token đầu vào thành token mới dành cho C, với subject/actor và audience được giới hạn theo policy.

Không sao chép token của A sang C nếu audience của token chỉ dành cho B. Nếu B nhận token có `aud=B` rồi chuyển đến C, C phải từ chối. Token exchange cũng không tự động hợp thức hóa mọi quyền; authorization server phải kiểm tra subject token, actor, target audience, scope và policy trước khi phát hành token mới.

```mermaid
sequenceDiagram
    participant A as Order service
    participant B as Billing service
    participant AS as Authorization server
    participant C as Ledger API
    A->>B: Request với token aud=Billing
    B->>B: Xác minh token aud=Billing và scope
    B->>AS: Client authentication, yêu cầu resource=Ledger
    AS->>AS: Kiểm tra B được gọi Ledger với scope cần thiết
    AS-->>B: Access token aud=Ledger
    B->>C: Request với token aud=Ledger
    C->>C: Xác minh issuer, audience, scope và policy
    C-->>B: Kết quả được phép
    B-->>A: Kết quả nghiệp vụ
```

Nếu cần giữ ngữ cảnh người dùng ban đầu qua chuỗi dịch vụ, dùng mô hình delegation/token exchange được thiết kế rõ. Không dùng client credentials để giả định có user context; Client Credentials đại diện cho client/workload, không đại diện cho người dùng đang đăng nhập.

## API gateway không thay thế audience validation ở dịch vụ

Gateway có thể xác minh access token ở biên, định tuyến request và áp dụng policy chung. Tuy nhiên, nếu backend service có thể được gọi trực tiếp qua mạng nội bộ hoặc một đường dẫn khác, backend vẫn cần xác minh token và audience của chính nó. Nếu gateway chuyển tiếp token có audience dành cho gateway đến backend, backend không nên chấp nhận token đó trừ khi token được phát hành rõ ràng cho backend hoặc có một hợp đồng tin cậy khác được bảo vệ.

Các lựa chọn thiết kế:

- Phát hành token audience cho từng backend service; gateway chuyển token phù hợp theo đích.
- Dùng gateway/BFF làm điểm đổi token, sau đó phát hành hoặc yêu cầu token dành cho backend.
- Dùng mTLS hoặc danh tính workload để xác thực kênh giữa gateway và backend, kết hợp với authorization nội bộ rõ ràng.
- Chặn truy cập trực tiếp không được phép ở tầng mạng nhưng vẫn giữ xác minh token ở backend như defense in depth.

Không dùng header do client tự gửi như `X-User`, `X-Client-ID` hoặc `X-Audience` làm bằng chứng danh tính nếu gateway không xóa giá trị bên ngoài và thiết lập lại chúng qua một kênh tin cậy.

## Token đa audience và phạm vi tin cậy

Một JWT có thể biểu diễn `aud` bằng một chuỗi hoặc một mảng. Việc một token có nhiều audience không tự động sai, nhưng làm tăng số resource server có thể chấp nhận token. Chỉ cấp token đa audience khi có nhu cầu kiến trúc rõ ràng và tất cả resource server được liệt kê có cùng mô hình tin cậy, policy và vòng đời phù hợp.

Tránh tạo token có audience chung cho “mọi API” chỉ để giảm số lần gọi token endpoint. Nếu Billing API và Admin API có dữ liệu, mức nhạy cảm hoặc chủ sở hữu khác nhau, nên tách audience và scope. Nếu bắt buộc dùng nhiều audience, cần kiểm tra từng resource server trong danh sách, đánh giá ảnh hưởng khi một dịch vụ bị xâm nhập và có kế hoạch thu hồi đồng bộ.

## Rủi ro khi audience và resource không được ràng buộc

| Lỗi thiết kế | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Mọi API chấp nhận cùng một audience tổng quát | Token bị lộ ở một API có thể gọi API khác. | Tách audience theo resource hoặc nhóm dịch vụ có cùng ranh giới tin cậy. |
| API không kiểm tra `aud` | Token dành cho client/API khác có thể bị chấp nhận. | Mỗi resource server kiểm tra audience chính xác. |
| Client tự gửi resource URI không được kiểm soát | Có thể yêu cầu token cho tài nguyên ngoài phạm vi registration. | Authorization server allowlist resource theo client và policy. |
| Chỉ kiểm tra scope, bỏ qua audience | Scope giống nhau ở hai API có thể gây nhầm token. | Kiểm tra đồng thời issuer, audience, scope và policy. |
| Dùng một token xuyên suốt chuỗi dịch vụ | Token có thể bị sử dụng sai đích hoặc mở rộng quyền. | Lấy token riêng theo workload/resource hoặc dùng token exchange. |
| Gateway xác minh nhưng backend tin mọi request nội bộ | Đường gọi trực tiếp có thể bỏ qua kiểm soát gateway. | Backend xác minh token và audience của chính nó. |
| Coi audience đúng là đủ quyền trên mọi bản ghi | Có thể truy cập dữ liệu khác tenant hoặc ngoài ownership. | Kiểm tra tenant, subject, ownership và policy tài nguyên. |
| Token opaque nhưng không introspect | Resource server không biết trạng thái, audience hoặc scope thực tế. | Dùng introspection hoặc hợp đồng xác minh tin cậy. |
| Token có nhiều audience không cần thiết | Mở rộng nơi token bị chấp nhận. | Cấp audience tối thiểu và tách token khi có ranh giới bảo mật khác nhau. |

## Thiết kế cache token theo resource

Workload thường cache access token để tránh gọi token endpoint cho mỗi API request. Cache phải tách theo resource và scope; không dùng một biến `currentAccessToken` cho mọi API.

Một cache key tham khảo:

```text
(client_id, resource, normalized_scope_set, tenant, sender_constraint)
```

Cache record nên giữ token, thời điểm hết hạn, scope thực tế được cấp và metadata cần thiết để chọn đúng resource. Token cần được bảo vệ trong bộ nhớ hoặc kho lưu trữ phù hợp, không ghi vào log. Khi gần hết hạn, workload có thể lấy token mới cho đúng resource; không tự sửa `aud` hoặc claim trong token.

Nếu provider trả scope ít hơn yêu cầu, client phải lưu scope thực tế và không dùng token cho chức năng chưa được cấp quyền. Nếu yêu cầu resource bị từ chối, không fallback sang token audience rộng hơn. Khi client registration hoặc policy thay đổi, cache có thể cần bị xóa theo sự kiện hoặc TTL.

## Thực hành kiểm thử audience và resource

Nên kiểm thử cả trường hợp hợp lệ và token bị dùng sai đích:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Token `aud=Billing`, gọi Billing API với scope đúng | Chấp nhận nếu chữ ký/active status và các policy khác đều hợp lệ. |
| Token `aud=Billing`, gọi Inventory API | Từ chối do audience không khớp. |
| Token `aud=Inventory`, gọi Billing API | Từ chối do audience không khớp. |
| Token audience đúng nhưng thiếu scope endpoint | Từ chối quyền truy cập hành động. |
| Token scope đúng nhưng audience sai | Từ chối. |
| Client yêu cầu resource không nằm trong allowlist | Authorization server từ chối yêu cầu hoặc không cấp token cho resource đó. |
| Resource URI gần giống nhưng khác host/path | Không coi là khớp; áp dụng quy tắc định danh resource chính xác. |
| JWT hết hạn hoặc chữ ký sai | Từ chối token. |
| Opaque token có `active=false` | Từ chối token. |
| Token bị thu hồi nhưng cache introspection còn hiệu lực | Kết quả phải nằm trong độ trễ thu hồi đã được thiết kế và kiểm thử; giảm TTL cache nếu yêu cầu thu hồi nhanh hơn. |
| Token của gateway được chuyển đến backend không nằm trong audience | Backend từ chối. |
| Token exchange yêu cầu audience ngoài policy | Authorization server từ chối việc đổi token. |

Kiểm thử nên bao gồm request trực tiếp đến backend, request qua gateway, nhiều instance resource server và các tình huống cache token/introspection. Xác nhận log không chứa bearer token và lỗi audience không tiết lộ dữ liệu nhạy cảm.

## Ví dụ end-to-end: billing worker gọi hai API

Một dịch vụ thanh toán cần lấy thông tin tồn kho trước khi tạo hóa đơn. `billing-worker` có client registration riêng và được phép gọi hai resource với hai tập scope khác nhau.

1. Workload xác thực với authorization server bằng client authentication đã đăng ký.
2. Workload yêu cầu token cho `https://inventory.example.com` với scope `stock.read`.
3. Authorization server kiểm tra client có quyền yêu cầu resource và scope đó, rồi phát hành token dành cho Inventory API.
4. Workload gọi Inventory API. API xác minh token, audience, scope và policy truy cập dữ liệu.
5. Workload yêu cầu token khác cho `https://billing.example.com` với scope `invoice.create`.
6. Authorization server phát hành token dành cho Billing API.
7. Workload gửi token thứ hai đến Billing API; API kiểm tra audience, scope và policy tạo hóa đơn.
8. Nếu một token bị gửi nhầm sang API còn lại, API từ chối vì audience không khớp.

Thiết kế này làm rõ workload nào gọi API nào và quyền nào được sử dụng. Nếu một API bị xâm nhập và token của nó bị lộ, token không thể tự động dùng để gọi API kia.

## Bảng kiểm thiết kế M2M

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Workload identity | Mỗi dịch vụ có client identity riêng và credential được quản lý an toàn không? |
| Resource registry | Resource URI có ổn định, được đăng ký và allowlist theo client không? |
| Audience | Token có audience dành riêng cho resource server nhận nó không? |
| Scope | Scope có giới hạn theo API và theo hành động tối thiểu cần thiết không? |
| Token format | API biết phải xác minh JWT hay introspect opaque token theo profile nào không? |
| Issuer/time | API kiểm tra issuer, thời hạn và trạng thái token không? |
| Tenant/data | API kiểm tra tenant, ownership và quyền trên từng tài nguyên không? |
| Multi-hop | Token có bị chuyển tiếp sang dịch vụ không nằm trong audience không? Có cần token exchange không? |
| Gateway | Backend có tự xác minh token khi có thể được gọi trực tiếp không? |
| Cache | Token cache có tách theo resource, scope, tenant và sender constraint không? |
| Revocation | Độ trễ thu hồi và cache introspection có đáp ứng yêu cầu vận hành không? |
| Audit | Log có ghi client, resource, audience, scope và kết quả mà không lộ token không? |

## Những lỗi triển khai thường gặp

- **Dùng một token cho mọi API.** Tách token theo resource/audience khi các dịch vụ có ranh giới tin cậy khác nhau.
- **Coi scope thay thế audience.** Scope không xác định token được gửi đến API nào; kiểm tra cả audience và scope.
- **Coi resource URI là scope.** Resource xác định đích, scope xác định hành động; quản lý chúng riêng.
- **Cho client tự chọn resource bất kỳ.** Authorization server phải allowlist resource theo client registration và policy.
- **Dùng audience tổng quát quá rộng.** Chỉ chia sẻ audience giữa các API khi có mô hình tin cậy và policy tương thích.
- **Chuyển tiếp bearer token qua mọi hop.** Lấy token cho service đích hoặc dùng token exchange có kiểm soát.
- **Chỉ dựa vào API gateway.** Resource server cần tự xác minh token nếu có đường gọi trực tiếp hoặc ranh giới tin cậy riêng.
- **Chỉ kiểm tra token signature.** Cần kiểm tra issuer, audience, thời hạn, scope, client identity và quyền tài nguyên.
- **Dùng ID token để gọi API M2M.** API cần access token được phát hành cho audience của nó; ID token dành cho OIDC client.
- **Cache token không phân biệt resource.** Cache key phải chứa resource và scope để không dùng nhầm token.

Với M2M, mỗi access token nên gắn với resource server dự kiến và chỉ mang scope cần thiết cho dịch vụ đó. Client chỉ yêu cầu resource đã được đăng ký; authorization server xác thực client và áp dụng policy trước khi phát hành token; resource server xác minh issuer, audience, thời hạn, scope và quyền trên dữ liệu cụ thể. Khi một workload gọi nhiều API hoặc đi qua nhiều dịch vụ, hãy dùng token riêng theo đích hoặc một cơ chế token exchange được kiểm soát. Ràng buộc này giảm nguy cơ token bị dùng nhầm, hạn chế di chuyển ngang và giúp từng dịch vụ duy trì ranh giới ủy quyền rõ ràng.
