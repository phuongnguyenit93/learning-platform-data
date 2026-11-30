# Secrets Manager và vòng đời bí mật ứng dụng

## 1. Bối cảnh và kết quả học tập

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ RAM, VPC, ECS, OSS, RDS/PolarDB tới ACK, container, serverless, tích hợp sự kiện và giám sát. Ở chương **Bảo vệ dữ liệu và bí mật**, một yêu cầu căn bản là đưa mật khẩu, token và khóa xác thực ra khỏi mã nguồn và quản lý được **toàn bộ vòng đời** của chúng.

Giả sử `orders-api` được viết bằng Java/Spring Boot và triển khai trên ACK. Ứng dụng dùng mật khẩu RDS để tạo đơn hàng, gọi API của đối tác bằng client secret và có thể truy cập OSS. Nếu mật khẩu nằm trong `application.yml`, AccessKey bị ghi vào Dockerfile hoặc token xuất hiện trong CI log, kẻ tấn công có thể thu thập từ Git history, image layers, manifest, máy build hoặc công cụ giám sát. Khi khóa bị lộ, đổi một dòng cấu hình không đảm bảo mọi Pod đang chạy đã ngừng dùng credential cũ.

Alibaba Cloud **Key Management Service (KMS) – Secrets Manager** lưu secret value dưới dạng được mã hóa, cho phép ứng dụng có identity thích hợp truy xuất khi chạy, hỗ trợ version/stage, rotation với một số loại credential và tích hợp audit. Từ đó nảy sinh những câu hỏi quan trọng: **Ai có quyền đọc? Khi nào phải rotate? Ứng dụng nhận phiên bản mới bằng cách nào? Điều gì xảy ra khi KMS hoặc database không khả dụng? Khi nào được phép xóa?**

Sau bài học, người học có thể:

- Phân biệt **secret**, **encryption key**, **RAM role**, **STS token** và cấu hình ứng dụng thông thường.
- Chọn đúng loại secret: generic, RAM, managed database (RDS, PolarDB, Redis/Tair) hoặc ECS.
- Thiết kế inventory, phân quyền ít nhất, giới hạn mạng, audit và chính sách lưu giữ bí mật.
- Truy xuất bí mật từ Java bằng **Secrets Manager Client SDK v2**, không nhúng AccessKey dài hạn trong image.
- Phân biệt **ACK RRSA**, KMS Agent, Secrets Store CSI và ứng dụng gọi SDK trực tiếp.
- Quản lý `ACSCurrent`, `ACSPrevious`, TTL cache, refresh, rotation, revoke và kết nối JDBC.
- Xây dựng runbook cho KMS outage, rotation failure, leak incident và scheduled deletion.
- Đo hoạt động, cảnh báo, kiểm soát chi phí, và thực hành trên tài nguyên thử nghiệm.

**Phạm vi kỹ thuật:** Java 17/21, Spring Boot 3.x, Alibaba Cloud KMS, ECS và ACK. Tên API, SDK, menu console, network endpoints và chi phí có thể thay đổi theo region, edition, loại instance và ngày phát hành. Luôn kiểm tra tài liệu của **môi trường thực tế** trước khi thực hiện tác vụ quản trị hoặc rotation.

## 2. Những khái niệm dễ nhầm

| Thành phần | Vai trò | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Secret value** | Giá trị bí mật để xác thực với hệ thống đích | Password RDS, OAuth client secret, API key | Không đưa vào Git, image, log, dump hoặc response. |
| **KMS encryption key** | Khóa để mã hóa secret value trong KMS | Symmetric key trong KMS instance | Không đồng nhất với password; key và secret phải cùng KMS instance theo mô hình hiện hành. |
| **RAM role + STS** | Danh tính ứng dụng và quyền truy cập API Alibaba Cloud | ECS instance RAM role, ACK RRSA | Ưu tiên temporary credentials thay cho AccessKey dài hạn. |
| **Secret name/ARN** | Định danh giá trị được quản lý | `prod/orders/rds-application` | Là metadata, không phải secret value; tránh tên/tag tiết lộ dữ liệu nhạy cảm. |
| **Stage label/version** | Chọn phiên bản secret được dùng | `ACSCurrent`, `ACSPrevious`, `ACSPending` | Label trỏ tới phiên bản, không chứng minh credential đó còn hiệu lực tại provider. |
| **Configuration thông thường** | Tham số không chứa credential | JDBC hostname, region, secret name, retry timeout | Có thể lưu trong ConfigMap/IaC theo chính sách. |

**Secrets Manager không thay thế RAM.** Ứng dụng vẫn phải chứng minh danh tính để được gọi `GetSecretValue`. Nếu gọi OSS bằng RAM role/STS đã đủ, **không nên tạo thêm RAM user AccessKey dài hạn để lưu trong KMS** rồi dùng AccessKey ấy gọi OSS. Việc chuyển một bí mật từ `application.yml` sang KMS nhưng hardcode một AccessKey “gốc” khác để đọc KMS chỉ di chuyển vấn đề.

### 2.1. Vì sao cách lưu secret phổ biến vẫn có rủi ro?

| Cách lưu | Lợi ích | Hạn chế |
| --- | --- | --- |
| Hardcode Java/`application.yml` | Dễ dựng demo | Giá trị tồn tại trong Git history, binary, code review và artifact; rotation đòi sửa/deploy. |
| Biến môi trường chứa plaintext | Tích hợp container dễ | Có thể bị lộ qua CI logs, process env, debug hoặc manifest; process không tự thấy giá trị mới. |
| Kubernetes Secret | Pod volume và RBAC thuận tiện | **Base64 không phải mã hóa**; phải bảo vệ etcd/backup, RBAC, kubelet và secret encryption. |
| File plaintext | Hợp ứng dụng legacy | Có thể lộ qua image layer, snapshot, volume hoặc quyền file. |
| KMS Secrets Manager + workload identity | Truy xuất tập trung, audit, rotation/version | Cần thiết kế IAM/network, cache, refresh, outage handling; plaintext vẫn tồn tại trong memory khi sử dụng. |

Không có cơ chế nào khiến secret không bao giờ hiện dưới dạng plaintext: ứng dụng phải nhận giá trị thật để xác thực với DB/provider. Hệ thống quản lý bí mật giúp giảm phạm vi phơi bày và thời gian tồn tại của giá trị, **không thay thế bảo vệ process/host, vá CVE, network isolation và least privilege**.

## 3. Thành phần của KMS Secrets Manager

Một triển khai thường cần:

1. **KMS instance**: được mua/kích hoạt và ở trạng thái Enabled, có region, secret quota, gateway và mức công suất phù hợp.
2. **Symmetric encryption key**: bảo vệ secret value; key và secret thuộc **cùng KMS instance**. Kiểm tra key state, key policy và quy trình backup/recovery.
3. **Secret metadata**: name, type, ARN, tags, encryption key, thời gian tạo và rotation policy. Theo tài liệu KMS, metadata **không được mã hóa theo cùng cơ chế như secret value**; không đặt token/password vào tags/description.
4. **Secret versions**: mỗi giá trị được cập nhật vào một version với version ID và stage labels.
5. **RAM và secret/key policies**: quy định principal nào được đọc, cập nhật, rotate, thay policy hoặc delete.
6. **Client SDK/Agent**: ứng dụng nhận plaintext secret qua kết nối được xác thực và mã hóa, sử dụng cache/refresh theo policy.
7. **ActionTrail/observability**: theo dõi tác vụ quản lý và các truy cập được ghi nhận, đồng thời quan sát lỗi/độ trễ trong ứng dụng.

