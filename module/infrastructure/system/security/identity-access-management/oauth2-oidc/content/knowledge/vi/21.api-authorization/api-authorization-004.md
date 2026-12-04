# Quyền ủy quyền bởi người dùng và quyền riêng của ứng dụng

Một API có thể được gọi thay mặt người dùng đang đăng nhập hoặc bởi một ứng dụng/workload tự hoạt động. Hai trường hợp này tạo ra **hai ngữ cảnh ủy quyền khác nhau**. Với quyền ủy quyền bởi người dùng (delegated access), client hành động trong phạm vi người dùng đã cấp và chính sách của tổ chức cho phép. Với quyền riêng của ứng dụng (application-only access), client hành động bằng danh tính và quyền được gán cho chính ứng dụng, không có người dùng cuối làm chủ thể của request.

OAuth 2.0 hỗ trợ cả hai mô hình, nhưng không áp đặt một tên claim hay một định dạng token duy nhất cho delegated permissions và application permissions. Authorization Server (AS) có thể biểu diễn quyền bằng `scope`, `roles`, claim riêng hoặc cơ chế introspection. Resource Server (RS) phải hiểu profile token và hợp đồng quyền đã cấu hình cho issuer, đồng thời xác minh token trước khi quyết định hành động. Không được coi mọi access token là token người dùng hoặc mọi token có scope là token delegated.

Chủ đề thuộc phạm vi bảo mật OAuth 2.0/OpenID Connect (OIDC) tổng quát, áp dụng cho web server, SPA, native app, API, microservice và workload. OAuth 2.0 dùng để ủy quyền; OIDC bổ sung xác thực người dùng cho client. Nội dung không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Hai mô hình ủy quyền

### 1.1. Quyền ủy quyền bởi người dùng (delegated permissions)

Trong delegated access, người dùng cuối đăng nhập và cấp quyền cho một client thực hiện một số thao tác thay mặt họ. Client nhận access token có phạm vi bị giới hạn bởi quyền mà người dùng/AS đã chấp thuận và chính sách của tổ chức.

Ví dụ:

- Người dùng mở ứng dụng quản lý công việc và cho phép ứng dụng đọc danh sách dự án của họ.
- Nhân viên dùng cổng tài chính để xem hóa đơn mà họ được phép truy cập.
- Ứng dụng mobile gửi yêu cầu cập nhật hồ sơ trong phạm vi người dùng đã cấp.
- Một dịch vụ backend xử lý tác vụ theo yêu cầu của người dùng và cần gọi API tiếp theo trong cùng ngữ cảnh ủy quyền.

Client không được tự mở rộng quyền của người dùng. Dù token có scope `documents.read`, RS vẫn cần kiểm tra người dùng có quyền đọc tài liệu cụ thể hay không, tài liệu có thuộc tenant của họ hay không và trạng thái tài nguyên có cho phép truy cập không.

### 1.2. Quyền riêng của ứng dụng (application-only permissions)

Trong application-only access, ứng dụng/workload tự xác thực với AS và gọi API bằng quyền được cấp cho chính client. Không có người dùng cuối đang đăng nhập hoặc đứng ra cấp quyền cho từng request. Một ví dụ phổ biến là OAuth Client Credentials Grant.

Ví dụ:

- Job nền chạy mỗi đêm để xuất báo cáo đã được phê duyệt.
- Dịch vụ đồng bộ dữ liệu giữa hai hệ thống theo lịch.
- Workload giám sát trạng thái tài nguyên và gửi cảnh báo.
- Backend xử lý hàng đợi công việc không gắn với một phiên người dùng đang hoạt động.

Application-only không có nghĩa ứng dụng được toàn quyền. AS phải gán quyền tối thiểu cho client; RS phải nhận diện đúng workload và giới hạn dữ liệu, hành động, tenant, thời gian hoặc môi trường mà workload được phép truy cập.

### 1.3. So sánh nhanh

