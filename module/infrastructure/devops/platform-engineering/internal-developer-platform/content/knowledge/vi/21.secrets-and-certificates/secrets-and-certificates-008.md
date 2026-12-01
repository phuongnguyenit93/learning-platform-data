# Thu hồi thông tin xác thực khi dịch vụ hoặc môi trường bị xóa

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Mỗi service hoặc environment có thể sử dụng nhiều loại thông tin xác thực: secret, API key, database credential, OAuth client, workload identity, cloud role, access token, certificate và private key. Khi một service hoặc environment bị xóa, các thông tin xác thực liên quan cần được thu hồi theo đúng phạm vi để tránh principal cũ tiếp tục truy cập tài nguyên.

Xóa workload hoặc namespace không tự động thu hồi mọi credential đã cấp. Một token có thể còn hiệu lực sau khi pod dừng; một certificate có thể tiếp tục được trust; một API key có thể nằm trong CI variable, secret store hoặc bản sao cấu hình; một cloud role có thể vẫn được gán cho workload identity. Vì vậy, decommissioning cần là một workflow riêng có inventory, thứ tự thực hiện, xác minh kết quả và audit.

## 1. Vì sao phải thu hồi credential khi xóa service hoặc environment?

Credential là bằng chứng cho phép một principal xác thực hoặc truy cập tài nguyên. Nếu service không còn hoạt động nhưng credential vẫn tồn tại, tổ chức có thể gặp các rủi ro:

- **Truy cập tồn dư:** token, key hoặc certificate cũ vẫn được chấp nhận bởi hệ thống đích.
- **Credential bị tái sử dụng:** thông tin xác thực của environment đã xóa bị dùng bởi workload khác hoặc người không còn được cấp quyền.
- **Identity mồ côi:** service account, OAuth client hoặc cloud role không còn owner nhưng vẫn có permission.
- **Secret bị sao chép:** giá trị cũ còn trong CI/CD, Kubernetes Secret, file cấu hình, cache hoặc workspace.
- **Trust không còn cần thiết:** certificate hoặc identity provider binding vẫn được tin cậy dù workload đã bị loại bỏ.
- **Khó kiểm toán:** không thể chứng minh credential nào đã bị thu hồi và phạm vi nào còn hiệu lực.

Thu hồi credential là một phần của vòng đời tài nguyên, tương tự thu hồi network rule, storage và compute. IDP cần liên kết credential với service, environment, owner và consumer để khi xóa tài nguyên có thể xác định chính xác những quyền cần dừng.

### Phân biệt xóa resource và thu hồi access

| Hành động | Điều được xử lý | Điều chưa chắc đã được xử lý |
|---|---|---|
| Xóa pod/container | Dừng một workload instance | Token, service account, secret, certificate hoặc role binding có thể vẫn tồn tại |
| Xóa namespace | Xóa resource namespaced theo cơ chế Kubernetes | Cloud IAM role, external secret, OAuth client hoặc credential ở hệ thống ngoài cluster |
| Xóa environment | Thu hồi tài nguyên thuộc environment theo inventory | Identity hoặc secret dùng chung với environment khác |
| Xóa service trong catalog | Gỡ metadata hoặc đánh dấu service retired | Workload, provider resource và credential thực tế |
| Xóa secret object | Loại bỏ một bản ghi secret trong một store | Bản sao, phiên bản cũ, token đã phát hành hoặc credential đã được consumer sao chép |
| Thu hồi credential | Làm credential không còn được chấp nhận theo cơ chế của hệ thống đích | Một số token/certificate có thể cần chờ hết hạn hoặc thêm bước chặn trust |

Không nên xem một thao tác xóa đơn lẻ là bằng chứng decommission hoàn tất. Workflow cần xác minh từng lớp liên quan.

## 2. Xác định phạm vi: xóa environment hay xóa toàn bộ service

Trước khi thu hồi, IDP phải biết chính xác đối tượng nào đang bị decommission. Một service có thể có development, test, staging và production; một số credential chỉ dùng cho một environment, trong khi một số identity hoặc integration có thể dùng chung.

### Xóa một environment

Khi xóa `orders-api/staging`, cần thu hồi credential được cấp riêng cho staging, ví dụ:

- Workload identity hoặc service account staging.
- Database user và credential của database staging.
- API key hoặc OAuth client chỉ dành cho staging.
- Certificate dùng cho endpoint hoặc mTLS của staging.
- Cloud role binding, secret reference và CI variable của staging.
- Token lease và dynamic credential được cấp cho workload staging.

Credential của `orders-api/production` hoặc `orders-api/development` phải được giữ nếu vẫn còn được sử dụng. Không nên xóa một secret hoặc identity chỉ dựa trên tên gần giống; cần kiểm tra owner, resource reference và consumer inventory.

### Xóa toàn bộ service

Khi `orders-api` được retire, phạm vi rộng hơn:

- Thu hồi identity và credential của mọi environment thuộc service.
- Gỡ quyền truy cập từ service tới database, queue, object storage và API khác.
- Thu hồi OAuth client, API key, certificate và token issuer binding riêng của service.
- Gỡ CI/CD credential, deployment identity và secret reference.
- Xử lý dependency do service sở hữu hoặc tạo ra.
- Lưu metadata cần thiết cho audit, billing, incident investigation và retention.

Một service có thể sở hữu shared resource được consumer khác dùng. Khi đó, resource không thể bị xóa hoặc credential không thể bị revoke chỉ vì một consumer rời đi. Cần phân biệt owner của resource với consumer của resource.

### Bảng quyết định phạm vi

| Thành phần | Xóa một environment | Xóa toàn bộ service |
|---|---|---|
| Environment-specific workload identity | Thu hồi | Thu hồi |
| Service identity dùng riêng một service | Giữ nếu environment khác còn dùng; thu hồi binding theo env | Thu hồi sau khi mọi consumer dừng |
| Database user riêng của environment | Thu hồi | Thu hồi |
| Database user dùng chung nhiều service | Chỉ thu hồi quyền của consumer nếu tách được | Chỉ thu hồi khi không còn consumer hợp lệ |
| Certificate riêng cho endpoint environment | Thu hồi | Thu hồi |
| Certificate dùng chung cho nhiều service | Giữ và đánh giá rotation/consumer | Không thu hồi nếu service khác còn phụ thuộc |
| CI credential của environment | Xóa hoặc revoke | Xóa hoặc revoke mọi scope thuộc service |
| Secret store chung | Xóa version/reference thuộc scope; giữ store | Giữ store, xóa hoặc revoke secret thuộc service |

## 3. Inventory credential và quan hệ phụ thuộc

Không thể thu hồi đầy đủ nếu không biết credential nằm ở đâu và ai đang dùng. Khi cấp phát, IDP nên đăng ký credential metadata vào một inventory có thể truy vấn. Metadata cần chỉ ra owner, service, environment, loại credential, hệ thống cấp phát, consumer và trạng thái vòng đời.

### Những loại credential cần kiểm tra

| Loại | Ví dụ | Cơ chế thu hồi thường gặp |
|---|---|---|
| Static secret | Password, API key, webhook secret | Revoke/delete tại hệ thống phát hành; rotate nếu dùng chung |
| Database credential | User/password, certificate auth | Disable/drop user hoặc revoke credential và role grants |
| OAuth credential | Client secret, refresh token | Disable client, revoke secret/token/session |
| Access token | Opaque token, JWT | Token revocation/introspection, denylist hoặc chờ expiry theo thiết kế |
| Cloud credential | Access key, service principal, IAM role binding | Disable/delete key, remove trust/role assignment, revoke session nếu hỗ trợ |
| Workload identity | Kubernetes service account, federated identity | Dừng workload, remove binding/trust và thu hồi identity theo scope |
| Certificate | TLS/mTLS leaf certificate | Revoke certificate, remove trust/identity mapping và xóa private key |
| SSH key | Deploy key, authorized key | Remove public key khỏi target và revoke key binding |
| Dynamic secret lease | Credential cấp theo lease TTL | Revoke lease tại secret broker hoặc để hết hạn theo policy |
| Signing/encryption key reference | KMS key grant hoặc key alias | Revoke grant/disable key theo quy trình data-retention riêng |

Không phải mọi key đều có thể xóa ngay. Key dùng để giải mã dữ liệu đã lưu có thể cần được giữ trong thời gian retention; key dùng để cấp quyền truy cập workload có thể cần revoke ngay. Phải phân biệt credential xác thực với key bảo vệ dữ liệu lưu trữ.

### Metadata inventory tối thiểu

Một record credential có thể lưu:

- Credential ID nội bộ, loại và provider.
- Service ID, environment ID và owner team.
- Principal/consumer được phép sử dụng.
- Secret store path hoặc provider resource reference, không lưu secret value.
- Issued-at, expiry, last-used và rotation metadata nếu có.
- Scope/permission và dependency liên quan.
- Cơ chế revoke và trạng thái revoke gần nhất.
- Request/decommission ID và audit reference.

Không lưu giá trị secret, private key hoặc token trong inventory. Dùng ID, path, fingerprint hoặc version reference phù hợp để truy xuất hệ thống quản lý credential. Fingerprint cũng cần được đánh giá để tránh trở thành dữ liệu nhạy cảm có thể bị lạm dụng.

### Tìm credential ngoài inventory

Inventory có thể không đầy đủ do cấu hình cũ, credential được tạo thủ công hoặc ứng dụng tự sao chép secret. Trước khi xác nhận decommission, có thể đối chiếu thêm:

- Service catalog và resource graph.
- Secret manager và dynamic lease registry.
- Cloud IAM, Kubernetes RBAC và service account.
- CI/CD variable, deploy key và runner configuration.
- Certificate authority inventory, OCSP/CRL và certificate expiry.
- Database users, broker ACL, API gateway client và OAuth client registry.
- Network flow, audit log và last-used metadata.

