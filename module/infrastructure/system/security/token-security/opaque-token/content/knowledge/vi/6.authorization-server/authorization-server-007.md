# Quản lý scope tại Authorization Server

## 1. Vì sao Authorization Server phải quản lý scope?

Trong OAuth 2.0, **Client** xin một **access token** để gọi **Resource Server (RS)**. Token đó không nên cho phép Client truy cập mọi API và thực hiện mọi hành động. **Scope** là một cơ chế diễn đạt phạm vi ủy quyền được cấp cho Client, ví dụ chỉ đọc danh sách công việc (`tasks:read`), hoặc vừa đọc vừa sửa (`tasks:read tasks:write`).

**Authorization Server (AS)** là nơi quyết định quyền nào **được phép cấp** trong một luồng OAuth: Client đã đăng ký được xin những scope nào, chủ thể nào có quyền đồng ý, scope nào có thể cấp theo loại grant, scope có phù hợp tài nguyên đích và chính sách hiện hành không. Sau khi cấp token, **Resource Server** vẫn phải tự kiểm tra scope, audience và quyền nghiệp vụ cho từng request.

Ví dụ một Client web xin `tasks:read tasks:write` để gọi API quản lý công việc, nhưng người dùng chỉ đồng ý quyền đọc. AS phải phản ánh **phạm vi được cấp thực tế**, chẳng hạn chỉ `tasks:read`. Khi Client dùng token gọi `POST /tasks`, RS phải từ chối nếu thao tác đó cần `tasks:write`.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, điểm quan trọng là **scope nằm ở quyết định cấp quyền**, không nằm ở khả năng đọc chuỗi token. Với **opaque access token**, Client và RS không suy luận scope từ các ký tự token; RS thường nhận scope được AS xác nhận qua **token introspection**. Với JWT access token, scope có thể hiện diện trong claims đã được RS xác minh hợp lệ. Ở cả hai dạng, **định dạng token không tự quyết định chính sách quyền**.

> **Nguyên tắc:** Client *yêu cầu* scope; AS *quyết định và cấp* scope; RS *thực thi* quyền truy cập. Người dùng chấp thuận một yêu cầu không đồng nghĩa AS phải cấp mọi quyền được xin, và token có một scope cũng không có nghĩa được truy cập mọi bản ghi.

## 2. Từ vựng cốt lõi và ranh giới trách nhiệm

| Thuật ngữ | Nghĩa trong quản lý scope |
|---|---|
| **Scope** | Chuỗi định danh phạm vi ủy quyền, ví dụ `tasks:read`. Tên và ý nghĩa do hệ thống/AS và RS thống nhất; một số scope như `openid` có ngữ nghĩa theo chuẩn mở rộng tương ứng. |
| **Requested scope** | Danh sách scope Client **đề nghị** khi tạo yêu cầu cấp quyền, thường trong tham số `scope`. |
| **Registered/allowed scope** | Scope Client **được phép yêu cầu** theo đăng ký Client và chính sách AS. Không phải bằng chứng Client đã được cấp scope trong từng token. |
| **Granted scope** | Scope **thực tế AS cấp** cho lần ủy quyền/access token, có thể là tập con của requested scope. |
| **Consent** | Sự đồng ý của Resource Owner khi luồng và chính sách yêu cầu. AS vẫn có thể hạn chế quyền dù người dùng đã đồng ý. |
| **Audience/resource** | API hoặc tài nguyên đích của token, thường phản ánh bằng `aud` trong metadata. Audience cho biết token dành cho **đâu**; scope cho biết token cho phép **loại hành động nào**. |
| **Authorization grant** | Cơ chế xin token, như Authorization Code + PKCE, Client Credentials hoặc Refresh Token. Loại grant ảnh hưởng điều kiện cấp scope. |
| **Access token** | Thông tin ủy quyền Client mang đến RS. Đối với opaque token, scope thường được lưu/liên kết ở AS và công bố qua introspection. |
| **Resource Server** | API quyết định có cho thao tác trên tài nguyên cụ thể hay không dựa vào kết quả xác minh token và chính sách ứng dụng. |
| **Permission/role** | Quyền hoặc vai trò nghiệp vụ của người dùng/dịch vụ. Có thể dùng để xác định scope được cấp, nhưng **không đồng nhất** với OAuth scope. |

### 2.1. Một scope đi qua những tầng nào?

Xét yêu cầu xin `tasks:read`:

1. **Đăng ký và chính sách:** AS biết Client `tasks-web` được phép xin `tasks:read` dành cho `tasks-api`.
2. **Yêu cầu cấp quyền:** Client gửi `scope=tasks:read` trong authorization request.
3. **Quyết định:** AS xét loại grant, trạng thái Client, người dùng, consent và giới hạn chính sách.
4. **Phát token:** AS phát access token có phạm vi thực cấp, liên kết với client và tài nguyên đích.
5. **Xác minh ở RS:** RS kiểm tra token có còn hoạt động, có dành cho API này và chứa scope cần thiết không.
6. **Phân quyền nghiệp vụ:** RS kiểm tra chủ thể có quyền đọc **task cụ thể** theo owner/project/tenant không.

Nếu bước 5 chỉ kiểm tra `active=true` và bỏ qua scope, thiết kế quản lý scope ở AS không bảo vệ được API. Nếu bước 6 bị bỏ qua, token có `tasks:read` có thể làm lộ task không thuộc quyền người dùng.

## 3. Scope khác audience, role và quyền trên đối tượng

Ba câu hỏi phải được trả lời độc lập:

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| **Audience** | “Token được cấp cho **API nào**?” | `aud=https://tasks-api.example.com`. |
| **Scope** | “Token có phạm vi **hành động nào**?” | `tasks:read`. |
| **Phân quyền nghiệp vụ (RBAC/ABAC/ownership)** | “Chủ thể có được thực hiện hành động đó trên **đối tượng này** không?” | Người dùng chỉ đọc task của dự án mình được tham gia. |

Ví dụ: token còn hoạt động và có `tasks:read`, nhưng `aud` là `https://billing-api.example.com`. API tasks vẫn phải từ chối, dù tên scope trùng khớp. Ngược lại, token đúng audience và scope chưa chắc có quyền đọc task của người khác.

**Role** thường mô tả một tập trách nhiệm như `project-admin`; **scope** mô tả phạm vi ủy quyền cho Client trong một ngữ cảnh OAuth. AS có thể dựa vào role để cho phép cấp scope, nhưng RS không nên suy luận `tasks:write` tự động có nghĩa “quản trị mọi dự án”.

**Scope không phải bộ lọc bản ghi**. Ví dụ `tasks:read` thường chỉ nói một loại thao tác; bộ lọc tenant, project, owner hoặc phân loại dữ liệu cần cơ chế chính sách riêng tại RS hoặc dịch vụ quyết định quyền được RS tin cậy gọi.

## 4. Thiết kế danh mục scope để có thể vận hành lâu dài

Một hệ thống trưởng thành nên có **scope registry**: danh mục định nghĩa chính thức về tên scope, ý nghĩa, tài nguyên áp dụng, chủ sở hữu và mức nhạy cảm. Registry có thể tồn tại trong cấu hình/code/database của AS; ví dụ dưới đây là **cấu hình minh họa**, không phải schema bắt buộc của OAuth.