| Tiêu chí | Delegated access | Application-only access |
| --- | --- | --- |
| Chủ thể chính | Người dùng cuối trong ngữ cảnh client. | Client/workload/service principal. |
| Người dùng có hiện diện? | Thường có ở bước cấp quyền; request sau đó có thể chạy qua phiên/token đã cấp. | Không cần người dùng cuối cho mỗi request. |
| Cách cấp quyền | Người dùng và/hoặc quản trị viên chấp thuận quyền client được yêu cầu, theo policy AS. | Quyền được gán trước cho client, thường do quản trị viên hoặc quy trình quản trị workload phê duyệt. |
| Grant thường gặp | Authorization Code, Device Authorization; có thể có token exchange/OBO theo triển khai. | Client Credentials hoặc cơ chế workload identity tương đương. |
| Danh tính trong token | Thường có ngữ cảnh người dùng và client; claim cụ thể tùy AS. | Đại diện cho ứng dụng/workload; không có user subject theo nghĩa người dùng cuối. |
| Phạm vi quyền | Bị giới hạn bởi quyền người dùng, quyền client, consent và policy. | Bị giới hạn bởi quyền được gán cho ứng dụng và policy của RS. |
| Trường hợp phù hợp | Hành động được thực hiện thay mặt một người dùng cụ thể. | Tác vụ nền hoặc service-to-service không có người dùng cuối. |
| Rủi ro nổi bật | Client truy cập quá phạm vi người dùng; nhầm người dùng với client. | Credential workload bị lộ có thể cho phép truy cập diện rộng; quyền app-only quá lớn. |

Các tên “delegated permission” và “application permission” được nhiều nền tảng định danh sử dụng. Đây là cách phân loại phổ biến trong hệ sinh thái sản phẩm; OAuth Core không bắt buộc mọi AS phải dùng đúng các tên đó hoặc biểu diễn quyền bằng cùng loại claim.

## 2. Delegated access hoạt động như thế nào?

Một luồng phổ biến là Authorization Code Flow với PKCE. Client đưa người dùng đến AS, người dùng xác thực và chấp thuận quyền, sau đó client đổi authorization code lấy token. Với OIDC, request có scope `openid` và client nhận ID token nếu OP cấp.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server / OP
    participant RS as Resource Server

    U->>C: Mở chức năng cần truy cập API
    C->>AS: Authorization request + scope + PKCE challenge
    AS->>U: Xác thực và hiển thị consent nếu cần
    U->>AS: Chấp thuận quyền
    AS-->>C: Authorization code qua redirect
    C->>AS: Đổi code + PKCE verifier
    AS-->>C: Access token (và ID token nếu OIDC)
    C->>RS: API request với access token
    RS->>RS: Xác minh token và quyền người dùng/client
    RS-->>C: Kết quả theo policy tài nguyên
```

Trong delegated flow, access token có thể mang scope được cấp và định danh người dùng theo profile AS. Client ID xác định ứng dụng đang gọi API. RS cần xem xét cả người dùng lẫn client nếu policy yêu cầu: một người dùng có thể được phép thao tác trực tiếp nhưng không muốn hoặc không được phép cấp quyền cho một client cụ thể; ngược lại, client có thể chưa được tổ chức phê duyệt quyền đó.

### 2.1. Người dùng và client cùng giới hạn quyền

Một cách hình dung hữu ích là quyền delegated bị giới hạn bởi giao của nhiều điều kiện:

```text
Quyền hiệu lực = quyền người dùng
              ∩ quyền client được phép yêu cầu
              ∩ quyền người dùng/administrator đã chấp thuận
              ∩ policy của Authorization Server
              ∩ policy hiện hành của Resource Server
```

Đây là mô hình tư duy, không phải công thức token bắt buộc trong OAuth. Một AS có thể thực hiện các phép giao này ở thời điểm cấp token, lúc introspection hoặc trong policy engine. RS vẫn chịu trách nhiệm kiểm tra quyền trên tài nguyên thực tế.

### 2.2. Ví dụ token delegated

Một access token có thể chứa các thông tin minh họa như sau:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-481",
  "aud": "documents-api",
  "client_id": "project-portal",
  "scope": "documents.read documents.update",
  "exp": 1796400000
}
```

Đây chỉ là ví dụ payload, không phải schema bắt buộc cho mọi AS. `sub` ở đây đại diện người dùng theo profile được chọn; `client_id` nhận diện client; `scope` biểu diễn quyền API được cấp. RS phải xác minh chữ ký/active status, issuer, audience, thời hạn và token profile trước khi tin các claim.

Token có `documents.read` không tự chứng minh người dùng được đọc mọi tài liệu. RS cần kiểm tra ownership, membership, tenant, classification và policy của tài liệu được yêu cầu.

