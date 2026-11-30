# Quyền thực thi và quản lý bí mật trong function

## 1. Bối cảnh: chạy serverless không có nghĩa là không cần bảo mật

Một cửa hàng triển khai **Alibaba Cloud Function Compute (FC)** để xử lý ảnh khi khách hàng upload lên **Object Storage Service (OSS)**, tạo thumbnail rồi ghi trạng thái vào một hệ thống lưu trữ khác. Code chỉ vài chục dòng nhưng vẫn có thể cần quyền đọc một prefix OSS, ghi prefix đầu ra, gọi API của dịch vụ khác và sử dụng khóa của đối tác. Nếu nhúng AccessKey vào source code hoặc cấp quyền quản trị toàn account cho function, mỗi lỗ hổng trong xử lý ảnh hay thư viện bên thứ ba đều có thể dẫn tới truy cập cloud trái phép.

Function Compute quản lý máy chủ và quá trình scale, **không tự quyết định mã nguồn được phép làm gì**, ai có thể gọi function, hoặc mật khẩu database của ứng dụng cần xoay vòng ra sao. Bảo mật serverless cần ít nhất hai cơ chế: **identity/authorization** cho quyền thao tác cloud và **secret management** cho các giá trị nhạy cảm mà ứng dụng bắt buộc sử dụng.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, sự kiện; chú trọng an toàn, mở rộng, giám sát và chi phí. Bài thuộc chương **Serverless và nền tảng ứng dụng** này tập trung vào **Quyền thực thi và quản lý bí mật trong function** với ví dụ FC, RAM, Security Token Service (STS), KMS Secrets Manager và ứng dụng Java/Spring Boot.

Sau bài học, người học có thể:

- Phân biệt **người triển khai**, **service-linked role**, **function execution role**, **trigger role**, **người gọi HTTP/API** và **KMS key/secret policies**.
- Giải thích FC **AssumeRole** để cấp bộ **STS credentials tạm thời** cho code, không nhúng AccessKey dài hạn.
- Tạo RAM trust policy cho FC và permission policy đúng **Action/Resource** theo nguyên tắc **least privilege**.
- Phân biệt **environment variables**, **KMS encryption keys**, **KMS Secrets Manager** và **dynamic vs generic secrets**.
- Thiết kế workflow đọc secret qua KMS, giới hạn quyền `kms:GetSecretValue`/`kms:Decrypt`, cache/refresh và rotation không gián đoạn.
- Kiểm soát function VPC/network access, quyền gọi HTTP trigger và event trigger.
- Thực hành trên account test, kiểm tra **AccessDenied đúng dự kiến**, điều tra logs/audit và xử lý sự cố lộ secret.

> **Phạm vi áp dụng:** tài liệu đối chiếu Function Compute 3.0, RAM, KMS và OSS từ hướng dẫn Alibaba Cloud cập nhật trong năm 2026. API, cách truyền credential, network gateway và Console có khác biệt theo runtime, region, loại function, phiên bản SDK và account. Các ví dụ dùng tài nguyên **giả định**, không cấp quyền production và không chứa bí mật thật.

## 2. Bốn lớp quyền thường bị đánh đồng

Trong FC, câu hỏi "Function có quyền gì?" không thể trả lời bằng một RAM policy duy nhất.

| Chủ thể | Danh tính / cơ chế | Quyền cần cấp | Điều thường bị nhầm |
|---|---|---|---|
**Người hoặc CI/CD triển khai** | RAM user, RAM role, federated identity | Tạo/sửa function, gắn role, tạo trigger, đọc cấu hình theo nhiệm vụ | Có quyền deploy **không đồng nghĩa** code runtime tự có quyền đó |
**Function Compute service** | Service-linked role, ví dụ `AliyunServiceRoleForFC` | Hạ tầng FC dùng một số tính năng như ghi log, truy cập VPC, async invocation | Không phải permission policy nghiệp vụ cho code |
**Function execution role** | RAM role được gắn ở **Function Role** | API mà **mã function** cần gọi như OSS, KMS, Tablestore | Không phải role của user gửi HTTP request |
**Event trigger / nguồn gọi** | Trigger-level role và permission theo event source | OSS/EventBridge/API Gateway gọi function theo loại trigger | Trigger role không thay execution role |
**HTTP/API caller** | HTTP trigger authentication/JWT/signature hoặc RAM identity | Có quyền kích hoạt endpoint và quyền nghiệp vụ | Gọi được function không được suy ra có quyền đọc mọi secret |
**KMS key/secret policy** | Identity-based policy và resource policy của key/secret | Đọc một secret, sử dụng một key cụ thể | RAM role đủ quyền FC không tự đủ quyền KMS |

### 2.1. Sơ đồ ranh giới quyền

```mermaid
flowchart TB
    DEV["Người triển khai / CI-CD"]
    DEPLOY["RAM: quyền quản lý FC & attach role"]
    FC["Function Compute"]
    SLR["Service-linked role FC"]
    TRIGGER["OSS upload / EventBridge / HTTP caller"]
    TR["Role/quyền trigger + HTTP authentication"]
    ROLE["Function execution role"]
    STS["STS credentials tạm thời"]
    CODE["Mã function / Java hoặc Python runtime"]
    KMS["KMS Secrets Manager"]
    OSS["OSS bucket/prefix"]
    DEV --> DEPLOY --> FC
    SLR -. "Thao tác hạ tầng FC được hỗ trợ" .-> FC
    TRIGGER --> TR --> FC
    FC -->|"AssumeRole khi có cấu hình"| ROLE
    ROLE --> STS --> CODE
    CODE -->|"kms:GetSecretValue"| KMS
    CODE -->|"oss:GetObject / PutObject"| OSS
```

**Ví dụ sai:** quản trị viên cấp `AliyunOSSFullAccess` cho execution role chỉ để đọc một ảnh và ghi một thumbnail. Khi code bị khai thác, kẻ tấn công có thể có quyền trên rất nhiều bucket thay vì chỉ dữ liệu liên quan. Tương tự, gắn quyền `kms:*` lên mọi secret/key là mở rộng bề mặt tấn công không cần thiết.

### 2.2. Quyền quản lý function khác quyền thực thi

Một pipeline release có thể cần:

- Quyền tạo/sửa cấu hình function, deploy version hoặc cập nhật alias.
- Quyền sử dụng/chọn RAM role được phép gắn (ví dụ `ram:PassRole` trong những thao tác yêu cầu).
- Quyền đăng ký trigger hay cấu hình log theo nhiệm vụ.

Nhưng pipeline **không nên mặc định** có quyền đọc nội dung secret production hoặc quyền KMS decrypt toàn account. Ngược lại, execution role **không cần** quyền chỉnh sửa code/config function đang chạy, tạo thêm role hoặc thay chính sách RAM của chính nó.

Việc phân biệt này quan trọng với **separation of duties**: người phát hành ứng dụng, người quản trị security và service tự chạy có thể là ba principal khác nhau. Nếu người có quyền sửa code function đang chạy đồng thời có khả năng đặt role rộng hơn lên function, họ có thể gia tăng tác động; cần code review và kiểm soát `PassRole`.

## 3. Function execution role hoạt động thế nào?

Khi một function được cấu hình **Function Role**, Alibaba Cloud Function Compute có thể sử dụng **STS AssumeRole** để nhận AccessKey ID, AccessKey Secret và SecurityToken **tạm thời** theo permission policy của role. Runtime nhận bộ credential qua context, headers hoặc môi trường tùy runtime/phiên bản; ứng dụng dùng bộ này để ký request tới OSS, KMS hoặc API khác.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP/OSS Trigger
    participant FC as Function Compute
    participant RAM as RAM/STS
    participant CODE as Function Runtime
    participant KMS as KMS Secrets Manager
    participant OSS as OSS
    T->>FC: Invoke event/HTTP
    FC->>RAM: AssumeRole(execution role)
    RAM-->>FC: STS access key + secret + security token
    FC->>CODE: Invocation + temporary credentials
    CODE->>KMS: GetSecretValue ký bởi STS
    KMS-->>CODE: Secret được phép truy cập
    CODE->>OSS: GetObject/PutObject ký bởi STS
    OSS-->>CODE: Phản hồi theo RAM/bucket policy
    CODE-->>FC: Kết quả nghiệp vụ, không chứa secret
```

**Ba loại giá trị phải phân biệt:**

| Giá trị | Nguồn | Dùng làm gì? | Cách quản lý |
|---|---|---|---|
`AccessKeyId` + `AccessKeySecret` + `SecurityToken` của **STS** | STS qua function execution role | Ký Alibaba Cloud API | Credential tạm thời, hạn chế scope và không log |
**Secret nghiệp vụ**: password DB, API token đối tác, webhook signing key | KMS Secrets Manager hoặc hệ thống quản lý secrets phù hợp | Xác thực với DB/đối tác hoặc ký nghiệp vụ | Version, rotation, cache, access policy |
**KMS encryption key** | KMS | Mã hóa/giải mã secret hoặc dữ liệu | Key policy, vòng đời/key rotation độc lập |

Đối với FC hiện hành, tài liệu `Use a function role to access other cloud services` nêu bộ STS dùng trong một invocation có **thời hạn cố định 36 giờ**, trong khi timeout một invocation được sản phẩm giới hạn tối đa **24 giờ**. Đây là **thông số theo tài liệu FC năm 2026**, không được dùng làm giả định chung cho mọi STS từ ECS, ACK hoặc ứng dụng tự `AssumeRole`. Nếu giữ client xuyên các invocation trong container tái sử dụng, phải xem cách credentials được cấp/refresh theo runtime và không lưu vĩnh viễn.

## 4. Trust policy và permission policy: hai câu hỏi khác nhau

**Trust policy:** "Ai được phép assume role này?" Với Function Compute, principal service thường là `fc.aliyuncs.com`.

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": ["fc.aliyuncs.com"]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Trust policy này dùng cho **role trusted by Function Compute**; không tự cấp quyền đọc OSS, KMS hay RDS. Không thay principal bằng `ecs.aliyuncs.com` nếu role được FC assume. Tạo role trong RAM Console với **Principal Type: Cloud Service**, chọn **Function Compute/FC**, sau đó kiểm tra trust document.

**Permission policy:** "Role được gọi API nào, trên resource nào?" Ví dụ function chỉ đọc ảnh đầu vào, ghi thumbnail và đọc một secret riêng:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:shop-media-test/incoming/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:shop-media-test/thumbnails/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": "kms:GetSecretValue",
      "Resource": "acs:kms:<REGION_ID>:<ACCOUNT_ID>:secret/shop/partner-api-test"
    },
    {
      "Effect": "Allow",
      "Action": "kms:Decrypt",
      "Resource": "acs:kms:<REGION_ID>:<ACCOUNT_ID>:key/<KMS_KEY_ID>"
    }
  ]
}
```

