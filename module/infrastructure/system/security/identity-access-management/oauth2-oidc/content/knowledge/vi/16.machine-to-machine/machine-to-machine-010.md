# Quản lý quyền và vòng đời tài khoản ứng dụng

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Machine-to-machine**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong giao tiếp máy-với-máy, một ứng dụng hoặc workload cần danh tính riêng để gọi API. Danh tính này thường được biểu diễn bằng service account, application identity hoặc workload identity. Nó cho phép hệ thống xác định dịch vụ nào đang gọi, đánh giá quyền được cấp và quản lý vòng đời truy cập khi dịch vụ được tạo, thay đổi, luân chuyển credential hoặc ngừng hoạt động.

Quản lý tài khoản ứng dụng không chỉ là tạo một `client_id` và lưu một secret. Cần quản lý đồng thời danh tính của workload, client registration tại Authorization Server, quyền trên từng resource server, credential dùng để xác thực client, người chịu trách nhiệm và toàn bộ vòng đời cấp/thu hồi quyền.

Sau bài học, người học có thể:

- Phân biệt OAuth client registration với service account/workload principal.
- Thiết kế danh tính riêng cho từng dịch vụ, môi trường và workload.
- Cấp scope, role và audience theo nguyên tắc quyền tối thiểu.
- Dùng Client Credentials Grant hoặc workload identity phù hợp cho machine-to-machine.
- Quản lý owner, phê duyệt quyền, credential rotation và rà soát quyền định kỳ.
- Thu hồi quyền, vô hiệu hóa tài khoản ứng dụng và xử lý token còn hiệu lực khi dịch vụ ngừng hoạt động.

## Tài khoản ứng dụng là danh tính của workload

Service account là danh tính không đại diện cho một người dùng cụ thể. Nó đại diện cho một ứng dụng, tiến trình, job, container, máy ảo hoặc workload cần truy cập tài nguyên.

Ví dụ:

- Dịch vụ thanh toán gọi API sổ cái để ghi nhận giao dịch.
- Job định kỳ đọc dữ liệu báo cáo từ kho dữ liệu.
- Dịch vụ xử lý ảnh ghi kết quả vào object storage.
- Pipeline triển khai gọi API quản trị hạ tầng trong một khoảng thời gian ngắn.

Mỗi workload cần một principal có thể nhận diện và quản lý độc lập. Không dùng tài khoản cá nhân của nhân viên cho tác vụ tự động; không chia sẻ một service account giữa nhiều dịch vụ không liên quan.

### Phân biệt client registration và service account

Hai khái niệm thường liên quan nhưng không luôn là một:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| OAuth client registration | Cấu hình một client với Authorization Server: `client_id`, redirect/grant policy, phương thức client authentication và metadata liên quan | `billing-api-client` |
| Service account/workload principal | Danh tính được gán cho workload để áp dụng policy và ghi audit | `svc-billing-prod` |
| Credential | Bằng chứng client/workload nắm quyền sử dụng danh tính | Private key, client secret, chứng thư hoặc workload assertion |
| Access token | Artifact có thời hạn mang quyền đã được cấp đến resource server | Token có audience `ledger-api` và scope `ledger.write` |
| Resource server/API | Hệ thống kiểm tra token và quyết định cho phép thao tác | Ledger API |

Một nền tảng có thể ánh xạ một OAuth client registration với một service principal, hoặc tách chúng để một client đại diện cho nhiều workload/credential. Dù mô hình nào, hệ thống phải xác định rõ principal nào được ghi vào audit log và principal nào được dùng trong quyết định phân quyền.

`client_id` là định danh công khai của client registration, không phải secret. Biết `client_id` không chứng minh caller được quyền sử dụng danh tính đó. Authorization Server cần xác minh credential hoặc workload assertion theo phương thức đã đăng ký.

### Danh tính con người và danh tính workload

Machine-to-machine không cần giả lập một người dùng. Client Credentials Grant thường cấp token cho chính client/service principal. Không đưa username/password của nhân viên vào job hoặc lưu refresh token của một người dùng để làm credential cho service.

Nếu một dịch vụ thay mặt người dùng truy cập dữ liệu, đó là tình huống delegated access hoặc token exchange theo kiến trúc và chuẩn phù hợp. Khi đó cần giữ ngữ cảnh người dùng, client và quyền được ủy quyền tách biệt. Không biến một token service account có quyền rộng thành token đại diện cho mọi người dùng.

## Mô hình cấp quyền cho service account

Quyền của một workload thường được quyết định bởi nhiều lớp:

1. **Client policy**: client được phép dùng grant nào, phương thức xác thực nào và có được yêu cầu loại scope nào.
2. **Authorization grant**: Authorization Server cấp quyền nào cho client sau khi áp dụng policy và phê duyệt cần thiết.
3. **Token restriction**: access token giới hạn audience, scope, thời hạn và các thuộc tính bảo mật khác.
4. **Resource policy**: API kiểm tra token và áp dụng role, tenant, resource ownership hoặc quy tắc nghiệp vụ trước khi thực hiện hành động.

Scope là một phần của hợp đồng quyền, nhưng không nhất thiết là toàn bộ mô hình phân quyền. API có thể kết hợp scope với role hoặc policy chi tiết theo tài nguyên.

### Scope, role và audience

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Scope | Client được phép thực hiện nhóm hành động/API nào? | `invoice.read`, `invoice.create` |
| Role | Principal có vai trò nào trong miền nghiệp vụ? | `billing-operator`, `report-reader` |
| Audience (`aud`) | Token được phát hành để resource server nào chấp nhận? | `https://ledger-api.example` |
| Resource-level policy | Principal được thao tác trên tài nguyên cụ thể nào? | Chỉ đọc ledger của tenant `north-region` |

Không cấp `admin`, `*` hoặc scope tổng quát cho tiện triển khai nếu workload chỉ cần một vài hành động. Token dành cho API A không nên có audience của API B. Resource server phải tự xác minh audience của mình, không chỉ kiểm tra chữ ký token.

### Ví dụ ma trận quyền

| Workload | Resource | Quyền cần thiết | Không nên cấp |
|---|---|---|---|
| `svc-report-prod` | Reporting API | `report.read` | `report.write`, `user.admin` |
| `svc-billing-prod` | Ledger API | `ledger.read`, `ledger.write` | `ledger.admin`, `identity.manage` |
| `svc-image-worker` | Object Storage | Ghi vào bucket đầu ra được chỉ định | Đọc mọi bucket, quản trị storage |
| `svc-deploy-job` | Deployment API | Quyền triển khai một project trong cửa sổ công việc | Quyền quản trị toàn bộ tổ chức |

Ma trận cần gắn với owner, môi trường, mục đích và thời hạn phê duyệt. Scope chỉ là một phần; resource server vẫn cần kiểm tra tenant, project, object và điều kiện nghiệp vụ.

## Cấp token cho machine-to-machine

### Client Credentials Grant

OAuth 2.0 Client Credentials Grant phù hợp khi workload truy cập tài nguyên bằng quyền của chính nó, không có End-User tham gia trong grant. Client xác thực tại Token Endpoint bằng phương thức được đăng ký, sau đó yêu cầu access token với scope cần thiết.

Ví dụ token request:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=ledger.read%20ledger.write&resource=https%3A%2F%2Fledger-api.example
```

Tham số `resource` ở ví dụ là phần mở rộng theo RFC 8707 nếu Authorization Server hỗ trợ; cách chọn audience/resource cụ thể phụ thuộc cấu hình và profile. Không phải mọi server đều chấp nhận tham số này. Dù dùng cơ chế nào, token phải được giới hạn cho resource server dự kiến.

Ví dụ response minh họa:

```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "ledger.read ledger.write"
}
```

Trong Client Credentials Grant, thông thường không có refresh token theo OAuth 2.0. Khi access token hết hạn, client xác thực lại bằng credential/workload identity và yêu cầu token mới. Việc này giúp Authorization Server áp dụng lại policy hiện tại mỗi lần cấp token.

### Workload identity và federation

Trong hạ tầng cloud hoặc hệ thống điều phối workload, có thể dùng workload identity federation thay cho secret tĩnh. Workload lấy một identity assertion ngắn hạn từ môi trường tin cậy (ví dụ nền tảng chạy workload), sau đó trao đổi assertion với Authorization Server để lấy access token theo policy.

Federation giúp tránh lưu một client secret dài hạn trong image hoặc cấu hình. Tuy nhiên, assertion nguồn phải được xác minh chặt chẽ: issuer, subject, audience, thời hạn, chữ ký và điều kiện môi trường/workload. Chỉ chấp nhận workload identity từ issuer và namespace/project/service account đã được cho phép.

Không tin một claim như tên service hoặc namespace chỉ vì nó xuất hiện trong JWT. Phải xác minh chữ ký bằng khóa tin cậy và áp dụng điều kiện ràng buộc chính xác với workload được đăng ký.

### Không dùng ID Token làm access token

ID Token xác nhận kết quả xác thực End-User cho RP trong OIDC. Machine-to-machine Client Credentials Grant không cần đăng nhập End-User nên thường không phát hành ID Token. API nhận access token và kiểm tra token theo audience, issuer, scope, thời hạn và policy của API.

Không gửi ID Token đến API để thay access token. Không giả định mọi access token là JWT có thể tự giải mã; opaque token cần được xác minh qua introspection hoặc cơ chế mà Authorization Server/resource server đã thống nhất.

## Vòng đời tài khoản ứng dụng

Service account cần được quản lý từ lúc đề xuất đến khi xóa. Mỗi giai đoạn cần có người chịu trách nhiệm, bằng chứng phê duyệt và hành động kỹ thuật tương ứng.

```mermaid
flowchart TD
    A[Đề xuất workload identity] --> B[Xác định owner, mục đích, môi trường]
    B --> C[Phê duyệt scope, audience và thời hạn]
    C --> D[Tạo principal và client registration]
    D --> E[Cấp credential hoặc federation trust]
    E --> F[Phát token và truy cập API]
    F --> G[Rà soát quyền, credential và hoạt động]
    G --> H{Còn nhu cầu?}
    H -->|Có| I[Điều chỉnh quyền/rotation theo policy]
    I --> F
    H -->|Không| J[Thu hồi grant và credential]
    J --> K[Vô hiệu hóa principal/client]
    K --> L[Xác minh token cũ không còn được chấp nhận]
    L --> M[Lưu audit và đóng hồ sơ]