## 3. Application-only access hoạt động như thế nào?

Với Client Credentials Grant, confidential client xác thực với AS bằng phương thức đã đăng ký, chẳng hạn `private_key_jwt`, mTLS hoặc client secret theo chính sách. AS kiểm tra client, grant và quyền được gán, sau đó cấp access token cho workload.

```mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant RS as Resource Server

    W->>AS: Token request: client_credentials + scope/resource
    AS->>AS: Xác thực client và kiểm tra quyền được gán
    AS-->>W: Access token application-only
    W->>RS: API request với access token
    RS->>RS: Xác minh token và workload policy
    RS-->>W: Kết quả theo quyền ứng dụng
```

Trong mô hình này, token đại diện cho workload/client. RS không nên tự tạo một người dùng giả hoặc coi `client_id` là `sub` của người dùng cuối. Cách claim được biểu diễn phụ thuộc AS; một số profile dùng `client_id`, `azp`, `appid`, `sub`, `roles` hoặc claim riêng. Không suy luận chỉ từ tên claim; phải dựa trên metadata, tài liệu issuer và cấu hình client đã tin cậy.

### 3.1. Ví dụ token application-only

Một token application-only có thể được biểu diễn khái niệm như sau:

```json
{
  "iss": "https://identity.example.com",
  "aud": "reporting-api",
  "client_id": "nightly-exporter",
  "roles": ["reports.export"],
  "exp": 1796400000
}
```

Một số AS dùng claim `roles` hoặc app role để biểu diễn quyền ứng dụng; một số khác dùng `scope`, claim riêng hoặc introspection response. OAuth không bắt buộc application permission phải nằm trong `roles`, cũng không bảo đảm mọi token application-only đều không có claim `sub`. RS phải hiểu token profile cụ thể và xác định rõ principal là workload.

### 3.2. Không có người dùng không có nghĩa không cần audit

Với application-only, audit cần ghi nhận workload/client nào thực hiện hành động, thay vì tạo một người dùng giả. Nên lưu client/workload identity, audience, action, resource, tenant, correlation ID và policy version ở mức cần thiết. Nếu tác vụ bắt nguồn từ một yêu cầu người dùng trước đó, hệ thống có thể ghi riêng actor khởi tạo và workload thực thi theo mô hình audit nội bộ, nhưng không được biến thông tin do client tự gửi thành danh tính đã xác minh.

## 4. Scope, delegated permission và application permission

Scope là cách OAuth thường dùng để biểu diễn phạm vi quyền mà client yêu cầu hoặc được cấp. Nhưng tên scope không tự cho biết đó là quyền delegated hay application-only. Ý nghĩa phụ thuộc AS, resource server và client registration.

| Thuật ngữ | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| OAuth scope | Chuỗi định danh phạm vi quyền cho một resource/API. | `documents.read`, `orders.write`. |
| Delegated permission | Quyền client thực hiện thay mặt người dùng trong giới hạn được cấp. | Ứng dụng đọc tài liệu người dùng có quyền truy cập. |
| Application permission | Quyền được gán cho client/workload để tự thực hiện tác vụ. | Job nền xuất báo cáo đã được cấp phép. |
| App role/application role | Cách một số nền tảng biểu diễn quyền được gán cho ứng dụng hoặc vai trò. | `reports.export`. |
| Consent | Quyết định chấp thuận quyền client yêu cầu theo policy AS. | Người dùng chấp thuận `profile.read`; admin chấp thuận quyền tổ chức. |

Không được giả định `scope` luôn là delegated và `roles` luôn là application-only trong mọi hệ thống. Đây là quy ước phổ biến ở một số nền tảng, không phải quy tắc phổ quát của OAuth. Kiểm tra tài liệu issuer và mẫu token thực tế trong môi trường kiểm thử.

### 4.1. Delegated permission thường cần scope theo hành động

Scope delegated nên thể hiện rõ loại hành động client được yêu cầu thực hiện. Tránh scope quá rộng như `all`, `admin` hoặc `full_access` nếu không có lý do đặc biệt và kiểm soát chặt. Chia quyền đọc, cập nhật, xóa, chia sẻ và quản trị khi nghiệp vụ cần ranh giới riêng.

### 4.2. Application permission cần giới hạn theo workload