```yaml
scopes:
  - name: tasks:read
    description: Read tasks visible to the authorized subject
    resource: https://tasks-api.example.com
    owner_team: tasks-platform
    sensitivity: normal
    consent_required: true
    supported_grants:
      - authorization_code
      - client_credentials
  - name: tasks:write
    description: Create and edit tasks allowed by business policy
    resource: https://tasks-api.example.com
    owner_team: tasks-platform
    sensitivity: elevated
    consent_required: true
    supported_grants:
      - authorization_code
  - name: system-jobs:run
    description: Trigger approved scheduled jobs
    resource: https://jobs-api.example.com
    owner_team: operations
    sensitivity: privileged
    consent_required: false
    supported_grants:
      - client_credentials
```

Các trường `owner_team`, `sensitivity`, `consent_required`, `supported_grants` chỉ là metadata quản trị do hệ thống tự thiết kế; **OAuth 2.0 không quy định YAML hay những tên trường này**.

### 4.1. Nguyên tắc đặt tên và phân ranh giới

- **Có ý nghĩa rõ:** `tasks:read` và `tasks:write` dễ hiểu hơn `full_access`. Dùng tên nhất quán giữa tài liệu API, cấu hình AS và policy RS.
- **Tránh quá rộng:** `admin` hoặc `*` có thể tạo phạm vi ủy quyền không kiểm soát. Với thao tác nhạy cảm, định nghĩa scope riêng và thêm quyền nghiệp vụ.
- **Tránh quá chi tiết:** tạo một scope cho từng task ID khiến token khó quản lý, thay đổi liên tục và phá vỡ tính ổn định của hợp đồng. Quyền theo bản ghi thuộc policy RS.
- **Định nghĩa quan hệ quyền tường minh:** `tasks:write` **không mặc nhiên bao hàm** `tasks:read` trừ khi hợp đồng của AS/RS quy định như vậy. Không diễn giải theo tiền tố/chứa chuỗi.
- **Tên có tính phân biệt:** trong OAuth 2.0, scope là chuỗi giá trị phân biệt; Client và RS phải so khớp **đúng phần tử**, không so substring.
- **Gắn resource rõ:** các dịch vụ có cùng động từ `read` nên dùng namespace hoặc gắn resource/audience đủ chặt, tránh cấp token dùng lẫn API.

Theo RFC 6749, tham số `scope` là danh sách **các chuỗi phân cách bởi dấu cách**, và thứ tự các scope không mang ý nghĩa. AS có thể định nghĩa scope riêng nhưng phải nhất quán về cú pháp và so khớp.

Ví dụ:

```text
scope=tasks:read tasks:write

# Tập scope gồm hai phần tử:
# { "tasks:read", "tasks:write" }
# "tasks:read" KHÔNG khớp "tasks:read-all"
```

Đừng cấp quyền bằng kiểm tra `scopeString.includes("tasks:read")` vì có thể chấp nhận nhầm `tasks:read-all`. Hãy parse tập phần tử theo hợp đồng chuẩn và so khớp chính xác.

### 4.2. Scope theo hành động hay theo đối tượng?

Với CRUD API, có thể bắt đầu từ `tasks:read`, `tasks:create`, `tasks:update` và `tasks:delete` nếu yêu cầu phân tách rõ. Nếu nghiệp vụ chỉ cần đọc/ghi, hai scope `tasks:read` và `tasks:write` có thể đủ. Hãy chọn hạt độ phù hợp **trách nhiệm API**, mức nhạy cảm, nhu cầu consent và khả năng quản trị.

Ví dụ `tasks:delete` có mức rủi ro cao hơn `tasks:update`; AS có thể hạn chế `tasks:delete` cho confidential client hoặc workflow đặc biệt. RS vẫn kiểm tra người gọi có quyền xóa task cụ thể, bất kể scope.

### 4.3. Scope chuẩn và scope tự định nghĩa

- **`openid`** là scope của OpenID Connect để yêu cầu ngữ cảnh xác thực OIDC; không nên coi `openid` là quyền đọc dữ liệu API nghiệp vụ.
- **`profile`, `email`** có ngữ nghĩa OIDC trong ngữ cảnh UserInfo/claims tương ứng; không tự đồng nhất với scope dành cho API nội bộ.
- **`offline_access`** liên quan đến yêu cầu refresh token trong OIDC theo điều kiện cụ thể, nhưng **không phải bảo đảm** AS luôn cấp refresh token. Quy tắc phát refresh token phải theo profile và chính sách AS.
- **Scope tự định nghĩa** như `tasks:read` phải được mô tả, phiên bản hóa và kiểm thử theo hợp đồng AS–RS–Client.

## 5. Mô hình chính sách cấp scope tại Authorization Server

AS không nên tin rằng mọi scope Client gửi đều hợp lệ. **Danh sách yêu cầu** phải được đối chiếu với nhiều giới hạn:

```mermaid
flowchart TD
    A[Client yêu cầu scope và resource] --> B[AS xác thực hoặc nhận diện Client]
    B --> C{Scope có tồn tại và đúng cú pháp?}
    C -->|Không| X[Trả lỗi theo giao thức]
    C -->|Có| D{Client và grant được phép?}
    D -->|Không| X
    D -->|Có| E[Kiểm tra audience và chính sách tenant]
    E --> F{Có chủ thể người dùng?}
    F -->|Có| G[Đánh giá quyền, consent, rủi ro]
    F -->|Không| H[Đánh giá quyền service và policy]
    G --> I[Chốt tập scope thực cấp]
    H --> I
    I --> J{Có đáp ứng điều kiện phát token?}
    J -->|Không| X
    J -->|Có| K[Phát token với granted scope]
    K --> L[RS xác minh token và thực thi chính sách]
```

Một phép giao tập hợp giúp hình dung giới hạn lý thuyết:

```text
eligible_scopes =
    requested_scopes
    ∩ client_registered_scopes
    ∩ grant_allowed_scopes
    ∩ resource_allowed_scopes
    ∩ tenant_policy_scopes
    ∩ subject_or_service_allowed_scopes
    ∩ consented_scopes_if_required
```

Đây là **mô hình khái niệm**, không phải công thức giao thức bắt buộc. Một số điều kiện phụ thuộc nhau, ví dụ chỉ cho phép `tasks:delete` khi có xác thực mạnh, hoặc không cho đồng thời hai scope xung đột. Việc scope yêu cầu không hợp lệ, không được phép hoặc chỉ được cấp một phần phải tuân theo chính sách AS và phản hồi OAuth tương ứng; **không được âm thầm biến yêu cầu nhạy cảm thành quyền rộng hơn**.

### 5.1. Các lớp chính sách thường có

| Lớp chính sách | Ví dụ kiểm tra | Hậu quả khi không đáp ứng |
|---|---|---|
| Scope registry | `tasks:export` có được khai báo không? | Lỗi yêu cầu, chẳng hạn `invalid_scope`. |
| Client registration | `reporting-app` có được xin `tasks:write` không? | Từ chối yêu cầu hoặc cấp tập con theo chính sách hợp lệ. |
| Grant type | `tasks:delete` chỉ cho Authorization Code, không cho Client Credentials. | Không cấp scope cho grant không phù hợp. |
| Resource/audience | `tasks:read` chỉ áp dụng cho `tasks-api`. | Không cấp token sai resource, hoặc từ chối scope. |
| User/tenant policy | Người dùng bị khóa hoặc tenant cấm export. | Từ chối cấp hoặc giới hạn scope. |
| Consent | Người dùng chỉ đồng ý đọc, không đồng ý ghi. | Chỉ cấp phần đã chấp thuận hoặc từ chối luồng theo chính sách. |
| Risk/context | Thao tác nhạy cảm yêu cầu xác thực bổ sung. | Yêu cầu step-up authentication hoặc từ chối. |
| Privileged approval | Scope quản trị cần Client đã qua phê duyệt. | Không cấp scope cho Client chưa được phê duyệt. |

