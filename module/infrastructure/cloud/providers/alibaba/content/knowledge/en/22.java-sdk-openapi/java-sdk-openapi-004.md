# Sử dụng RAM role, STS và tự làm mới credential

## 1. Bài toán: Java gọi Alibaba Cloud OpenAPI mà không giữ AccessKey dài hạn

Ứng dụng **Spring Boot** của một nền tảng thương mại điện tử chạy trên **Elastic Compute Service (ECS)** hoặc **Container Service for Kubernetes (ACK)**. Ứng dụng cần gọi **Alibaba Cloud OpenAPI** để xem thông tin ECS, truy cập **Object Storage Service (OSS)**, đọc/ghi cấu hình và vận hành một số tài nguyên trong phạm vi được cấp phép.

Cách làm cũ là chép `AccessKeyId` và `AccessKeySecret` vào `application.yml`, environment variables hoặc Docker image rồi tạo client bằng hai chuỗi đó. Cách này có nhiều vấn đề:

- AccessKey tồn tại lâu, có thể bị lộ qua Git, SLS logs, CI artifact, container inspect, crash dump.
- Đổi khóa đòi cập nhật bí mật và có thể phải restart nhiều pods.
- Nếu dùng AccessKey của root account, phạm vi thiệt hại khi lộ có thể rất lớn.
- Một ứng dụng nhiều pods dễ dùng chung quyền RAM user quá rộng.
- Chép một STS token vào app có vẻ an toàn hơn, nhưng token sẽ **hết hạn**, và SDK không thể tự xin token mới nếu chỉ nhận ba giá trị tĩnh.

Giải pháp trên Alibaba Cloud là dùng **RAM role** không mang AccessKey dài hạn; môi trường tin cậy lấy **temporary credentials** từ **Security Token Service (STS)** và **Alibaba Cloud Credentials for Java** cung cấp provider quản lý cache, làm mới khi cần.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền RAM, VPC, ECS, OSS, RDS tới container, serverless và tích hợp sự kiện, đồng thời chú trọng bảo mật, mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **SDK và OpenAPI cho Java**, chủ đề trực tiếp là **Sử dụng RAM role, STS và tự làm mới credential**.

### Mục tiêu học tập

Người học có thể:

1. Phân biệt **RAM user**, **RAM role**, **trust policy**, **permission policy**, **STS session** và **credential provider**.
2. Phân biệt **credential tĩnh**, **temporary credential**, **nguồn tự tái cấp** và **cache tự làm mới**.
3. Thiết kế xác thực cho **ECS instance role**, **ACK RRSA/OIDC**, **Function Compute role**, **developer SSO** và **cross-account AssumeRole**.
4. Cấu hình **Alibaba Cloud Credentials for Java** cùng **OpenAPI Java SDK V2.0**, không hardcode khóa.
5. Kiểm soát **default credential provider chain**, tránh một AccessKey cũ được ưu tiên hơn RRSA/ECS role.
6. Bảo vệ **ECS IMDSv2**, ServiceAccount OIDC token và RAM trust policies.
7. Hiểu cache/renew khi token hết hạn; xử lý STS/metadata outages, permission denials, clock skew và retry.
8. Kiểm thử một Java service qua vòng đời credential và tổ chức observability/incident response.
9. Ước tính quota/chi phí và thực hành least privilege, lab ECS/ACK có cleanup.

> **Phạm vi:** Nội dung bám tài liệu **Alibaba Cloud Credentials for Java / OpenAPI SDK V2.0**, RAM/STS/ECS/ACK được cập nhật năm **2026**, đối chiếu ngày **29/11/2026**. SDK Java V1.0, SDK OSS chuyên biệt hoặc custom SDK có provider/API khác nhau. Các chuỗi ARN, bucket, namespace, role và endpoint là **ví dụ**, không phải credentials thật.

## 2. Sơ đồ IAM: runtime identity, STS và OpenAPI

```mermaid
flowchart LR
    APP["Java service ECS / ACK / local"]
    SRC["Identity source<br/>ECS IMDSv2 / RRSA OIDC / SSO"]
    STS["Security Token Service"]
    CACHE["Credentials Java client<br/>cache + renew"]
    OPEN["Alibaba Cloud OpenAPI<br/>ECS / OSS / RAM"]
    APP --> CACHE
    SRC -->|"Identity evidence"| STS
    STS -->|"Temporary credential + expiration"| CACHE
    CACHE -->|"Signed requests"| OPEN
```

Sơ đồ gộp ba luồng để dễ đọc. Với **ECS instance role**, ECS metadata cung cấp **STS credential do dịch vụ quản lý**, app không tự phải gọi AssumeRole. Với **ACK RRSA**, service account token OIDC đổi thành STS credential qua **AssumeRoleWithOIDC**. Với **developer/user-to-role**, principal đã xác thực gọi **AssumeRole**.

### 2.1. Bảng thuật ngữ

| Thuật ngữ | Bản chất | Có AK dài hạn? |
|---|---|---|
**Alibaba Cloud account** | Root identity, sở hữu tài nguyên | Có thể có root AccessKey, **không nên dùng** |
**RAM user** | Identity người/ứng dụng, được attach policies | Có thể tạo AccessKey dài hạn |
**RAM role** | Identity với trust policy và permissions, được assume | **Không** |
**Trust policy** | Ai được **assume role** | Không phải quyền đọc/ghi OSS |
**Identity/access policy** | RAM identity được làm API action nào trên resource nào | Không phải danh sách users trong role |
**STS session credentials** | AK ID, AK secret, security token tạm thời | Hết hạn |
**Credential provider** | Chiến lược tìm/cache/làm mới credentials | Tùy provider |
**Default chain** | Thứ tự tìm providers khi không cấu hình tường minh | Có nguy cơ lấy nhầm identity |
**Product OpenAPI Client** | Dùng credential để ký/gửi API requests | Nhận provider hoặc snapshot tùy SDK |

### 2.2. RAM role không phải RAM user group

Role không có danh sách “members”. Một trusted principal **assume role** và được cấp một **session**. Role có thể được nhiều principals assume độc lập theo trust policy; mỗi session có name/expiration riêng.

### 2.3. “STS token” thực tế gồm **ba trường credential** và expiry

```json
{
  "AccessKeyId": "STS.REDACTED_EXAMPLE",
  "AccessKeySecret": "REDACTED_NOT_A_REAL_SECRET",
  "SecurityToken": "REDACTED_NOT_A_REAL_TOKEN",
  "Expiration": "2026-12-01T00:00:00Z"
}
```

Để ký OpenAPI requests bằng STS, cần **đúng một bộ** AK ID/AK secret/security token từ cùng một lần phát hành. `SecurityToken` không phải **OAuth access token**, **OIDC JWT**, hay **IMDSv2 metadata access token**. Không ghép token của session A với AK ID của session B.

### 2.4. Làm mới không tức khắc vô hiệu hóa credential cũ

Khi STS cấp session B, session A có thể **vẫn có hiệu lực** đến expiration hoặc bị thu hồi. Vì vậy tự refresh giảm phụ thuộc khóa dài hạn nhưng không thay thế quyền hẹp, điều tra lộ token và cơ chế revoke.

## 3. Chọn credential source theo nơi Java service chạy

| Nơi chạy | Ưu tiên | Nguồn nhận STS | Cơ chế làm mới |
|---|---|---|---|
**ECS instance** | Instance RAM role + IMDSv2 | ECS metadata | `ecs_ram_role` provider |
**ACK Pod** | **RRSA** per ServiceAccount | OIDC file → `AssumeRoleWithOIDC` | `oidc_role_arn` provider |
**Function Compute** | Function-associated RAM role | Credentials runtime/provider của FC | Theo FC/SDK docs |
**Developer laptop** | CloudSSO/role-based SSO | Sign-in/assume role | CLI/profile refresh hoặc re-auth |
**On-prem/third-party compute** | Federation hoặc secure token broker | Identity → STS | OIDC/credential URI provider |
**Multi-account access** | Role chaining | Source workload role → target `AssumeRole` | Chainable provider |
**Legacy chưa có workload identity** | RAM user AK tối thiểu, secret manager | Static AK | Manual rotation, có sunset |

**Ưu tiên workload role hơn RAM user AccessKey trong environment.** Một số client chuyên biệt chưa dùng Credentials SDK V2.0; cần xem có hỗ trợ STS, dynamic provider hoặc auth adapter riêng hay không.

### 3.1. Hai mặt bắt buộc của ủy quyền

Một role được phép đọc `shop-lab-archive` chỉ hoạt động khi:

1. **Caller được phép assume role** theo trust policy và quyền `sts:AssumeRole` nếu dùng RAM-to-RAM AssumeRole.
2. **Role được phép thực hiện OSS action** phù hợp resource; session policy (nếu có) không cắt quyền.

Có trust nhưng thiếu role access policy → **STS thành công, OpenAPI trả 403**. Có role permissions nhưng caller không được assume → **STS deny, không có session credentials**.

## 4. Trust policy, permission policy và session policy

### 4.1. Các lớp policy khác nhau

| Policy | Gắn ở đâu? | Quyết định |
|---|---|---|
**Role trust policy** | RAM role đích | *Ai* được xin role credentials |
**Caller identity policy** | RAM user/role nguồn | Caller được `sts:AssumeRole` vào *role nào* |
**Role access policy** | RAM role đích | Sau assumption, gọi *API actions* nào |
**STS session policy** | Tham số `Policy` khi AssumeRole | **Thu hẹp** quyền trong session |

Với `AssumeRoleWithOIDC`, nguồn là external OIDC identity và trust policy kiểm issuer/audience/subject, không cần cấp identity policy như một RAM user. Với instance RAM role, **ECS service principal** được role tin cậy.

### 4.2. Trust policy cho ECS instance role

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Service": ["ecs.aliyuncs.com"]
      }
    }
  ]
}
```

Đây là service trust policy. Nó **không** tự cho phép mọi RAM user gọi AssumeRole. Operator attach role cần quyền quản trị ECS/RAM phù hợp và `ram:PassRole` được scope đúng.

### 4.3. Role policy chỉ đọc OSS object dưới prefix

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:shop-lab-archive/reports/*"]
    }
  ]
}
```

Không cần `oss:*` hoặc `Resource:*` chỉ để tải một prefix. Nếu app cần **list objects**, phải cấp thêm bucket-level action/resource phù hợp theo OSS RAM Policy. Bucket Policy/explicit deny có thể tiếp tục chặn request dù role identity có Allow.

### 4.4. Trust policy cho RAM role nguồn gọi AssumeRole

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "RAM": [
          "acs:ram::<SOURCE_ACCOUNT_ID>:role/source-ci-role"
        ]
      }
    }
  ]
}
```

Đây là **trust của role đích**, cần đi cùng **caller identity policy** cho source role được phép assume target role ARN:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["sts:AssumeRole"],
      "Resource": [
        "acs:ram::<TARGET_ACCOUNT_ID>:role/shop-report-reader"
      ]
    }
  ]
}
```

Không cấp `AliyunSTSAssumeRoleAccess` cho mọi roles khi chỉ cần một target role. Nếu cross-account, kiểm thêm organization policies, explicit deny và constraints của trust theo môi trường.

### 4.5. Session policy chỉ có thể thu hẹp

Nếu role được phép `oss:GetObject` toàn prefix `reports/`, session policy có thể chỉ cho `reports/2026/*`. Nó **không mở rộng** quyền sang `private/*` hoặc `oss:DeleteObject` dù JSON có ghi Allow. Effective permissions là phần giao của role/session policy cùng các lớp deny khác.

### 4.6. ExternalId giảm rủi ro confused deputy

Đối tác assume role cross-account có thể gặp vấn đề **confused deputy** nếu trust quá rộng. `ExternalId` là điều kiện bổ sung cho AssumeRole khi SDK/integration hỗ trợ. Hạn chế trusted role ARN, dùng ExternalId có kiểm soát và kiểm session name. **ExternalId không phải bí mật thay thế trust policy, MFA hay role permissions**.

## 5. Luồng STS AssumeRole và thời gian sống

```mermaid
sequenceDiagram
    autonumber
    participant A as Java Caller/Source role
    participant STS as STS AssumeRole
    participant RAM as RAM Trust + Policy
    participant C as Credentials Provider Cache
    participant API as Alibaba Cloud OpenAPI
    A->>STS: RoleArn, RoleSessionName, DurationSeconds
    STS->>RAM: Source sts:AssumeRole + target trust
    RAM-->>STS: Allow / Deny
    STS-->>C: AK ID, AK Secret, SecurityToken, Expiration
    A->>C: Resolve current credentials
    C-->>A: Cached session credentials
    A->>API: Signed request + security token
    API->>RAM: Evaluate role/resource/session policies
    RAM-->>API: Allow / Deny
    API-->>A: Response and RequestId
    Note over C,STS: Near expiry/expired -> provider fetches new session
```

### 5.1. RoleSessionName hỗ trợ audit

Tên như `orders-sandbox-reader-20261129` giúp tra **ActionTrail** hơn `session1`. Không đưa PII không cần thiết vào session name; tuân thủ validation limits của AssumeRole.

### 5.2. DurationSeconds theo tài liệu STS 2026

| Thông số | Giá trị |
|---|---|
`DurationSeconds` mặc định | **3.600 giây** |
`DurationSeconds` tối thiểu | **900 giây** |
RAM role max session duration mặc định | **1 giờ** |
RAM role max session duration cấu hình tối đa | **12 giờ** |
DurationSeconds thực tế tối đa | Bị chặn bởi max session duration của role |

Các mốc này áp cho **AssumeRole family qua OpenAPI**, không đồng nghĩa tuổi thọ **IMDSv2 metadata token**, **OIDC JWT**, **OSS signed URL** hay **JDBC connection**. Duration quá dài có thể kéo dài exposure window khi credential bị lộ.

### 5.3. Nhiều replicas có thể có nhiều STS sessions

Mỗi Java process/Pod có provider cache riêng và có thể xin session độc lập. Không bắt buộc chia một bộ STS qua Redis để toàn cluster dùng chung. Cần giới hạn burst khi hàng trăm replicas khởi động và xem STS throttling/quota.

## 6. Các SDK Java cần phân biệt

### 6.1. Các lớp thư viện

