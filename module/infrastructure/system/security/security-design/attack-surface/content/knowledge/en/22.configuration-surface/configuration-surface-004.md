# Secret reference

Secret reference là định danh hoặc đường dẫn mà ứng dụng, workload hay hệ thống cấu hình dùng để tìm và lấy một secret từ nguồn quản lý tập trung tại thời điểm cần sử dụng. Reference thường chỉ ra provider, namespace, secret name, key và có thể cả version hoặc stage. Giá trị bí mật thực tế như password, API token, private key, certificate hoặc connection credential được lưu trong secret manager, vault, cloud secret service hay hệ thống tương đương.

Trong configuration attack surface, secret reference là điểm nối giữa cấu hình và quyền truy cập bí mật. Cấu hình có thể không chứa secret value nhưng vẫn quyết định workload nào được phép lấy secret nào, từ môi trường nào, vào thời điểm nào và bằng identity nào. Reference sai, bị thay đổi hoặc được phân giải bằng quyền quá rộng có thể khiến ứng dụng lấy nhầm secret production, đọc credential của tenant khác hoặc làm lộ thông tin về hệ thống nội bộ.

Mục tiêu là tách secret value khỏi cấu hình, chuẩn hóa reference, xác minh nguồn và phạm vi, dùng workload identity với quyền tối thiểu, kiểm soát version/rotation, bảo vệ quá trình resolve và theo dõi việc sử dụng. Inventory cần liên kết reference với consumer, secret owner, provider, environment, key/version, access identity, purpose, rotation policy và bằng chứng xác minh.

## 1. Secret reference là gì?

Secret reference là một giá trị cấu hình không nhạy cảm hoặc ít nhạy cảm hơn secret value, dùng để định vị secret trong một hệ thống quản lý bí mật. Ứng dụng đọc reference rồi gọi SDK, API, agent hoặc platform integration để lấy giá trị theo quyền của workload.

Ví dụ khái niệm:

- Tên secret trong vault: `payments/prod/database-password`.
- ARN hoặc resource identifier của cloud secret.
- Secret name và key trong Kubernetes Secret.
- Path và field trong hệ thống quản lý certificate.
- Reference đến credential ngắn hạn được cấp động.
- URI nội bộ do nền tảng ứng dụng định nghĩa để resolver biết provider và resource.

Không có một cú pháp URI secret thống nhất cho mọi provider. Mỗi nền tảng có quy tắc tên, version, alias, namespace và quyền riêng. Cần dùng đúng định dạng được provider hoặc application platform hỗ trợ.

Secret reference có thể được lưu trong file YAML, environment variable, deployment manifest, IaC, database configuration, CI variable, command parameter hoặc service registry. Bản thân reference thường không đủ để lấy secret; workload còn cần identity được xác thực và quyền truy cập hợp lệ.

## 2. Phân biệt secret reference, secret value và secret metadata

Ba loại dữ liệu này cần được phân loại riêng:

| Loại | Ví dụ | Cách bảo vệ |
|---|---|---|
| Secret value | Password, API token, private key, client secret | Không commit/log; lưu trong secret manager; hạn chế đọc |
| Secret reference | Provider, path, secret name, key/version | Quản lý như cấu hình; giới hạn disclosure và quyền sửa |
| Secret metadata | Owner, purpose, rotation date, classification, audit state | Quản lý trong inventory/catalog; bảo vệ theo độ nhạy |

Reference thường không phải credential để xác thực, nhưng có thể tiết lộ tên hệ thống, môi trường, tenant, service hoặc chức năng nghiệp vụ. Ví dụ, một path chứa `prod/payroll/database-admin` có thể tiết lộ thông tin kiến trúc dù không chứa password.

Không đưa secret value vào field mang tên `secretRef`, `secretPath` hoặc `vaultKey`. Cũng không coi reference là dữ liệu công khai tuyệt đối; hạn chế ai có thể xem và thay đổi metadata nhạy cảm.

## 3. Secret reference nằm ở đâu trong configuration attack surface?

Reference có thể xuất hiện trong nhiều lớp cấu hình:

| Vị trí | Ví dụ | Rủi ro |
|---|---|---|
| Application config | File YAML/TOML/JSON trỏ đến secret | Reference bị đổi hoặc lấy nhầm environment |
| Environment variable | `DB_PASSWORD_REF` hoặc `SECRET_URI` | Log/dump môi trường làm lộ metadata |
| Deployment manifest | Secret name/key trong Pod spec | Pod có thể mount nhầm secret |
| CI/CD pipeline | Reference đến signing token hoặc deploy key | Pipeline identity quá quyền |
| IaC | Resource ID hoặc secret data source | State/config có thể lộ value hoặc path |
| Container platform | Secret volume/env injection | Runtime process và node access |
| Service mesh/sidecar | Certificate hoặc workload credential reference | Sai identity hoặc mount path |
| Database/config store | Secret pointer trong record | Unauthorized reference update |
| Feature/config service | Dynamic secret selector | Config control plane có thể chuyển hướng |
| Local development | Reference đến dev credential | Developer vô tình truy cập production |

Một reference có thể được copy qua nhiều lớp. Cần biết nguồn chuẩn (source of truth), ai được sửa, resolver nào xử lý và workload nào thực sự nhận giá trị.

## 4. Luồng resolve secret

Một quy trình thường có các bước:

1. Workload tải cấu hình có chứa secret reference.
2. Resolver xác định provider, namespace, secret name, key và version.
3. Workload xác thực với provider bằng workload identity hoặc credential được cấp.
4. Provider kiểm tra policy và quyết định cho phép truy cập.
5. Provider trả secret value hoặc credential ngắn hạn.
6. Workload đưa giá trị vào nơi sử dụng, ví dụ client library, memory hoặc file mount.
7. Workload refresh/rotate khi version hoặc lease thay đổi.
8. Audit event ghi nhận identity, resource, thời điểm và kết quả truy cập.

Ranh giới bảo mật tồn tại ở cả bước đọc cấu hình, xác thực identity, phân giải reference, trả value, truyền value đến process và refresh. Bảo vệ secret manager nhưng để config writer có thể thay reference sang resource khác vẫn tạo ra đường truy cập không mong muốn.

```mermaid
flowchart TD
    C[Application configuration] --> R[Secret reference resolver]
    W[Workload identity] --> A[Authentication]
    R --> A
    A --> P[Secret provider / vault]
    P --> Z[Authorization policy]
    Z --> V[Secret value or short-lived credential]
    V --> M[Workload memory / protected mount]
    M --> U[Database, API or signing client]
    P --> L[Provider audit log]
    R --> L
```

## 5. Cấu trúc của một reference

Tùy hệ thống, reference có thể gồm một số thành phần:

- **Provider:** secret manager hoặc backend chịu trách nhiệm lưu trữ.
- **Account/project/tenant:** ranh giới quản trị hoặc billing.
- **Namespace/region:** vùng hoặc không gian tên.
- **Secret path/name:** định danh secret.
- **Key/field:** trường cụ thể bên trong secret object.
- **Version/stage:** phiên bản hoặc alias đang được sử dụng.
- **Format:** kiểu dữ liệu, encoding hoặc certificate bundle.
- **Resolution mode:** resolve tại deploy, startup hay runtime.

Ví dụ minh họa, không phải cú pháp chuẩn của provider:

```text
secretref://provider/project/namespace/secret-name?key=username&version=7
```

Reference nên đủ rõ để xác định resource nhưng không mang secret value, token xác thực hoặc tham số tùy ý có thể làm resolver thực thi lệnh. Parser phải validate từng thành phần theo schema của provider.

## 6. Naming convention và canonical reference

Tên secret nên dễ hiểu, ổn định và phản ánh owner, application, environment, purpose hoặc data classification mà không đưa thông tin nhạy cảm không cần thiết vào tên.

Một quy ước có thể gồm:

```text
<organization>/<application>/<environment>/<purpose>/<credential-type>
```

Ví dụ minh họa:

- `platform/orders/prod/database/readonly`
- `platform/orders/staging/external-api/client-credential`
- `security/build/prod/signing/certificate`

Quy ước thực tế phụ thuộc giới hạn của provider. Tránh tên mơ hồ như `password`, `secret1`, `new-token` hoặc `prod-final2`; chúng khó inventory và dễ bị dùng nhầm.

Mỗi reference cần có một canonical form. Nếu hệ thống cho phép alias, path tương đối, tên viết tắt hoặc nhiều kiểu URI, chuẩn hóa trước khi kiểm tra policy và audit để tránh bypass do biểu diễn khác nhau.

## 7. Environment và tenant separation

Reference phải chỉ rõ môi trường và phạm vi tenant. Một deployment staging không nên lấy secret production chỉ vì reference bị copy từ manifest khác.

Kiểm soát:

- Tách secret namespace hoặc account theo dev, test, staging và production khi phù hợp.
- Dùng identity riêng cho mỗi application/environment.
- Policy phải ràng buộc secret resource với workload/environment được phép.
- Không cho dev identity đọc secret production.
- Tách tenant secret và kiểm tra tenant context ở backend.
- Tránh wildcard path bao phủ nhiều environment.
- Kiểm tra alias như `current` không trỏ nhầm giữa môi trường.
- Review mọi thay đổi reference trong deployment manifest.

Không dựa vào tên `prod` trong path như một biện pháp bảo vệ. Quyền provider phải enforce ranh giới; reference chỉ mô tả resource được yêu cầu.

## 8. Workload identity và xác thực với secret provider

Workload identity cho phép ứng dụng xác thực với secret provider bằng danh tính của workload, thường thông qua federation, service account, managed identity hoặc cơ chế tương đương. Điều này giảm nhu cầu lưu credential dài hạn trong config.

Nguyên tắc:

- Mỗi workload có identity riêng hoặc nhóm workload có cùng trust boundary.
- Ưu tiên token ngắn hạn và tự động cấp phát.
- Giới hạn audience, issuer, subject và thời hạn token.
- Ràng buộc identity với namespace, service account, repository hoặc deployment environment.
- Không dùng personal access token của developer trong production.
- Không chia sẻ một identity đọc toàn bộ vault cho nhiều ứng dụng.
- Thu hồi identity khi workload ngừng hoạt động.
- Audit role assumption và provider access.

Workload identity giải quyết xác thực; nó không tự quyết định secret nào nên được đọc. Cần policy authorization chi tiết trên từng secret hoặc nhóm secret.

## 9. Authorization và least privilege

Policy cần giới hạn workload được phép đọc đúng secret, key và version cần thiết. Một ứng dụng chỉ cần password read-only của database không nên có quyền đọc signing key hoặc credential quản trị.

Rà soát:

- Principal nào có thể resolve reference?
- Quyền là read secret, list secret, update, delete hay manage policy?
- Có thể đọc toàn bộ secret object hay chỉ một key?
- Identity có quyền enumerate tên secret không?
- Có quyền thay đổi alias/version không?
- Có thể impersonate workload khác không?
- Policy có giới hạn project, namespace, environment và resource tag không?
- Có quyền khẩn cấp được kiểm soát riêng không?

Tách quyền `read`, `list`, `write`, `rotate`, `delete`, `manage-policy` nếu provider hỗ trợ. Hạn chế quyền list vì việc liệt kê tên secret có thể tiết lộ cấu trúc hệ thống.

## 10. Reference substitution và confused deputy

Nếu attacker có thể sửa reference trong config, họ có thể yêu cầu resolver lấy secret khác. Nếu resolver dùng identity mạnh của chính nó, ứng dụng có thể vô tình trở thành confused deputy: nó dùng quyền của mình để đọc resource mà người sửa config không có quyền trực tiếp đọc.

Ví dụ, một service chỉ được phép đọc `orders/prod/db-readonly`. Nếu config writer thay reference thành `payments/prod/admin-key` và resolver có quyền toàn vault, service có thể lấy secret ngoài phạm vi.

Biện pháp:

- Ràng buộc provider policy với workload identity và resource scope.
- Validate reference theo allowlist hoặc schema được phê duyệt.
- Không để người dùng cuối điều khiển secret path.
- Không dùng một resolver identity có quyền rộng cho mọi workload.
- Review reference change như thay đổi quyền truy cập.
- Ghi audit cả actor sửa config và workload resolve.
- Kiểm tra tenant/environment ownership trước khi resolve.

Authorization của provider phải là lớp quyết định cuối cùng. Kiểm tra chuỗi reference ở application là lớp bổ sung, không thay thế policy phía provider.

## 11. Reference validation và parser safety

Reference có thể đến từ file cấu hình, database, environment variable, API hoặc config service. Nếu parser xử lý lỏng lẻo, attacker có thể lợi dụng path traversal, encoding ambiguity, alias hoặc scheme bất thường.

Kiểm soát:

- Chấp nhận scheme/provider đã khai báo; từ chối scheme không biết.
- Validate account, namespace, path, key và version theo schema.
- Chặn path traversal, ký tự điều khiển và delimiter không hợp lệ.
- Canonicalize trước khi so sánh allowlist.
- Không cho reference chứa shell expression, template execution hoặc URL fetch tùy ý.
- Giới hạn độ dài, nesting và số lần resolve.
- Không follow redirect đến provider/host khác nếu chưa được policy cho phép.
- Trả lỗi rõ ở mức vận hành nhưng không tiết lộ secret hoặc nội dung nhạy cảm.

Không ghép reference thành command hoặc URL tùy ý. Dùng SDK/provider API với tham số riêng và xác minh resource identity trước khi đọc.

## 12. Version pinning, alias và stage

Secret manager có thể hỗ trợ version cụ thể hoặc alias như `current`, `latest`, `active`, `previous` hay stage tùy provider.

Hai cách phổ biến:

- **Pin version:** workload yêu cầu một version xác định. Hữu ích cho rollout có kiểm soát và reproducibility, nhưng cần quy trình cập nhật reference khi rotate.
- **Resolve alias/stage:** workload lấy version đang được provider đánh dấu. Thuận tiện cho rotation nhưng cần kiểm soát thay đổi alias và cache refresh.

Rà soát:

- Reference dùng version cụ thể hay alias?
- Ai có quyền di chuyển alias?
- Alias có thể trỏ về version cũ hoặc sai environment không?
- Workload có refresh khi alias thay đổi không?
- Có thể rollback về version trước trong giới hạn an toàn không?
- Audit có ghi version thực tế đã được resolve không?

Không dùng `latest` một cách mù quáng. Cần hiểu semantics của provider, caching và thời điểm ứng dụng nhận version mới.

## 13. Secret rotation và cập nhật reference

Rotation thay đổi secret value hoặc tạo version mới để giảm thời gian credential có thể bị lạm dụng. Reference cần được thiết kế để consumer có thể nhận credential mới mà không gây outage.

Một quy trình rotation thường gồm:

1. Tạo credential mới hoặc version mới.
2. Cấp quyền sử dụng cho workload và kiểm tra kết nối.
3. Cập nhật alias/reference hoặc triển khai consumer sang version mới.
4. Theo dõi consumer đã chuyển và xác nhận hoạt động.
5. Thu hồi credential cũ sau overlap window đã định.
6. Cập nhật inventory, expiry và audit evidence.

Với hệ thống không hỗ trợ hai credential đồng thời, cần phối hợp lịch deploy và downtime. Không thu hồi credential cũ trước khi xác minh mọi consumer đã chuyển.

Reference có thể giữ nguyên khi alias được cập nhật, hoặc phải thay version ID nếu pin cứng. Rotation plan cần ghi rõ cách hoạt động này.

## 14. Dynamic secret và short-lived credential

Một số provider có thể tạo credential theo yêu cầu, ví dụ database user tạm thời, cloud token hoặc certificate có TTL. Reference khi đó chỉ ra role/policy hoặc engine cấp credential, không trỏ đến một password cố định.

Lợi ích:

- Giảm tuổi thọ credential.
- Giới hạn thời gian sử dụng sau khi workload bị compromise.
- Có thể gắn credential với lease và audit.
- Hỗ trợ thu hồi hoặc hết hạn tự động.

Rủi ro:

- Workload không refresh trước khi lease hết hạn.
- Job dài hơn TTL và bị gián đoạn giữa chừng.
- Pool connection giữ credential cũ sau rotation.
- Nhiều replica cùng dùng một lease không đúng cách.
- Renewal identity có quyền quá rộng.

Ứng dụng cần xử lý lease expiry, renewal, connection pool rotation và graceful reconnect. TTL phải phù hợp với thời gian tác vụ và khả năng refresh.

## 15. Runtime resolution và thời điểm inject

Secret có thể được resolve ở nhiều thời điểm:

- **Deploy time:** pipeline lấy secret rồi ghi vào deployment artifact hoặc manifest.
- **Startup time:** ứng dụng lấy secret khi khởi động.
- **Runtime on demand:** ứng dụng resolve khi cần và có thể refresh.
- **Sidecar/agent:** agent lấy secret và cung cấp qua file/socket được bảo vệ.
- **CSI/volume integration:** platform mount secret vào filesystem.
- **Environment injection:** platform đặt secret vào environment của process.

Mỗi cách có trade-off về rotation, cache, exposure và availability. Deploy-time injection dễ làm secret nằm trong artifact hoặc log; environment variable có thể xuất hiện trong dump; file mount cần permission và lifecycle; runtime API cần xử lý outage và refresh.

Chọn cơ chế theo threat model, platform và yêu cầu rotation. Không có một phương thức phù hợp cho mọi workload.

## 16. Environment variable và command-line exposure

Environment variable là cách phổ biến để truyền secret đến process nhưng có thể bị lộ qua diagnostic dump, crash report, child process, process inspection hoặc logging không cẩn thận. Command-line argument còn có thể xuất hiện trong process list, audit log và shell history.

Nguyên tắc:

- Ưu tiên SDK hoặc file/socket mount được bảo vệ nếu phù hợp.
- Không truyền secret value qua command-line argument.
- Hạn chế quyền đọc process environment.
- Không log toàn bộ environment hoặc cấu hình đã resolved.
- Không cho child process thừa hưởng secret nếu không cần.
- Redact diagnostic và crash dump.
- Dọn temporary file và bảo vệ permission.
- Giữ secret trong memory trong thời gian tối thiểu cần thiết.

Environment variable có thể phù hợp với một số runtime, nhưng cần đánh giá ai có thể inspect process và cách ứng dụng tạo log.

## 17. File mount, volume và sidecar

Secret provider có thể cung cấp secret qua file mount, CSI driver, agent hoặc sidecar. Cách này tránh đưa value trực tiếp vào manifest nhưng tạo thêm filesystem và process boundary.

Rà soát:

- File được mount ở path nào và permission là gì?
- User/group của application có thể đọc file không?
- Có thể đọc file từ container khác hoặc host không?
- File có được cập nhật khi version thay đổi không?
- Ứng dụng có reload file mà không restart không?
- Sidecar/agent có identity và quyền riêng không?
- Temporary copy có bị lưu vào image, volume persistent hoặc backup không?
- Symlink/path replacement có thể dẫn đến file khác không?

Mount read-only khi phù hợp, giới hạn file mode, tránh mount toàn bộ secret store và không để file chứa secret trong workspace dùng chung.

## 18. Kubernetes Secret reference

Kubernetes cho phép Pod tham chiếu Secret qua environment variable, `envFrom`, volume mount hoặc projected volume. Một số hệ thống dùng External Secrets Operator, Secrets Store CSI Driver hoặc integration riêng để đồng bộ secret từ provider bên ngoài.

Ví dụ minh họa:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: orders-prod
spec:
  serviceAccountName: orders-api
  containers:
    - name: app
      image: registry.example.invalid/orders-api@sha256:approved-digest
      env:
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: orders-db-credential
              key: password