**Đây là chính sách minh họa, chưa thể áp nguyên xi:** thay `<REGION_ID>`, `<ACCOUNT_ID>`, `<KMS_KEY_ID>` và bucket/prefix test; xác nhận cú pháp Resource ARN, API SDK thực gọi, key policy/secret policy và điều kiện của KMS. `kms:Decrypt` cần khi secret dùng customer-managed key (CMK) theo tài liệu KMS; nếu không có nhu cầu decrypt ngoài trường hợp đó, không cấp bừa `kms:Decrypt` trên `*`.

Chính sách này **không** cho quyền xóa object, tạo bucket, list toàn account, đọc secret khác, thay đổi secret, thêm role hay sửa IAM. Nếu ứng dụng cần kiểm tra xem file có tồn tại, nghiên cứu thêm request/permission thực tế thay vì cấp `oss:*`.

### 4.1. Nguyên tắc least privilege theo resource

| Nhu cầu | Action phù hợp để khảo sát | Resource scope | Tránh |
|---|---|---|---|
Đọc ảnh OSS | `oss:GetObject` | Một bucket/prefix đầu vào | `AliyunOSSFullAccess` trên account |
Ghi thumbnail | `oss:PutObject` | Prefix đầu ra khác input | Quyền xóa/cập nhật ACL toàn bucket |
Đọc một secret | `kms:GetSecretValue` | ARN secret cụ thể | `kms:GetSecretValue` trên `*` |
Dùng key mã hóa secret | `kms:Decrypt` nếu điều kiện yêu cầu | ARN key cụ thể | `kms:*` cho mọi key |
Ghi log Function | Cấu hình SLS/service-linked role hoặc role được hỗ trợ | Project/Logstore được phép | Quyền SLS admin không giới hạn |
Đọc RDS qua private IP | DB account/database privilege + VPC network | DB/schema và security group | Gắn RAM `AdministratorAccess` không cần |

**RAM cho phép API và database account là hai tầng khác nhau.** Function vào được VPC và có RAM policy không có nghĩa tự đăng nhập MySQL. Vẫn cần DB user/password hoặc phương thức xác thực DB được hỗ trợ và phân quyền SELECT/INSERT/UPDATE đúng bảng.

## 5. Service-linked role và Function Role không phải một

Alibaba Cloud FC cung cấp **service-linked role** để một số tính năng hạ tầng hoạt động (ví dụ logging, VPC access, asynchronous invocation). Một function có thể có **Function Role** riêng cấp quyền cho code. Tài liệu FC hiện hành nêu tính năng service-linked role được FC dùng mặc định cho một số khả năng; nếu mã cần truy cập dịch vụ khác hoặc quyền chi tiết, phải cấu hình function role.

Hãy luôn kiểm tra:

1. **Service-linked role** do dịch vụ quản lý, không thay thế permission policy của code nghiệp vụ.
2. **Function Role** chính là role FC assume để cung cấp temporary credentials cho code.
3. **Trigger-level role** có thể được OSS/EventBridge gắn để **gọi** FC, không đồng nghĩa function tự có quyền đọc toàn bộ OSS.
4. **Deployment role** là người/CI gọi API quản trị FC, không nên dùng làm execution role chỉ vì thuận tiện.

Không tự ý xóa service-linked role khi tính năng VPC/logging/async vẫn phụ thuộc vào nó. Nếu sửa role và function bắt đầu báo AccessDenied, kiểm tra role nào thực sự được dùng thay vì sửa mọi policy cùng lúc.

## 6. Environment variables: cấu hình được mã hóa khi lưu nhưng không phải secret manager

Function Compute cho phép truyền environment variables cho mỗi function. Theo tài liệu FC cập nhật **15/04/2026**:

- Giá trị khi tạo/cập nhật được **mã hóa lúc lưu bằng AES-256**, giải mã và đưa vào process environment khi instance khởi tạo.
- Tổng kích thước environment variables tối đa **4 KB**.
- Tên biến bắt đầu bằng chữ cái, có thể gồm chữ/số/dấu gạch dưới; prefix **`FC_*`** là reserved.
- FC có các biến hệ thống như `FC_FUNCTION_NAME`, `FC_REGION` và những biến dành cho credentials tạm thời.
- Cấu hình environment variables có thể khác nhau theo **function version**; thay đổi `LATEST` không mặc định sửa versions đã publish.

Ví dụ **nên dùng** cho cấu hình không nhạy cảm:

```json
{
  "OUTPUT_BUCKET": "shop-media-test",
  "OSS_ENDPOINT": "https://oss-cn-hangzhou-internal.aliyuncs.com",
  "KMS_SECRET_NAME": "shop/partner-api-test",
  "APP_ENVIRONMENT": "test",
  "THUMBNAIL_WIDTH": "320"
}
```

Ở đây `KMS_SECRET_NAME` là **tham chiếu**, không phải nội dung secret. Ví dụ endpoint chỉ minh họa region China (Hangzhou); function và bucket thật phải chọn endpoint/region tương ứng và kiểm chứng network.

Ví dụ **không nên** đưa vào config/source/IaC plaintext:

```yaml
# PHẢN VÍ DỤ — KHÔNG triển khai:
EnvironmentVariables:
  DATABASE_PASSWORD: "a-production-password"
  PARTNER_API_TOKEN: "a-real-long-lived-token"
  ALIBABA_CLOUD_ACCESS_KEY_SECRET: "real-secret-key"
```

Mặc dù FC mã hóa environment khi lưu, **process runtime nhận plaintext**, người có quyền xem/sửa cấu hình có thể tạo rủi ro lộ, và debug logs/crash dumps có thể chứa nội dung. FC documentation có hướng dẫn dùng env vars cho sensitive data ở một số tình huống; trong thiết kế bảo mật cao cần ưu tiên **KMS Secrets Manager** để quản lý version/rotation và giảm tần suất sao chép plaintext vào môi trường.

### 6.1. Biến hệ thống credentials không phải nơi tự ghi key

FC có thể cung cấp `ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET` và `ALIBABA_CLOUD_SECURITY_TOKEN` tương ứng với **temporary execution credentials**. Đây **không** phải chỗ để người dùng tự đặt RAM user AccessKey dài hạn. Code/SDK nên nhận credential qua context hoặc supported provider chain; không in toàn bộ `os.environ` hay `System.getenv()` để debug.

## 7. Thiết kế tham chiếu: Function Compute + RAM + KMS + OSS

```mermaid
flowchart LR
    UP["Client tải ảnh lên"]
    INPUT["OSS incoming prefix"]
    T["OSS event trigger<br/>Role gọi FC"]
    FC["Function Compute image-worker"]
    RAM["Execution role: chỉ đúng OSS prefix và secret"]
    KMS["KMS Secrets Manager<br/>shop/partner-api-test"]
    OUT["OSS thumbnails prefix"]
    SLS["SLS logs/metrics redacted"]
    UP --> INPUT --> T --> FC
    RAM -. "STS authorization" .-> FC
    FC -->|"GetSecretValue nếu cần"| KMS
    FC -->|"GetObject nguồn"| INPUT
    FC -->|"PutObject kết quả"| OUT
    FC -->|"request-id và status"| SLS
```

Đường đi an toàn:

1. Client được phép upload object vào `incoming/` theo policy hoặc signed upload mechanism có kiểm soát.
2. Event source gửi thông báo qua trigger được cấp quyền invoke; **không** lấy trigger role để ký OSS/KMS API của code.
3. FC khởi chạy function với execution role ít quyền và STS tạm thời.
4. Runtime lấy tên secret từ env (không chứa password) rồi gọi KMS chỉ nếu cần.
5. Code đọc đúng object được phép và ghi thumbnail sang prefix khác; kiểm tra object key/event đầu vào trước khi dùng.
6. Logs chỉ ghi request ID, object key đã xử lý/ẩn danh theo chính sách, outcome và latency; không ghi token/secret.
7. Nếu secret được rotate, SDK/cache cập nhật theo version/TTL; không redeploy toàn bộ code chỉ để đổi password khi workflow hỗ trợ.

## 8. KMS Secrets Manager: bí mật, key, version và stage

**Key Management Service (KMS)** không chỉ cung cấp khóa mã hóa. **Secrets Manager** trong KMS quản lý **giá trị bí mật** như password database, API key đối tác, OAuth client secret hoặc webhook signing key. Secret được mã hóa lúc lưu bằng key của KMS, có tên/ARN, metadata và các **versions**. Runtime được cấp quyền truy xuất secret cần thiết qua API/SDK mà không ghi plaintext vào image hoặc kho source.

| Thành phần | Ví dụ | Tác dụng |
|---|---|---|
Secret name | `shop/partner-api-test` | Danh tính logic để app tìm secret |
Secret ARN | `acs:kms:<REGION>:<ACCOUNT>:secret/shop/partner-api-test` | Resource-level authorization |
Encryption key ID | `<KMS_KEY_ID>` | Key dùng bảo vệ secret value |
Secret version ID | `v1`, `v2` | Cho phép theo dõi một lần đổi giá trị |
`ACSCurrent` | Nhãn stage gắn bản đang dùng | Mặc định `GetSecretValue` trả version này |
`ACSPrevious` | Stage dành cho bản trước | Dùng trong một số phương án rollback/dual-key |
`ACSPending` | Stage trong quá trình xoay vòng | Hỗ trợ workflow rotation tùy loại secret |
Secret value | Password/token nhạy cảm | **Không log, không trả ra API** |
Metadata | Name/type/tags/key/stages | **Không phải mọi metadata đều được KMS mã hóa** |

**Stage label là con trỏ tới version**, không phải một bản sao bí mật. Khi version mới trở thành `ACSCurrent`, phiên trước được gắn `ACSPrevious` theo cách quản lý KMS. Truy vấn mặc định vào `GetSecretValue` có thể nhận giá trị mới mà không phải đổi secret name trong cấu hình ứng dụng.

### 8.1. Generic, database, RAM và ECS secrets

| Secret type | Ví dụ | Cơ chế rotation |
|---|---|---|
**Generic secret** | API token bên thứ ba, webhook signing key | Không có automatic periodic rotation tích hợp ngay trong loại generic; muốn tự động cần workflow FC/CloudFlow hoặc công cụ riêng |
**Database secret** | Tài khoản truy cập ApsaraDB RDS | Có cơ chế quản lý/rotation theo điều kiện secret type và mode được hỗ trợ |
**RAM secret** | AccessKey của RAM user còn cần vì yêu cầu cũ | Có cơ chế rotation theo KMS; tốt hơn là thay bằng role/STS nếu có thể |
**ECS secret** | Một số secrets dành cho ECS theo dịch vụ hỗ trợ | Rotation phù hợp loại secret và môi trường |

