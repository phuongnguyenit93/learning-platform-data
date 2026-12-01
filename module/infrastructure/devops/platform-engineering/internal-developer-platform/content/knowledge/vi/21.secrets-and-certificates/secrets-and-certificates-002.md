# Tích hợp kho bí mật và cung cấp tham chiếu an toàn cho ứng dụng

## 1. Bài toán: tự phục vụ tài nguyên nhưng không phân phát mật khẩu

**Internal Developer Platform (IDP)** trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** là sản phẩm nội bộ giúp developer tạo dịch vụ, cấp tài nguyên và triển khai bằng các **golden path**. Để những lộ trình đó hoạt động thật, ứng dụng cần truy cập database, queue, storage, API bên ngoài và đôi khi cần chứng chỉ TLS/mTLS. Đó cũng là lúc **quản lý bí mật** trở thành một phần thiết yếu của trải nghiệm tự phục vụ.

Xét một tác vụ: developer tạo HTTP API có PostgreSQL staging. Một trải nghiệm chưa tốt thường buộc họ tự tìm nơi lưu password, gửi ticket, copy credential vào biến CI, sửa manifest và kiểm thử thủ công. Cách làm này vừa chậm, vừa dễ đưa giá trị nhạy cảm vào repository, log, chat hoặc file cấu hình.

Một IDP hữu ích phải cho phép developer nói:

> Service **orders-api** tại **staging** cần quyền **đọc/ghi dữ liệu** vào database được cấp theo profile chuẩn; hãy thiết lập kết nối được quản lý và cho tôi biết khi nào ứng dụng dùng được.

Nền tảng có thể tự cấp tài nguyên, thiết lập **secret reference/binding**, xác minh identity, áp policy và cung cấp trạng thái. Developer **không cần xem hoặc vận chuyển plaintext password** qua catalog. Workload nhận credential từ một thành phần được ủy quyền, qua đường cấp phù hợp với runtime.

**Mục tiêu của bài:** thiết kế một luồng tích hợp giữa **self-service API, service catalog, secret manager/PKI, IAM và runtime** sao cho người dùng có thể tự tạo và vận hành dịch vụ nhưng vẫn bảo vệ secret ở tất cả các ranh giới tin cậy.

Sau bài này, người học có thể:

1. Xác định thành phần nào quản lý **giá trị bí mật, reference, binding, policy, identity và trạng thái**.
2. Thiết kế self-service API chỉ nhận **ý định và metadata cần thiết**, không nhận hay trả plaintext không cần thiết.
3. Lựa chọn giữa các cách cấp secret cho container, Kubernetes, VM và tác vụ batch.
4. Triển khai nguyên tắc **workload identity, least privilege, phân tách môi trường và authorization tại điểm cấp giá trị**.
5. Quản lý **version, rotation, lease, revocation, certificate renewal** cùng việc cập nhật của consumer.
6. Xác minh hành trình end-to-end, xử lý lỗi và đo chất lượng mà không đưa secret vào telemetry.
7. Phân tích trade-off và thiết kế pilot trước khi mở rộng trên nhiều đội.

## 2. Phân biệt secret value, reference, binding và hợp đồng sử dụng

Để không thiết kế sai ngay từ schema, cần phân biệt các lớp dữ liệu:

| Khái niệm | Định nghĩa | Ví dụ minh họa | Quy tắc thiết kế |
| --- | --- | --- | --- |
| **Secret value** | Giá trị có thể được dùng để xác thực, ký hoặc giải mã | Password, API token, private key | Chỉ lưu/cấp qua kho và đường runtime có quyền |
| **Logical secret reference** | Định danh ổn định, không có khả năng tự xác thực | orders-db-writer-staging | Không được là bearer credential |
| **Secret binding** | Quan hệ được kiểm soát giữa consumer, purpose, môi trường và nguồn secret | orders-api staging được phép lấy database-writer | Chỉ tạo/đổi khi identity và policy hợp lệ |
| **Physical locator** | Đường dẫn hoặc ID thật tại một backend | provider path/secret object ID | Có thể nhạy cảm; không cần phổ biến trong catalog |
| **Secret version** | Một phiên bản giá trị trong vòng đời | version-17 hoặc lease ID | Không đồng nghĩa bản đang được mọi consumer dùng |
| **Workload identity** | Danh tính đã xác thực của ứng dụng đang chạy | service account/token danh tính có scope | Kiểm tra tại thời điểm cấp bí mật |
| **Metadata vòng đời** | Tình trạng binding, rotation, expiry và owner | active, expiring, revoked | Chỉ hiển thị đúng scope, giữ nguồn tin cậy |
| **Credential policy** | Quy tắc ai được làm thao tác gì, ở đâu và khi nào | allow read đúng service/env/purpose | Thực thi phía backend và secret store |

Một **reference** có thể tồn tại trên catalog và trong manifest vì nó mô tả **cái cần sử dụng**, không phải **quyền được phép sử dụng**. Quan trọng: chỉ biết một chuỗi reference hoặc đoán được đường dẫn secret **không bao giờ** phải là điều kiện đủ để lấy giá trị.

### 2.1. Reference có thể có ích nhưng vẫn nhạy cảm

Tuy không chứa credential, alias và locator vẫn có thể lộ:

- Sự tồn tại của service, environment hoặc tenant nhạy cảm.
- Tên vendor, hệ thống thanh toán, người dùng hoặc loại dữ liệu.
- Cấu trúc đường dẫn/namespace của secret manager.
- Quy mô, topology hoặc môi trường production.

Vì thế cần phân biệt **metadata có thể xem rộng nội bộ**, **metadata chỉ owner/nhóm liên quan được xem**, và **metadata chuyên biệt cho vận hành**. Không mặc định tất cả reference đều phù hợp đưa vào full-text search công khai nội bộ.

### 2.2. Bí mật không nhất thiết là password tĩnh

Những dạng thông tin cần bảo vệ bao gồm:

- Database password hoặc tài khoản dịch vụ được cấp tĩnh.
- **Dynamic credential** có thời hạn hoặc lease, được sinh cho workload có quyền.
- Access token, API key, OAuth client secret và token cấp phiên.
- Khóa ký ứng dụng, khóa mã hóa đối xứng hoặc private key TLS/mTLS.
- Password bảo vệ keystore, certificate bundle chứa private key.
- Connection string có password, signed URL hoặc token nhúng trong query string.

Một **public certificate** không phải private key; nhưng metadata Subject Alternative Name (SAN), hostname hoặc chuỗi chứng chỉ nội bộ có thể phải hạn chế hiển thị. Với file PFX/PKCS#12 hoặc bundle chứa private key, phải xử lý như secret dù tên file có chữ “certificate”.

### 2.3. Định nghĩa kết quả dùng được

Một request cấp secret binding được xem là:

- **Accepted:** IDP đã nhận yêu cầu hợp lệ về định dạng, chưa bảo đảm thành công.
- **Configured:** reference/mapping đã được tạo, chưa chứng minh runtime đọc được.
- **Access verified:** đã xác minh đường cấp quyền và cách tiêu thụ trong scope thử nghiệm.
- **Application usable:** ứng dụng thực sự truy cập được phụ thuộc đúng quyền và hoàn tất kiểm tra phù hợp.

Vì vậy, **tạo record thành công không đồng nghĩa người dùng hoàn tất công việc**. Một workflow provisioning chỉ nên báo thành công theo JTBD sau khi điều kiện đầu cuối được xác minh.

## 3. Tách control plane và đường cấp giá trị bí mật

IDP thường có hai nhóm chức năng khác nhau:

- **Control plane:** nhận yêu cầu từ portal/CLI/API, xác thực người gửi, kiểm policy, ghi quan hệ service–secret, điều phối tạo/rotate/revoke và cung cấp trạng thái.
- **Secret delivery/runtime plane:** xác thực danh tính workload đang chạy, lấy/cấp giá trị bí mật qua kênh được kiểm soát, đáp ứng TTL và vòng đời credential.

**Service catalog** là lớp khám phá metadata, không phải đường trung chuyển plaintext. Thành phần provisioning có thể có quyền tạo một secret mới, nhưng không nên dùng quyền mạnh đó để đọc rồi trả giá trị cho bất kỳ ai biết request ID.

~~~mermaid
flowchart TB
    Dev[Developer: portal / CLI / API] -->|Ý định tạo hoặc liên kết credential| IDP[IDP control plane]
    Dev -->|Tra cứu metadata trong scope| CAT[Service catalog]
    IDP -->|Xác thực caller và policy| POL[IAM / Policy decision]
    IDP -->|Tạo hoặc quản lý binding theo policy| BIND[Secret binding registry]
    IDP -->|Yêu cầu lifecycle qua backend role| STORE[Secret manager / PKI]
    BIND -->|Alias, trạng thái và owner đã lọc| CAT
    APP[Ứng dụng với workload identity] -->|Chứng minh danh tính| RUNTIME[Runtime secret integration]
    RUNTIME -->|Xin đúng secret theo binding được phép| STORE
    STORE -->|Authorization hoặc policy guard| POL
    STORE -->|Giá trị cho consumer được phép| RUNTIME
    RUNTIME -->|Cấp giá trị trong boundary runtime| APP
    APP -->|Kết quả kiểm tra không chứa secret| STATUS[Workflow status / telemetry]
    IDP --> STATUS
    STATUS -->|Projection theo quyền| CAT
~~~

Sơ đồ có tính **khái niệm**: tùy sản phẩm, runtime có thể đọc trực tiếp từ secret manager, qua sidecar, agent, CSI driver hoặc secret được đồng bộ tạm thời vào một hệ thống phù hợp. Điều không thay đổi là **secret value không chảy sang catalog và không xuất hiện trong API self-service dành cho developer**.

### 3.1. Ranh giới trách nhiệm

| Thành phần | Nên sở hữu | Không nên thực hiện |
| --- | --- | --- |
| Portal/CLI | Khám phá, yêu cầu binding, tra cứu trạng thái và cách xử lý lỗi | Thu thập password hoặc hiển thị private key không cần thiết |
| IDP API/orchestrator | Kiểm tra quyền, tạo resource/binding, điều phối, retry và audit | Log provider response có credential, dùng role admin để trả plaintext |
| Binding registry | Ánh xạ service/environment/purpose tới nguồn được quản lý | Xem reference như quyền đọc bí mật |
| Service catalog | Service ID, owner, purpose, trạng thái, runbook được phân quyền | Lưu hoặc lập index secret value |
| Secret manager/KMS/PKI | Bảo quản, cấp, quản lý version/lease, rotation/revocation và audit | Tin caller chỉ vì biết locator |
| IAM/policy | Quyết định quyền trên principal, secret, action và context | Chỉ xét quyền ở giao diện web |
| Runtime integration | Lấy và đưa giá trị tới đúng consumer với phạm vi tối thiểu | Xuất secret vào logs, traces, metrics, debug endpoint |
| Service owner | Xác định nhu cầu và xác minh ứng dụng hoạt động | Mặc định xem được mọi secret của đội khác |

### 3.2. Vòng dữ liệu quan trọng

**Đường yêu cầu:** developer → IDP → policy → secret store/binding → trạng thái/metadata trả về.

**Đường sử dụng:** workload identity → runtime integration/secret store → authorized secret value → ứng dụng sử dụng credential.

**Đường giám sát:** hệ thống lấy secret/ứng dụng → chỉ báo kết quả đã lọc → event/metrics/audit → dashboard theo quyền.

Không tạo **đường tắt** từ catalog tới endpoint decrypt secret chỉ bằng cách thêm tham số truy vấn. Nếu tổ chức có tình huống con người được đọc secret, phải thiết kế **luồng truy cập chuyên biệt với chính sách, xác thực mạnh, audit và thời hạn** phù hợp, không coi đó là tính năng tìm kiếm catalog.

## 4. Thiết kế reference có thể duy trì qua thay đổi backend

Một reference tốt cần đủ ổn định để developer không phải sửa ứng dụng khi đổi provider, đồng thời đủ cụ thể để tránh dùng sai identity, môi trường hoặc mục đích.

### 4.1. Hợp đồng logic gợi ý

~~~yaml
# Schema minh họa của IDP, KHÔNG phải file cấu hình của một provider cụ thể.
api_version: idp.example/v1
kind: SecretBindingRequest
metadata:
  request_id: request-orders-db-staging-001
spec:
  service_id: orders-api
  environment: staging
  credential_purpose: database-write
  logical_alias: orders-db-writer
  consumer_identity_ref: workload-orders-staging
  source:
    mode: managed-by-platform
    resource_ref: database-orders-staging
  delivery:
    mechanism: workload-secret-integration
    refresh_policy: provider-managed
