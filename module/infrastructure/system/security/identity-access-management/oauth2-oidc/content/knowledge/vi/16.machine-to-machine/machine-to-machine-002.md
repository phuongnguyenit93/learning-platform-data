# Scope và quyền của ứng dụng tại API

## Mục tiêu bài học

Sau bài học, người học có thể giải thích cách một dịch vụ lấy access token để gọi API thay mặt chính nó; phân biệt scope của ứng dụng với quyền của người dùng; thiết kế scope theo nguyên tắc quyền tối thiểu; hiểu API cần xác minh token và kiểm tra quyền ở cấp tài nguyên; đồng thời bảo vệ danh tính workload, credential và access token trong giao tiếp machine-to-machine (M2M).

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Machine-to-machine là gì?

Trong giao tiếp machine-to-machine, một ứng dụng hoặc workload gọi API của một dịch vụ khác mà không có người dùng tương tác trực tiếp trong mỗi request. Ví dụ:

- Dịch vụ lập hóa đơn gọi API kho hàng để kiểm tra tồn kho.
- Tiến trình đồng bộ gửi dữ liệu từ hệ thống nhân sự sang hệ thống báo cáo.
- Một worker nền gọi API lưu trữ để tải lên tệp đã xử lý.
- Dịch vụ thanh toán yêu cầu dịch vụ sổ cái tạo bút toán.

Trong các trường hợp này, chủ thể cần được cấp quyền là **ứng dụng/workload gọi API**. OAuth 2.0 thường dùng Client Credentials Grant để cấp access token cho chính client, không đại diện cho một người dùng.

Đây là điểm khác với luồng ủy quyền có người dùng. Trong Authorization Code Flow, người dùng đăng nhập và cấp quyền cho client hành động trong phạm vi được ủy quyền. Trong Client Credentials Grant, client tự xác thực với authorization server và yêu cầu quyền ứng dụng đã được cấp trước đó. Không có bước đăng nhập người dùng hoặc consent tương tác trong từng lần lấy token.

## Client Credentials Grant và scope ứng dụng

OAuth 2.0 định nghĩa Client Credentials Grant cho confidential client. Client xác thực tại token endpoint bằng phương thức đã đăng ký, rồi yêu cầu access token với grant type `client_credentials`.

Ví dụ request dùng HTTP Basic để xác thực client:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoices.read+inventory.read
```

`BASE64_ENCODED_CLIENT_CREDENTIALS` chỉ là chỗ giữ chỗ cho thông tin xác thực đã tạo đúng quy tắc; không ghi secret thật vào ví dụ, mã nguồn hoặc log. Client có thể dùng phương thức xác thực khác nếu authorization server hỗ trợ và đã đăng ký, chẳng hạn `private_key_jwt` hoặc mutual TLS.

Trong request trên:

- `client_id` xác định client đã đăng ký với authorization server.
- Client authentication chứng minh workload đang gọi token endpoint kiểm soát credential của client.
- `grant_type=client_credentials` yêu cầu token cho chính client.
- `scope` liệt kê các quyền ứng dụng muốn yêu cầu; authorization server quyết định quyền nào được cấp.

Scope là các chuỗi do authorization server và resource server thống nhất ý nghĩa. Ví dụ `invoices.read`, `inventory.read` hoặc `inventory.reserve` có thể biểu diễn các khả năng khác nhau. Tên scope không có ý nghĩa bảo mật tự thân nếu API không định nghĩa và thực thi chúng nhất quán.

Ví dụ phản hồi token:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices.read inventory.read"
}
```

Phản hồi minh họa có access token sống 600 giây và hai scope được cấp. Authorization server có thể cấp ít scope hơn client yêu cầu; client phải đọc quyền thực tế trong phản hồi hoặc theo cơ chế token đã thỏa thuận, không được giả định yêu cầu nào cũng được chấp thuận đầy đủ.

Với Client Credentials Grant, client thường lấy access token mới bằng cách xác thực lại khi token hết hạn. Theo OAuth 2.0, authorization server không nên phát hành refresh token cho grant này; workload không nên mặc định có refresh token. Nếu một nhà cung cấp có phần mở rộng riêng, phải hiểu rõ vòng đời và rủi ro của phần mở rộng đó.

## Scope của ứng dụng không phải quyền của người dùng