Nếu không xác định được owner hoặc consumer, không nên tự động xóa credential có thể đang dùng chung. Đánh dấu `UNKNOWN_OWNER` hoặc `DEPENDENCY_UNRESOLVED`, giao owner xử lý và áp dụng quy trình escalation.

## 4. Quy trình decommission credential có kiểm soát

Một workflow decommission thông thường cần thực hiện theo thứ tự để ngăn cấp mới, dừng consumer, thu hồi quyền và xác minh trạng thái cuối.

```mermaid
flowchart TD
    START["Decommission request"] --> SCOPE["Resolve service / environment scope"]
    SCOPE --> INVENTORY["Build credential and consumer inventory"]
    INVENTORY --> REVIEW["Check shared dependencies and retention"]
    REVIEW --> FREEZE["Freeze new deploys and credential issuance"]
    FREEZE --> DRAIN["Drain traffic and stop workloads"]
    DRAIN --> DISABLE["Disable identities and trust bindings"]
    DISABLE --> REVOKE["Revoke tokens, keys, leases and certificates"]
    REVOKE --> CLEAN["Remove active copies and references"]
    CLEAN --> VERIFY["Verify access is no longer accepted"]
    VERIFY --> DONE["Mark decommissioned + audit"]
    VERIFY --> PARTIAL["Partial failure / manual remediation"]
```

### Bước 1: xác minh request và scope

Kiểm tra principal có quyền xóa service hoặc environment hay không. Request cần nêu lý do, resource ID, môi trường, thời điểm và approval nếu policy yêu cầu. Xác minh rằng thao tác không nhắm nhầm resource hoặc service đang được consumer khác sử dụng.

### Bước 2: tạo inventory và dependency snapshot

Thu thập credential, identity, certificate, lease, role binding và secret reference trong phạm vi. Ghi consumer, owner, expiry và trạng thái hiện tại. Snapshot phục vụ kiểm tra trước/sau, nhưng tuyệt đối không chụp hoặc lưu secret value vào audit artifact.

### Bước 3: freeze việc cấp mới

Ngăn workflow tạo thêm deployment, secret, token hoặc certificate cho scope sắp xóa. Đánh dấu resource ở trạng thái `DECOMMISSIONING` để request mới bị từ chối hoặc chuyển hướng. Nếu cần duy trì workload trong thời gian drain, có thể cho phép các thao tác cần thiết theo một cửa sổ có giới hạn.

### Bước 4: drain và dừng workload

Gỡ traffic theo quy trình, chờ request đang xử lý hoàn tất, dừng consumer và job liên quan. Sau đó dừng workload để credential không tiếp tục được sử dụng. Với sự cố lộ credential, không chờ drain thông thường nếu điều đó kéo dài nguy cơ; ưu tiên revoke hoặc disable ngay theo incident runbook.

### Bước 5: disable identity và trust

Disable service principal, workload identity binding, OAuth client hoặc service account theo phạm vi. Gỡ IAM role assignment, federation trust, Kubernetes RoleBinding/ClusterRoleBinding và ACL tương ứng. Việc disable giúp chặn cấp mới hoặc xác thực mới trong khi các token đã phát hành có thể vẫn còn hiệu lực.

### Bước 6: revoke credential

Revoke token, refresh token, API key, database user, dynamic secret lease, certificate và SSH key theo cơ chế của issuer. Với credential dùng chung, chỉ thu hồi phần binding riêng nếu có thể; nếu cần rotate secret chung, phải phối hợp tất cả consumer còn hoạt động.

### Bước 7: xóa active copies và references

Xóa hoặc vô hiệu hóa các bản sao đang hoạt động trong secret store, CI/CD, Kubernetes, config store và hệ thống tích hợp. Dọn secret reference, environment variable, deploy key và cache theo quy trình. Bản sao trong backup hoặc audit archive cần tuân theo retention policy; không tự ý phá hủy bằng chứng hoặc dữ liệu cần giữ hợp lệ.

### Bước 8: xác minh và đóng workflow

Kiểm tra credential không còn được chấp nhận, identity không thể mint credential mới, role binding đã bị gỡ, lease đã revoke/expired và certificate không còn được trust theo cơ chế áp dụng. Chỉ đánh dấu `DECOMMISSIONED` khi các kiểm tra bắt buộc đạt hoặc có exception được phê duyệt rõ ràng.

## 5. Thu hồi token và workload identity

Token có thể tiếp tục hợp lệ sau khi pod hoặc service đã dừng. Cách thu hồi phụ thuộc token opaque hay self-contained và hệ thống xác thực có hỗ trợ revocation/introspection hay không.

### Opaque token và refresh token

Opaque token thường được resource server kiểm tra qua introspection hoặc kho trạng thái tập trung. Có thể revoke token/session tại authorization server, nhưng cần xác minh cache ở resource server được cập nhật trong bao lâu.

Refresh token cần được revoke để ngăn client lấy access token mới. Nếu OAuth client không còn được dùng, disable client hoặc revoke toàn bộ credential của client theo scope. Kiểm tra cả refresh token rotation family và session liên quan nếu provider hỗ trợ.