| Maven artifact | Vai trò | Lưu ý |
|---|---|---|
`com.aliyun:credentials-java` | Tìm/cấp lại/cache credentials | `ecs_ram_role`, `oidc_role_arn`, `ram_role_arn` |
`com.aliyun:tea-openapi` | `com.aliyun.teaopenapi.models.Config` | Nhận dynamic `setCredential` |
`com.aliyun:tea` | Runtime/helper theo SDK | Dùng Credentials standalone thì docs yêu cầu Tea |
`com.aliyun:ecs20140526` | ECS OpenAPI V2.0 generated client | `DescribeRegions` demo |
`com.aliyun:sts20150401` | STS OpenAPI V2.0 generated client | Chỉ cần nếu gọi STS trực tiếp |
`com.aliyun:aliyun-java-sdk-core` | Alibaba Cloud Java SDK V1.0 | Provider và client API khác |
Product-specific SDK | OSS SDK và các generated clients khác | Kiểm dynamic credential interface tương ứng |

### 6.2. Minimum versions và nguyên tắc dependency management

Alibaba Cloud SDK Java V2.0 **không có một số version chung** áp cho mọi product client. Một số yêu cầu tối thiểu đã được tài liệu xác nhận:

- **ECS IMDSv2:** `credentials-java` phiên bản **0.3.10 trở lên**.
- **ACK RRSA/OIDC:** SDK Credentials Java phiên bản **0.2.10 trở lên** theo tài liệu RRSA.
- **Shared credentials file** trong default chain: `credentials-java` **0.3.8 trở lên**.
- **Java SDK V1.0** bài xác thực cập nhật 2026 yêu cầu `aliyun-java-sdk-core 4.7.3` trở lên.

Đây là **mức tối thiểu của tính năng**, không phải “latest” hay baseline bảo mật hiện hành. Chọn bản **đã công bố trên Maven Central**, xem security advisories và kiểm resolved graph; ví dụ Maven POM được mô tả bằng properties do dự án pin:

```xml
<!-- Mẫu Maven: khai các property versions được review trong POM cha. -->
<dependencies>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>credentials-java</artifactId>
        <version>${CREDENTIALS_JAVA_VERSION}</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>tea-openapi</artifactId>
        <version>${TEA_OPENAPI_VERSION}</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>ecs20140526</artifactId>
        <version>${ECS_SDK_VERSION}</version>
    </dependency>
</dependencies>
```

Trong dự án thật, đặt các Maven properties (hoặc BOM/dependencyManagement) thành **phiên bản cụ thể có thật**; không dùng từ `latest-version` của tài liệu như version để resolve. Nếu chỉ dùng `credentials-java` độc lập, bổ sung `com.aliyun:tea` theo hướng dẫn chính thức. Kiểm xung đột Tea, Netty, Jackson/HTTP dependencies trước khi đưa vào Spring Boot.

### 6.3. V1.0 không dùng y nguyên code của V2.0

SDK V1.0 sử dụng `DefaultAcsClient` và `IAcsClient`, các providers như `InstanceProfileCredentialsProvider` và `STSAssumeRoleSessionCredentialsProvider` theo version. V2.0 thường sử dụng generated client `com.aliyun.<product-version>.Client` và `com.aliyun.teaopenapi.models.Config.setCredential`.

Không copy ví dụ V1.0 với `DefaultProfile.getProfile(region, ak, secret, token)` vào client V2.0 rồi giả định refresh. Khi migrate:

1. Kiểm version `aliyun-java-sdk-core` và V1 default provider order.
2. Chuyển sang đúng generated V2 product SDK và Credentials Java provider.
3. Kiểm endpoint, request/response classes, exception handling, retry và timeout.
4. Tránh tạo STS snapshot từ V1 rồi đưa vào V2 static config.

## 7. Static STS khác provider có khả năng tự làm mới

| Credential type | Nguồn đầu vào | Tự làm mới STS? | Trường hợp |
|---|---|---|---|
`access_key` | RAM user AK ID/secret | **Không**; vẫn là AK dài hạn | Legacy hạn chế |
`sts` | AK ID, AK secret, security token **đã phát** | **Không** | Script/debug ngắn |
`ram_role_arn` | Source AK + target role ARN | **Có** | Migration/on-prem |
`ecs_ram_role` | ECS metadata instance role | **Có** | App trên ECS |
`oidc_role_arn` | RAM role ARN + OIDC provider ARN + OIDC file | **Có** | ACK RRSA |
`credentials_uri` | Endpoint cấp STS theo contract | **Có** | External token broker |
Default chain | Provider phù hợp nhất trong danh sách | **Tùy nguồn được chọn** | Portable code |

### 7.1. STS token tĩnh không chứa logic tái cấp

```java
// Anti-pattern minh họa, không dùng trong service sống lâu.
com.aliyun.credentials.models.Config cfg =
    new com.aliyun.credentials.models.Config();
cfg.setType("sts");
cfg.setAccessKeyId(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_ID"));
cfg.setAccessKeySecret(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET"));
cfg.setSecurityToken(System.getenv("ALIBABA_CLOUD_SECURITY_TOKEN"));

com.aliyun.credentials.Client provider =
    new com.aliyun.credentials.Client(cfg);
// Provider có ba trường STS tĩnh; không có nguồn/identity để tự AssumeRole.
```

Sau expiration, phiên này có thể trả `InvalidSecurityToken.Expired`. Lỗi không phải vì Java thread nào đó chưa chạy scheduler; **mô hình credential source ngay từ đầu là tĩnh**.

### 7.2. Không chốt credential snapshot vào product client

```java
// PSEUDOCODE mô tả một anti-pattern.
CredentialModel once = provider.getCredential();
productConfig.setAccessKeyId(once.getAccessKeyId());
productConfig.setAccessKeySecret(once.getAccessKeySecret());
productConfig.setSecurityToken(once.getSecurityToken());
// Product client sống lâu có thể giữ bộ STS tại startup mãi.
```

**Nên** dùng `productConfig.setCredential(provider)` nếu product client V2.0 hỗ trợ, để mỗi OpenAPI request lấy credential hiện hành từ provider. Tránh tự xây timer, lấy STS thủ công rồi rebuild client mỗi request.

### 7.3. Auto-refresh không chữa mọi tình huống

Provider vẫn cần source identity và network. Nếu IMDS bị chặn, OIDC file thiếu, STS unreachable, role bị revoke hoặc session policy thay đổi, việc làm mới sẽ thất bại. Cần **phân biệt refresh failure với permission deny** và fail closed, không fallback sang root AK.

## 8. Default credential provider chain: hiểu trước khi dùng `new Client()`

Tài liệu **Alibaba Cloud Credentials Java V2.0** mô tả thứ tự:

1. **Java system properties:** `alibabacloud.accessKeyId`, `alibabacloud.accessKeySecret`, tùy chọn `alibabacloud.sessionToken`.
2. **Environment variables:** `ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, tùy chọn `ALIBABA_CLOUD_SECURITY_TOKEN`.
3. **OIDC role:** nếu đủ `ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE`.
4. **Shared profile file:** `~/.aliyun/config.json` hoặc đường dẫn tương ứng; từ `credentials-java 0.3.8`.
5. **ECS instance role:** qua metadata, với `ALIBABA_CLOUD_ECS_METADATA` tùy chọn.
6. **Credentials URI:** `ALIBABA_CLOUD_CREDENTIALS_URI`.

```mermaid
flowchart TD
    A["new com.aliyun.credentials.Client()"]
    SYS{"System properties found?"}
    ENV{"Environment AK / STS found?"}
    OIDC{"OIDC RRSA vars complete?"}
    FILE{"Shared ~/.aliyun/config.json?"}
    IMDS{"ECS metadata role accessible?"}
    URI{"Credentials URI available?"}
    OK["Choose first matched provider"]
    ERR["CredentialException"]
    A --> SYS
    SYS -- Yes --> OK
    SYS -- No --> ENV
    ENV -- Yes --> OK
    ENV -- No --> OIDC
    OIDC -- Yes --> OK
    OIDC -- No --> FILE
    FILE -- Yes --> OK
    FILE -- No --> IMDS
    IMDS -- Yes --> OK
    IMDS -- No --> URI
    URI -- Yes --> OK
    URI -- No --> ERR
```

### 8.1. Chọn source theo thứ tự, không gộp quyền

Trên ACK Pod đã bật RRSA, nếu Dockerfile/Deployment vẫn có `ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET` từ phiên bản cũ, **environment AK được chọn trước OIDC**, khiến app chạy dưới **sai principal**, quyền rộng hơn dự kiến hoặc hết khả năng tự refresh. Đây là **credential shadowing**, rất dễ bị bỏ qua vì app vẫn trả 200.

### 8.2. Profile local có thể lấn át ECS instance role

Một image vô tình chứa `~/.aliyun/config.json` có thể được ưu tiên trước ECS metadata. Không package credentials/profiles vào containers; với production, chọn explicit provider `ecs_ram_role` hoặc kiểm startup chain sạch và verify identity không lộ token.

### 8.3. Các biến đáng chú ý

| Biến | Tác dụng | Cảnh báo |
|---|---|---|
`ALIBABA_CLOUD_ACCESS_KEY_ID` / `_SECRET` | Static AK ưu tiên trong chain | Không dùng trên ECS/ACK production role-based |
`ALIBABA_CLOUD_SECURITY_TOKEN` | STS cùng AK ID/secret | Không tự refresh khi source là static |
`ALIBABA_CLOUD_ROLE_ARN` | Target role ARN | Không đủ để OIDC hoạt động một mình |
`ALIBABA_CLOUD_OIDC_PROVIDER_ARN` | OIDC identity provider ARN | Phải khớp trust issuer |
`ALIBABA_CLOUD_OIDC_TOKEN_FILE` | Token file path được mount | Đọc token đang còn hiệu lực |
`ALIBABA_CLOUD_PROFILE` | Chọn profile từ config.json | Prod không dùng profile dev |
`ALIBABA_CLOUD_ECS_METADATA` | Chỉ định instance role name | Giảm role-name lookups |
`ALIBABA_CLOUD_IMDSV1_DISABLED=true` | Enforce IMDSv2 | Instance phải hỗ trợ token |
`ALIBABA_CLOUD_ECS_METADATA_DISABLED=true` | Loại ECS metadata khỏi default chain | Dùng cho pod isolation |
`ALIBABA_CLOUD_CREDENTIALS_URI` | Token broker endpoint | Bảo vệ URI, TLS, auth, network |

### 8.4. Khi nên explicit provider?

- **ECS production:** `ecs_ram_role` với `disableIMDSv1=true` để không vô tình chọn static AK.
- **ACK production:** `oidc_role_arn` theo RRSA, giới hạn fallback sang node metadata.
- **Developer:** default chain qua CloudSSO/CLI profile có kiểm principal, tránh đóng gói profile đó vào image.
- **Cross-account:** explicit chained provider có rõ role trust và session scope.

## 9. Credential provider singleton và product OpenAPI Java V2.0 client

### 9.1. Mẫu không cần tự lấy AccessKey

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.ecs20140526.models.DescribeRegionsRequest;
import com.aliyun.ecs20140526.models.DescribeRegionsResponse;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsReadOnlyDemo {
    private EcsReadOnlyDemo() {}

    public static void main(String[] args) throws Exception {
        // Tạo một provider và tái sử dụng cho các OpenAPI calls.
        // Trong Spring Boot production: inject thành singleton @Bean.
        Client credentials = new Client();
        Config cfg = new Config();
        cfg.setEndpoint(System.getenv("ECS_OPENAPI_ENDPOINT"));
        cfg.setCredential(credentials);

        com.aliyun.ecs20140526.Client ecsClient =
                new com.aliyun.ecs20140526.Client(cfg);

        DescribeRegionsResponse response =
                ecsClient.describeRegionsWithOptions(
                    new DescribeRegionsRequest(),
                    new RuntimeOptions()
                );

        // Chỉ log trạng thái, không dump credentials hoặc response nhạy cảm.
        System.out.println("OpenAPI HTTP status: " + response.statusCode);
    }
}
```

**Điều kiện chạy:** Java SDK dependencies được pin, endpoint ECS hợp lệ theo region/account/network, caller RAM role có quyền `ecs:DescribeRegions` theo resource action, và runtime có một provider source hợp lệ. `ECS_OPENAPI_ENDPOINT` là **hostname** từ chính tài liệu/Console, không phải URL do người dùng cuối tự nhập vào để tránh SSRF/credential exfiltration.

### 9.2. Spring Boot @Bean dùng provider chung

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaOpenApiConfiguration {
    @Bean
    Client alibabaCredentialProvider() {
        // Default chain, chỉ dùng khi environment đã được kiểm identity.
        return new Client();
    }

    @Bean
    com.aliyun.ecs20140526.Client ecsOpenApiClient(
            Client alibabaCredentialProvider) throws Exception {
        Config config = new Config();
        config.setEndpoint(System.getenv("ECS_OPENAPI_ENDPOINT"));
        config.setCredential(alibabaCredentialProvider);
        return new com.aliyun.ecs20140526.Client(config);
    }
}
```

Đối với production, tốt hơn dùng properties có validation và startup identity checks, thay vì để endpoint null. `@Bean` singleton là scope mặc định của Spring, nên credentials cache được **tái sử dụng trong process**. Không tạo `new Client()` bên trong mỗi HTTP controller call hoặc mỗi message handler.

### 9.3. Tại sao không in CredentialModel ra console?

Tài liệu SDK có ví dụ in AK ID, AK secret và STS token để minh họa giá trị thay đổi; **không copy logging này vào production**. Chỉ ghi nhận **provider type, role ARN (nếu chính sách cho phép), expiration (không phải token), refresh success/failure**, request ID, error code và target OpenAPI operation.

### 9.4. SDK V2.0 chỉ là lớp transport/signature

Một client `ecs20140526.Client` dùng đúng credentials vẫn có thể nhận 403 vì role thiếu `ecs:DescribeRegions`, hoặc timeout vì DNS/network/VPC endpoint. Điều này không chứng minh provider bị lỗi. Chẩn đoán theo **tầng identity acquisition → signing → network → API authorization**.

## 10. ECS instance RAM role và bảo vệ IMDSv2

### 10.1. Mô hình

```mermaid
sequenceDiagram
    autonumber
    participant OP as RAM/ECS Operator
    participant ECS as ECS Instance
    participant IMDS as 100.100.100.200 IMDSv2
    participant C as Java Credentials Client
    participant API as Alibaba Cloud OpenAPI
    OP->>ECS: Attach RAM Role (trusted ecs.aliyuncs.com)
    C->>IMDS: PUT /latest/api/token (TTL)
    IMDS-->>C: Metadata access token
    C->>IMDS: GET /ram/security-credentials/<role> with token
    IMDS-->>C: STS AK/Secret/SecurityToken/Expiration
    C->>API: Signed request by role
    API-->>C: Authorized response
    Note over C,IMDS: Provider refreshes STS credentials automatically
