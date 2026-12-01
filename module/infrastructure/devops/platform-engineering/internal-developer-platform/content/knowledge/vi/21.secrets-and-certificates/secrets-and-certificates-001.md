# Tách giá trị bí mật khỏi metadata hiển thị trong catalog

## 1. Vì sao ranh giới giữa catalog và bí mật là quyết định thiết kế cốt lõi?

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Những năng lực như **service catalog**, software template, self-service API, kiểm tra chính sách, quản lý secrets/certificates và vận hành nền tảng phải phối hợp để developer hoàn tất công việc mà không phải tự ghép các hệ thống riêng lẻ.

Giả sử một developer tìm dịch vụ **orders-api** trong catalog. Người đó có thể cần biết:

- Dịch vụ thuộc đội nào, được triển khai ở môi trường nào và dùng loại database gì.
- Ai sở hữu chứng chỉ TLS và khi nào chứng chỉ cần được gia hạn.
- Ứng dụng dùng **workload identity** nào để truy cập secret.
- Một secret reference đã được cấu hình hay chưa, đang có lỗi đồng bộ hay không.
- Đường gửi yêu cầu cấp quyền hoặc báo sự cố khi service không đọc được secret.

Để trả lời, catalog **không cần** hiển thị mật khẩu database, access token, khóa riêng TLS, private key ký JWT hay nội dung certificate bundle chứa khóa riêng. Nếu catalog trả những giá trị đó qua API, giao diện, log hoặc công cụ tìm kiếm, một khả năng khám phá dùng cho nhiều người sẽ biến thành **kênh phát tán bí mật**.

**Nguyên tắc:** catalog lưu và hiển thị **metadata được phân loại theo quyền** để mô tả tài nguyên, ownership, trạng thái và cách yêu cầu truy cập. **Giá trị bí mật** phải nằm trong hệ thống quản lý bí mật hoặc cơ chế lưu trữ được phê duyệt; chỉ **workload hoặc chủ thể được ủy quyền** mới nhận giá trị thông qua đường cấp phát được kiểm soát. Việc biết một secret tồn tại **không đồng nghĩa** có quyền đọc secret đó.

Bài học tập trung vào ranh giới dữ liệu giữa **catalog** và **secret/certificate management**, đặc biệt trong những hành trình tự phục vụ như tạo service, cấp database, thiết lập TLS/mTLS, deploy và xoay vòng bí mật. Sau bài học, người học có thể:

1. Phân biệt **secret value**, metadata công khai nội bộ, metadata hạn chế và secret reference.
2. Thiết kế schema catalog có ích cho developer mà không đưa secret value vào data plane tìm kiếm.
3. Mô tả luồng truy cập runtime bằng identity, authorization, policy và audit phù hợp.
4. Xử lý đúng các đặc điểm của chứng chỉ, khóa riêng, phiên bản và vòng đời xoay vòng.
5. Nhận diện đường rò rỉ qua template, API response, UI, index, log, telemetry và bản xuất dữ liệu.
6. Đặt acceptance criteria, kiểm thử và guardrail cho một golden path xử lý secrets an toàn.

## 2. Thuật ngữ: giá trị bí mật không phải cùng thứ với metadata

Một hệ thống quản lý tốt tách nhiều loại dữ liệu có nhu cầu bảo vệ khác nhau. Không được gọi chung mọi trường liên quan bí mật là “secret” rồi xử lý tùy ý.

| Khái niệm | Ví dụ | Mục đích | Xử lý mặc định |
| --- | --- | --- | --- |
| **Secret value** | Mật khẩu, private key, API token, signing key | Xác thực, ký, giải mã hoặc truy cập tài nguyên | Không lưu/hiển thị trong catalog |
| **Secret reference** | Định danh logic của credential đã đăng ký | Gắn workload với một secret được quản lý | Có thể lưu dưới dạng metadata đã kiểm soát; không trao quyền đọc |
| **Metadata về secret** | Loại, owner, môi trường, mục đích, trạng thái rotation | Khám phá, quản trị, hỗ trợ vận hành | Phân quyền theo độ nhạy; không chứa giá trị |
| **Metadata service** | Service ID, team owner, liên kết runbook | Tra cứu và chịu trách nhiệm | Chỉ hiển thị trong phạm vi được phép |
| **Credential policy** | Ai được đọc, từ identity nào, trong môi trường nào | Ủy quyền và bảo vệ | Được quản lý trong hệ thống policy/IAM phù hợp |
| **Certificate công khai** | Chứng chỉ X.509 chỉ chứa public key và thông tin chứng thực | Xác minh danh tính và chuỗi tin cậy | Không phải private key, nhưng nội dung/metadata có thể cần hạn chế |
| **Private key của certificate** | Khóa riêng tương ứng public key | TLS termination, mTLS, ký số | Secret value có mức bảo vệ cao |
| **Audit metadata** | Yêu cầu đọc/rotate, kết quả và thời điểm | Điều tra, kiểm toán và tuân thủ | Chỉ ghi dữ liệu cần thiết, quyền truy cập hạn chế |

### 2.1. Secret value là gì?

**Secret value** là thông tin mà nếu bị lộ có thể cho phép chủ thể khác giả danh, truy cập hoặc thao tác vượt quyền. Bao gồm:

- Password của database hoặc account dịch vụ.
- API key, access token, refresh token, OAuth client secret.
- Private key TLS/mTLS, SSH private key, khóa ký JWT hoặc artifact.
- Khóa mã hóa đối xứng, credentials kết nối hệ thống bên ngoài.
- Nội dung trong file cấu hình chứa các trường nhạy cảm, ví dụ connection string có password.

Không chỉ tên trường như **password** mới nhạy cảm: một URL có username/password, token trên query string, header Authorization hoặc thông tin xác thực được mã hóa Base64 vẫn phải được xử lý như bí mật. **Mã hóa Base64 không phải cơ chế bảo mật giá trị**.

### 2.2. Metadata có thể hiển thị nhưng không mặc nhiên công khai

Catalog có thể cung cấp “service dùng secret quản lý cho PostgreSQL staging”, “chứng chỉ sắp đến hạn gia hạn” hoặc “owner cần hoàn tất rotation”. Đó là metadata hỗ trợ vận hành, nhưng cần xem xét:

- Tên secret có tiết lộ nhà cung cấp, khách hàng, môi trường nhạy cảm hoặc account đặc quyền không?
- Secret path có tiết lộ cấu trúc tổ chức, tenant, tài khoản hoặc mục tiêu vận hành không?
- Metadata chứng chỉ như **Subject Alternative Name (SAN)** có lộ host nội bộ không?
- Một service có nên nhìn thấy metadata của service khác không?
- Trạng thái quyền và lỗi có tiết lộ tài nguyên tồn tại cho người không được phép không?

Vì thế, **không chứa secret value** là điều kiện bắt buộc nhưng **chưa đủ**. Metadata vẫn cần **classification, authorization và lọc theo người xem**.

### 2.3. Reference là con trỏ, không phải credentials

Một secret reference nên đại diện cho **quan hệ và định danh logic** giữa consumer với credential. Chẳng hạn:

- Service **orders-api** cần credential loại **database-reader** tại môi trường **staging**.
- Nền tảng lưu một **reference ID không chứa giá trị bí mật** để tra cứu trạng thái.
- Một bộ phận có thẩm quyền ánh xạ reference đó tới secret version thực trong secret manager.
- Khi workload bắt đầu, identity và policy quyết định có cấp secret value hay không.

Không nên dùng **một secret URL chứa token** làm reference trong catalog. Reference cũng không được vận hành như một **bearer credential**: chỉ cần biết chuỗi reference không được đủ để đọc giá trị. Nếu ID khó đoán nhưng API cho phép ai sở hữu ID cũng đọc secret, đó là lỗi authorization, không phải thiết kế an toàn.

## 3. Các miền tin cậy: catalog, control plane, secret store và runtime

Catalog được dùng rộng để **khám phá**, còn secret manager và runtime hoạt động trên đường **cấp bí mật có quyền**. Cần tách rõ trách nhiệm và dữ liệu đi qua mỗi miền.

~~~mermaid
flowchart TB
    DEV[Developer / Portal / CLI] -->|Tra cứu service, metadata theo quyền| CAT[Service catalog]
    DEV -->|Yêu cầu cấp/đổi reference và policy| API[IDP control plane / Self-service API]
    API -->|Kiểm tra owner, identity, quota, policy| POL[Authorization / Policy]
    API -->|Đăng ký alias và metadata đã lọc| CAT
    API -->|Quản lý bí mật qua quyền backend| VAULT[Secret manager / PKI]
    WORK[Workload với danh tính được xác thực] -->|Yêu cầu credential có quyền và audit| VAULT
    VAULT -->|Giá trị bí mật chỉ đến consumer được phép| WORK
    CAT -.->|Chỉ alias / trạng thái / liên kết không có secret value| WORK
~~~

Sơ đồ là **kiến trúc khái niệm**, không quy định bắt buộc workload phải kết nối trực tiếp secret manager. Tùy nền tảng, bí mật có thể được cung cấp qua một agent, sidecar, volume, CSI driver hoặc cơ chế tích hợp tương ứng. **Ranh giới bảo vệ** vẫn không đổi: giá trị bí mật không đi qua catalog như dữ liệu tra cứu.

### 3.1. Các trách nhiệm tách biệt

| Thành phần | Được phép chịu trách nhiệm | Không nên chịu trách nhiệm |
| --- | --- | --- |
| **Service catalog** | Hiển thị service, owner, loại credential, alias, trạng thái và hướng trợ giúp theo quyền | Lưu hoặc trả secret value, private key, plaintext connection string |
| **IDP control plane** | Điều phối yêu cầu, xác thực danh tính, áp policy, tạo mapping và trạng thái | Ghi giá trị vào log/event hoặc response UI cho người không cần biết |
| **Secret manager/PKI** | Lưu, cấp, rotate, thu hồi, audit secret/key/certificate | Tin mọi request chỉ vì caller biết reference |
| **Runtime integration** | Lấy và cung cấp giá trị cho ứng dụng được phép trong môi trường phù hợp | Chia sẻ lại secret qua catalog, log, build artifact hoặc debug endpoint |
| **IAM/policy** | Xác định quyền đọc/đổi cho từng identity, secret, action và ngữ cảnh | Coi quyền xem catalog tương đương quyền đọc secret |
| **Developer** | Khám phá, yêu cầu quyền hợp lệ, xem trạng thái và vận hành service | Phải copy password/private key qua ticket hoặc portal để hoàn thành job |

Một tổ chức có thể gộp một số thành phần vào cùng sản phẩm kỹ thuật, nhưng **trách nhiệm và quyền truy cập** vẫn cần tách ở mức thiết kế logic.

### 3.2. Quyền xem catalog không nên trở thành quyền giải mã secret

Hai thao tác hoàn toàn khác:

1. **Read service metadata:** cho biết resource/secret alias có tồn tại và được quản trị thế nào trong phạm vi người xem.
2. **Read secret value:** trả dữ liệu có thể dùng để xác thực hoặc giải mã.

Quyền đọc thứ hai cần kiểm tra riêng ở nơi **phát hành giá trị**, dựa trên danh tính thực của workload/chủ thể, mục đích sử dụng, môi trường, version và chính sách. Đừng chỉ kiểm tra quyền ở UI rồi tin rằng backend hoặc API không thể bị gọi trực tiếp.

### 3.3. Quyền ghi metadata cũng cần bảo vệ

Một người có quyền sửa alias trong catalog hoặc mapping backend có thể **chuyển hướng workload đến secret khác**, mặc dù không nhìn thấy giá trị ngay lúc sửa. Vì vậy cần phân biệt quyền:

- **View metadata:** xem thông tin theo scope.
- **Create/change reference:** đề nghị liên kết secret với service.
- **Approve binding:** xác nhận service, môi trường, purpose và owner phù hợp.
- **Read/rotate/revoke value:** chỉ do các identity/role được phép thực hiện ở hệ thống quản lý bí mật.
- **Audit:** xem lịch sử thao tác trong phạm vi được cấp.

Không cho phép tự chỉnh reference của một service sang secret thuộc service/tenant khác chỉ bằng việc sửa một trường YAML. Policy tại control plane và secret manager cần chống **confused-deputy**: backend có quyền mạnh không được dùng quyền của mình để đọc và trả secret cho người gọi không đủ quyền.

## 4. Phân loại dữ liệu catalog theo mức hiển thị

Một cách dễ dùng là thiết kế **các projection khác nhau** cho public nội bộ, người thuộc đội sở hữu và tác nhân quản trị được phép. Đây không nhất thiết là ba cơ sở dữ liệu; quan trọng là API, index và UI có **quyền truy cập nhất quán**.

| Trường | Có thể hiển thị rộng trong IDP? | Điều kiện/lưu ý |
| --- | --- | --- |
| Service ID và nhóm owner | Thường có, tùy chính sách | Dùng cho discovery, nhưng có thể hạn chế service nhạy cảm |
| Credential purpose/type | Có thể có | “database access” an toàn hơn lộ endpoint/account nhạy cảm |
| Secret logical alias | Tùy mức nhạy cảm | Nên dùng alias không chứa tên khách hàng hay chi tiết đặc quyền |
| Environment | Theo quyền | Thông tin production có thể cần restrict |
| Trạng thái binding | Theo quyền | “configured”, “invalid”, “action required”; không lộ value |
| Ngày kiểm tra/rotation gần nhất | Theo quyền | Hữu ích cho owner; không tiết lộ log truy cập quá chi tiết |
| Ngày hết hạn chứng chỉ | Theo quyền | Hỗ trợ vận hành TLS; không kèm private key |
| Certificate fingerprint | Theo yêu cầu sử dụng | Có thể hỗ trợ kiểm chứng, nhưng vẫn là metadata cần policy |
| Secret manager physical path | Thường hạn chế | Có thể lộ topology/tenant và tạo điều kiện enumeration |
| Secret version identifier | Thường hạn chế | Chỉ lộ khi cần troubleshooting/rollout |
| Raw secret value | **Không** | Không có trong schema hoặc projection catalog |
| TLS private key / PEM key bundle | **Không** | Chỉ ở secret/key store hoặc HSM được phê duyệt |
| Password/token trong URL hoặc annotation | **Không** | Tránh cả dữ liệu encode hoặc base64 |

### 4.1. “Chỉ ẩn trên giao diện” là chưa đủ

Ẩn nội dung bằng dấu sao trên trang web không bảo vệ bí mật nếu:

- Catalog API đã trả plaintext trong JSON và frontend chỉ che khi render.
- Giá trị nằm trong HTML, JavaScript bundle, trạng thái client hoặc browser devtools.
- Search index đưa secret vào full-text field dù UI không hiện.
- GraphQL/API cho truy vấn trường khác trả lại value.
- Export, webhook, plugin hoặc analytics đã nhận dữ liệu trước khi UI che.

**Quy tắc mạnh hơn:** secret value **không bao giờ là một thuộc tính của catalog entity**, không đi vào pipeline indexing và không được serialize trong response catalog. Đây là điều kiện thiết kế kiến trúc, không phải một quy tắc CSS.

### 4.2. Hai projection cùng một service

**Projection dành cho người có quyền xem catalog:**

~~~yaml
# Ví dụ cấu trúc khái niệm, không phải schema chuẩn của một sản phẩm.
service:
  id: orders-api
  owner: orders-team
  environment: staging
credentials:
  - alias: orders-db-reader
    purpose: database-read
    status: configured
    managed_by: platform-secrets
    support_owner: platform-runtime
certificate:
  binding_alias: orders-staging-tls
  managed: true
  lifecycle_status: healthy
~~~

**Projection dành cho người có quyền vận hành phù hợp** có thể thêm:

~~~yaml
service: orders-api
secret_bindings:
  - alias: orders-db-reader
    scope: staging
    logical_reference_id: secretref-7f3a
    target_workload_identity: service-orders-staging
    rotation_state: current
    last_verified_at: "2026-11-18T08:00:00Z"
certificate_bindings:
  - alias: orders-staging-tls
    certificate_record_id: certrec-18e2
    renewal_status: scheduled
    expiry_window: "within-30-days"
~~~

Các giá trị là **định danh và trạng thái giả định**, không phải secret. Nếu reference ID/path hoặc workload identity vẫn nhạy cảm trong mô hình đe dọa của tổ chức, chỉ cho phép chúng trong projection có quyền thích hợp.

### 4.3. Các trường tuyệt đối tránh trong entity

~~~yaml
# PHẢN VÍ DỤ - CẤU TRÚC KHÔNG AN TOÀN, CHỈ DÙNG PLACEHOLDER.
service:
  id: orders-api
  database_password: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
  access_token: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
  tls_private_key: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
  connection_url_with_password: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
~~~

Không chỉ cần “đổi field thành hidden”. Hãy **loại các trường giá trị khỏi contract catalog**, xóa dữ liệu đã từng bị index/cache nếu có, đánh giá mức độ phơi lộ và **rotate/revoke** credential theo quy trình phản ứng sự cố khi nghi đã lộ.

## 5. Thiết kế schema: metadata tối thiểu, binding rõ ràng và source of truth

Một catalog entity tốt mô tả **quan hệ** giữa service và loại secret cần dùng, thay vì mang theo secret. Để không tạo thêm nợ vận hành, cần định nghĩa **nguồn dữ liệu có thẩm quyền** (*source of truth*) cho từng thuộc tính.

### 5.1. Bảng trách nhiệm dữ liệu

| Dữ liệu | Nguồn nên chịu trách nhiệm | Vai trò catalog |
| --- | --- | --- |
| Service ID, owner, loại workload | Registry/ownership service được duy trì | Hiển thị và liên kết; có quy trình cập nhật |
| Loại credential và purpose | Service contract hoặc bản ghi yêu cầu đã kiểm tra | Hiển thị mô tả theo quyền |
| Logical reference ID | Secret-binding registry / IDP control plane | Trỏ đến binding, không tự resolve thành plaintext |
| Secret value và các phiên bản | Secret manager hoặc KMS/HSM/phần quản lý khóa phù hợp | **Không lưu và không cung cấp** |
| Quyền đọc secret | IAM, policy engine và secret manager | Có thể hiển thị trạng thái quyền tổng hợp nếu được phép |
| Hoạt động rotation/revocation | Secret lifecycle controller / PKI | Hiển thị trạng thái, deadline và owner vận hành |
| Trạng thái chứng chỉ | PKI/certificate controller | Hiển thị expiry/renewal metadata được lọc |
| Audit truy cập bí mật | Audit store bảo vệ riêng | Chỉ liên kết/truy vấn tổng hợp có phân quyền |

Nếu catalog tự duy trì trạng thái **rotation = healthy** trong khi secret manager thực tế đã thu hồi phiên bản đó, metadata sẽ đánh lừa người vận hành. Cần nguồn tin cậy, thời điểm cập nhật và hành vi khi dữ liệu chưa đồng bộ.

### 5.2. Tách public view và operational view bằng schema

Một contract khái niệm cho **metadata không có giá trị bí mật**:

~~~yaml
api_version: idp.example/v1
kind: SecretBindingMetadata
metadata:
  binding_id: sb-orders-db-staging
  owning_service: orders-api
  owner_group: orders-team
  classification: restricted-operational
spec:
  purpose: database-read
  environment: staging
  secret_alias: orders-db-reader
  consumer_workload: orders-api-staging
  delivery_mode: workload-secret-integration
status:
  binding_state: active
  rotation_state: current
  last_validated_at: "2026-11-18T08:00:00Z"
  next_action: none
~~~

Các trường này chỉ nhằm giải thích **mô hình dữ liệu**, không phải schema Backstage, Kubernetes, Vault hay một sản phẩm cụ thể. Người thiết kế phải xác nhận những trường có thể bị suy ra là nhạy cảm và quyết định projection/role phù hợp.

**Không thêm** các trường như credential_value, private_key_pem, raw_connection_string, decrypted_payload, vault_response hoặc debug_dump. Không cung cấp phương thức **expand=true** trên catalog API để tải chúng, kể cả khi chỉ dành cho nhóm đặc quyền; quyền đọc giá trị cần một luồng chuyên biệt được kiểm soát ở secret store.

### 5.3. Tách reference logic và vị trí lưu vật lý

Giả sử team đổi nhà cung cấp secret manager hoặc đổi cây đường dẫn:

- **Logical alias:** orders-db-reader của orders-api tại staging.
- **Physical locator:** vị trí lưu cụ thể do backend có quyền quản lý.
- **Secret version:** phiên bản đang được cấp và trạng thái kiểm chứng.
- **Consumer binding:** identity nào được quyền đọc purpose đó.

Catalog chỉ cần logical alias và thông tin vận hành tối thiểu. Control plane/secret-binding registry ánh xạ tới physical locator và version. Nhờ vậy người dùng không phải sửa hàng loạt catalog entities khi kho lưu bí mật thay đổi.

Không sử dụng **tên alias hoặc locator như bằng chứng quyền sở hữu**. Một người có thể nhìn thấy hoặc đoán alias vẫn phải bị từ chối nếu identity/policy không cho phép. Ngoài ra, khi đổi alias, cần kiểm tra collision và khả năng ảnh hưởng tới các workload cũ.

### 5.4. Metadata có trạng thái và độ tin cậy