```mermaid
flowchart LR
    ADM["Security admin / IaC"] -->|"Create + policy + rotate"| K["KMS instance<br/>Secrets & symmetric key"]
    ID["ECS RAM role / ACK RRSA<br/>STS temporary credentials"] --> APP["Java/Spring Boot"]
    APP -->|"GetSecretValue over TLS"| K
    K -->|"ACSCurrent plaintext response"| APP
    APP -->|"DB credential"| DB["RDS / PolarDB"]
    APP -->|"API token"| API["Partner service"]
    K -. "Audit events" .-> AT["ActionTrail → SLS/OSS"]
    APP -. "Redacted metrics" .-> MON["ARMS / Prometheus"]
```

KMS mã hóa dữ liệu lúc lưu, nhưng sau khi xác thực và kiểm tra quyền, API trả plaintext cho ứng dụng **qua TLS**. Tuyệt đối không log đối tượng response `SecretInfo` vì nó có thể chứa secret value. Secret read permission cần riêng với quyền quản trị instance hoặc thay đổi encryption key.

### 3.1. Phân biệt Secrets Manager với KMS key rotation

Đổi **encryption key** và đổi **credential value** là hai việc khác nhau. Nếu một RDS password bị lộ, chỉ rotate khóa mã hóa tại KMS **không làm** password cũ mất khả năng đăng nhập RDS. Ngược lại khi rotate password, cần cập nhật secret version và các consumers, dù KMS encryption key không thay đổi.

Đừng disable/delete encryption key để “khóa người dùng” nếu không hiểu hậu quả: ứng dụng có thể không đọc được mọi secret được bảo vệ bởi key đó. Muốn thu hồi quyền của một workload, thường nên sửa RAM/secret policy; muốn thu hồi credential đã lộ, rotate/revoke chính credential tại hệ thống đích.

## 4. Chọn loại secret phù hợp

| Loại | Nội dung | Rotation | Điểm cần biết |
| --- | --- | --- | --- |
| **Generic secret** | API key, OAuth key, password của service tự quản lý, chuỗi/binary | Lưu version mới bằng console/`PutSecretValue`; rotation định kỳ cần automation riêng, ví dụ Function Compute | KMS không tự đổi password ở provider; generic hỗ trợ custom stage labels. |
| **RAM secret** | AccessKey pair của RAM user | KMS managed rotation theo lịch hoặc thủ công | Ưu tiên role/STS nếu có thể thay vì quản lý long-lived AccessKey. |
| **RDS database secret** | RDS account/password | KMS managed, chế độ single-account hoặc dual-account | Dual-account hợp workload cần HA, single-account có thể gây khoảng gián đoạn ngắn. |
| **PolarDB database secret** | PolarDB MySQL/PostgreSQL account/password | KMS managed **dual-account** theo hướng dẫn hiện hành | Không mặc định có single-account/import như RDS. |
| **Redis/Tair database secret** | Redis/Tair account/password | Managed dual-account | Cần xác minh quyền nhất quán trên cả hai tài khoản. |
| **ECS secret** | Password đăng nhập hoặc SSH key pair của ECS | KMS managed rotation | Không phải cách thay thế cho RAM role gọi API Alibaba Cloud. |

**Chú ý quan trọng:** với managed RAM/database/ECS secrets, sau khi giao cho KMS quản lý, nên thực hiện các lần rotate **thông qua KMS**. Tự sửa hoặc xóa account/password ngay trong RDS/RAM/ECS có thể khiến version KMS không đồng bộ và rotation lần sau thất bại.

### 4.1. Generic secret không tự cập nhật hệ thống đích

Ví dụ lưu credential đối tác trong secret `prod/orders/partner-api`:

```json
{
  "clientId": "partner-orders",
  "clientSecret": "DUMMY_EXAMPLE_ONLY"
}
```

Đây là **chuỗi giả**. Nếu bạn đổi `clientSecret` trong KMS thành `DUMMY_B` nhưng đối tác vẫn chỉ chấp nhận `DUMMY_A`, các API calls sẽ bị từ chối. Rotation generic cần phối hợp: tạo credential B **tại đối tác**, test, cập nhật KMS `ACSCurrent`, chuyển consumers và sau đó revoke A. Nếu provider không hỗ trợ hai khóa đồng thời, cần maintenance/overlap strategy khác.

Với database tự vận hành trên ECS, generic secret cũng **không tự chạy lệnh SQL đổi password**. Dùng managed database secret khi dịch vụ RDS/PolarDB thuộc loại KMS hỗ trợ và yêu cầu tự động thay credential, nhưng vẫn phải xác minh connection pool của ứng dụng nhận giá trị mới.

### 4.2. Phân biệt RDS single-account và dual-account

| Mô hình | Cách xoay vòng | Hệ quả |
| --- | --- | --- |
| **Single-account** | KMS đổi password của **cùng một account** | Trong thời điểm chuyển, password cũ có thể không còn dùng được trước khi app nhận password mới; cần retry/refresh và chuẩn bị gián đoạn ngắn. |
| **Dual-account** | KMS luân phiên **hai tài khoản** có quyền tương đương | Hạn chế gián đoạn khi đổi credential, nhưng consumer phải dùng **username và password mới**; không hardcode username. |

Theo tài liệu KMS, RDS có hai phương thức, PolarDB hỗ trợ dual-account. Không ủy quyền **cùng một RDS account** cho nhiều RDS secrets độc lập: khi một secret rotate, các secret còn lại có thể chứa password đã lỗi thời.

## 5. Vòng đời secret từ inventory tới hủy

```mermaid
flowchart TD
    I["Inventory / owner / data classification"] --> C["Create KMS instance + key + secret"]
    C --> P["Configure RAM + key/secret policies"]
    P --> D["Distribute name / identity, not plaintext"]
    D --> A["Application reads ACSCurrent"]
    A --> U["Use with cache + refresh monitoring"]
    U --> X{"Scheduled rotation<br/>or suspected compromise?"}
    X -->|Schedule| N["Issue new credential/version"]
    X -->|Incident| Q["Contain → revoke / rotate urgently"]
    N --> T["Validate new credential / overlap"]
    Q --> T
    T --> S["Switch consumers to new credential"]
    S --> R["Revoke old credential safely"]
    R --> U
    U --> E{"No consumers left?"}
    E -->|Yes| Z["Revoke access, schedule deletion"]
    Z --> F["Recovery period / final deletion"]
```

### 5.1. Inventory phải bao gồm runtime consumers