Quyền application-only thường mạnh vì không bị giới hạn bởi quyền của một người dùng cụ thể. Một job nền có thể chạy liên tục và truy cập nhiều dữ liệu. Vì vậy:

- Tạo client riêng cho từng workload hoặc ranh giới tin cậy.
- Chỉ cấp action/resource cần thiết.
- Giới hạn tenant, project, data classification và môi trường.
- Dùng workload identity, `private_key_jwt` hoặc mTLS khi phù hợp; bảo vệ client secret nếu được sử dụng.
- Đặt owner, thời hạn review và quy trình thu hồi.
- Không dùng một client quản trị toàn hệ thống cho mọi job nền.

## 5. Consent và phê duyệt quyền

Consent là quyết định cho phép client truy cập một số dữ liệu hoặc thực hiện một số hành động theo policy của AS. Cách hiển thị và ai có quyền chấp thuận phụ thuộc tổ chức, loại client, độ nhạy quyền và nền tảng định danh.

### 5.1. User consent

Với delegated access, người dùng có thể được yêu cầu chấp thuận scope mà client muốn dùng. Consent cần thể hiện:

- Tên ứng dụng/client đã đăng ký và publisher/owner đáng tin cậy nếu có.
- Dữ liệu hoặc hành động được yêu cầu.
- Lý do ứng dụng cần quyền và tính năng phụ thuộc quyền đó.
- Thời hạn hoặc cách thu hồi consent nếu AS hỗ trợ.
- Phạm vi người dùng: dữ liệu cá nhân, tài khoản hoặc tài nguyên được phép.

Không dùng câu chữ mơ hồ như “cho phép truy cập mọi thứ” khi quyền thực tế là đọc hồ sơ. Không yêu cầu scope không cần thiết chỉ để phòng trường hợp tương lai có thể dùng.

### 5.2. Admin consent

Application-only permission thường được cấp thông qua quản trị viên hoặc quy trình phê duyệt tổ chức vì quyền có thể cho phép workload truy cập dữ liệu của nhiều người dùng mà không cần họ đăng nhập. Một số nền tảng cũng yêu cầu admin consent cho delegated permission nhạy cảm.

Admin consent không phải giấy phép không giới hạn. Cần có quy trình:

1. Client owner mô tả mục đích, API, scope/role, dữ liệu và thời hạn sử dụng.
2. Security/data owner đánh giá mức độ nhạy cảm, phạm vi và rủi ro.
3. Quản trị viên có thẩm quyền phê duyệt quyền đúng phạm vi.
4. AS ghi nhận grant/consent và client chỉ nhận token theo quyền đã được cấp.
5. Tổ chức định kỳ review quyền, thu hồi quyền không còn cần và audit việc sử dụng.

### 5.3. Consent không thay thế authorization tại API

Consent cho phép client có thể xin token trong phạm vi đã chấp thuận. Nó không có nghĩa mọi request của client đều được cho phép. RS vẫn cần kiểm tra token, scope/role, principal, tenant, ownership và policy nghiệp vụ hiện hành.

## 6. Cùng một API có thể hỗ trợ cả hai mô hình

Một API báo cáo có thể được gọi bởi người dùng qua cổng web và bởi job nền. API cần nhận diện đúng loại principal để áp dụng policy khác nhau.

| Request | Principal | Quyền cần kiểm tra | Ví dụ quyết định |
| --- | --- | --- | --- |
| Người dùng xem báo cáo cá nhân | User + client | Scope delegated, quyền đọc báo cáo của user, tenant/ownership. | Chỉ trả báo cáo của người dùng hoặc nhóm họ được phép xem. |
| Quản lý xem báo cáo của nhóm | User + client | Scope, role quản lý, quan hệ với nhóm và policy dữ liệu. | Chỉ trả báo cáo nhóm được giao quản lý. |
| Job nền xuất báo cáo tổng hợp | Workload/client | Application permission, tenant/resource allowlist, thời gian và mục đích job. | Chỉ xuất các tenant đã gán cho workload. |
| Dịch vụ đồng bộ hồ sơ | Workload/client | Quyền đọc/ghi hẹp, nguồn dữ liệu được phép và quy tắc đồng bộ. | Không truy cập API quản trị khác. |