~~~

Đầu vào chỉ mô tả **service, purpose, môi trường, consumer và mục tiêu cấp phát**. Nó không yêu cầu developer điền password hoặc provider root token.

Trong triển khai thật, schema cần validate bắt buộc: service ID/owner đang hợp lệ, environment/profile đủ điều kiện, source resource thuộc đúng tổ chức, consumer identity được xác minh, scope không mở quá rộng, trường không được phép bị từ chối.

### 4.2. Logical binding và physical locator

| Trường | Vai trò | Khi đổi backend |
| --- | --- | --- |
| service_id | ID của workload sử dụng credential | Không đổi nếu cùng service |
| environment | staging, production… | Không trộn quyền giữa môi trường |
| credential_purpose | database-read, api-client, TLS-server… | Phải giữ ý nghĩa nghiệp vụ |
| logical_alias | Tên thân thiện có kiểm soát, duy trì trong hợp đồng | Nên giữ ổn định nếu nhu cầu không đổi |
| binding_id | Quan hệ owner + purpose + consumer | Có thể giữ qua chuyển provider |
| physical_locator | Nơi lưu thật, chỉ backend được biết | Được phép thay khi migration secret store |
| version/lease | Credential đang có hiệu lực hoặc được sử dụng | Theo cơ chế phiên bản và rotation |

Reference không nên chứa token, signed URL hoặc mật khẩu trong query string. Cũng không nên dùng tên quá tổng quát như “database-password” cho mọi service và môi trường; dễ nhầm hoặc map sai.

### 4.3. Một binding không nên được tự do trỏ sang secret bất kỳ

Nếu developer có quyền thay chuỗi reference nhưng backend lại dùng quyền quản trị để trả credential mà reference trỏ tới, một user có thể chuyển sang secret của đội khác: đây là dạng **confused-deputy**.

Tại thao tác tạo/sửa binding, kiểm tra:

1. Principal gửi yêu cầu có quyền quản lý **consumer service** không?
2. Resource/secret nguồn có cho phép **consumer đó** trong môi trường và purpose đó không?
3. Có giới hạn về team, namespace, tenant và phân loại dữ liệu không?
4. Thay đổi có tạo quyền mới cần approval hoặc review không?
5. Có audit, chống duplicate binding và cơ chế undo/rollback phù hợp không?

Tại thời điểm đọc secret, phải kiểm tra quyền **một lần nữa ở hệ thống thực sự cấp giá trị**, không chỉ dựa vào kết luận đã kiểm khi binding được tạo trước đó.

## 5. Lựa chọn cách tích hợp secret manager

Không có một provider hay kiến trúc tích hợp phù hợp mọi tổ chức. IDP có thể kết nối kho bí mật tập trung, dịch vụ cloud secret manager, hệ thống KMS/HSM, PKI hoặc các backend khác. Điều quan trọng là **có mô hình tin cậy và hợp đồng hoạt động rõ ràng**, không phải chỉ có một endpoint API.

### 5.1. Những năng lực cần đánh giá

| Tiêu chí | Câu hỏi thiết kế |
| --- | --- |
| **Authentication** | Workload có thể chứng minh danh tính mà không cần nhúng token tĩnh dài hạn không? |
| **Authorization** | Có kiểm soát đến mức secret, version, action, môi trường và identity không? |
| **Storage/protection** | Giá trị được mã hóa và quản lý khóa theo yêu cầu bảo vệ của tổ chức thế nào? |
| **Secret lifecycle** | Có hỗ trợ version, rotation, lease/TTL, revoke và audit không? |
| **Runtime integration** | Ứng dụng đọc qua SDK, agent, file mount, CSI, đồng bộ hoặc injection nào? |
| **Availability** | Độ trễ lấy bí mật, giới hạn tốc độ, sự cố vùng và hành vi khi kho không sẵn sàng ra sao? |
| **Multi-tenancy** | Có tách namespace/project/team và production khỏi staging rõ không? |
| **Audit/telemetry** | Có nhận biết access denied, rotation failed, client errors mà không log secret không? |
| **Data residency/compliance** | Vị trí lưu, retention, sao lưu, quy định và kiểm soát truy cập đáp ứng yêu cầu gì? |
| **Portability** | Khi đổi provider, những reference và API nào vẫn giữ ổn định? |
| **Cost/operations** | Mỗi lượt đọc, rotation, phân vùng và khả năng trực hỗ trợ tốn bao nhiêu? |

Một nhà cung cấp có API thuận tiện nhưng đòi mọi workload giữ admin token dùng chung không đáp ứng nguyên tắc quyền tối thiểu. Ngược lại, một hệ thống nhiều tính năng nhưng integration khiến developer phải tự tạo quá nhiều cấu hình cũng chưa đạt mục tiêu IDP.

### 5.2. Các kiểu backend và tác động

| Kiểu | Điểm mạnh thường gặp | Điều phải đánh giá |
| --- | --- | --- |
| **Central secret manager** | Quản lý credential, phiên bản và policy tập trung | Auth method, multi-tenant isolation, outage/capacity |
| **Cloud-managed secret store** | Tích hợp IAM, audit và dịch vụ nền tảng của nhà cung cấp | Ràng buộc provider, quyền cross-account, vùng và chi phí |
| **Dynamic credential backend** | Cấp credential ngắn hạn theo danh tính/purpose | Lease renewal/revocation, connection pool, backend availability |
| **PKI service/certificate issuer** | Phát hành, gia hạn và thu hồi certificate | Key custody, CA trust, SAN authorization, reload |
| **KMS/HSM** | Bảo vệ khóa và thực hiện thao tác mật mã có kiểm soát | Khóa có export được không, tích hợp crypto, giới hạn tác vụ |
| **Runtime-local secret projection** | Ứng dụng nhận file/key có lifecycle gần runtime | Isolation, refresh, quyền node/process và bản sao dữ liệu |

**KMS không mặc nhiên thay thế secret manager.** KMS thường quản lý và sử dụng khóa mật mã; secret manager quản trị credential/password/token và vòng đời của chúng. Tùy sản phẩm chúng có thể tích hợp sâu, nhưng cần xác định ai sở hữu secret, rotation và permission.

### 5.3. Adapter theo provider, hợp đồng IDP theo nhu cầu

Trong IDP, developer nên yêu cầu một **capability** như database credential hoặc API-client secret bằng service identity/purpose, không phải học đường dẫn và API riêng của từng backend. Control plane có thể triển khai adapter:

~~~mermaid
flowchart LR
    USER[Portal / CLI / workflow] --> CAP[IDP Secret Binding API]
    CAP --> VERIFY[Validate identity, owner, policy]
    VERIFY --> ROUTE[Provider adapter / binding registry]
    ROUTE --> A[Secret manager A]
    ROUTE --> B[Cloud secret store B]
    ROUTE --> C[PKI certificate service]
    ROUTE --> D[Dynamic credential issuer]
    CAP --> VIEW[Catalog status / audit reference]
~~~

Adapter che sự khác nhau về **quản lý metadata và orchestration**, nhưng **không được tự động chuẩn hóa bằng cách giải mã mọi secret rồi gửi qua một message bus chung**. Với đường lấy giá trị, mỗi provider/runtime integration phải xác minh đúng identity, authorization, kênh truyền và kiểm soát memory/cache.

**Không giả định tính năng tương đương hoàn toàn:** provider A có rotation theo version, provider B có lease, PKI có expiry/revocation. Hợp đồng có thể cung cấp các trạng thái chung như active, renewing, blocked, revoked nhưng vẫn phải diễn đạt chính xác khả năng và giới hạn từng loại credential.

### 5.4. Câu hỏi build, integrate hay mua

Trước khi xây adapter mới, thử xác định:

- Nhu cầu nào không được đáp ứng bằng integration đã hỗ trợ?
- Tác vụ lặp lại có cùng policy và metadata đủ để chuẩn hóa?
- Thay backend có làm gián đoạn consumer hoặc mất audit không?
- Ai chịu trách nhiệm kiểm thử phiên bản provider/API mới, hỗ trợ 24/7 nếu cần?
- Nếu adapter lỗi, hệ thống có biết liệu secret/binding đã được tạo hay chưa?

Xây một cổng quản lý secret mới nhưng không có owner vận hành, versioning, recovery và audit có thể làm tăng rủi ro so với tận dụng dịch vụ đã được duy trì.

## 6. Xác thực workload và cấp quyền tối thiểu

**Điểm mấu chốt:** ứng dụng cần lấy được bí mật mà **không phải khởi động bằng một bí mật dài hạn khác** được hardcode trong image hoặc repository.

### 6.1. Workload identity và chuỗi tin cậy

Một mô hình hợp lý:

1. Platform cấp danh tính workload có scope theo service, môi trường và runtime.
2. Runtime phát hành hoặc cung cấp bằng chứng danh tính đã được xác thực.
3. Secret manager/identity broker kiểm tra issuer, audience, subject, thời hạn, chữ ký và các điều kiện liên quan theo contract.
4. Policy map danh tính đã xác thực đến secret binding/purpose được phép.
5. Khi hợp lệ, runtime nhận **credential đúng scope và TTL**, qua kênh bảo vệ.

Ví dụ trên Kubernetes, danh tính có thể gắn với **ServiceAccount** và token được cung cấp với audience/expiration phù hợp. Trong môi trường cloud, identity có thể được liên kết với IAM role hoặc hệ thống liên kết danh tính. Trên VM, có thể sử dụng instance/workload identity hoặc agent attestation được thiết kế. **Không** chỉ tin một header do ứng dụng tự đặt tên service.

### 6.2. Điều kiện cho một policy đọc bí mật

~~~text
ALLOW READ secret_binding WHEN
  caller.identity_is_verified
  AND caller.kind == "workload"
  AND caller.service_id == binding.consumer_service
  AND caller.environment == binding.environment
  AND binding.status == "active"
  AND requested_action == "read"
  AND caller.purpose_is_authorized_for(binding.purpose)
  AND credential_version_is_allowed
  AND no_explicit_deny_is_active

OTHERWISE DENY, RETURN SAFE ERROR, AND AUDIT
~~~

Đây là **pseudocode để thiết kế**; không phải policy có thể nạp trực tiếp vào OPA, IAM hoặc secret manager. Trong hiện thực phải dùng **claims đã xác thực và được xác minh**, không dùng service_id do caller tùy ý nhập. Quyền đọc secret cần áp dụng **ở điểm cấp giá trị**, không chỉ khi đăng ký binding.

### 6.3. Quyền developer khác quyền workload

| Chủ thể | Có thể được phép | Không nên mặc định |
| --- | --- | --- |
| Developer thuộc đội orders | Xem binding metadata và yêu cầu cấp credential cho service mình | Đọc plaintext production secret |
| CI/CD deploy identity | Triển khai reference hoặc cấu hình runtime được phép | Đọc toàn bộ credential của các service cùng namespace |
| orders-api staging workload | Lấy database credential staging đúng purpose | Đọc payments-api hoặc production key |
| Platform operator | Xem trạng thái, audit và lỗi theo nhiệm vụ | Tự do xuất mọi private key |
| PKI controller | Cấp/gia hạn certificate đúng SAN và scope | Ký tùy ý danh tính ngoài policy |
| Break-glass responder | Thực hiện thao tác đặc biệt theo cơ chế khẩn cấp có kiểm soát | Truy cập không giới hạn, không thời hạn hoặc không audit |

Mọi thao tác quản trị như **create, bind, rotate, revoke** cần quyền riêng; quyền **view catalog metadata** không cấp ngầm quyền **read value**. Giới hạn identity theo service, environment, workload, action, resource và thời hạn.

### 6.4. Bảo vệ chống confused-deputy và đọc chéo tenant

Kiểm tra bất biến sau khi người dùng yêu cầu tạo binding:

| Bất biến | Cách kiểm tra |
| --- | --- |
| User quản lý được service đích | Ownership registry/authorization đáng tin |
| Secret nguồn được phép phục vụ workload đích | Policy phía secret store hoặc binding registry |
| Môi trường không bị trộn | Staging không đọc được production do contract và quyền |
| Purpose đúng | Read-only credential không bị thay bằng admin credential |
| Không vượt quyền do đổi alias | Kiểm create/update binding, không chỉ kiểm read |
| Có audit nguồn và đích | Ghi service, actor, action, decision, version, correlation ID, không giá trị |

Nếu control plane dùng quyền admin để tự xử lý mọi yêu cầu, nó phải **ủy quyền theo danh tính người gọi và đối tượng được phép**. Không được coi “API server có quyền lấy secret” là lý do để trả bí mật cho user không đủ quyền.