| Thuộc tính | Ví dụ | Lý do |
| --- | --- | --- |
| Tên/type | `prod/orders/rds-app` / RDS dual-account | Biết chính sách rotate và API truy cập. |
| Owner/team | `orders-platform` | Xác định người trực, phê duyệt, thực hiện khắc phục. |
| Region/instance | `ap-southeast-1` / KMS ID | Tránh client trỏ sai KMS instance. |
| Workload sử dụng | ACK namespace, service account, ECS role, Jobs | Biết ai phải refresh khi rotate. |
| Next/last rotation | Theo policy phê duyệt | Cảnh báo quá hạn hoặc rotation thất bại. |
| Access policy và review | Role được đọc, người quản trị | Audit least privilege, tránh quyền cũ tồn tại. |
| Retention/deletion status | Active, Retiring, DeletionScheduled | Không xóa secret khi CronJob còn chạy. |

Đừng chỉ xem Deployment: CronJob chạy ban đêm, init container, sidecar, CI scripts, background workers và phiên bản ứng dụng cũ cũng có thể dùng credential. Mỗi secret cần có **owner** và người nhận cảnh báo; không để secret “vô chủ” trong registry.

### 5.2. Các bước tạo secret

1. Mua/kích hoạt KMS instance đúng **region/secret quota/VPC**; xác nhận trạng thái Enabled.
2. Tạo symmetric key cùng instance, quyền sử dụng key theo chính sách và loại secret cần tạo.
3. Trong KMS console → **Resources → Secrets**, chọn generic/RAM/database/ECS, đặt tên rõ môi trường, tags và description **không nhạy cảm**.
4. Với managed type, chỉ định tài nguyên nguồn và cấu hình rotation mode/interval theo **tài liệu loại secret**; ví dụ RDS có single/dual-account.
5. Gán RAM/secret policy: runtime chỉ đọc một số secrets cụ thể; rotation worker có quyền cập nhật; admin có quyền quản lý policy.
6. Từ workload thử nghiệm, gọi `GetSecretValue` và xác minh **đăng nhập thực tế vào DB hoặc API đối tác**, không chỉ kiểm tra status HTTP 200.

### 5.3. `ACSCurrent`, `ACSPrevious` và `ACSPending`

```text
Ban đầu:
  secret / version v1  <- ACSCurrent (credential A)

Khi rotate:
  version v2            <- ACSPending (trong giai đoạn chuyển)
  version v1            <- ACSCurrent

Sau khi hoàn tất:
  version v2            <- ACSCurrent (credential B)
  version v1            <- ACSPrevious (credential A)
```

Stage labels là **con trỏ**, không sao chép giá trị secret. `GetSecretValue` mặc định trả version có `ACSCurrent` theo tài liệu KMS. **Chỉ generic secret** hỗ trợ custom stage labels. Một version cũ vẫn tồn tại trong KMS không đảm bảo mật khẩu cũ vẫn hoạt động ở database/provider: provider có thể đã revoke A.

Generic secret có giới hạn số version (tài liệu hiện hành nêu **10**); bản cũ không còn gắn stage label có thể bị tự loại khi vượt giới hạn. Không coi `ACSPrevious` là backup vĩnh viễn; lập kế hoạch rollback rotation theo **trạng thái hệ thống đích**, không chỉ nhãn KMS.

### 5.4. Thu hồi và xóa có kiểm soát

1. Xác minh tất cả consumers/Jobs/backup scripts đã chuyển khỏi secret hoặc ngừng chạy.
2. Revoke quyền RAM và credential tại provider theo thứ tự phù hợp với thời gian hết hiệu lực.
3. Tạo approval cho hành động delete; khi được hỗ trợ, dùng **scheduled deletion 7–30 ngày** để có recovery window, hạn chế quyền Delete Immediately.
4. Trong recovery window, kiểm tra không có ứng dụng nào bị lỗi do secret sắp xóa; chỉ hoàn tất xóa sau xác minh.
5. Ghi bằng chứng audit: owner, lý do, ngày, nguồn tài nguyên và người phê duyệt.

**Xóa RDS/PolarDB secret ở KMS không tự xóa account/password tại database**; cần quy trình xử lý account còn lại riêng. Không hủy KMS instance hoặc disable encryption key khi còn secrets cần truy xuất.

## 6. Mạng, identity và quyền truy xuất

### 6.1. Workload identity thay cho AccessKey dài hạn

**ECS:** sử dụng instance RAM role và temporary STS credentials từ instance metadata qua credential provider được hỗ trợ. Không hardcode AccessKey của tài khoản chủ trong image, source hoặc environment. Một ECS instance thường chỉ gắn một RAM role, vì thế phải quản lý quyền các ứng dụng chia sẻ instance cẩn thận.

**ACK:** ưu tiên **RAM Roles for Service Accounts (RRSA)**, sử dụng OIDC/STS để cấp quyền theo Pod/ServiceAccount. Kiểm tra trust policy, OIDC provider, role ARN và quyền tài nguyên của **đúng** KMS secret. Không để mọi Pod mặc định thừa kế quyền đọc tất cả secrets từ một node RAM role.

**Function Compute:** dùng execution identity/role có quyền riêng cho automation rotation; không dùng cùng role read-only của ứng dụng. Với hệ thống ngoài Alibaba Cloud, đánh giá OIDC federation/STS hoặc kết nối có kiểm soát thay vì mặc định dùng AccessKey dài hạn.

```text
Anti-pattern:
  App muốn tránh hardcode DB password
  → đưa DB password vào KMS
  → hardcode ALIBABA_CLOUD_ACCESS_KEY_SECRET trong Dockerfile
  → chỉ chuyển bí mật gốc sang loại khác!

Tốt hơn:
  App có workload identity (ECS RAM role / ACK RRSA)
  → temporary STS + scoped RAM policy
  → GetSecretValue cho đúng secret
  → DB/API dùng credential được đọc ở runtime
```

### 6.2. Shared và dedicated gateway

| Gateway | Access path | Khi sử dụng | Chú ý |
| --- | --- | --- | --- |
| **Shared public endpoint** | Public network | Quản trị hoặc workload ngoài VPC nếu được phép | TLS, RAM auth, egress protection và audit. |
| **Shared VPC endpoint** | Alibaba Cloud VPC theo region hỗ trợ | ECS/ACK cùng region, nhu cầu truy xuất thông thường | Kiểm tra khả dụng theo region và cấu hình network access rule. |
| **Dedicated KMS instance gateway** | KMS private network | VPC workloads yêu cầu kiểm soát và throughput | Endpoint theo instance; dùng **instance CA certificate** để xác minh TLS. |

Ví dụ dạng địa chỉ:

```text
Shared public:  kms.<region>.aliyuncs.com
Shared VPC:     kms-vpc.<region>.aliyuncs.com
Dedicated:      <kms-instance-id>.cryptoservice.kms.aliyuncs.com
```

**Không ghép URL theo phỏng đoán**: endpoint thực phải lấy từ KMS console và tài liệu dành cho region/instance. Shared gateway hỗ trợ management OpenAPI; dedicated gateway hỗ trợ những API data-plane được quy định, như secret retrieval, nhưng không thay thế shared gateway cho mọi tác vụ tạo/sửa/xóa secret. Với dedicated gateway, tải và tin cậy **instance CA certificate**; không đặt chế độ bỏ qua TLS validation để “sửa nhanh” lỗi handshake.