Không chỉ dựa vào endpoint hoặc client name để phân biệt. RS phải xác minh token và nhận diện principal theo issuer profile. Một client có thể có nhiều grant; nếu cùng client được phép dùng cả delegated và application-only, RS cần policy rõ ràng để tránh nhầm lẫn hoặc nâng quyền.

## 7. Quy tắc phân quyền tại Resource Server

RS nên áp dụng các bước sau cho mỗi request:

1. Xác minh access token: chữ ký/active status, `iss`, `aud`, thời hạn, token type và sender constraint nếu có.
2. Xác định principal type theo profile đã đăng ký: user-delegated hay workload/application-only.
3. Xác định client ID và resource/audience mà token dành cho.
4. Kiểm tra scope/role/permission được cấp có cho phép loại hành động không.
5. Với delegated: kiểm tra quyền người dùng trên tài nguyên, tenant, ownership, quan hệ và trạng thái.
6. Với application-only: kiểm tra workload được phép truy cập loại tài nguyên, tenant, tập dữ liệu và hành động nào.
7. Áp dụng policy hiện hành; deny khi thiếu thông tin bắt buộc hoặc không xác định được principal.
8. Ghi audit theo đúng actor: người dùng và client đối với delegated; workload/client đối với application-only.

```mermaid
flowchart TD
    A[API nhận access token] --> B[Xác minh issuer, audience, chữ ký, thời hạn, trạng thái]
    B --> C{Token hợp lệ?}
    C -- Không --> X[401: từ chối token]
    C -- Có --> D[Nhận diện principal theo token profile]
    D --> E{Delegated hay application-only?}
    E -- Delegated --> F[Kiểm tra scope và client]
    F --> G[Kiểm tra quyền user, tenant, ownership, resource policy]
    E -- Application-only --> H[Kiểm tra app permission/workload identity]
    H --> I[Kiểm tra tenant, resource allowlist, job policy]
    G --> J{Policy cho phép?}
    I --> J
    J -- Không --> Y[403 hoặc response che giấu theo policy]
    J -- Có --> K[Thực hiện hành động và audit actor]
```

### 7.1. Không biến application-only thành quyền của mọi người dùng

Nếu workload có quyền `reports.export`, người dùng cuối không tự động có quyền đó. Client không được nhận request từ người dùng rồi chuyển tiếp bằng app-only token như thể quyền của workload là quyền của người dùng. Nếu có nghiệp vụ cần service thực hiện tác vụ do người dùng khởi tạo, phải thiết kế ranh giới rõ: xác minh người dùng, kiểm tra họ được phép yêu cầu tác vụ, sau đó workload chỉ thực hiện phần công việc được giao và ghi nhận cả actor khởi tạo lẫn workload thực thi.

### 7.2. Không biến delegated thành application-only

Ngược lại, nếu API yêu cầu người dùng có quyền trên một tài nguyên, không được chấp nhận app-only token chỉ vì nó có scope hoặc role tương tự. Application-only token không mang quyền người dùng cụ thể. RS cần từ chối hoặc áp dụng một luồng nghiệp vụ riêng đã được phê duyệt cho workload.

## 8. Ví dụ: đọc tài liệu và xuất dữ liệu

Một tổ chức có `documents-api` và hai client:

- `employee-portal`: ứng dụng web để nhân viên đọc tài liệu được chia sẻ với họ.
- `nightly-archive`: workload chạy theo lịch để lưu trữ tập tài liệu đã được phê duyệt.

### 8.1. Delegated request

Người dùng An đăng nhập vào `employee-portal`. Client nhận token delegated có scope `documents.read`. Khi An yêu cầu `GET /documents/D-100`, API kiểm tra:

- Token được phát hành bởi issuer tin cậy, audience là `documents-api` và còn hiệu lực.
- Token được nhận diện là delegated cho client `employee-portal`.
- Scope có `documents.read`.
- An là thành viên tenant sở hữu tài liệu D-100 hoặc được chia sẻ tài liệu.
- Policy phân loại dữ liệu cho phép An đọc tài liệu.

Nếu token hợp lệ nhưng An không có quan hệ với D-100, API từ chối theo policy. Scope không vượt qua kiểm tra ownership.

### 8.2. Application-only request

Job `nightly-archive` dùng Client Credentials để lấy token có quyền ứng dụng `documents.archive`. Khi gọi API, RS kiểm tra:

- Token hợp lệ và audience là `documents-api`.
- Principal là workload `nightly-archive`, không phải An.
- Quyền ứng dụng cho phép archive.
- Tài liệu nằm trong tập dữ liệu đã được giao cho job.
- Tài liệu ở trạng thái được phép lưu trữ và job chạy trong cửa sổ được phê duyệt.

Job không được dùng `documents.archive` để đọc mọi tài liệu hoặc sửa hồ sơ người dùng nếu quyền đó không được gán. Một workload có thể có quyền rộng hơn một người dùng đơn lẻ, nhưng phạm vi phải được xác định, review và audit.

## 9. Gọi API phía sau và On-Behalf-Of/Token Exchange

Một backend có thể nhận request từ người dùng rồi cần gọi API thứ hai. Có hai cách thiết kế khác nhau:

- **Delegated downstream call:** backend cần giữ ngữ cảnh người dùng và chỉ gọi API tiếp theo trong quyền người dùng đã cấp. Có thể dùng token exchange theo RFC 8693 hoặc cơ chế On-Behalf-Of (OBO) riêng của AS/identity platform.
- **Application-only downstream call:** backend gọi API bằng danh tính workload của chính nó cho tác vụ mà workload được cấp quyền, không khẳng định request downstream là quyền delegated của người dùng.

OBO là tên gọi phổ biến ở một số nền tảng, không phải một grant type duy nhất được mọi AS hỗ trợ theo cùng cách. Token exchange có thể dùng `subject_token` và `actor_token` theo profile được hỗ trợ. Cần kiểm tra tài liệu AS, audience/resource đích và cách quyền được giới hạn.

### 9.1. Không chuyển tiếp access token sai audience

Access token dành cho API A không tự động dùng được ở API B. Backend không nên chuyển tiếp token cho một API khác nếu audience không dành cho API đó. Hãy xin token dành cho resource đích bằng cơ chế được AS hỗ trợ, đồng thời giữ nguyên ngữ cảnh delegated hoặc application-only theo thiết kế.

### 9.2. Phân biệt actor và subject

Trong một số token exchange, token có thể biểu diễn subject gốc và actor đang hành động. Đây là thông tin hữu ích để audit chuỗi gọi dịch vụ. RS cần hiểu semantics của claim theo profile AS, không tự diễn giải `sub`, `act`, `azp` hoặc claim tương tự nếu chưa được định nghĩa. Log nên lưu actor chain/reference phù hợp mà không lưu raw token.

## 10. Multi-tenant và quyền của ứng dụng

Trong hệ thống đa tenant, application-only permission có thể khiến workload truy cập dữ liệu của nhiều tenant. Cần tránh giả định quyền cấp ở cấp ứng dụng đồng nghĩa mọi tenant đều đã chấp thuận hoặc mọi dữ liệu đều nằm trong phạm vi công việc.

Các biện pháp:

- Xác định tenant được phép sử dụng client và API.
- Có allowlist hoặc quan hệ workload-to-tenant được quản lý riêng.
- Tách client theo khách hàng/tenant nếu ranh giới tin cậy yêu cầu.
- Gắn mỗi job với mục đích, tập dữ liệu và thời gian chạy cụ thể.
- Không tin `tenant_id` do client tự gửi; xác minh nó từ policy hoặc quan hệ đã đăng ký.
- Ghi audit theo client, tenant, resource và hành động.
- Có quy trình thu hồi quyền khi hợp đồng/ủy quyền tenant kết thúc.

Với delegated access, tenant context thường phải được kiểm tra cùng danh tính người dùng và membership hiện hành. Token claim về tenant có thể là snapshot; nếu membership thay đổi nhạy cảm, RS cần cơ chế cập nhật hoặc kiểm tra trạng thái phù hợp.

## 11. Vòng đời quyền, thu hồi và token đã phát hành

Consent hoặc application permission có thể bị thu hồi khi người dùng đổi ý, quản trị viên thay đổi policy, workload kết thúc hoặc credential bị lộ. Tuy nhiên, token đã phát hành có thể tiếp tục được chấp nhận đến `exp` nếu RS chỉ xác minh JWT cục bộ và không kiểm tra trạng thái.

Quản lý vòng đời cần xem xét:

- Thu hồi consent/grant delegated và refresh token liên quan.
- Thu hồi application permission hoặc disable client/workload.
- Rotation/revocation client credential khi bị lộ.
- Introspection, denylist hoặc trạng thái token nếu cần chặn access token nhanh.
- Access token lifetime phù hợp với mức rủi ro.
- Cache quyền và thời gian propagation đến gateway/service.
- Audit việc cấp, sử dụng, review và thu hồi quyền.

Không giả định xóa consent đồng nghĩa mọi access token đã phát hành lập tức mất hiệu lực. Hãy xác định rõ thời gian tối đa token cũ còn được chấp nhận và cơ chế RS dùng để nhận biết quyền đã bị thu hồi.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi mọi access token là token người dùng | Workload có thể bị gán nhầm quyền của user hoặc ngược lại. | Nhận diện principal type theo token profile và grant đã đăng ký. |
| Coi application-only là quyền toàn hệ thống | Một credential workload bị lộ có thể truy cập quá nhiều dữ liệu. | Least privilege, tenant/resource allowlist và tách client. |
| Coi delegated scope là quyền trên mọi tài nguyên | Bỏ qua ownership, tenant và policy nghiệp vụ. | Kiểm tra quyền người dùng trên từng resource/action. |
| Dùng app-only token thay quyền người dùng | Người dùng có thể kích hoạt quyền workload rộng hơn quyền của họ. | Kiểm tra user trước khi giao việc; ghi rõ actor và workload. |
| Dùng delegated token cho tác vụ nền vô chủ | Job phụ thuộc phiên người dùng, consent hoặc refresh token cá nhân. | Dùng workload identity/application-only khi tác vụ thực sự thuộc service. |
| Giả định `scope` luôn delegated, `roles` luôn application-only | Diễn giải sai token của một issuer khác. | Theo tài liệu AS và profile token đã cấu hình. |
| Giả định OAuth quy định admin consent | Thiết kế phụ thuộc một thuật ngữ riêng của nhà cung cấp. | Xem consent/admin approval là policy AS/tổ chức; ghi rõ quy trình triển khai. |
| Dùng một client ID/credential cho mọi workload | Khó giới hạn và thu hồi khi một dịch vụ bị xâm nhập. | Tách client theo workload và môi trường. |
| Chuyển tiếp token API A sang API B | Token sai audience có thể bị lộ hoặc bị từ chối. | Xin token đúng audience qua token exchange/OBO được hỗ trợ. |
| Không ghi nhận actor trong chuỗi service | Khó điều tra ai khởi tạo hành động và workload nào thực thi. | Audit user actor và workload actor theo ngữ cảnh tin cậy. |
| Không review application permission định kỳ | Quyền cũ tiếp tục tồn tại dù job không còn cần. | Owner, expiry/review date và quy trình revoke. |
| Tin tenant ID do client gửi | Có thể truy cập chéo tenant. | Kiểm tra quan hệ tenant ở server. |
| Giả định revoke consent vô hiệu token tức thì | RS có thể vẫn chấp nhận JWT cũ đến hết hạn. | Token lifetime ngắn, introspection/state check hoặc denylist khi cần. |

## 13. Ma trận kiểm thử delegated và application-only

Kiểm thử cần chứng minh RS không nhầm hai loại principal và không để một mô hình kế thừa quyền của mô hình kia.