Alibaba Cloud mô tả **dynamic rotation** cho RAM, database và ECS secrets trong những mode được hỗ trợ; một số chức năng giảm gián đoạn chỉ đạt khi app dùng **Secrets SDK** và có cơ chế refresh. Không suy ra chỉ cần bật rotation là mọi DB client trong mọi language sẽ tự đổi connection pool không cần lập trình.

### 8.2. Tránh đặt thông tin nhạy cảm vào secret metadata

KMS mã hóa **secret value**, nhưng theo tài liệu, **secret name, tags, version labels** là metadata và không nhất thiết được mã hóa. Vì vậy tên `prod/customer-123456789-ssn` hoặc tag chứa password là thiết kế sai. Dùng tên không tiết lộ PII, ví dụ `commerce/payments/partner-token-prod`, rồi quản lý quyền đọc ở cấp ARN.

## 9. Quyền đọc secret: `kms:GetSecretValue` và `kms:Decrypt`

Một function cần **đọc** secret, không có lý do tự sửa, xóa hoặc rotate secret. Quyền tối thiểu là thao tác `kms:GetSecretValue` trên **đúng secret ARN**; với secret mã hóa bằng **customer-managed key (CMK)**, caller còn cần `kms:Decrypt` trên key tương ứng theo tài liệu KMS.

Ví dụ chính sách scoped:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["kms:GetSecretValue"],
      "Resource": [
        "acs:kms:<REGION_ID>:<ACCOUNT_ID>:secret/shop/partner-api-test"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["kms:Decrypt"],
      "Resource": [
        "acs:kms:<REGION_ID>:<ACCOUNT_ID>:key/<KMS_KEY_ID>"
      ]
    }
  ]
}
```

**Không dùng** policy trên như một quy tắc mặc định cấp `kms:Decrypt` nếu secret không dùng customer-managed key. Trong một số môi trường, **KMS key policy, secret policy** hoặc phạm vi account/cross-account cũng có thể hạn chế thao tác dù role policy đã `Allow`. Key và secret có thể cần cùng KMS instance theo loại và gateway. Kiểm tra resource/condition cụ thể theo tài liệu KMS.

### 9.1. Vì sao không dùng `kms:*` trên `*`?

`kms:*` có thể cho phép thay chính sách, đọc/ghi secret khác, tạo hoặc xóa tài nguyên, thao tác key lifecycle trong phạm vi policy. Mã function chạy với quyền đó thì một lỗ hổng HTTP handler, dependency bị thay hoặc log vô ý có thể tăng mức thiệt hại từ **một API token** thành **nhiều secret trong account**.

Thay vào đó:

- Một role cho **function image-worker**, đọc đúng một secret nếu thật sự cần.
- Một role khác cho **function rotate-secret**, có `PutSecretValue`/rotation permissions được thiết kế chặt.
- Một principal triển khai IaC **không có quyền GetSecretValue trên production** nếu chỉ cần tên/ARN secret.
- Đặt resource policy chỉ khi có use case cross-account cụ thể, kiểm soát principal/trust và audit.

### 9.2. Quyền quản lý key khác quyền sử dụng key

Role có `kms:Decrypt` trên key không nên tự có `kms:ScheduleKeyDeletion` hoặc quyền thay key policy. Lỗi hoặc xóa nhầm key dùng bảo vệ secret có thể biến thành **mất khả năng giải mã dữ liệu**. Phân tách người giữ khóa, người quản lý secret và code chỉ đọc là nguyên tắc quan trọng.

## 10. Mạng của function: RAM policy không thay thế VPC access

FC là runtime serverless có đường mạng được cấu hình riêng. Theo hướng dẫn Function Compute cập nhật **15/10/2026**, function mặc định có thể truy cập mạng công cộng nhưng không tự có kết nối tới private resources trong VPC của bạn. Để truy cập RDS private IP, NAS hoặc ECS nội bộ, phải cấu hình **Allow VPC Access**, VPC, vSwitch và security group, cùng điều kiện region/zone/quota.

| Network setting | Khả năng truy cập | Dùng khi |
|---|---|---|
Public access **Yes**, VPC **No** | Đi public network và mạng nội bộ FC được hỗ trợ, không vào VPC tự tạo | Gọi public endpoint/SaaS không cần private RDS |
Public **No**, VPC **Yes** | Truy cập qua VPC; Internet đi theo routing/NAT nếu cấu hình | Function cần kết nối private DB, hạn chế egress tùy route |
Public **Yes**, VPC **Yes** | Mạng công cộng qua FC và mạng VPC của tổ chức | Workload cần cả partner API và database private |
Public **No**, VPC **No** | Bị giới hạn ngoài hai hướng trên; còn nội bộ FC theo tính năng | Function không cần outbound API riêng |

**Không suy ra “Public No + VPC Yes” nghĩa là chắc chắn không có Internet:** nếu VPC có NAT Gateway/route cho Internet, egress có thể đi từ VPC. Cần xem security group, NAT, route table, private endpoints, DNS và nhu cầu thực tế. FC cũng cảnh báo bật VPC có thể **tăng cold start latency**.

### 10.1. KMS endpoint và loại gateway

KMS có thể được truy cập qua **shared gateway** hoặc **dedicated gateway** tùy gói và kiểu triển khai. Với dedicated gateway, endpoint thường có dạng:

```text
<KMS_INSTANCE_ID>.cryptoservice.kms.aliyuncs.com
```

Phải bảo đảm function có network path/route/DNS/CA certificate thích hợp tới gateway được cấu hình. Một function đọc OSS qua API thành công nhưng `GetSecretValue` timeout có thể do **KMS gateway network**, không phải thiếu RAM policy. Trái lại, một HTTP 403/AccessDenied từ KMS với kết nối HTTPS thành công thường là vấn đề identity/policy/secret/key.

### 10.2. Tách networking và authorization

Một workload có thể đồng thời:

- Có **RAM role** `kms:GetSecretValue` đúng secret.
- Không thể tới KMS endpoint vì network/CA/DNS.
- Có VPC access tới RDS port 3306.
- Vẫn bị database từ chối vì user/password hoặc database grants sai.

Đây là **ba lớp lỗi độc lập**. Đừng mở `0.0.0.0/0` mọi cổng, tắt certificate validation hoặc cấp RAM admin để “chữa” mọi vấn đề kết nối.

## 11. Dùng execution credentials trong Python Function Compute

Ví dụ dưới đây dùng **Python built-in runtime** với thư viện `oss2` đã được đóng gói cho function. SDK nhận STS do FC truyền trong `context.credentials`. Code **không chứa AccessKey dài hạn**, và **giới hạn object key** để tránh user-controlled path ghi tùy ý.

```python
import json
import os
import re
import oss2

def handler(event, context):
    request = json.loads(event)
    doc_id = request.get("document_id", "")

    # Input validation: một mã file ngắn chỉ gồm chữ/số/gạch nối.
    if not isinstance(doc_id, str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,64}", doc_id):
        raise ValueError("invalid document_id")

    # Các giá trị này là CONFIG, không phải secret.
    bucket_name = os.environ["OUTPUT_BUCKET"]
    oss_endpoint = os.environ["OSS_ENDPOINT"]

    # Temporary STS credentials được FC đưa vào context.
    creds = context.credentials
    auth = oss2.StsAuth(
        creds.access_key_id,
        creds.access_key_secret,
        creds.security_token
    )
    bucket = oss2.Bucket(auth, oss_endpoint, bucket_name)

    # Bắt buộc ghi vào prefix mà role được phép.
    object_key = "thumbnails/" + doc_id + ".json"
    payload = json.dumps({
        "document_id": doc_id,
        "status": "ready"
    }, separators=(",", ":")).encode("utf-8")
    bucket.put_object(object_key, payload)

    # Không log creds, payload bí mật, toàn bộ env hoặc response của KMS.
    return json.dumps({"ok": True, "object_key": object_key})
```

Ví dụ chỉ minh họa **cách sử dụng execution credentials** và permission OSS; không thực hiện resize ảnh thật và không gọi KMS. Muốn dùng thực tế cần xác thực event source, đánh giá replay/idempotency, giới hạn payload, kiểm tra object size/type và chính sách bucket. Với OSS event triggers, **không tin** toàn bộ key/bucket trong event nếu role bị cấp quyền rộng hơn cần thiết.

**Ràng buộc đầu vào:** bộ `context.credentials` chỉ là credential của **function execution role**. Nó không chứng minh người gửi event là khách hàng được phép truy cập một object. Nghiệp vụ user authorization vẫn phải được kiểm tra riêng.

### 11.1. Tại sao không hardcode key trong function?

```python
# PHẢN VÍ DỤ: CẤM đưa secret thật vào source code.
# auth = oss2.Auth("LTAI_REAL_ACCESS_KEY_ID", "REAL_ACCESS_KEY_SECRET")
```

RAM user AccessKey dài hạn sống lâu, thường được sao chép qua code review, build artifact, logs và repo history. Khi dùng STS execution role, thời gian hiệu lực và permission scope được kiểm soát tại RAM. Tuy nhiên STS vẫn là **bí mật**; không in ra log hoặc dùng cho request tới URL do attacker kiểm soát.

## 12. Java Function Compute: Context, STS và tích hợp Spring Boot

Alibaba Cloud Java runtime cung cấp `com.aliyun.fc.runtime.Context`. Phương thức `getExecutionCredentials()` cho bộ temporary STS credentials; `getRequestId()` hỗ trợ correlation mà không tiết lộ key. Điều này phù hợp khi chạy Java handler trực tiếp trên FC.

### 12.1. Ví dụ Java handler dùng OSS STS

```java
package example;

import com.aliyun.fc.runtime.Context;
import com.aliyun.fc.runtime.Credentials;
import com.aliyun.fc.runtime.StreamRequestHandler;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;

import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