```

**IMDS token không phải STS token**: token đầu tiên bảo vệ HTTP metadata endpoint khỏi truy cập tùy tiện; response metadata sau đó mới chứa bộ STS credentials dùng gọi Alibaba Cloud APIs.

### 10.2. Gắn role vào ECS (Console, chỉ trong lab)

1. Tạo RAM role với trusted principal **ECS** (service `ecs.aliyuncs.com`).
2. Gắn policy hẹp theo OpenAPI actions cần dùng (ví dụ `ecs:DescribeRegions` hoặc OSS GetObject cho bucket lab).
3. Operator có quyền **attach/detach role** trên ECS instance và **`ram:PassRole`** phù hợp.
4. Trong ECS Console → Instance Settings → **Attach/Detach RAM Role**, chọn role đã tạo.
5. Đặt **Metadata Access Mode = Security Hardening Mode**, tương đương yêu cầu token cho metadata, nếu image/instance hỗ trợ.
6. Ghi instance ID, role ARN, region và người sở hữu lab. ECS instance **chỉ gắn một RAM role**.
7. Trên ECS, cấu hình Java app dùng `ecs_ram_role` và kiểm từ trong instance, không từ laptop.

**Không gắn role vào ECS có nhiều ứng dụng không tin cậy dùng chung host** khi role cấp quyền OSS/RAM nhạy cảm. Mọi process trên node có thể có đường đến IMDS nếu không có network/process isolation.

### 10.3. Endpoint metadata

```text
http://100.100.100.200

IMDSv2 PUT:
  /latest/api/token

Role name:
  /latest/meta-data/ram/security-credentials/

Temporary credentials:
  /latest/meta-data/ram/security-credentials/<role-name>
```

Địa chỉ metadata chỉ truy cập được trong môi trường ECS được hỗ trợ. **Không gửi request tới endpoint từ trình duyệt hoặc code client bên ngoài**, không expose response ra HTTP API. Những lệnh `curl` đọc metadata là **dữ liệu nhạy cảm**, nên trong lab ưu tiên SDK thay vì ghi raw STS token ra terminal.

### 10.4. IMDSv2 required và fallback

Theo tài liệu `credentials-java` cập nhật 2026:

- Provider thử truy cập metadata bằng **IMDSv2** trước.
- Với `disableIMDSv1=false` (default), khi IMDSv2 fail, có thể **fallback IMDSv1**.
- Với `disableIMDSv1=true` hoặc `ALIBABA_CLOUD_IMDSV1_DISABLED=true`, provider **chỉ dùng IMDSv2**, fail closed nếu không truy cập được.
- Cần `credentials-java >= 0.3.10` và ECS metadata support/config thích hợp.
- `ALIBABA_CLOUD_ECS_METADATA_DISABLED=true` khiến default chain **không dùng ECS metadata**.

**Production best practice:** bật security hardening mode ở ECS **và** tắt IMDSv1 fallback trong SDK. Chỉ bật một phía chưa phải cấu hình đầy đủ.

### 10.5. Cảnh báo SSRF từ backend

Giả sử Spring Boot có endpoint nhận URL ảnh rồi tự tải:

```text
POST /images/preview
{"url":"http://100.100.100.200/latest/meta-data/ram/security-credentials/..."}
```

Đây là **một payload minh họa rủi ro SSRF**, không phải chỉ dẫn thử trên hệ thống thật. Nếu app cho redirect/URL tùy ý và có thể truy cập metadata, attacker có thể tìm cách lấy STS credentials. Phòng vệ nhiều lớp:

- Chặn URL đến metadata/private IP ranges và DNS rebinding, kiểm redirect destinations.
- Đưa tác vụ tải URL vào isolated egress network/proxy.
- Enforce IMDSv2, không fallback IMDSv1.
- Scope role permissions tối thiểu.
- Không để browser/public API đọc metadata/credential responses.
- Ghi audit requests bất thường nhưng không log STS secrets.

## 11. Java SDK explicit `ecs_ram_role` provider

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

public final class EcsRoleCredentialFactory {
    private EcsRoleCredentialFactory() {}

    public static Client createForEcs() throws Exception {
        Config cfg = new Config();
        cfg.setType("ecs_ram_role");
        // Optional: role name đã attach, giảm metadata role-list calls.
        String roleName = System.getenv("ALIBABA_CLOUD_ECS_METADATA");
        if (roleName != null && !roleName.isBlank()) {
            cfg.setRoleName(roleName);
        }
        // Không cho phép fallback sang IMDSv1.
        cfg.setDisableIMDSv1(true);
        return new Client(cfg);
    }
}
```

Kết hợp với OpenAPI product client:

```java
Client provider = EcsRoleCredentialFactory.createForEcs();
com.aliyun.teaopenapi.models.Config openApi =
    new com.aliyun.teaopenapi.models.Config();
openApi.setCredential(provider);
openApi.setEndpoint("<ECS_ENDPOINT_FOR_REGION>");
com.aliyun.ecs20140526.Client ecs =
    new com.aliyun.ecs20140526.Client(openApi);
```

Đoạn thứ hai là **fragment** cần imports và endpoint thực. `Client` có thể trùng class name ở hai packages; dùng **fully-qualified class names** khi cần. Giữ provider/client dưới dạng **singleton Spring beans** thay vì tạo mới mỗi request.

### 11.1. Nếu Java chạy ngoài ECS?

Explicit `ecs_ram_role` sẽ fail trên laptop/on-prem vì không có IMDS ECS và RAM role attachment. Đây là **fail đúng**, tránh fallback sang static credentials. Với local development, dùng **SSO/STS provider riêng** hoặc default chain được cấu hình bằng một identity được phê duyệt.

### 11.2. Nếu ECS role bị đổi?

Khi admin thay role attachment hoặc role policies, credential cache có thể còn giữ session cũ một thời gian. Cần:

- Xác định sessions nào đã phát, TTL còn lại và authorization còn hiệu lực.
- Làm mới provider/rotate role theo quy trình, chấp nhận propagation delay.
- Với revoke khẩn cấp, dùng cơ chế gỡ policy/disable role phù hợp docs và xác minh token cũ không còn quyền; không chờ cache tự refresh để xem như đã thu hồi.
- Không hardcode role name cũ trong deployment khi ops đã đổi role mới.

## 12. ACK RRSA: mỗi Kubernetes ServiceAccount một RAM role

### 12.1. Vì sao không nên dùng chung ECS node role?

Nhiều Pods chạy trên cùng ACK ECS worker node có thể chia sẻ quyền của **node instance role** nếu đều truy cập IMDS. **RAM Roles for Service Accounts (RRSA)** cấp một RAM role cho mỗi ServiceAccount; Pod nhận **OIDC JWT token file** được projection, rồi SDK gọi **STS AssumeRoleWithOIDC** để lấy STS credential scoped theo Pod identity.

```mermaid
sequenceDiagram
    autonumber
    participant K as ACK OIDC Token Projector
    participant P as orders-sa Pod
    participant C as Credentials Java Provider
    participant STS as AssumeRoleWithOIDC
    participant API as OSS/ECS OpenAPI
    K->>P: Mount OIDC token file, inject env
    P->>C: Role ARN, OIDC provider ARN, token path
    C->>P: Read current OIDC token
    C->>STS: OIDC token and role/provider ARNs
    STS->>STS: Check issuer, audience, subject trust
    STS-->>C: STS AK/Secret/Token + expiration
    C->>API: Sign requests with current STS
    API-->>C: Authorized response
    Note over K,STS: Token file rotates; provider can renew STS
```

### 12.2. Điều kiện theo tài liệu 2026

- ACK managed/Serverless/Edge editions được hỗ trợ, Kubernetes **1.22+**.
- Cluster bật **RRSA OIDC**, có issuer URL và provider ARN.
- RAM role có trust policy khớp **issuer, audience, subject**.
- Pod dùng **ServiceAccount được gán role**; không vô tình dùng ServiceAccount default.
- Token file được mount/rotated qua Kubernetes service account token projection.
- Application dùng **Alibaba Cloud SDK V2.0** và credential provider hỗ trợ OIDC.
- VPC cho phép đi đến **STS và OpenAPI** endpoints đúng region.

Minimum Credentials Java **0.2.10** cho RRSA theo Alibaba Cloud docs; nên chọn bản mới đã kiểm security và version tương thích.

### 12.3. Ba khái niệm dễ nhầm

| Trường | Giá trị ví dụ | Vai trò |
|---|---|---|
RAM role ARN | `acs:ram::<account-id>:role/orders-oss-reader` | Target role của STS |
OIDC provider ARN | `acs:ram::<account-id>:oidc-provider/ack-rrsa-...` | Trusted IdP của cluster |
OIDC subject | `system:serviceaccount:commerce-test:orders-sa` | Condition `oidc:sub` |

OIDC `aud` thông thường là **`sts.aliyuncs.com`** trong ACK RRSA. Đây là **audience claim**, không phải backend network endpoint; STS private endpoint có thể dùng dạng `sts-vpc.<region>.aliyuncs.com`.

### 12.4. Trust policy giới hạn tới một namespace/ServiceAccount

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Federated": ["<CLUSTER_OIDC_PROVIDER_ARN>"]
      },
      "Condition": {
        "StringEquals": {
          "oidc:iss": "<CLUSTER_OIDC_ISSUER_URL>",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "system:serviceaccount:commerce-test:orders-sa"
        }
      }
    }
  ]
}
```

Thay issuer/ARN bằng đúng giá trị ACK Console. **Không wildcard toàn cluster trong `oidc:sub`** khi chỉ một ServiceAccount cần quyền. Trust cho phép STS nhưng **role access policy** vẫn phải gắn `oss:GetObject` hoặc action được phép.

## 13. ACK RRSA: cấu hình webhook, ServiceAccount và token injection

### 13.1. Quy trình theo docs

1. Bật **RRSA OIDC** tại ACK Cluster Information → Security and Auditing.
2. Ghi **OIDC issuer URL** và **OIDC provider ARN**.
3. Tạo RAM role tin OIDC IdP của cluster và `oidc:sub` ServiceAccount cụ thể.
4. Gắn policy hẹp vào role.
5. Cài **`ack-pod-identity-webhook`** nếu dùng auto injection.
6. Bật namespace label `pod-identity.alibabacloud.com/injection: "on"`.
7. Tạo ServiceAccount annotation `pod-identity.alibabacloud.com/role-name`.
8. Deploy Pod/Deployment với đúng `serviceAccountName`, xác minh env/token file.

### 13.2. Manifest ServiceAccount cho lab

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-test
  labels:
    pod-identity.alibabacloud.com/injection: "on"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-sa
  namespace: commerce-test
  annotations:
    pod-identity.alibabacloud.com/role-name: orders-oss-reader
```

### 13.3. Manifest Deployment mẫu

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: commerce-test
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
      serviceAccountName: orders-sa
      containers:
        - name: app
          image: <APPROVED_ACR_IMAGE_DIGEST>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
```

Đây là **manifest học tập**, không phải production-hardened Deployment. Cần image digest thật, CPU/memory limits, non-root securityContext, NetworkPolicy, graceful shutdown, logging không lộ secrets, probes và disruption budget.

### 13.4. Biến env do webhook inject

| Tên | Ý nghĩa |
|---|---|
`ALIBABA_CLOUD_ROLE_ARN` | Target role ARN |
`ALIBABA_CLOUD_OIDC_PROVIDER_ARN` | OIDC IdP ARN |
`ALIBABA_CLOUD_OIDC_TOKEN_FILE` | Projected OIDC JWT path |
`ALIBABA_CLOUD_STS_ENDPOINT` | STS endpoint có thể là VPC endpoint |
`ALIBABA_CLOUD_STS_REGION` | STS region |
`ALIBABA_CLOUD_VPC_ENDPOINT_ENABLED` | Tùy chọn VPC access |

OIDC JWT file là **credential để trao đổi STS**, dù không phải Alibaba AK. Không log nội dung JWT, không copy sang ConfigMap hoặc environment static; ACK tự rotate file và SDK cần đọc token **hiện hành** mỗi lần authentication.

### 13.5. Không fallback sang node role trong ACK

Nếu thiếu OIDC vars, default credential chain có thể tiếp tục tìm file profile hoặc ECS metadata. Điều này nguy hiểm vì service có thể chạy dưới **node role quyền rộng**. Để fail closed:

- Không đóng gói AK hoặc `~/.aliyun/config.json` vào image.
- Kiểm đủ OIDC vars và token file.
- Dùng **explicit OIDC provider** hoặc tắt metadata fallback qua `ALIBABA_CLOUD_ECS_METADATA_DISABLED=true`.
- Negative test: Pod khác ServiceAccount không được truy cập bucket role của `orders-sa`.

## 14. Java Credentials SDK với `oidc_role_arn`

### 14.1. Explicit provider cho ACK

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

public final class RrsaCredentialFactory {
    private RrsaCredentialFactory() {}

    public static Client createForAck() throws Exception {
        Config cfg = new Config();
        cfg.setType("oidc_role_arn");
        cfg.setRoleArn(requireEnv("ALIBABA_CLOUD_ROLE_ARN"));
        cfg.setOidcProviderArn(requireEnv(
                "ALIBABA_CLOUD_OIDC_PROVIDER_ARN"));
        cfg.setOidcTokenFilePath(requireEnv(
                "ALIBABA_CLOUD_OIDC_TOKEN_FILE"));
        cfg.setRoleSessionName("orders-sandbox-rrsa");
        cfg.setRoleSessionExpiration(3600);
        return new Client(cfg);
    }

    private static String requireEnv(String key) {
        String v = System.getenv(key);
        if (v == null || v.isBlank()) {
            throw new IllegalStateException(
                "Required identity configuration is missing: " + key);
        }
        return v;
    }
}
```