| # | Token/ngữ cảnh | Request | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | Delegated token hợp lệ, scope `documents.read` | User đọc tài liệu được chia sẻ với họ | Allow nếu policy resource đạt. |
| 2 | Delegated token hợp lệ, scope `documents.read` | User đọc tài liệu tenant khác | Deny theo tenant/ownership. |
| 3 | Delegated token thiếu `documents.write` | User cập nhật tài liệu | Deny do scope không đủ. |
| 4 | Delegated token hợp lệ | User yêu cầu hành động bị policy nghiệp vụ cấm | Deny dù scope có mặt. |
| 5 | Application-only token hợp lệ, quyền `reports.export` | Workload xuất tập báo cáo được gán | Allow nếu workload policy đạt. |
| 6 | Application-only token hợp lệ | Workload truy cập tenant ngoài allowlist | Deny. |
| 7 | Application-only token | Endpoint yêu cầu người dùng là owner | Deny hoặc chuyển sang flow được thiết kế riêng; không giả định workload là user. |
| 8 | Delegated token | Endpoint chỉ cho workload chạy lịch truy cập | Deny nếu principal type không phù hợp. |
| 9 | Token sai audience | Bất kỳ request nào | Từ chối ở bước xác minh token. |
| 10 | Claim `roles` xuất hiện nhưng profile chưa cấu hình | Request yêu cầu app permission | Không tự tin claim; từ chối hoặc xử lý theo profile đã định nghĩa. |
| 11 | Tenant membership vừa bị thu hồi, token cũ còn hạn | User truy cập dữ liệu nhạy cảm | Hành vi theo freshness/revocation policy; không vượt thời gian chấp nhận đã định. |
| 12 | Workload credential bị thu hồi | Workload xin token mới | AS từ chối; RS xử lý token cũ theo cơ chế trạng thái/lifetime. |
| 13 | Backend gọi API B bằng token audience API A | Downstream request | API B từ chối; backend phải xin token đúng audience. |
| 14 | Token exchange có actor và subject | Downstream API nhận request | Audit phân biệt actor/subject theo profile được hỗ trợ. |
| 15 | Consent/application permission bị thu hồi | Token đã cấp trước đó được dùng lại | Kết quả theo cơ chế revoke/expiry đã công bố và kiểm thử. |

### 13.1. Kiểm thử quyền tối thiểu

Với mỗi client, lập danh sách API, scope/role, tenant, loại principal, owner và mục đích. Thử gọi API ngoài danh sách để chứng minh quyền không bị mở rộng. Kiểm tra cả allow và deny, cả request qua gateway lẫn đường service-to-service được phép.

## 14. Checklist thiết kế và vận hành

**Phân loại mô hình**

- [ ] Xác định request được thực hiện thay mặt người dùng hay bằng danh tính workload.
- [ ] Chọn grant phù hợp: Authorization Code/Device Flow cho người dùng; Client Credentials hoặc workload identity cho tác vụ service.
- [ ] Không dùng Client Credentials để giả lập người dùng.
- [ ] Không dùng delegated token cho job nền nếu job không thực sự cần quyền người dùng.
- [ ] Xác định claim/profile mà AS dùng để biểu diễn principal và quyền.

**Cấp quyền và consent**

- [ ] Chỉ yêu cầu scope/permission cần thiết.
- [ ] Consent hiển thị rõ client, dữ liệu, hành động và mục đích.
- [ ] Application permission được owner/security/admin có thẩm quyền review.
- [ ] Có inventory client, owner, API, permission, tenant và thời hạn review.
- [ ] Tách client/credential theo workload và môi trường.

**Resource Server**

- [ ] Xác minh chữ ký/active status, issuer, audience, thời hạn và token type.
- [ ] Phân biệt user principal với application/workload principal.
- [ ] Không giả định `scope`/`roles` có cùng semantics ở mọi issuer.
- [ ] Với delegated, kiểm tra quyền user, tenant, ownership và policy tài nguyên.
- [ ] Với application-only, kiểm tra workload, resource allowlist, tenant và action.
- [ ] Không dùng app-only permission để bỏ qua yêu cầu user ownership.
- [ ] Không tin tenant/role/identity do client tự gửi.
- [ ] Audit đúng actor và workload, không lưu raw token.

**Downstream, vòng đời và thu hồi**

- [ ] Token gửi đến API có đúng audience/resource.
- [ ] Token exchange/OBO chỉ dùng theo profile AS được hỗ trợ.
- [ ] Có quy trình revoke delegated consent/grant và application permission.
- [ ] Có rotation/revocation credential workload.
- [ ] Đánh giá access token cũ sau revoke; xác định introspection/denylist/lifetime.
- [ ] Review permission định kỳ và thu hồi quyền không còn cần.
- [ ] Kiểm thử cả delegated lẫn application-only, kể cả nhầm principal type và truy cập chéo tenant.

Delegated access cho phép client hành động trong ngữ cảnh quyền người dùng đã cấp; application-only access cho phép workload hành động bằng quyền riêng được gán cho client. Hai mô hình cần được nhận diện rõ ngay từ token profile và kiểm tra lại tại Resource Server. Hãy chọn grant theo chủ thể thực sự thực hiện công việc, cấp quyền tối thiểu, review consent/application permission, kiểm tra tenant và tài nguyên ở server, đồng thời duy trì audit và quy trình thu hồi cho cả người dùng lẫn workload.