public class WriteStatus implements StreamRequestHandler {
    @Override
    public void handleRequest(
            InputStream input, OutputStream output, Context context) throws IOException {

        String bucketName = System.getenv("OUTPUT_BUCKET");
        String endpoint = System.getenv("OSS_ENDPOINT");

        // Thông tin xác thực tạm thời từ FC; KHÔNG log Credentials.
        Credentials credentials = context.getExecutionCredentials();
        OSS oss = new OSSClientBuilder().build(
            endpoint,
            credentials.getAccessKeyId(),
            credentials.getAccessKeySecret(),
            credentials.getSecurityToken()
        );

        try {
            byte[] content = "{\"status\":\"ok\"}".getBytes(StandardCharsets.UTF_8);
            oss.putObject(
                bucketName,
                "thumbnails/lab-status.json",
                new ByteArrayInputStream(content)
            );
            byte[] body = "{\"ok\":true}".getBytes(StandardCharsets.UTF_8);
            output.write(body);
        } finally {
            oss.shutdown();
        }
    }
}
```

Code này bám theo interface và mẫu OSS SDK của tài liệu FC Java **tháng 9/2026**. Nó là **lab handler** ghi một key cố định; không có secret kinh doanh, không ghi AccessKey và không phụ thuộc body do caller cung cấp. Trong production, version OSS SDK/FC runtime dependency phải được quản lý chặt, xử lý exception theo API, và client có thể được tái sử dụng phù hợp với lifecycle thay vì xây lại trên mỗi invocation.

### 12.2. Spring Boot trên Custom Container/Web Function

Khi đóng gói Spring Boot thành **Custom Container** chạy ở FC:

- HTTP lifecycle và entrypoint có thể khác built-in `StreamRequestHandler`; không copy nguyên handler Java vào một Controller MVC.
- Credential tạm thời của FC có thể được cung cấp qua **system environment variables** hoặc headers nội bộ của FC runtime tùy runtime và image; xác minh version/documentation trước khi dùng.
- Không forward headers `x-fc-access-key-id`, `x-fc-access-key-secret` hay `x-fc-security-token` ra API response, trace hay proxy bất kỳ.
- SDK/provider phải hỗ trợ STS có `SecurityToken`; chỉ dùng hai trường AccessKey ID/Secret sẽ gây lỗi signature/authentication.
- Nếu Spring Boot xử lý nhiều request trên cùng warm instance, thiết kế refresh/credential provider an toàn, không cache một phiên STS vĩnh viễn.
- Secret KMS có thể được fetch khi khởi động hoặc theo TTL; kiểm tra cold start, concurrency, dependency availability và rotation.

Mỗi kiểu runtime có cơ chế truyền context riêng. Ví dụ tài liệu Custom Runtime có `x-fc-access-key-id`/`x-fc-security-token`, nhưng ghi nhận một số runtime Debian 11 **không hỗ trợ `x-fc-security-token` trong headers** và hướng dẫn đọc environment variables. **Không chọn cơ chế dựa trên tên gọi “custom runtime” chung chung**; xác minh đúng image/FC version.

## 13. Cách lấy secret trong ứng dụng mà không lộ plaintext

Quy trình tốt nhất theo nguyên tắc **fetch on demand hoặc cache có kiểm soát**:

```mermaid
sequenceDiagram
    autonumber
    participant APP as Function code / SDK
    participant ROLE as FC temporary STS credentials
    participant KMS as KMS Secrets Manager
    participant EXT as API đối tác / Database
    APP->>ROLE: Lấy credentials qua runtime/provider
    APP->>KMS: GetSecretValue(shop/partner-api-test), ký STS
    KMS->>KMS: Kiểm RAM + secret/key policy; decrypt
    KMS-->>APP: ACSCurrent secret value qua HTTPS
    APP->>APP: Chỉ lưu trong cache/memory được bảo vệ
    APP->>EXT: Dùng secret để xác thực nghiệp vụ
    EXT-->>APP: Kết quả
```

### 13.1. Sử dụng SDK phù hợp thay vì tự quản lý HTTP signing

Alibaba Cloud **Secrets Manager Client SDK 2.0** (theo tài liệu ngày 21/09/2026) có chức năng caching, refresh và retry. Hỗ trợ Java, Python, Go và Node.js theo phiên bản được công bố; Java tối thiểu Java 8. Với Java có Maven dependency dạng:

```xml
<!-- Chọn release ổn định thực tế theo SDK 2.0 docs; không dùng x.x.x khi build. -->
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-secretsmanager-client-v2</artifactId>
    <version>x.x.x</version>
</dependency>
```

Đây là **mẫu dependency** từ tài liệu, không phải phiên bản có thể resolve trực tiếp. Dùng version được kiểm chứng và provider có khả năng sử dụng **temporary credentials FC** hoặc default credential provider chain mà runtime thực sự cấp. SDK có support provider không nghĩa mọi phiên bản tự nhận đúng role trong mọi FC custom runtime; cần kiểm tra môi trường.

Nếu SDK thích hợp chưa hỗ trợ cách lấy credential cụ thể của FC runtime, hãy **adapter credentials provider** từ context/STS một cách an toàn và có refresh. Không chuyển sang RAM user AccessKey dài hạn chỉ để đơn giản hóa demo.

### 13.2. Pseudocode Java cho secret không xuất hiện trong log

```java
// PSEUDOCODE: thay bằng interface cụ thể của KMS/Secrets Manager Client V2.
String secretName = System.getenv("KMS_SECRET_NAME");
CredentialProvider temporaryCredentials = fcRuntimeCredentialsProvider();
SecretClient secrets = secretClientFactory.create(temporaryCredentials);

SecretValue secret = secrets.getCurrent(secretName); // ACSCurrent
try {
    String partnerToken = secret.asText();
    partnerApi.callWithToken(partnerToken);           // Không in token.
    metrics.increment("partner_api.success");
} finally {
    secret.closeOrClearIfSupported();                 // Tùy API, giảm tồn tại plaintext.
}
```

Pseudocode **không biên dịch trực tiếp**, vì client implementation và memory handling phụ thuộc SDK. Mục đích là phân ranh giới: env chỉ giữ **tên secret**, role cấp quyền đọc, SDK đưa giá trị vào vùng memory ngắn hạn, logic dùng token nhưng **logs/response/metrics không chứa token**.

### 13.3. Có cần fetch secret ở mọi invocation?

Không nên gọi `GetSecretValue` trên **mọi request** nếu cùng một secret thay đổi hiếm, vì tăng latency/cold-start, KMS API QPS, chi phí và khả năng lỗi lan truyền. Dùng cache có TTL hợp lý, jitter và background refresh nếu môi trường runtime hỗ trợ. Nhưng **không cache vô hạn**: khi rotation xảy ra hoặc secret bị thu hồi, container warm lâu sẽ tiếp tục dùng giá trị cũ.

Mức TTL phụ thuộc rủi ro: token đối tác được rotate hàng ngày có thể refresh theo phút, còn secret static test có thể dài hơn. Nếu dùng managed dynamic secret, tuân theo TTL và SDK chuyên dụng; không tự đoán expiry từ tên secret.

## 14. Secret rotation: thay giá trị nhưng không làm gián đoạn function

**Rotation** không phải chỉ “tạo v2 trong KMS”. Một quá trình đầy đủ gồm việc chuẩn bị credential mới ở hệ thống đích, đưa KMS stage sang version mới, cho function refresh, giám sát lỗi và **vô hiệu credential cũ** sau giai đoạn tương thích.

### 14.1. Generic secret không mặc định tự rotate định kỳ

Theo tài liệu **KMS Manage generic secrets** cập nhật 15/09/2026, generic secret có thể được cập nhật bằng `PutSecretValue` hoặc thao tác console. **KMS không tích hợp lịch periodic rotation trực tiếp cho generic secrets**; có thể xây tự động hóa bằng **Function Compute + CloudFlow** hoặc hệ thống riêng.

Trong khi đó RAM/RDS/ECS dynamic secrets có cơ chế rotation theo loại và mode được hỗ trợ. Nếu workflow cần database secret rotation, ưu tiên khả năng quản lý của KMS/DB khi đáp ứng use case thay vì viết một function có quyền DBA/admin quá rộng.

### 14.2. Quy trình generic secret rotation theo pha

Giả sử `shop/partner-api-test` dùng API token bên thứ ba. Để tránh ngắt kết nối:

1. **Kiểm kê:** secret ARN, owner, role readers, những function versions/aliases dùng secret, cache TTL, hệ thống đích và thời gian cho phép 2 token cùng hiệu lực.
2. **Tạo token mới ở đối tác:** giữ token cũ còn hoạt động nếu hỗ trợ giai đoạn overlap. Không lưu token mới vào ticket hoặc message.
3. **PutSecretValue:** lưu version v2 vào KMS; xác minh stage `ACSCurrent` trỏ đúng phiên bản theo workflow được hỗ trợ.
4. **Refresh consumers:** invalidation hoặc chờ TTL; test một function canary bằng chính role, kiểm tra partner API thành công mà không log plaintext.
5. **Quan sát:** lỗi auth 401/403 từ đối tác, KMS `GetSecretValue` errors, cache refresh failures, QPS/latency.
6. **Rollout toàn bộ:** bảo đảm warm containers đã nhận token mới trước khi cắt token cũ, hoặc dùng chiến lược dual-token verify với webhook key.
7. **Thu hồi token cũ ở đối tác** sau khi không còn consumer dùng; cập nhật runbook và audit.
8. **Rollback có kiểm soát:** nếu v2 hỏng, giữ điều kiện để tạm dùng phiên trước, nhưng phải phối hợp với trạng thái token tại đối tác; đổi stage nhãn trong KMS không tự làm token cũ sống lại nếu đã revoke.

```mermaid
flowchart TD
    A["Token v1 đang dùng"]
    B["Phát hành token v2 tại hệ thống đích"]
    C["KMS lưu secret version v2, ACSCurrent"]
    D["Canary function refresh v2"]
    E{"API và metrics ổn định?"}
    F["Mở rộng function consumers"]
    G["Revoke token v1, đóng overlap"]
    R["Sửa v2 / rollback phối hợp đích"]
    A --> B --> C --> D --> E
    E -- "Có" --> F --> G
    E -- "Không" --> R --> B