Khi KMS instance ở VPC khác với Pod/ECS, kiểm tra **VPC binding, route, PrivateZone/DNS, NetworkPolicy và security groups**. Một Pod có outbound Internet không đồng nghĩa truy cập được dedicated private endpoint.

### 6.3. Phân quyền RAM tối thiểu

| Identity | Chỉ cần | Tránh cấp |
| --- | --- | --- |
| **Application** | `GetSecretValue` với ARN của một/vài secrets cùng environment | Create/Delete/Rotate, read secrets ở tất cả service, KMS admin. |
| **Rotation worker** | Read/Put/Rotate secret và đổi credential tại provider được phép | KMS instance admin toàn cục, AccessKey root. |
| **Security/platform admin** | Quản lý key/secret/permissions và phê duyệt delete | Dùng trực tiếp identity admin trong Pod hoặc CI pipeline thường ngày. |

KMS hỗ trợ identity-based RAM policies và resource-based policies; quyền hiệu lực phụ thuộc cả role trust, action, ARN, key/secret policy và conditions. Không copy mẫu policy `Resource: "*"` vào production. Những system policies cấp quyền quản trị cho bước **provisioning** không phải quyền nên cấp cho ứng dụng chỉ đọc.

## 7. Java/Spring Boot lấy secret bằng Secrets Manager Client SDK v2

Đối với ứng dụng Java, Alibaba Cloud cung cấp **Secrets Manager Client** với cơ chế cache, refresh và retry. SDK v2 hỗ trợ Java 8+ và các loại identity cloud-native như ECS RAM role, OIDC role ARN hoặc default credential chain. Nó đọc secret value, **không** thay thế SDK quản trị khi cần tạo/xóa secrets. Phương thức của ví dụ dưới được đối chiếu với repository SDK v2 của Alibaba Cloud.

### 7.1. Dependency Maven

```xml
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-secretsmanager-client-v2</artifactId>
    <version>2.0.2</version>
</dependency>
```

**Phiên bản 2.0.2 chỉ là ví dụ đã được nêu trong README SDK**, không mặc định là release mới nhất vào mọi thời điểm. Pin một phiên bản được tổ chức kiểm thử, rà soát CVE và tài liệu Java SDK. Một số bản tài liệu có biểu diễn package `V2.0` trong code mẫu trong khi repository thực tế dùng `com.aliyuncs.kms.secretsmanager.client.v2`; dùng package/IDE theo artifact thực đã tải, không trộn SDK v1 và v2.

### 7.2. Cấu hình chỉ chứa tham chiếu, không chứa mật khẩu

```yaml
app:
  kms:
    region: ${ALIBABA_CLOUD_REGION:ap-southeast-1}
    partner-secret-name: ${PARTNER_SECRET_NAME:prod/orders/partner-api}
```

Ví dụ `secretsmanager.properties` dành cho **ECS instance RAM role** qua shared VPC gateway khi endpoint này được region hỗ trợ:

```properties
credentials_type=ecs_ram_role
credentials_role_name=orders-kms-read-role
cache_client_region_id=[{"regionId":"ap-southeast-1","endpoint":"kms-vpc.ap-southeast-1.aliyuncs.com","vpc":"true"}]
```

Các giá trị region, endpoint, role name **chỉ minh họa**; với ACK RRSA/OIDC phải dùng cơ chế `credentials_type=oidc_role_arn` hoặc default credential chain cấu hình đúng theo SDK v2, **không** mặc nhiên copy `ecs_ram_role` vào Pod bất kỳ. File properties trên có thông tin identity/endpoint nhưng **không chứa AccessKey Secret**. Kiểm tra credential provider thật của runtime để bảo đảm không rơi ngược về một khóa dài hạn từ môi trường phát triển.

### 7.3. Spring Boot adapter không in secret value

Giả sử `prod/orders/partner-api` chứa generic secret JSON với `clientSecret`:

```java
import com.aliyuncs.kms.secretsmanager.client.v2.SecretCacheClient;
import com.aliyuncs.kms.secretsmanager.client.v2.SecretCacheClientBuilder;
import com.aliyuncs.kms.secretsmanager.client.v2.model.SecretInfo;
import com.aliyuncs.kms.secretsmanager.client.v2.service.BaseSecretManagerClientBuilder;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class KmsClientConfiguration {
    @Bean
    SecretCacheClient secretCacheClient(
            @Value("${app.kms.region}") String region) throws Exception {
        return SecretCacheClientBuilder.newCacheClientBuilder(
                BaseSecretManagerClientBuilder.standard()
                        .withRegion(region)
                        .build()
        ).build();
    }
}

@Component
class PartnerCredentialReader {
    private final SecretCacheClient client;
    private final ObjectMapper json;
    private final String secretName;

    PartnerCredentialReader(
            SecretCacheClient client,
            ObjectMapper json,
            @Value("${app.kms.partner-secret-name}") String secretName) {
        this.client = client;
        this.json = json;
        this.secretName = secretName;
    }

    String getCurrentSecret() throws Exception {
        SecretInfo info = client.getSecretInfo(secretName);
        // KHÔNG log info hoặc info.getSecretValue().
        JsonNode node = json.readTree(info.getSecretValue());
        String token = node.path("clientSecret").asText();
        if (token.isBlank()) {
            throw new IllegalStateException("Invalid credential schema");
        }
        return token;
    }
}
```

Mẫu này minh họa **adapter đọc secret**, chưa gồm caller tới API đối tác. `ObjectMapper` phải được cung cấp bởi Spring Boot/Jackson; `token` chỉ nên được dùng trong HTTP adapter có endpoint allowlist, TLS và request deadline. Mẫu dành cho **secret dạng text/JSON**; với binary secret phải kiểm tra `SecretDataType` và cách đọc giá trị byte của SDK. Tái sử dụng **một** client theo vòng đời ứng dụng, không tạo client mới cho từng HTTP request; khi shutdown, giải phóng tài nguyên bằng lifecycle API có trong **phiên bản SDK thực tế**.

**Đặc biệt quan trọng:** nhiều ví dụ SDK in `SecretInfo` để chứng minh đã lấy được dữ liệu. Trong production **tuyệt đối không dùng `System.out.println(secretInfo)`**, serialize đối tượng này vào log hay đưa vào exception body; `SecretInfo` có thể chứa toàn bộ giá trị rõ.

### 7.4. Dedicated gateway và certificate

Với dedicated KMS gateway, SDK cần được cấu hình endpoint thuộc instance và **CA certificate**:

```properties
credentials_type=ecs_ram_role
credentials_role_name=orders-kms-read-role
cache_client_region_id=[{"regionId":"ap-southeast-1","endpoint":"<kms-instance-id>.cryptoservice.kms.aliyuncs.com","caFilePath":"/var/run/kms/instance-ca.pem"}]
```

Mount CA từ nguồn đáng tin cậy, kiểm tra ownership, quyền file và cơ chế cập nhật CA. Không bật `ignoreSslCerts=true` hay chế độ `insecure` để vượt lỗi handshake production. Cũng không đồng nhất KMS instance CA với **encryption key** dùng mã hóa secret: CA phục vụ **xác thực endpoint TLS**.