Provider này **không cần long-lived AK**. Kết hợp với product SDK:

```java
com.aliyun.credentials.Client provider =
    RrsaCredentialFactory.createForAck();
com.aliyun.teaopenapi.models.Config cfg =
    new com.aliyun.teaopenapi.models.Config();
cfg.setEndpoint("<APPROVED_OPENAPI_ENDPOINT>");
cfg.setCredential(provider);
// Khởi tạo đúng generated product Client; reuse singleton ở Spring Boot.
```

Đoạn thứ hai là **fragment**, phải bổ sung endpoint/product SDK thật. Tham số session expiration phải nằm trong giới hạn role. Với ACK đã injection đúng, có thể dùng `new com.aliyun.credentials.Client()` của default chain; tuy nhiên phải tránh AK/profile shadowing.

### 14.2. Ba loại token không thay thế nhau

| Token | Bên phát hành | Dùng để |
|---|---|---|
ServiceAccount OIDC JWT | ACK token projector | STS AssumeRoleWithOIDC |
STS AK/Secret/SecurityToken | Alibaba STS | Ký Alibaba OpenAPI |
Kubernetes API ServiceAccount token | Kubernetes API server | K8s API theo RBAC |

Không dùng K8s/OIDC JWT để ký trực tiếp `ecs:DescribeRegions`. App phải dùng provider trao đổi OIDC thành STS credential rồi gửi OpenAPI.

## 15. AssumeRole và cross-account role chaining

### 15.1. Khi nào cần AssumeRole thay vì instance role trực tiếp?

- CI/CD từ account A cần deploy vào account B nhưng không muốn giữ AK của B.
- Developer cần nâng quyền có thời hạn trong một account thông qua role-based SSO.
- Java service trên ECS account A cần đọc OSS bucket ở account B.
- Automation cần session policy hẹp cho một batch job.
- Workload external không có ECS/RRSA nhưng có nguồn identity để assume role.

### 15.2. Cross-account flow

```mermaid
flowchart LR
    APP["ECS Workload Account A"]
    RA["Instance role A STS"]
    STS["STS AssumeRole target B"]
    RB["Target role B STS"]
    OSS["OSS Account B"]
    TRUST["Target role B trusts role A ARN"]
    APP --> RA --> STS
    TRUST --> STS
    STS --> RB --> OSS
```

Checklist:

1. Role A có `sts:AssumeRole` trên **ARN role B cụ thể**.
2. Role B trust policy cho phép **role A ARN**, không tin toàn account nếu không cần.
3. Role B permission chỉ cho phép API/resource cần thiết.
4. Session policy có thể thu hẹp hơn nữa, không mở rộng quyền.
5. Product client dùng **role B STS provider** được auto-renew khi cần.
6. ActionTrail ghi rõ session name/source role; xét external ID với third-party integrations.

### 15.3. Credential source dùng AK: `ram_role_arn`

```java
import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

Config cfg = new Config();
cfg.setType("ram_role_arn");
cfg.setAccessKeyId(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_ID"));
cfg.setAccessKeySecret(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET"));
cfg.setRoleArn(System.getenv("ALIBABA_CLOUD_ROLE_ARN"));
cfg.setRoleSessionName("shop-lab-assume-role");
cfg.setRoleSessionExpiration(3600);
Client provider = new Client(cfg);
// Provider dùng source AK để AssumeRole và renew STS.
```

**Chỉ là mẫu chuyển tiếp:** source vẫn có RAM user AK trong environment. Không dùng root AK; ưu tiên role-based SSO/ECS/ACK để loại bỏ permanent AK khi có thể.

### 15.4. Chaining không cần AK dài hạn

Theo tài liệu Credentials Java V2.0, shared profile `config.json` có **`ChainableRamRoleArn`** và `source_profile`, cho phép nguồn là instance role/ECS hoặc OIDC rồi assume target role. Cấu trúc minh họa:

```json
{
  "current": "target-reader",
  "profiles": [
    {
      "name": "source-ecs",
      "mode": "EcsRamRole",
      "ram_role_name": "shop-source-instance-role"
    },
    {
      "name": "target-reader",
      "mode": "ChainableRamRoleArn",
      "source_profile": "source-ecs",
      "ram_role_arn": "acs:ram::<TARGET_ACCOUNT_ID>:role/shop-report-reader",
      "ram_session_name": "shop-lab-report-reader",
      "expired_seconds": 3600
    }
  ]
}
```

Không commit profile chứa **AccessKey** hoặc STS secrets vào Git, không đưa `~/.aliyun/config.json` từ laptop vào image. Nếu production dùng profile chain có ECS metadata, vẫn cần IMDSv2 required, SDK đủ mới và security review.

### 15.5. Limits của role chaining

Chaining tạo thêm trust boundaries, overhead, và có các ràng buộc session duration/quota tùy STS/role model. Không mặc định `DurationSeconds=43200` luôn được chấp nhận trong chain; đọc STS docs đúng trường hợp. Cân nhắc direct role trust thay vì ba lần assume role nếu không có yêu cầu tổ chức.

## 16. Credentials URI và external token broker

### 16.1. Khi ứng dụng không chạy trên ECS/ACK

Một workload on-prem có thể dùng **credential broker** do tổ chức quản lý. Alibaba Cloud Credentials hỗ trợ `credentials_uri`, provider gọi một HTTP(S) endpoint có contract trả temporary credentials và cache/renew chúng.

```json
{
  "Code": "Success",
  "AccessKeyId": "STS.REDACTED_EXAMPLE",
  "AccessKeySecret": "REDACTED",
  "SecurityToken": "REDACTED",
  "Expiration": "2026-12-01T00:00:00Z"
}
```

### 16.2. Java config mẫu

```java
com.aliyun.credentials.models.Config cfg =
    new com.aliyun.credentials.models.Config();
cfg.setType("credentials_uri");
cfg.setCredentialsUri(System.getenv("ALIBABA_CLOUD_CREDENTIALS_URI"));
com.aliyun.credentials.Client provider =
    new com.aliyun.credentials.Client(cfg);
```

### 16.3. Rủi ro broker/token proxy

Endpoint này trả **AK secret + security token** nên phải được bảo vệ nghiêm ngặt:

- Không lấy URI từ untrusted client input, tránh SSRF/credential exfiltration.
- Dùng mạng private, TLS certificate validation, workload auth/mTLS nếu hỗ trợ.
- Server broker phải kiểm **caller identity**, mapping tenant → role và scope.
- Ghi audit issuance/expiration metadata, không ghi credential values.
- Giới hạn request rate, có monitoring và escalation khi broker unavailable.
- Không trả credentials của role admin chỉ vì caller có thể truy cập URL.

## 17. Cơ chế tự làm mới (auto-refresh) trong Java Credentials

### 17.1. Cache do provider giữ

Theo tài liệu **21/06/2026**, `ram_role_arn`, `ecs_ram_role`, `oidc_role_arn` và `credentials_uri` hỗ trợ tự refresh:

1. Lần đầu `getCredential()`, provider lấy STS credential từ nguồn.
2. Provider cache bộ credential và `Expiration`.
3. Các lần sau cùng client instance có thể dùng cache mà không gọi STS/IMDS lại.
4. Khi credential hết hạn, provider lấy credential mới và cập nhật cache.
5. Riêng **`ecs_ram_role`** được docs mô tả chủ động refresh trước **15 phút** so với expiration.

```mermaid
flowchart TD
    REQ["Product SDK needs credentials"]
    CACHE{"Cached credential valid?"}
    USE["Sign with cached credential"]
    REF["Fetch from IMDS / STS / URI"]
    OK{"Refresh succeeded?"}
    SAVE["Cache new STS and expiration"]
    ERR["Bounded error path, no insecure fallback"]
    REQ --> CACHE
    CACHE -- Yes --> USE
    CACHE -- No --> REF
    REF --> OK
    OK -- Yes --> SAVE --> USE
    OK -- No --> ERR
```

### 17.2. Không lấy quy tắc 15 phút gắn vào mọi provider

Tài liệu nêu **ecs_ram_role** chủ động refresh trước 15 phút. Không kết luận `ram_role_arn`/`oidc_role_arn` dùng cùng ngưỡng hoặc cùng scheduler; behavior tùy SDK/phiên bản. Cần test refresh qua vòng đời thực và theo dõi logs/STS errors.

### 17.3. Dùng singleton và không rebuild client mỗi request

```java
// Fragment Spring Boot @Configuration class; bổ sung imports khi dùng thật.
@Bean
com.aliyun.credentials.Client credentialsForEcs() throws Exception {
    com.aliyun.credentials.models.Config cfg =
        new com.aliyun.credentials.models.Config();
    cfg.setType("ecs_ram_role");
    cfg.setDisableIMDSv1(true);
    return new com.aliyun.credentials.Client(cfg);
}
```

Một product OpenAPI client tham chiếu provider bean trong `setCredential`. Nếu ứng dụng cần hai roles, tạo **hai providers rõ scope** chứ không mutate cùng provider giữa các request threads.

### 17.4. Timeline minh họa

```text
AssumeRole duration: 3.600 s.

T+0:      Cache empty -> provider fetches session A.
T+300:    Reuse session A.
T+3600+:  Session A expired -> provider fetches session B when needed.
T+3900:   Session B still valid -> reuse B.

Note: ECS provider có thể proactively refresh sớm.
Timeline chỉ để hiểu vòng đời, không phải scheduler contract.
```

Không đo refresh bằng cách in toàn bộ AK secret và token ra log. Chỉ ghi **credential acquisition outcome**, role identity metadata nếu cho phép, expiration/age, request ID và OpenAPI success. Trong CI có thể dùng mock provider hoặc sandbox audit STS calls.

### 17.5. Gọi STS mỗi request vừa tốn vừa rủi ro

Nếu service có 1.000 API calls/s và mỗi call tự AssumeRole mới, trong 3.600 giây sẽ có **3,6 triệu STS calls** theo phép nhân thô. Cách này tăng latency, sessions, quota usage và throttling, trong khi một shared provider cache có thể dùng cùng credential cho nhiều requests trong thời hạn cho phép.

### 17.6. Không tự viết một timer thay SDK khi không cần

Timer tự làm cần giải quyết clock skew, race conditions, stale values, retry storm, refresh lock, atomic update của bộ ba AK/secret/token và STS outages. Ưu tiên provider chính thức; tự viết chỉ khi tích hợp không được hỗ trợ và đã có unit tests/integration/observability.

## 18. Concurrency, STS outages và session lifetimes trong Spring Boot

### 18.1. Nhiều request threads cùng gặp expiration

Nếu 200 servlet threads cùng tạo `new Client()` và xin STS, sẽ có nhiều requests đồng thời không cần thiết. Dùng singleton Credentials provider/product client để tận dụng cache. Mỗi process giữ một provider, nhưng **200 ACK Pods** vẫn có nhiều caches; rolling deployment/maxSurge, backoff và quota management giúp giảm burst lúc startup.

### 18.2. Clock skew và UTC

Token expiration và request signature có thể fail khi clock ECS/Pod lệch thời gian. Đảm bảo đồng bộ NTP; kiểm `Instant.now()`/UTC khi đọc `Expiration`. Không so sánh token expiry theo múi giờ trình duyệt; không tự gia hạn STS bằng cách sửa system clock.

### 18.3. STS endpoint và mạng VPC

ACK RRSA thường inject `ALIBABA_CLOUD_STS_ENDPOINT=sts-vpc.<region>.aliyuncs.com`. Cần kiểm:

- Private STS endpoint đúng region/edition được hỗ trợ.
- VPC DNS, route, NACL/SG, HTTPS 443; TLS certificate trust.
- SDK version có đọc endpoint env hay phải đặt `STSEndpoint` explicitly.
- Các proxy không đánh cắp HTTP headers/bodies chứa STS request/response.

**Metadata endpoint 100.100.100.200 không phải STS API endpoint**. Không thay thế hostname STS bằng IP metadata trong Java config.

### 18.4. Timeout/retry không được lấn át business SLO

Ví dụ một request GET OSS có deadline 3 giây, nhưng credential provider chờ STS 10 giây lúc token expired. Tình huống đó cần bounded timeout/bulkhead và graceful 503/ retry ở request layer; không để client threads treo vô thời hạn. Credential refresh errors và OSS permission denials **không cùng chiến lược retry**.

### 18.5. Sau khi role bị revoke

Provider có thể còn cache credential session cũ. Việc thay role policy có hiệu lực theo authorization pipeline; không coi cache tồn tại là quyền vẫn còn. Khi thu hồi khẩn cấp, kiểm resource access thật bằng controlled negative test và ActionTrail, đồng thời invalidate/disable role/policy theo incident response; không chờ tự refresh để xem là đã an toàn.

## 19. Khi nào cấp STS cho browser/mobile thay vì server Java?

### 19.1. Không nhúng permanent AK vào client bên ngoài

Ứng dụng mobile/web có thể upload ảnh trực tiếp lên OSS. Cấp **RAM user AK dài hạn** vào JavaScript/mobile APK là nguy hiểm: người dùng có thể trích xuất binary/bundle hoặc network payload.

Giải pháp phổ biến:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser/Mobile
    participant API as Spring Boot Identity Backend
    participant STS as Alibaba STS
    participant OSS as OSS Bucket
    B->>API: Authenticated request for upload scope
    API->>API: Authenticate user, authorize object key
    API->>STS: Assume narrow upload role / session policy
    STS-->>API: Temporary scoped STS credentials
    API-->>B: Scoped temporary credential / upload policy
    B->>OSS: Upload object with STS or signed URL
    OSS-->>B: Upload status