**Không để Client tự xác nhận quyền:** các tham số gửi lên như `scope=tasks:write` hay `resource=https://tasks-api.example.com` chỉ là **yêu cầu**, không phải quyết định được phép. AS phải so khớp đăng ký Client và chính sách nguồn tin cậy.

### 5.2. Khi cấp ít hơn scope đã yêu cầu

Theo RFC 6749, AS có thể **toàn bộ hoặc một phần bỏ qua** scope được yêu cầu theo chính sách; khi scope được cấp **khác** với scope đã yêu cầu, AS **phải** cho Client biết phạm vi thực cấp bằng tham số `scope` trong phản hồi token. Khi yêu cầu scope không hợp lệ, không biết hoặc sai cấu trúc, AS có thể trả lỗi `invalid_scope` ở bước thích hợp.

Ví dụ Client xin hai quyền:

```text
requested = { tasks:read, tasks:write }
granted   = { tasks:read }
```

Client phải xử lý trường hợp không có `tasks:write`, không tự mặc định danh sách đã xin đã được cấp. Việc AS chấp thuận một tập con chỉ phù hợp khi luồng, sản phẩm và hợp đồng bảo mật cho phép; ứng dụng cần thao tác ghi bắt buộc có thể phải báo người dùng chưa cấp đủ quyền.

## 6. Quản lý scope trong Authorization Code + PKCE

Luồng Authorization Code + PKCE phù hợp cho ứng dụng tương tác với người dùng, kể cả public client không có client secret an toàn. AS vẫn là nơi kiểm tra Client, redirect URI, `scope`, tài nguyên đích và quyết định chấp thuận.

### 6.1. Client yêu cầu phạm vi tối thiểu

Giả sử:

- AS: `https://auth.example.com`.
- Client: `tasks-web`.
- RS: `https://tasks-api.example.com`.
- Redirect URI đã đăng ký: `https://app.example.com/oauth/callback`.
- Scope cần: `tasks:read`.

Ví dụ authorization request đã rút gọn:

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&scope=tasks%3Aread&state=st_x7_example&code_challenge=ch_example&code_challenge_method=S256&resource=https%3A%2F%2Ftasks-api.example.com HTTP/1.1
Host: auth.example.com
```

`code_challenge=ch_example` chỉ là **placeholder**; triển khai thật phải tạo `code_verifier` ngẫu nhiên và tính `code_challenge` theo PKCE, dùng `S256`. `state` phải được Client liên kết và đối chiếu với yêu cầu gốc để giảm nguy cơ trộn phiên/CSRF. Tham số `resource` thuộc RFC 8707 và chỉ gửi khi AS hỗ trợ.

AS đối chiếu danh sách scope với đăng ký Client, chính sách người dùng, audience và yêu cầu consent. Nếu được cấp, AS trả **authorization code** qua redirect URI và Client đổi code tại token endpoint kèm `code_verifier`. **Authorization code không phải access token** và không được dùng để gọi RS.

### 6.2. AS trả access token cùng granted scope

Ví dụ token response, giả định AS chỉ cấp quyền đọc:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_7M2example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read"
}
```

Phần `access_token` là **opaque token**. Quyền đọc không nằm trong chuỗi `opq_7M2example` theo cách RS có thể tự kiểm; AS quản lý metadata/token state và RS xác minh qua introspection. `expires_in` là số giây hiệu lực được báo cho Client. Tên trường và semantics của metadata theo tiêu chuẩn và hợp đồng AS được tích hợp.

### 6.3. Consent không phải phép kiểm tra cuối cùng

Người dùng có thể đồng ý cho Client đọc task nhưng không có quyền đọc task thuộc dự án khác. Khi gọi `GET /projects/other/tasks`, RS phải kiểm tra chủ thể với **đối tượng truy cập**. AS chịu trách nhiệm phạm vi quyền cấp cho Client; RS thực thi chính sách truy cập cuối cùng.

AS có thể bỏ qua màn hình consent khi đã có quyết định trước đó hoặc do chính sách của ứng dụng tin cậy. Việc không hiện consent **không** đồng nghĩa bỏ qua kiểm tra scope, client, user và resource.

## 7. Quản lý scope với Client Credentials

Luồng **Client Credentials** dành cho dịch vụ tự đại diện cho chính mình. Không có bước người dùng đồng ý; AS xét quyền theo **định danh và cấu hình của Client** cùng resource và chính sách service.

Ví dụ `batch-worker` chỉ được xin `tasks:read` cho API nhiệm vụ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-batch-worker>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=tasks%3Aread&resource=https%3A%2F%2Ftasks-api.example.com
```

Tham số `resource` là tùy chọn và đòi AS hỗ trợ Resource Indicators; credential trong header chỉ minh họa. Dùng HTTPS, không ghi credential/token vào log.

**Quyết định của AS:**

1. Xác thực Client bằng phương thức phù hợp (ví dụ HTTP Basic, mTLS hoặc private-key JWT).
2. Kiểm tra Client được phép sử dụng `client_credentials`.
3. Kiểm tra `tasks:read` thuộc tập scope cho phép của Client trên `tasks-api`.
4. Kiểm tra hạn mức/chính sách rủi ro hoặc phê duyệt service nếu có.
5. Phát access token mang quyền của **service**, không giả định có người dùng cuối.

Nếu một Client kỹ thuật xin `tasks:write` mà chưa được đăng ký, AS phải từ chối hoặc áp dụng chính sách cấp tập con phù hợp và thông báo rõ scope thực cấp. Không sử dụng việc Client biết client secret làm lý do cấp mọi quyền. Khi thiết kế service-to-service, nên đăng ký **client riêng theo dịch vụ và môi trường** để thu hồi/kiểm toán chính xác.

## 8. Refresh Token, scope và nguyên tắc không tăng quyền

Refresh token, khi được AS cấp, giúp Client xin access token mới. **Refresh không được dùng để tự nâng quyền** so với authorization grant ban đầu.

Ví dụ Client đang có grant cho `tasks:read tasks:write`, nhưng chỉ muốn xin access token mới cho `tasks:read`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example&client_id=tasks-web&scope=tasks%3Aread
```

Ví dụ giả định public client; confidential client vẫn phải xác thực theo yêu cầu AS, và chính sách refresh token có thể bổ sung các biện pháp ràng buộc Client.

Theo RFC 6749, tham số `scope` của refresh request **không được chứa scope ngoài những scope đã được cấp ban đầu**; nếu bỏ qua `scope`, nó thường được hiểu là phạm vi gốc theo giao thức, nhưng AS vẫn có thể giảm quyền theo chính sách hiện hành. AS phải bảo vệ refresh token, xét trạng thái revocation và không phát access token mới vượt quá giới hạn cho phép.

### 8.1. Thay đổi quyền giữa hai lần refresh