### 7.5. Lỗi cần xử lý trong ứng dụng

- `AccessDenied`/`403`: xác minh RAM role, trust policy, secret ARN/key policy; không retry mãi với quyền không hợp lệ.
- `SecretNotFound`/`404`: kiểm tra region, secret name, trạng thái xóa và version; không tự lấy một secret khác làm fallback.
- Network timeout, 5xx hoặc throttling: retry **có giới hạn, backoff và jitter**, không gây request storm.
- Secret JSON không đúng schema: fail closed và báo owner; không trả plaintext về client.
- Ứng dụng đã lấy secret mới nhưng DB/API vẫn fail auth: kiểm tra rotation ở **provider**, credential đang cache và các pool/connections cũ.

## 8. Tích hợp KMS với ACK: SDK, Agent hay CSI?

Ba lựa chọn đều cần identity và phân quyền đúng. Lựa chọn nào tốt hơn phụ thuộc ngôn ngữ ứng dụng, khả năng hot-reload và việc chấp nhận plaintext ở file/Kubernetes:

| Phương thức | Giá trị bí mật đến ứng dụng thế nào? | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| **Java SDK + ACK RRSA** | KMS trả qua TLS vào bộ nhớ Java | Chủ động kiểm soát refresh/caching, không cần ghi Secret vào Kubernetes API | Phải thiết kế code/lifecycle và STS credential provider phù hợp. |
| **KMS Agent sidecar + RRSA** | Local HTTP từ agent (agent cache bí mật trong memory) | Hợp microservices nhiều ngôn ngữ, giảm mã SDK riêng | Bảo vệ local API, giới hạn Pod access/sidecar và agent metrics. |
| **Secrets Store CSI provider** | Mounted files trong Pod; tùy cấu hình có thể sync sang Kubernetes Secret | Ít thay đổi code của app legacy, tích hợp file-based config | File permissions, rotation poll, Kubernetes Secret RBAC và app reload cần kiểm chứng. |
| **Inject Kubernetes Secret thành ENV** | Plaintext trong process environment | Dễ tích hợp framework | **ENV không đổi động** khi source secret đổi; thường phải restart/rollout. |

Đối với ACK, [CSI Secrets Store provider for Alibaba Cloud](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-csi-secrets-store-provider-alibabacloud-to-import-alibaba-cloud-kms-service-credentials) có hướng dẫn dùng **RRSA** (trong phạm vi cluster Kubernetes được hỗ trợ) hoặc các cơ chế quyền khác. Ưu tiên quyền theo Pod; không cấp cho worker node quyền đọc mọi secret chỉ để sử dụng một CSI provider.

**Một cảnh báo quan trọng:** khi mount secret thành file, ứng dụng có thể phải **mở lại file, reload cấu hình, làm mới connection pool hoặc restart** thì giá trị mới có hiệu lực. Bản thân CSI rotation hoặc cập nhật Kubernetes Secret **không làm** Java `System.getenv` hoặc password đã chốt trong Spring datasource tự thay đổi. Nếu đồng bộ vào Kubernetes Secret, bảo vệ **etcd encryption, RBAC, backup, audit và namespace boundaries**.

### 8.1. Điều gì cần kiểm tra từ Pod?

```bash
# Các lệnh chỉ xem trạng thái, không in giá trị Secret.
kubectl -n orders get serviceaccount orders-api -o yaml
kubectl -n orders get pods -l app=orders-api -o wide
kubectl -n orders describe pod <orders-api-pod>

# Xem deployment có chỉ tới đúng ServiceAccount không:
kubectl -n orders get deploy orders-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}'
```

Không dùng `kubectl get secret ... -o yaml` rồi dán vào ticket/Chat: dữ liệu có thể xuất dưới Base64 và dễ giải mã. Nếu debug CSI/agent, chỉ lấy exit status, tên tài nguyên, trace IDs đã được lọc và error category; không bật log toàn bộ secret value.

## 9. Rotation với JDBC và connection pools

KMS có thể hoàn tất managed rotation, nhưng **Java process vẫn sử dụng username/password cũ** nếu cấu hình JDBC được đọc một lần tại lúc khởi động. Điều này đặc biệt quan trọng với Spring Boot + HikariCP.

```mermaid
sequenceDiagram
    participant K as KMS
    participant D as RDS/PolarDB
    participant A as Java app
    participant H as HikariCP
    K->>D: Rotate credential / switch account
    K->>K: ACSCurrent -> new version
    Note over A,H: SDK cache hoặc pool còn có thể dùng credential cũ
    A->>K: GetSecretValue (refresh)
    K-->>A: username + password mới
    A->>H: Refresh connection acquisition strategy
    H->>D: Test new login
    D-->>H: Success
    H->>H: Drain old connections safely
```

### 9.1. Phân biệt secret refresh với DB pool refresh

**`getSecretInfo(...)` trả dữ liệu mới không đồng nghĩa tất cả JDBC connections đổi credential.** Một pool có thể:

- Giữ các kết nối đã xác thực trước rotation; thời gian hiệu lực của connection còn phụ thuộc database.
- Tiếp tục tạo connection mới bằng password cũ từ cấu hình ban đầu.
- Gây authentication failures khi tài khoản cũ bị thu hồi, dù health check đơn giản vẫn xanh nhờ connection cũ.
- Chứa nhiều transaction đang chạy; đóng ồ ạt toàn bộ kết nối có thể làm rollback và gây lỗi nghiệp vụ.

Alibaba Cloud có **Secrets JDBC client** hỗ trợ RDS credentials và generic secrets theo format database nhất định (ví dụ `{"AccountName":"...","AccountPassword":"..."}`), với các connection pools/integrations được liệt kê trong tài liệu. **Không mặc định HikariCP của mọi phiên bản được SDK refresh tự động**; phải kiểm tra support matrix và kiểm thử rotation. Với pool không có integration phù hợp, một chiến lược đáng tin cậy là tạo và validate pool mới với credential hiện hành, chuyển luồng dùng pool mới rồi **drain pool cũ** trong timeout có kiểm soát.

### 9.2. Quy trình RDS rotation an toàn

1. Chọn **dual-account** nếu được hỗ trợ và yêu cầu uptime cao; xác minh cả hai DB accounts có quyền nghiệp vụ cần thiết.
2. Đọc **cả username và password** từ managed secret; không hardcode username vì dual-account có thể thay account giữa lần rotate.
3. Đo baseline: số active/pending connections, authentication errors, p95 SQL latency và transaction failures.
4. Thử rotate trong **staging** bằng KMS, trong lúc có một workload tạo giao dịch thật trên RDS test.
5. Quan sát thời điểm secret `ACSCurrent` đổi, thời điểm ứng dụng làm mới cache, thời điểm pool tạo kết nối mới và số lượng lỗi auth.
6. Bật retry **chỉ cho thao tác an toàn và có idempotency**. Tránh retry vô hạn giao dịch ghi không rõ đã commit, kẻo tạo đơn hàng trùng.
7. Xác nhận tất cả replicas dùng credential mới, cập nhật runbook, chỉ kích hoạt production rotation khi test đạt SLO.