```

Backend cần chỉ cấp quyền cho **bucket/prefix/key đã xác minh người dùng có quyền**, thời gian sống ngắn, kích thước/content type constraints nếu sản phẩm/luồng hỗ trợ, và anti-abuse rate limit. Đừng phát một token có `oss:*` toàn bucket cho mọi tài khoản chỉ để tránh viết authorization.

### 19.2. STS vs presigned URL

| Phương án | Khi phù hợp | Rủi ro cần kiểm |
|---|---|---|
Temporary STS credentials | Client cần gọi nhiều OSS operations trong scope | Cấp quá nhiều actions/prefix |
Short-lived presigned URL | Một PUT/GET cụ thể | URL leak, replay trong TTL, content constraints |
Backend proxy upload | Cần kiểm nội dung/pháp lý trực tiếp | Băng thông/backend CPU/cost |

**STS token không nên trả cho client theo cách cho phép tùy ý chọn RoleArn/Policy**. Backend phải tạo/pin policy server-side dựa trên quyền đã được xác minh. Nếu người dùng yêu cầu cấp role admin, phải từ chối ở application layer.

### 19.3. Vì sao không dùng ECS role credential nguyên trạng cho browser?

ECS instance role có thể có quyền cho cả service. Nếu backend đọc raw metadata và trả toàn bộ STS credential của instance role cho browser, client có thể dùng các quyền nội bộ không dành cho người dùng cuối. Thay vào đó dùng role dành riêng cho upload hoặc **backend-generated presigned URL** dựa trên authorization cụ thể.

### 19.4. Token refresh phía client khác refresh backend

Java backend provider có thể tự renew role credential để gọi STS/OpenAPI trong nhiều giờ. **Mobile/browser** không tự sử dụng cùng source identity này; khi STS client-side hết hạn, phải quay lại backend đã xác thực để được cấp token/upload URL mới. Không để client tự lưu long-lived AK dùng gọi STS.

## 20. Session permissions, role trust và resource policy: điều tra theo từng lớp

### 20.1. Ba giai đoạn có thể bị chặn

```mermaid
flowchart TD
    START["Java needs OpenAPI access"]
    SOURCE{"Identity source available?"}
    TRUST{"STS AssumeRole/trust succeeds?"}
    RESOURCE{"Product API permission allowed?"}
    OK["OpenAPI success"]
    A["IMDS/OIDC/profile/credential URI issue"]
    B["Caller sts:AssumeRole / trust / issuer mismatch"]
    C["Role policy / session policy / bucket policy / resource"]
    START --> SOURCE
    SOURCE -- No --> A
    SOURCE -- Yes --> TRUST
    TRUST -- No --> B
    TRUST -- Yes --> RESOURCE
    RESOURCE -- No --> C
    RESOURCE -- Yes --> OK
```

### 20.2. STS Assumption thành công nhưng OSS AccessDenied

Đây **không phải credential refresh failure**. Kiểm:

- Role có action `oss:GetObject` đúng Resource ARN?
- Bucket/Object Policy có explicit deny hoặc policy khác?
- Session policy `Policy` của AssumeRole có cắt mất quyền?
- Key/prefix hoặc region/bucket có bị nhập sai?
- Bucket ownership/cross-account resource boundaries có ràng buộc?
- STS session có đúng target role hay bị default chain chọn nhầm identity?

Không cấp `AdministratorAccess` để “sửa nhanh” khi một prefix ACL sai.

### 20.3. STS AssumeRole AccessDenied

Kiểm đồng thời **source role/user identity policy** có `sts:AssumeRole` trên đúng target role và **target trust policy** có đúng principal ARN. Với OIDC RRSA, kiểm issuer/audience/subject/service account namespace và JWT file; external identity không cần cấp một RAM-user identity policy như trường hợp AssumeRole RAM-to-RAM.

### 20.4. Độ dài token không cố định

Tài liệu RAM FAQ 2026 nêu `SecurityToken` không có max length cố định để app tự đoán. Không định nghĩa cột DB `VARCHAR(256)` cho STS token rồi truncate. **Không lưu STS token vào RDS** trừ khi workflow credential broker đặc biệt đã được security phê duyệt; nếu phải lưu, dùng encryption, TTL, access audit và tránh plaintext logs.

## 21. Hệ thống quan sát cho credential acquisition và refresh

### 21.1. Những metrics cần theo dõi

| Metric / tín hiệu | Mục đích | Tránh |
|---|---|---|
`credential_acquisition_success_total` | Có lấy STS được không | Không gắn full token làm label |
`credential_refresh_failure_total` | Lỗi renew theo provider | Không ghi AK secret |
`credential_time_to_expiry_seconds` | Còn bao lâu trước expiry | Không alert theo timezone sai |
`sts_assume_role_latency_ms` | STS network/authorization latency | Không log request body token |
`sts_throttling_count` | Hạn mức STS khi rollout/burst | Không retry không giới hạn |
`imds_v2_error_count` | ECS metadata unavailable | Không tự fallback IMDSv1 |
`oidc_token_file_read_error_total` | ACK injection/permission/rotation issue | Không log OIDC JWT |
`openapi_403_count` | Role/session/resource policy deny | Không trộn với STS timeout |
`openapi_5xx_or_network_timeout` | API service/connectivity issue | Không xem là access denied |
`wrong_identity_detected` | Default chain chọn nhầm principal | Không lộ principal data không cần thiết |

Tên metrics là **gợi ý instrumentation**, không phải các metrics có sẵn mặc định trong `credentials-java` hoặc CloudMonitor. Nếu SDK không expose refresh metrics trực tiếp, wrap operation boundaries/exception handling hoặc dùng dependency-level instrumentation **không chụp raw STS values**.

### 21.2. ActionTrail và STS session audit

Khi một RAM role được assume, **STS calls** và resource access có thể để lại audit records theo khả năng ActionTrail/region/service. Ghi:

- Role ARN/source account identity và session name.
- Target OpenAPI action, resource, timestamp, result/code và `RequestId`.
- Build SHA/image digest/Pod/instance ID để correlate.
- Những thay đổi trust policy, permission policy, role attachment, OIDC provider.
- Số lượng AssumeRole calls bất thường/role assumptions từ nguồn không mong muốn.

Không copy STS secret/token vào log dù được che một phần. **Log nguồn có thể là dữ liệu nhạy cảm**; phân quyền SLS/ActionTrail, retention và masking.

### 21.3. Health probe không nên phụ thuộc STS mỗi lần

Nếu `/actuator/health/readiness` gọi STS thật mỗi vài giây, hàng trăm pods sẽ tạo STS load lớn; khi STS outage ngắn, mọi Pods có thể bị loại khỏi Service, gây cascading failure dù cache credentials vẫn hợp lệ. Nên:

1. Liveness chỉ kiểm process, không gọi STS/OSS.
2. Readiness có chiến lược kết hợp local state + yêu cầu nghiệp vụ, không phải mọi external dependency đều phải UP từng probe.
3. Synthetic monitor chạy theo lịch phù hợp để kiểm credential renewal trên sandbox.
4. Alert độc lập cho refresh failures và time-to-expiry, không giữ secrets.

### 21.4. Mẫu structured log **không chứa credential**

```json
{
  "timestamp": "2026-11-29T08:00:00Z",
  "service": "orders-api",
  "environment": "lab",
  "provider_type": "oidc_role_arn",
  "role_alias": "orders-readonly",
  "operation": "ecs:DescribeRegions",
  "status": "success",
  "request_id": "synthetic-request-id",
  "credential_refresh_result": "not_logged_per_request"
}
```

Đây là log structure **minh họa**. Không gắn `SecurityToken`, raw credentials, OIDC JWT, signed request Authorization header, tokenized signed URLs hoặc query parameters chứa secrets.

## 22. Xử lý retry, expiration và lỗi đặc thù STS trong Java

### 22.1. Bảng lỗi theo lớp

| Triệu chứng | Tầng lỗi | Phân tích và hướng xử lý |
|---|---|---|
`unable to get credentials from any provider` | Default chain | Không có configured identity; kiểm env/profile/IMDS/OIDC |
`InvalidAccessKeyId.NotFound` | AccessKey/identity | AK stale/revoked, wrong ID/source |
`InvalidSecurityToken.Expired` | STS expiration | Tĩnh STS hoặc auto-refresh fail; kiểm provider/source |
`InvalidSecurityToken` | Signature/triple mismatch | Ba trường STS không từ một session, clock skew |
`NoPermission` khi AssumeRole | STS trust/caller policy | Kiểm cả source `sts:AssumeRole` và target trust |
`EntityNotExist.Role` / wrong ARN | RAM resource | Role ARN/account/role name sai |
`AccessDenied` sau STS thành công | Product API permission | Role/session policy/bucket ACL/resource |
ECS IMDS `403` | IMDSv2 required/metadata mode | Kiểm SDK version, token mode, no IMDSv1 fallback |
Metadata `404` cho role | Role name/attachment | ECS chưa attach role hoặc tên sai |
`Read timed out` khi OIDC STS | Network/proxy/endpoint | VPC DNS/HTTPS, NACL/SG, TLS |
OIDC `InvalidIdentityToken`/trust deny | RRSA | Issuer/aud/sub mismatch, stale projected token |
`Throttling`/`ServiceUnavailable` | STS/OpenAPI capacity | Bounded exponential backoff+jitter |
App chạy được laptop nhưng Pod 403 | Wrong provider/identity | Env AK shadows OIDC hoặc role policy của Pod khác |
Failed after scaling/redeploy | Stampede/STS quota | Reuse provider + rolling updates |
Root AK unexpectedly used | Credential shadowing | Static env/system properties/profile được ưu tiên |

Error codes cụ thể **có thể khác theo product và SDK version**. Dùng `RequestId` và error payload được mask để so với docs lỗi tương ứng, không mặc định mọi 403 có nguyên nhân giống nhau.

### 22.2. Retry policy phải phân loại

| Lỗi | Có nên retry? | Lý do |
|---|---|---|
STS timeout / transient 5xx | **Có**, bounded backoff/jitter | Có thể hồi phục |
STS Throttling | **Có**, theo Retry-After/backoff nếu có | Đừng gây retry storm |
Malformed RoleArn | **Không** cho tới khi sửa config | Lỗi permanent |
OIDC issuer/audience mismatch | **Không** cho tới khi sửa trust/token | Không được assume role |
OpenAPI `AccessDenied` | **Không** tự retry vô hạn | Thiếu permission/scope |
OpenAPI idempotent GET timeout | **Có thể**, hạn mức và deadline | Không có side effect |
OpenAPI create/update/delete timeout | **Cẩn thận** | Operation có thể đã thành công dù response mất |

### 22.3. Không tự assume role vô hạn trong exception handler

Anti-pattern:

```java
// KHÔNG NÊN: retry vô hạn và không phân loại lỗi.
while (true) {
    try {
        return callAlibabaApi();
    } catch (Exception ignored) {
        // Immediately retry: có thể bị AccessDenied vĩnh viễn.
    }
}
```

Nên:

- SDK provider quản lý credential refresh.
- OpenAPI retry đúng loại lỗi, **max attempts** và **overall timeout**.
- Bảo đảm operation idempotent hoặc có request idempotency token/`ClientToken` theo API supported.
- Giữ `RequestId` để xác minh outcome trước khi retry thay đổi tài nguyên.
- Trả lỗi có kiểm soát cho upstream, không lộ secrets.

### 22.4. Ví dụ error handling có phân loại (pseudocode)

```java
try {
    // call product SDK with provider (not static STS)
    invokeReadOnlyOperation();
} catch (Exception ex) {
    String code = extractAlibabaErrorCodeWithoutSecrets(ex);
    if (isTransientNetworkOrThrottling(code)) {
        // Bounded retry/backoff/jitter within deadline.
        scheduleLimitedRetry();
    } else if (isAuthOrPermissionError(code)) {
        // Fail closed; triage RAM/trust/provider identity.
        alertSecurityOrOperator();
    } else {
        throw ex;
    }
}
```

Đây là **pseudocode**, cần implement helpers, checked exception handling, metrics và SDK-specific exception parsing. Không copy nguyên fragment vào production và cho rằng đã có retry logic an toàn.

## 23. Bảo mật: từ metadata SSRF đến lộ OIDC/STS credentials

### 23.1. Các đường lộ bí mật dễ bị bỏ qua

- `System.out.println(credential)` hoặc log toàn bộ SDK Config.
- `exception.toString()` của wrapper tự viết chứa request headers.
- HTTP access logs ghi query string có presigned OSS URL.
- Actuator `/env`, `/configprops` hoặc debug endpoints public.
- `kubectl describe pod` lộ secret env vars trong một số cấu hình vận hành.
- OIDC token file bị mount vào sidecar/container không cần quyền.
- Docker image chứa `~/.aliyun/config.json` hoặc `application-prod.yml` có AccessKey.
- CI/CD artifact dumps, unit test reports, APM traces, SLS log retention rộng.
- SSRF chọc vào ECS metadata endpoint, rồi lấy STS của instance role.

### 23.2. Dùng Secrets Manager khi không còn lựa chọn workload identity

Nếu một legacy SDK bắt buộc cần permanent AK:

1. Dùng **RAM user AK** với least privilege (không dùng root).
2. Lưu trong **KMS Secrets Manager**/secret system, rotate có audit.
3. Không bake secrets vào image/IaC.
4. Hạn chế access IAM/network, monitor use và expiration/rotation.
5. Đặt kế hoạch migrate sang ECS role/RRSA/OIDC provider.

KMS bảo vệ storage/distribution tốt hơn file plaintext, nhưng **không tự biến permanent AK thành temporary STS**.

### 23.3. Policy design tối thiểu và cách đánh giá

| Nguyên tắc | Ví dụ |
|---|---|
Scoped action | `oss:GetObject`, không `oss:*` |
Scoped resource | Prefix bucket cụ thể |
Scoped trust | OIDC `sub` namespace/ServiceAccount cụ thể |
Short session | `DurationSeconds` đủ cho job, không kéo tối đa theo thói quen |
No static fallback | Explicit ECS/RRSA provider |
Separation of duty | Platform admin gắn role; app role chỉ dùng data APIs |
Transport security | STS/OpenAPI HTTPS, IMDSv2 |
Audit | STS sessions, role/policy changes, OpenAPI requests |
Rotation/revoke | Sẵn runbook khi lộ token/role |

### 23.4. Trust policy rộng nguy hiểm hơn tưởng tượng

Trust policy cho toàn bộ account hoặc không ràng buộc OIDC subject có thể cho nhiều principals assume role hơn dự kiến. Khi app role có `oss:DeleteObject` hoặc quản trị ECS/VPC, blast radius lớn. Review `Principal`, `Condition`, `ExternalId` và log AssumeRole changes; không chỉ xem permission policy của role.

### 23.5. Temporary credentials vẫn là credential thật

STS token dù hết hạn sau một giờ **vẫn cho phép action trong giờ đó**. Không công khai cho người ngoài, không gắn vào browser trừ scoped delegation được kiểm soát, không cho nhân viên gửi vào ticket/chat, không log STS pair “để tiện debug”.

## 24. Khi credentials bị lộ: kế hoạch ứng phó

### 24.1. Ưu tiên khoanh vùng

1. Xác định loại credential lộ: **RAM user AK**, **STS session**, **OIDC JWT**, hay **IMDS metadata token**.
2. Ghi thời điểm, source workload, assumed role/session, resources có thể truy cập, không sao chép token vào incident notes.
3. Giới hạn phạm vi permissions và revoke theo cơ chế RAM được hỗ trợ; với nghi lộ STS, có thể cần **remove/detach role policies**, vô hiệu hóa role hoặc hành động theo FAQ để khiến active sessions mất quyền.
4. Thay/fix nguồn lộ (repo, debug endpoint, token file mount, CI secrets, SSRF).
5. Kiểm ActionTrail/OSS/ECS API access logs và bất thường theo session/time.
6. Rotate permanent AK nếu liên quan và xóa cache/log artifacts chứa secret theo chính sách.
7. Restore quyền có kiểm soát qua role/policy đã được security review, tránh phá production ngoài kế hoạch.
8. Test lại IMDSv2/RRSA trust và negative access từ workload khác.

### 24.2. Vì sao “chờ một giờ” không phải incident response?

Role max session và STS TTL có thể lên đến nhiều giờ tùy cấu hình; trước expiry attacker vẫn có thể hoạt động. Khi quyền role bị thay đổi, phải xác nhận **effective access đã bị thu hồi** bằng controlled tests và audit, không giả định Credential provider refresh bảo vệ trong lúc token cũ còn hiệu lực.

### 24.3. Nếu OIDC JWT bị lộ

JWT có thể bị dùng để xin STS trong thời hạn còn hợp lệ và trong phạm vi trust. Cần thu hẹp trust `oidc:sub`/`aud`, giới hạn token file ACL/volumes, rotate workload/service account và kiểm cluster OIDC IdP configuration. Không thay JWT bằng static AccessKey để “chữa nhanh”.

## 25. Chi phí, quota và availability của STS/SDK

### 25.1. RAM/STS là control plane, chi phí đến từ cả workload

Thông thường điều quan trọng hơn một mức phí gọi STS cố định là:

- **STS API quota/throttling** khi hàng trăm Pods đồng loạt renew.
- **ECS/ACK compute** cho Java processes và networking.
- **OpenAPI product request quotas/fees** theo ECS, OSS, RDS, etc.
- **ActionTrail/SLS/ARMS** lưu audit/traces/metrics.
- **Private endpoint, NAT/Internet egress** theo network topology.
- **KMS Secrets Manager** nếu tổ chức dùng secret broker.

Không mặc định mọi STS call tính phí, hoặc mọi OpenAPI call miễn phí; kiểm bảng giá hiện hành từng product/region. Dùng provider cache giúp giảm STS load/quota/latency, không có nghĩa hoàn toàn bỏ mọi API costs.

### 25.2. Một phép tính “refresh storm”

```text
200 Pods × 1 credential refresh per hour = 200 calls/hour
  (mô hình gần đúng; chưa tính retry, rebalances, role chaining).