Những trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa | Điều UI nên thể hiện |
| --- | --- | --- |
| **configured** | Đã tạo mapping logic | Chưa khẳng định workload đọc được |
| **access_verified** | Đã kiểm tra quyền lấy bí mật qua một đường được phép | Có thời điểm và scope kiểm chứng |
| **rotation_due** | Đến kỳ/điều kiện cần rotate | Owner và hướng thao tác |
| **rotation_in_progress** | Đang thay version hoặc cập nhật consumer | Không coi kết quả đã ổn định |
| **out_of_sync** | Metadata và hệ thống bí mật không khớp | Cảnh báo không dùng metadata để xác nhận sức khỏe |
| **revoked** | Credential/version không còn hợp lệ | Không cho workflow phụ thuộc coi là thành công |
| **unknown** | Chưa có bằng chứng tin cậy | Không hiển thị như healthy/compliant |

Tên trạng thái là ví dụ thiết kế. Với secret có nhiều consumer, trạng thái ở cấp binding có thể khác trạng thái version: secret mới đã tạo nhưng một consumer chưa nhận. Nếu gộp tất cả thành “active”, người trực khó tìm nguyên nhân lỗi.

## 6. Luồng truy cập giá trị bí mật: xác thực tại runtime, không lấy từ catalog

### 6.1. Luồng tạo service và binding

Một golden path tạo HTTP API dùng database có thể thực hiện:

1. Developer chọn template, service ID, owner, môi trường và profile tài nguyên.
2. IDP kiểm tra danh tính người yêu cầu, điều kiện scope, quota và policy.
3. Nền tảng tạo tài nguyên và đăng ký **secret binding** được quản lý.
4. IDP lưu **alias, purpose, owner và trạng thái** vào registry/catalog theo quyền.
5. Runtime workload sử dụng **workload identity** phù hợp để lấy credential từ hệ thống được chỉ định.
6. Workload kiểm thử kết nối, xác minh quyền cần thiết và báo trạng thái **dùng được**.
7. UI/catalog hiển thị **thành công của kết quả công việc**, không hiển thị giá trị bí mật.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP API / Orchestrator
    participant IAM as IAM / Policy
    participant Store as Secret manager
    participant Cat as Service catalog
    participant App as Workload
    Dev->>IDP: Request resource + service identity
    IDP->>IAM: Validate requester, scope, quota
    IAM-->>IDP: Allowed or denied with reason
    alt Allowed
        IDP->>Store: Create/associate credential under backend authorization
        Store-->>IDP: Opaque reference / operation status
        IDP->>Cat: Save metadata and logical binding only
        IDP-->>Dev: Request ID + status URL (no secret value)
        App->>Store: Authenticate using workload identity
        Store->>IAM: Check read permission for this binding
        IAM-->>Store: Allow only if valid
        Store-->>App: Secret value on authorized protected channel
        App-->>IDP: Verify connection / report safe result
        IDP-->>Dev: Usable / blocked / failed status
    else Denied
        IDP-->>Dev: Reason and authorized next action
    end
~~~

Sơ đồ này minh họa việc **không đưa giá trị qua Developer UI/Catalog**. Một hệ thống thực có thể cấp qua agent/sidecar, CSI, external secret operator hoặc injected file; trong trường hợp đó phải kiểm soát quyền của thành phần trung gian, namespace, node và nơi dữ liệu có thể bị ghi hoặc cache.

### 6.2. Identity của người yêu cầu khác identity của workload

Developer có thể được quyền **gửi yêu cầu tạo binding**, nhưng không nhất thiết được quyền **đọc secret value**. Một ứng dụng có thể được cấp quyền chỉ đọc credential phục vụ nhiệm vụ, dù developer không có quyền xem plaintext.

Ví dụ:

| Chủ thể | Hành động có thể được cho phép | Quyền không được tự suy ra |
| --- | --- | --- |
| Developer đội orders | Xem metadata orders-api, yêu cầu binding staging | Đọc plaintext database password hoặc secret production |
| Pipeline deploy | Triển khai cấu hình tham chiếu và xác minh trạng thái | Tải tất cả secrets của đội khác |
| Workload orders-api staging | Đọc đúng credential staging được cấp | Đọc credential production hoặc payments-api |
| Platform operator | Khắc phục lỗi binding và kiểm tra audit được cho phép | Mặc nhiên có quyền xem mọi secret value |
| Service owner được ủy quyền | Phê duyệt rotation hoặc change binding | Bỏ qua policy của secret manager |

Nên dùng **identity cụ thể, có phạm vi và ngắn hạn** thay vì chia sẻ một token quyền cao giữa nhiều service. Tránh để IDP server dùng quyền siêu người dùng để tải plaintext rồi “giùm” bất kỳ người dùng nào có thể gọi endpoint.

### 6.3. Authorization phải kiểm tra ở nơi giá trị được cấp

Đối với yêu cầu đọc một secret, cần xác minh ít nhất:

- **Ai:** danh tính có xác thực, workload identity hoặc user role.
- **Cái gì:** secret/resource, action (read, rotate, revoke, update).
- **Ở đâu:** environment, namespace/project/tenant.
- **Vì sao/phạm vi:** service owner, purpose và binding hợp lệ.
- **Khi nào:** thời hạn, trạng thái bị thu hồi, điều kiện session/lease.
- **Theo chính sách nào:** policy version và audit decision.

Catalog có thể hiện “binding exists” mà không cho thấy quyền truy cập thực; secret manager phải từ chối nếu principal không phù hợp. Đừng chỉ dựa vào việc reference ID khó đoán, tên resource đúng convention hay caller nằm trong mạng nội bộ.

### 6.4. Đường cấp phát an toàn là một phần trải nghiệm self-service

Self-service đạt chất lượng khi developer có thể:

1. Khởi tạo một binding hợp lệ.
2. Thấy trạng thái pending/configured/verified, owner và lỗi có hướng khắc phục.
3. Biết service identity nào sẽ dùng và bằng chứng kết nối thành công.
4. Tự yêu cầu rotation hoặc thu hồi **trong giới hạn được phép**.
5. Không phải copy password vào ticket, gửi token qua chat hoặc lưu private key trong repository.

Hệ thống có thể cần phê duyệt cho trường hợp đặc biệt, nhưng phê duyệt phải có trạng thái và owner rõ. “Có một form xin secret” không chứng minh self-service nếu sau đó platform engineer phải chuyển mật khẩu bằng tay.

## 7. Chính sách truy cập và cô lập nhiều môi trường

Trong IDP đa đội, một reference đúng tên vẫn có thể sai **đội sở hữu, môi trường hoặc purpose**. Rủi ro lớn là dùng nhầm credential production ở staging hoặc liên kết secret của service khác.

### 7.1. Tối thiểu hóa quyền theo service và environment

Một policy mẫu ở mức mô tả:

~~~text
ALLOW read-secret IF
  caller.is_authenticated
  AND caller.kind == workload
  AND caller.service_id == binding.consumer_service_id
  AND caller.environment == binding.environment
  AND binding.status == active
  AND caller.has_valid_runtime_attestation
  AND binding.purpose IN allowed_purposes_for_caller
  AND no_explicit_deny_applies

OTHERWISE DENY AND AUDIT
~~~

Đây là **pseudocode**, không phải chính sách có thể chạy ngay trong OPA, IAM hay một sản phẩm cụ thể. Tùy nền tảng, attestation có thể là token danh tính workload được xác thực, claims của service account hoặc cơ chế đáng tin khác. Từng môi trường cần xác định **điều kiện an toàn thật sự có thể kiểm chứng**, không dùng chuỗi do người dùng tự nhập làm identity.

### 7.2. Phân biệt các hành động quản trị

| Hành động | Nguyên tắc kiểm soát |
| --- | --- |
| Xem metadata | Catalog authorization theo đội, service, classification |
| Tạo reference/binding | Kiểm tra chủ sở hữu service, môi trường và purpose |
| Đổi consumer identity | Có xác minh và phê duyệt phù hợp; chống gắn secret của đội khác |
| Lấy secret value | Secret manager đánh giá danh tính và quyền tại thời điểm đọc |
| Rotate credential | Có vai trò được cấp, ảnh hưởng consumer, audit và kế hoạch khôi phục |
| Revoke/retire | Kiểm tra phụ thuộc; yêu cầu thao tác khẩn cấp khi bị lộ |
| Xem audit chi tiết | Chỉ người/nhóm có trách nhiệm điều tra, tránh lộ metadata không cần thiết |

**Kiểm tra cả read và write.** Nếu một người chỉ được ghi mapping nhưng có thể đặt consumer_id thành identity quyền cao do họ kiểm soát, họ có thể gián tiếp đạt quyền đọc. Khi phê duyệt binding, backend phải xác thực mối quan hệ ownership và quyền thay đổi **cả đối tượng nguồn và đích**.

### 7.3. Failure mode cần định nghĩa

- **Unknown reference:** không được cấp giá trị; trả lỗi trạng thái không chứa danh sách bí mật để dò quét.
- **Unauthorized:** từ chối trước khi resolve hoặc trả dữ liệu nhạy cảm; ghi audit đã lọc.
- **Stale owner:** chặn thay đổi nhạy cảm hoặc yêu cầu xác minh lại.
- **Staging identity trỏ production secret:** chặn bằng environment binding và policy.
- **Secret version revoked:** runtime không nhận version cũ; phải có cách làm mới/khôi phục được kiểm soát.
- **Secret manager không sẵn sàng:** chỉ dùng cơ chế cache/lease được thiết kế trước, theo TTL và rủi ro; không fallback sang bản plaintext trong catalog.
- **Rotation đang diễn ra:** theo dõi trạng thái consumer; không tuyên bố hoàn tất khi một phần workload còn dùng credential cũ.

Một lỗi quyền có thể được xử lý theo hướng dẫn “liên hệ owner/đăng ký binding” mà không tiết lộ liệu có một secret production đặc biệt bên dưới tên reference hay không.

## 8. Chứng chỉ TLS/mTLS: phần nào là công khai, phần nào tuyệt đối phải giữ bí mật?

Một chứng chỉ số có các trường như **public key, subject, issuer, thời hạn, serial number, SAN và chữ ký của CA**. Riêng chứng chỉ public thường **không chứa private key**. Tuy nhiên, trong thực tế vận hành, nhiều file bundle hoặc secret object chứa **cả certificate chain lẫn private key**, nên không thể chỉ nhìn tên file rồi kết luận dữ liệu an toàn để đưa vào catalog.

### 8.1. Nhận diện đúng loại dữ liệu