### JWT access token

JWT thường được xác minh offline bằng chữ ký và claim, vì vậy việc xóa một record ở authorization server không tự động làm mọi resource server từ chối token đã phát hành. Các lựa chọn gồm:

- Dùng access token TTL ngắn để giới hạn cửa sổ hiệu lực.
- Resource server kiểm tra token introspection hoặc trạng thái revocation khi cần.
- Dùng denylist theo `jti` hoặc session identifier trong các trường hợp phù hợp.
- Thu hồi refresh token và disable client để ngăn cấp token mới.
- Disable trust hoặc permission tại hệ thống đích để token không còn đủ quyền.

Không nên rotate signing key toàn cục chỉ để thu hồi token của một service nếu việc đó làm gián đoạn mọi client khác. Nếu buộc phải rotate key do compromise, cần incident plan và phối hợp toàn bộ consumer.

### Workload identity federation

Với workload identity, credential có thể được cấp động dựa trên claims từ cluster hoặc pipeline. Khi xóa environment:

1. Dừng workload và pipeline trong scope.
2. Xóa trust condition hoặc binding cho namespace, service account, repository hoặc environment đó.
3. Gỡ role assignment tại cloud/provider.
4. Revoke session/token nếu provider hỗ trợ.
5. Chờ token ngắn hạn còn tồn tại hết TTL theo policy hoặc dùng cơ chế chặn bổ sung.
6. Kiểm tra principal không thể lấy credential mới và token cũ không còn quyền truy cập.

Xóa Kubernetes ServiceAccount không tự động thu hồi mọi token bên ngoài đã được cấp dựa trên identity đó. Cần kiểm tra federation provider và IAM role ở hệ thống đích.

## 6. Thu hồi API key, password và dynamic secrets

### Static API key và password

Với API key hoặc password riêng của service, nên revoke tại hệ thống phát hành trước hoặc đồng thời với việc xóa bản sao trong secret store. Xóa secret value khỏi Vault hoặc Kubernetes không làm key cũ mất hiệu lực ở API gateway hoặc database.

Nếu provider không hỗ trợ revoke trực tiếp, có thể disable client/user, thay key bằng giá trị khác rồi xóa quyền cũ. Cần xác minh credential cũ bị từ chối qua một phép thử xác thực an toàn, không ghi giá trị credential vào log.

### Database credential

Database user có thể có quyền riêng hoặc được dùng chung bởi nhiều service. Khi decommission:

- Kiểm tra user, role grant, connection pool và job còn hoạt động.
- Dừng workload consumer và revoke session/connection nếu cần.
- Disable login hoặc drop user sau khi xác minh không còn owner khác.
- Thu hồi role membership, replication permission và access tới schema/database.
- Xóa password/certificate reference khỏi secret manager và runtime config.
- Kiểm tra audit log để xác nhận credential cũ không còn tạo session mới.

Nếu user được dùng chung, nên tạo credential riêng cho từng service trong lần cải tiến tiếp theo. Không xóa user dùng chung khi consumer khác vẫn phụ thuộc.

### Dynamic secret lease

Dynamic secret thường có lease ID và TTL. Decommission workflow nên revoke lease cụ thể thay vì chỉ xóa secret reference. Secret broker có thể tạo database user hoặc cloud credential ở hệ thống đích; revoke lease cần gọi backend để vô hiệu hóa credential thực tế.

Nếu lease đã hết hạn, vẫn nên xác minh backend đã xóa hoặc disable credential. Một số backend có thể thất bại khi cleanup; trạng thái lease `expired` không luôn chứng minh tài khoản đích đã biến mất.

### Secret có nhiều phiên bản

Secret manager có thể lưu nhiều version. Khi xóa environment, cần xác định version nào đang active, version nào còn được workload khác dùng và version nào cần giữ theo retention. Disable hoặc revoke phiên bản ở issuer trước khi dọn metadata. Không xóa toàn bộ secret path nếu path được dùng chung hoặc chứa version phục vụ môi trường khác.

## 7. Thu hồi certificate và private key

Certificate có thể dùng cho TLS server, mTLS client, signing hoặc identity. Xóa file certificate khỏi workload không làm certificate mất hiệu lực trong mắt peer nếu CA vẫn xác nhận nó hợp lệ và hệ thống không kiểm tra revocation.

### Các bước thu hồi certificate

1. Xác định certificate serial number, issuer, subject/SAN, owner và consumer.
2. Kiểm tra certificate có dùng chung hoặc được pin/trust ở hệ thống khác không.
3. Dừng workload hoặc chuyển traffic sang certificate thay thế nếu cần duy trì dịch vụ.
4. Gửi yêu cầu revoke tới CA với reason phù hợp.
5. Cập nhật CRL hoặc OCSP theo cơ chế của CA.
6. Gỡ certificate/private key khỏi secret store, workload, ingress, gateway và trust mapping.
7. Kiểm tra client/server thực sự enforce revocation hoặc đã loại bỏ certificate khỏi trust path.
8. Ghi lại serial, thời điểm revoke và kết quả xác minh; không lưu private key vào audit.