## 7. Thiết kế self-service API từ yêu cầu tới trạng thái dùng được

IDP thường có portal và CLI, nhưng nên thống nhất một **hợp đồng backend** để các kênh áp policy giống nhau, trả trạng thái nhất quán và có khả năng tự động hóa.

### 7.1. Ví dụ endpoint tạo binding

~~~http
POST /platform/v1/secret-bindings
Content-Type: application/json
Idempotency-Key: orders-db-writer-staging-001

{
  "service_id": "orders-api",
  "environment": "staging",
  "credential_purpose": "database-write",
  "resource_ref": "database-orders-staging",
  "consumer_identity_ref": "workload-orders-staging"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-sb-2804",
  "binding_id": "sb-orders-db-staging",
  "state": "accepted",
  "status_url": "/platform/v1/requests/req-sb-2804"
}
~~~

Đây là API **minh họa**, không phải endpoint đang tồn tại. Không có password trong request/response. Trong triển khai thực, cần kiểm tra authentication/authorization trước hoặc trong bước chấp nhận, quy định phản hồi khi không đủ quyền và không để status URL trở thành đường truy cập không có xác thực.

### 7.2. Mô hình trạng thái bất đồng bộ

~~~mermaid
stateDiagram-v2
    [*] --> accepted
    accepted --> validating
    validating --> denied: sai quyền / policy
    validating --> provisioning: đủ điều kiện
    validating --> blocked: thiếu dữ liệu hoặc quota
    blocked --> validating: điều kiện đã sửa
    provisioning --> binding_configured
    provisioning --> reconciling: timeout / trạng thái không chắc chắn
    reconciling --> provisioning: chưa hoàn tất, retry an toàn
    reconciling --> binding_configured: tài nguyên đã tồn tại
    binding_configured --> verifying
    verifying --> usable: workload truy cập phù hợp
    verifying --> failed: không đạt / hết hạn xử lý
    provisioning --> failed: lỗi không khắc phục được
    usable --> [*]
    denied --> [*]
    failed --> [*]
~~~

Trạng thái phải phản ánh **điều đã xác nhận**, không phải mong muốn của workflow. Nếu engine bị timeout sau lệnh tạo, phải kiểm tra inventory/provider request ID trước khi gửi lại lệnh tạo để tránh nhân bản credential hoặc tài nguyên.

### 7.3. Phân biệt ba kết quả

| Trạng thái | Ý nghĩa đúng | Không được kết luận |
| --- | --- | --- |
| **accepted** | Nhận yêu cầu | Bí mật đã tạo hoặc workload có thể dùng |
| **binding_configured** | Mapping và policy đã được thiết lập theo hợp đồng | Consumer đã nhận version hợp lệ |
| **usable/access_verified** | Kiểm tra phù hợp xác nhận consumer có thể truy cập và dùng | Không còn khả năng lỗi ứng dụng/nghiệp vụ trong tương lai |

**Policy denied** có thể là **thành công của kiểm soát**, nhưng không phải thành công của JTBD “ứng dụng có database”. Báo riêng policy outcome và task completion.

### 7.4. Những điều một API nghiêm túc phải hỗ trợ

- **Idempotency:** cùng yêu cầu hợp lệ không tạo trùng binding ngoài ý muốn.
- **Resource ownership:** service và source resource được xác minh qua nguồn tin cậy.
- **Scoped authorization:** create/update/delete khác với read-value.
- **Status discovery:** request ID và status có kiểm soát truy cập.
- **Safe errors:** reason code, hướng sửa, support owner và correlation ID; không trả raw provider response chứa credentials.
- **Audit:** người gọi, hành động, đối tượng, quyết định, thời gian và kết quả, có chính sách giảm dữ liệu nhạy cảm.
- **Concurrency:** xử lý hai yêu cầu thay đổi cùng binding mà không mất cập nhật hay xuất version sai.
- **Lifecycle:** revoke/delete và cleanup phải tôn trọng consumer, retention và policy.
- **Asynchronous verification:** không phát kết quả “usable” cho mọi request chỉ vì backend operation hoàn tất.

### 7.5. Một request ID không phải quyền đọc secret

Reference ID, request ID và correlation ID là **định danh**, không được thiết kế như signed URL hoặc bearer token. API tra cứu trạng thái phải kiểm tra người gọi; ID có thể bị suy đoán hoặc rò qua ticket/log. Nếu người dùng không có quyền biết một secret nhạy cảm có tồn tại hay không, phản hồi lỗi phải tránh tiết lộ sự tồn tại qua enumeration.

## 8. Các cách cung cấp bí mật cho ứng dụng ở runtime

Không có phương pháp delivery nào xóa bỏ hoàn toàn rủi ro: cuối cùng ứng dụng phải sử dụng credential hoặc một thao tác mật mã có quyền. Lựa chọn tốt là cách **giới hạn số bản sao, quyền đọc, thời gian tồn tại của giá trị và nỗ lực vận hành** phù hợp workload.

### 8.1. So sánh những cơ chế phổ biến

| Cơ chế | Cách hoạt động | Ưu điểm | Rủi ro/giới hạn cần quản lý |
| --- | --- | --- | --- |
| **SDK/API trực tiếp** | Ứng dụng xác thực bằng workload identity rồi yêu cầu secret | Có thể refresh theo phiên, kiểm soát lấy secret tại lúc dùng | App phải xử lý lỗi mạng, TTL, cache, rate limit và auth |
| **Agent/sidecar** | Thành phần gần ứng dụng lấy/renew rồi cung cấp qua kênh nội bộ | Tập trung cơ chế auth/rotation, giảm code ứng dụng | Sidecar hoặc socket/file có thể lộ qua quyền runtime không chặt |
| **File/volume mount** | Credential được ghi vào file có quyền hạn chế cho container | Tránh lộ ở manifest/CLI nếu cấp đúng | Quyền file, volume, node, refresh và cách app reload |
| **Secrets Store CSI** | CSI driver/provider mount secret từ store được hỗ trợ vào Pod | Giảm cấu hình custom của ứng dụng Kubernetes | Phải cấu hình identity/RBAC; rotation và sync tùy provider/driver |
| **Operator đồng bộ sang Kubernetes Secret** | Controller đọc store và tạo/update Kubernetes Secret | Tương thích workload dùng secretKeyRef/volume chuẩn | Tạo **bản sao bí mật trong Kubernetes**; phải bảo vệ API/RBAC/etcd/node |
| **Environment variable injection** | Secret được đưa vào biến môi trường lúc process start | Đơn giản với thư viện legacy | Biến có thể xuất hiện trong crash dump/debug/process, thường không tự refresh |
| **App nhận credential động theo lease** | Issuer cấp quyền truy cập ngắn hạn rồi renew/revoke | Hạn chế vòng đời credential, giảm phụ thuộc password tĩnh | Khó khăn với connection pool, lease expiry, clock skew và outage |

**Quan trọng:** “dùng Kubernetes Secret” không có nghĩa giá trị ở ngoài Kubernetes. Secret object là một bản sao cần bảo vệ bằng RBAC, encryption at rest theo cấu hình hệ thống, quyền node/container và chính sách backup. **Base64 trong trường data không phải mã hóa bảo mật**.

### 8.2. Chọn theo điều kiện của ứng dụng

| Điều kiện | Ưu tiên đánh giá |
| --- | --- |
| Ứng dụng hỗ trợ SDK/token exchange và refresh | Lấy trực tiếp theo workload identity hoặc agent được hỗ trợ |
| Ứng dụng chỉ đọc file key/cert | File/CSI mount với quyền, refresh, reload được kiểm chứng |
| Ứng dụng legacy chỉ đọc env khi start | Injection có kiểm soát và cơ chế restart/rollout khi rotate |
| Không cho phép plaintext private key rời HSM | Crypto API hoặc key operation trong HSM/KMS thay vì export key |
| Nhiều Pod chạy trên Kubernetes | CSI/operator có policy nhất quán, cần kiểm node/namespace và rotation |
| Job batch ngắn hạn | Credential có TTL phù hợp thời lượng, xử lý expiry giữa job |
| Workload production quan trọng | Đường cache/refresh/failure phù hợp độ tin cậy và threat model |

Không chọn phương pháp chỉ vì “ít YAML”. Một integration có manifest ngắn nhưng buộc gắn một shared admin token cho mọi Pod thường gây rủi ro lớn hơn phương pháp yêu cầu cấu hình ban đầu kỹ hơn nhưng có workload identity đúng scope.

### 8.3. Cân nhắc bản sao và phạm vi quyền

Mỗi bước **sync, render, export, mount, inject** có thể tạo thêm bản sao bí mật. Với mỗi bản sao, hãy hỏi:

1. Ai là người/process có thể đọc?
2. Nó tồn tại ở memory, file, environment, Kubernetes API, node hay snapshot?
3. Có encryption at rest/in transit thích hợp không?
4. TTL, rotation và revoke tác động tới bản sao thế nào?
5. Khi Pod, node, job hoặc user bị xóa thì bản sao được xử lý ra sao?
6. Có thể lộ qua debug endpoint, crash dump, log, support bundle hoặc backups không?

Một số đường delivery chấp nhận **secret tồn tại trong memory của ứng dụng** vì app cần xác thực tới database. Mục tiêu không phải tuyên bố “không có plaintext ở đâu”, mà là **chỉ cho plaintext tồn tại trong boundary cần thiết, hạn chế truy cập và vòng đời**.

### 8.4. Refresh không phải cùng chuyện với rotation

**Rotation** tạo/chuyển sang credential hoặc certificate mới và xử lý cái cũ. **Refresh** là cách consumer cập nhật bản đang sử dụng. Secret manager báo đã rotate không chứng minh workload đang dùng version mới.

Chẳng hạn:

- File mount có thể được cập nhật nhưng ứng dụng chỉ đọc một lần khi khởi động.
- Env var thường giữ giá trị tại thời điểm process start.
- SDK có thể có cache riêng và chỉ refresh khi TTL hết.
- Sidecar có thể renew token đúng nhưng ứng dụng dùng connection pool được tạo trước đó.

Tiêu chí hoàn tất phải kiểm tra **consumer đã chấp nhận phiên bản hợp lệ**, không chỉ nhìn trạng thái backend.

## 9. Kubernetes: tham chiếu vào credential mà không nhúng giá trị vào manifest

Ví dụ trong mục này được viết để hiểu cơ chế và **không phải deployment production hoàn chỉnh**. Đừng chạy nguyên mẫu khi chưa có service account, secret store, namespace, admission policy, network policy và quyền phù hợp.

### 9.1. Mẫu tối thiểu với Kubernetes Secret reference

Ứng dụng có thể lấy password từ một **Kubernetes Secret đã được cấp bởi workflow phù hợp** mà manifest Deployment không chứa plaintext:

~~~yaml
# Manifest minh họa: Kubernetes Secret orders-db-credentials đã được quản lý riêng.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.invalid/orders-api:v1
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
~~~

**Ý nghĩa:** file manifest chỉ nói **tham chiếu tới object/key**, không mang password. **Giới hạn:** giá trị thật tồn tại trong Kubernetes Secret và được cấp vào env; process thường phải khởi động lại để lấy giá trị mới. Ví dụ chưa cấu hình probes, resource requests/limits, network policy, logging hay vòng đời xoay vòng.

Nếu biến DB_PASSWORD bị in ra stderr hoặc đưa vào trace, việc không ghi plaintext trong YAML **không còn giúp bảo vệ dữ liệu đó tại log**. Nền tảng vẫn phải có secret scanning, logging standards và kiểm soát debug.

### 9.2. Mẫu CSI file mount theo provider được hỗ trợ

Khi dùng Secrets Store CSI, Pod có thể mount một volume từ CSI driver. Nội dung dưới đây minh họa **phần workload**; đối tượng cấu hình provider riêng cần có thật và đúng quyền:

~~~yaml
# Ví dụ cấu trúc Pod sử dụng CSI mount, không phải hệ thống hoàn chỉnh.
apiVersion: v1
kind: Pod
metadata:
  name: orders-app
  namespace: orders-staging
spec:
  serviceAccountName: orders-api
  containers:
    - name: app
      image: registry.example.invalid/orders-api:v1
      volumeMounts:
        - name: credentials
          mountPath: /var/run/app-secrets
          readOnly: true
  volumes:
    - name: credentials
      csi:
        driver: secrets-store.csi.k8s.io
        readOnly: true
        volumeAttributes:
          secretProviderClass: orders-staging-provider
~~~