Giả sử người dùng bị loại khỏi một dự án sau khi nhận refresh token. Nếu quyền quản trị thay đổi, AS phải có chính sách rõ: chặn refresh, giảm scope hoặc thay đổi grant. **Scope `tasks:read` được duy trì không có nghĩa quyền đọc từng task luôn giữ nguyên**; RS vẫn kiểm tra quyền động trên dữ liệu.

Đối với những scope có quyền cao, AS có thể yêu cầu cấp quyền lại, xác thực mạnh hoặc consent mới khi Client muốn mở rộng. Không “tự động cộng thêm” quyền vào access token mới chỉ vì bảng scope registry vừa có mục mới.

## 9. Phát hành opaque token gắn với scope

Opaque access token thường là chuỗi ngẫu nhiên khó đoán dùng làm tham chiếu đến trạng thái AS. AS có thể lưu thông tin về Client, chủ thể, scope thực cấp, audience, expiry và trạng thái thu hồi.

Ví dụ bản ghi logic trong token store:

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| `token_digest` | HMAC/digest của token | Khóa tra cứu không cần lưu raw token trong bảng dễ đọc nếu thiết kế hỗ trợ. |
| `client_id` | `tasks-web` | Client được cấp token. |
| `subject_id` | `user-42` | Chủ thể liên quan, khi có người dùng. |
| `granted_scopes` | `["tasks:read"]` | Tập scope **đã cấp**, không phải tập Client đã xin. |
| `audience` | `https://tasks-api.example.com` | Resource đích. |
| `expires_at` | Thời điểm UTC | Giới hạn thời gian token được chấp nhận. |
| `revoked_at` | `null` | Trạng thái thu hồi. |
| `grant_id` | `grant-42` | Liên kết với ủy quyền/refresh token theo thiết kế. |

Đây là một **thiết kế nội bộ minh họa**, không phải cấu trúc bắt buộc của opaque token hoặc RFC. Có AS dùng cơ sở dữ liệu, kho phân tán hay cấu trúc riêng. Điều bắt buộc về mặt an toàn là AS có cách xác định và phản hồi đúng **trạng thái và phạm vi quyền** của token tại thời điểm kiểm tra.

Khi AS trả token cho Client, Client thường không cần và không nên hiểu nội dung opaque token. Client có thể biết `scope` được cấp từ token response; RS phải **tin vào metadata được AS xác minh**, không tin một header Client tự thêm như `X-OAuth-Scope: tasks:write`.

## 10. Công bố scope qua token introspection

**Token introspection** (RFC 7662) cho phép RS được ủy quyền gửi token đến AS để biết token đang hoạt động và có quyền nào. Đây là cơ chế quan trọng khi RS không tự giải mã opaque token.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Chọn đọc danh sách task
    C->>AS: Xin scope=tasks:read qua OAuth grant
    AS->>AS: Kiểm tra client, consent, audience, policy
    AS-->>C: Opaque access token
    C->>RS: GET /tasks + Bearer token
    RS->>AS: POST introspect, RS tự xác thực
    AS-->>RS: active=true, scope, aud, exp
    RS->>RS: Kiểm tra scope và quyền từng task
    RS-->>C: 200 nếu được phép, lỗi nếu không
```

Ví dụ RS xác thực với AS và gửi token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_7M2example&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Theo RFC 7662, `active` là trường bắt buộc trong introspection response; các trường khác là metadata mà AS có thể trả theo chính sách và profile tích hợp. `scope` thường là chuỗi danh sách phân cách bởi dấu cách. `aud` có thể là chuỗi hoặc danh sách theo profile; RS cần hiểu đúng hợp đồng của AS. `exp` biểu diễn thời điểm hết hạn theo **Unix time tính bằng giây**.

Nếu token không hợp lệ, hết hạn, bị thu hồi hoặc AS không cho phép bên gọi nhận metadata, phản hồi có thể là:

```json
{
  "active": false
}
```

**RS không được suy ra** nguyên nhân chi tiết từ `active=false` và không được coi `active=true` là quyền truy cập mọi API. Một introspection response cho token đang hoạt động chỉ là **đầu vào** cho chính sách authorization của RS.

### 10.1. AS phải bảo vệ dữ liệu scope tại introspection

- Chỉ cho phép RS/bên gọi introspection đã được **xác thực và ủy quyền**; endpoint phải dùng TLS.
- Áp dụng chính sách tiết lộ metadata theo API/audience nếu cần; không để một RS đọc thông tin nhạy cảm của token dành cho RS khác.
- Kiểm tra trạng thái token, client/grant, expiration và revocation trước khi trả `active=true`.
- Quy định rõ trường `scope` nào bắt buộc cho RS và cách xử lý thiếu metadata. Nếu policy yêu cầu scope mà response thiếu, RS phải **từ chối theo chính sách**, không mặc định đầy đủ quyền.
- Không đưa Bearer token, client secret hay toàn bộ introspection body nhạy cảm vào access log.

**Lỗi hạ tầng khác `active=false`:** khi AS timeout hoặc trả 5xx, RS không có quyết định introspection đáng tin cậy. RS phải fail closed (có thể dùng cache còn hợp lệ theo chính sách) và trả lỗi dịch vụ thích hợp; không cho qua vì “AS đang lỗi”.

## 11. Resource Server diễn giải scope thế nào?

Mỗi API nên có một **scope-to-action mapping** được kiểm soát bởi đội sở hữu RS, có thể dùng chung nguồn đăng ký với AS để tránh trôi cấu hình.

| API | Scope cần có | Kiểm tra bổ sung tại RS |
|---|---|---|
| `GET /v1/tasks` | `tasks:read` | Lọc task theo người dùng, dự án, tenant. |
| `GET /v1/tasks/{id}` | `tasks:read` | Chủ thể phải được phép đọc task `id`. |
| `POST /v1/tasks` | `tasks:write` | Kiểm tra quyền tạo task trong project. |
| `PATCH /v1/tasks/{id}` | `tasks:write` | Quyền sửa task, trạng thái workflow, tenant. |
| `DELETE /v1/tasks/{id}` | `tasks:delete` | Quyền xóa, audit và chính sách nhạy cảm. |

### 11.1. Thuật toán kiểm tra tối thiểu

```text
function authorizeApiRequest(request, requiredScope, expectedAudience):
    token = extractSingleBearerToken(request)
    if token is missing:
        return 401

    inspection = introspectFromTrustedAS(token)
    if inspection failed due to timeout or service error:
        return 503  // fail closed, không nhầm với active=false
    if inspection.active != true:
        return 401

    if not matchesTrustedIssuerAndAudience(inspection, expectedAudience):
        return 401
    if isExpiredAccordingToPolicy(inspection):
        return 401

    grantedScopes = parseScopesAsExactSet(inspection.scope)
    if requiredScope not in grantedScopes:
        return 403

    if not subjectCanAccessObject(inspection, request.resource):
        return 403

    return ALLOW