### Giới hạn CRL và OCSP

Không phải client nào cũng kiểm tra CRL/OCSP, và một số client có thể cache kết quả. Vì vậy, revoke tại CA là một bước quan trọng nhưng chưa chắc chặn ngay mọi kết nối. Cần kết hợp loại bỏ trust binding, rotate certificate cho workload còn hoạt động và chặn principal ở tầng authorization khi cần.

Certificate ngắn hạn giúp giảm cửa sổ rủi ro, nhưng không loại bỏ nhu cầu thu hồi khi private key bị lộ hoặc identity bị decommission. Không nên revoke CA gốc hoặc intermediate CA chỉ vì một leaf certificate không còn dùng; hành động đó có thể làm gián đoạn nhiều service.

### Private key và key material

Private key cần được xóa hoặc disable theo chính sách của nơi lưu trữ, bao gồm HSM/KMS, secret manager và bản sao runtime. Nếu key được dùng để ký artifact hoặc dữ liệu cần xác minh lâu dài, có thể phải giữ public certificate và metadata phục vụ verification; private key không cần được giữ chỉ để duy trì khả năng kiểm tra chữ ký cũ.

Key mã hóa dữ liệu lưu trữ cần xử lý khác với key xác thực workload. Nếu xóa key mã hóa quá sớm, dữ liệu backup hoặc archive có thể không giải mã được. Decommission workflow cần tham chiếu data-retention policy và key ownership trước khi disable hoặc destroy encryption key.

## 8. Xử lý credential dùng chung và consumer còn hoạt động

Một trong những lỗi nguy hiểm nhất là thu hồi credential ở cấp resource trong khi credential đó còn được service khác dùng. Inventory cần phân biệt:

- Credential riêng cho một environment.
- Credential riêng cho một service nhưng được nhiều environment sử dụng.
- Credential dùng chung giữa nhiều service.
- Trust anchor hoặc CA dùng chung toàn nền tảng.
- Key bảo vệ dữ liệu cần giữ theo retention.

### Khi credential dùng chung

Nếu một secret được nhiều consumer sử dụng, việc xóa một consumer không nên làm hỏng các consumer còn lại. Có thể:

1. Thu hồi quyền hoặc binding của consumer bị xóa nếu credential hỗ trợ scope riêng.
2. Nếu secret value chung không thể revoke riêng, tạo credential mới cho các consumer còn hoạt động.
3. Cập nhật consumer theo từng nhóm và xác minh họ đã dùng version mới.
4. Chờ hết thời gian chuyển tiếp và xác nhận không còn sử dụng credential cũ.
5. Revoke credential cũ và xóa các bản sao còn lại.

Đây là rotation có phối hợp, không phải delete đơn giản. Cần có owner cho shared credential và change window phù hợp.

### Giảm coupling trong thiết kế mới

Để decommission dễ hơn, IDP nên ưu tiên:

- Credential riêng theo service và environment.
- Workload identity thay cho key tĩnh khi provider hỗ trợ.
- Dynamic secret có lease và revoke API.
- Certificate ngắn hạn gắn với workload identity.
- Resource reference thay vì sao chép secret value vào nhiều hệ thống.
- Owner và consumer metadata được đăng ký tự động khi cấp phát.

Thiết kế này giúp thu hồi một service mà không phải rotate credential của cả nền tảng.

## 9. Workflow bất đồng bộ, idempotency và trạng thái thu hồi

Decommission có thể liên quan nhiều provider và kéo dài hơn một API request. IDP nên thực thi bằng workflow bất đồng bộ, lưu trạng thái từng bước và cho phép retry an toàn.

Một state model tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| `REQUESTED` | Yêu cầu xóa đã được tiếp nhận |
| `INVENTORYING` | Đang xác định credential, consumer và dependency |
| `FROZEN` | Đã chặn cấp mới và thay đổi trong scope |
| `DRAINING` | Đang dừng workload và xử lý traffic/job đang chạy |
| `REVOKING` | Đang disable identity và thu hồi credential |
| `CLEANING` | Đang xóa active copies và references |
| `VERIFYING` | Đang xác minh credential và access đã bị vô hiệu hóa |
| `DECOMMISSIONED` | Các bước bắt buộc đã hoàn tất và được xác minh |
| `PARTIAL_FAILURE` | Một hoặc nhiều bước chưa hoàn tất, cần retry hoặc can thiệp |
| `BLOCKED` | Có dependency hoặc owner chưa rõ, chưa thể tiếp tục an toàn |

### Idempotency

Một workflow có thể nhận lại cùng event do queue giao lặp hoặc worker restart. Mỗi action revoke nên idempotent: gọi revoke nhiều lần phải cho kết quả ổn định, ví dụ `already_revoked` được xem là thành công nếu xác minh đúng credential ID và scope.