**Điều kiện tiên quyết:** CSI driver và provider tương thích, một SecretProviderClass hợp lệ, credential binding đúng scope, identity của service account và chính sách runtime/node. Tên file được mount, định dạng và cách rotate phụ thuộc cấu hình provider; **không tự suy ra file sẽ tự cập nhật hoặc ứng dụng tự reload**.

Khi dùng CSI, vẫn cần kiểm tra:

- Pod identity nào có thể yêu cầu secret.
- Mount path và permission nào được trao.
- Quyền read vào container/node khác có bị hạn chế không.
- Cơ chế cập nhật nội dung khi rotate và ứng dụng nhận biết đổi phiên bản như thế nào.
- Sự cố provider hoặc CSI driver ảnh hưởng tới startup/mount và khôi phục ra sao.
- Có tạo bản sao Kubernetes Secret khi bật cơ chế sync hay không.

### 9.3. Operator đồng bộ sang Kubernetes Secret

Một số hệ thống cung cấp controller kiểu **External Secrets Operator**, với cách khai báo ánh xạ từ secret backend đến Kubernetes Secret. Khái niệm minh họa:

~~~yaml
# Định dạng ví dụ có tính minh họa. Cần điều chỉnh theo CRD/version triển khai.
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-db-credentials
  namespace: orders-staging
spec:
  refreshInterval: 1h
  secretStoreRef:
    kind: SecretStore
    name: team-secret-store
  target:
    name: orders-db-credentials
  data:
    - secretKey: password
      remoteRef:
        key: orders/staging/database
        property: password
~~~

**Không coi snippet này là cấu hình production đã được kiểm chứng**: CRD, schema, version và auth provider tùy bản cài đặt. RemoteRef là **đường dẫn backend có thể nhạy cảm** và thường không phù hợp đưa vào catalog phổ biến. Hãy đặt mapping vật lý trong phạm vi dành cho controller với quyền phù hợp và giữ alias logic ổn định ở lớp IDP.

Operator kiểu này **sao chép giá trị vào Kubernetes Secret**: cần xem RBAC, quyền namespace, mã hóa dữ liệu at rest, backup, secrets admission, side effects khi xóa/sync và quyền của controller. Chu kỳ refresh không đảm bảo ứng dụng đọc env var nhận được giá trị mới; cần điều phối rollout/reload nếu có rotation.

### 9.4. Cẩn thận với Secret object, không chỉ YAML

Để đánh giá mô hình, hỏi:

- Ai có quyền **get/list/watch secrets** trong namespace?
- Người quản lý Deployment có thể sửa Pod để mount Secret mà họ không được xem qua API không? Admission và quyền tạo Pod đã được kiểm soát?
- Node-level access và debug/exec có thể đọc file hoặc env trong container không?
- Có giới hạn việc workload mount Secret từ namespace khác theo chính sách không?
- Có controller/backup/export nào tạo thêm bản sao?
- Khi service account bị thu hồi hoặc Pod bị xóa, những dữ liệu đã cấp còn tồn tại nơi nào?

**Không dựa duy nhất vào tên namespace hoặc một rule UI** để bảo đảm isolation. Kubernetes Secret không phải secret manager đa tenant mặc định; cấu hình RBAC, admission, encryption, controller identity và runtime security phải được xét cùng nhau.

## 10. Secret động và lease: giảm vòng đời nhưng tăng trách nhiệm vận hành

Thay vì cấp một database password chung lâu dài, một số secret manager có thể phát hành **credential động** cho một database role được phép, với **thời gian sống (TTL)** và **lease**. Giá trị an toàn là hạn chế thời gian và phạm vi credential bị lộ; chi phí là cần điều phối renewal, revocation và trạng thái kết nối.

### 10.1. Luồng credential động

~~~mermaid
sequenceDiagram
    participant App as Workload
    participant Broker as Identity / Secret broker
    participant DB as Database credential backend
    App->>Broker: Authenticate workload and request database-write
    Broker->>Broker: Check service, env, role and policy
    Broker->>DB: Issue short-lived credential
    DB-->>Broker: Scoped credential + lease metadata
    Broker-->>App: Credential over authorized channel
    App->>DB: Connect with issued credential
    Note over App,Broker: Application must renew or obtain new credential before expiry
    App->>Broker: Renew lease / re-authenticate as supported
    Broker->>Broker: Validate lease and policy
    Broker-->>App: Renewal result or replacement requirement
~~~

Đây là luồng khái niệm. Một provider có thể phát hành credential và quản lý lease trực tiếp, provider khác yêu cầu ứng dụng tự lấy token mới; **không giả định mọi credential đều gia hạn được**.

### 10.2. Những trường cần theo dõi, không chứa value

| Metadata lease | Công dụng |
| --- | --- |
| lease_id (hạn chế truy cập) | Điều tra và revoke theo cơ chế backend |
| issued_at, expires_at | Lập kế hoạch refresh |
| renewable | Biết có thể gia hạn hay phải lấy mới |
| consumer service/environment | Đối chiếu quyền và blast radius |
| source/binding ID | Theo dõi contract và owner |
| last_renewal_result | Điều tra sự cố không cần đọc password |

**Lease ID có thể là dữ liệu nhạy cảm** hoặc thậm chí có quyền trong một số hệ thống; không mặc định xuất nó lên catalog rộng. Có thể hiển thị “credential expiring” và correlation ID cho owner thay vì lease locator thật.

### 10.3. Thời gian sống và connection pool

Trong database access, việc cấp credential mới chưa bảo đảm tất cả kết nối sử dụng credential mới:

1. Ứng dụng có thể giữ connection pool hiện hữu.
2. Server có thể tiếp tục chấp nhận kết nối đã xác thực sau khi credential hết hạn, nhưng hành vi phụ thuộc engine và cơ chế revoke.
3. Reconnect có thể thất bại nếu app vẫn dùng credential cũ.
4. Lấy credential mới cho mọi request gây tải lớn lên issuer và database.

Thiết kế nên xác định **lúc refresh, backoff, cache TTL, pool recycle, grace period (nếu được phép) và điều kiện fail closed**. Kiểm thử trong môi trường giống production hơn chỉ thử “có thể lấy secret mới”.

### 10.4. Quy tắc khi issuer không sẵn sàng

Các lựa chọn không thể dùng một chính sách chung:

- **Cache trong memory cho credential còn hiệu lực:** có thể phù hợp với một số workload; bảo vệ memory và TTL.
- **Continue existing connection:** có thể tạm chấp nhận nếu policy và loại credential cho phép; cần hiểu lúc reconnect.
- **Fail closed:** khi không thể xác minh quyền/credential và không có cơ chế offline được phê duyệt.
- **Controlled recovery:** theo incident response, owner có thẩm quyền, audit và giới hạn thời gian.

**Không fallback bằng cách ghi plaintext vào catalog, thêm hardcoded backup password hoặc tắt policy** chỉ để tránh lỗi. Khả năng chịu sự cố phải được thiết kế và thử từ trước, tương xứng yêu cầu độ tin cậy.

## 11. Rotation, revoke và chuyển version an toàn

**Rotation** là một quy trình phân phối và xác minh, không chỉ tạo ra một chuỗi mới trong backend. Với secret tĩnh, dynamic credential hoặc certificate, cần theo dõi cả **issuer, đường delivery và consumer**.

### 11.1. Chu trình chuẩn

~~~mermaid
flowchart TD
    A[Đến hạn hoặc yêu cầu rotation] --> B[Kiểm tra owner, policy và danh sách consumer]
    B --> C[Tạo/issue version mới trong secret store hoặc PKI]
    C --> D[Phân phối qua binding và runtime integration]
    D --> E[Consumer reload/reconnect/rollout theo cơ chế]
    E --> F{Application và guardrail đạt?}
    F -->|Không| G[Dừng / điều tra / khôi phục theo kế hoạch]
    G --> E
    F -->|Có| H[Revoke/retire version cũ khi an toàn]
    H --> I[Audit + cập nhật trạng thái lifecycle]
    I --> J[Thông báo kết quả cho service owner]
~~~

Các bước có thể cần thay đổi thứ tự theo loại credential và chính sách. Đặc biệt khi **credential đã bị lộ**, không nhất thiết được phép duy trì version cũ trong giai đoạn overlap; ưu tiên kiểm soát sự cố và giảm tác động phơi lộ.

### 11.2. Cơ chế chuyển version khác nhau

| Cơ chế | Khi phù hợp | Điểm phải xác minh |
| --- | --- | --- |
| **Dual credential/overlap** | Backend cho phép version mới và cũ hoạt động đồng thời trong thời gian giới hạn | Không dùng old credential quá lâu; revoke đúng thời điểm |
| **Single active credential** | Hệ thống chỉ cho một password/key tại một thời điểm | Cutover và reconnect an toàn, điều kiện khôi phục |
| **Short-lived lease** | Credential có TTL và renew/reissue | Consumer được refresh trước expiry, revoke đúng scope |
| **TLS certificate renewal** | Service cần certificate mới mà vẫn giữ kết nối tin cậy | Key/chain/SAN đúng, endpoint đổi thành công, mTLS client chấp nhận |
| **KMS/HSM key rotation** | Hệ thống quản lý key cryptographic | Tương thích dữ liệu đã mã hóa, key versioning và decrypt policy |

Không đưa ra đảm bảo “zero downtime” nếu chưa kiểm soát workload, client, session, store semantics và sự cố khi chuyển.

### 11.3. Tách các trạng thái rotation

- **scheduled:** có kế hoạch và owner.
- **issued:** backend đã tạo hoặc cấp version mới.
- **distributed:** đường delivery được cập nhật.
- **consumer_verified:** ứng dụng đã chứng minh dùng version mới và hoạt động đúng.
- **old_version_revoked:** version cũ bị vô hiệu hóa theo kế hoạch.
- **completed:** tất cả điều kiện trong scope đã đạt và được audit.
- **blocked/failed:** có lý do, người chịu trách nhiệm và đường khôi phục.

Trạng thái **issued** không được biến thành **completed** trong catalog. Nếu chỉ một phần replica hoặc một job batch chưa cập nhật, phải hiển thị **partial/in-progress** và không bỏ qua rủi ro.

### 11.4. Thu hồi khi service ngừng hoạt động

Quy trình retirement nên kiểm tra:

1. Service và consumer thật sự không còn cần binding.
2. Có dữ liệu, connection hoặc batch job cần hoàn tất theo chính sách không?
3. Những identity/role nào phải thu hồi hoặc bị bỏ orphan?
4. Secret version, lease, Kubernetes Secret copy, runtime cache và volume có được xử lý đúng không?
5. Audit/retention có yêu cầu giữ lại metadata hoặc bằng chứng nào không?
6. Catalog có cập nhật trạng thái đã thu hồi thay vì xóa không dấu vết không?

**Xóa catalog entry** không tự revoke token/password ngoài secret manager. Ngược lại, revoke secret mà không tìm consumer có thể gây outage.

## 12. Tích hợp chứng chỉ, PKI và khóa riêng cho TLS/mTLS

Khi golden path tạo một API có ingress TLS hoặc service-to-service mTLS, IDP cần kết nối hệ thống **certificate issuance/renewal** tương tự secret manager. Nhưng certificate có đặc điểm riêng: **danh tính trong SAN, chuỗi tin cậy, khóa riêng và sự chấp nhận của các client**.

### 12.1. Phân biệt tài sản

| Tài sản | Bí mật hay metadata? | Lưu/hiển thị ở đâu? |
| --- | --- | --- |
| Public leaf certificate | Không chứa private key, nhưng có metadata danh tính | Có thể được phân phối đúng mục đích; hạn chế SAN nếu nhạy cảm |
| Public certificate chain | Thành phần công khai để kiểm tra trust | Runtime/client hoặc endpoint theo policy |
| Private key TLS/mTLS | **Secret** | Keystore/secret manager/HSM hoặc runtime boundary phù hợp |
| CA signing key | **Secret đặc biệt quan trọng** | HSM/CA được quản lý, quyền cực hẹp |
| Keystore password | **Secret** | Secret store, không ở catalog |
| Certificate alias, serial, expiry, renewal state | Metadata có thể hạn chế | Catalog projection theo quyền |
| Enrollment credential hoặc token gọi CA | **Secret** | Không được nhúng trong template/portal |

**Không nhầm file certificate với private key**: một PEM chỉ có public certificate khác với bundle chứa đoạn private key. PKCS#12/PFX có thể chứa private key dù được gọi là “certificate file”.

### 12.2. Hành trình cấp certificate theo service identity