```

### 14.3. Version label không phải là credential expiry

`ACSCurrent` chỉ là stage của KMS, không tự đảm bảo token ở đối tác còn hợp lệ. `ACSPrevious` cũng không đồng nghĩa luôn có thể rollback nếu credential đã bị revoke hoặc password DB đã đổi. Ứng dụng nên phân biệt **secret version** với **thời hạn hiệu lực thực của credential**.

### 14.4. Xoay vòng trong serverless có vấn đề riêng

Function Compute có **cold starts, warm container reuse và concurrency**. Một instance được tạo trước khi rotation có thể đang giữ secret v1 trong memory trong khi instance mới nhận v2. Nếu hệ thống đích chỉ chấp nhận đúng một password, giai đoạn chuyển tiếp có thể làm một phần invocation lỗi.

Biện pháp:

- Dùng secret/DB mode hỗ trợ **dual-account/dual-token rotation** nếu có.
- Thiết kế cache TTL đủ ngắn theo security objective và refresh có retry/jitter.
- Canaries qua version/alias với audit, không chỉ deploy một bản và hy vọng mọi instance cập nhật đồng thời.
- Khi nhận auth fail do secret cũ, có thể **refresh một lần có kiểm soát**; không retry vô hạn hoặc log secret.
- Cắt credential cũ sau khi các consumer đã chuyển; theo dõi KMS và API target.

## 15. Quyền gọi function: HTTP trigger khác event trigger

Execution role trả lời **code được truy cập những gì**; trigger authorization trả lời **ai hoặc dịch vụ nào được phép làm function chạy**. Một function có RAM role đọc secret rất nhạy cảm vẫn có thể bị lạm dụng nếu HTTP trigger công khai cho phép bất kỳ ai gọi không giới hạn hoặc event trigger nhận dữ liệu đầu vào không được kiểm soát.

### 15.1. HTTP trigger

Function Compute hỗ trợ nhiều kiểu xác thực HTTP trigger tùy version/giao diện, gồm:

- **No Authentication:** mọi người có endpoint URL có thể gửi request, trừ khi có bảo vệ ở một tầng khác.
- **Signature Authentication:** caller phải ký yêu cầu theo quy tắc FC.
- **JWT Authentication:** gateway/trigger xác minh JWT theo cấu hình.
- **Bearer/Basic hoặc cơ chế khác được phiên bản hỗ trợ:** phải đối chiếu cách thiết lập tương ứng.

**Không dùng “URL khó đoán” như một lớp xác thực.** Nếu HTTP trigger cần public để phục vụ sản phẩm, hãy có authentication/authorization rõ ràng ở gateway hoặc mã, rate limiting và validation. Một user có quyền gọi function **không đương nhiên** được phép khiến function đọc bất kỳ KMS secret hoặc OSS object nào.

| Bài toán | Kiểm soát nên đặt |
|---|---|
API public tạo thumbnail | Auth khách hàng, rate limit, giới hạn file/type, role ít quyền |
Webhook nhận callback đối tác | Xác minh chữ ký webhook/token, chống replay, giữ key ở KMS |
Internal admin operation | Signature/JWT/VPC access hoặc gateway auth theo thiết kế |
Function gọi qua SDK backend | RAM policy scoped + caller identity |
Test function console | Chỉ principal có quyền test/invoke, không dùng account owner hàng ngày |

**Lưu ý:** bật “Disable Internet URL” của HTTP trigger có thể chặn public function URL mặc định, nhưng **không đồng nghĩa mọi custom domain và đường truy cập khác đều bị vô hiệu**; xem tài liệu FC/Ingress/gateway thực tế. Bảo vệ nhiều lớp là cần thiết cho tác vụ có khả năng đọc secret.

### 15.2. OSS event trigger có role riêng

Theo tài liệu FC cập nhật **18/09/2026**, trigger OSS có một **RAM role ở cấp trigger** cho việc OSS gửi sự kiện tới FC; ví dụ policy hệ thống `AliyunOSSEventNotificationRolePolicy` cấp quyền event source invoke function theo cách tích hợp.

```mermaid
flowchart LR
    OSS["OSS incoming/*"]
    EVENT["OSS ObjectCreated event"]
    TR["Trigger-level RAM role"]
    FC["Function Compute"]
    ROLE["Execution role của function"]
    KMS["KMS / OSS API"]
    OSS --> EVENT --> TR -->|"Invoke"| FC
    FC --> ROLE -->|"STS permission"| KMS
```

Hai role phục vụ **hai hành động khác nhau**. Nếu event source bị từ chối invoke, thêm `oss:GetObject` vào execution role sẽ **không** chữa lỗi trigger invoke permission. Nếu code sau khi invoked không đọc được ảnh, gắn trigger role rộng hơn cũng **không** cấp đúng quyền cho code.

### 15.3. Tránh event-loop tự kích hoạt vô hạn

Nếu function nghe `ObjectCreated` ở prefix `incoming/` rồi ghi thumbnail vào **cùng bucket/prefix không được lọc**, output có thể kích hoạt chính function lặp lại, phát sinh chi phí và tăng độ trễ.

Thiết kế:

```text
OSS bucket: shop-media-test
  incoming/<id>.jpg     -> trigger: oss:ObjectCreated (input)
  thumbnails/<id>.webp  -> KHÔNG match trigger input
```

Chọn prefix/suffix và loại sự kiện cụ thể. Tài liệu FC nhấn mạnh **prefix không bắt đầu bằng dấu `/`**; prefix `/incoming` có thể khiến trigger không bao giờ match. Kiểm tra sự kiện từ upload multipart/post/put và cách trùng lặp để xử lý **idempotency**.

### 15.4. Event body cũng là dữ liệu không đáng tin

Một event từ dịch vụ cloud vẫn chứa tên file, metadata hoặc content do người dùng upload. Ứng dụng phải kiểm tra:

- Bucket/key thuộc allowlist; event region và account đúng nguồn.
- Object size/MIME/content signature, giới hạn tài nguyên xử lý ảnh.
- Tránh truyền object key thẳng vào shell command hoặc path local.
- Nếu đọc URL do object metadata cung cấp, chặn SSRF/private endpoints.
- Có idempotency key theo event/version/object để không tạo side effect trùng khi retry.

## 16. Least privilege trong cấu hình và vòng đời deploy

Một lỗi bảo mật phổ biến là test thành công bằng quyền rộng rồi để nguyên policy production. Cần biến quyền thành **contract reviewable** như API và schema dữ liệu.

### 16.1. Ma trận identity theo môi trường

| Environment | Function role | Quyền OSS | KMS secret | Deployer |
|---|---|---|---|---|
Dev | `fc-image-worker-dev` | Bucket/prefix dev | `shop/partner-api-dev` | CI dev được phê duyệt |
Test | `fc-image-worker-test` | Bucket/prefix test | `shop/partner-api-test` | CI test được phê duyệt |
Prod | `fc-image-worker-prod` | Bucket/prefix prod | `shop/partner-api-prod` | Release role có review, scope chặt |
Rotation | `fc-rotate-partner-secret-prod` | Có thể không cần OSS | Quyền ghi đúng secret + quyền hệ thống đích | Security automation riêng |

Role production không nên được attach vào function dev chỉ để test nhanh. Secret prod không nên nằm trong file `.env` ở máy developer. Để bảo vệ chống **privilege escalation**, quyền `ram:PassRole` của deployer cần bị giới hạn vào **những role đã được review**.

### 16.2. Quy trình thay đổi policy

1. Bắt đầu với action/resource **cụ thể nhất** theo API ứng dụng thực dùng.
2. Gắn role vào function **canary/test**.
3. Thử các thao tác được phép: OSS GetObject/PutObject đúng prefix, KMS GetSecretValue đúng secret.
4. Thử **negative cases**: đọc object ngoài prefix, xóa object, đọc secret khác, sửa policy, xóa secret.
5. Kiểm tra logs và audit có AccessDenied đúng chỗ; phân biệt việc bị deny với lỗi runtime/network.
6. Apply qua IaC/version control, tránh chỉnh tay không audit trong production.
7. Theo dõi drift và review quyền khi tính năng thay đổi; bỏ quyền cũ không còn dùng.

**Không dùng `AliyunOSSFullAccess` hoặc `AliyunKMSFullAccess` làm lựa chọn production mặc định** chỉ vì tài liệu quickstart dùng policy rộng để demo. Mẫu học tập có thể bắt đầu bằng quyền rộng để dễ chạy nhưng phải chuyển sang custom policy trước bàn giao.

## 17. CI/CD, IaC và các đường làm rò secret ngoài runtime

Ngay cả khi runtime dùng KMS, pipeline vẫn có thể rò secret qua:

- File `application.yml`, `.env` hoặc `s.yaml` có plaintext được commit.
- Terraform/ROS state hoặc plan lưu secret value dưới dạng text; không phải mọi trường đều được che.
- Log CI có `echo $TOKEN`, shell tracing, exception stack trace chứa HTTP authorization header.
- Container image layer hoặc cached build output chứa bí mật đã được dùng lúc build.
- Artifact zip/JAR chứa file config production.
- Truyền secret qua query string, request ID, public response hoặc monitoring labels.
- Principal có quyền cập nhật source code function có thể bổ sung dòng log/HTTP exfiltration rồi deploy.

### 17.1. Pattern triển khai nên dùng

```text
Git repository:
  code/...
  function-config.json:
    OUTPUT_BUCKET = "shop-media-prod"
    KMS_SECRET_NAME = "shop/partner-api-prod"
    OSS_ENDPOINT = "<approved-OSS-endpoint>"

CI/CD:
  Authenticate bằng federated identity / short-lived role
  Build package không chứa secret
  Deploy function version + execution role ARN
  Không cần tải plaintext secret xuống CI

Function runtime:
  Lấy temporary STS credentials của FC
  GetSecretValue từ KMS theo role policy
  Dùng secret trong memory, không log
```

### 17.2. Vì sao secret reference chưa đủ?

Nếu code có `KMS_SECRET_NAME` nhưng role vẫn có `kms:GetSecretValue` trên `*`, lỗ hổng code có thể đổi tên secret và đọc giá trị khác. **Reference trong config** là input, còn **RAM policy ở ARN cụ thể** mới là giới hạn quyền cloud. Cả hai phải khớp.

### 17.3. Quản lý access khi rollback function version

Rollback alias sang code v1 không mặc định rollback secret value từ v2 về v1. Code mới/cũ có thể cùng đọc `ACSCurrent`. Nếu format secret đã thay (ví dụ JSON field names), cần hỗ trợ backward compatibility hoặc pin version có kiểm soát. Không giả định publish version function là snapshot của toàn bộ secret store tại thời điểm deploy.

## 18. Threat model: điều gì xảy ra khi function code bị khai thác?

FC giảm trách nhiệm quản trị host, nhưng code vẫn có thể gặp command injection, deserialization bug, dependency supply-chain attack, SSRF, insecure webhook hoặc dữ liệu ảnh đặc biệt gây lỗi parser.

```mermaid
flowchart TB
    ATT["Caller/event input độc hại"]
    CODE["Function code có lỗ hổng"]
    STS["Temporary STS của execution role"]
    KMS["KMS secret được quyền đọc"]
    OSS["OSS resource được quyền truy cập"]
    LOG["SLS logs, traces"]
    ATT --> CODE
    CODE -->|"Nếu code bị chiếm"| STS
    STS -->|"KMS GetSecretValue"| KMS
    STS -->|"OSS Get/PutObject"| OSS
    CODE -->|"Nếu logging thiếu kiểm soát"| LOG