Scope trong M2M mô tả khả năng mà client được phép yêu cầu khi gọi API. Nó không khẳng định một người dùng cụ thể đã đăng nhập, đồng ý hoặc thực hiện hành động.

| Thuộc tính | M2M / Client Credentials | Luồng có người dùng |
|---|---|---|
| Chủ thể chính | Client/workload. | Người dùng, thường cùng client đại diện cho họ. |
| Nguồn cấp quyền | Đăng ký client, chính sách tổ chức và cấu hình authorization server. | Grant/consent của người dùng kết hợp chính sách ứng dụng và tổ chức. |
| Ý nghĩa scope | Khả năng API mà ứng dụng được cấp. | Phạm vi hành động client được phép thực hiện thay mặt người dùng. |
| Có tương tác đăng nhập người dùng? | Không trong mỗi lần lấy token. | Có trong quy trình xác thực/ủy quyền ban đầu hoặc khi cần xác thực lại. |
| API cần biết | Dịch vụ nào đang gọi và quyền ứng dụng nào được cấp. | Người dùng nào đang hành động, client nào đại diện và quyền nào áp dụng. |

Ví dụ, `invoices.read` cấp cho `reporting-worker` cho phép workload gọi chức năng đọc hóa đơn trong phạm vi được định nghĩa. Nó không có nghĩa một nhân viên cụ thể đã đồng ý cho worker đọc mọi hóa đơn của họ. Nếu API cần thực hiện hành động thay mặt một người dùng, phải dùng mô hình ủy quyền có ngữ cảnh người dùng phù hợp.

Không giả mạo user identity bằng cách đặt email, username hoặc `user_id` tùy ý vào request body. API phải lấy danh tính workload từ token đã xác minh và chỉ sử dụng danh tính người dùng khi có bằng chứng ủy quyền riêng.

## Thiết kế scope theo nguyên tắc quyền tối thiểu

Một scope nên mô tả một khả năng có ranh giới rõ ràng, đủ nhỏ để cấp đúng nhu cầu của từng client. Tránh scope quá rộng như `admin`, `all`, `system.full_access` nếu không có trường hợp sử dụng đặc biệt được kiểm soát chặt.

Ví dụ thiết kế:

| Scope | Khả năng được phép | Ví dụ client cần dùng |
|---|---|---|
| `inventory.read` | Đọc dữ liệu tồn kho. | Worker báo cáo tồn kho. |
| `inventory.reserve` | Tạo yêu cầu giữ hàng. | Dịch vụ xử lý đơn hàng. |
| `invoices.read` | Đọc hóa đơn được phép truy cập. | Dịch vụ lập báo cáo. |
| `invoices.issue` | Phát hành hóa đơn. | Dịch vụ lập hóa đơn. |
| `ledger.entries.create` | Tạo bút toán trong sổ cái. | Dịch vụ thanh toán được phê duyệt. |

Khi thiết kế, hãy xác định:

1. API/resource server nào sở hữu scope và chịu trách nhiệm kiểm tra nó.
2. Hành động cụ thể nào được cho phép; chỉ đọc, tạo, cập nhật hay xóa.
3. Client/workload nào thực sự cần hành động đó.
4. Phạm vi tenant, tổ chức, loại tài nguyên hoặc giới hạn nghiệp vụ đi kèm.
5. Chủ thể nào phê duyệt việc cấp scope và cách thu hồi khi nhu cầu kết thúc.

Scope nên được đặt tên ổn định, có tài liệu, có chủ sở hữu và có kiểm thử. Không dùng một scope duy nhất cho nhiều hành động khác mức rủi ro nếu API không thể phân biệt chúng.

### Scope rộng và scope hẹp

Giả sử một worker chỉ cần đọc tồn kho để tạo báo cáo. Nếu cấp `inventory.admin`, worker có thể có khả năng cập nhật hoặc xóa dữ liệu dù không cần. Nếu chỉ cấp `inventory.read`, phạm vi tác động khi credential bị lộ sẽ nhỏ hơn.

Quyền tối thiểu cần áp dụng cả ở hai lớp:

- **Cấp token:** authorization server chỉ cấp scope cần thiết cho client.
- **Thực thi API:** resource server kiểm tra scope và policy cho từng request, không tin rằng việc client đã nhận token đồng nghĩa mọi hành động đều được phép.

Không để client tự quyết định scope thực tế. Client chỉ yêu cầu; authorization server cấp theo chính sách. API chỉ chấp nhận quyền đã được cấp và phù hợp với tài nguyên của chính API.