```

Đây là reference đến Kubernetes Secret object và key, không phải secret value. Cần bảo vệ:

- RBAC quyền `get`, `list`, `watch`, `create`, `update` và `delete` trên Secret.
- Service account của Pod và quyền của kubelet/node.
- Encryption at rest cho dữ liệu Secret trong etcd.
- Network/API access đến Kubernetes control plane.
- Admission policy và namespace separation.
- Secret volume/env exposure trong container.
- Cơ chế sync/rotation từ external provider.

Kubernetes Secret được encode Base64 trong biểu diễn API; Base64 không phải encryption. Cần bật encryption at rest theo cấu hình cluster và giới hạn quyền đọc. Không đưa secret value trực tiếp vào manifest được commit.

## 19. External Secrets và provider integration

External Secrets Operator hoặc integration tương tự có thể đọc secret từ cloud vault và tạo Kubernetes Secret. Cấu hình thường có `SecretStore`/`ClusterSecretStore`, `ExternalSecret`, remote key, property và refresh interval.

Rà soát:

- Store identity dùng workload identity hay credential tĩnh?
- Store có phạm vi namespace/tenant rõ không?
- External reference có thể trỏ đến secret ngoài environment không?
- Ai có quyền sửa `ExternalSecret`, `SecretStore` và service account?
- Refresh interval có phù hợp rotation không?
- Secret object được tạo có owner reference và cleanup policy không?
- Provider outage ảnh hưởng Pod đang chạy và Pod mới ra sao?
- Audit có liên kết external secret name với Kubernetes object không?

`ClusterSecretStore` có thể tạo phạm vi dùng chung rộng hơn store theo namespace. Cần kiểm tra RBAC và policy để một namespace không thể dùng store đó đọc secret ngoài quyền.

## 20. Cloud secret manager và vault reference

Cloud provider và vault thường dùng resource identifier, project/account, region, secret name và version. Identity workload được cấp quyền qua IAM hoặc policy engine.

Thực hành:

- Dùng managed/workload identity thay vì access key dài hạn.
- Tách project/account và role theo environment.
- Giới hạn quyền `get` hoặc `access` trên resource cần thiết.
- Tránh cấp `list` hoặc `admin` cho runtime nếu không cần.
- Dùng resource ID đầy đủ để tránh ambiguity.
- Bảo vệ alias/stage và version update bằng approval/audit.
- Bật audit log và cảnh báo truy cập bất thường.
- Xác minh region, replication và data residency theo policy.

Không hardcode provider credential trong application config để đọc secret manager. Workload nên xác thực bằng identity được nền tảng cấp và chỉ được đọc reference đã phê duyệt.

## 21. CI/CD và build-time secret reference

Pipeline có thể resolve secret để ký artifact, publish package, deploy hoặc truy cập registry. Build job không tin cậy có thể thực thi script trước khi secret được dùng.

Kiểm soát:

- Tách workflow pull request khỏi release/deploy workflow.
- Chỉ resolve secret sau approval và trên protected branch khi cần.
- Dùng OIDC/workload federation cho cloud secret manager.
- Giới hạn token theo repository, branch, environment và audience.
- Không expose secret trong step cài dependency hoặc chạy code bên ngoài.
- Tách signing, publish và deploy identity.
- Không upload artifact chứa secret đã resolve.
- Redact log và bảo vệ build cache.
- Audit ai đã sửa secret reference trong pipeline.

Reference trong pipeline cũng là một dependency bảo mật. Người có quyền sửa pipeline có thể chuyển reference sang secret khác nếu identity của job đủ quyền.

## 22. IaC và secret reference trong cấu hình hạ tầng

Terraform, Pulumi, CloudFormation, Helm và các công cụ IaC có thể tham chiếu secret provider. Cần phân biệt data source chỉ đọc secret, resource quản lý metadata và resource có thể chứa secret value.

Rà soát:

- IaC state có lưu secret value hay chỉ reference?
- Provider có đánh dấu field là sensitive nhưng vẫn ghi vào state không?
- State backend có encryption, access control và locking không?
- Plan output hoặc debug log có thể hiển thị secret không?
- Secret reference có bị render thành plaintext trong manifest không?
- Ai có quyền đọc state và sửa data source?
- Có thể dùng workload identity/runtime resolve thay cho deploy-time fetch không?

Thuộc tính `sensitive` thường giúp ẩn output ở giao diện nhưng không nhất thiết ngăn giá trị được lưu trong state. Cần đọc semantics của provider và bảo vệ state backend như dữ liệu nhạy cảm nếu có secret value.

## 23. Local development và developer workstation

Developer cần secret để chạy ứng dụng cục bộ, nhưng reference production không nên được dùng tự động trên máy cá nhân.

Biện pháp:

- Cung cấp dev secret riêng và dữ liệu giả lập.
- Dùng developer identity với quyền read-only và scope hẹp.
- Không cấp production credential cho local build/test thông thường.
- Lưu reference trong cấu hình local không commit hoặc dùng developer portal.
- Không ghi secret vào `.env` được commit, shell history hoặc editor backup.
- Dùng secret manager CLI có session ngắn hạn khi phù hợp.
- Có hướng dẫn revoke credential local và xử lý laptop bị mất.
- Phân biệt local, test, staging và production reference rõ ràng.

Không chia sẻ file `.env` có secret qua chat hoặc repository. Nếu cần cấu hình mẫu, commit file template chỉ chứa tên biến và placeholder.

## 24. Reference trong config service và database

Một số hệ thống lưu secret reference trong database hoặc configuration service để thay đổi mà không deploy lại ứng dụng. Điều này tạo thêm quyền có thể chuyển hướng secret resolution.

Rà soát:

- Ai có quyền sửa reference record?
- Thay đổi có approval/version history không?
- Reference có validate theo schema và allowlist không?
- Config cache có giữ reference cũ sau revoke không?
- Tenant có thể thay reference của tenant khác không?
- API cập nhật config có xác thực actor và scope không?
- Audit có lưu before/after reference và consumer không?
- Có rollback về reference đã xác minh không?

Nếu config service có thể thay reference runtime, bảo vệ nó như một control plane có khả năng cấp quyền gián tiếp. Không cho user-facing API ghi tùy ý vào secret reference.

## 25. Cache, refresh và stale reference

Ứng dụng có thể cache secret value để giảm latency và phụ thuộc provider. Cache tạo câu hỏi về thời gian sống, rotation, revocation và nơi lưu.

Thiết kế:

- Xác định TTL và refresh strategy theo loại secret.
- Không cache lâu hơn thời gian cho phép của credential.
- Xử lý version/alias change và invalidation.
- Không ghi cache xuống disk nếu không cần.
- Nếu cần disk cache, mã hóa và giới hạn permission/retention.
- Phân tách cache theo workload và tenant.
- Không chia sẻ cached value giữa identity khác nhau.
- Có hành vi rõ khi provider timeout hoặc rate limit.

Stale reference và stale value là hai vấn đề khác nhau. Reference có thể trỏ đúng secret nhưng cache giữ credential đã rotate; hoặc cache mới nhưng reference trỏ nhầm resource. Theo dõi cả version resolved và tuổi cache.

## 26. Provider outage, fallback và availability

Secret manager có thể bị outage, throttling, DNS failure hoặc authorization failure. Workload cần hành vi xác định khi không thể resolve secret.

Nguyên tắc:

- Xác định secret nào bắt buộc để khởi động và secret nào chỉ cần cho chức năng tùy chọn.
- Retry có backoff và jitter; tránh retry storm.
- Không fallback sang secret khác hoặc environment khác.
- Chỉ dùng cached credential theo TTL và policy đã xác định.
- Không ghi secret vào config tạm để né outage.
- Phân biệt lỗi authentication, authorization, not found, timeout và provider unavailable.
- Có alert cho resolution failure và cache age.
- Có runbook khôi phục và quy trình rotate sau sự cố.

Fail closed không có nghĩa mọi chức năng phải dừng ngay; cần xác định theo tác động. Tuy nhiên, không được tự động dùng credential rộng hơn hoặc credential của môi trường khác để duy trì availability.

## 27. Secret reference injection và configuration tampering

Attacker có thể thay reference trong file, environment, database, deployment manifest, CI variable hoặc remote config. Họ có thể chuyển ứng dụng sang secret của service khác hoặc trỏ tới một provider/endpoint giả.

Biện pháp:

- Bảo vệ source of truth và branch chứa config.
- Review reference changes như thay đổi IAM/resource access.
- Ký hoặc kiểm tra integrity của config artifact khi phù hợp.
- Dùng schema validation và allowlist provider/resource.
- Giới hạn quyền config writer tách khỏi quyền secret reader.
- Không cho client/user tự cung cấp secret path.
- Ghi audit actor, commit, deployment và resolved resource.
- Alert khi reference đổi environment, provider hoặc namespace.

Một reference hợp lệ về cú pháp vẫn có thể sai về ownership. Cần kiểm tra quan hệ giữa workload, secret owner, purpose và environment.

## 28. Logging, tracing và error handling

Resolution flow có thể tạo log từ application, SDK, sidecar, provider và CI. Log hữu ích để điều tra nhưng có thể tiết lộ secret value hoặc metadata nhạy cảm.

Nên ghi:

- Workload identity và application/environment.
- Provider/resource identifier đã được chuẩn hóa ở mức phù hợp.
- Version/stage được resolve.
- Timestamp, request ID và kết quả allow/deny.
- Cache hit/miss, refresh và latency.
- Actor hoặc change reference liên quan đến config update.
- Error category và provider request ID.

Không ghi secret value, token, private key, full connection string hoặc response body chứa secret. Tránh error message phản hồi raw provider payload. Với reference nhạy cảm, có thể hash hoặc mask một phần identifier trong log tập trung.

## 29. Audit và change management

Audit cần liên kết việc sửa reference với việc resolve và sử dụng secret.

Sự kiện nên theo dõi:

- Secret reference create/update/delete.
- Provider, namespace, path, key và version change.
- Identity/role grant, revoke và impersonation.
- Secret read/access, denied access và enumeration.
- Alias/stage move và version rotation.
- External secret sync và Kubernetes Secret update.
- Config deployment, rollback và emergency override.
- Secret manager policy, replication và retention change.
- Secret expiry, lease renewal và revoke.

Một thay đổi production reference nên có owner, purpose, ticket/approval, expected consumer, environment, rollback và verification. Quyền sửa reference không tự động bao gồm quyền đọc secret value.

## 30. Inventory cho secret reference

Inventory nên quản lý reference và quan hệ giữa workload, identity, provider và secret owner. Không lưu secret value trong inventory.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Reference ID, canonical path, provider | Nhận diện reference |
| Secret | Secret name, key, version/stage | Xác định resource |
| Ownership | Secret owner, consumer owner, contact | Giao trách nhiệm |
| Purpose | Database, API, signing, certificate | Giải thích nhu cầu |
| Environment | Account/project, namespace, region | Phân tách môi trường |
| Consumer | Application, job, Pod, pipeline | Xác định nơi sử dụng |
| Identity | Workload principal, role, audience | Kiểm soát quyền |
| Authorization | Allowed actions, resource scope | Xác minh least privilege |
| Resolution | Startup/runtime, SDK/agent/mount | Hiểu luồng resolve |
| Lifecycle | Rotation, TTL, expiry, cache policy | Quản lý vòng đời |
| Reliability | Provider dependency, fallback, refresh | Đánh giá availability |
| Governance | Approval, source config, audit reference | Truy vết thay đổi |
| Sensitivity | Metadata classification, disclosure level | Giới hạn visibility |
| Evidence | Last verified, observed_at, test date | Xác minh hiện trạng |

Ví dụ bản ghi:

```yaml
reference_id: orders-db-readonly
provider: approved-secret-manager
resource:
  path: platform/orders/prod/database/readonly
  key: password
  version_mode: provider-alias