| Dữ liệu TLS/PKI | Bản chất | Cách xử lý phù hợp |
| --- | --- | --- |
| Certificate public (leaf) | Chứng chỉ chứa public key và thông tin nhận diện | Có thể công khai về mặt mật mã, nhưng metadata host/tenant có thể hạn chế |
| Certificate chain/intermediate CA | Chuỗi chứng thực public | Có thể phân phối cho client phù hợp, kiểm tra nguồn tin cậy |
| Private key tương ứng certificate | Secret tạo chữ ký hoặc hoàn tất bắt tay TLS | Chỉ lưu/cấp qua kho khóa phù hợp; không vào catalog |
| PKCS#12/PFX chứa private key | Bundle có thể chứa khóa riêng | Xử lý như secret ngay cả khi file đuôi là “certificate” |
| Password bảo vệ key store | Secret value | Không vào catalog hoặc URL/log |
| Certificate fingerprint | Dấu nhận diện dẫn xuất từ public certificate | Dùng kiểm tra khi cần, có thể hạn chế theo context |
| Subject/SAN/issuer | Metadata danh tính và tin cậy | Có thể lộ hostname hoặc topology nhạy cảm |
| Expiry/renewal state | Metadata vòng đời | Hữu ích cho dashboard có phân quyền |
| CA private signing key | Khóa ký của CA | Bảo vệ ở hệ thống CA/HSM; quyền cực hạn chế |

**Không nhầm:** certificate public không phải secret value, nhưng một **certificate object** hoặc file keystore có thể chứa private key. Cũng không được mặc định mọi SAN nội bộ đều được phép công khai cho mọi nhân viên.

### 8.2. Chỉ metadata cần thiết xuất hiện trong catalog

Ví dụ một binding TLS được quản lý:

~~~yaml
# Ví dụ metadata (không chứa PEM hoặc private key).
service:
  id: orders-api
  owner: orders-team
certificate_binding:
  alias: orders-staging-ingress
  environment: staging
  usage: server-tls
  managed_by: approved-pki
  public_cert_record: certrec-b417
  renewal_mode: automated
  status: healthy
  days_until_expiry: 42
  support_owner: platform-pki
~~~

Không lưu **private_key_pem**, password của keystore, token dùng gọi CA hay raw key material. Nếu public_cert_record, SAN hoặc ngày hết hạn tạo rủi ro lộ host nội bộ, dùng projection hạn chế hoặc trạng thái tổng hợp như **renewal_due** thay cho chi tiết.

### 8.3. Cấp chứng chỉ và khóa riêng

Một luồng PKI phù hợp thường gồm:

1. Workload hoặc một thành phần được ủy quyền yêu cầu danh tính chứng chỉ cho đúng service/environment.
2. PKI xác minh danh tính người yêu cầu, SAN/purpose được phép và policy thời hạn.
3. Khóa riêng được tạo và bảo vệ ở ranh giới tin cậy phù hợp, có thể không xuất khỏi HSM/keystore nếu mô hình cho phép.
4. Chứng chỉ được cấp, triển khai qua đường được kiểm soát và gắn với consumer hợp lệ.
5. Catalog nhận **trạng thái binding, ownership và expiry** theo quyền, không nhận private key.
6. Hệ thống kiểm tra TLS/mTLS thật, trust chain và kết quả rotation trước khi báo hoàn tất.

Nên hạn chế các trường hợp một người phải **copy private key từ portal**, gửi file qua chat hoặc commit vào repository. Với mTLS, còn phải kiểm tra **định danh hai phía**, trust policy và vòng đời chứng chỉ của client và server.

### 8.4. Không nhầm “có chứng chỉ” với “TLS đang đúng”

Một chứng chỉ chưa hết hạn không bảo đảm:

- Key và public certificate khớp nhau.
- Server đang trình bày đúng chain và endpoint được cấp chứng chỉ đúng SAN.
- Trust chain hợp lệ trên client dự kiến.
- TLS config đạt policy về giao thức/cipher và xác minh host.
- Private key không bị lộ hoặc certificate chưa bị revoke.
- Mọi replica đã nhận certificate version mới sau rotation.

Vì vậy catalog status **certificate_configured** chỉ là một bước. **TLS operational success** cần phép kiểm tra tương ứng với workload và đối tượng client, không chỉ đọc ngày hết hạn.

## 9. Vòng đời bí mật và chứng chỉ: tạo, cấp, rotate, thu hồi, ngừng sử dụng

Tách giá trị khỏi metadata phải duy trì xuyên **toàn bộ vòng đời**. Một thiết kế an toàn lúc tạo nhưng ghi secret vào log rotation hoặc archive khi thu hồi vẫn là rò rỉ.

### 9.1. Những bước cần có

| Giai đoạn | Điều control plane thực hiện | Dữ liệu catalog nên giữ |
| --- | --- | --- |
| **Request/approve** | Xác định service, purpose, identity, environment và policy | Alias, owner, trạng thái yêu cầu, lý do đã lọc |
| **Create/issue** | Sinh hoặc nhận credential/certificate ở kho phù hợp | Binding ID và trạng thái, không raw value |
| **Distribute/use** | Cấp giá trị qua runtime identity cho consumer được phép | Trạng thái truy cập được xác minh, không token |
| **Monitor** | Kiểm tra TTL, expiry, lỗi cấp phát, drift, consumer health | Tín hiệu tổng hợp, owner và deadline được phép |
| **Rotate/renew** | Cấp version mới, chuyển consumer, xác minh, thu hồi version cũ | Rotation state, version state có phân quyền |
| **Revoke** | Vô hiệu hóa credential/certificate khi cần | Revoked/action required; không lưu bản sao cũ |
| **Retire** | Tháo binding, thu hồi quyền/tài nguyên, tuân thủ retention | Trạng thái retired và audit ref |

### 9.2. Rotation có trạng thái, không chỉ thay giá trị trong kho

Đổi password trong secret manager **không đủ** nếu ứng dụng vẫn giữ credential cũ trong memory, connection pool hoặc file được mount. Với chứng chỉ, thay certificate record cũng chưa đủ nếu load balancer hoặc sidecar chưa reload.

Một chu trình rotation phù hợp:

~~~mermaid
flowchart TD
    A[Đến hạn / bắt đầu rotation] --> B[Kiểm tra owner, policy và consumer]
    B --> C[Cấp credential hoặc certificate version mới]
    C --> D[Phân phối qua đường được bảo vệ]
    D --> E[Consumer reload / reconnect / rollout theo kế hoạch]
    E --> F{Xác minh consumer và health đạt?}
    F -->|Không| G[Dừng, điều tra, khôi phục theo policy]
    G --> E
    F -->|Có| H[Thu hồi version cũ khi an toàn]
    H --> I[Audit và cập nhật rotation status trong catalog]
~~~

**Không giả định luôn dùng được hai credential đồng thời.** Cách dual-key/overlap phụ thuộc hệ thống hỗ trợ và rủi ro. Một số hệ thống chỉ cho một password, một số cho nhiều token/key hoặc certificate trong giai đoạn chuyển. Thiết kế phải xác định thời điểm chuyển, timeout, rollback khả thi và khả năng dùng version cũ khi khẩn cấp.

### 9.3. Chứng chỉ ngắn hạn và workload identity

Khi thích hợp, ưu tiên danh tính workload được xác thực và credential/certificate có vòng đời ngắn, được cấp và gia hạn tự động. Điều này giúp giảm nhu cầu chia sẻ password tồn tại lâu và giảm tác động khi credential lộ. Tuy nhiên:

- Hệ thống cấp phát phải đáng tin và có tính sẵn sàng phù hợp.
- Runtime phải xử lý reload/renewal trước expiry.
- Cần giám sát lỗi cấp/gia hạn và cảnh báo đủ sớm theo thời hạn thực.
- Không lưu token cấp phát ngắn hạn trong catalog, search index hoặc logs.
- Cần kế hoạch khôi phục khi CA/secret manager gặp sự cố mà không phá chính sách bảo vệ.

“Credential ngắn hạn” không có nghĩa bỏ qua audit hoặc authorization. Giá trị ngắn hạn vẫn là bí mật trong khoảng thời gian nó có hiệu lực.

### 9.4. Phát hiện và xử lý rò rỉ

Khi phát hiện giá trị đã từng xuất hiện trong catalog, log hay repo:

1. **Ngừng phát tán thêm:** cô lập endpoint, sửa serializer/schema và chặn index/export liên quan.
2. **Đánh giá phạm vi phơi lộ:** ai hoặc hệ thống nào có thể đã truy cập cache, bản sao, backup và audit liên quan.
3. **Rotate/revoke** credential bị nghi lộ theo quy trình sự cố; với key có thể cần các bước bổ sung.
4. **Xử lý bản sao** trong cache/index/artifact/log theo policy lưu giữ, pháp lý và phản ứng sự cố.
5. **Xác minh các consumer** đã chuyển credential mới và những quyền cấp sai đã bị thu hồi.
6. **Khắc phục nguyên nhân**, thêm kiểm thử ngăn tái xuất hiện và ghi lại diễn biến.

**Chỉ xóa trường khỏi giao diện không khắc phục việc plaintext đã tồn tại trong cache hoặc export.** Cũng không nên công bố chính giá trị bí mật trong ticket xử lý sự cố.

## 10. Đường rò rỉ phổ biến ngoài cơ sở dữ liệu catalog

Ngay cả khi schema catalog không có trường password, bí mật vẫn có thể rò qua **đường dữ liệu đi vòng**.

### 10.1. Bảng threat scenario

| Vị trí | Tình huống rủi ro | Kiểm soát đề xuất |
| --- | --- | --- |
| **Software template** | Developer nhập secret vào form; engine render plaintext vào repo | Template chỉ nhận alias hoặc yêu cầu secret binding; validate schema |
| **Portal/browser** | API trả raw value rồi frontend che bằng dấu sao | Không đưa value vào response, client state, HTML hay network payload |
| **GraphQL/REST** | Debug endpoint hoặc field expand trả secret | Strict schema/allowlist, authorization ở server, regression tests |
| **Catalog ingestion** | Plugin import file chứa password từ repo/CI | Sanitize trước ingest, loại field nhạy cảm, chặn bản ghi vi phạm |
| **Search/index** | Full-text search lập chỉ mục connection string hoặc private key | Index allowlist, kiểm thử export, purge khi có sự cố |
| **CI/CD** | Biến môi trường/log/command line in token | Mask theo chính sách nhưng không chỉ dựa masking; tránh echo, hạn chế scope |
| **Observability** | Structured log/traces/exception ghi request headers | Redaction theo schema, data minimization, access control |
| **Event bus/webhook** | Event “resource.created” kèm response provider có credential | Contract event chỉ chứa state/ID; kiểm thử consumer và replay |
| **Backup/export** | Snapshot hoặc CSV xuất catalog chứa plaintext cũ | Kiểm tra schema và lịch sử, encryption/access/retention |
| **GitOps/repository** | YAML/Helm values chứa base64 secret, được commit | Dùng secret references, encrypted workflows được phê duyệt, secret scanning |
| **Kubernetes API** | Secret object được xem bởi identity có quyền rộng | RBAC hẹp, encryption at rest phù hợp, hạn chế log/dump |
| **Support ticket/chat** | Người dùng paste password để nhờ hỗ trợ | Hướng dẫn gửi reference ID, reason code và correlation ID thay vì value |
| **URL/redirect** | Token trong query string bị ghi ở access log/browser history | Không để credentials trong URL; dùng luồng xác thực phù hợp |