Nếu mỗi HTTP request lại assume role:
  200 Pods × 50 req/s/Pod × 3600 s
  = 36.000.000 STS calls/hour.
```

Con số minh họa cho thấy lợi ích của cache; **không phải** dự báo STS billing/quota của Alibaba Cloud. Với 200 Pods, each source role/chain may need multiple STS calls. Tổ chức cần kiểm regional STS quotas và behavior khi burst.

### 25.3. Availability và cached credentials

Khi STS unavailable trong thời gian ngắn:

- Một credential vẫn còn valid có thể tiếp tục dùng được cho product API tùy provider/cache.
- Khi hết hạn, renew thất bại thì OpenAPI requests có thể fail.
- Không được tự nới TTL hoặc bỏ `SecurityToken` để ký request.
- Có thể giảm blast radius bằng staggered rollouts, backoff/jitter và tránh health probes gọi STS quá dày.
- Chọn VPC STS endpoint theo region và test DNS/network/credential retry tại chỗ.

### 25.4. Role session quá ngắn cũng có trade-off

15 phút có thể phù hợp một batch job cần giảm risk, nhưng với service có hàng nghìn replicas và refresh không tối ưu, STS load tăng. Chọn duration theo **risk, quota, workload latency, role permissions, revoke model**, không đặt ngắn nhất mọi tình huống.

## 26. CI/CD, môi trường và kiểm soát danh tính qua bản phát hành

### 26.1. Dev/staging/prod nên dùng identities khác nhau

| Môi trường | Credential source | Guardrail |
|---|---|---|
Developer local | SSO/CloudSSO + temporary role | Không export root AK, không giữ STS trong Git |
CI build | Workload federation/short-lived role từ CI runner | Build artifacts không chứa credentials |
Staging ECS | Instance RAM role staging | Chỉ đọc/ghi bucket staging |
Staging ACK | RRSA role namespace staging | `oidc:sub` chỉ đúng service account staging |
Production ECS | Instance role production | IMDSv2 required, no static fallback |
Production ACK | RRSA role production | Separate trust, namespace, explicit permission |
Incident tooling | Break-glass role với approval/MFA | Audit/expiry/scope nhỏ nhất |

**Không dùng production role trong integration test** chỉ vì staging bị thiếu API permission. Những lệnh debug quyền cao chạy bằng identity tách biệt, có audit, không nằm trong Java app image.

### 26.2. Pipeline nên có những gates nào?

```mermaid
flowchart TB
    SRC["Git commit / PR"]
    DEP["Pinned Credentials SDK + product SDK versions"]
    SCAN["SBOM + secrets/CVE scan"]
    UNIT["Provider config / policy unit tests"]
    IT["STS + OpenAPI integration sandbox"]
    IMG["Immutable ECS/ACK image with no AK"]
    STAGE["Staging role / trust / identity verification"]
    DRILL["Expiry / auth deny / outage negative tests"]
    CANARY["Production canary + ActionTrail/metrics"]
    SRC --> DEP --> SCAN --> UNIT --> IT --> IMG --> STAGE --> DRILL --> CANARY
```

### 26.3. Kiểm tra không có static AK trong artifacts

- SAST/secret scanning trên source và build outputs.
- Kiểm Docker image layers, `application*.yml`, Jenkins/GitHub Actions logs.
- Không copy `~/.aliyun/config.json`, shell history hay token files vào image.
- Thử startup ở staging với **không có** `ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET`.
- Ghi provider type và expected role ARN (metadata có kiểm), không dump token.
- Đảm bảo deployment templates không thể inject root AK thông qua secret mount chung.

### 26.4. Thay policy hoặc role trong canary

Khi đổi application from static AK to RRSA:

1. Tạo RAM role quyền tương đương nhưng **scope hẹp**.
2. Bật RRSA cluster và tạo ServiceAccount/trust.
3. Deploy **một Pod canary** không có static AK env, kiểm STS identity/OSS permission.
4. Kiểm với consumer thuộc service khác: bị deny đúng resource.
5. Theo dõi 403/refresh error/STS rate trước mở traffic.
6. Rollout dần, giữ rollback rõ nhưng **không rollback sang secret bị lộ**.
7. Sau chuyển, revoke/remove static AK cũ theo change plan, verify logs.

### 26.5. Rollback metadata IMDSv2

Đổi ECS metadata mode từ optional sang required có thể làm client SDK cũ không fetch được credentials. Trước khi áp required:

- Inventory phiên bản `credentials-java`, SDK V1.0 và Cloud Assistant/boot agents.
- Dùng `credentials-java >= 0.3.10` để có IMDSv2.
- Test ECS staging với required mode và `disableIMDSv1=true`.
- Kiểm startup, credential renew và tất cả processes/agents dùng metadata.
- Lên kế hoạch rollback được phê duyệt khi production có SDK chưa tương thích; **không chọn IMDSv1 làm mặc định lâu dài**.

## 27. Lab A – Spring Boot Java V2 trên ECS với instance RAM role

Đây là **bài thực hành** thứ nhất, tập trung chứng minh credential được cấp và làm mới ngay trong ECS mà không cần AccessKey dài hạn. Bài thực hành thứ hai ở mục 28 dùng ACK RRSA/OIDC để so sánh hai nguồn workload identity.

### 27.1. Mục tiêu

Một **ECS test** trong Alibaba Cloud VPC gọi read-only **ECS DescribeRegions** bằng Credentials Java **`ecs_ram_role`**. Không đặt AccessKey trong code/env/profile. Kiểm một OpenAPI call ngay sau startup và thêm một call sau khi credential đã qua renewal boundary; không xuất token ra logs.

**Chỉ sử dụng sandbox/account có quyền; không attach role mới hoặc sửa metadata access mode trên production ECS.**

### 27.2. Resource chuẩn bị

| Resource | Cấu hình lab | Điều cấm |
|---|---|---|
ECS test | Linux, JDK 17+, VPC private | Không dùng instance chung |
RAM role | `ecs-lab-describe-regions`, trusted ECS service | Không gán AdministratorAccess |
Role permission | `ecs:DescribeRegions` theo policy supported | Không dùng `ecs:*` |
IMDS | **Security Hardening Mode** | Không fallback IMDSv1 |
Java | `credentials-java >= 0.3.10`, ECS V2 SDK | Không hardcode AK |
Network | Đến ECS OpenAPI endpoint theo region | Không mở public 8080 không cần thiết |
Logging | RequestId/status, expiration nếu kiểm được | Không ghi STS token/AK secret |
Budget | ECS runtime quota/tag/cleanup | Không để instance chạy vô hạn |

### 27.3. Bước 1 – tạo role và attach

1. Tạo role với **ECS trusted principal**.
2. Attach policy hẹp `ecs:DescribeRegions` (kiểm policy format và resource scope theo ECS RAM).
3. Gắn role lên đúng ECS test bằng ECS Console. Xác minh instance role attachment.
4. Bật metadata **required IMDSv2**, kiểm OS/SDK support.
5. Dùng operator identity riêng có quyền `ram:PassRole` đúng role ARN.

### 27.4. Bước 2 – code + dependencies

Tạo Spring Boot/Java test project có **ECS product SDK V2.0**, `credentials-java` và `tea-openapi`. Dùng **`EcsRoleCredentialFactory`** ở mục 11 và `EcsReadOnlyDemo` ở mục 9. Cung cấp endpoint theo đúng region, ví dụ **`ecs.cn-hangzhou.aliyuncs.com`** chỉ khi lab thực sự nằm ở region đó và dịch vụ có endpoint tương ứng.

```text
Environment:
  ECS_OPENAPI_ENDPOINT=<approved-region-ecs-endpoint>
  ALIBABA_CLOUD_ECS_METADATA=ecs-lab-describe-regions
  ALIBABA_CLOUD_IMDSV1_DISABLED=true

Must NOT set:
  ALIBABA_CLOUD_ACCESS_KEY_ID
  ALIBABA_CLOUD_ACCESS_KEY_SECRET
  ALIBABA_CLOUD_SECURITY_TOKEN