consumer:
  application: orders-api
  environment: production
  owner: orders-platform
purpose: database_read_access
identity:
  principal: orders-api-workload
  auth_method: workload_identity
authorization:
  actions:
    - read
  scope: exact_secret_resource
resolution:
  mode: runtime_sdk
  cache_ttl_seconds: policy-defined
lifecycle:
  rotation_policy: managed
  review_date: recorded-in-evidence
governance:
  config_source: protected-deployment-config
  approval: required-for-reference-change
audit:
  provider_access_logging: enabled
```

Các giá trị chỉ minh họa. Không ghi secret value, token, private key hoặc raw credential vào inventory; chỉ lưu reference và metadata cần thiết.

## 31. Kiểm thử secret reference có phạm vi

Kiểm thử cần xác định provider, reference, workload identity, environment và thao tác được phép. Dùng secret canary không có quyền thực tế hoặc fixture trong vault thử nghiệm.

Kế hoạch nên ghi:

- Provider/account/project/namespace nằm trong scope.
- Reference ID và consumer cụ thể.
- Workload identity và quyền dự kiến.
- Environment và secret classification.
- Read-only access hoặc thay đổi thử nghiệm được phép.
- Version/alias, cache TTL và refresh behavior.
- Không đọc/copy secret production hoặc secret ngoài scope.
- Giới hạn request rate, thời gian và số lần resolve.
- Điều kiện dừng, owner, rollback và contact.
- Audit reference và cách lưu bằng chứng không chứa value.

Các bước xác minh an toàn:

1. Đối chiếu reference với inventory, owner, purpose và environment.
2. Kiểm tra parser/schema, canonicalization và provider allowlist.
3. Xác minh workload identity và resource-level authorization.
4. Thử denied access với identity không thuộc scope bằng secret canary.
5. Kiểm tra config writer không thể chuyển reference sang resource khác ngoài policy.
6. Xác minh secret value không xuất hiện trong log, command line, artifact hoặc cache.
7. Kiểm tra rotation/alias refresh và xử lý version cũ trong môi trường thử nghiệm.
8. Kiểm tra provider timeout, throttling và fallback behavior.
9. Xác minh file mount/environment permission và consumer reload.
10. Kiểm tra audit liên kết actor, reference, workload và version.
11. Sau khắc phục, lặp lại test và cập nhật inventory.

Không thử đọc secret production không thuộc scope, không thay alias production hoặc revoke credential thật trong bài kiểm thử thông thường. Dùng provider sandbox và canary secret không có quyền truy cập dữ liệu.

## 32. Ứng phó khi secret reference bị thay đổi hoặc resolve sai

Khi phát hiện workload đọc nhầm secret, reference bị sửa hoặc identity truy cập resource bất thường, cần xác định cả reference change và secret value có thể đã bị lộ.

Quy trình:

1. Xác định reference, provider, resource, version, consumer và thời điểm.
2. Bảo toàn config history, deployment record, provider audit và identity log.
3. Xác định actor đã sửa reference và workload nào đã resolve.
4. Ngăn lần resolve tiếp theo bằng cách rollback config hoặc disable reference theo runbook.
5. Thu hồi/rotate secret nếu value có thể đã bị truy cập trái phép.
6. Thu hồi token/session hoặc identity bị compromise.
7. Kiểm tra log, cache, environment, mounted file, artifact và downstream connection.
8. Xác định dữ liệu hoặc dịch vụ có thể bị truy cập bằng credential đó.
9. Khôi phục reference đã xác minh và kiểm tra authorization ở provider.
10. Rebuild/redeploy workload nếu runtime hoặc host có dấu hiệu bị compromise.
11. Cập nhật inventory, policy, alert và review quyền config writer.

Không chỉ sửa path về giá trị cũ nếu attacker vẫn kiểm soát config source hoặc alias. Cần xử lý identity, quyền sửa, cache và mọi nơi secret value có thể đã bị sao chép.

## 33. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên độ nhạy của secret, quyền workload, phạm vi consumer, khả năng thay reference và hành vi khi provider lỗi.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Sensitivity | Reference dẫn đến password thường, signing key hay admin credential? |
| Scope | Workload có thể đọc đúng một secret hay cả namespace/vault? |
| Identity | Identity có gắn riêng với workload và environment không? |
| Config integrity | Ai có thể sửa reference và có approval/audit không? |
| Resolution | Secret được lấy lúc deploy, startup hay runtime? |
| Version | Có pin version/alias và rotation behavior rõ không? |
| Exposure | Value có thể xuất hiện trong log, env, file, cache hoặc artifact không? |
| Availability | Provider outage, TTL và refresh được xử lý ra sao? |
| Tenant boundary | Có thể resolve secret của tenant/environment khác không? |
| Evidence | Có truy vết actor, reference, identity và version không? |

Các trường hợp thường cần ưu tiên cao:

- Resolver identity có quyền đọc toàn bộ vault hoặc nhiều tenant.
- Người sửa config có thể chuyển reference sang signing/admin secret.
- Dev/staging workload có thể resolve production reference.
- Secret value được inject vào log, command line hoặc artifact.
- Alias có thể bị đổi mà không audit hoặc approval.
- Credential dài hạn không có rotation hoặc expiry.
- Cache giữ secret đã revoke ngoài TTL cho phép.
- External secret integration có quyền cluster-wide không cần thiết.
- IaC state hoặc deployment output chứa secret value.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ reference có owner, purpose và consumer | Đo inventory coverage |
| Tỷ lệ workload dùng workload identity | Đo giảm credential tĩnh |
| Số principal có quyền đọc rộng hơn resource cần thiết | Theo dõi overprivilege |
| Tỷ lệ reference gắn đúng environment/tenant | Đo separation |
| Tỷ lệ secret có rotation/expiry policy | Đo lifecycle governance |
| Số reference change có approval và audit | Đo change control |
| Tỷ lệ consumer refresh sau rotation trong SLA | Đo rotation readiness |
| Số secret value xuất hiện trong log/artifact | Phát hiện exposure |
| Tỷ lệ provider access được gắn với workload identity | Đo traceability |
| Thời gian revoke/rotate sau incident | Đo containment |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá an toàn chỉ bằng số secret nằm trong vault; cần xét quyền resolve, nơi value được inject và cách consumer refresh.

## 34. Ví dụ thực hành: reference database credential cho service

Một service `orders-api` cần password read-only để truy cập database production. Ban đầu, password được lưu trong file `.env` của repository. Nhóm chuyển value sang secret manager và thêm reference trong deployment config. Trong lần review tiếp theo, họ phát hiện resolver dùng một service identity có quyền đọc toàn bộ vault, reference có alias `current`, và ứng dụng chỉ đọc secret khi startup nên không nhận credential mới sau rotation.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Resolver identity đọc toàn vault | Config substitution có thể lấy secret của service khác | Giới hạn quyền vào đúng resource |
| Alias `current` không có change alert | Có thể bị đổi âm thầm | Audit/approval và alert cho alias move |
| Ứng dụng chỉ resolve lúc startup | Credential cũ tiếp tục được dùng | Thiết kế refresh/restart có kiểm soát |
| `.env` cũ còn trong Git history | Credential có thể vẫn bị lộ | Rotate password và kiểm tra lịch sử/artifact |
| Không có owner/reference inventory | Khó xác định consumer khi rotation | Ghi owner, purpose, consumer và review date |

Nhóm thu hồi password cũ, cấp credential mới, giới hạn workload identity chỉ đọc secret cụ thể, chuyển sang runtime SDK, bổ sung refresh strategy và audit. Kiểm thử staging xác nhận identity khác bị từ chối, reference không thể đổi sang secret của service khác và rotation được nhận trong thời gian mục tiêu.

Ví dụ cho thấy việc chuyển secret value vào vault chỉ giải quyết một phần. Reference, identity, authorization, cache và consumer lifecycle cần được quản lý đồng bộ.

## 35. Sai lầm thường gặp

- **Coi reference là secret value:** đưa password vào field `secretRef` hoặc commit plaintext.
- **Coi reference hoàn toàn công khai:** để lộ path tiết lộ tenant, service và môi trường.
- **Dùng một resolver identity cho toàn hệ thống:** tăng blast radius và nguy cơ confused deputy.
- **Dựa vào path để enforce quyền:** tên có `prod` không thay thế IAM policy.
- **Cho user điều khiển secret path:** mở đường reference substitution.
- **Dùng alias không có audit:** khó xác định version thực tế workload đã dùng.
- **Pin version nhưng quên rotation:** workload tiếp tục dùng credential cũ.
- **Dùng latest mà không hiểu cache:** các replica có thể nhận version khác nhau.
- **Đưa secret vào command line hoặc debug log:** tạo thêm nơi rò rỉ.
- **Coi Base64 là encryption:** Kubernetes Secret cần encryption at rest và RBAC.
- **Cho external secret store dùng cluster-wide không giới hạn:** mở rộng quyền giữa namespace.
- **Giả định sensitive trong IaC không lưu state:** state có thể vẫn chứa secret value.
- **Không xử lý provider outage:** retry storm hoặc fallback sang credential sai.
- **Không cập nhật consumer inventory:** rotation có thể làm dịch vụ ngừng hoạt động.
- **Chỉ sửa reference sau incident:** quên rotate value và thu hồi identity đã bị lộ.

## 36. Checklist quản lý secret reference

- [ ] Secret value được lưu trong secret manager/vault hoặc cơ chế quản lý bí mật phù hợp.
- [ ] Reference và secret value được phân biệt trong schema, tài liệu và inventory.
- [ ] Reference có canonical form, provider, namespace, path, key và version rõ ràng.
- [ ] Reference không chứa secret value, token hoặc credential xác thực.
- [ ] Mỗi reference có owner, purpose, consumer và environment.
- [ ] Workload dùng identity riêng hoặc theo trust boundary rõ ràng.
- [ ] Authorization giới hạn theo resource/key và action tối thiểu.
- [ ] Dev, staging, production và tenant được phân tách bằng policy.
- [ ] Config writer không thể tùy ý chuyển reference sang resource ngoài scope.
- [ ] Parser validate scheme, path, key, version và canonicalization.
- [ ] Version/alias strategy và rotation behavior được xác định.
- [ ] Consumer refresh hoặc restart an toàn khi secret thay đổi.
- [ ] Dynamic credential có TTL, renewal và expiry handling.
- [ ] Environment, file mount, sidecar và cache có permission/retention phù hợp.
- [ ] Kubernetes Secret được bảo vệ bằng RBAC và encryption at rest.
- [ ] External secret integration có namespace/store scope và identity phù hợp.
- [ ] CI/CD và IaC không đưa secret value vào log, artifact hoặc state không bảo vệ.
- [ ] Provider outage, throttling và fallback được kiểm thử.
- [ ] Audit bao phủ reference change, identity, resolve, version và denied access.
- [ ] Secret value không xuất hiện trong command line, debug log hoặc telemetry.
- [ ] Có runbook revoke/rotate và xác định consumer khi reference sai.
- [ ] Kiểm thử dùng provider sandbox/canary, không đọc secret production ngoài scope.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Secret reference là một thành phần cấu hình có thể quyết định workload được tiếp cận bí mật nào. Khi tổ chức chuẩn hóa reference, gắn nó với workload identity và resource-level authorization, kiểm soát thay đổi, version, rotation, cache và quá trình inject, secret manager có thể cung cấp credential đúng phạm vi mà không biến cấu hình thành đường vòng vượt quyền hoặc làm lộ bí mật.