1. Service owner yêu cầu binding TLS/mTLS cho endpoint hoặc workload được kiểm soát.
2. IDP xác minh ai có quyền yêu cầu, tên miền/SAN nào được phép, mục đích certificate và môi trường.
3. PKI/CA cấp certificate qua cơ chế được phê duyệt; private key được sinh/lưu tại boundary phù hợp, có thể **không export** nếu dùng HSM/keystore.
4. Runtime nhận private key/certificate bằng delivery path được bảo vệ.
5. Certificate được cấu hình tại ingress, workload hoặc proxy; hệ thống kiểm tra TLS handshake, hostname/trust chain và health.
6. Catalog nhận **binding alias, issuer/expiry trạng thái và đường hỗ trợ**, không raw private key.
7. Renewal controller theo dõi lịch, phát hành bản mới và xác minh việc consumer đã sử dụng trước khi kết luận hoàn tất.

Với mTLS, cần xác minh **cả client và server identity**. Một certificate hợp lệ về chữ ký nhưng cấp sai SAN/subject hoặc trust policy vẫn có thể là lỗi nghiêm trọng.

### 12.3. Kiểm thử TLS có ý nghĩa

| Điều kiện | Vì sao cần |
| --- | --- |
| Certificate và private key khớp | Tránh cấu hình không thể bắt tay hoặc key sai |
| Certificate còn hiệu lực theo thời gian | Tránh lỗi expiry/not-yet-valid |
| SAN khớp endpoint hoặc identity mong đợi | Chống cấp/triển khai sai danh tính |
| Chain và trust policy đúng | Client có thể xác thực đầu kia |
| Runtime thực sự trình bày certificate mới | Backend “issued” không đồng nghĩa đã rollout |
| Các replica/endpoint liên quan đã cập nhật | Tránh lỗi ngẫu nhiên theo traffic |
| Quy trình cảnh báo renewal failure hoạt động | Không chờ certificate hết hạn mới phát hiện |
| Thu hồi/retirement có quy trình | Giảm việc dùng key đã mất quyền |

Với public certificate hoặc fingerprint có thể ghi vào hệ thống quản lý, vẫn phải xem **metadata danh tính** có phù hợp quyền của người dùng catalog. **Private key và enrollment token** không được đi qua search index, API response hoặc audit event.

### 12.4. KMS/HSM: dùng khóa mà không nhất thiết xuất khóa

Đối với khóa ký hoặc khóa mã hóa, có tình huống ứng dụng có thể gọi **crypto operation** (ký, giải mã, tạo data key theo chính sách) tại KMS/HSM mà không bao giờ nhận private key. Đây có thể là mô hình tốt hơn việc mount private key tới mọi Pod.

Tuy nhiên, người được phép gọi ký/giải mã cũng đang có **quyền nhạy cảm**. Phải kiểm soát action, key purpose, input/output, quota, rate limit, audit, vòng đời phiên bản khóa và lạm dụng; “key không export được” không có nghĩa thao tác mật mã không thể bị dùng sai.

## 13. Thiết kế hành vi khi lỗi: an toàn và có thể phục hồi

Secret manager có thể gặp timeout, policy có thể thay đổi, credential có thể hết hạn hoặc workload identity có thể mất hiệu lực. Một sản phẩm IDP chỉ hiển thị “Secret error” mà không có hướng điều tra sẽ buộc developer tìm chuyên gia.

### 13.1. Ma trận failure mode

| Sự cố | Người dùng hoặc workload nhìn thấy | Trách nhiệm khắc phục |
| --- | --- | --- |
| Không tìm thấy binding | Alias không được cấu hình hoặc bị thu hồi; mã lỗi an toàn | Service owner đối chiếu scope, platform kiểm registry |
| Access denied | Danh tính không đủ quyền trong đúng environment | Kiểm identity, policy, ownership; không in giá trị |
| Token workload hết hạn | Lấy secret thất bại dù binding tồn tại | Runtime auth/refresh và identity provider |
| Secret manager timeout | Request pending/failed, không biết đã tạo xong chưa | Reconcile bằng request ID, retry an toàn |
| Rate limit hoặc quota backend | Cấp/renew bị trì hoãn | Backoff, queue, điều chỉnh capacity và SLO |
| Credential revoked | Consumer không được phép dùng version cũ | Rotate/re-issue theo policy, đánh giá incident |
| CSI mount failure | Pod không khởi động hoặc file không sẵn sàng | Driver/provider, node/network và auth |
| Secret đồng bộ xong nhưng app chưa reload | Consumer còn dùng version cũ | Quy trình rollout/reload theo runtime |
| Certificate renewal failed | Cảnh báo hết hạn hoặc TLS handshake lỗi | PKI owner, app owner và on-call |
| Metadata stale | Catalog báo healthy nhưng thực tế access lỗi | Reconcile, trạng thái unknown/out_of_sync |
| Provider không sẵn sàng kéo dài | Startup/renewal bị ảnh hưởng | Kế hoạch DR, cache/TTL đã duyệt, hỗ trợ |

Phân biệt **lỗi ở nguồn secret, lỗi identity/policy, lỗi delivery và lỗi ứng dụng**. Chúng có remediation khác nhau; đừng yêu cầu developer “tạo password mới” mỗi khi một Pod bị chặn network.

### 13.2. Fail closed và tính sẵn sàng

**Fail closed** nghĩa là khi không thể xác minh quyền, hệ thống không cấp secret mới cho chủ thể chưa được phép. Đây là ràng buộc bảo mật. Nhưng đối với một service cần độ sẵn sàng cao, vẫn phải dự tính:

- Token/credential còn hiệu lực có thể được cache trong phạm vi và TTL được phê duyệt hay không.
- Một kết nối đã được xác thực có được tiếp tục sử dụng đến mốc hợp lệ hay không.
- Khi startup cần secret mà manager outage, ứng dụng/Pod khởi động thế nào.
- Khi certificate sắp hết hạn mà PKI không thể gia hạn, đường hỗ trợ và khôi phục là gì.
- Quyền bị revoke khẩn cấp cần thắng cơ chế cache nhanh đến mức nào.

Không có đáp án chung cho mọi hệ thống: một API nội bộ staging có thể chấp nhận fail ngay; một hệ thống production quan trọng cần cơ chế đã thiết kế để duy trì dịch vụ trong giới hạn policy. **Không dùng tài khoản admin cứng hoặc plaintext trong catalog làm fallback**.

### 13.3. Retry và tính bất biến của yêu cầu

Một lệnh tạo secret bị timeout có thể đã được áp dụng. Nếu retry tạo mới không kiểm tra inventory, dễ tạo credential trùng hoặc bỏ lại credential không được quản lý.

Thiết kế:

1. Idempotency key hoặc operation ID gắn với service, purpose và môi trường.
2. Trạng thái **unknown/reconciling** khi kết quả backend không chắc chắn.
3. Đối soát từ secret store/binding registry trước khi tạo lại.
4. Chặn hai thao tác rotate/update đồng thời nếu không có concurrency contract.
5. Dọn resource tạm khi lỗi theo chính sách và ghi kết quả cleanup.
6. Không trả raw secret trong lỗi chỉ để “giúp debug”.

### 13.4. Thông báo lỗi có thể hành động nhưng không rò rỉ

~~~json
{
  "request_id": "req-sb-2804",
  "binding_id": "sb-orders-db-staging",
  "state": "blocked",
  "stage": "verify_workload_access",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED",
  "next_action": "verify_service_account_and_request_binding_access",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-29c7"
}
~~~

Đây là response **giả định** dành cho người có quyền xem service/binding tương ứng. Nếu caller không được phép biết binding tồn tại, backend phải trả thông báo ít chi tiết hơn. Không đưa **token, private key, password, raw JWT, cloud credential hoặc đầy đủ physical path** vào reason_code/debug details.

## 14. Bảo vệ toàn bộ chuỗi: template, CI/CD, log, catalog, backup và hỗ trợ

Tách kho bí mật khỏi catalog là điều kiện nền nhưng chưa đủ. Secret value có thể bị sao chép qua quá trình tạo service, debug hoặc phân phối.

### 14.1. Đường rò rỉ và biện pháp

| Điểm rò rỉ | Sai lầm phổ biến | Phòng vệ cần có |
| --- | --- | --- |
| **Template form** | Hỏi người dùng dán password để khởi tạo | Chỉ hỏi logical binding/purpose, dùng API tạo credential |
| **Generated repo** | Template render value vào config/manifest | Gắn reference, secret scanning và CI policy |
| **Pipeline** | Echo token, raw tool output hoặc biến môi trường | Giảm quyền, tránh in giá trị từ nguồn, log filtering |
| **Helm/IaC plan** | Provider trả credential rồi plan được xuất rộng | Sensitive value handling, hạn chế state/plan access |
| **Catalog ingestion** | Import toàn bộ config annotations có password | Allowlist fields, validate/redact trước ingest |
| **Catalog API/UI** | Frontend mask nhưng API/DOM chứa plaintext | Không có secret value trong schema/response |
| **Search index** | Lập chỉ mục secret locator/connection string | Index allowlist, scope/retention và test export |
| **Observability** | Trace baggage, exception và metrics label chứa token | Data minimization, structured redaction, access control |
| **Support ticket** | Người dùng paste secret vào issue | Hướng dẫn dùng request/correlation ID, không nhận plaintext |
| **Webhook/event** | Event created trả provider response nguyên gốc | Event chỉ gồm metadata và trạng thái theo quyền |
| **Backup/DR** | Bản sao chứa plaintext và quyền xem rộng | Encryption, role/retention và kiểm tra phục hồi |
| **Runtime debug** | Env dump, process inspection hoặc file mount lộ | Hạn chế exec/debug, node access và crash dump |

### 14.2. Masking và encryption không giải quyết sai kiến trúc

Masking có thể bỏ sót secret trong URL, đoạn Base64, chuỗi xuống dòng, private key dạng PEM hoặc một kiểu field mới. Mã hóa cơ sở dữ liệu catalog cũng không làm an toàn việc **catalog có quyền giải mã và trả secret qua API**. Hướng đúng là **không đưa secret vào thành phần không cần biết**; encryption, DLP/secret scanning và masking là lớp phòng vệ bổ sung.

### 14.3. Giới hạn dữ liệu telemetry

Một event chỉ cần:

~~~json
{
  "event_id": "evt-binding-332",
  "event_type": "secret_binding_verified",
  "occurred_at": "2026-11-18T09:45:00Z",
  "case_id": "provision-orders-staging-19",
  "service_id": "orders-api",
  "environment": "staging",
  "binding_id": "sb-orders-db-staging",
  "result": "success",
  "verification_scope": "workload_database_connectivity",
  "policy_decision": "allow",
  "correlation_id": "trace-29c7",
  "schema_version": 1
}
~~~

Không có credential. Ngay cả metadata như binding ID, tenant, hostname cũng phải được phân quyền theo nhu cầu; không đặt chúng vào metric label công khai nếu tiết lộ topology/tenant nhạy cảm.

### 14.4. Nếu phát hiện secret từng rò vào catalog

Việc che trường từ UI **không đủ**. Theo quy trình an ninh của tổ chức:

1. Ngăn phát tán thêm qua API, index, plugin và export.
2. Xác định phạm vi bản sao: database, cache, log, backup, webhook consumer và repo.
3. Đánh giá và **rotate/revoke** credential bị nghi lộ; ưu tiên chặn quyền có nguy cơ lớn.
4. Xử lý bản sao đã phát tán theo chính sách incident response, lưu trữ và pháp lý.
5. Xác minh các workload chuyển sang credential mới và quyền cũ được thu hồi đúng lúc.
6. Bổ sung schema validation, test và control ngăn tái diễn.

Không sao chép chính plaintext secret vào ticket để điều tra. Dùng loại secret, service, phiên bản liên quan, request ID và bằng chứng được giảm dữ liệu nhạy cảm.

## 15. Áp dụng cho brownfield mà không gây gián đoạn

Ứng dụng đang chạy có thể dùng credentials trong môi trường cũ, CI variables, file cấu hình hoặc dịch vụ ngoài. **Adopt vào IDP** không có nghĩa phải lập tức rotate tất cả credentials và chuyển mọi workload sang một runtime mới.

### 15.1. Khảo sát trước khi thay đổi

- Service, owner, runtime, môi trường và luồng deploy hiện tại.
- Secret purpose và loại credential; hệ thống nào là nguồn thật.
- Có bao nhiêu consumer đang dùng credential và thuộc những hệ thống nào.
- Credential có thể rotate/dual-use/renew mà không mất kết nối không.
- Có log, build artifact, repository hoặc ticket từng chứa secret không.
- Cơ chế auth mới có tương thích runtime và thư viện cũ không.
- Thay đổi nào cần approval, change window, canary và kế hoạch quay lui.