Không nên dùng tên resource làm idempotency key duy nhất nếu tên có thể được tái sử dụng. Dùng request ID, credential ID và version/reference ổn định. Nếu provider trả timeout, kiểm tra trạng thái tại provider trước khi gửi lại lệnh có thể có side effect.

### Thứ tự phụ thuộc

Workflow cần bảo đảm:

- Chặn tạo mới trước khi inventory được coi là đóng băng.
- Không xóa secret store hoặc credential reference trước khi các bước revoke cần dùng chúng hoàn tất.
- Không thu hồi credential dùng chung trước khi consumer khác được chuyển đổi.
- Không xóa metadata cần cho audit hoặc retention.
- Chỉ đánh dấu hoàn tất sau khi có bằng chứng xác minh.

Một số action có thể chạy song song, ví dụ revoke nhiều credential riêng biệt. Tuy nhiên, các bước có dependency hoặc shared scope cần được tuần tự hóa.

## 10. Ví dụ decommission request và workflow

Request xóa một environment có thể được biểu diễn như sau:

```yaml
apiVersion: platform.example/v1
kind: DecommissionRequest
metadata:
  name: orders-api-staging-retirement
  requestedBy: user-184
  ownerTeam: team-commerce
spec:
  target:
    serviceId: svc-orders
    environmentId: env-orders-staging
    scope: environment
  reason: staging environment replaced by a new profile
  freezeNewProvisioning: true
  revokeCredentials: true
  preserveAuditMetadata: true
  retentionProfile: standard-environment-retirement
  approvalRef: approval-781
status:
  phase: REQUESTED
```

Ví dụ workflow:

```yaml
workflow:
  id: decommission-environment
  version: 1.0.0
  steps:
    - id: resolve-inventory
      action: inventory.listCredentialsAndConsumers
    - id: check-shared-dependencies
      action: inventory.validateDecommissionScope
      dependsOn: [resolve-inventory]
    - id: freeze-provisioning
      action: platform.freezeEnvironment
      dependsOn: [check-shared-dependencies]
    - id: drain-workloads
      action: runtime.drainAndStop
      dependsOn: [freeze-provisioning]
    - id: disable-identities
      action: identity.disableScopedPrincipals
      dependsOn: [drain-workloads]
    - id: revoke-credentials
      action: secrets.revokeScopedCredentials
      dependsOn: [disable-identities]
    - id: remove-active-copies
      action: secrets.removeReferencesAndCopies
      dependsOn: [revoke-credentials]
    - id: verify-revocation
      action: security.verifyNoActiveAccess
      dependsOn: [remove-active-copies]
    - id: finalize
      action: platform.markDecommissioned
      dependsOn: [verify-revocation]
```

Đây là ví dụ minh họa. Workflow thực tế cần bổ sung timeout, retry, approval, compensation hoặc manual action, input/output schema, provider-specific revoke method và điều kiện cho credential dùng chung. Không nên chạy `remove-active-copies` trước khi revoke ở issuer hoàn tất nếu secret reference còn cần để thực hiện revoke.

## 11. Xác minh thu hồi đã có hiệu lực

Một bước revoke thành công ở API không luôn chứng minh credential đã mất hiệu lực ở mọi nơi. Cần xác minh cả issuer, resource server và các bản sao đang hoạt động.

### Kiểm tra theo loại credential

| Loại | Bằng chứng xác minh |
|---|---|
| API key | API từ chối key cũ; key không còn active trong issuer |
| Database user | Login mới bằng credential cũ bị từ chối; user/role binding đã disable hoặc drop |
| OAuth client | Client không thể mint token mới; refresh token/session đã revoke |
| Opaque token | Introspection/revocation endpoint trả trạng thái inactive |
| JWT | Token hết hạn hoặc resource server từ chối theo revocation/permission policy; trust không cấp token mới |
| Cloud credential | Key disabled/deleted, role/trust binding đã gỡ và session hết hiệu lực theo provider |
| Dynamic secret | Lease revoked và backend credential không còn active |
| Certificate | CA ghi nhận revoked/expired; peer không còn trust certificate theo cơ chế kiểm tra |
| SSH key | Public key đã bị xóa khỏi target và xác thực bằng key cũ bị từ chối |
| Kubernetes identity | Binding đã gỡ, workload dừng và token cũ không còn được chấp nhận theo policy |

### Kiểm tra negative authentication an toàn

Có thể dùng credential test trong môi trường cô lập hoặc kiểm tra metadata issuer để xác minh. Không ghi giá trị credential cũ vào command history, log hoặc ticket. Với production, phép thử cần tránh tạo tải hoặc gây khóa tài khoản; ưu tiên API kiểm tra trạng thái revoke và probe được thiết kế an toàn.

### Phân biệt revoked, expired và unknown

- `REVOKED`: issuer hoặc resource server xác nhận credential bị thu hồi.
- `EXPIRED`: credential đã quá hạn theo cơ chế xác minh.
- `NOT_FOUND`: credential reference không còn tồn tại ở nguồn đã kiểm tra.
- `UNKNOWN`: không thể xác minh do provider unavailable hoặc inventory thiếu.
- `STILL_ACTIVE`: credential vẫn được chấp nhận hoặc binding vẫn còn.