## Scope, application role và permission

Các hệ thống có thể dùng các khái niệm scope, application role và permission. Chúng liên quan nhưng không đồng nghĩa:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| OAuth scope | Giới hạn khả năng API được cấp cho token/client. | `invoices.read`. |
| Application role | Nhóm quyền hoặc vai trò được gán cho một workload/client. | `billing-processor`. |
| Permission | Hành động cụ thể trên loại tài nguyên. | `invoice.read`, `invoice.issue`. |
| Policy | Quy tắc quyết định hành động có được phép trong ngữ cảnh cụ thể không. | Chỉ xử lý hóa đơn thuộc tenant được cấu hình và còn ở trạng thái hợp lệ. |

Một role có thể ánh xạ thành nhiều permission; một scope có thể bao phủ một hoặc một nhóm thao tác API theo thiết kế. Resource server có thể kiểm tra scope trước, rồi kiểm tra permission và policy nội bộ để giới hạn tài nguyên, tenant, trạng thái hoặc hạn mức.

Tên claim mang role/permission trong access token không được chuẩn hóa đồng nhất giữa mọi nhà cung cấp. Có nơi dùng `roles`, `groups`, `permissions`, `scope` hoặc `scp`. API phải dựa vào hợp đồng token với issuer đã tin cậy, không tự suy nghĩa chỉ từ tên claim.

## Access token dành cho resource server nào?

Access token cần được cấp cho đúng API/resource server. API phải kiểm tra token có intended audience phù hợp. Token hợp lệ về chữ ký nhưng có `aud` dành cho API khác không được chấp nhận.

Ví dụ kiến trúc:

```text
reporting-worker
      |
      | Client Credentials: inventory.read
      v
Authorization Server
      |
      | Access token dành cho Inventory API
      v
Inventory API
      |
      | Kiểm tra issuer, audience, thời hạn, token và scope
      v
Inventory data
```

Nếu một workload gọi nhiều API, không nên mặc định dùng một access token có quyền rộng cho tất cả. Hãy cấp token riêng cho từng resource/audience hoặc theo cơ chế resource indicator/token exchange được hệ thống hỗ trợ. Điều này giới hạn tác động nếu token bị lộ.

## API phải xác minh token và thực thi quyền

Resource server không được tin client chỉ vì client đã xác thực thành công ở token endpoint. Mỗi request đến API phải được kiểm tra độc lập.

Với access token dạng JWT, API cần xác minh tối thiểu:

- Chữ ký bằng khóa phù hợp được lấy từ issuer tin cậy, theo thuật toán được cho phép.
- `iss` đúng authorization server đã cấu hình.
- `aud` chứa đúng resource server/API.
- `exp` chưa hết hạn; xử lý `nbf` và sai lệch đồng hồ theo chính sách.
- Loại token và các claim bảo mật phù hợp với profile/hợp đồng token đang sử dụng.
- Scope hoặc quyền ứng dụng có đủ cho endpoint/action đang gọi.

Không chỉ decode JWT rồi tin payload. Decode không xác minh chữ ký. Không chấp nhận `alg=none`, không cho token tự chọn nguồn khóa tùy ý và không bỏ qua kiểm tra audience.

Với access token opaque, API có thể dùng introspection endpoint hoặc cơ chế xác minh do authorization server cung cấp. Khi introspection, cần xác thực resource server với endpoint và kiểm tra trạng thái `active`, audience/resource, scope, thời hạn cùng thông tin client theo hợp đồng.

Sau khi xác minh token, API tiếp tục kiểm tra policy nghiệp vụ. Ví dụ, `invoices.read` có thể cho phép gọi chức năng đọc hóa đơn nhưng API vẫn cần giới hạn hóa đơn thuộc tenant mà client được cấp quyền. Scope không thay thế kiểm tra quyền trên từng đối tượng.

## Luồng M2M hoàn chỉnh

```mermaid
sequenceDiagram
    participant W as Workload A
    participant AS as Authorization Server
    participant API as Resource Server B
    W->>AS: POST /token, client authentication, grant_type=client_credentials, scope
    AS->>AS: Xác minh client và chính sách cấp quyền
    AS-->>W: Access token với scope được cấp
    W->>API: Request + Bearer access token
    API->>API: Xác minh token, issuer, audience, thời hạn
    API->>API: Kiểm tra scope và policy tài nguyên
    alt Được phép
        API-->>W: Kết quả API
    else Bị từ chối
        API-->>W: 401 hoặc 403 phù hợp
    end
```