Với **single-account**, KMS đổi password của chính account đó và có thể có khoảng ngắn connection mới bị từ chối trước khi app refresh; không thể đảm bảo zero-downtime chỉ bằng cách giảm TTL. Với **PolarDB managed secret**, tài liệu hiện hành mô tả dual-account; không áp giả định single-account nếu edition không hỗ trợ.

## 10. Rotation generic và thời gian chồng lấp

Generic secret có thể chứa API key của đối tác, token nội bộ hay password DB tự vận hành. Vì KMS không tự cập nhật provider, cần phối hợp theo thứ tự:

1. **Prepare B:** phát hành credential B mới **ở provider**. Nếu hỗ trợ hai khóa đồng thời, giữ A hoạt động trong thời gian chuyển.
2. **Test B:** xác minh endpoint, quyền tối thiểu, hạn mức và giá trị mới bằng integration test không log plaintext.
3. **Publish B:** ghi version v2 trong KMS qua console/`PutSecretValue`, làm `ACSCurrent` trỏ tới B.
4. **Refresh consumers:** cache refresh, reload file/SDK hoặc rolling restart theo phương thức integration thực.
5. **Observe:** đo tỷ lệ auth success, request lỗi, cache age và số consumers đã chuyển; không dựa vào việc “version mới đã lưu” để khẳng định hoàn tất.
6. **Revoke A:** khi đã có bằng chứng chuyển tiếp và đã qua overlap window, thu hồi khóa A ở provider; invalidate cache/lưu trữ A.
7. **Audit:** ghi commit/ticket/version ID, kết quả test và thời điểm revoke.

Nếu provider chỉ cho **một** credential hiệu lực mỗi lúc, cần cân nhắc scheduled maintenance, graceful retry hoặc đổi phương thức auth sang short-lived tokens thay vì hứa zero downtime. Với rotation **định kỳ** generic, có thể sử dụng **Function Compute**, nhưng automation phải đổi giá trị tại provider, test, cập nhật KMS và rollback/compensate khi xảy ra lỗi; chỉ tạo version mới theo lịch là chưa đủ.

## 11. Cache, refresh và sự cố KMS

Đọc KMS mỗi request có thể làm tăng latency, số API calls và tính phụ thuộc vào mạng; cache quá lâu lại khiến ứng dụng dùng credential đã hết hiệu lực. Secrets Manager Client hỗ trợ cache/refresh nhưng **cần xem cấu hình của phiên bản SDK cụ thể**.

| Quyết định | Câu hỏi | Policy minh họa để thử nghiệm |
| --- | --- | --- |
| **Cache TTL / refresh** | Bao lâu ứng dụng kiểm tra version mới? | Ví dụ 5–15 phút, phải nhỏ hơn overlap window; đây không phải default bắt buộc. |
| **Startup** | KMS không đọc được khi khởi động? | Thường fail closed nếu chưa có credential hợp lệ, tránh hardcoded fallback. |
| **Stale cache** | Có dùng giá trị cũ khi KMS lỗi tạm không? | Chỉ khi provider vẫn chấp nhận và security cho phép, với TTL/grace giới hạn. |
| **Retry** | Lỗi nào có khả năng phục hồi? | Retry 5xx/throttling/network có backoff/jitter; không retry 403/404 mãi. |
| **Refresh concurrency** | Nhiều Pod đồng thời refresh gây đột biến? | Jitter, cache và rate control, tránh thundering herd. |
| **Revocation** | Khi nghi secret bị lộ, cache cũ có nên còn hiệu lực? | Không; invalidate/refresh và revoke theo incident procedure. |

### 11.1. Không có “stale secret” an toàn trong mọi tình huống

KMS timeout tạm thời nhưng API key A còn hiệu lực khác hẳn việc A đã bị revoke vì bị lộ. Một khoảng stale grace có thể giúp dịch vụ vượt network glitch ở trường hợp đầu; với trường hợp thứ hai stale cache kéo dài có thể tạo rủi ro hoặc authentication failures. Quyết định phải có **chính sách bảo mật, deadline, cảnh báo và fail-safe behavior**, không để cache vô hạn.

Secret trong JVM heap vẫn là **plaintext trong bộ nhớ**, có thể xuất hiện trong heap/core dumps. Hạn chế heap dumps ở production, phân quyền APM/diagnostics và lưu giữ dữ liệu nhạy cảm trong thời gian cần thiết. Java `String` immutable nên không thể bảo đảm xóa ngay mọi bản sao; cần bảo vệ process/host và giảm giữ token trong object caches của ứng dụng.

### 11.2. Những lỗi nên phân loại

| Lỗi/dấu hiệu | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| `AccessDenied` hoặc HTTP 403 | STS role/secret policy/key policy thiếu quyền, RRSA trust sai | Identity thực, role ARN, resource ARN, region, audit. |
| `SecretNotFound`/404 | Sai tên/region, secret chưa tạo hoặc đã xóa | Secret inventory và stage, namespace/env config. |
| Timeout từ Pod | VPC routing, endpoint, DNS/PrivateZone, network policy, instance gateway | Kết nối từ chính Pod, KMS instance status, route/SG. |
| TLS handshake failure | Dedicated CA thiếu/sai, certificate/hostname mismatch | Truststore, CA, endpoint và phiên bản SDK. |
| `Rejected.Disabled` | KMS encryption key/instance disabled | Key state, subscription expiry và audit changes. |
| DB auth lỗi sau rotate | SDK cache cũ, Hikari chưa refresh, dual-account username đổi | `ACSCurrent`, pool connection creation, DB user, rotation logs. |
| SDK v2 không nhận ClientKey | SDK v2 dùng credential types khác v1 | Dùng RAM/STS/OIDC/instance role theo phiên bản. |
| KMS calls tăng và phí cao | Tạo client per request, TTL quá ngắn, retry storm | Cache hit/miss, QPS, error distribution, billing. |
| Secret đã đổi nhưng Java dùng cũ | Environment không reload, mounted file chưa read lại, pool giữ password | Integration method, refresh, rolling restart. |

### 11.3. Thử khôi phục có kiểm soát

Trong **môi trường test**, mô phỏng KMS timeout bằng network policy test hoặc mock client; không cố tình cắt mạng production. Đo: startup failures, request failures, cache age, KMS latency, retry rate và thời gian phục hồi. Cần kiểm tra cả tình huống **KMS được phục hồi nhưng DB password đã đổi trong lúc outage**; việc đọc secret trở lại không đủ nếu kết nối JDBC mới vẫn dùng username cũ.

## 12. Audit, security events và chỉ số vận hành

KMS tích hợp **ActionTrail** cho sự kiện quản lý và một số thao tác API được ghi nhận, có thể chuyển vào **Simple Log Service (SLS)** để tìm kiếm hoặc **Object Storage Service (OSS)** để lưu trữ audit. Phạm vi event thực phụ thuộc API/gateway/cấu hình trail; hãy phát sinh một request test và kiểm tra event coverage thay vì giả định mọi lần đọc của SDK/agent đều hiện trong cùng log.

### 12.1. Những sự kiện cần quan sát