```

### 27.5. Bước 3 – thực thi từ ECS

Trong **ECS lab** có Java/Maven Wrapper và network đã duyệt:

```bash
# Ví dụ lệnh trong project thực hành, không chạy trên workspace worker.
java -version
./mvnw -B -ntp clean verify
./mvnw -B -ntp exec:java -Dexec.mainClass=example.identitylab.EcsReadOnlyDemo
```

Lệnh Maven `exec:java` yêu cầu plugin/versions đúng trong project; nếu chưa cấu hình, có thể đóng gói và chạy jar bằng `java -jar` hoặc IDE đã được cấp phép. **Không coi đoạn source code fragment của tài liệu là một project runnable hoàn chỉnh**.

### 27.6. Bước 4 – xác minh automatic refresh

1. Gọi `DescribeRegions` lần đầu, lưu **status 200 và request ID**.
2. Duy trì **cùng JVM/provider instance**.
3. Sau một khoảng đủ kiểm renewal thực, gọi lại `DescribeRegions`.
4. Kiểm token validity qua **OpenAPI call success và event audit**; không in token/secret.
5. Với provider ECS, SDK có proactive refresh trước expiry 15 phút theo docs; **không cần chờ đúng 1 giờ trong hệ thống chấm tự động** nếu có mock clock/provider.
6. Nếu role/policy bị thu hồi trong sandbox, xác nhận permission deny và phục hồi đúng runbook.

### 27.7. Negative tests riêng ECS

| Test | Hành động an toàn | Kỳ vọng |
|---|---|---|
Không role attached | ECS test không có role, explicit provider | Credential acquisition fail |
Role không có `ecs:DescribeRegions` | Policy read-only khác, sandbox | STS fetch thành công nhưng API 403 |
`ALIBABA_CLOUD_IMDSV1_DISABLED=true` nhưng ECS không support v2 | Test isolated | Fail closed, không downgrade |
Wrong `ALIBABA_CLOUD_ECS_METADATA` | Role name không đúng | Metadata role fetch fail |
Accidental static AK env (không dùng secret thật) | Kiểm chain precedence bằng mock/test process | Explicit ECS provider không chọn static AK |
Mất metadata trong lab | Test network isolation có phê duyệt | Refresh fail/alert, không log credentials |
STS aging | SDK provider sống đủ lâu hoặc fake provider test | Không dùng stale STS snapshot |

**Không dùng ECS production để mô phỏng mất IMDS**; IP metadata có thể phục vụ nhiều agents khác trên instance.

## 28. Lab B – ACK RRSA để Java Pod đọc OpenAPI

### 28.1. Mục tiêu

Ứng dụng Java trên ACK test dùng **RRSA OIDC + `oidc_role_arn`** để gọi read-only Alibaba Cloud OpenAPI. Một Pod khác dùng ServiceAccount khác **không được** quyền đó.

### 28.2. Chuẩn bị

- ACK test cluster hỗ trợ RRSA; version và addon theo docs.
- Namespace `commerce-test`, ServiceAccount `orders-sa`.
- RAM role `orders-oss-reader` hoặc role test khác, permission hẹp.
- Role trust khớp `oidc:iss`, `oidc:aud` và `oidc:sub=system:serviceaccount:commerce-test:orders-sa`.
- Webhook injection hoặc projected token mount thủ công đúng docs.
- Java app dùng `RrsaCredentialFactory`, product SDK V2.0, **không static AK**.
- Token file path, STS endpoint và OpenAPI endpoint reachable từ Pod/VPC.

### 28.3. Các bước thực hiện

1. Enable RRSA OIDC và tạo trust role như mục 12.
2. Cài addon `ack-pod-identity-webhook` và labels/annotation như mục 13.
3. Deploy Java app test với `serviceAccountName: orders-sa`.
4. Dùng `kubectl get pod -o yaml` để kiểm **env names và volume mounts**, không in nội dung OIDC token.
5. Chạy một read-only API operation có role permission và ghi `RequestId`/status.
6. Chứng minh rằng việc **không đặt permanent AK** vẫn hoạt động.
7. Thử Pod khác với `default` hoặc ServiceAccount `viewer-sa`, xác minh không có permission tới resource.
8. Kiểm operator ActionTrail/session name, role trust update policy khi thay service account.
9. Kiểm app sau rolling update và credential lifecycle bằng test/timing theo quota.
10. Xóa workload lab và thu hồi **chỉ resource lab** khi hoàn thành; không xóa OIDC provider/role dùng chung production.

### 28.4. Negative test matrix ACK

| Tình huống | Kỳ vọng |
|---|---|
`ALIBABA_CLOUD_ROLE_ARN` trống, explicit OIDC factory | Startup fail fast |
JWT file không có/mount sai | Credential acquisition fail, không fallback |
Trust `oidc:sub` sai namespace | AssumeRoleWithOIDC bị deny |
Trust `oidc:aud` sai | OIDC token không được chấp nhận |
Role trust đúng, permission thiếu | STS success nhưng product API 403 |
Pod dùng ServiceAccount khác | Không được assume target role |
Static AK env vô tình tồn tại | Default chain có thể shadow OIDC; explicit OIDC tránh |
STS VPC endpoint unreachable | Renew may fail, bounded error/alert |
Projected token file bị copy thành string cố định | Sau JWT rotation, next AssumeRole có thể fail |
Provider bean được tạo mỗi request | Thừa credential fetch/quota; kiểm instrumentation |

### 28.5. Chấm kết quả

Lab đạt khi học viên có bằng chứng **role ARN/ServiceAccount mapping**, credentials provider type, OpenAPI success + controlled deny, đúng VPC trust/network, **không có raw token** trong logs, lifecycle test và cleanup. Chỉ chụp ảnh Pod Running là chưa đủ để kết luận RRSA và auto-refresh hoạt động.

## 29. Runbook: Java OpenAPI lỗi credential trên ECS/ACK

### 29.1. Cây chẩn đoán

```mermaid
flowchart TD
    A["Java OpenAPI request fails"]
    B{"Credential provider resolves?"}
    C["Check static chain, IMDS, OIDC file, profile, broker"]
    D{"STS assumption / metadata retrieval succeeds?"}
    E["Check trust, source sts:AssumeRole, token expiry, endpoint"]
    F{"Product API reachable?"}
    G["Check DNS/VPC/HTTPS/endpoint/timeouts"]
    H{"Product action allowed?"}
    I["Check role/session/resource/bucket policies and account"]
    J["Check response and RequestId, retries, business outcome"]
    A --> B
    B -- No --> C
    B -- Yes --> D
    D -- No --> E
    D -- Yes --> F
    F -- No --> G
    F -- Yes --> H
    H -- No --> I
    H -- Yes --> J