Các bước:

1. Đăng ký client/workload tại authorization server và cấu hình phương thức xác thực.
2. Gán các scope ứng dụng tối thiểu theo nhiệm vụ của workload.
3. Workload lấy credential từ secret manager, certificate store hoặc nền tảng danh tính workload.
4. Workload xác thực tại token endpoint và yêu cầu Client Credentials Grant.
5. Authorization server kiểm tra client, trạng thái, phương thức xác thực và chính sách cấp quyền.
6. Authorization server phát access token với quyền thực tế được cấp và audience phù hợp.
7. Workload gửi token đến API qua HTTPS trong header Bearer.
8. API xác minh token, kiểm tra scope, client identity và policy theo tài nguyên.
9. API trả kết quả hoặc từ chối request; sự kiện được ghi audit mà không lộ token.

## Phân biệt 401 và 403

API nên phân biệt lỗi xác thực token với lỗi thiếu quyền:

| Phản hồi | Ý nghĩa thường gặp | Hành động của workload |
|---|---|---|
| `401 Unauthorized` | Không có token hoặc token không hợp lệ, hết hạn, sai issuer/audience. | Lấy token hợp lệ mới hoặc sửa cấu hình; không lặp vô hạn. |
| `403 Forbidden` | Token được chấp nhận nhưng scope/policy không cho phép hành động. | Không retry cùng token; yêu cầu thay đổi quyền qua quy trình phê duyệt nếu nhu cầu hợp lệ. |
| `429 Too Many Requests` | API giới hạn tốc độ. | Tôn trọng `Retry-After`, backoff và giới hạn concurrency. |
| `5xx` | API gặp lỗi phía server. | Retry có giới hạn và idempotency phù hợp; không tự động tăng scope. |

Không xử lý `403` bằng cách yêu cầu scope cao hơn một cách tự động. Việc cấp quyền phải có chủ sở hữu và phê duyệt, đặc biệt với scope có thể thay đổi dữ liệu hoặc tạo giao dịch.

## Client identity và workload identity

`client_id` nhận diện client đăng ký tại authorization server. Tuy nhiên, trong hệ thống lớn, cần xác định workload thực tế nào đang sử dụng client đó. Nếu nhiều dịch vụ cùng dùng một credential, API và audit khó phân biệt nguồn gọi và khó thu hồi riêng từng workload.

Nên:

- Cấp client riêng cho từng service hoặc workload có ranh giới tin cậy khác nhau.
- Không chia sẻ một secret giữa nhiều ứng dụng, môi trường hoặc tenant.
- Gắn credential với danh tính workload từ nền tảng triển khai khi có thể.
- Ghi audit theo client/workload reference, API, hành động, tài nguyên và kết quả.
- Có quy trình thu hồi riêng khi workload ngừng hoạt động hoặc bị xâm phạm.

Client Credentials Grant dùng client authentication để chứng minh client. Nếu môi trường hỗ trợ, có thể dùng credential ràng buộc mạnh hơn shared secret, chẳng hạn chứng thư mTLS hoặc `private_key_jwt`. Một số kiến trúc workload identity còn cho phép workload nhận credential ngắn hạn từ nền tảng tin cậy, giảm việc phân phối secret tĩnh.

## Bảo vệ access token và credential M2M

Access token Bearer có thể được sử dụng bởi bất kỳ bên nào sở hữu nó. Nếu token bị lộ, kẻ tấn công có thể gọi API trong phạm vi token còn hiệu lực. Bảo vệ cần bao phủ cả credential của client và token được phát hành.

### Credential của client

- Lưu secret/private key trong secret manager hoặc hệ thống quản lý khóa phù hợp.
- Không nhúng secret vào mã nguồn, image container, biến frontend hoặc tệp cấu hình công khai.
- Hạn chế quyền đọc theo workload; tách dev, staging và production.
- Luân chuyển credential, thu hồi ngay khi nghi bị lộ và theo dõi việc sử dụng bất thường.
- Với private key, ưu tiên phần cứng hoặc kho khóa không cho phép xuất khóa nếu nền tảng hỗ trợ.

### Access token