`UNKNOWN` không được xem là thành công. Nếu provider không truy cập được, workflow cần giữ trạng thái `VERIFYING` hoặc `PARTIAL_FAILURE` và retry theo policy.

## 12. Bảo toàn audit, backup và dữ liệu cần retention

Decommission không đồng nghĩa xóa mọi dấu vết. Tổ chức có thể cần giữ metadata để điều tra incident, chứng minh tuân thủ, tính phí hoặc khôi phục quan hệ tài nguyên.

Nên giữ những dữ liệu phù hợp như:

- Credential ID, loại, owner và resource scope.
- Issuer/provider và version/reference đã bị revoke.
- Thời điểm cấp, thu hồi và xác minh.
- Actor, workflow ID, approval và reason code.
- Consumer inventory snapshot đã loại bỏ secret value.
- Kết quả từng bước và bằng chứng revoke.
- Exception hoặc bước cleanup còn tồn tại.

Không giữ secret value, private key hoặc token chỉ để phục vụ audit. Nếu cần lưu bản backup chứa encrypted secret theo retention policy, cần giữ key bảo vệ dữ liệu theo quy trình riêng và giới hạn quyền khôi phục. Xóa key mã hóa có thể làm mất khả năng đọc backup; giữ key xác thực có thể duy trì quyền truy cập không mong muốn. Hai trường hợp cần quyết định khác nhau.

### Retention và legal hold

Nếu service có dữ liệu cần retention hoặc legal hold, workflow cần tách việc thu hồi access khỏi việc xóa dữ liệu. Có thể thu hồi workload credential ngay nhưng giữ backup hoặc audit record trong thời hạn được phê duyệt. Metadata phải ghi rõ resource nào được giữ, owner và ngày review tiếp theo.

## 13. Xử lý lỗi một phần và phục hồi workflow

Decommission có thể thất bại một phần vì provider unavailable, permission thiếu, CA không phản hồi hoặc secret backend không xóa được credential. Không nên đánh dấu toàn bộ request thành công khi còn credential chưa xác minh.

### Các tình huống thường gặp

| Tình huống | Hành động phù hợp |
|---|---|
| Secret manager không khả dụng | Giữ bước cleanup chờ retry; không xóa metadata cần để tiếp tục |
| Cloud IAM revoke timeout | Query trạng thái role/key trước khi gửi lại lệnh |
| Certificate CA không phản hồi | Giữ trạng thái revoke pending, retry và áp dụng biện pháp chặn identity bổ sung nếu cần |
| Consumer dùng chung credential chưa chuyển đổi | Block xóa credential chung; tạo migration task cho owner |
| Token JWT còn hiệu lực | Chặn permission/trust tại resource server hoặc chờ TTL theo chính sách |
| CI variable không tìm thấy owner | Đánh dấu unresolved, khóa pipeline scope nếu cần và yêu cầu operator review |
| Một số resource đã xóa, một số còn tồn tại | Ghi partial result và chỉ retry các action chưa hoàn tất |

### Không rollback việc thu hồi một cách máy móc

Thu hồi credential thường là hành động không thể đảo ngược. Nếu workflow thất bại giữa chừng, không nên tự động tạo lại secret hoặc cấp lại role để “rollback” vì điều đó có thể khôi phục quyền không còn cần thiết. Thay vào đó:

- Giữ trạng thái partial failure.
- Hoàn tất các bước revoke an toàn còn lại.
- Giao owner xử lý dependency chưa rõ.
- Nếu service cần hoạt động lại, tạo credential mới theo quy trình provisioning mới.
- Ghi rõ credential cũ đã revoke và credential mới có ID/version khác.

### Decommission do compromise

Khi credential bị lộ hoặc có dấu hiệu bị lạm dụng, ưu tiên containment. Có thể phải disable principal, revoke key/token và chặn network ngay trước khi drain đầy đủ. Workflow incident cần phân biệt với planned retirement, có quyền khẩn cấp, incident commander và audit riêng. Sau containment mới thực hiện inventory, thay thế credential cho consumer hợp lệ và cleanup sâu.

## 14. Bảo vệ race condition và credential được cấp đồng thời

Một race có thể xảy ra khi decommission bắt đầu trong lúc một workflow khác đang cấp secret hoặc certificate. Nếu không đồng bộ, credential mới có thể được tạo sau khi inventory đã chụp xong.

Các biện pháp cần có:

- Chuyển resource sang `DECOMMISSIONING` và từ chối request cấp mới trong cùng transaction hoặc cơ chế compare-and-swap.
- Hủy hoặc chờ workflow provisioning đang chạy theo quy tắc đã định.
- Dùng resource generation/version để worker cũ không ghi credential vào resource đã bị retire.
- Kiểm tra inventory lần cuối sau khi freeze và trước khi finalize.
- Dùng event/outbox để phát tín hiệu revoke tới các provider adapter.
- Chỉ finalize khi không còn issuance operation hoặc active credential ngoài danh sách đã xử lý.