```

### 1. Đề xuất và xác định owner

Mỗi service account phải có owner là cá nhân hoặc nhóm chịu trách nhiệm, một mục đích nghiệp vụ cụ thể, workload sử dụng, môi trường và hệ thống tài nguyên cần truy cập. Không tạo tài khoản vô chủ hoặc tài khoản dùng chung kiểu `shared-service`.

Thông tin tối thiểu nên được quản lý trong hệ thống inventory:

- Principal/client ID và tên workload dễ nhận diện.
- Owner chính và nhóm hỗ trợ.
- Mục đích, hệ thống nguồn và resource server đích.
- Environment/project/tenant được phép chạy.
- Scope, role, audience và policy được phê duyệt.
- Phương thức xác thực, vị trí lưu credential hoặc trust federation.
- Ngày tạo, ngày rà soát tiếp theo và ngày hết hạn nếu có.
- Trạng thái hoạt động, ngoại lệ và lịch sử thay đổi.

### 2. Phê duyệt và cấp quyền

Owner mô tả các API và hành động workload thực sự cần. Resource owner hoặc người có thẩm quyền phê duyệt quyền. Quyền phải giới hạn theo scope, audience, môi trường và tài nguyên.

Tách người đề xuất, người phê duyệt và người triển khai nếu mức rủi ro yêu cầu. Quyền quản trị Authorization Server hoặc resource policy không nên tự động được cấp cho owner của workload.

### 3. Provisioning principal và client

Tạo service principal/client registration riêng cho workload. Gắn policy về grant type, phương thức client authentication, scope được phép yêu cầu, audience/resource, thời hạn token và giới hạn tốc độ.

Nếu cùng một dịch vụ chạy ở development, staging và production, nên dùng identity riêng cho từng môi trường. Điều này ngăn credential hoặc token của môi trường thử nghiệm được dùng để truy cập production.

### 4. Cấp và lưu credential

Credential có thể là client secret, private key, chứng thư mTLS hoặc workload federation. Chọn theo khả năng bảo vệ của runtime và yêu cầu vận hành.

- Ưu tiên credential ngắn hạn/federation hoặc phương thức bất đối xứng khi nền tảng hỗ trợ.
- Không nhúng secret vào source code, image, repository, file cấu hình công khai hoặc log.
- Giới hạn quyền đọc/sử dụng secret; workload chỉ được truy cập credential của chính nó.
- Gắn credential với client/principal cụ thể; không chia sẻ một secret cho nhiều service.
- Đặt ngày hết hạn và quy trình rotation/revocation ngay khi provision.

### 5. Vận hành và giám sát

Theo dõi việc cấp token, resource access, thay đổi scope/role, đăng nhập client, lỗi xác thực và hoạt động bất thường. Log nên chứa principal, client ID, audience, scope đã cấp, resource/action, thời điểm và correlation ID.

Không log access token, client secret, private key hoặc toàn bộ assertion. Với token JWT, chỉ ghi các claim không nhạy cảm cần thiết theo chính sách; với opaque token, log mã tham chiếu thay vì giá trị token.

### 6. Rà soát định kỳ và khi có thay đổi

Owner xác nhận workload còn tồn tại, còn mục đích, còn quyền cần thiết và credential còn an toàn. Rà soát khi thay đổi team, owner, kiến trúc, API, tenant, môi trường hoặc mức độ nhạy cảm của dữ liệu.

Loại bỏ scope không còn dùng, giảm audience, giới hạn resource và thu hồi credential cũ. Không giữ quyền rộng chỉ vì chưa rõ dịch vụ còn phụ thuộc hay không; điều tra traffic/audit trước khi thay đổi để tránh gián đoạn, nhưng phải đặt thời hạn kết thúc cho ngoại lệ.

### 7. Deprovisioning

Khi workload ngừng hoạt động, owner rời tổ chức hoặc hệ thống bị thay thế:

1. Xác nhận workload không còn nhu cầu và lên kế hoạch dừng phụ thuộc.
2. Thu hồi authorization grant/consent hoặc quyền được cấp cho client theo khả năng của Authorization Server.
3. Vô hiệu hóa hoặc xóa credential; thu hồi chứng thư/private key hoặc trust federation.
4. Disable client registration và service principal để không thể xin token mới.
5. Gỡ role/scope/policy tại resource server và các hệ thống phụ trợ.
6. Xử lý token đã cấp nhưng chưa hết hạn: chờ hết hạn ngắn, introspection, denylist, event propagation hoặc cơ chế thu hồi theo kiến trúc.
7. Xác minh request mới bằng token cũ bị từ chối ở các resource server liên quan.
8. Lưu audit, thời điểm deprovision và người phê duyệt.

Chỉ xóa bản ghi khỏi inventory mà không vô hiệu hóa credential/grant là chưa hoàn tất deprovisioning.

## Credential rotation và xử lý lộ lọt

Credential có vòng đời độc lập với service account. Xoay vòng credential không nhất thiết phải đổi principal hoặc cấp lại mọi quyền, nhưng phải đảm bảo credential cũ bị loại bỏ sau giai đoạn chuyển tiếp.

### Rotation có kế hoạch

Quy trình rotation an toàn thường gồm:

1. Tạo secret/key/certificate mới và đăng ký public key/certificate nếu phương thức cần.
2. Cấu hình workload sử dụng credential mới.
3. Xác minh workload có thể xác thực và lấy token mới bằng credential mới.
4. Theo dõi lỗi xác thực trong thời gian chuyển tiếp.
5. Vô hiệu hóa credential cũ và kiểm tra không còn request sử dụng nó.
6. Cập nhật inventory, owner, thời hạn và audit.

Không để hai credential cùng có hiệu lực vô thời hạn. Thời gian overlap cần ngắn, có mục đích và được theo dõi.

### Khi credential bị lộ

Nếu secret/private key/chứng thư bị lộ hoặc có dấu hiệu bị sao chép:

- Disable hoặc revoke credential bị ảnh hưởng ngay theo quy trình sự cố.
- Thu hồi grant hoặc disable client nếu không thể tin cậy credential còn lại.
- Kiểm tra log cấp token và truy cập resource để xác định phạm vi.
- Vô hiệu hóa token đang hoạt động bằng introspection/denylist/event hoặc giảm thời hạn token theo khả năng hệ thống.
- Tạo credential mới sau khi xác định nguyên nhân và khắc phục nơi lưu trữ.
- Kiểm tra các workload khác có dùng chung credential; nếu có, xử lý như phạm vi ảnh hưởng rộng hơn.
- Ghi lại sự cố và cải thiện kiểm soát provisioning, secret access và monitoring.

Nếu nhiều service dùng chung một client secret, một sự cố ở một service có thể buộc xoay vòng tất cả. Đây là lý do cần danh tính và credential riêng cho từng workload.

## Token lifetime, thu hồi và quyền còn hiệu lực

Access token thường có thời hạn ngắn. Khi token hết hạn, workload yêu cầu token mới bằng cách xác thực client/workload lại. Trong Client Credentials Grant, không nên dựa vào refresh token để kéo dài quyền vô hạn.

Thu hồi client credential ngăn client dùng credential đó cho yêu cầu token mới, nhưng không phải lúc nào cũng làm access token đã phát hành mất hiệu lực ngay. Kết quả phụ thuộc cách resource server xác minh token:

| Cách resource server xác minh | Hệ quả khi client bị disable/revoke |
|---|---|
| JWT tự xác minh chữ ký và claim offline | Token đã phát hành có thể được chấp nhận đến `exp` nếu API không có denylist hoặc kiểm tra trạng thái bổ sung. |
| Opaque token qua introspection | Authorization Server có thể trả `active=false` sau khi token/grant bị thu hồi; hiệu lực phụ thuộc cache và tần suất introspection. |
| JWT kết hợp denylist/event | API có thể từ chối token cụ thể hoặc principal đã bị disable sớm hơn `exp`, nếu trạng thái được truyền kịp thời. |

Vì vậy, deprovisioning cần kết hợp disable principal, revoke credential/grant, gỡ quyền ở API và kiểm tra token cũ. Đối với hệ thống rủi ro cao, cần thiết kế thời hạn token, cache TTL và cơ chế phát tán sự kiện thu hồi phù hợp.

## Kiểm soát bảo mật cho service account

| Rủi ro | Kiểm soát |
|---|---|
| Dùng chung tài khoản giữa nhiều dịch vụ | Tạo principal riêng cho mỗi workload và môi trường. |
| Quyền quá rộng | Scope/role tối thiểu, audience riêng, resource-level policy và review định kỳ. |
| Secret bị lộ trong source hoặc image | Secret manager, federation, scanning, rotation và thu hồi nhanh. |
| Workload giả mạo | Xác minh client credential hoặc workload assertion, ràng buộc issuer/subject/audience. |
| Token bị dùng tại API khác | Kiểm tra `aud`, issuer, thời hạn, scope và sender constraint nếu có. |
| Token còn hiệu lực sau khi service nghỉ | Token ngắn hạn, introspection/denylist/event và xác minh sau deprovisioning. |
| Tài khoản không có owner | Bắt buộc owner, mục đích, ngày review và quy trình xử lý owner rời tổ chức. |
| Quyền cũ tồn tại sau thay đổi kiến trúc | Re-certification, thu hồi scope/role và xóa trust không còn dùng. |
| Audit không xác định được caller | Ghi principal/client ID riêng, resource/action, audience và correlation ID. |

## Ví dụ tổng hợp

Một hệ thống thương mại điện tử có ba workload: dịch vụ hóa đơn, job báo cáo và worker gửi thông báo. Chúng cùng gọi Authorization Server để lấy access token nhưng có quyền khác nhau.

1. Nhóm tạo ba service principal riêng: `svc-invoice-prod`, `svc-report-prod` và `svc-notification-prod`; mỗi principal có owner và mục đích.
2. Mỗi workload có client registration/credential riêng. Môi trường staging dùng principal khác production.
3. Owner của invoice service chỉ được phê duyệt `invoice.read`, `invoice.create` cho audience Invoice API. Reporting chỉ có `report.read`; notification chỉ có `notification.send`.
4. Workload xác thực bằng `private_key_jwt` hoặc federation theo khả năng nền tảng rồi dùng Client Credentials Grant để lấy access token ngắn hạn.
5. API xác minh chữ ký hoặc introspection, issuer, audience, expiry và scope; sau đó áp dụng policy theo tenant/resource.
6. Hệ thống ghi audit theo principal riêng để biết service nào đã đọc hóa đơn, tạo báo cáo hoặc gửi thông báo.
7. Khi notification worker được thay thế, owner thu hồi credential và grant, disable principal, gỡ scope tại API và xác minh token cũ không còn được chấp nhận sau cơ chế hết hạn/thu hồi.

Nếu cả ba workload dùng chung một service account, audit sẽ khó xác định nguồn hành động, quyền của một service có thể bị lạm dụng bởi service khác và việc thu hồi có thể làm gián đoạn toàn hệ thống. Tách principal giúp giới hạn sự cố và quản lý vòng đời rõ ràng.

## Nguyên tắc ghi nhớ

- Service account/workload identity đại diện cho workload, không phải một người dùng. Không dùng tài khoản nhân viên hoặc refresh token người dùng cho tác vụ nền.
- OAuth client registration, service principal, credential và access token là các thành phần khác nhau; cần ánh xạ và audit rõ ràng.
- Client Credentials Grant phù hợp khi client truy cập bằng quyền của chính nó; xác thực client không đồng nghĩa xác thực End-User.
- Cấp scope, role, audience và resource policy theo quyền tối thiểu; không dùng wildcard hoặc quyền quản trị nếu không cần.
- Tạo principal/credential riêng cho từng workload và môi trường; mỗi tài khoản phải có owner, mục đích và lịch review.
- Ưu tiên credential ngắn hạn hoặc workload federation khi phù hợp; bảo vệ secret/private key/certificate và xoay vòng có kiểm soát.
- Deprovisioning phải revoke credential/grant, disable principal, gỡ quyền API và xử lý token đã cấp; xóa inventory đơn thuần là chưa đủ.
- Thu hồi credential không bảo đảm JWT access token đã phát hành mất hiệu lực ngay. Thiết kế token lifetime, introspection, denylist/cache và event propagation theo rủi ro.