### 10.2. Masking không thay thế thiết kế dữ liệu

Một logger có thể mask chuỗi giống token, nhưng vẫn bỏ sót:

- Password được nhúng trong URL hoặc chuỗi Base64.
- Dữ liệu có cấu trúc khác tên trường dự kiến.
- Private key được xuống dòng hoặc phân mảnh.
- Secret được lưu trong exception stack, metric label hoặc tracing baggage.
- Ảnh chụp lỗi, đoạn debug được người dùng đính kèm.

Ưu tiên **không đưa bí mật vào log/event ngay từ nguồn**. Redaction, masking và secret scanning là các lớp phòng thủ bổ sung, không phải cho phép đưa plaintext vào catalog rồi hy vọng công cụ che hết.

### 10.3. Metadata trong label/annotation có thể bị nhân bản

Trong hệ sinh thái platform, labels/annotations của resource có thể được:

- Đồng bộ tới catalog, monitoring, inventory hoặc audit.
- Xuất qua IaC plan, GitOps diff và bảng điều khiển.
- Truy cập bởi nhiều role hơn secret manager.

Vì vậy chỉ gắn **identifier hoặc reference không có khả năng dùng như credential** vào label/annotation khi policy cho phép. Không đặt access token, private key, full connection string hay signed URL vào những trường dễ sao chép.

### 10.4. Ví dụ manifest sử dụng reference thay vì literal

Minh họa Kubernetes cho container tham chiếu **Kubernetes Secret key** đã được cấp đúng quy trình:

~~~yaml
# Ví dụ manifest; KHÔNG tạo hoặc chứa giá trị bí mật.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
          image: example.invalid/orders-api:illustrative-version
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-binding
                  key: password
~~~

Điểm học thuật: **manifest chỉ chứa tên tham chiếu**, không phải password. Dù vậy, Kubernetes Secret không tự bảo đảm mọi rủi ro đã được giải quyết: dữ liệu có thể bị đọc bởi identity được cấp quyền trên Kubernetes API, mount/env có thể bị lộ qua debug, và Base64 của trường data không phải encryption. Cần kiểm soát RBAC, encryption at rest theo yêu cầu, quyền node/runtime, đường cấp từ secret manager và vòng đời rotation phù hợp. Giá trị inject qua biến môi trường còn có thể yêu cầu restart/redeploy để cập nhật sau rotation.

Một số nền tảng ưu tiên mount file/CSI hoặc SDK/agent đọc trực tiếp secret manager. Chọn cách nào dựa trên threat model, compatibility, quyền, khả năng refresh và độ tin cậy; **không** đặt tên Kubernetes Secret vào catalog rồi nghĩ rằng nó cho phép bỏ qua policy runtime.

## 11. Thiết kế trải nghiệm tự phục vụ khi người dùng không được xem plaintext

Developer vẫn cần một trải nghiệm đủ tốt để biết **secret đã được liên kết, quyền đang ở đâu, vì sao một service không thể kết nối và cần làm gì tiếp**. Không hiển thị plaintext không có nghĩa làm người dùng “mù thông tin”.

### 11.1. Những tác vụ UI/CLI/API cần hỗ trợ

| Công việc | Thông tin được hiển thị | Điều không nên trả về |
| --- | --- | --- |
| Tìm secret binding của service | Alias, purpose, scope, owner, trạng thái | Value, private key hoặc bearer URL |
| Tạo binding chuẩn | Input hợp lệ, policy decision, request ID | Dữ liệu xác thực backend không cần thiết |
| Kiểm tra quyền | “Workload identity chưa được cấp quyền” và đường sửa | Nội dung secret hoặc full policy của tenant khác |
| Theo dõi provisioning | Đang kiểm tra, chờ, đã tạo, đang xác minh | Provider response có credential |
| Kiểm tra kết nối | Test pass/fail, thời điểm, reason code an toàn | Password trong error string hoặc raw DB URL |
| Rotation/renewal | Trạng thái version chuyển đổi, consumer đã cập nhật hay chưa | Old/new secret value hoặc raw private key |
| Xử lý lỗi | Correlation ID, owner, runbook và hướng khắc phục | Log có token/headers hoặc debug dump |
| Thu hồi | Những consumer bị ảnh hưởng và kết quả xác minh | Secret history dạng plaintext |

Một trạng thái **configured** có thể đi kèm thông báo: “Credential binding đã được tạo; chưa xác minh được kết nối từ workload staging. Kiểm tra workload identity và liên hệ đội platform qua mã yêu cầu”. Câu này hữu ích hơn nút “Show password” trên catalog.

### 11.2. Ví dụ API chỉ trả metadata

~~~http
GET /platform/v1/services/orders-api/secret-bindings
Authorization: Bearer [caller-access-token-not-shown]

HTTP/1.1 200 OK
Content-Type: application/json

{
  "service_id": "orders-api",
  "environment": "staging",
  "bindings": [
    {
      "binding_id": "sb-orders-db-staging",
      "alias": "orders-db-reader",
      "purpose": "database-read",
      "status": "access_verified",
      "last_checked_at": "2026-11-18T08:00:00Z",
      "support_owner": "platform-runtime"
    }
  ]
}
~~~

Ví dụ này dùng token placeholder để minh họa header xác thực, **không chứa token thật**. Phản hồi metadata cần được kiểm tra quyền ở backend; không được cho phép API catalog nhận tham số để resolve và trả trực tiếp secret value. Nếu UI có đường “Request access”, nó phải dẫn tới **authorization workflow** riêng, không tự động chuyển sang response plaintext.

### 11.3. Trả lỗi đủ hữu ích nhưng không tiết lộ quá mức

Ví dụ một response lỗi có thể mô tả:

~~~json
{
  "request_id": "req-21d4",
  "stage": "validate_secret_binding",
  "status": "blocked",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED",
  "action": "request_access_for_service_identity",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-913c"
}
~~~

Không có value hoặc physical path. Nếu người yêu cầu không được phép biết resource tồn tại, backend có thể phải dùng phản hồi ít chi tiết hơn theo threat model để tránh **resource enumeration**. Mức thông tin chi tiết cho service owner và người chỉ có quyền xem portal nên khác nhau.

### 11.4. Acceptance criteria cho UI và API

Một luồng self-service đạt yêu cầu khi:

1. Người dùng thuộc cohort được phép xem và yêu cầu binding hợp lệ.
2. Không có secret value trong response, client-side state, source code, link và log.
3. Có trạng thái bất đồng bộ, owner, lỗi có hướng giải quyết và mã tương quan.
4. Có kiểm tra quyền ở cả control plane, secret manager và runtime.
5. Chỉ xác nhận **usable** sau khi workload thật đã được kiểm chứng sử dụng tài nguyên trong phạm vi cần thiết.
6. Một người không có quyền dù đoán đúng reference vẫn không đọc được secret.
7. Trường hợp đặc biệt có đường ngoại lệ và audit; không phải gửi password thủ công.

## 12. Tình huống A: tạo HTTP API mới dùng PostgreSQL staging

**Bối cảnh minh họa:** đội orders tạo service mới bằng software template chuẩn. Service cần kết nối PostgreSQL staging. Developer muốn tự hoàn tất việc này mà không biết nội bộ secret manager lưu ở đâu.

### 12.1. Đường đi không phù hợp

1. Portal hỏi người dùng điền DB_PASSWORD.
2. Template ghi password vào file cấu hình của repository.
3. Catalog import repository và hiển thị password ở trang “Configuration”.
4. Pipeline in ra full connection string khi kết nối lỗi.
5. Một nhân viên có quyền đọc catalog lấy được password dù không thuộc nhóm sở hữu database.

Đây không phải self-service an toàn. Các vấn đề gồm **thu thập plaintext không cần thiết, nhiều bản sao, truy cập không đúng vai trò, không thể thu hồi hiệu quả**.

### 12.2. Đường đi được thiết kế tốt hơn

| Bước | Trách nhiệm của IDP | Người dùng nhìn thấy |
| --- | --- | --- |
| Chọn template | Xác định workload chuẩn, owner và danh tính workload | Loại service, môi trường, giới hạn hỗ trợ |
| Yêu cầu database | Kiểm tra policy/quota và tạo resource | Request ID, profile và trạng thái |
| Thiết lập credential | Secret manager tạo/quản lý credential; control plane đăng ký binding | Alias và trạng thái credential binding |
| Triển khai | Runtime nhận binding qua identity và cơ chế cấp được kiểm soát | Trạng thái deploy; không thấy value |
| Xác minh | Workload thử kết nối theo quyền được cấp | Kết nối đạt/chưa đạt, reason code an toàn |
| Vận hành | Rotation/lease/audit và catalog metadata được cập nhật | Owner, rotation status, hướng khắc phục |

**Không cần developer copy password vào portal**. Một số hệ thống vẫn cần developer có quyền truy cập credential để thao tác chuyên môn; quyền đó phải được cấp theo mục đích và đường chuyên biệt, không vì họ có quyền xem catalog.

### 12.3. Tiêu chí thành công đầu cuối

**Technical success:** yêu cầu provisioning, binding và triển khai trả trạng thái đúng hợp đồng.

**Task success:** application có thể kết nối và dùng database trong quyền đã cấp; owner/resource/policy đúng; không có credential plaintext trong catalog.

**Self-service success:** developer hoàn tất qua golden path mà không cần platform engineer gửi password/tự sửa quyền bằng tay ngoài workflow.

**Guardrail:** không đọc credential chéo môi trường/đội, không lộ trong API/index/log, không tạo resource mồ côi, có audit và kế hoạch rotation.

### 12.4. Khi lỗi cần điều tra gì?

Nếu service không kết nối:

- Binding đã tồn tại hay chưa?
- Workload identity đang chạy có đúng với identity được phép không?
- Credential version có đang active và chưa revoked không?
- Runtime đã cập nhật giá trị mới khi rotate chưa?
- Network/database policy có chặn kết nối không?
- Log đã được redaction, có correlation ID và owner đúng chưa?

Không nên đề xuất developer “in mật khẩu ra log để xem thử”. Thay vào đó, công cụ kiểm tra phải báo **trạng thái từng điều kiện** mà không tiết lộ secret.

## 13. Tình huống B: quản lý TLS certificate cho API production

**Bối cảnh minh họa:** một service production dùng TLS. Đội vận hành muốn thấy chứng chỉ nào sắp hết hạn và tự yêu cầu gia hạn theo policy, nhưng không muốn để khóa riêng xuất hiện trong catalog hoặc portal.

### 13.1. Metadata cần xem