- Chỉ truyền qua HTTPS và dùng đúng audience/resource.
- Lưu trong bộ nhớ hoặc kho bí mật phù hợp; không ghi token vào log, trace, URL hoặc metric.
- Dùng thời hạn ngắn phù hợp rủi ro và tải vận hành.
- Không chia sẻ token giữa các service nếu không có nhu cầu và ràng buộc được thiết kế rõ.
- Có quy trình xử lý token bị lộ: thu hồi grant/credential, chặn client, xoay khóa và điều tra phạm vi ảnh hưởng.

### Giảm nguy cơ replay

TLS bảo vệ token trên đường truyền nhưng không ngăn token bị lấy cắp từ log, bộ nhớ hoặc máy chủ bị xâm nhập. Với API nhạy cảm, cân nhắc access token ràng buộc sender như mTLS hoặc DPoP nếu authorization server và resource server hỗ trợ. Các cơ chế này yêu cầu client chứng minh sở hữu khóa/certificate tương ứng, làm giảm khả năng token bị bên khác dùng lại.

## Thu hồi quyền và vòng đời client

Khi workload đổi nhiệm vụ, ngừng hoạt động hoặc bị xâm phạm, quyền cần được thu hồi ở cấp client/grant và API phải nhận biết thay đổi trong thời gian phù hợp.

Các biện pháp:

1. Thu hồi hoặc vô hiệu hóa client credential tại authorization server.
2. Thu hồi grant hoặc quyền ứng dụng không còn cần thiết.
3. Nếu có revocation endpoint, thu hồi token liên quan theo cơ chế được hỗ trợ.
4. Với JWT tự chứa, hiểu rằng API có thể tiếp tục chấp nhận token đến `exp` nếu không có kiểm tra trạng thái bổ sung; dùng thời hạn ngắn, introspection, denylist hoặc cơ chế thu hồi phù hợp với yêu cầu.
5. Xóa credential và secret khỏi workload đã ngừng hoạt động.
6. Kiểm tra audit log và giới hạn quyền của các client còn lại.

Không nhầm thu hồi client secret với việc mọi access token đã phát hành lập tức mất hiệu lực. Hiệu lực token đang tồn tại phụ thuộc cách resource server kiểm tra trạng thái và thiết kế token. Phải có kế hoạch rõ cho thời gian từ khi thu hồi đến khi API ngừng chấp nhận.

## M2M không dùng ID token để gọi API

Client Credentials Grant là luồng OAuth 2.0 cho ứng dụng, không phải luồng đăng nhập OIDC cho người dùng. Trong trường hợp thông thường:

- Client yêu cầu access token với `grant_type=client_credentials`.
- Không cần scope `openid` vì không thực hiện yêu cầu xác thực người dùng OIDC.
- Không có ID token để chứng minh người dùng đăng nhập.
- API dùng access token để kiểm tra quyền của client/workload.

Không gửi ID token đến resource API để thay access token. Không dùng claim profile như `email`, `name` hoặc `sub` từ một token bất kỳ để suy ra người dùng đang thực hiện hành động. Nếu nghiệp vụ cần truy vết hành động theo người dùng, hãy dùng luồng delegated authorization phù hợp hoặc cơ chế token exchange/on-behalf-of được hệ thống hỗ trợ và kiểm tra rõ ngữ cảnh người dùng.

## Ví dụ: dịch vụ lập hóa đơn gọi API kho hàng

Một `billing-worker` cần đọc tồn kho để kiểm tra mặt hàng trước khi phát hành hóa đơn. Worker chỉ cần quyền `inventory.read`, không cần cập nhật tồn kho hoặc quản trị hệ thống.

Thiết kế:

1. Đăng ký `billing-worker` là confidential client riêng.
2. Gán scope `inventory.read` và audience của Inventory API.
3. Lưu credential trong secret manager hoặc dùng workload identity/mTLS nếu có.
4. Worker lấy token qua Client Credentials Grant.
5. Worker gọi `GET /inventory/items/{itemId}` với access token.
6. Inventory API xác minh issuer, audience, chữ ký/trạng thái, thời hạn và scope.
7. API kiểm tra thêm tenant, mặt hàng và phạm vi dữ liệu mà `billing-worker` được phép đọc.
8. API trả dữ liệu hoặc từ chối nếu client truy cập ngoài phạm vi.