Nếu worker cũ có thể tiếp tục chạy sau khi lease hết hạn, cần fencing token hoặc state version để ngăn worker đó ghi kết quả cũ. Điều này đặc biệt quan trọng với certificate issuance và dynamic secret lease.

## 15. Đo lường chất lượng decommissioning

Nhóm nền tảng cần đo mức độ đầy đủ và thời gian thu hồi, không chỉ số lượng resource đã xóa.

| Chỉ số | Ý nghĩa |
|---|---|
| Credential inventory coverage | Tỷ lệ credential có owner, service và environment được nhận diện |
| Revocation completion time | Thời gian từ lúc request được duyệt đến khi credential bị thu hồi và xác minh |
| Revocation success rate | Tỷ lệ credential revoke thành công trong lần chạy hoặc sau retry |
| Active credential after deletion | Số credential vẫn active sau khi resource đã decommission |
| Unknown verification count | Số credential chưa thể xác minh trạng thái cuối |
| Orphan identity count | Số identity/role binding không còn workload hoặc owner hợp lệ |
| Shared credential dependency count | Số credential dùng chung cần migration trước khi revoke |
| Partial decommission count | Số workflow bị kẹt hoặc hoàn tất một phần |
| Certificate revocation propagation time | Thời gian từ lúc CA revoke đến khi các consumer thực thi trạng thái đó |
| Cleanup retry rate | Tỷ lệ bước cần retry do provider hoặc inventory không đồng bộ |

Metric nên phân tích theo loại credential, provider, environment và service criticality. Mục tiêu không chỉ là thu hồi nhanh mà còn phải bảo đảm không làm gián đoạn consumer hợp lệ hoặc xóa nhầm credential dùng chung.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ xóa pod hoặc namespace | Token, IAM role và secret bên ngoài vẫn còn | Workflow decommission liên kết mọi provider |
| Xóa secret store trước khi revoke tại issuer | Không còn thông tin cần để vô hiệu hóa credential thực tế | Revoke trước, cleanup reference sau |
| Xóa credential dùng chung | Service khác mất kết nối | Inventory consumer và rotation có phối hợp |
| Cho rằng JWT bị revoke ngay khi xóa client | Token self-contained có thể còn hiệu lực đến expiry | TTL ngắn, introspection/denylist hoặc chặn permission tại resource server |
| Chỉ revoke certificate tại CA | Client không kiểm tra CRL/OCSP vẫn có thể trust certificate | Loại bỏ trust binding và xác minh enforcement |
| Không thu hồi dynamic lease ở backend | Database/cloud credential thực tế vẫn active | Revoke lease và xác minh backend resource |
| Đánh dấu hoàn tất khi provider timeout | Credential có thể còn được chấp nhận | Trạng thái `UNKNOWN` và retry/verify |
| Lưu secret value trong audit | Tạo thêm nơi rò rỉ credential | Chỉ lưu metadata, reference và bằng chứng revoke |
| Dùng một workflow cho cả retirement và compromise | Xử lý chậm khi cần containment khẩn cấp | Tách planned decommission và emergency revocation |
| Không chặn cấp credential mới trong lúc xóa | Credential có thể xuất hiện sau inventory snapshot | Freeze issuance và kiểm tra inventory cuối |

## Câu hỏi tự kiểm tra

1. Vì sao xóa pod, namespace hoặc service catalog entry không đồng nghĩa credential đã bị thu hồi?
2. Phạm vi thu hồi khác nhau như thế nào khi xóa một environment và khi retire toàn bộ service?
3. Inventory cần lưu metadata gì để tìm credential mà không lưu secret value?
4. Vì sao phải kiểm tra consumer trước khi revoke credential dùng chung?
5. Thứ tự freeze, drain, disable identity, revoke credential và cleanup references có ý nghĩa gì?
6. Vì sao xóa JWT issuer/client không tự động vô hiệu hóa mọi access token đã phát hành?
7. Thu hồi certificate qua CRL/OCSP có những giới hạn nào và cần xác minh thêm điều gì?
8. Dynamic secret lease cần được revoke ở secret broker hay ở backend resource, và vì sao?
9. Làm thế nào để workflow decommission có tính idempotent và xử lý provider timeout an toàn?
10. Vì sao `UNKNOWN` không thể được xem là trạng thái thu hồi thành công?
11. Khi nào cần planned decommission và khi nào phải dùng emergency revocation do compromise?
12. Những metadata nào cần giữ lại cho audit và retention mà không lưu secret hoặc private key?

Thu hồi thông tin xác thực cần được xem là một phần bắt buộc của vòng đời service và environment. Khi IDP có inventory credential, phân biệt scope dùng riêng và dùng chung, chặn cấp mới, thu hồi tại issuer, xác minh ở resource server và lưu audit không chứa secret, việc decommission có thể hoàn tất an toàn mà không để lại quyền truy cập mồ côi hoặc làm gián đoạn consumer còn hoạt động.