**Chỉ thu thập metadata hoặc kết quả scan được giảm dữ liệu**, không yêu cầu đội cung cấp plaintext trong bảng inventory.

### 15.2. Các mức tiếp nhận

| Mức | Thay đổi | Điều kiện hoàn tất |
| --- | --- | --- |
| **Inventory only** | Ghi credential purpose, owner, nguồn theo quyền | Có mapping đáng tin, không import value |
| **Catalog binding** | Đăng ký alias và liên kết với service | Service tìm được binding metadata theo scope |
| **Policy assessment** | Kiểm tra quyền/drift nhưng chưa đổi | Có report, owner, mức rủi ro và hành động |
| **Runtime delivery adoption** | Chuyển cách cấp credential sang integration chuẩn | Ứng dụng vẫn hoạt động; workload access verified |
| **Rotation/revocation** | Đổi credential cũ và thu hồi hợp lệ | Consumer đã chuyển; không bỏ sót dependency |
| **Full modernization (nếu cần)** | Đổi runtime/pipeline/provider theo kế hoạch | Có test compatibility, rollout/recovery và outcome rõ |

Đừng báo “fully adopted” khi mới đăng ký metadata. Một service có thể được cấp trạng thái **catalog-adopted** dù vẫn dùng secrets theo cơ chế cũ; roadmap remediation phải nói rõ phần nào chưa hoàn tất.

### 15.3. Ví dụ rủi ro khi đổi password production

Giả sử một ứng dụng production sử dụng credential chung cho API và batch job ban đêm. Nếu rotate lúc giữa ngày nhưng batch job chưa được cập nhật, lần chạy tiếp theo sẽ thất bại. Một cách xử lý có trách nhiệm là:

1. Inventory tất cả consumer và lịch chạy liên quan.
2. Kiểm tra backend có hỗ trợ overlap/dual credential không.
3. Thiết kế rollout/refresh cho từng consumer.
4. Thử trên môi trường đại diện; xác minh hoạt động ở cả API và batch.
5. Xác định điều kiện tạm dừng/khôi phục và owner trực hỗ trợ.
6. Rotate/revoke theo kế hoạch, theo dõi lỗi kết nối và cập nhật catalog.

Không cung cấp nút “Rotate all now” cho trường hợp này nếu chưa có guardrail và dependency graph phù hợp. Self-service tốt **giảm thao tác thủ công chuẩn hóa được**, không xóa trách nhiệm với trạng thái hệ thống đang hoạt động.

## 16. Quan sát, SLI/SLO và trách nhiệm vận hành secret integration

Một secret integration có thể hoạt động tốt khi demo nhưng thất bại khi số Pod tăng, identity provider đổi policy hoặc certificate sắp hết hạn. IDP cần được vận hành như **một dịch vụ hỗ trợ các dịch vụ khác**, với owner, telemetry, khả năng khôi phục và mục tiêu có thể đo.

### 16.1. Ba lớp chỉ số

| Lớp | Ví dụ metric | Ý nghĩa |
| --- | --- | --- |
| **Hạ tầng secret backend** | Availability của đường lấy secret, latency, error/rate limit, token/lease renewal failures | Secret manager hoặc integration có ổn định? |
| **Control plane** | Binding request completion, policy-denied, queue age, reconciliation failures | Workflow có thiết lập quan hệ đúng và giải quyết lỗi? |
| **Trải nghiệm developer/workload** | Time to usable resource, self-service completion, time to diagnose, rotation verified | Developer và ứng dụng có đạt công việc không? |

**HTTP 200 từ secret manager không đồng nghĩa ứng dụng kết nối database được**; cũng không đồng nghĩa quyền truy cập đúng nếu policy rộng ngoài mong đợi. Cần giám sát **kết quả nghiệp vụ kỹ thuật của consumer** cùng guardrail.

### 16.2. Chỉ số và guardrail phù hợp

| Câu hỏi vận hành | Metric gợi ý | Điều phải tránh |
| --- | --- | --- |
| Yêu cầu hợp lệ có hoàn tất tự phục vụ không? | Verified self-service completion rate | Tính policy denied thành completion |
| Mất bao lâu từ lúc yêu cầu tới dùng được? | P50/P90 request-to-usable lead time | Chỉ đo duration backend |
| Quyền được cấp đúng không? | Unauthorized read denied, policy mismatch, privilege drift | Xem số deny bằng 0 là tốt tuyệt đối |
| Rotation có kịp hạn? | Verified rotation before expiry, pending consumer count | Chỉ đếm issued versions |
| Certificate có sắp hết hạn? | Expiry window, renewal failures, deployed certificate verification | Lộ SAN/topology rộng không cần thiết |
| Có tạo bản sao không quản lý? | Stale binding, orphan secret/lease, revoked-but-referenced | Đếm catalog entry thay cho kiểm backend |
| Lỗi có dễ xử lý? | Time to actionable reason, escalation correctness, ticket/case | Che lỗi hoặc yêu cầu người dùng gửi plaintext |
| Runtime có chịu được sự cố? | Authentication/secret retrieval failure, cache expiry failures | Bỏ retry policy hoặc mở shared admin token |
| Tích hợp có ổn định khi nâng cấp? | Integration regression, refresh/rollout failures | Chỉ kiểm create happy path |

Một metric **unauthorized read denied tăng** có thể do policy đúng đang chặn hành vi xấu, hoặc do cấu hình workload bị sai hàng loạt. Phải phân tích theo nguyên nhân, không tối ưu cho số thấp bằng cách bớt ghi audit.

### 16.3. SLI, SLO và product outcome

**SLI (Service Level Indicator)** là đại lượng đo chất lượng. **SLO (Service Level Objective)** là mục tiêu nội bộ trong một cửa sổ. **SLA (Service Level Agreement)** là cam kết giữa các bên có điều khoản/hệ quả theo thỏa thuận; không gọi mọi target nội bộ là SLA.

Ví dụ các SLI có thể được định nghĩa:

\[
\text{Eligible binding completion} =
\frac{\text{case đủ điều kiện đã access\_verified}}
{\text{case yêu cầu hợp lệ đã đủ cửa sổ theo dõi}}
\]

\[
\text{Renewal verification rate} =
\frac{\text{certificate/credential cần gia hạn đã được consumer xác minh trước hạn}}
{\text{tổng trường hợp đến hạn theo scope}}
\]

**Các ngưỡng mục tiêu** phải được quyết định từ baseline, criticality, môi trường, capacity và error budget thực tế. Không đặt “mọi secret đọc trong 1ms” hoặc “100% rotation không lỗi” khi chưa hiểu mạng, provider, runtime và cách tính.

### 16.4. Dữ liệu đo không được trở thành secret store thứ hai

Telemetry chỉ cần **case/request/correlation ID, service, stage, result, reason_code và timestamp** theo scope. Không đưa token, password, raw JWT, certificate private key, raw provider response hay signed URL vào labels/events.

Metadata có thể vẫn nhạy cảm, nên cần:

- Role-based access cho dashboard và audit.
- Quy tắc retention cho raw event.
- Giảm chiều metric labels để tránh cardinality bùng nổ và lộ tên secret.
- Tách event người dùng khỏi audit access-value đặc quyền.
- Không dùng telemetry để xếp hạng cá nhân developer theo số lần mắc lỗi.

### 16.5. Vận hành và hỗ trợ

Đội platform cần quy định:

- Owner cho adapter, policy integration, secret-binding registry, CSI/operator hoặc SDK được hỗ trợ.
- Kênh hỗ trợ và runbook cho lỗi cấp quyền, thiếu binding, rotation, certificate expiry, backend outage.
- Nhịp kiểm tra policy drift, lease/rotation backlog và orphan resources.
- Quy trình nâng cấp integration/provider version và kiểm thử tương thích.
- Phương án khôi phục sau sự cố và thao tác khẩn cấp có audit, phê duyệt phù hợp.
- Cơ chế thu hồi/xử lý credential nghi lộ và phối hợp security.

Một golden path tự tạo credentials nhưng không có ai duy trì adapter hoặc hỗ trợ khi hết hạn có thể khiến developer **ít thao tác lúc đầu nhưng nhiều sự cố về sau**.

## 17. Kiểm thử an ninh và tính đúng của luồng cấp secret

Một bản demo thành công chỉ chứng minh một consumer có thể lấy secret trong điều kiện thuận lợi. Cần kiểm tra **đường sai**, dữ liệu không xuất hiện ở nơi không cần biết và khả năng phục hồi sau lỗi.

### 17.1. Bộ negative tests cốt lõi

| Case | Thao tác thử trong môi trường test | Kết quả cần có |
| --- | --- | --- |
| Chỉ biết reference | Principal không được phép gọi read secret với ID đúng | Bị từ chối, không trả value |
| Cross-team | Workload đội A xin binding của đội B | Bị từ chối, audit được ghi |
| Cross-environment | Identity staging xin secret production | Bị từ chối bất kể alias giống nhau |
| Wrong purpose | Consumer read-only muốn admin credential | Bị từ chối đúng scope |
| Binding redirect | Caller sửa consumer/source sang identity hoặc resource khác đội | Control plane từ chối/đòi duyệt đúng |
| Expired workload token | Caller dùng token hết hạn/sai audience | Auth thất bại, không có plaintext |
| Revoked version | Consumer cố lấy credential đã thu hồi | Không được cấp phiên bản cũ |
| Duplicate request | Gửi lại operation sau timeout | Không tạo trùng ngoài contract; reconcile trạng thái |
| Provider unavailable | Secret store gián đoạn | Không fallback sang bản plaintext catalog |
| Wrong TLS identity | Yêu cầu certificate với SAN không được phép | PKI policy từ chối |
| Rotation partial | Một consumer chưa chuyển version | Không báo rotation completed |
| Untrusted debug | Error/trace có nguy cơ chứa password/token | Serializer/logger không ghi ra giá trị |

### 17.2. Test dữ liệu giả để kiểm đường rò rỉ

Dùng một **canary marker không có khả năng xác thực**, hoàn toàn trong môi trường kiểm thử. Khi chạy các đường API/index/export/log, xác minh marker không xuất hiện ở các output dành cho metadata:

~~~json
{
  "test_case": "catalog_must_not_expose_secret_value",
  "fixture_marker": "FAKE_SECRET_SENTINEL_8519",
  "service_id": "test-orders",
  "binding_alias": "test-db-reader",
  "expected_catalog": {
    "service_id": "test-orders",
    "binding_alias": "test-db-reader",
    "status": "configured"
  },
  "forbidden_outputs": [
    "catalog_api",
    "search_index",
    "ui_network_response",
    "webhook",
    "log",
    "export"
  ]
}
~~~

Đây là **test fixture minh họa, không dùng secret thật**. Một marker text chỉ phát hiện một loại lỗi; cần thêm schema allowlist, kiểm binary/encoded payload, structured log, snapshots và những đường index khác. Không tuyên bố hệ thống an toàn tuyệt đối chỉ vì một test chuỗi không tìm thấy marker.

### 17.3. Ví dụ tiêu chí kiểm thử hành trình bằng Given–When–Then

~~~gherkin
Feature: Secure self-service secret binding

Scenario: Eligible workload receives a managed credential
  Given a service owner is authorized to request a staging binding
    And a staging workload identity is registered
    And resource quota and credential policy are satisfied
  When the binding request is submitted without a secret value
  Then the platform creates a unique managed binding
    And the catalog exposes only authorized metadata
    And the workload is able to retrieve its scoped credential
    And application connectivity verification succeeds
    And no secret value appears in API responses, logs or catalog

Scenario: A different workload tries to read the credential
  Given a workload identity does not own the binding
  When it requests the credential from the secret store
  Then the request is denied at the value-issuing boundary
    And the event is audited without recording the secret value

Scenario: A rotation leaves an outdated consumer
  Given a new credential version has been issued
    And one consumer still uses the previous version
  When the rotation status is evaluated
  Then the workflow must not mark rotation as completed
    And the pending consumer and recovery action are identified
~~~

Đây là **đặc tả test minh họa**, không phải bộ test đã chạy. Cần chuyển thành assertions cụ thể dựa vào provider/runtime, identity token, data plane và API contract được tổ chức chọn.

### 17.4. Verification thực sự cần chứng minh điều gì?

Một workflow cấp database bằng secret binding phải kiểm chứng:

1. Yêu cầu được phép theo owner, workload và môi trường.
2. Secret nằm ở backend do tổ chức quản lý, reference không chứa value.
3. **Workload identity đúng** lấy được credential; identity khác không lấy được.
4. Ứng dụng kết nối tài nguyên với quyền đúng mục đích.
5. Catalog metadata/status không nói quá mức kiểm chứng.
6. Logs, event telemetry, CI output và API không có secret value.
7. Có rollback/cleanup, audit và owner hỗ trợ khi lỗi.

Lưu ý kiểm thử database bằng cách **chỉ mở TCP socket** chưa chứng minh credential hợp lệ hoặc quyền SQL phù hợp; cần chọn một thao tác kiểm tra đúng mức cho role read/write, tránh gây thay đổi dữ liệu production ngoài ý định.

## 18. Tình huống thực hành: tạo API mới có PostgreSQL staging

### 18.1. Bối cảnh

Đội **orders** muốn khởi tạo HTTP API staging, cấp database và triển khai qua golden path. Developer có quyền tạo service thuộc nhóm, nhưng **không có quyền đọc password database ở dạng plaintext**.

**Mục tiêu:** ứng dụng chạy staging, kết nối database bằng credential được quản lý, có chủ sở hữu, logs/metrics và trạng thái vòng đời bí mật rõ ràng.

### 18.2. Hành trình đề xuất

| Bước | IDP tự xử lý | Developer thấy gì |
| --- | --- | --- |
| Chọn template | Kiểm tra workload được hỗ trợ và owner | HTTP API template, staging profile |
| Tạo service | Tạo repository, CI/CD, workload identity, catalog entry | Service ID và đường theo dõi job |
| Cấp PostgreSQL | Xác thực quyền, quota và provision resource | Resource profile, trạng thái yêu cầu |
| Tạo credential binding | Tạo mapping theo identity/purpose tại secret manager | Alias, purpose, trạng thái configured |
| Triển khai | Runtime nhận reference/delivery integration đã kiểm soát | Pipeline, deployment state |
| Xác minh | Workload thử kết nối bằng đúng quyền, policy guardrail | Usable hoặc lỗi có reason code |
| Vận hành | Theo dõi TTL/rotation, revoke, audit | Rotation status, owner, hướng xử lý |

Không cần copy password qua portal hoặc ticket. Nếu ứng dụng vẫn yêu cầu password env var, runtime có thể inject theo cơ chế đã phê duyệt với giới hạn rõ; **đừng tự ghi password vào generated repository**.

### 18.3. Kết quả có thể xảy ra

**A. Hoàn tất:** request đủ quyền, binding active, database connectivity verified, service được catalog hóa, telemetry/rotation/audit hoạt động.

**B. Bị chặn vì quyền:** binding request/consumer không hợp policy; không cấp giá trị; trả hướng xin quyền với owner. Không coi đây là task completion dù policy từ chối đúng.

**C. Provision xong nhưng workload không kết nối:** chưa đạt kết quả đầu cuối; điều tra identity, secret delivery, DB grants, network và provider state qua reason codes.

**D. Secret manager timeout:** giữ trạng thái reconciling, không tạo credential duplicate, không dùng fallback hardcoded.

**E. Rotation làm một replica lỗi:** workflow chưa completed; xem consumer version và hồi phục/rollout theo kế hoạch.

### 18.4. Metric và tiêu chí thành công

- **Primary outcome:** thời gian từ job bắt đầu hợp lệ đến API staging kết nối database được xác minh.
- **Self-service outcome:** tỷ lệ case đủ điều kiện hoàn tất không cần người gửi credential bằng tay hoặc can thiệp không công bố.
- **Supporting metrics:** số lỗi theo stage, retry/case, time-to-actionable-error, rotation verified, manual support/case.
- **Guardrails:** không đọc chéo team/env, không plaintext trong catalog/logs, không tài nguyên mồ côi, audit và policy luôn đạt.

**Không kết luận** “99% API create request thành công” là developer đã sử dụng được database, nếu chưa đo bước kết nối cuối cùng.

## 19. Tình huống thực hành: ứng dụng hiện hữu dùng API token và TLS mTLS

### 19.1. Bối cảnh

Một worker production lâu năm dùng token của đối tác và mTLS client certificate. Token hiện nằm trong cấu hình triển khai cũ; chứng chỉ được gia hạn thủ công. Đội service muốn đưa vào IDP để theo dõi owner, cấp credential đúng quyền và gia hạn tự động.

**Rủi ro:** ứng dụng chạy job định kỳ, một số consumer không được ghi đủ trong inventory; đổi credential hoặc certificate sai thời điểm có thể làm job mất khả năng gọi đối tác.

### 19.2. Chia hành trình thành các scope an toàn

1. **Inventory:** xác nhận owner, purpose, location, expiry và consumer; không nhập plaintext vào catalog.
2. **Catalog only:** đăng ký alias, liên kết runbook/owner và trạng thái không chứa secret.
3. **Policy assessment:** tìm quyền quá rộng, certificate nearing expiry và đường cập nhật.
4. **Runtime integration pilot:** thử một môi trường hoặc một workload ít rủi ro; kiểm tra identity/delivery.
5. **Credential migration:** tạo credential/cert mới và chuyển consumer theo hợp đồng cho phép.
6. **Verification:** test giao tiếp với hệ thống đối tác qua kênh có quyền, kiểm TLS/mTLS và logic nghiệp vụ phù hợp.
7. **Revoke/cleanup:** chỉ thu hồi bản cũ khi các điều kiện an toàn/incident policy cho phép.
8. **Operate:** theo dõi renewal/TTL, audit, runbook và đường khôi phục.

Không chuyển toàn bộ production chỉ để có một nhãn “adopted” đẹp trong dashboard. **Catalog adoption** và **rotation/migration thành công** là những kết quả khác nhau.

### 19.3. Những điều không nên làm

| Phương án gây rủi ro | Hệ quả có thể xảy ra | Phương án đúng hơn |
| --- | --- | --- |
| Copy token đối tác vào catalog | Mở rộng phạm vi lộ credential | Chỉ lưu alias, owner và lifecycle metadata |
| Bắt buộc dùng cùng token cho staging và production | Không cô lập môi trường | Cấp credential/policy riêng khi backend hỗ trợ |
| Tạo certificate mới rồi revoke cũ ngay | Client hoặc service chưa cập nhật bị mất kết nối | Kiểm khả năng overlap/cutover và xác minh consumer |
| Chỉ xét service API, bỏ job batch | Job chạy sau thời điểm rotation thất bại | Discovery dependency và lịch chạy đầy đủ |
| Tự đưa private key vào CI để deploy | Lộ key trong artifact/log/biến | Dùng certificate delivery phù hợp và quyền runtime |
| Không có rollback/khôi phục | Sự cố production kéo dài | Mô phỏng lỗi, chọn change window và người trực |

### 19.4. Điều kiện nghiệm thu scope runtime integration

Ứng dụng vẫn thực hiện job được xác minh, identity và quyền theo service/env đúng, token/certificate được cấp qua đường đã kiểm soát, không có giá trị xuất hiện trong catalog hay CI logs, và rotation/renewal có trạng thái phản ánh consumer thực. Sự thành công của một kết nối thử không thay thế việc kiểm rủi ro lịch chạy và điều kiện khi phiên cũ hết hạn.

## 20. Khung lựa chọn tích hợp phù hợp với một golden path

Một quyết định đúng không bắt đầu bằng câu “nên dùng Vault, cloud secret manager hay Kubernetes Secret?”. Bắt đầu từ **công việc cần hoàn tất**, threat model, runtime và yêu cầu vận hành. Sau đó mới chọn provider và delivery path.

### 20.1. Bảy câu hỏi quyết định

1. **Ai là consumer?** HTTP API, job batch, CLI, VM hay Kubernetes workload?
2. **Cần loại credential nào?** Static token, dynamic DB credential, public certificate, private key, KMS crypto operation?
3. **Có identity đáng tin không?** Workload có thể xác thực mà không dùng shared bootstrap secret không?
4. **TTL/rotation và refresh:** cần cập nhật trong memory/file, restart process hay reconnect pool?
5. **Ràng buộc dữ liệu:** credential có được đồng bộ sang Kubernetes Secret hoặc node-local file không?
6. **Độ tin cậy và failure handling:** workload nên làm gì khi backend outage, lease hết hạn, policy thay đổi?
7. **Ai vận hành?** Có owner cho adapter, policy, observability, hỗ trợ, incident response và upgrade không?

### 20.2. Ma trận quyết định minh họa

| Tình huống | Phương án nên đánh giá | Điểm nghiệm thu quan trọng |
| --- | --- | --- |
| HTTP API trên Kubernetes có SDK hỗ trợ | Direct fetch/agent theo workload identity | Đúng auth/authorization, cache/TTL và refresh |
| App chỉ đọc certificate/key từ file | CSI hoặc file delivery theo runtime | Permission, endpoint TLS verification và reload |
| Legacy app chỉ hỗ trợ env var | Synced secret + injection có bảo vệ | Không lộ env, restart khi rotate, RBAC |
| Database có dynamic credential | Broker/secret store phát lease ngắn hạn | Pool recycle, renewal, revoke và outage handling |
| Signing key không được export | KMS/HSM crypto operation | Quyền ký/giải mã, audit, rate limit và key lifecycle |
| Worker production dùng certificate của đối tác | PKI integration với change workflow | Trust chain, mTLS, consumer timeline và rotation safety |
| Nhiều đội trên một platform | Binding API chung, policy theo team/env/purpose | Không cross-team/cross-env, catalog projection đúng |

**Đây là bảng gợi ý so sánh**, không phải lựa chọn tự động. Cùng một Kubernetes cluster vẫn có thể có nhiều loại workload với threat model khác nhau và cần các delivery mode khác nhau.

### 20.3. Chọn mức trừu tượng hóa

Đối với developer:

- **Đường mặc định:** chọn secret purpose và service, platform xử lý backend/mapping/delivery.
- **Tùy chỉnh hợp lệ:** chọn profile rotation, delivery mode hoặc environment trong các cấu hình được hỗ trợ.
- **Ngoại lệ có kiểm soát:** một workload cần giao thức/hạ tầng chưa được tích hợp sẽ có quy trình rõ owner, audit và thời hạn phản hồi.

Đối với platform:

- **Một hợp đồng ý định** giảm việc mỗi đội tự xây một script gọi vault.
- **Nhiều adapter có thể cần thiết** do backend khác nhau.
- **Policy và event contract** phải thống nhất theo action/service/environment.
- **Khả năng debug và escape hatch** cần có mà không phải mở quyền đọc plaintext.

Nếu chỉ hỗ trợ một loại workload rồi gọi đó là giải pháp “mọi ứng dụng”, người dùng sẽ tạo đường vòng khó giám sát. Ngược lại, một wizard có hàng trăm tùy chọn cũng không giảm gánh nặng nhận thức. Nên chọn **profile tiêu chuẩn dựa trên use case có bằng chứng**.

## 21. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Cho developer nhập password vào template | Giá trị bị sao chép vào repo/CI và catalog | Nhận purpose/reference, platform sinh/quản lý credential |
| Dùng URL có token làm secret reference | Reference trở thành bearer credential | Opaque logical alias, authorization thật tại nơi cấp |
| Kiểm quyền ở portal nhưng không ở secret store | Gọi API trực tiếp có thể vượt UI | Auth và policy ở backend/value boundary |
| Cho quyền đọc mọi secret trong namespace cho một service account | Rò chéo workload khi bị xâm nhập | Scope theo consumer, resource, purpose và environment |
| Một admin token dùng cho mọi Pod | Blast radius lớn, khó revoke riêng | Workload identity và credential ngắn hạn phù hợp |
| Đưa provider path thẳng lên catalog | Tăng lộ topology và phụ thuộc backend | Logical alias, projection theo quyền |
| Coi Base64 trong Kubernetes Secret là encryption | Phơi lộ nếu RBAC/backup bị truy cập | RBAC, encryption at rest, node/runtime protection |
| Cho rằng dùng CSI nghĩa là auto-rotate mọi ứng dụng | App không reload và vẫn dùng key cũ | Xác minh driver/provider refresh và consumer reload |
| Đồng bộ secret sang Kubernetes nhưng không xét bản sao | Giá trị nằm ở etcd/API/backup ngoài dự kiến | Quyết định sync dựa trên threat model, kiểm soát copy |
| Lấy credential mới trên mọi request | Quá tải secret manager, rate limit | Cache/lease có TTL và invalidation phù hợp |
| Cache mãi để tránh outage | Secret bị revoke vẫn sử dụng | Giới hạn TTL, revoke semantics và sự cố theo policy |
| Chỉ rotate tại backend rồi báo hoàn tất | Consumer vẫn dùng version cũ | Kiểm runtime, connection pool, replica và health |
| Quy ước một certificate issued là TLS success | Sai SAN/chain, endpoint chưa triển khai | Xác minh handshake, trust chain, runtime |
| Ghi provider API response vào audit/log | Rò token/password qua observability | Event metadata-only và redaction từ nguồn |
| Dùng request ID như quyền truy cập status/value | Ai biết ID cũng có thể đọc nội dung | Authorization độc lập ở từng endpoint |
| Tự retry tạo secret sau timeout | Duplicate credential hoặc quyền orphan | Idempotency/reconciliation và cleanup |
| Migrate production đồng loạt | Lỗi lịch batch, consumer cũ, outage | Inventory, pilot, chuyển dần, kiểm chứng |
| Chỉ đo API success | Ứng dụng không kết nối được mà dashboard vẫn xanh | Đo end-to-end usable và guardrail |
| Chỉ ẩn secret trong UI | Network response/index vẫn có plaintext | Loại value khỏi catalog schema/data flow |
| Không có owner của adapter/policy | Sự cố hết hạn không ai xử lý | Contract, support, SLO, runbook và nâng cấp được giao rõ |