```

Pseudocode chỉ diễn tả trách nhiệm; khi xây dựng thật, phương thức introspection, cache, issuer check, audience check, scope mapping, lỗi HTTP và quyền trên bản ghi phải dùng thư viện và hợp đồng đã cấu hình. **Không tự tin một object introspection mà Client gửi lên**.

### 11.2. Phân biệt `401` với `403`

- **`401 Unauthorized`:** thiếu token hoặc token không được chấp nhận; với Bearer có thể trả header `WWW-Authenticate` phù hợp. Token hết hạn/không hoạt động thường thuộc nhóm này.
- **`403 Forbidden`:** token hợp lệ nhưng thiếu quyền, ví dụ thiếu `tasks:write`. RFC 6750 định nghĩa lỗi `insufficient_scope`; header có thể thông báo scope cần theo chính sách.
- **`503 Service Unavailable`:** một lựa chọn hợp lý khi RS không xác minh được token vì introspection lỗi và không có kết quả cache còn tin cậy. Đây không phải bằng chứng token vô hiệu.

Ví dụ từ chối do thiếu quyền:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Tránh tiết lộ chi tiết scope quản trị/bảo mật nội bộ trong thông báo lỗi nếu nó có thể giúp đối tượng không được phép dò cấu trúc quyền; mức độ phản hồi phải theo hợp đồng API.

## 12. Scope và JWT access token: điều gì không đổi?

Nếu AS cũng phát JWT access token (ví dụ theo RFC 9068), scope có thể ở claim `scope` của JWT. RS có thể kiểm tra JWT cục bộ khi được cấu hình phù hợp:

1. Chỉ tin issuer và tập khóa ký JWKS từ cấu hình tin cậy, kiểm chữ ký bằng thuật toán allowlist.
2. Kiểm token profile/type phù hợp access token, `iss`, `aud`, `exp`, `nbf` (nếu có) và các claims bắt buộc.
3. Parse scope được AS ký thành tập giá trị chính xác, kiểm tra scope cần cho hành động.
4. Kiểm quyền trên object, tenant hoặc project theo chính sách RS.

**Không decode rồi tin ngay claim scope**: một payload JWT có thể bị đọc và sửa bằng công cụ bất kỳ; chỉ claims sau **xác minh chữ ký và ràng buộc tin cậy** mới có thể tham gia quyết định bảo mật. JWT chỉ được ký thường có payload đọc được, nên không nhúng thông tin nhạy cảm không cần thiết vào scope/claims.

Khi quyền thay đổi, JWT đã ký có thể tiếp tục mang scope cũ cho đến hết hạn nếu RS chỉ xác minh offline. Với opaque token, AS có thể đổi trạng thái hoặc metadata phục vụ introspection nhưng cache RS vẫn tạo độ trễ. Vì vậy **chiến lược cập nhật scope** phải gắn với token lifetime, revocation và cách RS nhận trạng thái.

## 13. Thay đổi scope sau khi đã phát token

AS cần định nghĩa hành vi khi người dùng bị gỡ quyền, Client bị khóa, scope bị ngừng sử dụng hoặc chính sách tenant thay đổi. Có ít nhất ba lựa chọn:

| Chiến lược | Cách hoạt động | Đánh đổi |
|---|---|---|
| **Chỉ ảnh hưởng token mới** | Token đã phát giữ scope tới khi hết hạn theo hợp đồng ban đầu. | Dễ vận hành nhưng thay đổi quyền có độ trễ. |
| **Thu hồi token/grant liên quan** | AS đánh dấu không hoạt động; introspection mới trả `active=false`. | Phản ứng nhanh hơn nhưng có thể yêu cầu Client xin token lại; cache RS còn trễ. |
| **Kiểm tra quyền động khi gọi API** | RS hỏi permission/ownership hiện hành ngoài scope. | Phù hợp quyền theo object nhưng tăng phụ thuộc vào hệ thống chính sách; cần thiết kế fail closed. |

**Giảm quyền không đồng nghĩa đổi chuỗi token.** Một opaque reference token có thể được AS gắn metadata mới tùy policy, nhưng nếu AS thay nội dung scope của token đang sống cần tính đến audit, cache và tính nhất quán của hợp đồng. Cách dễ giải thích hơn trong nhiều hệ thống là **thu hồi token cũ và cấp token mới** với scope chính xác.

### 13.1. Cửa sổ trễ khi RS cache introspection

Giả sử token có `tasks:write`, RS cache `active=true` và `scope=tasks:write` trong 60 giây. AS thu hồi quyền ghi lúc 10:00. Dù AS đã thay trạng thái ngay, RS có thể tiếp tục cho viết đến khi cache hết hạn hoặc bị vô hiệu hóa theo cơ chế đáng tin cậy.

```text
positive_cache_ttl =
    max(0, min(policy_max_cache_ttl, exp - now))
```

Đây là giới hạn minh họa khi AS cung cấp `exp` hợp lệ. Nếu `exp` không có, phải chọn TTL thận trọng theo hợp đồng, không cache vô hạn. Nếu yêu cầu gỡ quyền trong tối đa 10 giây, cache 60 giây mà không có invalidation bảo đảm **không đáp ứng** yêu cầu.

### 13.2. Thu hồi (revocation) có liên quan gì đến scope?

RFC 7009 quy định revocation endpoint cho Client được phép yêu cầu vô hiệu hóa access token/refresh token. Khi Client không còn được quyền xin `tasks:write`, AS có thể cần thu hồi grant hoặc refresh token liên quan để ngăn việc tiếp tục nhận token có scope cũ.

Một thay đổi đăng ký Client từ `tasks:read tasks:write` thành `tasks:read` **không tự bảo đảm** mọi access token đã phát lập tức bị RS từ chối. Phải xác định:

- Token đã phát có bị thu hồi hay không?
- Refresh token/grant liên quan có còn phát được scope cũ không?
- RS dùng cache introspection bao lâu?
- Cơ chế sự kiện xóa cache có đến mọi RS/region không?
- API nhạy cảm có cần kiểm tra quyền động trước khi commit không?

Đối với hành vi “logout mọi thiết bị”, thu hồi một access token đơn lẻ thường chưa đủ nếu nhiều refresh token hoặc grant còn sống.

## 14. Định nghĩa scope cho nhiều audience, API và tenant

Một Authorization Server có thể cấp token cho nhiều RS, ví dụ `tasks-api`, `billing-api` và `admin-api`. Nếu chỉ dựa vào chuỗi `read`, AS dễ tạo token có quyền không rõ phạm vi. Có thể kết hợp:

- Scope được namespace theo nghiệp vụ: `tasks:read`, `billing:read`.
- Audience chính xác: `https://tasks-api.example.com`.
- **Resource Indicators** (RFC 8707) khi AS hỗ trợ tham số `resource`, để Client xác định API đích.
- Client registration/consent/policy theo tenant, ứng dụng và loại grant.
- Token giới hạn quyền tối thiểu theo audience; không gộp scope nhạy cảm của nhiều hệ thống vào một token nếu không thật sự cần.

**Multi-tenant:** cùng tên scope `tasks:read` không đồng nghĩa người dùng thuộc tenant A được đọc task của tenant B. AS có thể giới hạn quyền theo tenant, còn RS phải xác minh ngữ cảnh tenant và chính sách truy cập dữ liệu trong request, tránh tin một tham số tenant mà Client tự khai báo.

**Confused deputy:** một RS hoặc backend không được dùng token do Client gửi tới cho một audience khác để gọi dịch vụ hạ nguồn như thể token đó được cấp cho dịch vụ ấy. Nếu hệ thống cần ủy quyền chuỗi dịch vụ, cân nhắc cơ chế token exchange (RFC 8693) hoặc xin token phù hợp audience/scope qua AS, với các kiểm tra chính sách thích hợp.