- Tạo, sửa policy, rotate, schedule delete hoặc delete secrets production ngoài change window.
- Truy xuất `GetSecretValue` của role không mong đợi, tăng đột biến truy vấn hoặc `AccessDenied` liên tục.
- Rotation job failed, thiếu version mới, managed account verification failed.
- Key/instance disabled, gần hết hạn subscription, secret quota hoặc KMS QPS bị giới hạn.
- Hikari/DB authentication failures và API partner 401/403 tăng sau rotation.

### 12.2. Metrics đề xuất

| Metric nội bộ | Mục tiêu |
| --- | --- |
| `secret_fetch_total` theo result/error category | Thành công, lỗi quyền, timeout hoặc missing secret. |
| `secret_fetch_duration_seconds` | Theo dõi cache miss/KMS latency. |
| `secret_cache_age_seconds` | Biết cache quá tuổi/rotation overlap không đủ. |
| `secret_rotation_last_success_timestamp_seconds` | Cảnh báo missed schedule hoặc rotation failed. |
| `db_auth_failures_total`, Hikari active/pending/max | Đo tác động lên database lúc chuyển account. |
| `secret_consumer_refresh_lag_seconds` | Độ trễ từ KMS stage đổi đến khi consumer dùng phiên bản mới. |

Không đặt plaintext, secret token, full authorization header, `userId` hoặc `requestId` có cardinality cao trong metric labels. Nếu cần correlation, dùng trace/log đã phân quyền với operation, secret identifier được cho phép và request ID, **không** ghi `SecretInfo`. Biến tên secret cũng có thể là metadata nhạy cảm, cần xem xét trước khi đưa vào label cho toàn tổ chức.

## 13. Runbook khi nghi lộ secret

Một secret nghi bị lộ là **security incident**, không chỉ lỗi config:

1. **Contain:** giảm quyền/đường truy cập của credential bị nghi, phối hợp SRE và security để giữ dịch vụ trong giới hạn rủi ro.
2. **Identify:** xác định nguồn lộ (Git, Docker layer, CI logs, SLS, heap dump, máy nhân viên), loại secret, phạm vi quyền và khoảng thời gian phơi bày.
3. **Revoke/rotate:** đổi credential tại nguồn và KMS theo **loại**; dùng managed rotation qua KMS cho RDS/RAM/ECS, generic phải đổi ở provider trước/sau theo kế hoạch overlap.
4. **Propagate:** refresh SDK caches, mounted files, database pools và các Pod/Jobs; đảm bảo không còn consumer đang dùng credential cũ.
5. **Investigate:** xem ActionTrail, DB logs, provider API logs và VPC audit để biết có hành động trái phép; bảo quản bằng chứng được phân quyền.
6. **Verify:** kiểm tra login bằng credential mới, `p95/p99`, error rate, queue backlog và security policy; xác nhận secret cũ đã vô hiệu.
7. **Prevent:** sửa nguyên nhân lộ (secret scanning trong CI, Dockerfile, RBAC, debug logging), thêm alert và định kỳ review.

**Xóa secret khỏi commit mới nhất không đủ**: giá trị có thể còn trong Git history, image layers, cache và logs, nên phải **revoke credential thật**. Nếu phát hiện AccessKey Alibaba Cloud của tài khoản chủ bị lộ, ưu tiên incident response cấp cao và rà soát thao tác cloud trong giai đoạn ảnh hưởng, không chỉ thay một secret name.

## 14. Chi phí, dữ liệu và bảo mật hạ tầng

KMS Secrets Manager có chi phí phụ thuộc **KMS instance, quota secrets, tài nguyên/gateway, số lượt truy xuất và chính sách billing/region**, không có một giá cố định đúng cho mọi account. Cần dự toán số secrets theo service/environment, số Pod, tần suất refresh, peak KMS QPS, retention audit logs, instance HA và thời hạn gia hạn.

**Không giảm chi phí bằng cách cache vô hạn** rồi bỏ qua rotation. Cũng đừng tạo generic secret riêng cho từng request nếu ứng dụng chỉ có một API credential: thiết kế tên/owner và granularity cân bằng giữa least privilege, quota và chi phí.

Rà soát các vị trí plaintext có thể xuất hiện:

- Git, Terraform/ROS state, CI/CD variables, build cache, Docker image layers.
- Kubernetes Secrets, etcd backups, mounted volumes và process env.
- Java heap/thread/core dumps, APM agent snapshots, SLS logs, tracing attributes.
- Database drivers, connection strings, URL query parameters và HTTP headers.
- Tài liệu ticket/screenshots, Slack/IM và máy cá nhân.

Nếu dùng IaC, ưu tiên quản lý **metadata/policies** của secrets bằng code trong khi value được nhập qua kênh an toàn; nếu state chứa plaintext, mã hóa và phân quyền state riêng, giới hạn người tải state. Không đưa secret thật vào Terraform plan output, test fixtures hoặc shared dashboard.

## 15. Bài thực hành

Các lab chỉ thực hiện trên **KMS instance/ECS/ACK/DB thử nghiệm**, dùng **dummy credentials**. Không để lộ secret thật ra console screenshot, terminal recording hay Git. Trước khi bật dịch vụ tính phí cần kiểm tra quota, khả năng xóa và chính sách của tổ chức.

### Bài A — Generic secret và version

1. Tạo KMS instance/khóa symmetric ở region test; tạo generic secret `lab/orders/partner-api` với JSON `{"clientId":"demo","clientSecret":"dummy-A"}`.
2. Tạo RAM role chỉ có quyền GetSecretValue cho secret test; xác minh role khác không đọc được.
3. Dùng Java SDK v2 đọc secret và kiểm tra schema **không in value**; call thử một mock partner service.
4. Lưu version v2 với `dummy-B` và xác nhận stage `ACSCurrent`/`ACSPrevious` thay đổi.
5. Đo thời gian ứng dụng/SDK cache nhận B; giải thích tại sao KMS rotate generic **chưa** tự revoke A ở provider.
6. Thiết kế overlap, test, switch và revoke A; ghi lại bằng chứng không chứa plaintext.

### Bài B — ECS RAM role hoặc ACK RRSA

1. Dùng ECS instance RAM role hoặc ACK RRSA trên cluster test; cấp quyền ít nhất cho secret `lab/orders/partner-api`.
2. Chạy Spring Boot mà không có AccessKey dài hạn trong image, source hoặc môi trường.
3. Test GetSecretValue bằng SDK v2, xác minh metadata (version/operation) mà không log `SecretInfo`.
4. Trong test, thử thu hồi quyền đọc, quan sát AccessDenied và cảnh báo; đảm bảo app không dùng hardcoded fallback.
5. Khôi phục quyền và xác nhận retry/backoff phục hồi, không gây refresh storm.

### Bài C — Database managed rotation và HikariCP

1. Tạo **RDS thử nghiệm** với hai tài khoản quyền hạn thấp nếu loại/edition hỗ trợ dual-account managed secret.
2. Dùng ứng dụng đọc DB secret từ KMS và khởi tạo JDBC pool, ghi Hikari active/pending và authentication errors.
3. Chạy tải SQL có giới hạn; kích hoạt **Rotate Now** trên KMS test, không đổi DB password thủ công.
4. Quan sát stage mới và tài khoản/password được ứng dụng dùng khi tạo connection; kiểm tra độ trễ refresh/pool drain.
5. So sánh độ gián đoạn single-account/dual-account và quyết định cơ chế refresh an toàn.