- Service ID, owner, môi trường và mục đích certificate (server TLS/mTLS).
- Certificate record ID hoặc alias đã phân quyền.
- CA/issuer ở mức thông tin cho phép.
- Thời hạn hết hạn hoặc khoảng cảnh báo được phép hiển thị.
- Renewal status, thời điểm kiểm tra gần nhất và owner xử lý.
- Trạng thái deployment/verification tới các endpoint hoặc consumer liên quan.

### 13.2. Giá trị không được đưa vào catalog

- Private key, key-store password, signing key hoặc token của CA.
- PFX/PKCS#12 bundle chứa private key.
- Secret dùng để cấp lại hoặc tự động gia hạn.
- Nội dung debug từ thành phần PKI có chứa credential.

Public certificate hoặc fingerprint có thể được phân phối khi cần để kiểm chứng; nhưng vẫn phải xem **metadata của hệ thống nội bộ có cần giới hạn hiển thị**.

### 13.3. Quy trình gia hạn đề xuất

1. PKI/controller theo dõi expiry và tạo một sự kiện **renewal_due**.
2. Catalog hiển thị trạng thái/scope cho owner có quyền.
3. Controller được ủy quyền xin certificate mới từ CA; khóa riêng ở trong ranh giới được bảo vệ.
4. Runtime/load balancer nhận certificate qua kênh được phép, thực hiện reload/cutover theo cơ chế phù hợp.
5. Kiểm tra endpoint trình bày đúng public certificate/chain, SAN, thời hạn và health.
6. Xác minh replica hoặc client cần thiết đã chấp nhận thay đổi và các kiểm tra policy đạt.
7. Cập nhật metadata **renewal_verified**, giữ audit; xử lý key/version cũ theo vòng đời được cho phép.

**Không xem “certificate issued” là “TLS service đã an toàn”.** Chứng chỉ có thể đã cấp nhưng chưa được triển khai, sai SAN, không khớp private key hoặc còn một replica dùng version cũ.

### 13.4. Guardrail cụ thể

| Rủi ro | Điều kiện kiểm soát |
| --- | --- |
| Private key lộ qua catalog | Schema catalog không có key material, kiểm thử response/index/export |
| Cấp chứng chỉ sai tên | CA/PKI xác minh identity và SAN theo scope được phép |
| Gia hạn quá muộn | Cảnh báo theo TTL/expiry, owner rõ và theo dõi lỗi controller |
| Một phần replica chưa cập nhật | Verification ở rollout và tín hiệu mTLS/handshake thích hợp |
| Tự động rotate gây downtime | Có phương án chuyển tiếp và khôi phục được kiểm tra trước |
| Mất khả năng điều tra | Có request/certificate record ID, audit và correlation ID mà không lộ key |

## 14. Đưa service hiện hữu vào catalog mà không nhập secret value

Brownfield đặc biệt dễ gặp tình huống bí mật nằm trong file cấu hình cũ, pipeline variable, script hoặc repository. Mục tiêu **adopt existing** không phải import nguyên trạng mọi biến môi trường vào catalog.

### 14.1. Khảo sát hiện trạng theo quyền

Với một service đã chạy, cần xác định:

- Có những **credential purposes** nào: database read/write, third-party API, message broker, TLS/mTLS?
- Giá trị đang được lưu ở hệ thống nào, owner là ai và ai đang được quyền đọc?
- Có secret hardcoded hoặc được phát tán sang CI/log/backups không?
- Service identity/runtime hiện tại có hỗ trợ cấp bí mật được kiểm soát không?
- Các consumer dùng một secret chung hay có thể tách quyền theo service?
- Credential có thời hạn, rotation mechanism, rollback và dependency nào?

Không đưa plaintext ra công cụ khảo sát chỉ để “dễ tổng hợp”. Nếu bắt buộc phải kiểm tra sự tồn tại, sử dụng **metadata-only scanner hoặc báo cáo đã được redaction**, được chạy trong phạm vi có quyền.

### 14.2. Lộ trình chuyển đổi theo mức rủi ro

| Giai đoạn | Việc thực hiện | Tiêu chí hoàn tất |
| --- | --- | --- |
| **Inventory** | Liệt kê secret purpose/nguồn/owner không lấy plaintext | Có bảng quan hệ được xác minh |
| **Classify** | Xác định dữ liệu cần bảo vệ và nơi đang phơi lộ | Có danh sách rủi ro và scope xử lý |
| **Register** | Đăng ký alias/binding metadata vào catalog | Không có raw value trong catalog/index |
| **Authorize** | Thiết kế workload identity và policy | Caller/consumer đúng được quyền, caller sai bị từ chối |
| **Migrate delivery** | Chuyển cách cấp bí mật qua runtime integration | Ứng dụng hoạt động, tương thích được kiểm chứng |
| **Rotate/revoke old** | Thay credential cũ theo kế hoạch phù hợp | Consumer mới hoạt động; bản cũ bị thu hồi khi an toàn |
| **Clean up** | Xử lý cấu hình và bản sao cũ theo policy | Không còn đường lộ đã biết trong phạm vi xử lý |
| **Operate** | Theo dõi rotation, access, audit và drift | Owner, runbook và chỉ số vận hành có hiệu lực |

Một lần adopt catalog có thể chỉ thực hiện **inventory + metadata registration**. Không được báo “fully migrated secrets” khi ứng dụng vẫn đọc credential cũ trong repo hoặc runtime và chưa xác minh quá trình chuyển.

### 14.3. Di chuyển secret là một change có rủi ro

Nếu thay database credential production, cần xem:

- Các consumer có thể chuyển đồng thời không, hay cần giai đoạn chấp nhận song song?
- Có session/connection pool giữ credential cũ không?
- Khi lỗi, có thể rollback mà không tăng nguy cơ sử dụng credential bị lộ không?
- Có đủ kiểm thử kết nối, quy trình trực và thời điểm thực hiện phù hợp không?
- Việc rotate có ảnh hưởng consumer ngoài catalog chưa được phát hiện không?

Không đưa một script “replace all passwords” vào golden path nếu chưa kiểm chứng phạm vi ảnh hưởng. **Tách catalog metadata** là điều kiện nền, còn thay đổi cơ chế cấp secret cần kế hoạch riêng với owner.

## 15. Kiểm thử để chứng minh catalog không phát tán secret

Một tiêu chí bảo mật tốt phải có **bằng chứng kiểm tra được**, không dừng ở lời hứa “backend đã được mã hóa”. Mục tiêu quan trọng là **không có secret value trong mọi projection, serialization, export và đường tiêu thụ catalog**.

### 15.1. Các lớp kiểm thử

| Lớp | Điều cần kiểm chứng | Cách thực hiện phù hợp |
| --- | --- | --- |
| **Schema contract** | Entity/API không có field chứa secret value | Schema allowlist, kiểm tra serializer và event contract |
| **Ingestion** | Input plugin/import có field nguy hiểm bị chặn/redact trước khi lưu | Test với canary placeholder không phải secret thật |
| **API response** | REST/GraphQL không trả plaintext hoặc provider response | Contract tests cho nhiều role và trường truy vấn |
| **UI/browser** | Không có raw value trong HTML, client state, network response hoặc local cache | Kiểm tra luồng người dùng theo role có quyền/không quyền |
| **Search/export** | Full-text index, CSV, webhook, feed không có secret value | Kiểm tra output/index bằng test fixture |
| **Authorization** | Đọc metadata khác quyền đọc value; role chéo đội/môi trường bị từ chối | Negative permission tests trên catalog, binding API, secret store |
| **Runtime** | Đúng workload đọc được; sai workload bị từ chối | Integration test với test secret và identity thử nghiệm |
| **CI/logs/telemetry** | Không có token/key trong log, trace, metric label, incident bundle | Data classification tests và kiểm tra structured logging |
| **Rotation** | Version mới được dùng, old version xử lý đúng và metadata được cập nhật | E2E test rotation trong môi trường an toàn |
| **Revocation** | Credential bị thu hồi không còn được cấp; trạng thái catalog không đánh lừa | Test revoke và fail-closed behavior |

### 15.2. Kiểm thử với marker không có giá trị xác thực

Để kiểm tra đường rò rỉ, có thể dùng **chuỗi giả hoàn toàn không có khả năng đăng nhập** trong test fixture, ví dụ:

~~~json
{
  "fixture_secret_marker": "DO_NOT_PUBLISH_FIXTURE_MARKER_742",
  "service_id": "test-service",
  "expected_catalog_projection": {
    "service_id": "test-service",
    "secret_binding": {
      "alias": "test-db-binding",
      "status": "configured"
    }
  }
}
~~~

**Test expectation:** marker chỉ tồn tại trong môi trường kiểm thử của secret store hoặc fixture do test sở hữu; nó không xuất hiện trong catalog API, index, export, HTML, application event hoặc log đã kiểm tra. Không dùng secret production để “thử xem có rò không”.

Với một test tự động, có thể kiểm tra ý tưởng ở dạng pseudocode:

~~~text
GIVEN a non-production secret fixture contains a unique dummy marker
AND catalog has a valid metadata-only binding to that fixture
WHEN catalog API, search, export, webhook and UI render are executed
THEN no output contains the marker
AND no catalog schema field can carry the secret payload
AND unauthorized secret-store read is denied
AND an authorized workload may read only its test credential
AND the test leaves no leaked data or active credentials behind
~~~

Lưu ý không phải mọi dạng bí mật sẽ trùng một marker dạng text; test này **chỉ là một lớp phòng vệ**. Cần kiểm schema, binary payloads, encoder, serialized objects, logs và đường export khác bằng cơ chế phù hợp, không coi một grep marker duy nhất là bảo đảm hoàn chỉnh.

### 15.3. Negative tests quan trọng hơn demo thành công

Một bộ kiểm tra nên có các trường hợp:

1. Developer thuộc đội A xem catalog đội A nhưng **không đọc được value của đội B**.
2. Workload staging không đọc được credential production dù tên alias gần giống.
3. Người biết binding ID nhưng không có quyền vẫn nhận kết quả từ chối.
4. Người có quyền đọc catalog không tự suy ra quyền API **read-secret-value**.
5. Người có quyền sửa metadata không thể trỏ binding sang secret người khác sở hữu.
6. Khi secret manager lỗi, catalog không hiển thị bản sao plaintext như fallback.
7. Khi ingestion nhận raw credentials, dữ liệu bị loại/chặn và log không chứa raw credentials.
8. Sau rotation/revocation, catalog báo trạng thái thực và không còn chỉ dẫn dùng version cũ.
9. Token vô tình chứa trong URL, pipeline output hoặc error không đi vào catalog.
10. Certificate bundle chứa private key bị xử lý theo classification secret, không cho export như public certificate.

### 15.4. Rà soát cả data flow lịch sử

Nếu catalog đã từng nhận plaintext, sửa schema mới không tự xóa:

- Dữ liệu trong database bản cũ, snapshot và backup.
- Index đã lập, cache CDN/proxy/browser trong phạm vi đã dùng.
- Log, traces, event replay store và webhook consumer.
- Export, tài liệu/ticket hoặc môi trường sao chép.

Đây là vấn đề **đánh giá và ứng phó rò rỉ**, không chỉ refactor. Cần tuân thủ chính sách incident response/retention, phối hợp security, cân nhắc rotate/revoke, và xác minh bản sao có thể được làm sạch theo quyền/pháp lý.

## 16. Theo dõi trải nghiệm và trạng thái bí mật mà không thu thập chính giá trị

Một IDP cần đo hiệu quả self-service và độ tin cậy vận hành. Những metric này **không đòi hỏi lưu mật khẩu hoặc private key**.

### 16.1. Chỉ số sản phẩm và vận hành

| Câu hỏi | Metric gợi ý | Guardrail |
| --- | --- | --- |
| Developer có liên kết secret được không? | Tỷ lệ binding request hợp lệ đạt **access_verified** | Không cấp sai owner/environment |
| Tác vụ mất bao lâu? | P50/P90 thời gian từ request đến workload dùng được | Không chỉ đo thời gian tạo mapping |
| Có tự phục vụ thật không? | Tỷ lệ hoàn tất không cần can thiệp ngoài quy trình | Không giấu ticket hoặc workaround |
| Lỗi thường ở đâu? | Số case lỗi theo reason_code, scope, stage | Không đặt secret value trong error labels |
| Rotation có hoạt động? | Tỷ lệ rotation được xác minh trước deadline, consumer pending | Không xem “issued” là “deployed” |
| Chứng chỉ có an toàn trước expiry? | Binding approaching expiry, renewal failure, verified delivery | Không lộ full SAN nếu scope hạn chế |
| Quyền có đúng không? | Unauthorized read denied, policy drift và binding mismatch | Không báo quá chi tiết bí mật tenant khác |
| Có gánh nặng hỗ trợ? | Ticket/100 case, thời gian xử lý thủ công | Không giảm ticket bằng bỏ kênh hỗ trợ |
| Có nợ vòng đời? | Stale binding, unused secret, orphan credential, revoked-but-referenced | Thu hồi theo policy và dependency |

**Không dùng “số lượt đọc secret” làm mục tiêu càng cao càng tốt.** Lượt đọc tăng có thể do cache kém, retry vòng lặp hoặc một chương trình lỗi; đây là tín hiệu vận hành/an ninh cần diễn giải theo workload.

### 16.2. Event telemetry chỉ chứa trạng thái và ngữ cảnh tối thiểu

~~~json
{
  "event_id": "evt-binding-91",
  "event_type": "secret_binding_access_verified",
  "occurred_at": "2026-11-18T09:10:00Z",
  "case_id": "provision-orders-db-84",
  "service_id": "orders-api",
  "environment": "staging",
  "purpose": "database-read",
  "binding_id": "sb-orders-db-staging",
  "result": "success",
  "policy_decision": "allow",
  "correlation_id": "trace-10a3",
  "schema_version": 1
}
~~~

Đây là **ví dụ event học thuật**. Binding ID, service ID và purpose cũng phải được phân quyền/giảm chi tiết nếu nhạy cảm. Sự kiện **verified** phải dựa trên phép kiểm tra thật ở workload hoặc hệ thống xác minh, không phát ngay khi metadata được lưu.

### 16.3. Phân biệt trạng thái của bốn công việc

| Công việc | Technical success | Task success |
| --- | --- | --- |
| **Register binding** | Bản ghi metadata đã tạo | Mapping đúng, đã xác minh quyền và consumer theo scope |
| **Provision secret-backed resource** | Resource được cấp phát | Workload truy cập dùng được, owner/policy đúng |
| **Rotate secret** | Secret version mới tồn tại | Consumer chuyển sang version hợp lệ và đã xác minh |
| **Renew certificate** | CA phát certificate mới | Endpoint sử dụng đúng chain/key, health đạt, không gián đoạn ngoài điều kiện cho phép |

Một số trạng thái từ chối là **thành công của policy**, nhưng không phải thành công của JTBD “có resource dùng được”. Đo theo loại kết quả để tránh báo sai.

### 16.4. Chất lượng dữ liệu đo

Các chỉ số cần được tính theo **case_id** thay vì số API call, phân biệt request và attempt/retry. Báo rõ cohort đủ điều kiện, cửa sổ đo, case đang mở/đang chờ, sự kiện đến muộn và lỗi telemetry. Mục tiêu là cải thiện **quy trình**, không xếp hạng người dùng theo số lỗi truy cập secret.

## 17. Trách nhiệm giữa developer, platform, security và service owner

Tách dữ liệu chỉ bền vững khi có **owner và ranh giới trách nhiệm**. Một phần lớn sự cố secret xảy ra không phải do thiếu một nút trong portal, mà do không ai quản lý vòng đời hoặc chính sách bị áp không nhất quán.

| Vai trò | Trách nhiệm chính | Quyền không nên mặc định |
| --- | --- | --- |
| **Developer/service owner** | Nêu purpose, workload, môi trường, sử dụng binding đúng; xác minh kết nối và tác động khi rotate | Xem mọi plaintext secret của môi trường/đội khác |
| **Platform product owner** | Định nghĩa nhu cầu, scope self-service, trải nghiệm trạng thái và mục tiêu sản phẩm | Bypass authorization để “demo cho nhanh” |
| **Platform engineering** | Duy trì control plane, binding registry, integrations, event contract, recovery và support | Trả secret value qua catalog debug endpoint |
| **Security/IAM** | Quyền tối thiểu, policy, phân loại dữ liệu, đánh giá threat model và giám sát truy cập | Coi mọi metadata đều công khai nếu không có password |
| **PKI/certificate owner** | CA/certificate issuance, rotation, revocation, trust policy, key handling | Đưa CA private key vào repo hoặc portal |
| **SRE/on-call** | SLO, incident response, runtime health, rollout/rollback và hỗ trợ khẩn cấp | Sao chép secret vào ticket/log để điều tra |
| **Audit/compliance (nếu có)** | Quy định lưu vết, kiểm tra vi phạm và bằng chứng tuân thủ | Thu plaintext vào báo cáo để dễ đối chiếu |

### 17.1. RACI đơn giản cho một binding

Ví dụ phân chia trách nhiệm, cần điều chỉnh theo tổ chức:

| Hoạt động | Service team | Platform | Security/IAM |
| --- | --- | --- | --- |
| Xác nhận mục đích secret | **Chịu trách nhiệm nội dung** | Tư vấn contract | Tư vấn phân loại |
| Duy trì schema catalog không có value | Tham gia kiểm tra | **Owner triển khai/vận hành** | Kiểm tra yêu cầu an toàn |
| Policy cấp và đọc | Cung cấp use case/identity | Triển khai tích hợp | **Owner chính sách** |
| Xác minh consumer kết nối | **Owner kiểm tra ứng dụng** | Hỗ trợ infrastructure | Xem tác động policy |
| Rotation có ảnh hưởng production | Chấp nhận tác động và kiểm chứng | Điều phối/cung cấp workflow | Đặt tiêu chuẩn và ngoại lệ |
| Phát hiện rò rỉ | Báo ngay, ngừng chia sẻ | Cô lập pipeline/system | Điều phối ứng phó theo quy trình |

Chữ **owner** là trách nhiệm thực tế, không thay thế quy trình cấp quyền. Người được liệt kê trong catalog không mặc nhiên có quyền lấy khóa riêng hoặc override sự từ chối của secret manager.

## 18. Những sai lầm dễ mắc và cách điều chỉnh

| Sai lầm | Hệ quả | Cách đúng hơn |
| --- | --- | --- |
| Lưu password/token trong thuộc tính catalog | Người được quyền tra cứu có thể đọc secret | Chỉ lưu alias, purpose, status, owner theo quyền |
| UI mask nhưng backend vẫn trả plaintext | Lộ qua network, DOM, plugin, export | Không đưa secret vào schema/API catalog |
| Đặt token trong URL reference | Bị copy qua logs/history, tạo bearer URL | Dùng opaque ID không có quyền tự thân |
| Cho phép mọi người biết alias thì đọc được value | Lỗ hổng authorization và enumeration | IAM/secret store kiểm tra principal, resource, action và context |
| Sử dụng một token admin chung cho mọi workload | Blast radius lớn khi lộ | Workload identity và quyền tối thiểu theo service/env |
| Chỉ kiểm read mà cho phép sửa binding tùy ý | Redirect secret sang consumer không đúng quyền | Kiểm write/ownership và chống confused-deputy |
| Nghĩ Base64 là encryption | Credentials vẫn dễ bị giải mã | Bảo vệ secret store, key management và quyền |
| Cho rằng public certificate file luôn vô hại | Có thể là bundle chứa private key hoặc lộ SAN nhạy cảm | Phân loại nội dung và metadata trước khi hiển thị |
| Coi certificate issued là rotation thành công | Endpoint vẫn dùng key/cert cũ | Xác minh thực tế TLS/consumer sau deploy |
| Mặc định rotation luôn không gián đoạn | Service mất kết nối vì chưa reload hoặc không dual-key | Thiết kế rollout, overlap/rollback theo khả năng hệ thống |
| Debug bằng cách in biến môi trường | Password xuất hiện trong CI/log và ticket | Kiểm tra state/permission bằng reason code đã redaction |
| Nhập mọi cấu hình cũ vào catalog | Plaintext bị nhân bản, search index phát tán | Inventory và sanitize trước ingest, adopt theo scope |
| Kết luận access_verified khi chỉ tạo alias | Report self-service quá cao | Test runtime thực và ghi rõ status khác nhau |
| Chỉ xem dữ liệu của UI | Bỏ qua CLI/API, log, index và webhook | Kiểm tra toàn bộ data flow và serialization |
| Tự xóa hiển thị khi phát hiện lộ | Bỏ sót backup/cache và credentials đang còn hiệu lực | Incident response, rotate/revoke, xử lý bản sao theo policy |
| Cấp quyền quá rộng cho người hỗ trợ | Operator có quyền đọc mọi secret không cần thiết | Cơ chế hỗ trợ theo role, audit và break-glass được kiểm soát |

**Nguyên tắc thiết kế quan trọng nhất:** giữ **khả năng tự phục vụ** ở cấp nhiệm vụ mà không biến catalog thành kho bí mật thứ hai hoặc cổng giải mã cho người có quyền tra cứu thông tin.

## 19. Bài tập thực hành: thiết kế metadata-only catalog cho một service

### 19.1. Bối cảnh giả định

Đội commerce có một service **checkout-api** cần:

- Đọc database PostgreSQL staging bằng workload identity.
- Gọi một nhà cung cấp dịch vụ ngoài tổ chức qua API credential.
- Phục vụ HTTPS bằng certificate TLS do PKI nội bộ quản lý.
- Hiển thị owner, đường hỗ trợ và trạng thái rotation trong service catalog.
- Cho phép developer yêu cầu binding và theo dõi kết quả, nhưng **không** đọc private key hay credential plaintext qua portal.