## 15. Quản trị consent, quyền nhạy cảm và cấp quyền tăng dần

### 15.1. Đồng ý có nhận thức (consent)

Với scope yêu cầu người dùng đồng ý, AS nên hiển thị mô tả đủ rõ:

| Scope | Mô tả thân thiện với người dùng |
|---|---|
| `tasks:read` | Xem công việc mà bạn có quyền truy cập. |
| `tasks:write` | Tạo và thay đổi công việc ở các dự án bạn được phép. |
| `tasks:delete` | Xóa công việc theo quyền đã được cấp. |

Không nên hiển thị toàn bộ tên scope kỹ thuật mà không giải thích, đặc biệt với quyền thay đổi hoặc xóa dữ liệu. Consent cần ràng buộc đúng Client và đối tượng tài nguyên. AS phải quyết định consent có được lưu để dùng cho lần sau, khi nào hết hạn và khi nào phải xin lại.

### 15.2. Cấp quyền tăng dần (incremental authorization)

Client chỉ nên xin `tasks:read` khi người dùng cần xem danh sách. Khi người dùng bắt đầu thao tác ghi, Client có thể khởi động **yêu cầu cấp quyền mới** để xin `tasks:write` qua AS, theo profile được hỗ trợ. Cách này giảm phạm vi quyền cấp ngay từ đầu.

Không tự sửa scope trong token hoặc refresh token để thêm quyền. Một scope mới có thể yêu cầu consent mới, xác thực bổ sung hoặc điều kiện chính sách khác.

### 15.3. Privileged scope

Scope nhạy cảm như `tasks:delete` hoặc `admin:manage-users` thường cần kiểm soát mạnh hơn scope đọc. Có thể yêu cầu:

- Chỉ cấp cho Client được phê duyệt và có cơ chế xác thực phù hợp.
- Quy tắc grant và audience cụ thể, tránh đưa vào Client Credentials công khai.
- Giới hạn lifetime, theo dõi sử dụng, giới hạn tác vụ hoặc bước xác thực bổ sung.
- Consent/quyền quản trị có phạm vi, không dựa duy nhất vào Client gửi `scope`.
- Đảm bảo RS kiểm tra cả scope và quyền nghiệp vụ, không coi scope là một lệnh vượt mọi policy.

## 16. Quản lý thay đổi và vòng đời scope registry

Scope registry cần có người chịu trách nhiệm, phiên bản cấu hình và quy trình thay đổi, đặc biệt khi AS phục vụ nhiều đội API.

Một vòng đời quản trị gợi ý:

1. **Đề xuất scope:** đội RS mô tả hành động bảo vệ, tài nguyên đích, mức nhạy cảm, vì sao scope hiện có không đủ.
2. **Đánh giá bảo mật:** xác định Client/grant được phép, consent cần thiết, quyền theo tenant/đối tượng và tác động khi token bị lộ.
3. **Đăng ký tại AS:** bổ sung scope registry và mapping policy. Không cho mặc định mọi Client cũ được xin scope mới.
4. **Triển khai RS:** bảo vệ endpoint bằng kiểm tra scope chính xác; kiểm thử thiếu scope và token sai audience.
5. **Thử nghiệm tích hợp:** xin token qua grant thực, introspect, kiểm tra trường scope thực cấp và kết quả 401/403.
6. **Theo dõi vận hành:** đo tỷ lệ request với scope mới, lỗi `invalid_scope`, `insufficient_scope` và các bất thường.
7. **Ngừng dùng/đổi tên:** triển khai lộ trình tương thích Client/RS, xử lý token cũ và refresh token; chỉ xóa scope khi không còn phụ thuộc được hỗ trợ.

### 16.1. Đổi tên hoặc bỏ một scope cũ

Ví dụ muốn thay `tasks:manage` quá rộng bằng `tasks:read` và `tasks:write`:

- Công bố rõ mapping **nghiệp vụ**, không mặc định quyền mới bằng quyền cũ.
- Tại AS, ngừng cấp `tasks:manage` cho Client mới và giới hạn Client cũ theo kế hoạch.
- Ở RS, có thể tạm hỗ trợ hai chính sách trong cửa sổ chuyển tiếp nhưng phải xác định rõ mỗi endpoint yêu cầu quyền nào.
- Kiểm tra token cũ còn hạn, refresh token/grant, các đối tượng dùng Client Credentials và cache introspection.
- Khi hết thời gian hỗ trợ, thu hồi/quản lý nốt token cũ rồi gỡ scope và mapping không còn dùng.

Nếu scope bị phát hiện **quá rộng gây rủi ro**, không nhất thiết chờ hết vòng đời thường lệ: AS và RS cần quy trình vô hiệu hóa/thu hồi khẩn cấp theo mức độ sự cố.

## 17. Bảo vệ Authorization Server khỏi lỗi quản lý scope

| Nguy cơ | Ví dụ | Biện pháp |
|---|---|---|
| **Scope escalation** | Client tự gửi `admin:all` dù chưa đăng ký. | AS kiểm tra danh sách scope Client được phép, grant và policy; không tin request. |
| **Audience confusion** | Scope giống nhau giữa API task và billing. | Giới hạn resource/audience, yêu cầu RS kiểm `aud`. |
| **Consent bypass** | Client thêm `tasks:delete` sau khi người dùng chỉ đồng ý đọc. | AS ràng buộc grant/consent với scope thực cấp; đòi consent hoặc quyết định quyền mới. |
| **Scope parsing error** | Kiểm substring `tasks:read` trong `tasks:read-all`. | Parse đúng tập scope, so khớp chính xác. |
| **Excessive privilege** | Scope `full_access` cấp cho mọi Client. | Thiết kế least privilege, đăng ký Client, phân tách scope nhạy cảm. |
| **Stale authorization** | AS đã gỡ scope nhưng RS cache `active=true` cũ. | TTL phù hợp, invalidation, thu hồi token và kiểm thử độ trễ. |
| **Tenant mix-up** | Token tenant A dùng trên dữ liệu tenant B. | AS/RS ràng buộc tenant, issuer/audience và quyền dữ liệu. |
| **Refresh privilege growth** | Client refresh rồi xin thêm scope chưa có trong grant. | AS không cho nâng scope qua refresh; bắt đầu authorization flow mới khi cần. |
| **Misused ID token** | RS chấp nhận ID token chỉ vì có claim `email`. | RS chỉ chấp nhận access token theo profile và chính sách xác minh. |
| **Bearer token theft** | Scope rộng và token bị lộ trong log. | TLS, token ngắn hạn, tránh log, phạm vi quyền tối thiểu, cân nhắc mTLS/DPoP. |
| **Introspection outage** | AS lỗi, RS bỏ kiểm tra scope để giữ API sống. | Fail closed, cache có giới hạn, timeout và khả năng dự phòng. |

### 17.1. Xác minh Client khác xác minh quyền

Một Client có client secret chính xác **không có nghĩa** được yêu cầu bất kỳ scope nào. Client authentication chứng minh danh tính Client đối với AS; chính sách authorization mới quyết định quyền được cấp. Ngược lại, **public client** không thể giữ secret dài hạn nhưng vẫn có thể dùng Authorization Code + PKCE để xin scope trong giới hạn đã đăng ký và user consent.