## 22. Bài tập workshop: xây thiết kế secret integration cho một IDP

### 22.1. Bối cảnh

Một tổ chức có ba workload:

**A. orders-api staging:** HTTP API mới cần PostgreSQL theo profile chuẩn, chạy trên Kubernetes, có service account riêng.

**B. reports-worker production:** job batch hiện hữu đọc API token nhà cung cấp, chạy theo lịch và không hỗ trợ SDK secret manager; hiện chỉ nhận credential qua environment.

**C. gateway production:** ingress/mTLS proxy có certificate và private key được quản lý, yêu cầu gia hạn trước hạn và hỗ trợ nhiều replica.

IDP đang có service catalog, software template và self-service API, nhưng các đội vẫn gửi ticket để xin password hoặc copy private key vào pipeline.

### 22.2. Nhiệm vụ 1 — viết JTBD và ranh giới

Với mỗi workload:

1. Nêu nhu cầu developer, kết quả cuối và cách xác minh.
2. Xác định dữ liệu nào là **secret value**, metadata hạn chế và logical reference.
3. Ghi identity nào được phép **request binding**, identity nào được phép **read value**.
4. Chọn delivery mode và lý giải vì sao nó phù hợp runtime.
5. Chỉ ra bản sao secret có thể tồn tại ở đâu và ai có thể đọc.
6. Xác định policy team/environment/purpose, TTL/rotation và điều kiện revoke.
7. Định nghĩa lỗi và cách khôi phục khi provider không sẵn sàng.

### 22.3. Nhiệm vụ 2 — thiết kế API và metadata

Tạo bản hợp đồng kiểu:

~~~yaml
# Template workshop; chưa phải config production.
journey:
  id: managed-secret-binding
  service_id: orders-api
  environment: staging
  credential_purpose: database-write
  consumer_identity_ref: workload-orders-staging
  entry_channel: cli
request_contract:
  requires: ["service ownership", "resource scope", "identity", "policy"]
  forbids: ["raw password", "token", "private key", "credentialed URL"]
  response: ["request ID", "binding ID", "state", "safe next action"]
runtime_contract:
  delivery_mode: workload-secret-integration
  verify: "authorized workload connects with scoped credential"
rotation_contract:
  refresh: "provider/runtime-dependent"
  complete_only_if: "consumer verification succeeds"
guardrails:
  - "Cross-team and cross-environment access denied"
  - "No secret values in catalog, events, API or log"
  - "No orphan credential after terminal failure"
~~~

Điền thông tin phù hợp cho reports-worker và gateway. Không dùng secret thật trong worksheet hoặc bản thiết kế.

### 22.4. Nhiệm vụ 3 — kiểm thử những điều có thể sai

Viết tối thiểu sáu kiểm thử:

1. **Authorized retrieval:** workload A lấy đúng credential được cho phép.
2. **Unauthorized cross-environment:** workload A không lấy production secret.
3. **Alias manipulation:** developer không thể chuyển binding sang secret đội khác.
4. **Backend timeout:** operation không tạo duplicate khi retry; trạng thái reconcile chính xác.
5. **Rotation pending:** một consumer chưa refresh thì không báo completed.
6. **No secret leakage:** marker giả không có trong catalog API/index/CI log/webhook.

Thêm hai kiểm thử đặc thù:

- Với reports-worker, app còn đọc env cũ sau rotation: có cơ chế rollout/restart và xác minh lịch job không?
- Với gateway, certificate mới đã được cấp nhưng một replica phục vụ certificate cũ: monitoring có phát hiện và chặn completed không?

### 22.5. Nhiệm vụ 4 — chọn metric và guardrail

| Hành trình | Primary outcome | Diagnostic metrics | Guardrails |
| --- | --- | --- | --- |
| Cấp database credential cho API | Từ request tới workload dùng database được | Binding latency, lỗi IAM, retry, hỗ trợ/case | Quyền đúng, không plaintext, không orphan |
| Chuyển token cho worker cũ | Job vẫn chạy đúng sau runtime delivery adoption | Restart/refresh errors, token version mismatch | Không lộ token, không làm gián đoạn job ngoài scope |
| Gia hạn mTLS certificate | Endpoint dùng certificate mới hợp lệ trước expiry | Renewal age, pending replica, handshake errors | Không lộ private key, SAN/chain đúng, khả năng phục hồi |

Không so trực tiếp thời gian giữa ba hành trình như một KPI chung. Hãy đặt baseline và mục tiêu riêng cho workload/criticality, ghi cả case lỗi/đang chờ.

### 22.6. Câu hỏi tự đánh giá

1. Vì sao một IDP cần lưu **reference/binding** thay vì plaintext password trong catalog?
2. Reference ID có thể tự chứng minh quyền đọc secret không? Vì sao?
3. Ai phải kiểm tra quyền tại thời điểm workload lấy giá trị?
4. Khác biệt giữa **người gửi yêu cầu** và **workload consumer** là gì?
5. Điều gì khiến một logic binding có thể chuyển giữa hai secret manager mà không đổi code app?
6. Khi nào SDK, CSI, agent, synced Kubernetes Secret hoặc env injection thích hợp?
7. Vì sao đồng bộ secret vào Kubernetes tạo thêm một boundary phải bảo vệ?
8. Làm thế nào kiểm tra ứng dụng thật đã nhận credential version mới?
9. Vì sao short-lived credential vẫn là secret và cần audit?
10. Khi backend trả timeout sau thao tác tạo, làm sao tránh duplicate?
11. Với mTLS, “certificate issued” thiếu những bước xác minh nào?
12. Nếu secret manager gặp sự cố, vì sao không nên dùng hardcoded password dự phòng?
13. Với brownfield, tiêu chí nào cho phép tách catalog adoption khỏi runtime migration?
14. Làm sao đo self-service completion mà không thu giá trị bí mật vào telemetry?
15. Tại sao một operator có quyền ghi binding cũng có thể tạo rủi ro dù không đọc được value?

## 23. Checklist nghiệm thu một tích hợp secret store trước khi rollout

### 23.1. Hợp đồng dữ liệu và điều khiển

- [ ] Có định nghĩa rõ **secret value, logical reference, binding, physical locator, version và metadata**.
- [ ] Catalog chỉ hiển thị **metadata cần thiết theo quyền**, không lưu hoặc lập index secret value.
- [ ] Logical reference không chứa credential và **không phải bearer token**.
- [ ] IDP API nhận **ý định/purpose, service, environment, consumer**, không yêu cầu plaintext.
- [ ] Backend kiểm **ownership và authorization** cho create/update/delete/rotate/revoke riêng.
- [ ] Mapping tới physical locator chỉ nằm ở vùng có quyền phù hợp.
- [ ] Có trạng thái accepted/configured/verified/usable/blocked/failed đúng ngữ nghĩa.
- [ ] Có idempotency, reconciliation, concurrency control và cleanup khi thất bại.
- [ ] Trả lỗi có reason_code, owner, correlation ID nhưng không lộ giá trị/đường dẫn nhạy cảm.

### 23.2. Identity, policy và runtime

- [ ] Workload identity được xác thực đáng tin, không do caller tự đặt string.
- [ ] Phân biệt quyền **developer request binding** với **runtime read value**.
- [ ] Secret manager/PKI/KMS thực thi quyền tại nơi giá trị được cấp.
- [ ] Quyền giới hạn theo service, team/tenant, environment, resource, action và purpose.
- [ ] Có negative tests chống đọc chéo đội, chéo môi trường, đổi binding sang nguồn sai.
- [ ] Không dùng shared root/admin credential làm đường mặc định cho workload.
- [ ] Delivery mode chọn theo runtime/threat model, có kiểm quyền file/env/node/process.
- [ ] Khi sync sang Kubernetes Secret, RBAC, encryption, backup và những bản sao được đánh giá.
- [ ] Runtime có kế hoạch refresh/reload/reconnect khi credential hoặc certificate đổi.
- [ ] Đã kiểm tra tác động khi secret store/identity provider/CSI/operator tạm không sẵn sàng.

### 23.3. Lifecycle và vận hành

- [ ] Có owner cho issuance, rotation, certificate renewal, revocation và retirement.
- [ ] Có metadata TTL/expiry/lease/rotation cần thiết và quyền xem đúng.
- [ ] **Rotation completed** chỉ khi consumer đã xác minh, không chỉ issuer tạo version mới.
- [ ] Có quy trình revoke khẩn cấp và tránh dùng lại version nghi lộ.
- [ ] Đã định nghĩa hành vi với connection pool, batch job, Pod replica và dữ liệu đang dùng.
- [ ] Certificate TLS/mTLS được kiểm đúng key/chain/SAN/expiry/trust và endpoint.
- [ ] Không tự coi KMS key không export được là miễn kiểm quyền sử dụng crypto operation.
- [ ] Có runbook, audit, alarm và kế hoạch recovery/DR được thử nghiệm.
- [ ] Có kiểm orphan secret/binding/lease và vòng đời của service đã ngừng.

### 23.4. Trải nghiệm và kiểm thử an ninh

- [ ] Developer biết binding đang ở trạng thái nào và phải làm gì tiếp mà không xem plaintext.
- [ ] Hành trình kết thúc khi **ứng dụng dùng tài nguyên được đúng quyền**, không khi API trả 202.
- [ ] Có kiểm thử happy path và **negative authorization** cho các role/tenant/environment.
- [ ] Có kiểm thử với **dummy canary marker** qua API, UI, search, export, log, tracing và event.
- [ ] Generated repository, IaC, pipeline và template không chứa secret value.
- [ ] Secret không bị đưa vào URL, crash dump, support ticket hoặc telemetry do thiết kế.
- [ ] Có quy trình xử lý nếu từng có plaintext trong cache, snapshot, index hoặc backup.
- [ ] Metrics đo completion, P50/P90 lead time, rotation verified, lỗi và tải hỗ trợ theo cohort.
- [ ] Có baseline, điều kiện dừng pilot và guardrail về truy cập trái phép, sự cố, chi phí.
- [ ] Có lộ trình ngoại lệ cho workload chưa hỗ trợ mà không buộc người dùng gửi password thủ công.

## 24. Kết luận ứng dụng

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, tích hợp kho bí mật không chỉ là kết nối một API lấy password. Nó là **hợp đồng có kiểm soát giữa yêu cầu của developer, ownership, policy, secret manager/PKI và danh tính workload**. Một thiết kế tốt cho phép developer tự yêu cầu database credential, API token, secret binding hoặc certificate theo golden path mà không buộc họ sao chép giá trị nhạy cảm qua portal, repository hoặc CI/CD.

**Service catalog** giữ metadata và trạng thái để người dùng tìm đúng tài nguyên và người chịu trách nhiệm. **IDP control plane** điều phối, xác minh yêu cầu, ghi binding và audit. **Secret store/PKI/KMS** sở hữu giá trị và quyền mật mã. **Runtime integration** nhận credential chỉ cho consumer có danh tính và quyền hợp lệ, với TTL, cache, rotation, revocation và cơ chế khôi phục được thiết kế rõ.

Self-service chỉ thực sự thành công khi **ứng dụng dùng được tài nguyên đúng chính sách**, người dùng biết theo dõi và sửa lỗi, secret không bị rò qua những hệ thống không cần biết, còn đội platform duy trì được tích hợp đáng tin theo vòng đời. Đó là cách kết hợp **developer experience, đường đi chuẩn, bảo mật và vận hành nền tảng** trong cùng một sản phẩm nội bộ.