```

**Đường phòng vệ tương ứng:**

| Rủi ro | Phòng vệ |
|---|---|
HTTP trigger anonymous, có thể bị abuse | Auth, rate limit, WAF/gateway, business authorization |
Event recursion hoặc retry storm | Prefix/suffix filter, idempotency, concurrency/quota |
Code RCE/SSRF | Input validation, dependency scanning, egress restriction, role ít quyền |
STS credentials bị lộ | Không log headers/env/context; role scoped; audit và revoke/giảm quyền theo quy trình |
Secret value bị đưa vào response | Response sanitization, code review, integration tests |
KMS secret policy quá rộng | Secret/key ARN cụ thể, deny/permissions boundary nếu phù hợp, review |
Supply-chain attack | Image pin digest, dependency audit, SBOM, signing |
Deployer dùng quyền admin | Scoped deploy role, MFA/federation, `PassRole` restrictions |
VPC có egress quá rộng | Route/SG/NAT hạn chế, HTTPS TLS validation, private endpoints |
Đối tác bị lộ token | Rotate token ở đối tác và KMS, monitor unexpected API usage |

**Least privilege không ngăn code độc hại đọc một secret mà function thật sự cần.** Nó giới hạn **blast radius**, nhưng secret cần thiết vẫn phải được coi là dữ liệu bí mật mà runtime có thể tiếp cận. Đừng đặt nhiều secrets độc lập vào một JSON bí mật duy nhất nếu chúng có owner/chính sách/vòng đời khác nhau.

### 18.1. Tách function theo chức năng

Thay vì một function chung có `oss:*`, `kms:*`, DB admin và quyền gọi mọi API, tách:

- `image-preview-worker`: chỉ đọc object gốc, ghi thumbnail.
- `invoice-sender`: chỉ đọc hóa đơn được phép và secret SMTP/API gửi mail.
- `audit-exporter`: chỉ ghi log/audit đến bucket riêng.
- `secret-rotator`: chỉ có quyền quản trị đúng loại secret, chạy lịch bảo mật và không public HTTP.

Tách chức năng tăng số lượng resource nhưng giúp kiểm soát role, logs, concurrency, quota và quy trình release. Nếu nhiều functions cùng cần một secret, vẫn phải review từng principal reader và phân biệt environment.

## 19. Hiệu năng, cold start và chi phí của secret retrieval

Trong serverless, mỗi instance mới có thể chạy **initializer/cold start**, còn một instance đang warm được tái sử dụng cho nhiều invocation theo kiểu runtime. Nếu mỗi cold start đều gọi KMS và mỗi request lại gọi KMS lần nữa, tổng số request/latency có thể tăng rất mạnh trong traffic burst.

### 19.1. Mô hình chi phí và độ trễ

```text
Latency của invocation cần secret:
  T_total ≈ T_runtime_init
          + T_get_secret (nếu cache miss)
          + T_business
          + T_network/dependency

Chi phí vận hành (khái niệm):
  Function Compute requests + vCPU/memory/duration
  + KMS instance/secret/API usage theo biểu phí
  + OSS/API calls + traffic + logging/monitoring
  + NAT/VPC resources và services khác nếu dùng
```

Không phải mọi API GetSecretValue đều có đơn giá giống nhau hoặc được tính riêng trong mọi gói KMS. Cần xem **pricing theo region/instance type** và API usage limit hiện hành. Cũng không nên cố chọn TTL quá dài chỉ để tiết kiệm phí nếu security rotation SLO yêu cầu cập nhật nhanh.

### 19.2. Caching và refresh hợp lý

| Pattern | Ưu điểm | Rủi ro |
|---|---|---|
Fetch mỗi invocation | Đọc `ACSCurrent` mới, dễ hiểu | Tăng latency/QPS, phụ thuộc KMS ở mỗi request |
Fetch lúc cold start | Giảm overhead khi warm | Warm instance có thể dùng secret cũ quá lâu |
Cache TTL và refresh trên hết hạn | Cân bằng cập nhật và QPS | Thêm state/concurrency, cần retry/backoff |
Secrets Manager Client SDK V2 | Caching/refresh/retry có sẵn theo hỗ trợ | Vẫn cần cấu hình credentials, CA/gateway và lifecycle |
Push config/force redeploy khi rotate | Có thể buộc tạo instance mới | Không phải phương án duy nhất, gây cold starts và downtime risk |

**Jitter** giúp các warm instances không cùng refresh đồng loạt khi hết một TTL cố định. Có thể dùng stale secret **trong thời gian ngắn được kiểm soát** nếu chính sách bảo mật cho phép và secret cũ còn hiệu lực; không dùng stale vô hạn sau khi biết bị compromise.

### 19.3. Cold start khi bật VPC

FC documentation cảnh báo **bật VPC access có thể tăng cold start latency**. Trước khi kết luận function chậm do KMS, đo riêng:

- Init/runtime/container image load.
- VPC networking và DNS/gateway connection.
- STS provider initialization.
- KMS GetSecretValue latency/cache hit rate.
- DB/partner API connection setup.

Nếu app Java cold start dài, cân nhắc initialization optimization, dependencies, package size, provisioned instances theo tính năng FC hỗ trợ và mức chi phí, thay vì lưu secret vào code để bỏ một lần API KMS.

## 20. Giám sát và kiểm toán quyền/secret

| Tín hiệu | Nguồn | Ý nghĩa |
|---|---|---|
Function invocation count/error/duration | FC Monitoring / CloudMonitor | Lỗi deploy, timeout, chi phí và retry |
Function request ID | FC context/log | Correlate từng invocation mà không cần log secret |
AccessDenied của OSS | App SDK, OSS/API logs, ActionTrail trong phạm vi hỗ trợ | Role thiếu quyền hoặc policy bucket chặn |
GetSecretValue success/fail và latency | KMS audit/monitoring, app metrics **không chứa giá trị** | Lỗi role, network, quota, key disabled |
Secret rotation events | KMS metadata/audit | Version/stage thay đổi, chính sách refresh |
Function role changes | FC config change + RAM/ActionTrail | Phát hiện role bị mở rộng hoặc thay không hợp lệ |
Secret/key policy changes | RAM/KMS audit | Phát hiện việc cấp thêm reader hoặc key admin |
HTTP trigger invocations denied | FC/gateway/HTTP logs | Thử gọi anonymous/untrusted |
Unexpected outbound traffic | VPC flow/security logs theo cấu hình | Khả năng exfiltration |
SLS log ingestion | Simple Log Service | Tránh debug logs lộ secret và chi phí tăng |
Secret cache hit/miss/refresh errors | App metrics | Theo dõi freshness và load KMS |
Budget by function and KMS | Billing/Cost Management | Đột biến invocation, retrieval hoặc logging |

### 20.1. Chỉ log những gì cần cho điều tra

Ví dụ log an toàn:

```json
{
  "event": "secret_fetch",
  "request_id": "example-request-id",
  "function": "image-worker",
  "secret_alias": "partner-api-test",
  "result": "success",
  "duration_ms": 28
}
```

Không log `SecretData`, `SecurityToken`, `AccessKeySecret`, nguyên Authorization header, KMS response nguyên JSON hoặc stack trace kèm request body nhạy cảm. Ngay cả secret name có thể tiết lộ cấu trúc sản phẩm, nên log **alias ít nhạy cảm** nếu quy định yêu cầu.

### 20.2. Alert phù hợp

- Tăng `AccessDenied` khi đọc KMS secret sau deploy.
- `GetSecretValue` timeout/5xx kéo dài và cache refresh sắp hết hạn.
- Secret `ACSCurrent` đổi nhưng tỷ lệ lỗi auth tới hệ thống đích tăng.
- Function execution role bị thay hoặc xuất hiện action `kms:*`, `oss:*` trên `*`.
- HTTP trigger anonymous nhận burst bất thường; function concurrency/charges tăng ngoài baseline.
- Log SLS phát hiện pattern giống access key/token (DLP, secret scanning) và cần xử lý sự cố.
- KMS key bị disabled/scheduled deletion hoặc policy bí mật bị thay ngoài change window.

Đừng chỉ cảnh báo “function lỗi”; cần gắn **layer**: RAM permission, secret/key, network, external target, runtime và event trigger để xử lý đúng nguyên nhân.

## 21. Chẩn đoán lỗi theo từng lớp quyền

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
|---|---|---|
Function test được trong console nhưng OSS `AccessDenied` | Execution role thiếu `oss:GetObject`/`PutObject` hoặc bucket policy chặn | Xác minh Function Role **thực sự gắn**, action/resource prefix, bucket ACL/policy |
`GetSecretValue` trả `AccessDenied` | Role thiếu `kms:GetSecretValue`, resource ARN sai, key/secret policy từ chối | Kiểm RAM role, secret ARN và KMS authorization |
Có `GetSecretValue` nhưng thiếu `kms:Decrypt` | Secret sử dụng customer-managed key và principal chưa được cấp decrypt | Kiểm KMS key ID và quyền `kms:Decrypt` đúng key |
Function không thể truy cập RDS private endpoint | Chưa bật VPC access, vSwitch/SG/route/DNS sai | Kiểm FC network, VPC, security group, route và IP |
KMS timeout, OSS vẫn truy cập được | KMS endpoint/gateway/CA/DNS không đến được | Phân biệt shared/dedicated gateway, TLS, VPC |
KMS trả `ResourceNotFound` hoặc secret unavailable | Secret name/region sai, secret bị xóa/disabled, key không dùng được | Check region, trạng thái secret/key, version/stage |
Secret mới đã rotate nhưng function vẫn gọi token cũ | Cache TTL quá dài hoặc warm instances chưa refresh | Xem `ACSCurrent`, cache age, refresh/invalidations |
Function gọi API đối tác nhận 401 sau rotation | Secret đã đổi nhưng đối tác chưa kích hoạt hoặc đã revoke cũ sớm | Kiểm workflow hai bên; không rollback chỉ một bên |
OSS event không kích hoạt function | Trigger role thiếu invoke, event type/prefix không match | Trigger config, OSS source, role, filters, logs |
OSS event tự kích hoạt lặp vô hạn | Output match cùng trigger input | Tách prefix/suffix, idempotency và concurrency limit |
HTTP endpoint bị gọi anonymous ngoài dự kiến | HTTP trigger để No Authentication | Bật auth/gateway protection, audit và giới hạn rate |
Runtime không đọc được STS credentials | Chưa attach Function Role, khác runtime context/header/env | Kiểm FC configuration và cách credential injected theo version |
Custom Runtime có AccessKey ID/Secret nhưng không có token | Đọc sai headers/runtime variant | Kiểm `ALIBABA_CLOUD_SECURITY_TOKEN` hoặc Context theo docs |
STS hết hạn khi container warm lâu | Cache credential tạm thời không refresh theo runtime | Provider refresh/re-initialize phù hợp; không cache vô hạn |
Function chỉ lỗi khi scale burst | KMS QPS, init/network latency, concurrency, FC quota | Metrics và retry/backoff/jitter |
Code chạy được ở dev, lỗi ở prod | Khác role/secret ARN/key policy/region/endpoint | So sánh cấu hình theo environment **không xuất secret** |
Log chứa token | Dump `context.credentials`, env hoặc exception nguyên request | Tắt logging nhạy cảm, rotate secrets/role incident |

### 21.1. Cây quyết định điều tra

```mermaid
flowchart TD
    A["Function báo lỗi khi dùng secret"]
    B{"FC invocation có thành công để vào handler?"}
    C["Xem trigger auth/role, timeout và function logs"]
    D{"Handler nhận temporary execution credentials?"}
    E["Kiểm Function Role, runtime context/env/headers"]
    F{"KMS endpoint HTTPS đến được?"}
    G["Kiểm VPC, SG, NAT, DNS, CA/gateway"]
    H{"KMS GetSecretValue được phép?"}
    I["Kiểm RAM policy, secret/key policy, region"]
    J{"Giá trị mới được target service chấp nhận?"}
    K["Kiểm ACSCurrent, cache, rotation workflow"]
    L["Kiểm logic nghiệp vụ/OSS/API target"]
    A --> B
    B -- "Không" --> C
    B -- "Có" --> D
    D -- "Không" --> E
    D -- "Có" --> F
    F -- "Không" --> G
    F -- "Có" --> H
    H -- "Không" --> I
    H -- "Có" --> J
    J -- "Không" --> K
    J -- "Có" --> L