### 17.2. Không nhầm xác thực người dùng với scope

Nếu người dùng đã đăng nhập thành công, điều đó chỉ nói về trạng thái xác thực. Scope cho biết phạm vi ủy quyền cho Client; RS còn phải kiểm soát quyền trên resource. Để định danh người dùng theo chuẩn OIDC, ứng dụng có thể dùng ID token với mục đích dành cho Client; không coi ID token là access token cho API.

## 18. Thiết kế lớp Policy Service cho AS quy mô lớn

Một AS phục vụ nhiều sản phẩm có thể tách **Policy Decision Point (PDP)** khỏi logic endpoint, hoặc triển khai policy trực tiếp trong AS. Dù chọn phương án nào, quyết định cấp scope cần dựa trên đầu vào đáng tin cậy và có thể kiểm toán.

### 18.1. Đầu vào tối thiểu cho quyết định

```text
ScopeGrantRequest {
  client_id
  grant_type
  authenticated_subject_or_service
  requested_scopes
  requested_resources
  tenant_context
  consent_state
  security_context
}
```

Kết quả nên chứa **scope thực cấp**, resource/audience được phê duyệt, giới hạn thời gian và lý do quyết định ở mức an toàn để log. Không gửi secret hoặc raw token vào audit.

### 18.2. Pseudocode quyết định của AS

```text
function decideGrantedScopes(request, client, registry, policy):
    assert client.identityVerifiedAsRequiredForGrant
    assert client.isEnabled
    assert request.grantType in client.allowedGrantTypes

    requested = parseExactScopes(request.scope)
    if requested contains unknown, malformed or disallowed scopes:
        return invalid_scope_or_policy_denial

    resource = resolveRequestedResourceUnderTrustedPolicy(
        request.resources, client
    )
    assert resource is allowed for client and grant

    candidates = intersect(
        requested,
        client.registeredScopes,
        registry.scopesFor(resource),
        policy.scopesForGrant(request.grantType),
        policy.scopesForSubjectOrService(request.subject, resource),
        policy.scopesForTenant(request.tenant)
    )

    approved = applyConsentAndRiskPolicy(candidates, request)
    if approved does not satisfy issuance requirements:
        return deny_or_request_additional_authorization

    return {
        grantedScopes: approved,
        audience: resource,
        lifetime: policy.lifetimeFor(approved, client)
    }
```

Điều này **không thay cho OAuth specification**: cách trả lỗi, hỗ trợ cấp tập con, ràng buộc audience và nguồn quyết định quyền phải thực hiện đúng theo profile AS và luồng OAuth cụ thể. Phần giao tập hợp chỉ cho thấy **không thể lấy tập scope lớn hơn giới hạn đáng tin cậy**.

### 18.3. Nguyên tắc hiệu năng

AS không nên truy vấn vô hạn hệ thống quyền bên ngoài mỗi khi cấp token mà thiếu timeout/rate limit. Có thể cache policy registry hoặc user entitlement theo yêu cầu nhưng phải đặt TTL và cơ chế thu hồi phù hợp. Khi hệ thống quyết định quyền không sẵn sàng, **không tự cấp scope mặc định rộng** để vượt qua lỗi hạ tầng.

## 19. Ma trận kiểm thử quản lý scope

Các test phải kiểm tra cả **quyết định của AS** và **thực thi tại RS**. Token hợp lệ được phát hành không phải bằng chứng mọi endpoint bảo vệ đúng quyền.

| Nhóm | Đầu vào/điều kiện | Kỳ vọng |
|---|---|---|
| Scope hợp lệ | Client đăng ký `tasks:read`, grant/resource hợp lệ. | AS có thể cấp `tasks:read`; RS cho đọc đúng đối tượng. |
| Scope không biết | Client xin `tasks:superpower`. | AS từ chối yêu cầu scope không hợp lệ, thường `invalid_scope`. |
| Scope không đăng ký | Client chỉ có `tasks:read` nhưng xin `tasks:write`. | AS không cấp `tasks:write` trái chính sách; thông báo lỗi hoặc phạm vi thực cấp đúng. |
| Cấp tập con | Xin read + write, chỉ read được phê duyệt. | Token response công bố `scope=tasks:read`; không có quyền write. |
| So khớp sai | Token có `tasks:read-all`, API đòi `tasks:read`. | RS từ chối; không so substring. |
| Audience sai | Token có `tasks:read` nhưng `aud=billing-api`. | RS tasks từ chối token. |
| User thiếu quyền | Token có `tasks:read`, chủ thể không thuộc project. | RS từ chối đọc task dự án đó. |
| Grant không phù hợp | Client Credentials xin `user-profile:write` chỉ dành cho user grant. | AS từ chối hoặc không cấp scope không phù hợp. |
| Refresh xin tăng scope | Refresh grant chỉ có read nhưng xin write. | AS không cấp write; báo lỗi theo hợp đồng. |
| Không có consent | Scope nhạy cảm yêu cầu consent nhưng chưa được phê duyệt. | AS không cấp scope trước khi đáp ứng policy. |
| Opaque hết hạn | Introspection token trả `active=false`. | RS không chấp nhận token, thường `401`. |
| Thiếu metadata | AS trả `active=true` nhưng không trả scope bắt buộc. | RS từ chối theo hợp đồng xác minh. |
| Gỡ quyền | AS revoke token; RS đang cache scope cũ. | Độ trễ chặn quyền nằm trong mục tiêu đã cam kết. |
| AS lỗi | RS cache miss, introspection timeout/5xx. | Fail closed; phản hồi lỗi dịch vụ phù hợp. |
| Nhiều tenant | Token tenant A mang scope hợp lệ gọi resource tenant B. | RS từ chối do ràng buộc tenant/ownership. |
| Migrate JWT/opaque | Hai loại access token có quyền tương đương. | Chính sách API ra cùng quyết định ở cả hai nhánh. |

Một bộ kiểm thử tích hợp nên tạo token thử nghiệm trực tiếp qua AS, lưu **định danh test an toàn** và so sánh thực tế phản hồi introspection/điều kiện RS. Không hardcode access token thật trong mã test, không log các giá trị bearer còn sống.

## 20. Case study: quản lý scope cho ứng dụng công việc

**Bối cảnh:**

- `tasks-web`: ứng dụng tương tác với người dùng; được đăng ký xin `tasks:read` và `tasks:write`.
- `reports-batch`: service tổng hợp báo cáo, chỉ được xin `tasks:read` qua Client Credentials.
- `tasks-api`: RS bảo vệ các endpoint đọc/ghi task.
- `billing-api`: RS khác, không chấp nhận token chỉ dành cho tasks.
- AS phát **opaque access token**; RS kiểm tra introspection và áp dụng policy trên tài nguyên.

### 20.1. Ma trận cấp scope của AS

| Client | Grant | Scope cho phép | Audience | Điều kiện bổ sung |
|---|---|---|---|---|
| `tasks-web` | Authorization Code + PKCE | `tasks:read`, `tasks:write` | `tasks-api` | Người dùng được phép, consent khi cần. |
| `reports-batch` | Client Credentials | `tasks:read` | `tasks-api` | Service credential hợp lệ, quyền đọc theo policy service. |
| `reports-batch` | Client Credentials | `tasks:write` | `tasks-api` | **Không được cấp**, dù Client biết credential. |
| `tasks-web` | Authorization Code + PKCE | `billing:read` | `billing-api` | **Không được cấp** nếu chưa đăng ký và phê duyệt riêng. |