Các ví dụ dưới đây chỉ để học kiến trúc, không yêu cầu truy cập bất kỳ secret thật nào.

### 19.2. Nhiệm vụ

1. **Phân loại dữ liệu:** liệt kê secret value, reference, metadata hiển thị, metadata hạn chế và audit.
2. **Vẽ data flow:** developer → portal/API → control plane → policy → secret store → workload → trạng thái catalog.
3. **Định nghĩa quyền:** developer đội commerce, service runtime staging, workload production, platform operator và người ngoài đội nhìn thấy gì?
4. **Tạo schema catalog:** chứa service ID, owner, alias, purpose, environment, trạng thái và hướng hỗ trợ; tuyệt đối không có plaintext.
5. **Tách contract control plane:** binding request, policy decision, operation status, access verification, rotation status.
6. **Viết hai negative tests:** biết alias không cho phép đọc value; staging identity không được đọc secret production.
7. **Viết thử nghiệm xoay secret:** kiểm tra consumer nhận version mới, liên kết cũ bị thu hồi theo kế hoạch, lỗi được báo có hướng sửa.
8. **Viết thử nghiệm TLS:** kiểm tra certificate được cấp và endpoint đang dùng đúng chain/certificate, không xuất private key.
9. **Kiểm thử đường rò rỉ:** catalog API, index, UI, log, event/webhook và export phải không chứa canary marker.
10. **Đặt acceptance criteria:** khi nào developer được xem là hoàn tất tự phục vụ mà không cần copy credential qua chat.

### 19.3. Bảng phân loại để điền

| Thuộc tính | Giá trị ví dụ không nhạy cảm | Phân loại | Nguồn có thẩm quyền | Được hiển thị cho ai? |
| --- | --- | --- | --- | --- |
| Service ID | checkout-api | Metadata service | Service registry | ... |
| Owner group | commerce-team | Metadata service | Ownership registry | ... |
| Database credential purpose | database-read | Metadata theo scope | Binding registry | ... |
| Logical alias | checkout-db-reader | Metadata có thể hạn chế | Binding registry | ... |
| Physical secret locator | Không điền plaintext | Metadata hạn chế | Secret backend | ... |
| Database password | **Không đưa vào worksheet** | Secret value | Secret manager | Không qua catalog |
| TLS certificate expiry | within-30-days | Metadata vòng đời | PKI controller | ... |
| TLS private key | **Không đưa vào worksheet** | Secret value | PKI/keystore | Không qua catalog |
| Rotation status | verified | Metadata vòng đời | Rotation controller | ... |
| Audit event reference | audit-event-id | Metadata hạn chế | Audit store | ... |

Không thu thập hay dán giá trị bí mật thật vào bảng làm bài, ngay cả khi đang nghiên cứu trải nghiệm. Dùng placeholder và mapping giả để phân tích.

### 19.4. Ví dụ quyết định security design

~~~yaml
# Ví dụ decision record, không phải schema production.
decision_id: catalog-metadata-only
scope:
  service: checkout-api
  environments: ["staging", "production"]
data_boundaries:
  catalog:
    allowed: ["service_id", "owner", "credential_purpose",
              "logical_alias", "status", "support_owner"]
    forbidden: ["password", "token", "private_key", "raw_secret",
                "credentialed_url"]
  secret_manager:
    owns: ["secret_value", "versions", "leases", "revocation"]
  policy_engine:
    decides: ["binding_change", "read_secret", "rotate", "revoke"]
runtime:
  authentication: workload_identity
  authorization: least_privilege_per_service_environment
verification:
  - "Unauthorized secret reads are denied"
  - "Catalog API, index and exports never expose secret values"
  - "An authorized workload can verify resource access"
  - "Rotation completes only after consumer verification"
  - "TLS private keys remain outside catalog"
~~~

**Bài làm tốt** cần giải thích được tại sao schema chọn metadata nào là đủ để developer tự phục vụ, metadata nào phải hạn chế và làm thế nào hệ thống có thể chứng minh giá trị bí mật không bị phát tán.

### 19.5. Câu hỏi tự kiểm tra

1. Vì sao ẩn password bằng dấu sao ở frontend không ngăn được rò rỉ nếu API đã trả plaintext?
2. Secret reference khác secret value và bearer token như thế nào?
3. Vì sao người có quyền đọc catalog không được mặc định có quyền đọc secret trong vault?
4. Một secret alias không có plaintext có thể vẫn là metadata nhạy cảm trong trường hợp nào?
5. Tại sao phải kiểm tra quyền **đổi binding** ngoài quyền **đọc secret**?
6. Khi nào một certificate PEM là public certificate và khi nào phải xem bundle như secret?
7. Vì sao certificate vừa được cấp chưa đủ để kết luận TLS của service đã vận hành đúng?
8. Làm thế nào thực hiện rotation mà không để người dùng copy old/new password qua portal?
9. Nếu một API truy cập secret store bị timeout, đâu là điều kiện để retry mà không tạo trùng và không cấp quá quyền?
10. Nếu catalog API đã sửa nhưng bản index cũ từng chứa token, công việc bảo mật còn lại là gì?
11. Vì sao một integration dùng Kubernetes Secret vẫn cần RBAC, runtime protection và kiểm soát rotation?
12. Làm thế nào đo tỷ lệ self-service binding thành công mà không ghi secret value vào telemetry?

## 20. Checklist nghiệm thu một năng lực quản lý secret/certificate trong IDP

### 20.1. Thiết kế dữ liệu và API

- [ ] Catalog entity **không có field chứa password, token, private key, credentialed URL hoặc raw secret**.
- [ ] Có nguồn dữ liệu có thẩm quyền cho service owner, logical binding, secret lifecycle và policy.
- [ ] **Reference chỉ là identifier**, không phải bearer credential tự cấp quyền đọc.
- [ ] Metadata được phân loại công khai nội bộ/hạn chế theo threat model và người xem.
- [ ] Public projection, operational projection, API, GraphQL và search index áp cùng nguyên tắc bảo vệ.
- [ ] Không có đường **expand/decrypt** trong catalog endpoint để trả secret value.
- [ ] Cơ chế ingest/plugin/import chỉ nhận metadata được cho phép và có kiểm soát dữ liệu lỗi.
- [ ] Export, webhook, event bus, audit liên kết và tài liệu không phát tán plaintext.

### 20.2. Identity và chính sách

- [ ] Người gọi được xác thực ở mỗi đường quan trọng, **không chỉ trong UI**.
- [ ] Quyền xem metadata tách khỏi quyền **read/create/change/rotate/revoke secret**.
- [ ] Secret manager xác minh quyền tại nơi giá trị được cấp.
- [ ] Workload identity bị giới hạn theo service, môi trường, purpose và thời hạn phù hợp.
- [ ] Không có shared admin token dùng chung cho mọi workload theo đường mặc định.
- [ ] Có negative tests chống đọc chéo đội, chéo môi trường và confused-deputy.
- [ ] Quyền sửa reference/binding được kiểm tra nguồn/đích và ownership hợp lệ.
- [ ] Có audit cho những thao tác nhạy cảm mà **không ghi lại giá trị bí mật**.

### 20.3. Runtime và vòng đời

- [ ] Secret được cấp qua kênh bảo vệ phù hợp với runtime; không yêu cầu copy qua chat/ticket.
- [ ] Cơ chế cache, TTL, lease và refresh được thiết kế, không fallback sang plaintext catalog.
- [ ] Rotation có theo dõi **consumer đã dùng version mới và health đạt**, không chỉ version được tạo.
- [ ] Revocation/retirement có quy trình và không để lại binding/credential mồ côi ngoài kiểm soát.
- [ ] Certificate public, certificate bundle và private key được phân loại đúng.
- [ ] TLS/mTLS được xác minh ở endpoint hoặc consumer phù hợp sau renewal.
- [ ] Có kế hoạch khôi phục nếu secret manager, PKI hoặc integration gặp lỗi.
- [ ] Với brownfield, đã kiểm tra ảnh hưởng consumer, khả năng chuyển version và những bản sao cũ.

### 20.4. Chất lượng trải nghiệm và phát hiện rò rỉ

- [ ] Developer xem được alias, owner, purpose, status và **hướng xử lý lỗi an toàn** trong phạm vi quyền.
- [ ] **Binding configured** được tách khỏi **workload access verified**.
- [ ] Công việc cấp tài nguyên chỉ hoàn tất khi **consumer sử dụng được tài nguyên đúng policy**.
- [ ] Có correlation ID, request ID và trạng thái bất đồng bộ; retry không tạo duplicate ngoài ý muốn.
- [ ] Log, metrics, tracing, CI output và support flow được thiết kế để không lưu secret value.
- [ ] Có kiểm thử với **dummy marker không phải credential thật** qua catalog UI/API/index/export/webhook.
- [ ] Có negative tests cho unauthorized read, wrong environment, revoked version và invalid binding.
- [ ] Đã quy định xử lý cache, backup và rotate/revoke nếu phát hiện dữ liệu từng bị lộ.
- [ ] Có owner vận hành, support và tiêu chí đo self-service completion, lead time, rotation health.
- [ ] Không sử dụng dữ liệu telemetry để xếp hạng năng lực cá nhân; chỉ đo hệ thống công việc.

## 21. Kết luận ứng dụng

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, developer cần khám phá dịch vụ, yêu cầu tài nguyên, cấu hình TLS và theo dõi rotation một cách **tự phục vụ**. Nhưng trải nghiệm đó không yêu cầu họ nhìn thấy, sao chép hay đưa **giá trị bí mật** vào service catalog. Catalog phải cung cấp **metadata đủ hữu ích để quản trị và hành động**, còn giá trị bí mật được quản lý trong **secret manager/PKI** và chỉ đến **workload hoặc chủ thể được phép** thông qua identity, authorization và kênh cấp phù hợp.

Sự tách biệt này phải được bảo vệ xuyên **schema, API, giao diện, search index, software template, CI/CD, logs, event telemetry, export, rotation và ứng dụng đang vận hành**. Đối với certificate, cần đặc biệt phân biệt **public certificate** với **private key và key-containing bundle**; “đã cấp chứng chỉ” cũng không đồng nghĩa “endpoint TLS đã được xác minh”.

Một golden path thành công giúp developer **biết credential binding đã được cấu hình đúng, workload truy cập được tài nguyên, có đường khắc phục và trạng thái vòng đời rõ ràng**, mà không biến catalog thành kho bí mật thứ hai. Đó là cách kết hợp **trải nghiệm nhà phát triển, khả năng tái sử dụng của nền tảng và chính sách bảo vệ** trong một sản phẩm nội bộ bền vững.