```

### 29.2. Trường hợp STS expired sau 1 giờ

1. Kiểm client dùng **`sts` static** hay **`ecs_ram_role`/`oidc_role_arn` dynamic**.
2. Kiểm app có **chụp `CredentialModel` lúc startup** rồi cấu hình AK fields tĩnh cho product SDK không.
3. Kiểm cùng Java Credentials client được reuse qua các requests.
4. Kiểm token expiry/refresh result **không log secrets**.
5. Kiểm STS endpoint, network, role trust, NTP.
6. Nếu provider dynamic nhưng renew fail, sửa nguồn identity/network thay vì restart liên tục che lỗi.

### 29.3. Trường hợp ACK Pod 403 nhưng ECS cùng VPC thành công

1. ACK Pod có RRSA vars/token file đủ chưa?
2. Pod `serviceAccountName` đúng không, trust `oidc:sub` đúng không?
3. Default chain có lấy static AK/shared config hoặc ECS metadata trước RRSA không?
4. Role ARN của Pod có policy đúng target resource không?
5. Nếu OpenAPI API AccessDenied, kiểm role/session/resource; nếu STS AssumeRoleWithOIDC deny, kiểm trust/OIDC.
6. Khi cần, cô lập một Pod test để kiểm deny; không tăng quyền node role.

### 29.4. Trường hợp ECS IMDSv2 403

1. ECS metadata đang `HttpTokens=required` hay optional?
2. SDK `credentials-java >=0.3.10`?
3. `setDisableIMDSv1(true)` và ECS config có tương thích?
4. Instance đã attach đúng role chưa?
5. App chạy trong ECS thật hay Docker/Pod local không tiếp cận IMDS?
6. Có proxy/host firewall/container networking chặn 100.100.100.200?
7. Không sửa bằng cách bật IMDSv1 trong production trừ rollback có phê duyệt và kế hoạch nâng SDK.

### 29.5. Trường hợp static AccessKey “tự nhiên” được dùng

1. Kiểm system properties và environment variables **theo tên, không in giá trị**.
2. Kiểm `~/.aliyun/config.json`/`ALIBABA_CLOUD_PROFILE` có tồn tại không.
3. Xác nhận provider code là explicit hay default chain.
4. Xác nhận runtime identity qua **STS get-caller-identity/ActionTrail** theo công cụ được phê duyệt.
5. Loại bỏ AK/profile thừa, rotate token bị lộ, redeploy có kiểm soát.
6. Bổ sung CI scanner/identity assertion, nhất là khi chuyển từ AK sang RRSA.

### 29.6. Trường hợp AssumeRole liên tài khoản bị NoPermission

Kiểm cả hai phía:

- Caller role A policy có `sts:AssumeRole` trên role B ARN?
- Role B trust có đúng caller A ARN, not root/all?
- ExternalId/conditions có khớp?
- Role B max session duration đủ với requested `DurationSeconds`?
- Target role permissions đủ cho product API sau khi assume?
- Resource policies/bucket ownership có deny?

Không gỡ trust conditions hoặc cấp `AdministratorAccess` chỉ để biến error thành success.

### 29.7. Trường hợp refresh storms khi rollout

Giảm số Pods rollout đồng loạt, dùng singleton provider và bounded retry/jitter. Kiểm STS request count/latency, network ACL/DNS, token issuance rates, GC/thread pools, image startup time. Không tăng RoleSessionExpiration vượt role max; cũng không chia một root AK cho tất cả để “giảm STS traffic”.

## 30. Checklist Go/No-Go trước production

| Hạng mục | GO khi | NO-GO khi |
|---|---|---|
Identity | ECS instance role hoặc ACK RRSA cụ thể | Root AK/static shared AK trong app |
Trust | ECS service/OIDC subject/caller ARN hẹp | Trust wildcard rộng không phê duyệt |
Permissions | Chỉ actions/resources cần thiết | `AdministratorAccess`, `oss:*` toàn buckets |
SDK | Credentials/provider và product SDK được pin | Hardcoded STS credential snapshot |
IMDS | IMDSv2 required, no v1 fallback | Legacy metadata token-free exposure |
OIDC | Token projection/injection/rotation hoạt động | OIDC vars thiếu, fallback node role |
Refresh | Test sau expiry hoặc via controlled mock | Chỉ test startup dưới 1 phút |
Network | HTTPS/private endpoints theo region | Untrusted STS URL/proxy |
Errors | 403 vs STS timeout/expired được phân loại | Retry vô hạn mọi lỗi |
Logging | Không có AK secret/security token/OIDC JWT | Credential dump trong SLS |
Audit | STS sessions, role/trust changes được theo dõi | Không biết role nào phát token |
CI | SBOM/secret scan/identity test | Image/profiles mang AK |
Rollback | Thay role/config mà không lộ secrets | Rollback về credential đã bị compromise |
Cost/quota | STS calls/Pods/cost/cleanup được dự toán | Mỗi HTTP request assume role |

**Go/No-Go không chỉ dựa trên một lời gọi `DescribeRegions` thành công.** Muốn chứng minh kiến trúc an toàn cần kiểm **đúng principal, permission scope, refresh khi token hết hạn và deny khi role không hợp lệ**.

## 31. Những nhầm lẫn phổ biến về RAM role, STS và Java credentials

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
“RAM role là một loại RAM user có AccessKey.” | Role **không có** long-lived AccessKey; trusted principal assume role để lấy STS. |
“Một RAM role có danh sách users là thành viên.” | Role có **trust policy** chứ không có members như RAM group. |
“STS token chỉ là một chuỗi SecurityToken.” | STS credential gồm **AK ID + AK secret + SecurityToken** và expiry. |
“STS token chính là IMDSv2 metadata access token.” | Token IMDSv2 dùng truy cập metadata; STS dùng ký OpenAPI. |
“OIDC JWT ký được Alibaba OpenAPI trực tiếp.” | OIDC JWT được trao đổi qua STS AssumeRoleWithOIDC. |
“Kubernetes ServiceAccount token luôn giống RRSA projected OIDC token.” | Token audience, file path và mục đích có thể khác. |
“Role trust policy cho phép đọc OSS objects.” | Trust chỉ quyết định được assume role; role policy cho phép OSS actions. |
“Role có OSS permission thì mọi RAM user đều assume được.” | Caller cũng cần trust và `sts:AssumeRole` nếu RAM-to-RAM. |
“AssumeRoleWithOIDC cần một RAM user AK có `sts:AssumeRole`.” | OIDC external principal được xác minh bằng IdP/JWT/trust; không cần RAM user AK. |
“Session policy Allow có thể cấp quyền rộng hơn role.” | Session policy chỉ **giới hạn/thu hẹp** role permissions. |
“STS phát session B thì session A lập tức bị vô hiệu.” | Nhiều STS sessions có thể cùng còn hiệu lực. |
“Role ARN và RoleSessionName là cùng một giá trị.” | ARN định danh role; session name giúp audit từng lần assume. |
“Session 12 giờ luôn dùng được chỉ cần truyền DurationSeconds.” | Bị giới hạn bởi role max session duration/chaining rules. |
“STS TTL tối thiểu 1 phút cho mọi AssumeRole.” | OpenAPI docs mặc định 3600, min **900 giây** cho AssumeRole. |
“Bật auto-refresh nghĩa không bao giờ lỗi vì token hết hạn.” | Source identity/STS/IMDS/OIDC/network có thể fail. |
“Credential type `sts` tự gọi lại STS khi expired.” | `sts` nhận bộ giá trị tĩnh; không có source để renew. |
“Một `CredentialModel` lấy tại startup tự động cập nhật các String của Config.” | Chụp snapshot rồi set AK fields sẽ trở thành tĩnh. |
“`setCredential(provider)` và `setAccessKeyId/Secret/Token` tương đương.” | Provider hỗ trợ dynamic resolution/cache; static fields không tự đổi. |
“Cứ gọi AssumeRole mỗi HTTP request để đảm bảo token luôn mới.” | Làm tăng latency/quota/throttling và số sessions; dùng cache provider. |
“Tạo Credentials Java client mỗi request không ảnh hưởng gì.” | Bỏ lợi ích reuse/cache, gây STS/IMDS load. |
“Mọi Credentials Java provider proactively refresh trước 15 phút.” | Docs chỉ nêu rõ **ecs_ram_role** proactive 15 phút. |
“JDK SDK V1.0 và V2.0 có cùng Config API.” | V1 dùng `DefaultAcsClient`; V2 dùng `teaopenapi Config` và generated SDK. |
“`credentials-java 0.2.10` đủ để enforce ECS IMDSv2.” | IMDSv2 Java docs yêu cầu **0.3.10+**. |
“Bật IMDSv2 trên ECS tự làm SDK không fallback v1.” | Nên đặt cả metadata **required** và `disableIMDSv1=true`. |
“Địa chỉ 100.100.100.200 là STS endpoint công khai.” | Là ECS **instance metadata** endpoint nội bộ. |
“Đọc metadata STS rồi trả cho browser là cách cấp token an toàn.” | Có thể lộ toàn bộ quyền instance role; dùng scoped role/presigned URL. |
“ECS một instance gắn được tùy ý nhiều role.” | ECS instance thường chỉ attach **một instance RAM role**. |
“App ECS chạy trên máy là tự có quyền OSS.” | Chỉ khi role được attach và policy grant đúng scope. |
“Mọi Pods ACK đều nên dùng ECS worker-node RAM role.” | Cần RRSA để tách role theo ServiceAccount/pod. |
“Gắn annotation role name là đủ nếu cluster chưa bật RRSA.” | Còn OIDC provider, webhook/projection, trust, env/file injection. |
“`oidc:sub` không cần thiết vì issuer đã được tin cậy.” | Subject constraint giúp chỉ đúng namespace/SA assume role. |
“`oidc:aud=sts.aliyuncs.com` là địa chỉ mạng phải gọi.” | Audience claim khác STS endpoint; có thể dùng STS VPC endpoint. |
“JWT file read một lần lúc startup đủ cho Pod chạy nhiều ngày.” | Projected JWT rotate; phải đọc file hiện hành khi authentication. |
“Pod thiếu OIDC env vars sẽ luôn fail thay vì dùng node role.” | Default chain có thể fallback tới profile/ECS metadata, gây shadowing. |
“Default chain luôn chọn OIDC trước env AK.” | System properties/env AK có **precedence cao hơn OIDC**. |
“Chạy app trên ECS có role nên static AK trong env không ảnh hưởng.” | Default chain chọn env AK **trước** instance role. |
“Có `~/.aliyun/config.json` sẽ không ảnh hưởng production.” | Shared profile được tìm **trước ECS metadata**. |
“Role B trust A là đủ cross-account AssumeRole.” | Source A còn phải có identity policy `sts:AssumeRole` trên B. |
“Role A có quyền đọc bucket B nên không cần role B.” | Cross-account resource policy/trust/identity cần thiết theo topology. |
“ExternalId là mật khẩu thay thế trusted role policy.” | Là guardrail bổ sung chống confused deputy. |
“Credentials URI không phải secret vì URL chỉ trả JSON.” | Response chứa **raw temporary credentials**, cần auth/network/TLS. |
“Một token hết hạn có thể gia hạn bằng cách sửa `Expiration`.” | Expiry do STS phát và server kiểm, không do app quyết định. |
“Clock skew không ảnh hưởng STS/OpenAPI request.” | Time drift có thể dẫn tới expiry/signature validation errors. |
“Credential role không có quyền nhưng 403 thì cứ retry.” | Permission deny thường là lỗi chính sách, retry vô hạn không sửa được. |
“`InvalidSecurityToken.Expired` chứng minh OpenAPI service bị outage.” | Có thể do static credentials hoặc refresh/clock failure. |
“Tắt TLS giúp nhanh xử lý lỗi STS VPC endpoint.” | Tăng rủi ro, cần sửa DNS/routing/cert đúng tầng. |
“Lưu AccessKey trong KMS biến nó thành STS tạm thời.” | KMS bảo vệ lưu trữ, bản chất AK vẫn dài hạn. |
“IMDSv2 một mình ngăn mọi SSRF.” | Cần validation URL, egress isolation, role scope và app security. |
“STS credentials tạm thời có thể đưa vào log vì một giờ sau tự hết.” | Vẫn là secrets thật trong thời gian còn hạn. |
“Token mới được cấp tự động thu hồi mọi token cũ.” | Có thể nhiều sessions đồng thời; incident cần revoke phù hợp. |
“Role policy revoke thì không cần kiểm access sau sự cố.” | Phải xác minh effective deny và audit trên các resources. |
“Actuator UP chứng minh STS refresh chắc chắn chạy suốt vòng đời.” | Cần synthetic renewal test và metrics riêng. |
“Chỉ thử OpenAPI một lần sau startup là đủ test auto-refresh.” | Phải vượt qua boundary expiry hoặc dùng controlled test provider. |
“Một bản SDK có Credentials provider thì mọi custom OSS SDK tự hỗ trợ.” | Product SDK cần dynamic provider interface/adapter tương thích. |
“Không có Java AccessKey đồng nghĩa không có IAM risk.” | Trust/policy/OIDC/STS/metadata vẫn có nguy cơ nếu scope sai. |

## 32. Câu hỏi ôn tập

1. Tại sao sử dụng RAM role và STS thường an toàn hơn hardcode RAM user AccessKey?
2. Phân biệt RAM user, RAM role, RAM user group và service-linked role.
3. Trust policy của role quyết định gì và role permission policy quyết định gì?
4. Một bộ STS credential có những trường bắt buộc nào?
5. `SecurityToken` của STS khác OIDC JWT và IMDSv2 metadata token ra sao?
6. Vì sao STS `Expiration` không thể sửa bằng Java client?
7. Có thể có hai STS sessions cùng role đồng thời không? Vì sao?
8. RoleSessionName giúp audit/ActionTrail như thế nào?
9. STS AssumeRole default DurationSeconds là bao nhiêu? Min/max phụ thuộc gì?
10. Nếu một source RAM user được cấp `sts:AssumeRole` nhưng target role trust không cho phép, kết quả gì?
11. Nếu STS assumption thành công nhưng OSS GetObject trả 403, điều tra policy theo thứ tự nào?
12. Session policy có thể cấp `oss:DeleteObject` nếu role chỉ cho `oss:GetObject` không?
13. Vì sao cần ExternalId trong cross-account integration với một bên thứ ba?
14. Nêu mô hình cho Spring Boot trên ECS gọi ECS OpenAPI mà không lưu AK.
15. ECS gắn được bao nhiêu instance RAM roles? Khi nào cần xét phân tách ứng dụng?
16. `ram:PassRole` liên quan đến công việc nào trong ECS role attachment?
17. Địa chỉ `100.100.100.200` là gì và ai có thể truy cập theo điều kiện ECS?
18. IMDSv2 PUT token dùng để làm gì, khác STS credential thế nào?
19. Tại sao nên enforce `HttpTokens=required` ở ECS?
20. Vì sao cần `setDisableIMDSv1(true)` cùng với ECS security hardening mode?
21. Minimum `credentials-java` để dùng IMDSv2 là phiên bản nào?
22. Nếu ECS provider trả 403 khi metadata required, ba nguyên nhân phổ biến là gì?
23. Rủi ro SSRF lấy STS từ metadata được giảm bằng những lớp nào?
24. `ALIBABA_CLOUD_ECS_METADATA` có tác dụng gì?
25. Tại sao không copy metadata response sang trình duyệt hoặc log?
26. Phân biệt Java SDK V1.0 `DefaultAcsClient` và Java V2.0 `teaopenapi.Config`.
27. `credentials-java` chịu trách nhiệm gì khác với product SDK `ecs20140526`?
28. Trong V2.0, `setCredential(provider)` khác set ba AK fields tĩnh ở điểm nào?
29. Vì sao nên khởi tạo Credentials client singleton trong Spring Boot?
30. `new Client(Config(type="sts"))` có tự refresh không? Tại sao?
31. Kể các provider types hỗ trợ auto-refresh theo docs 2026.
32. Provider nào được docs nêu proactively refresh 15 phút trước expiry?
33. Default chain của Java Credentials kiểm system properties, env và OIDC theo thứ tự nào?
34. Nếu ACK RRSA có đủ OIDC vars nhưng environment chứa static AK, provider mặc định chọn gì?
35. Shared `~/.aliyun/config.json` ảnh hưởng ECS default chain thế nào?
36. Vì sao cần `ALIBABA_CLOUD_ECS_METADATA_DISABLED=true` trong một số Pod RRSA?
37. RRSA giải quyết rủi ro shared node RAM role trong ACK thế nào?
38. OIDC issuer, audience và subject có ý nghĩa gì trong trust policy?
39. Viết subject `oidc:sub` cho namespace `commerce-test` và ServiceAccount `orders-sa`.
40. Vì sao `oidc:aud=sts.aliyuncs.com` không tương đương STS private endpoint?
41. Cần những environment variables nào cho `oidc_role_arn`?
42. Tại sao OIDC projected JWT phải được đọc lại từ file hiện hành?
43. Dùng webhook injection và manual projection trên ACK khác nhau ở đâu?
44. Nếu Pod chạy bằng ServiceAccount khác nhưng vẫn đọc được OSS, bạn phải điều tra gì?
45. Khi nào nên dùng `ram_role_arn` dựa source AK và khi nào nên dùng role chaining?
46. Cross-account A → B cần permission/trust ở những phía nào?
47. `ChainableRamRoleArn` shared profile biểu diễn nguồn/đích ra sao?
48. Một external credentials URI có thể lộ những secrets nào?
49. Trong Java product SDK, tại sao nên tránh chụp `CredentialModel` vào static Config?
50. Nếu role session duration 3600 giây, mô tả chu kỳ cache và làm mới.
51. Vì sao không khuyến nghị gọi STS mỗi HTTP request?
52. Làm thế nào phát hiện wrong credential source do chain shadowing mà không in raw token?
53. STS API throttling và OpenAPI AccessDenied khác nhau ở chiến lược retry?
54. `InvalidSecurityToken.Expired` có thể có ba nguyên nhân nào?
55. Vì sao clock sync/NTP quan trọng với STS và signed OpenAPI?
56. Khi role permission bị revoke, cần làm gì để đảm bảo active sessions đã mất quyền?
57. Một service backend cấp STS cho browser upload OSS cần những guardrails nào?
58. STS credentials và presigned OSS URL khác nhau theo scope/expiry/operations?
59. Hãy thiết kế negative tests ECS IMDSv2/ACK OIDC trust không lộ credentials.
60. Viết checklist Go/No-Go về RAM role trust, policies, SDK version, refresh, security logs, CI và rollback.

## 33. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud dưới đây được tra cứu/đối chiếu ngày **29/11/2026**. Bảng, method và environment variables được dùng theo **SDK Java V2.0 / Credentials Java** trừ khi ghi chú là SDK V1.0. Trước production, xem lại **version sản phẩm, instance edition, region, STS endpoints và release notes mới nhất**.

### RAM role, STS, permissions và token lifecycle

- [Alibaba Cloud RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) (cập nhật 13/10/2026).
- [Alibaba Cloud RAM — What is STS?](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-sts) (11/09/2026).
- [Alibaba Cloud RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role) (01/09/2026).
- [Alibaba Cloud RAM — Max session duration](https://www.alibabacloud.com/help/en/ram/user-guide/specify-the-maximum-session-duration-for-a-ram-role) (17/07/2026).
- [Alibaba Cloud RAM — Role/STS FAQs](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens).
- [Alibaba Cloud RAM — Policy evaluation for Assuming a Role](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role) (20/03/2026).
- [Alibaba Cloud RAM — Create RAM role for trusted identity provider](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-idp).
- [Alibaba Cloud RAM — AssumeRoleWithOIDC API](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc) (02/09/2026).
- [Alibaba Cloud RAM — Overview of RAM policies](https://www.alibabacloud.com/help/en/ram/policy-overview).
- [Alibaba Cloud OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/) (12/10/2026).

### Alibaba Cloud Java SDK và credential providers

- [Alibaba Cloud SDK Java V2.0 — Manage credentials (default chain, types, auto-refresh)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) (21/06/2026).
- [Alibaba Cloud SDK — Best practices for accessing Alibaba Cloud OpenAPI](https://www.alibabacloud.com/help/en/sdk/developer-reference/best-practices-for-using-access-credentials-to-access-alibaba-cloud-openapi) (29/09/2026).
- [Alibaba Cloud SDK — Java V2.0 common dependencies/Config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/).
- [Alibaba Cloud SDK — Java SDK V1.0 credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/credentials) (09/09/2026).
- [Alibaba Cloud SDK — Java SDK FAQ and credential errors](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq).
- [Alibaba Cloud SDK — Java asynchronous SDK credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials).
- [Alibaba Cloud Credentials Java — GitHub](https://github.com/aliyun/credentials-java).
- [Alibaba Cloud OpenAPI Portal](https://next.api.aliyun.com/).

### ECS instance RAM roles và metadata hardening

- [Alibaba Cloud ECS — Attach an instance RAM role to an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) (23/10/2026).
- [Alibaba Cloud ECS — Access ECS instance metadata/IMDSv2](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/).
- [Alibaba Cloud ECS — Security best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/best-security-practices).
- [Alibaba Cloud ECS — Account/credential leakage prevention](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage).
- [Alibaba Cloud CLI — Temporary STS Token profiles](https://www.alibabacloud.com/help/en/cli/temporary-security-credentials-sts-token) (giải thích vì sao static StsToken profile không tự renew).

### ACK RRSA và pod-level OIDC identity

- [Alibaba Cloud ACK — RRSA pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services) (13/10/2026).
- [Alibaba Cloud ACK — Authorization overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/).
- [Alibaba Cloud ACK — RBAC and RAM authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles).
- [Alibaba Cloud ACS — Configure pod-level permissions with RRSA](https://www.alibabacloud.com/help/en/cs/user-guide/use-rrsa-to-configure-ram-permissions-for-serviceaccount-to-implement) (02/11/2026).
- [Alibaba Cloud ACK Serverless — RRSA examples with STS VPC endpoint](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services).

### OSS temporary access và Java runtime

- [Alibaba Cloud OSS — Access OSS by using STS temporary credentials](https://www.alibabacloud.com/help/en/oss/developer-reference/use-temporary-access-credentials-provided-by-sts-to-access-oss).
- [Spring Boot — Externalized configuration and secrets](https://docs.spring.io/spring-boot/reference/features/external-config.html).
- [Spring Boot — Actuator endpoints/health](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

### Khi nguồn có ví dụ bất an hoặc khác phiên bản

- Một vài trang SDK hiển thị `CredentialModel` và **in ra AccessKeySecret/SecurityToken** để minh họa refresh. **Không copy logging đó vào ứng dụng thật**.
- Một số bài hướng dẫn RAM/OSS dùng quyền rộng `oss:*` hoặc `Resource:*` để demo. Cần thay bằng **least-privilege policy** cho role/app thực tế.
- Java SDK **V1.0**, **V2.0**, **asynchronous SDK** và product-specific SDK có provider APIs khác nhau; không ghép code từ nhiều nhánh.
- ECS IMDSv2 minimum `credentials-java 0.3.10` không phải mức khẳng định mọi bản mới nhất hỗ trợ trong mọi image; cần kiểm dependency tree và test instance.
- Server-side STS session duration, OIDC JWT TTL, IMDS metadata access token TTL và presigned URL expiry là **bốn khái niệm thời gian khác nhau**.

**Kết luận:** Java service trên Alibaba Cloud nên sử dụng **workload identity** thay vì giữ AccessKey dài hạn: **ECS instance RAM role qua IMDSv2**, **ACK RRSA qua OIDC** hoặc **AssumeRole/role chaining** khi truy cập liên tài khoản. **Alibaba Cloud Credentials Java provider** giữ cache và hỗ trợ làm mới STS cho `ecs_ram_role`, `oidc_role_arn`, `ram_role_arn`, `credentials_uri`; trong khi credential type `sts` nhận bộ giá trị tĩnh **không tự gia hạn**. Kiến trúc an toàn phải kiểm đủ **trust policy, role permissions, session scope, STS expiration, provider precedence, SDK version, TLS/metadata hardening, monitoring và incident response**. Không kết luận thành công chỉ từ một OpenAPI HTTP 200 lúc startup: cần chứng minh **đúng principal, đúng quyền, token renewal và failure paths**.