```

Một lỗi **không đủ quyền KMS** không được giải quyết bằng cách đổi VPC nếu request đã kết nối tới KMS và bị AccessDenied. Ngược lại, nếu DNS không phân giải được dedicated gateway, gắn thêm `kms:*` sẽ làm rủi ro tăng mà không giúp kết nối.

### 21.2. Ưu tiên thông tin lỗi thay vì in secret

Nên ghi request ID, dịch vụ gọi, operation name, loại lỗi, mã HTTP và thời gian, ví dụ:

```json
{
  "function": "image-worker",
  "request_id": "example-request-id",
  "dependency": "KMS",
  "operation": "GetSecretValue",
  "result": "AccessDenied",
  "secret_alias": "partner-api-test",
  "retryable": false
}
```

Tránh dùng mẫu `logger.error("kms failed", fullRequest, fullResponse)` nếu fullRequest/fullResponse có thể chứa token, SecretData hoặc header. Không cấp thêm quyền chỉ để log toàn bộ KMS request/response.

## 22. Ứng cứu khi execution credentials hoặc secret bị lộ

Một tình huống: sau triển khai, phát hiện function ghi toàn bộ `os.environ` vào SLS và các log có chứa temporary STS credentials; một số request logs còn có token đối tác đã fetch từ KMS.

### 22.1. Phân biệt loại lộ lọt

| Giá trị bị lộ | Hậu quả chính | Biện pháp ứng cứu |
|---|---|---|
STS của execution role | Có thể gọi API trong scope role tới khi hết hạn hoặc theo cơ chế policy/thu hồi | Giảm quyền role, kiểm audit và phiên hiệu lực |
RAM user AccessKey dài hạn (nếu còn) | Quyền cloud có thể bị lạm dụng lâu dài | Vô hiệu/rotate key theo runbook, chuyển sang role |
Secret API token đối tác | Có thể gọi API đối tác bên ngoài KMS | Thu hồi/rotate token tại đối tác, lưu version mới KMS |
Password database | Truy cập DB trong phạm vi network và grants | Rotate user/password/dual-user và kiểm truy cập DB |
KMS key material / key privilege | Ảnh hưởng nhiều dữ liệu nếu bị sử dụng sai | Cô lập key/permission, điều tra KMS, quy trình bảo toàn dữ liệu |
Secret name/ARN không có plaintext | Tiết lộ topology/metadata | Đánh giá mức nhạy cảm, giảm metadata lộ |

**Không giả định tắt FC hoặc xóa KMS secret sẽ vô hiệu hóa ngay mọi credential từng được trả về.** Token đối tác còn hoạt động cho tới khi đối tác revoke; STS có vòng đời riêng; bản sao trong logs hoặc backup tồn tại cho tới khi được xử lý theo quy định retention.

### 22.2. Runbook theo thứ tự ưu tiên

1. **Ngăn nguồn rò:** rollback hoặc tắt log nhạy cảm, tạm khóa HTTP trigger có khả năng abuse, không tạo thêm log chứa secret.
2. **Khoanh vùng:** xác định function/alias/version, role ARN, request IDs, time window, secret nào và destination logs nào bị ảnh hưởng.
3. **Giảm quyền:** siết execution role, không cho đọc secret không cần, tắt đường HTTP/egress không được phê duyệt.
4. **Rotate/revoke:** thay token/password ở hệ thống đích; cập nhật `ACSCurrent`, cache và function consumers theo cơ chế phối hợp.
5. **Kiểm toán:** tra ActionTrail/FC/KMS/OSS logs và API usage để tìm thao tác bất thường trong và sau thời điểm lộ.
6. **Xử lý bản sao:** rà soát SLS, traces, CI logs, build artifacts và backup theo retention/compliance; không tự xóa chứng cứ cần thiết cho điều tra.
7. **Khôi phục và test:** chạy negative permission tests, kiểm request không chứa secret, kiểm quyền OSS/KMS và rotation canary.
8. **Hậu kiểm:** bổ sung secret scanning, policy review, code review logging, tabletop exercise và dashboard phát hiện lộ.

Nếu nguồn rò là **STS tạm thời**, thay root account AccessKey không mặc định xử lý hết đường lạm dụng; tập trung vào role/session validity/policy và hoạt động API đã xảy ra. Nếu nguồn rò là **secret API đối tác**, giảm `kms:GetSecretValue` giúp chặn đọc mới nhưng **không thu hồi** giá trị đã sao chép.

## 23. Bài thực hành: function đọc đúng OSS prefix và một KMS secret

### 23.1. Bối cảnh

Một FC event function trong **account test**, tên `image-worker-lab`, xử lý ảnh do người dùng giả lập upload vào OSS. Function có role `fc-image-worker-test`, được phép:

- Đọc `shop-media-test/incoming/*`.
- Ghi `shop-media-test/thumbnails/*`.
- Đọc KMS secret `shop/partner-api-test` (có thể chỉ là giá trị mẫu phi nhạy cảm).
- **Không** được đọc `shop/partner-api-prod`, xóa OSS object hoặc thay chính sách IAM.

**Không dùng secret thật của production**, không tạo tài nguyên trong account chung nếu chưa có quyền quản trị lab, và không thử exfiltration ra endpoint ngoài tổ chức. Mục tiêu là học IAM/Secrets Manager, không phải tấn công các dịch vụ cloud.

### 23.2. Chuẩn bị

| Tài nguyên | Cấu hình lab đề xuất | Điểm bảo mật |
|---|---|---|
OSS bucket | `shop-media-test` trong region test | Private ACL, prefix input/output tách biệt |
KMS instance/secret | `shop/partner-api-test` và key được phê duyệt | Secret value giả, policies scoped |
FC function | `image-worker-lab`, Python hoặc Java | Function role riêng, timeout/memory hợp lý |
RAM execution role | `fc-image-worker-test` | Trust FC và policy từng action/resource |
OSS event trigger | ObjectCreated theo `incoming/` | Trigger role riêng, tránh recursion |
Environment variables | `OUTPUT_BUCKET`, `OSS_ENDPOINT`, `KMS_SECRET_NAME` | Không chứa plaintext token |
Logging | SLS project/logstore test | Logs redacted, retention ngắn theo policy |
Giới hạn chi phí | Invocation/burst/concurrency/budget alerts | Ngăn runaway loop |

### 23.3. Các bước

1. **Tạo resources test:** bucket private và một object ảnh mẫu, KMS secret test, function FC với handler đơn giản ghi trạng thái.
2. **Tạo execution role:** RAM Console → Roles → Create Role → Cloud Service → Function Compute/FC; xác nhận trust principal `fc.aliyuncs.com`.
3. **Grant policy nhỏ nhất:** OSS read input/write output; `kms:GetSecretValue` cho ARN secret test và `kms:Decrypt` cho key nếu đang dùng CMK.
4. **Gắn Function Role:** vào function Configuration → Permissions → Function Role; deploy config rồi test. Xác nhận mã không có RAM AccessKey hardcoded.
5. **Environment variables:** đặt bucket, region endpoint, tên secret test. Không đưa secret value vào `.env`, JSON config hay source.
6. **Test OSS positive:** gọi function với document ID hợp lệ; quan sát object xuất hiện ở `thumbnails/`, không in STS credentials.
7. **Test OSS negative:** thử API xóa object hoặc ghi prefix không được phép trong lab. **Kỳ vọng AccessDenied**; không tăng quyền để làm bài test “xanh”.
8. **Test KMS positive:** gọi `GetSecretValue` qua SDK bằng role function test; chỉ trả `success/failure` và version metadata không nhạy cảm.
9. **Test KMS negative:** thử secret khác hoặc action `PutSecretValue` từ execution role, xác nhận bị deny.
10. **Tạo event trigger:** cấp trigger-level role đúng, lọc chỉ `incoming/`, xác minh ghi `thumbnails/` không kích hoạt lại function.
11. **Test secret rotation:** tạo version v2 giả ở KMS, chuyển `ACSCurrent` theo quy trình; đo cache refresh, xác nhận function sử dụng giá trị mới mà không in token.
12. **Test network:** nếu dùng KMS dedicated gateway hoặc private RDS, cấu hình VPC/route/SG cần thiết; kiểm tra timeout vs AccessDenied riêng.
13. **Test observability:** có request IDs, function success, KMS/OSS operation result, không có STS/secret trong logs.
14. **Cleanup:** xóa đúng test function/trigger/object/secret/role sau khi kiểm retention, KMS key usage và billing; không xóa key chung hoặc bằng chứng cần giữ.

### 23.4. Positive/negative test matrix

| Test | Đầu vào / thao tác | Kỳ vọng |
|---|---|---|
Function context STS | Đọc credentials từ runtime/provider | Có thể ký OSS API, **không log giá trị** |
OSS đọc input | `GetObject` ở `incoming/a.jpg` | Thành công |
OSS ghi output | `PutObject` ở `thumbnails/a.webp` | Thành công |
OSS ghi ngoài prefix | `PutObject` ở `private/a.webp` | **AccessDenied** |
OSS xóa | `DeleteObject` trên bất kỳ key test | **AccessDenied** |
KMS đúng secret | `GetSecretValue(shop/partner-api-test)` | Thành công trong phạm vi policy |
KMS secret khác | `GetSecretValue(shop/partner-api-prod)` | **AccessDenied** |
KMS sửa version | `PutSecretValue` bằng role chỉ đọc | **AccessDenied** |
Rotation v2 | `ACSCurrent` chuyển version mới | Function refresh sau TTL/flow phù hợp |
Event source | Upload `incoming/a.jpg` | Trigger chạy một lần theo event test, không loop |
Output event | Upload `thumbnails/a.webp` | Không match input trigger |
HTTP caller không hợp lệ | HTTP trigger bảo vệ theo policy | 401/403 hoặc từ chối trước xử lý |
KMS gateway bị chặn trong test có kiểm soát | Không có network path | Timeout/connection failure, không nhầm IAM |

**Không có số lượng invocation chính xác tuyệt đối do event delivery/retry semantics:** nên thiết kế idempotency. Test phải ghi evidence theo request ID, object key, thời gian và class lỗi, không chỉ nhãn “PASS”.

### 23.5. Bảng tiêu chí nộp bài

- [ ] Sơ đồ phân biệt deployer, service-linked role, execution role và trigger role.
- [ ] Trust policy Function Compute và permission policy scoped cho OSS/KMS.
- [ ] Không có RAM user AccessKey dài hạn trong code, config, image hay CI log.
- [ ] Runtime lấy STS từ context/provider, có `SecurityToken` trong signing path.
- [ ] Biến môi trường chỉ lưu các tên/tham chiếu và cấu hình không nhạy cảm.
- [ ] KMS secret test có version/stage, positive/negative tests và rotation.
- [ ] Không dùng trigger filter gây loop; xác minh idempotency và chi phí.
- [ ] Có bằng chứng network connectivity hoặc phân loại lỗi gateway.
- [ ] Logging/metrics không ghi plaintext secret hoặc AccessKeySecret.
- [ ] Có runbook thu hồi token/giảm quyền, cùng ngân sách và cleanup lab.

## 24. Những sai lầm cần tránh

| Nhận định sai | Điều đúng |
|---|---|
“Serverless không có máy nên không cần IAM.” | Mã function vẫn gọi API cloud và có thể làm lộ dữ liệu nếu role quá rộng. |
“Quyền deploy FC là quyền runtime của function.” | Deployer principal và execution role là hai identity khác nhau. |
“Service-linked role FC thay thế mọi Function Role.” | Hạ tầng service role và permission cho code nghiệp vụ khác nhiệm vụ. |
“Trigger role cấp luôn quyền đọc OSS cho code.” | Trigger role chủ yếu cho event source invoke; code dùng execution role. |
“RAM role gắn FC mặc định có tất cả quyền.” | Quyền phụ thuộc permission policy, secret/key policy và resource conditions. |
“Function phải cất permanent AccessKey trong env để gọi OSS.” | FC cung cấp STS tạm thời qua Function Role và runtime/context. |
“STS SecurityToken có thể bỏ qua.” | STS signing thường cần đủ AK ID, AK Secret và SecurityToken. |
“Đã dùng role thì có thể log token vì nó tạm thời.” | Token tạm thời vẫn có giá trị cho tới khi hết hạn/thu hồi. |
“FC env vars không mã hóa nên bắt buộc tự mã hóa mọi giá trị.” | FC mã hóa lúc lưu, **nhưng** giá trị giải mã trong runtime và không có secret lifecycle như KMS. |
“AES-256 env vars nghĩa là mọi người có quyền config đều không thể làm lộ.” | Encryption at rest không phải access control hoặc rotation. |
“KMS secret name có thể là password vì secret name cũng được mã hóa.” | Secret metadata có thể không được mã hóa; không chứa bí mật/PII trong name/tags. |
“`kms:GetSecretValue` trên `*` chỉ là quyền đọc không nguy hiểm.” | Cho phép lấy giá trị nhiều secrets; blast radius rất lớn. |
“`kms:Decrypt` luôn phải cấp cho mọi secret.” | Chỉ khi cấu hình key/CMK và API cụ thể yêu cầu, không cấp bừa. |
“Đổi `ACSCurrent` là password tại đối tác tự đổi.” | KMS stage không điều khiển hệ thống đích nếu không có workflow rotation. |
“Generic secret mặc định tự rotate theo lịch.” | Cần function/CloudFlow hoặc automation riêng nếu muốn periodic rotation. |
“Secret cache không cần TTL vì function luôn cold start.” | Function instances có thể warm và tái sử dụng; giá trị cũ có thể sống lâu. |
“VPC access Yes nghĩa là mọi endpoint KMS/RDS chắc chắn truy cập được.” | Còn route, SG, DNS, gateway, CA, public egress và IAM. |
“HTTP trigger public URL khó đoán là đủ an toàn.” | Cần auth, rate limit và business authorization. |
“Output của OSS trigger cùng prefix không sao.” | Dễ tạo vòng lặp sự kiện, chi phí và xử lý lặp. |
“Sửa lỗi KMS timeout bằng `kms:*`.” | Timeout network khác AccessDenied IAM. |
“Rollback function version sẽ rollback secret version.” | Code/version và KMS secret stages là hai lifecycle độc lập. |
“Xóa KMS secret sẽ thu hồi token đã trả cho đối tác.” | Credential ở hệ thống đích cần revoke riêng. |
“Mọi code sửa Function Role đều không tạo escalation.” | `PassRole` và quyền deploy code phải được giới hạn, audit. |

## 25. Câu hỏi ôn tập

1. Vì sao Function Compute vẫn cần identity và permission dù không quản trị worker ECS?
2. Hãy phân biệt service-linked role, function execution role, trigger-level role và principal triển khai.
3. Trust policy `fc.aliyuncs.com` cho phép ai assume role? Nó có tự cấp `oss:GetObject` hay không?
4. STS credentials được FC truyền vào runtime gồm những trường nào? Vì sao không nên hardcode RAM user AccessKey?
5. Một function chỉ tạo thumbnail: action/resource OSS tối thiểu là gì, và vì sao không nên dùng `AliyunOSSFullAccess`?
6. Trong RAM policy, `Effect`, `Action`, `Resource` và `Condition` phục vụ mục đích gì?
7. Vì sao role có `kms:GetSecretValue` cho một secret và `kms:Decrypt` cho đúng key an toàn hơn `kms:*` trên `*`?
8. KMS encryption key, secret value và stage `ACSCurrent` có quan hệ ra sao?
9. FC environment variables được bảo vệ lúc lưu như thế nào, và tại sao vẫn không thay thế Secrets Manager?
10. Một secret name có nên chứa số thẻ ngân hàng hoặc password không? Vì sao?
11. Generic secret và dynamic RDS/RAM/ECS secrets khác nhau về rotation như thế nào?
12. Nếu secret v2 đã thành `ACSCurrent` nhưng warm function vẫn dùng v1, bạn cần kiểm tra những yếu tố nào?
13. Tại sao thu hồi token ở KMS không tự động thu hồi token tại SaaS partner?
14. Phân biệt chức năng của HTTP trigger authentication và quyền của execution role.
15. OSS event trigger role giải quyết bài toán nào; execution role giải quyết bài toán nào?
16. Vì sao filter `incoming/` và `thumbnails/` cần tách khi cùng dùng một bucket?
17. Vì sao function VPC access Yes vẫn có thể không tới được KMS dedicated gateway?
18. Một GetSecretValue lỗi AccessDenied khác DNS timeout ở KMS gateway ra sao?
19. Secret cache giúp giảm latency và KMS QPS như thế nào? Hậu quả khi TTL quá dài?
20. Những đường nào có thể làm lộ secret ngoài runtime dù code đã dùng KMS?
21. Vì sao người có quyền deploy code và `ram:PassRole` rộng có thể nâng quyền gián tiếp?
22. Khi một HTTP trigger công khai bị abuse và function có quyền đọc token đối tác, các lớp kiểm soát nào cần có?
23. Tại sao nên tách function xử lý ảnh và function rotate secret thành hai execution roles?
24. Khi nghi lộ cả STS và password RDS, quy trình điều tra, giảm quyền và rotate cần khác nhau như thế nào?
25. Hãy thiết kế một bộ positive/negative tests để chứng minh role image-worker chỉ đọc prefix input, ghi prefix output và đọc đúng secret test.

## 26. Tài liệu tham khảo chính thức

Những nguồn chính của bài được đối chiếu từ tài liệu Alibaba Cloud **năm 2026**:

### Function Compute, RAM và truy cập mạng

- [FC — Use a function role to access other cloud services](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services)
- [FC — Identity management](https://www.alibabacloud.com/help/en/functioncompute/identity-management)
- [FC — Configure environment variables](https://www.alibabacloud.com/help/en/functioncompute/environment-variables)
- [FC — Context for Java runtimes](https://www.alibabacloud.com/help/en/functioncompute/context-3-1)
- [FC — Context and log format for custom runtimes](https://www.alibabacloud.com/help/en/functioncompute/context-and-log-format-1)
- [FC — Configure network and VPC access](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings)
- [FC — Configure HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests)
- [FC — Grant permissions for an event source to invoke functions](https://www.alibabacloud.com/help/en/functioncompute/grant-an-event-source-permissions-to-access-function-compute-1)
- [FC — Shared responsibilities for security and operations](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1)
- [RAM — Function Compute permissions model](https://www.alibabacloud.com/help/en/ram/api-function-compute)

### KMS Secrets Manager, policies và rotation

- [KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview)
- [KMS — Manage and use generic secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-generic-secrets)
- [KMS — Custom RAM policy examples including GetSecretValue](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/sample-custom-permission-policies)
- [KMS — Grant access to keys and secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/authorization-information)
- [KMS — GetSecretValue API](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/api-kms-2016-01-20-getsecretvalue)
- [KMS — Secrets Manager Client SDK](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client)
- [KMS — Rotate generic secrets by using Function Compute](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-function-compute-to-rotate-generic-secrets)
- [KMS — Secrets management FAQ](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secrets-faq)

**Ghi chú về version:** FC 3.0, FC built-in vs custom runtime, KMS Secrets Manager Client 2.0, KMS shared/dedicated gateway và FC HTTP trigger có điều kiện áp dụng khác nhau. Cần xác minh **region, runtime, API version, KMS instance, encryption key, role permissions, quota, giá và khả năng rotation** trước khi dùng trong production. Đặc biệt, không mang mã demo có `x.x.x` hoặc các placeholder ARN vào pipeline build/deploy mà chưa thay bằng giá trị đã review.

**Kết luận:** Function Compute loại bỏ nhiều công việc quản trị server, không loại bỏ rủi ro quyền cloud và bí mật. Thiết kế tốt cần **execution role dùng STS tạm thời, trust và permission theo least privilege, trigger authentication riêng, secret được quản lý/version/rotate trong KMS, network egress có kiểm soát, cache có vòng đời và logging không rò plaintext**. Bảo vệ hiệu quả đến từ việc kiểm chứng cả **ca được phép và ca phải bị từ chối**, thay vì chỉ thấy function chạy thành công rồi coi là đủ an toàn.