Nếu sau này worker cần giữ hàng, nhóm phụ trách quyền sẽ xem xét cấp thêm `inventory.reserve` sau khi có lý do nghiệp vụ và phê duyệt. Không tự cấp scope mới chỉ vì API trả `403`.

## Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Dùng một client credential cho nhiều dịch vụ | Khó quy trách nhiệm và thu hồi riêng; một dịch vụ bị xâm phạm ảnh hưởng các dịch vụ khác. | Tách client/workload theo ranh giới tin cậy. |
| Cấp scope `admin` hoặc `all` cho worker chỉ cần đọc | Tăng phạm vi thiệt hại nếu token bị lộ. | Thiết kế scope hẹp theo hành động và API. |
| Coi scope M2M là consent của người dùng | Gán sai chủ thể và ý nghĩa ủy quyền. | Phân biệt quyền ứng dụng với quyền delegated của người dùng. |
| API chỉ decode JWT | Token giả hoặc token dành cho API khác có thể được chấp nhận. | Xác minh chữ ký, issuer, audience, thời hạn và quyền. |
| Không kiểm tra audience | Token hợp lệ cho dịch vụ khác có thể được dùng nhầm. | Chỉ chấp nhận token dành cho API hiện tại. |
| Dùng access token cho nhiều API không liên quan | Token bị lộ có phạm vi ảnh hưởng rộng. | Cấp token theo resource/audience và quyền cần thiết. |
| Coi `403` là lý do tự động xin scope cao hơn | Workload có thể tự nâng quyền ngoài quy trình phê duyệt. | Dừng request và thực hiện quy trình cấp quyền có kiểm soát. |
| Ghi token hoặc client secret vào log | Credential bị lộ qua hệ thống quan sát. | Redact header/body nhạy cảm và kiểm soát log. |
| Nghĩ thu hồi secret làm token hiện tại hết hiệu lực ngay | API có thể tiếp tục chấp nhận JWT đến hết hạn. | Thiết kế TTL, introspection và quy trình thu hồi rõ ràng. |
| Dùng Client Credentials để giả lập hành động người dùng | Audit và authorization không phản ánh đúng chủ thể. | Dùng delegated flow hoặc cơ chế on-behalf-of phù hợp. |

## Checklist triển khai M2M

- Client có được xác định là confidential workload và có danh tính riêng không?
- Client Credentials Grant có phù hợp với việc workload hành động thay mặt chính nó không?
- Scope có hẹp, có chủ sở hữu và được phê duyệt theo nhu cầu không?
- Authorization server có cấp đúng audience/resource cho API đích không?
- API có xác minh chữ ký hoặc introspection, issuer, audience, thời hạn và trạng thái token không?
- API có kiểm tra scope và policy trên tenant/tài nguyên cụ thể không?
- Credential có được lưu trong secret manager hoặc cơ chế workload identity an toàn không?
- Token có thời hạn phù hợp, không bị ghi vào log và không dùng lại ngoài resource được cấp không?
- Có quy trình rotation, revocation và xử lý workload bị xâm phạm không?
- Audit có phân biệt client/workload, API, hành động và kết quả không?
- Nếu cần hành động thay mặt người dùng, hệ thống có dùng delegated authorization thay vì giả lập user bằng dữ liệu tùy ý không?

## Tự kiểm tra

1. Client Credentials Grant phù hợp với tình huống nào và vì sao nó không đại diện cho một người dùng?
2. Scope `inventory.read` trong M2M thể hiện quyền của ai?
3. Authorization server và resource server có trách nhiệm gì trong việc cấp và thực thi scope?
4. Vì sao một access token hợp lệ về chữ ký vẫn có thể bị API từ chối do audience không phù hợp?
5. Scope khác application role, permission và policy như thế nào?
6. Vì sao API cần kiểm tra tenant/tài nguyên sau khi đã kiểm tra scope?
7. Vì sao thu hồi client secret không nhất thiết làm mọi JWT access token đã phát hành mất hiệu lực ngay?
8. Khi nào cần delegated authorization thay cho Client Credentials Grant?

Trong kiến trúc machine-to-machine, hãy cấp cho mỗi workload danh tính và scope vừa đủ, phát access token cho đúng API, rồi để resource server xác minh token và thực thi policy ở cấp tài nguyên. Scope mô tả khả năng của ứng dụng; nó không thay thế danh tính người dùng, consent hoặc các điều kiện nghiệp vụ cần thiết cho một hành động cụ thể.