### 20.2. Ba yêu cầu minh họa

**Yêu cầu A — đọc task thành công**

Client `tasks-web` xin `tasks:read`, AS cấp opaque token với audience `tasks-api`. RS introspect thấy `active=true`, `scope=tasks:read` và đúng audience. Sau khi xác minh người dùng được đọc các task liên quan, RS trả `200 OK`.

**Yêu cầu B — xin vượt quyền**

Client `reports-batch` xin `tasks:write` dù đăng ký chỉ cho đọc. AS kiểm tra Client Credentials và scope registry rồi không cấp quyền ghi. Nếu AS có chính sách cấp tập con, phản hồi token phải phản ánh đúng scope được cấp và không bao gồm write. Khi service gọi `POST /tasks`, RS từ chối.

**Yêu cầu C — gỡ quyền khi token đã được phát**

Người dùng mất quyền ghi lúc 10:00, nhưng một opaque token cũ đã được RS cache `tasks:write` đến 10:01. AS phải có chính sách revoke/update token và cache invalidation để đáp ứng thời gian phản ánh quyền mà sản phẩm cam kết. Nếu yêu cầu là chặn trong 10 giây, cache một phút không thể được chấp nhận nếu không có cơ chế đảm bảo khác. RS vẫn nên kiểm quyền nghiệp vụ hiện hành đối với thao tác nhạy cảm.

### 20.3. Chỉ số vận hành nên quan sát

- Số token phát theo `client_id`, grant, audience và **tập scope đã được chuẩn hóa**, tránh nhãn metric quá nhiều giá trị.
- Số lần xin scope bị từ chối vì không biết, không đăng ký, thiếu consent hoặc rủi ro.
- Tỷ lệ `401 invalid_token` và `403 insufficient_scope` tại RS, tách lỗi scope với lỗi hạ tầng introspection.
- Tỷ lệ cache hit introspection, p95/p99 latency và độ trễ phản ánh revocation.
- Số Client còn dùng scope sắp ngừng hỗ trợ.
- Số lần cấp scope nhạy cảm, theo định danh nội bộ đủ để kiểm toán nhưng không lộ bearer token.

## 21. Các nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Client xin scope nào thì AS phải cấp scope đó.” | AS kiểm tra registration, grant, consent, resource và chính sách; scope thực cấp có thể hẹp hơn hoặc yêu cầu bị từ chối. |
| “Người dùng đã consent nên API phải cho qua.” | Consent là một phần quá trình cấp quyền; RS vẫn kiểm tra audience, scope và chính sách tài nguyên. |
| “Một role chính là một OAuth scope.” | Role/permission và scope là những khái niệm khác nhau, dù AS có thể dùng role để quyết định cấp scope. |
| “Scope thay cho audience.” | Token đúng scope nhưng sai audience vẫn phải bị từ chối. |
| “Opaque token không thể có scope.” | Scope được lưu/liên kết với token tại AS và có thể được trả qua introspection. |
| “Chỉ cần `active=true` là đủ.” | RS còn phải kiểm tra scope, audience, thời hạn và quyền nghiệp vụ. |
| “Scope được yêu cầu ban đầu bằng scope trong token.” | AS có thể cấp tập con; Client phải dùng scope thực cấp, không dùng requested scope như kết quả. |
| “JWT đọc được scope thì có thể tin ngay.” | RS phải xác minh chữ ký và các claims đáng tin trước khi dùng scope JWT. |
| “Đổi Client registration thì token cũ tự mất write.” | Token đã phát/cache có thể giữ trạng thái cũ đến hạn hoặc khi được thu hồi/cập nhật. |
| “Refresh token cho phép xin thêm quyền.” | Refresh không tự tăng scope vượt authorization grant ban đầu. |
| “Có `tasks:read` là đọc được mọi task.” | RS phải kiểm tra quyền trên task, tenant và dự án. |

## 22. Câu hỏi tự kiểm tra

**1.** Client xin `tasks:read tasks:write` nhưng AS chỉ cấp `tasks:read`. Client có nên gọi API chỉnh sửa task không?  
**Trả lời:** Không nên mặc định có quyền ghi. Client phải dựa vào scope thực cấp và xử lý thiếu quyền; RS vẫn phải trả `403` cho thao tác yêu cầu `tasks:write` khi token chỉ có `tasks:read`.

**2.** Token opaque có `active=true` và `scope=tasks:read`, nhưng `aud` dành cho `billing-api`. API task có nên chấp nhận không?  
**Trả lời:** Không. Audience phải phù hợp RS đang bảo vệ, độc lập với scope.

**3.** Một Client Credentials client có client secret đúng và xin `admin:delete`. AS phải xét gì?  
**Trả lời:** Xác thực Client chỉ là bước đầu; AS còn phải kiểm tra grant được phép, scope đã đăng ký, audience và chính sách cấp quyền nhạy cảm.

**4.** Người dùng đã cấp `tasks:read` nhưng không thuộc dự án có task `t42`. API có được trả nội dung task không?  
**Trả lời:** Không. Scope cho phép loại thao tác, còn RS phải xét quyền trên đối tượng cụ thể.

**5.** Client có refresh token gắn với grant chỉ cho `tasks:read`. Client gửi refresh request xin `tasks:write`. AS có được cấp quyền mới không?  
**Trả lời:** Không được mở rộng vượt scope của grant qua refresh; muốn mở rộng hợp lệ phải qua quy trình ủy quyền mới theo chính sách.

**6.** AS vừa thu hồi một opaque access token chứa `tasks:write`, RS đang cache `active=true` trong hai phút. Có thể cam kết chặn token trong 10 giây chỉ vì đã revoke ở AS không?  
**Trả lời:** Không. Phải thiết kế cache TTL/invalidation và kiểm thử độ trễ thu hồi phù hợp mức cam kết, cùng chính sách fail closed khi introspection lỗi.

## 23. Tài liệu chuẩn để tra cứu

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): định nghĩa scope, vai trò AS/Client/RS, grant, token response và `invalid_scope`.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): cách bảo vệ Authorization Code flow.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): chỉ định tài nguyên đích, giúp giới hạn audience khi xin token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): cách RS nhận `active`, `scope`, `aud` và metadata của opaque token từ AS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): truyền access token, lỗi `invalid_token` và `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token khi quyền thay đổi hoặc phiên kết thúc.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): biểu diễn scope trong JWT access token để so sánh với opaque.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): trao đổi token để phục vụ dịch vụ downstream theo audience/scope hợp lệ.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): nguyên tắc bảo mật OAuth hiện đại, giới hạn quyền và bảo vệ token.

**Điểm cần nhớ:** Quản lý scope là vòng đời **định nghĩa → đăng ký Client → xin quyền → xét chính sách và consent → cấp scope thực tế → RS thực thi → thay đổi/thu hồi**. AS phải cấp quyền tối thiểu theo Client, grant, resource và chủ thể; RS phải xác minh opaque token qua nguồn đáng tin cậy rồi kiểm tra **scope, audience, thời hạn và quyền trên tài nguyên**. TTL cache, cập nhật quyền và khả năng chịu lỗi quyết định hiệu quả bảo mật của cả thiết kế.