### Bài D — Secrets Store CSI hoặc KMS Agent

1. Chọn cơ chế đã hỗ trợ trong ACK test; bật RRSA và phân quyền riêng cho service account.
2. Nếu CSI, mount dummy secret thành file được bảo vệ; kiểm tra chỉ Pod được phép đọc, không xuất public file.
3. Nếu sync thành Kubernetes Secret, kiểm tra RBAC/etcd encryption và quyền backup.
4. Nếu KMS Agent, chỉ app cùng Pod được phép dùng local API, không tạo Service/Ingress ra ngoài.
5. Rotate secret, so sánh **file được refresh** với **ENV không tự đổi** và **ứng dụng Java đã nhận giá trị mới**.

### Bài E — Diễn tập incident và xóa

1. Giả lập dummy token A bị ghi vào log test, không sử dụng secret thật.
2. Viết timeline contain, issue B, update `ACSCurrent`, refresh consumers, revoke A, kiểm tra audit và SLO.
3. Thử KMS outage có kiểm soát: ứng dụng xử lý thế nào khi cache còn hợp lệ hoặc đã quá hạn.
4. Kiểm tra inventory Jobs/Pods trước khi schedule deletion; giải thích recovery window và rủi ro immediate delete.
5. Dọn resources lab theo policy và xác minh không còn quota/chi phí phát sinh.

### Tiêu chí nghiệm thu

- [ ] Phân biệt được secret value, encryption key, RAM role/STS và metadata.
- [ ] Chọn đúng generic/RAM/RDS/PolarDB/ECS secret; không giả định generic được rotate định kỳ tự động.
- [ ] Có inventory owner, environment, consumer, region, rotation, quyền và retention.
- [ ] Java/ACK/ECS truy cập bằng temporary identity, không hardcode root/long-lived AccessKey.
- [ ] Có policy chỉ đọc một secret, role quản trị và rotation tách biệt.
- [ ] Dùng `ACSCurrent` và cache refresh có giới hạn, không log plaintext/`SecretInfo`.
- [ ] Test rotation JDBC thực với Hikari pool; biết lúc nào cần reconnect/drain/restart.
- [ ] Hiểu điểm khác biệt SDK, KMS Agent, CSI và Kubernetes Secret ENV/file.
- [ ] Có alerts cho failed read, stale cache, rotation missed, DB auth failures và thao tác xóa bất thường.
- [ ] Có kế hoạch revoke/incident response và quy trình scheduled deletion.
- [ ] Không có giá trị secret trong Git, Docker image, logs, metrics, tickets hoặc Terraform state public.

## 16. Câu hỏi tự kiểm tra

1. Vì sao chuyển DB password vào KMS nhưng hardcode RAM AccessKey để đọc KMS vẫn chưa đạt nguyên tắc least privilege?
2. Khác biệt giữa encryption key trong KMS và giá trị secret RDS là gì? Metadata có được mã hóa như secret value không?
3. `ACSCurrent`, `ACSPrevious` và `ACSPending` có vai trò gì? Vì sao version cũ không chắc còn đăng nhập được provider?
4. Tại sao `PutSecretValue` cho generic secret không tự đổi mật khẩu tại hệ thống đích?
5. RDS single-account và dual-account khác nhau ra sao? Vì sao dual-account phải đọc cả username mới?
6. Vì sao Spring Boot đã đọc password mới nhưng HikariCP vẫn có thể tạo kết nối bằng password cũ?
7. Một Pod dùng CSI sync Kubernetes Secret vào ENV. Khi KMS rotate, process Java có nhận ngay không? Cần làm gì?
8. Khi KMS gateway dùng CA riêng, tại sao không nên tắt TLS verification?
9. Vì sao `up` của KMS Agent hoặc HTTP 200 của GetSecretValue chưa đủ chứng minh RDS login thành công?
10. Khi nào có thể dùng stale cached credential? Khi nào phải fail closed?
11. Vì sao tags/tên secret, CI logs và Terraform state cũng cần được bảo vệ?
12. Secret bị schedule deletion nhưng còn CronJob mỗi đêm. Rủi ro nào sẽ xảy ra và bước inventory nào còn thiếu?
13. Nếu KMS bị timeout 5 phút đúng lúc rotation, làm thế nào giảm lỗi hàng loạt và tránh retry storm?
14. Một AccessKey đã lộ trong Git history: tại sao chỉ sửa commit cuối không đủ?
15. Vì sao xoay vòng KMS encryption key không tương đương rotate password RDS?

## 17. Tài liệu tham khảo

Đối chiếu các tài liệu theo **phiên bản SDK, region, KMS instance và edition** đang dùng:

1. [Alibaba Cloud KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview) — loại secret, version/stage và vòng đời.
2. [Alibaba Cloud KMS — Getting started with Secrets Manager](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/getting-started-with-secrets-manager) — tạo generic/RAM/database/ECS secrets.
3. [Alibaba Cloud KMS — Manage generic secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-generic-secrets) — tạo version, rotation và giới hạn.
4. [Alibaba Cloud KMS — RDS secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-apsaradb-rds-secrets) — single-account/dual-account và vận hành rotation.
5. [Alibaba Cloud KMS — PolarDB secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/apsaradb-polardb-secrets) — dual-account PolarDB và lifecycle.
6. [Alibaba Cloud KMS — RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets) — quản lý AccessKey và rotation.
7. [Alibaba Cloud KMS — Credentials SDK integration](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-sdk/) — Secrets Manager Client, Secrets JDBC client và cache.
8. [Alibaba Cloud KMS — Secrets Manager Client](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client) — SDK v2, ECS role/OIDC, endpoint và cấu hình.
9. [Alibaba Cloud — Secrets Manager Client Java v2 repository](https://github.com/aliyun/alibabacloud-secretsmanager-client-java-v2) — Maven và ví dụ package v2.
10. [Alibaba Cloud KMS — Application integration overview](https://www.alibabacloud.com/help/en/kms/key-management-service/application-access) — shared/dedicated gateways, RAM auth và KMS Agent.
11. [Alibaba Cloud KMS — How KMS works with RAM](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/how-kms-works-with-ram) — identity/resource policies và STS.
12. [Alibaba Cloud ACK — Secrets Store CSI provider for KMS](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-csi-secrets-store-provider-alibabacloud-to-import-alibaba-cloud-kms-service-credentials) — mount KMS secret vào container.
13. [Alibaba Cloud KMS — Deploy KMS Agent in ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/deploy-kms-agent-in-ack-container-environment-to-obtain-credentials) — sidecar, local HTTP API và RRSA.
14. [Alibaba Cloud KMS — Audit events](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/key-management-service-support-audited-event-description) — ActionTrail/SLS/OSS logs.
15. [Alibaba Cloud KMS — Purchase and enable a KMS instance](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/purchase-and-enable-a-kms-instance) — quota, region, network và billing.
16. [Alibaba Cloud RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) — STS và workload identities.
