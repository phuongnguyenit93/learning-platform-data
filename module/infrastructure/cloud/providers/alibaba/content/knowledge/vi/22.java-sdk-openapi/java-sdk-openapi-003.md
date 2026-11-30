# Credential provider và chuỗi tìm kiếm thông tin xác thực trong Alibaba Cloud Java SDK

> **Chương:** SDK và OpenAPI cho Java  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Tích hợp Alibaba Cloud OpenAPI vào ứng dụng Java/Spring Boot triển khai trên ECS, ACK, SAE, Function Compute hoặc môi trường phát triển. Người học xây dựng hệ thống hạ tầng có quyền tối thiểu qua RAM, kết nối trong VPC khi khả dụng, sử dụng RDS/OSS/MSE/EventBridge an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

## 1. Bài toán: cùng một JAR nhưng nhiều môi trường xác thực

Một ứng dụng `document-service` cần tải một object lên Alibaba Cloud OSS. Trên máy developer, tài khoản chỉ được quyền thao tác với bucket thử nghiệm; trên ECS production, ứng dụng chỉ được ghi vào prefix của riêng service; trên ACK, mỗi Kubernetes ServiceAccount cần một role khác nhau. Nếu code hardcode AccessKey:

```java
// ANTI-PATTERN: tuyệt đối không đưa key thực vào source, image hay log.
String accessKeyId = "AKID_FROM_SOURCE_CODE";
String accessKeySecret = "SECRET_FROM_SOURCE_CODE";
// new OssClient(accessKeyId, accessKeySecret, ...);
```

thì việc chia sẻ code, xoay key, thu hồi quyền và phân tách môi trường đều khó. Khi key bị rò vào Git history, Docker image, CI logs hoặc lỗi stack trace, người lạ có thể sử dụng quyền của identity đó cho đến khi bị thu hồi.

Một **credential provider** giải quyết vấn đề đọc và cung cấp thông tin xác thực cho SDK. Một **provider chain** thử tìm một nguồn credential hợp lệ theo chính sách của một thư viện/phiên bản, để ứng dụng không phải tự quyết định “đang chạy ở laptop, ECS hay ACK” ở từng chỗ gọi API.

```mermaid
flowchart LR
    App["Java / Spring Boot"] --> SDK["Alibaba Cloud OpenAPI client"]
    SDK --> C["Credential provider"]
    C --> Chain{"Default/provider chain\nversion-specific"}
    Chain --> Env["Environment source"]
    Chain --> Profile["Local profile/config"]
    Chain --> Role["ECS RAM role / metadata"]
    Chain --> OIDC["ACK RRSA / OIDC federation"]
    Chain --> STS["STS AssumeRole / temporary token"]
    SDK --> API["Alibaba Cloud APIs\nOSS, ECS, RDS, MSE, ..."]
    IAM["RAM policy + trust policy"] -. "Authorize" .-> API
```

**Điều quan trọng:** không phải thư viện Alibaba Cloud Java nào cũng có **cùng thứ tự trong chain** hoặc cùng các nguồn được hỗ trợ. Sơ đồ là danh mục ứng viên, **không phải thứ tự thực thi chính thức**.

## 2. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **credential**, **identity**, **RAM policy**, **STS session**, **credential provider**, **provider chain** và **OpenAPI client**.
2. Hiểu vì sao để lộ AccessKey dài hạn nguy hiểm và vì sao nên ưu tiên **credential tạm thời gắn role/workload**.
3. Phân biệt explicit provider và default credential chain trong Java SDK, cùng vấn đề **precedence/first-success**.
4. Mô tả các nguồn thường gặp: environment variables, local profile/config, ECS instance RAM role, ACK RRSA/OIDC, STS AssumeRole và cơ chế runtime identity của môi trường hỗ trợ.
5. Thiết kế **một provider cho nhiều client SDK** mà không hardcode secrets.
6. Xây quy tắc làm việc local, CI, ECS, ACK, SAE và Function Compute theo least privilege.
7. Tránh lầm tưởng SDK V1, Alibaba Cloud SDK V2/Darabonba/Tea và các Credentials SDK luôn dùng cùng provider.
8. Quản lý thời hạn token, refresh, caching, clock skew, concurrency và lỗi mạng an toàn.
9. Chẩn đoán lỗi thiếu credential, sai account/role, `InvalidSecurityToken`, `AccessDenied`, sai endpoint/Region, metadata timeout.
10. Thiết kế IAM/trust/metadata security để ngăn SSRF, credential leakage, confused deputy và accidental privilege escalation.
11. Viết unit/integration tests mà không cần nhúng keys thật vào repository.
12. Xây dashboard, runbook, DR và cơ chế chi phí/quota khi xác thực gặp sự cố.
13. Hoàn thành các bài lab cho chain precedence, STS, ECS role, ACK workload identity và rotation/recovery.

**Giới hạn phiên bản:** Tên class, constructor, artifact Maven, nguồn và thứ tự duyệt chain, biến môi trường, API STS, endpoint và tính năng OIDC phụ thuộc **thế hệ Alibaba Cloud Java SDK**, bản `credentials-java`, sản phẩm, Region và môi trường triển khai. Bài dùng ví dụ kiểm tra được về mặt kiến trúc; trước khi biên dịch hoặc triển khai thật, pin version và đối chiếu tài liệu **Alibaba Cloud Credentials for Java** cùng **OpenAPI SDK Java V2** tương ứng. **Không đoán hoặc cam kết thứ tự default chain** khi chưa xác minh source/docs của đúng phiên bản.

## 3. Từ vựng nền tảng: credential khác authorization

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Alibaba Cloud account** | Tài khoản/cloud tenancy sở hữu tài nguyên và billing | Account production |
| **RAM user** | Danh tính IAM dành cho một số nhu cầu quản trị/tích hợp | Người vận hành có policy giới hạn |
| **RAM role** | Identity được assume bởi principal được tin cậy | `OrderServiceOssWriter` |
| **AccessKey pair** | AccessKey ID + AccessKey Secret, thường dài hạn nếu của RAM user | Không lưu trong Java source |
| **STS temporary credentials** | Credential có thời hạn, thường gồm ID, secret và security token | Session role có expiry |
| **OIDC identity token** | Token danh tính để trao đổi lấy STS session khi trust config cho phép | ACK RRSA service account token |
| **Credential provider** | Đối tượng tìm/cung cấp credential cho SDK | Env provider, role provider |
| **Provider chain** | Tập provider có quy tắc tìm kiếm/fallback | Default credentials strategy |
| **API endpoint** | Tên máy chủ nhận request dịch vụ/Region | Endpoint ECS/OSS theo Region |
| **RAM policy** | Cho phép/từ chối actions trên resources theo điều kiện | `oss:PutObject` trong bucket/prefix |
| **Role trust policy** | Quy định principal nào được assume role | OIDC identity hoặc ECS service |
| **Authorization** | Kiểm tra identity đã xác thực có quyền hành động không | SDK có credentials vẫn có thể bị `AccessDenied` |

**Xác thực** trả lời “request thuộc identity nào?”. **Ủy quyền** trả lời “identity đó có quyền thực hiện action với resource này không?”. Credential chain giải quyết chủ yếu phần **tìm cách lấy credential**; nó không tự cấp RAM policy, không tự tạo resource và không sửa lỗi quyền thiếu.

### 3.1. Credential không phải secret duy nhất của app

Một app có thể cần:

- Database username/password hoặc token để kết nối RDS.
- Alibaba Cloud OpenAPI credentials dùng gọi OSS/ECS/MSE.
- JWT hoặc mTLS certificate cho API clients.
- KMS key access để giải mã secret.

Những thông tin này có **mục đích và trust boundary khác nhau**. Không đưa AccessKey của RAM role vào JDBC password, không dùng JWT của end user để ký OpenAPI, và không giả định provider của OpenAPI SDK cũng quản lý credential của database driver.

## 4. AccessKey dài hạn và STS temporary credentials

| Thuộc tính | RAM user AccessKey dài hạn | STS token/session tạm thời |
| --- | --- | --- |
| Vòng đời | Tồn tại đến khi rotate/revoke hoặc policy thay đổi | Hết hạn theo `expiration` |
| Thành phần | AccessKey ID + secret | Thường access key ID + secret + security token |
| Phạm vi quyền | Theo RAM user/policies | Theo assumed role/session policies và trust |
| Rủi ro rò rỉ | Có thể kéo dài lâu nếu không phát hiện | Giảm thời gian lạm dụng, vẫn rất nguy hiểm trong TTL |
| Rotation | Phải quản lý thao tác xoay/thu hồi | Provider có thể renew nếu có nguồn đáng tin |
| Phù hợp workload production | Tránh nếu có role/workload identity thay thế | Thường ưu tiên khi supported |
| Revocation | Theo RAM key/user/policy | Phụ thuộc phiên/role/policy, TTL và cơ chế service |

**STS token không có nghĩa vô hại vì chỉ sống ngắn.** Kẻ tấn công có thể thực hiện thao tác phá hoại chỉ trong vài phút. Quyền tối thiểu, bảo vệ metadata/identity endpoint, audit và kiểm soát mạng vẫn là bắt buộc.

### 4.1. Vì sao security token là một phần của chữ ký?

Một temporary credential không chỉ có AccessKey ID/Secret: security token thường phải đi cùng request theo giao thức của SDK. Nếu developer lấy ba giá trị từ STS nhưng chỉ đưa hai giá trị vào một static AccessKey client, request có thể lỗi hoặc dùng identity khác do fallback ngoài ý muốn.

**Không tự viết thuật toán ký OpenAPI** nếu official SDK phù hợp; truyền provider/credential vào client để thư viện xử lý signing, nonce, timestamp và token.

## 5. Chuỗi tìm kiếm thông tin xác thực là gì?

**Provider chain** là chính sách tìm credential qua một số nguồn. Hình dung một chain giả định:

```text
App constructs OpenAPI client
  |
  v
Explicit credential provider supplied?
  |
  +-- YES: use this provider (as configured)
  |
  +-- NO: use SDK's default credential mechanism, if supported
            |
            +--> Candidate source A: env
            +--> Candidate source B: config/profile
            +--> Candidate source C: workload identity/role metadata
            +--> Candidate source D: other supported source
            |
            +--> select according to version-specific chain rules
```

**Đây là mô hình khái niệm, không phải thứ tự A → B → C → D của Alibaba Cloud.** Một implementation có thể không hỗ trợ một nguồn, bỏ qua source thiếu config, dừng khi source cấu hình sai, hoặc trả lỗi thay vì fallback tùy version.

### 5.1. “Tìm thấy credential” khác “gọi API thành công”

Một provider có thể trả credential từ biến môi trường nhưng:

- AccessKey ID đã bị vô hiệu hóa.
- Key thuộc tài khoản staging, không có quyền trên resource production.
- Security token tạm đã hết hạn.
- HMAC signature không hợp lệ vì secret sai hoặc clock skew.
- RAM role không có `oss:PutObject` trên đúng bucket.
- Region/endpoint sai.

**SDK chọn credential không đồng nghĩa SDK xác nhận credential đúng trước khi gọi API.** Một default chain có thể chấp nhận nguồn ưu tiên đầu tiên rồi không tự thử nguồn khác khi API báo AccessDenied. Không thiết kế vận hành dựa vào giả định fallback sẽ sửa mọi lỗi auth.

### 5.2. Precedence là một đặc tính bảo mật

Giả sử ECS đã gán RAM role production có quyền tối thiểu, nhưng container vô tình kế thừa `ALIBABA_CLOUD_ACCESS_KEY_ID` và `ALIBABA_CLOUD_ACCESS_KEY_SECRET` của developer. Nếu phiên bản chain ưu tiên environment, ứng dụng có thể dùng **credential người dùng** thay vì instance role. Kết quả: chạy được nhưng sử dụng sai principal, làm sai audit và phá trust boundary.

Luôn kiểm tra **source nào thực sự được chọn** bằng cơ chế quan sát an toàn của SDK và kiểm chứng principal/quyền; không chỉ nhìn thấy API trả 200.

## 6. Các nguồn credential phổ biến và điều kiện dùng

| Nguồn | Độ phù hợp | Rủi ro/chú ý |
| --- | --- | --- |
| Explicit credential object | Unit test, adapter đặc thù | Dễ hardcode secret nếu dùng sai |
| Environment variables | Local lab, CI tạm, migration | Tràn sang process/log/container, precedence |
| Config/profile trên máy dev | Developer tooling | File permissions, account confusion, SDK support khác nhau |
| ECS RAM role metadata | Workload trên ECS có role | Metadata endpoint, SSRF, attached role, timeout |
| ACK RRSA/OIDC workload identity | Pods theo ServiceAccount khi supported | OIDC trust, token projection, STS endpoint, version |
| STS AssumeRole provider | Multi-account/multi-role flow | Source credential, trust policy, session duration, refresh |
| Function Compute/SAE runtime role | Runtime managed khi supported | Cách SDK nhận token/identity không giống ECS mặc định |
| External identity federation | CI/on-prem/hybrid khi supported | Trust restrictions, token lifetime, issuer/audience |
| Custom credential provider | Legacy integration có contract rõ | Cần đúng interface, refresh, concurrency, telemetry |

Một số nguồn là **source ban đầu** (ví dụ env AccessKey); một số là **bước trao đổi** để tạo STS credential (assume role/OIDC), cần nguồn danh tính đầu vào. Không coi chúng là những nhánh độc lập hoàn toàn.

## 7. Một điểm đặc biệt: SDK V1, SDK V2 và Credentials library

Trong hệ sinh thái Alibaba Cloud Java có nhiều thế hệ/thư viện; không được suy tên class từ một thế hệ sang thế hệ khác.

### 7.1. Những lớp trách nhiệm

- **Legacy Alibaba Cloud Java SDK V1:** có client/auth/provider conventions riêng, có thể khác V2.
- **Alibaba Cloud OpenAPI SDK Java V2:** các service clients sinh theo OpenAPI/Darabonba/Tea, thường dùng một `Config` và credentials integration phù hợp.
- **Alibaba Cloud Credentials for Java:** thư viện chuyên tìm và cung cấp credential, có thể kết nối OpenAPI V2.
- **Service-specific SDK:** OSS hoặc một product SDK có thể có API/client builders và credential provider interfaces **khác** OpenAPI V2.
- **Alibaba Cloud CLI:** login/profile chain của CLI **không mặc định** là chain của mọi Java SDK.

Không lấy constructor của OSS SDK một version rồi dùng nguyên cho ECS/RDS OpenAPI V2.

### 7.2. Dependency management

Với Maven, ví dụ cách quản lý version **theo properties do dự án định nghĩa**:

```xml
<properties>
    <!-- Giá trị pin chính xác sau khi kiểm tra official docs/BOM -->
    <aliyun.credentials.version>REPLACE_WITH_TESTED_VERSION</aliyun.credentials.version>
    <aliyun.tea.openapi.version>REPLACE_WITH_TESTED_VERSION</aliyun.tea.openapi.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>credentials-java</artifactId>
        <version>${aliyun.credentials.version}</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>tea-openapi</artifactId>
        <version>${aliyun.tea.openapi.version}</version>
    </dependency>
    <!-- Thêm service-specific OpenAPI client được chọn theo product/version. -->
</dependencies>
```

Artifact/version là **ví dụ về nhóm thư viện thường dùng**; cần kiểm tra tọa độ Maven và compatibility của đúng client SDK. `REPLACE_WITH_TESTED_VERSION` là placeholder, không phải dependency version hợp lệ.

### 7.3. Không để dependency transitively nâng sai versions

Spring Boot app có SDK cho OSS, ECS, RAM và STS. Nếu mỗi SDK kéo theo phiên bản credentials/Tea/HTTP khác nhau, có thể gặp `NoSuchMethodError`, signature mismatch hoặc lỗi serialize request. Pin dependency versions tương thích và có integration tests cho tất cả clients.

## 8. Explicit provider so với default chain

Có hai cách thiết kế:

1. **Explicit:** ứng dụng chọn rõ một provider (ví dụ role/STS provider cụ thể) và truyền vào SDK.
2. **Default chain:** ứng dụng để credentials library chọn từ những nguồn được hỗ trợ theo version và cấu hình môi trường.

| Tiêu chí | Explicit provider | Default chain |
| --- | --- | --- |
| Dễ kiểm soát principal | Cao nếu code/config chặt | Cần kiểm tra precedence và môi trường |
| Portability giữa laptop/ECS/ACK | Cần adapter/config khác | Dễ hơn khi cùng SDK hỗ trợ nguồn |
| Khả năng phát hiện misconfiguration | Có thể fail fast | Có thể fallback sang identity không mong muốn |
| Security audit | Dễ ràng buộc role và policy | Cần log provider type/principal an toàn |
| Tests | Dễ inject test provider | Cần isolate env/profile khi test |
| Production multi-account | Có thể assume role cụ thể | Default identity có thể chưa đúng target account |
| Rotation | Phụ thuộc provider implementation | Phụ thuộc khả năng refresh của chain |

**Khuyến nghị:** dùng default chain khi đã xác minh được source precedence và environment contract; dùng explicit role/workload identity provider khi yêu cầu phải **không bao giờ fallback** sang developer key hoặc identity sai.

## 9. Không đoán thứ tự của default credential chain

Một tài liệu thường nói “mặc định SDK thử environment rồi role metadata”. Nhưng trong thực tế thứ tự có thể khác theo:

- SDK generation và `credentials-java` version.
- Điều kiện kích hoạt từng provider qua biến môi trường.
- Cách file profile/CLI được bật.
- Có OIDC token file hoặc ECS role name không.
- Có client config explicit hoặc endpoint credentials URI không.
- Behavior đối với **partially configured** source.
- SDK có thực hiện caching/lazy resolution và refresh không.

### 9.1. Cách xác minh thứ tự **mà không lộ secret**

1. Pin dependency version đã chọn.
2. Đọc official docs hoặc source/tests của đúng version trong vòng QA của dự án.
3. Viết test cô lập từng nguồn với dummy values, không kết nối cloud thật.
4. Test hai nguồn cùng tồn tại để xác minh source được ưu tiên.
5. Test nguồn chỉ có AccessKey ID mà thiếu secret, xem fallback hay fail.
6. Test expired STS token/metadata unavailable/timeout.
7. Kiểm tra principal qua API chỉ đọc có quyền phù hợp trên tài khoản lab, **không in key/secret/token**.
8. Ghi kết quả vào runbook/version matrix; khi nâng SDK phải chạy lại.

### 9.2. Acceptance test tiêu biểu

| Env | Profile | ECS/ACK role | Kỳ vọng theo policy tổ chức |
| --- | --- | --- | --- |
| Không | Không | Không | Fail fast, không anonymous fallback |
| Lab credential | Không | Không | Dùng đúng lab principal |
| Không | Local dev credential | Không | Chỉ dùng profile khi policy cho phép |
| Không | Không | ECS role | Dùng đúng attached role |
| Staging key lẫn vào | Không | ECS prod role | **Phải phát hiện sai source**, không lặng lẽ đổi identity |
| Partial AK_ID thiếu secret | Role có | Role có | Kết quả phải biết rõ theo SDK version; không suy |
| Expired session | Không | Role có | Không đổi identity ngoài policy |
| Sai region | Correct identity | Role có | Phân biệt endpoint failure với auth failure |

Bảng mô tả **mong muốn kiểm soát**, không tuyên bố chain sẽ chọn nguồn nào trong mỗi dòng.

## 10. RAM policy: credential hợp lệ vẫn có thể thiếu quyền

Ví dụ `document-service` chỉ cần ghi object vào prefix `documents/` trong một bucket. Policy tham khảo dạng RAM JSON:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:example-docs-prod/documents/*"
      ]
    }
  ]
}
```

**Chỉ là policy minh họa.** Tên bucket, RAM policy syntax/resource ARN và các actions cần cho multipart uploads, tagging, KMS hoặc list/HEAD phải kiểm tra theo sản phẩm và workflow thực. `example-docs-prod` không phải bucket thật được phép dùng; không cấp wildcard toàn bộ OSS vì muốn sample chạy.

### 10.1. Role trust và permissions là hai điều kiện khác nhau

- **Trust policy:** principal nào có thể assume role.
- **Permission policy:** khi đã assume, role được gọi những Alibaba Cloud APIs nào.
- **Session policy/conditions:** có thể hạn chế thêm phạm vi theo cơ chế STS.
- **Resource policy:** nếu product có, có thể áp thêm điều kiện trên tài nguyên.

Có quyền `sts:AssumeRole` ở source account **không đủ** nếu trust policy của target role không tin source principal. Ngược lại, assume role thành công không chứng minh role có `oss:PutObject` trên đúng prefix.

## 11. STS và vòng đời của temporary credentials

STS (Security Token Service) có thể phát temporary credentials cho một RAM role khi actor được phép. Luồng tổng quát:

```mermaid
sequenceDiagram
    participant App as Java workload
    participant Source as Source identity/provider
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role trust/policy
    participant SDK as OpenAPI Client
    participant OSS as OSS API
    App->>Source: Obtain trusted source identity
    App->>STS: AssumeRole or OIDC exchange
    STS->>RAM: Check trust/permissions
    RAM-->>STS: Allowed/denied
    STS-->>App: Temporary AK + secret + security token + expiry
    App->>SDK: Supply temporary credential provider
    SDK->>OSS: Signed API request including token
    OSS-->>SDK: Success or authorization error
```

### 11.1. STS session không cấp quyền tự do

Role chính là boundary. User/role gốc có thể cần quyền assume; trust và target permissions phải phù hợp, các condition/temporary session policies có thể giới hạn thêm. Không dùng STS để “nâng quyền vượt RAM”: nó chỉ hoạt động theo policies có hiệu lực.

### 11.2. Expiration không phải optional metadata

Một STS credential cần lưu:

- AccessKey ID.
- AccessKey Secret.
- Security token.
- Expiration UTC hoặc equivalent TTL.
- Identity/source/role metadata chỉ ở dạng **không nhạy cảm** khi cần quan sát.

Nếu tự phát triển provider, không có expiration thì có nguy cơ tiếp tục dùng token cũ đến khi API lỗi hàng loạt. **Ưu tiên official provider biết refresh** hơn custom code tự gọi STS mỗi request.

## 12. Mô hình chuỗi giải quyết credential và ký OpenAPI

```mermaid
flowchart TD
    Start["Build Java OpenAPI client"] --> Config{"Credentials configured?"}
    Config -->|Explicit provider| P["Selected provider"]
    Config -->|Default chain| Chain["Resolve provider via\nSDK-version chain"]
    P --> Cred{"Credential available/valid?"}
    Chain --> Cred
    Cred -->|Không| Fail["Fail safe\nno anonymous/unreviewed fallback"]
    Cred -->|Có| Sign["SDK signs request\nwith correct token/scope"]
    Sign --> Endp["Product endpoint / Region"]
    Endp --> Auth{"API auth + RAM policy"}
    Auth -->|Denied| Deny["Investigate identity,\naction, resource, conditions"]
    Auth -->|Allowed| Result["API response"]
```

Không tự viết HMAC Signature v1/v3 từ ký ức; các thế hệ API hoặc service endpoint có quy tắc khác. Sử dụng SDK chính thức để tránh sai canonicalization, token injection, retry signing và clock skew.

## 13. Java OpenAPI SDK V2: ví dụ nối Credentials Client

Một số thế hệ Alibaba Cloud OpenAPI Java V2 dùng client `com.aliyun.credentials.Client` và `com.aliyun.teaopenapi.models.Config`. Mẫu factory **định hướng**:

```java
// Mẫu minh họa cách truyền credential provider vào OpenAPI V2.
// Cần pin version và kiểm tra imports/setters/constructor theo SDK thật.
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

public final class AlibabaOpenApiConfigFactory {
    private AlibabaOpenApiConfigFactory() {}

    public static Config configFor(
            Client credentialsClient, String serviceEndpoint) {
        if (serviceEndpoint == null || serviceEndpoint.isBlank()) {
            throw new IllegalArgumentException("Endpoint is required");
        }
        Config config = new Config();
        config.setCredential(credentialsClient);
        config.setEndpoint(serviceEndpoint);
        return config;
    }
}
```

Trong các bản tương thích, caller tạo một Credentials Client theo chiến lược đã chọn và truyền vào `Config` của service client:

```java
// Conceptual usage; kiểm tra constructor/API của credentials-java phiên bản chọn.
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client(); // Default chain nếu supported.

com.aliyun.teaopenapi.models.Config config =
        AlibabaOpenApiConfigFactory.configFor(
            credentials,
            "ecs.<approved-region>.aliyuncs.com");

// Một service-specific client được tạo từ config:
// new com.aliyun.ecs20140526.Client(config);  // kiểm tra SDK version
```

**Không thể coi 2 đoạn code là bảo đảm compile với mọi phiên bản**: tên setters, constructors, credential client type và endpoint support phải được kiểm thử bằng Maven project thật. Nhưng nguyên lý giữ nguyên: application business code không chứa AccessKey, service-specific SDK nhận **provider** thay vì hardcoded secret.

### 13.1. Phân biệt provider client với OpenAPI service client

- `credentials.Client`: lấy, refresh và trả credential.
- `teaopenapi.models.Config`: mô tả cách service client kết nối/ủy quyền.
- Service SDK client: phát request tới OSS/ECS/RDS/MSE/STS API.
- Business service: quyết định nghiệp vụ và gọi adapter, không xử lý signing.

Không tạo một credentials provider mới cho mỗi HTTP request nếu nó tốn metadata/STS calls; giữ lifecycle hợp lý theo SDK contract.

## 14. Spring Boot: inject một credential strategy qua adapter

Tách infrastructure khỏi domain:

```text
document-service/
  application/
    DocumentUploadService
  infrastructure/alibaba/
    AlibabaCredentialConfiguration
    OssObjectStorageAdapter
    CloudClientFactory
  config/
    application.yaml
  tests/
    FakeCredentialProvider / SDK client mock
```

**Mục tiêu:** nhiều service-specific clients dùng cùng credential strategy và endpoint config được kiểm soát, không để controller nhận raw AccessKey.

### 14.1. Bean configuration mẫu

```java
// MINH HỌA Spring Boot; class/method phải được xác minh theo versions.
import com.aliyun.teaopenapi.models.Config;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaClientConfiguration {
    @Bean
    public com.aliyun.credentials.Client cloudCredentialsClient()
            throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public Config ecsOpenApiConfig(
            com.aliyun.credentials.Client cloudCredentialsClient,
            @Value("${alibaba.ecs.endpoint}") String endpoint) {
        return AlibabaOpenApiConfigFactory.configFor(
                cloudCredentialsClient, endpoint);
    }
}
```

Lưu ý:

- Đây là **mẫu wiring**; không khẳng định ứng dụng chạy được nếu chưa pin dependencies và có endpoint đúng.
- `new credentials.Client()` là cách khởi tạo thường gặp ở các phiên bản thư viện; xác minh semantics của default chain bản đang dùng.
- **Không đưa secret vào `application.yaml`**; chỉ đặt endpoint/Region/role identifier không nhạy cảm theo chính sách.
- Nếu bean creation không tìm được credential ở local, fail có kiểm soát; không tự tạo fallback `AnonymousCredential` cho workload production.
- SDK/HTTP client thread-safety và close lifecycle phải theo docs; không mặc định chia sẻ/chấm dứt mọi client theo cùng cách.

### 14.2. Spring config cho Region và endpoint

```yaml
# application.yaml - không chứa AccessKey hoặc STS token.
alibaba:
  region: <approved-region-id>
  ecs:
    endpoint: ecs.<approved-region-id>.aliyuncs.com
  oss:
    bucket: <approved-private-bucket-name>
    object-prefix: documents/
```

`<approved-region-id>` là placeholder. Không cấu hình endpoint bằng cách nối chuỗi tùy ý trong production; một số product dùng endpoint quy tắc khác (OSS vùng, internal endpoint, dualstack, global service). Dùng official endpoint resolution docs và whitelist allowed endpoints để giảm SSRF/credential exfiltration.

## 15. Environment variables: nguồn tiện nhưng dễ bị chiếm ưu tiên

Nhiều Alibaba Cloud credentials integrations nhận các tên biến môi trường dạng:

```text
ALIBABA_CLOUD_ACCESS_KEY_ID
ALIBABA_CLOUD_ACCESS_KEY_SECRET
ALIBABA_CLOUD_SECURITY_TOKEN
```

**Đây là tên thường gặp**, không bảo đảm tất cả thế hệ SDK nhận đủ ba biến theo cách giống nhau. Đọc docs của `credentials-java` version đang pin và test trước khi triển khai. Một số role/OIDC providers cũng có biến riêng; không đoán biến nào tự kích hoạt provider.

### 15.1. Trường hợp phù hợp

- Sandbox cục bộ với **temporary scoped credential**, inject qua shell và dọn sau session.
- Pipeline CI có credentials được secret manager cung cấp tạm thời, nếu workload federation chưa khả thi.
- Debug có kiểm soát trong môi trường test, khi biết rõ precedence.

### 15.2. Trường hợp không phù hợp

- AccessKey dài hạn trên Dockerfile `ENV` hoặc `ARG`.
- Kubernetes ConfigMap plain text cho AccessKey production.
- Application log in toàn bộ environment để debug.
- Copy `.env` lên OSS public bucket.
- Thêm AccessKey vào Jenkins/GitHub Actions YAML trong repo.
- Dùng một RAM user key chung cho tất cả developers và production.
- Dùng env static key trong ECS/ACK khi instance/workload role đã được cấu hình để thay thế.

### 15.3. Partial environment configuration

Nếu chỉ có `ALIBABA_CLOUD_ACCESS_KEY_ID` mà thiếu secret, **behavior có thể là fail hoặc skip/fallback tùy SDK**. Dù theo cách nào, đó là misconfiguration cần phát hiện; không coi nguồn ưu tiên sau là “bản sửa tự động” trừ khi policy cho phép và có test.

## 16. Local development: profile, SSO/federation và identity rõ ràng

Làm việc trên laptop có nhiều lựa chọn:

1. **Temporary credentials** cho developer account sandbox, có TTL và least privilege.
2. **Profile/config file** từ công cụ mà Credentials Java provider/version hỗ trợ.
3. **SSO/OIDC/federation** nếu tổ chức đã tích hợp cơ chế cấp STS session được SDK hỗ trợ.
4. **Explicit credential injection** cho test (giả mạo/fake, không có quyền thật).
5. Workload remote dev (container/VM) có attached role thay vì local static key.

**Không mặc định Alibaba Cloud CLI profile được Java SDK đọc tự động.** Cần kiểm tra profile mechanism của SDK/extension; CLI login có thể dùng cache/file khác. Nói “tôi đã login CLI” không chứng minh Java SDK chọn đúng identity.

### 16.1. An toàn với local credential files

- Dùng thư mục home của user với quyền file hạn chế.
- Không commit file config vào Git.
- Tách account dev/staging/prod; ưu tiên không cấp prod writes cho developer local.
- Không ghi raw credentials vào Gradle/Maven console output.
- Kiểm tra các plugin IDE, shell history và debug dumps.
- Có cách logout/revoke/expire session rõ.
- Khi rời team, thu hồi role/user access, không chỉ xóa file trên laptop.

### 16.2. Multi-profile không có nghĩa multi-account đúng

Profile `prod` trong file local có thể trỏ sang account staging sau khi đổi cấu hình. Trước thao tác có side effect, phải xác thực target account, role, Region và resource IDs. **Không làm cho profile name trở thành bằng chứng bảo mật**.

## 17. AssumeRole: tách identity gốc và role thực thi

Một dịch vụ có thể phải đọc OSS bucket ở account khác. Nó không nên chứa AccessKey của RAM user trong target account. Thay vào đó:

1. Workload nhận credential nền từ ECS/ACK/service role ở account A.
2. Role ở account B tin principal từ account A theo trust policy.
3. Principal ở account A có quyền gọi `sts:AssumeRole` cho target role khi cần.
4. STS trả temporary session cho target role.
5. SDK gọi target OSS bằng **assumed-role credential** thay vì identity gốc.
6. Session tự refresh trước khi hết hạn theo provider implementation.
7. Audit thấy role/session được dùng và target resources.

```mermaid
flowchart TD
    App["Spring Boot in account A"] --> Source["Source provider\nworkload identity A"]
    Source --> STS["STS AssumeRole"]
    Trust["Role trust policy\naccount B"] -. "Authorizes principal" .-> STS
    STS --> Temp["Temporary role B session\nwith expiration"]
    Temp --> OSS["OSS bucket\naccount B"]
    Perm["Role B permissions"] -. "Allow only scoped actions" .-> OSS
```

### 17.1. Không tự động assume role khi chỉ có role ARN

Biến môi trường role ARN hoặc config value chưa đủ. Cần provider/SDK đúng, trust policy, source credential, STS endpoint, session name/duration, resource policy và network connectivity.

### 17.2. Least-privilege cross-account

Không cấp role B `AdministratorAccess` chỉ để copy object. Giới hạn `oss:GetObject` đúng bucket/prefix, cân nhắc KMS key quyền giải mã và OSS bucket policy. Khi automation chỉ cần đọc, không nên cấp write/delete.

## 18. ECS instance RAM role và metadata service

Trên ECS, có thể gắn RAM role cho instance theo khả năng Alibaba Cloud. Workload trên instance có thể dùng metadata/instance identity để lấy **temporary role credentials**, thay vì lưu AccessKey trong disk hoặc environment.

```mermaid
sequenceDiagram
    participant App as Java process on ECS
    participant Provider as ECS role credential provider
    participant Metadata as ECS instance metadata service
    participant STS as RAM/STS infrastructure
    participant OSS as OSS API
    App->>Provider: Obtain credential for SDK
    Provider->>Metadata: Request role/session credential
    Metadata-->>Provider: Temporary credential + expiry
    Provider->>App: Refreshable credential view
    App->>OSS: Signed PutObject
    OSS-->>App: Result per RAM policy
```

**Sơ đồ là mô hình**, không khẳng định metadata endpoint, IMDS mode, HTTP method hoặc role credential JSON giống nhau ở mọi ECS instance/version.

### 18.1. Điều kiện thành công

- ECS instance đã attach đúng RAM role.
- Role trust cho ECS service đúng và permission đủ scope.
- Metadata service được bật và workload có thể truy cập theo design.
- Credentials SDK version nhận cơ chế này và có thể refresh.
- Không có env/static credentials khác chiếm ưu tiên ngoài ý muốn.
- ECS time sync/clock và network/region hoạt động.
- Target service endpoint và RAM resource policy đúng.

### 18.2. SSRF và metadata credential theft

Nếu service nhận URL từ user rồi fetch tùy ý, attacker có thể khai thác SSRF để truy cập metadata endpoint và lấy temporary credentials. Cần:

- Không cho user cung cấp arbitrary URLs cho server-side HTTP fetch.
- Allowlist domains/ports/protocols, chống DNS rebinding, redirect-to-metadata.
- Giới hạn egress từ app/container; kiểm tra khả năng chặn metadata cho untrusted processes.
- Sử dụng metadata service security mode/tokens khi ECS hỗ trợ và được khuyến nghị.
- Chỉ attach role có quyền tối thiểu với instance/tenant.
- Không log metadata response hoặc STS credentials.
- Sử dụng per-workload identity nếu nhiều ứng dụng với quyền khác nhau trên cùng node.

**Instance role có shared blast radius** khi nhiều containers trên cùng ECS có thể tiếp cận metadata identity của host; cần cân nhắc kiến trúc cô lập.

## 19. ACK: RRSA/OIDC workload identity thay node role

Trên Kubernetes, một cluster có thể chạy `order-service`, `analytics-service` và `admin-service` trên cùng node. Nếu tất cả dùng ECS **node instance role** để gọi Alibaba APIs, app analytics có thể nhận quyền của node mà không phù hợp business boundary.

Với **RRSA (RAM Roles for Service Accounts)** hoặc cơ chế workload identity tương ứng của ACK khi được hỗ trợ:

1. Kubernetes ServiceAccount đại diện workload.
2. Cluster được cấu hình OIDC issuer/federation theo Alibaba Cloud documentation.
3. Một RAM role trust policy cho phép **ServiceAccount/namespace cụ thể** assume role thông qua OIDC.
4. Pod nhận projected OIDC token qua integration được hỗ trợ.
5. Credentials SDK/exchange provider dùng token để gọi STS, lấy temporary role session.
6. Service client dùng session đó gọi OSS/ECS/OpenAPI.

```mermaid
flowchart LR
    SA["Kubernetes ServiceAccount\norder-service, namespace commerce"] --> Token["Projected OIDC identity token"]
    Token --> Provider["Java OIDC credential provider"]
    Provider --> STS["STS AssumeRoleWithOIDC\nwhen supported"]
    Trust["RAM OIDC provider + role trust\nissuer/audience/subject"] -. "Verify" .-> STS
    STS --> Session["Temporary RAM role session"]
    Session --> OSS["OSS prefix for order-service"]
```

### 19.1. Không tự tạo ServiceAccount và coi như đã gắn RAM role

Cần đúng ACK product/cluster support, OIDC integration, annotation/config map/identity injection, RAM OIDC provider, role trust, SDK provider và STS endpoint. Các tên ServiceAccount annotations và environment variables **thay đổi theo phiên bản/cơ chế**; chỉ copy từ tài liệu ACK RRSA chính thức tương ứng.

### 19.2. Trust policy là biên bảo mật quan trọng

Trust phải kiểm tra thích hợp:

- OIDC issuer thực của cluster.
- Audience dự kiến cho STS exchange.
- Subject/namespace/ServiceAccount chính xác.
- Target RAM role và allowed principals.
- TTL/token rotation và clock skew.
- Không cho phép wildcard toàn bộ cluster nếu có thể giới hạn workload.

Nếu mọi ServiceAccount đều assume được role quản trị, RRSA đã mất ý nghĩa cô lập. Không chỉ dùng annotation role ARN trong Pod để tuyên bố đã an toàn nếu trust policy vẫn quá rộng.

### 19.3. Những trường hợp RRSA thất bại

- OIDC issuer chưa bật hoặc cấu hình sai.
- Projected token file không tồn tại/không readable.
- Audience không khớp trust.
- Pod dùng sai ServiceAccount.
- Role trust chỉ cho namespace khác.
- SDK không hỗ trợ token exchange source.
- STS endpoint không reachable hoặc Region sai.
- Node clock lệch; token chưa có hiệu lực/đã hết hạn.
- Một env AccessKey từ CI tràn vào pod và chain chọn sai source.

Không sửa bằng cách gắn RAM admin role vào ACK node rồi cho mọi pods dùng chung.

## 20. SAE và managed application roles

Alibaba Cloud Serverless Application Engine (SAE) là môi trường triển khai/scale ứng dụng, **không đồng nghĩa** với máy ECS mà bạn tự quản. Cách workload nhận credentials có thể qua role/identity/credential injection được sản phẩm và SDK hỗ trợ.

Trước khi chọn provider trên SAE:

1. Kiểm tra tính năng app/service RAM role và cách bind identity của đúng SAE edition/Region.
2. Kiểm tra env/metadata/credential endpoint nào thực sự được runtime expose.
3. Kiểm tra `credentials-java` bản chọn có provider tương thích hay cần explicit provider.
4. Đảm bảo role chỉ có quyền cần thiết cho service.
5. Test startup sau scale-from-zero/redeploy và refresh khi token gần hết hạn.
6. Kiểm tra private network tới STS/target OpenAPI khi cần.
7. Không hardcode ECS metadata endpoint như thể SAE luôn expose giống ECS.
8. Test sau credential rotation/permission change, không chỉ lần khởi động đầu.

**SAE có tự động scale không có nghĩa SDK mặc định tự nhận đúng RAM role.** Phải xác minh trên môi trường runtime và product documentation.

## 21. Function Compute và service execution role

Function Compute có runtime/service role concepts tùy generation/edition. Khi function gọi OSS, RDS OpenAPI hay EventBridge, role/temporary credentials từ runtime là hướng ưu tiên nếu feature hỗ trợ.

### 21.1. Những điều cần phân biệt

- **Service execution role:** quyền function runtime gọi Alibaba APIs.
- **Event trigger/invocation role:** quyền EventBridge, API Gateway hoặc nguồn khác invoke function.
- **Function identity:** tên function/service và tenant boundaries.
- **API caller identity:** người dùng gửi HTTP request vào function, không nên được tự động trao quyền service execution role.
- **Cloud resource policy:** quyền OSS bucket/RDS resource còn phải phù hợp.

Không trao RAM role có quyền `oss:DeleteObject` cho function chỉ dùng ghi hóa đơn vì thấy permission denied. Cấp đúng action và prefix, log audit và có guard chống payload do untrusted caller thao túng path.

### 21.2. Provider lifecycle trong serverless

- Không giả định container/function instance sống lâu.
- Token có thể được refresh theo runtime mechanism và SDK provider.
- Client singleton có thể giúp tái sử dụng connections nhưng phải hỗ trợ refresh và lifetime.
- Function retry có thể thực hiện API side effect nhiều lần; cần idempotency.
- Cold start và STS latency có thể ảnh hưởng p95, nên đo và hạn chế gọi STS per invocation.

## 22. CI/CD pipelines và external federation

CI chạy ngoài Alibaba Cloud (chẳng hạn một Git provider hoặc self-hosted runner) có thể không có ECS role. Các hướng:

1. Workload identity federation/OIDC để đổi identity token ngắn hạn lấy STS role session nếu tổ chức và Alibaba Cloud integration hỗ trợ.
2. Temporary credentials từ secure secret manager có TTL và scope rõ.
3. Managed CI runner trên ECS/ACK có role/SA riêng.
4. Manual approval cho thao tác production nguy hiểm.

**Không đặt RAM user AccessKey dài hạn làm repository secret “vĩnh viễn” nếu có giải pháp federation phù hợp.** Nếu buộc dùng, giới hạn quyền, rotate, audit và chuẩn bị lộ key/thu hồi.

### 22.1. Bảo vệ pipeline khỏi untrusted PR

Một PR từ fork/nguồn chưa tin cậy không được đọc production credential hoặc assume prod role chỉ vì CI job chạy build tests. Tách job verify code không có secrets khỏi job deploy có approval và trusted branch/environment. OIDC trust phải giới hạn subject/repository/environment nếu provider hỗ trợ.

### 22.2. Không để token trong build artifacts

Temporary credentials có thể bị ghi vào:

- Maven/Gradle debug logs.
- Docker layers hoặc build args.
- Test reports/snapshots.
- Shell environment dumps.
- Artifact archives.
- Exception/error telemetry.

Tất cả đều có thể sống lâu hơn token TTL và lộ các thông tin khác. Redaction và artifact scanning vẫn quan trọng.

## 23. Multi-account và multi-Region: một provider có đủ không?

Một workload có thể gọi:

- OSS account A ở Region A.
- ECS account B ở Region B.
- CloudMonitor của shared observability account.
- STS endpoint để assume role vào account khác.

**Không tự dùng một default provider với quyền toàn tổ chức**. Thay vào đó thiết kế source provider theo workload identity, rồi explicit assumed-role providers cho từng target account/action. Mỗi provider có cache/expiration và role session riêng.

```mermaid
flowchart TB
    App["Spring Boot in account A"] --> Base["Base workload identity"]
    Base --> ClientA["OSS client A\nleast privilege"]
    Base --> STSB["Assume role B"]
    Base --> STSC["Assume role C"]
    STSB --> ClientB["ECS read-only client B"]
    STSC --> ClientC["CloudMonitor client C"]
```

### 23.1. Region không phải tự động nằm trong credential

RAM identity/STS session xác định principal và quyền, còn OpenAPI client cần endpoint/Region đúng. Một credential hợp lệ cho account A không chứng minh resource tồn tại ở Region B; một số services mang tính global, số khác Region-scoped.

### 23.2. Cross-account failure handling

- `AccessDenied` ở AssumeRole có thể do source policy/trust target.
- AssumeRole thành công nhưng API deny có thể do role permissions/resource conditions.
- Target endpoint sai có thể tạo `InvalidRegionId` hoặc network timeout, không phải credentials issue.
- KMS key của bucket/RDS target có thể yêu cầu quyền bổ sung.
- Session role name không thay thế evidence của account ID và ARN.

## 24. Refresh/caching: tránh STS trên mỗi request

Temporary credentials phải được thay mới khi gần hết hạn. Provider tốt thường có **caching và proactive/lazy refresh** theo hợp đồng thư viện.

### 24.1. Vì sao không gọi STS mỗi API call?

Nếu ứng dụng xử lý 2.000 requests/s và mỗi request gọi STS trước khi gọi OSS, bạn tạo 2.000 STS calls/s không cần thiết, tăng latency, quota pressure, tiền vận hành và blast radius khi STS endpoint gặp lỗi.

```text
BAD:
HTTP request -> STS assume -> OSS request
HTTP request -> STS assume -> OSS request
HTTP request -> STS assume -> OSS request

BETTER (provider lifecycle):
App/provider -> obtain temporary STS session
HTTP requests -> reuse valid credential -> OSS requests
Near expiration -> refresh once/according to SDK
```

### 24.2. Cửa sổ refresh

Một provider có expiration `T_expire` có thể làm mới từ `T_expire - margin` để chịu network latency/clock skew. Margin phù hợp phụ thuộc STS TTL, độ trễ mạng, clock skew, endpoint và cách SDK xử lý refresh; không áp một ngưỡng cố định cho mọi phiên.

**Không tự ghi đè caching policy của SDK bằng timer mỗi giây** nếu thư viện đã cung cấp rotation; việc custom refresh sai có thể làm nhiều threads đồng thời gọi STS.

### 24.3. Refresh concurrency

```mermaid
sequenceDiagram
    participant T1 as Thread A
    participant T2 as Thread B
    participant P as Credential provider
    participant STS as STS
    T1->>P: Get valid credential
    T2->>P: Get valid credential
    Note over P: Cache expired / refresh needed
    P->>STS: One refresh operation (desired behavior)
    STS-->>P: New session + expiry
    P-->>T1: Credential snapshot
    P-->>T2: Credential snapshot
```

Sơ đồ thể hiện **mong muốn concurrency**; muốn khẳng định provider thư viện có single-flight caching hay thread-safe phải kiểm tra đúng version. Nếu tự viết custom provider, cần đảm bảo atomic credential snapshots, no token/secret mismatching và concurrent refresh có giới hạn.

### 24.4. Refresh failure policy

- Token còn hợp lệ và refresh tạm lỗi: có thể tiếp tục dùng đến expiration nếu SDK cho phép; log cảnh báo.
- Token hết hạn: **fail closed**, không ký bằng credential hết hạn và không dùng developer static key để fallback.
- STS outage kéo dài: admission control/circuit breaker và on-call.
- Role trust thay đổi làm refresh bị deny: điều tra IAM/config drift.
- Thao tác tạo/xóa tài nguyên phải tránh retry mù nếu kết quả API không chắc chắn.

## 25. Phân biệt lỗi nguồn credential và lỗi API

| Lớp | Vấn đề | Ví dụ symptom |
| --- | --- | --- |
| Provider selection | Không có nguồn | No credential source configured |
| Source parsing | Env/profile sai | Missing secret/security token |
| Metadata access | ECS/ACK endpoint không tới | Connection refused/timeout |
| STS exchange | Trust/audience/role sai | AssumeRole denied |
| Refresh | Token hết hạn hoặc clock lệch | InvalidSecurityToken/ExpiredToken |
| OpenAPI signing | Sai secret/token/SDK version | SignatureDoesNotMatch |
| RAM authorization | Thiếu action/resource permission | Forbidden/AccessDenied |
| Endpoint/Region | URL sai/dịch vụ không có Region | InvalidRegion/network error |
| Network/TLS | Proxy, DNS, certificate | Handshake failure/timeout |
| Business API semantics | Resource ID sai/quota | ResourceNotFound/Throttling |

**Chẩn đoán theo lớp từ gần ứng dụng đến API**, không mặc định mọi 403 là key sai, mọi timeout là provider sai, mọi 404 là resource thật không tồn tại.

## 26. Bảo mật khi dùng default chain

### 26.1. Tránh credential shadowing

Một workload có attached role ít quyền, nhưng một static AccessKey nằm trong env và được chain ưu tiên. Kể cả gọi API thành công, đó là **credential shadowing**: app đang dùng nguồn khác với security design.

Cách phòng:

1. Môi trường production không inject static AccessKey trừ khi có exception được phê duyệt.
2. Pin provider/source mà production được phép.
3. Khi boot, phát metric/log **credential source type và role/account identity đã xác minh**, không log actual token/secret.
4. Fail startup nếu credential principal khác allowlist.
5. Test thứ tự chain khi có env/profile đồng thời với runtime role.
6. Tách execution identity của CI và app runtime; không chia sẻ environment.
7. Scan deployment manifests/secrets để phát hiện static key injection.

### 26.2. Không fallback từ ít quyền sang nhiều quyền

Nếu STS assume role `OrderWriter` fail, việc thử tiếp RAM user admin AccessKey sẽ khiến nhiệm vụ “tự chữa” bằng privilege escalation. Provider chain là **tính tiện lợi**, không phải quyền được tự nâng khi bị deny.

### 26.3. Không log credential object

Một số object chứa secret trong memory. Không dùng:

```java
// KHÔNG làm như sau trong production:
log.debug("Credential = {}", credentialObject);
System.out.println(System.getenv()); // có thể in secrets
```

Chỉ log metadata an toàn như source type, role name đã được validate, expiration **nếu không nhạy cảm**, endpoint, request ID và error classification. Credential IDs đôi khi cũng cần mask vì là credential metadata; tuyệt đối không log AccessKey Secret và STS token.

## 27. Metadata endpoint và phòng chống SSRF

Metadata services trên ECS/containers có thể cung cấp temporary credentials cho workload. Nếu một app cung cấp tính năng “fetch arbitrary URL” hoặc proxy không kiểm soát, attacker có thể ép server gọi metadata endpoint.

### 27.1. Threat model

```mermaid
flowchart TD
    Attacker["Untrusted user"] --> Fetch["App URL fetch endpoint"]
    Fetch -->|If unrestricted| Meta["Instance metadata endpoint"]
    Meta --> Cred["Temporary role credentials"]
    Cred --> Abuse["Cloud API actions\nwithin attached role permissions"]
    Controls["URL allowlist, egress, metadata controls,\nleast privilege and monitoring"] -. "Block attack path" .-> Fetch
```

### 27.2. Các biện pháp

- Validate full URL: scheme, hostname, ports, DNS resolution và redirects.
- Chặn private/link-local/metadata addresses khi tính năng không cần.
- Không dựa chỉ vào regex chặn chuỗi `169.254`; DNS rebinding và IPv6 aliases có thể bypass.
- Cấu hình egress restrictions ở VPC/host/container theo thiết kế, không vô tình chặn SDK legitimate metadata provider.
- Sử dụng security-enhanced instance metadata service theo Alibaba Cloud ECS supports.
- Với nhiều workloads một node, chọn per-workload identity nếu có.
- Role permissions tối thiểu để token bị lấy cắp cũng giảm blast radius.
- Theo dõi Cloud API audit/actions bất thường, không chỉ HTTP access logs.

## 28. Identity verification: biết SDK đang dùng principal nào

Kiểm tra hiệu quả của provider bằng cách xác minh:

- Target Alibaba Cloud **account ID** và RAM role/user principal được SDK thực sự sử dụng.
- Các API actions được phép/chặn bằng test read-only có scope.
- Resource IDs và Region của mục tiêu.
- Token expiry/caching behavior qua metrics được SDK hỗ trợ.
- Network path, endpoint và environment boundaries.

### 28.1. API xác minh identity

Alibaba Cloud STS có những API phù hợp để truy xuất caller identity trong các SDK/Regions được hỗ trợ; tên API request/response cụ thể như `GetCallerIdentity` phải được xác minh theo version. Nếu không có API tương thích hoặc thiếu permission, dùng test action có scope và audit trail thay vì in AccessKey.

### 28.2. Identity fingerprint an toàn

```json
{
  "environment": "production",
  "service": "document-service",
  "credentialSource": "ecs-instance-role",
  "accountAlias": "prod",
  "expectedRole": "OrderServiceOssWriter",
  "region": "cn-example-1",
  "verification": "PASS",
  "secretMaterialLogged": false
}
```

Đây là **log mẫu nội bộ**, không phải output SDK. `cn-example-1` là placeholder giả; không dùng nó làm Region API thật.

## 29. Một nguồn credential cho nhiều OpenAPI clients

Ứng dụng dùng OSS, ECS read-only và STS. Có thể quản lý bằng bean/provider factory, nhưng **permission scope có thể cần tách**:

```text
Spring Boot application
    |
Base workload identity provider
    |
    +-- OSS writer adapter (role scoped to bucket/prefix)
    |
    +-- ECS describe adapter (read-only role, possibly cross-account)
    |
    +-- STS role exchange adapter (only if needed)
```

**Không luôn hợp lý dùng một credential có union tất cả quyền**. Nếu ECS Describe ở account khác, explicit AssumeRole provider giúp tách role. Nếu các clients trong cùng service/account chia sẻ đúng cùng trust/permission scope, reuse source provider giảm STS calls.

### 29.1. Clients và lifecycle

- Khởi tạo khi application start và reuse theo thread-safety docs.
- Không construct `credentials.Client` trên mỗi HTTP request.
- Đóng HTTP connections/client resources lúc shutdown khi SDK hỗ trợ.
- Khi token refresh, service client phải lấy credential mới từ provider theo contract thay vì copy một lần rồi giữ token cũ.
- Không đóng shared provider trong một adapter nếu adapter khác còn dùng.
## 30. Thiết kế provider abstraction đúng ranh giới

Không để business service tự đọc biến môi trường, đọc token hay ký request. Đặt interface nghiệp vụ để **hạ tầng cloud là chi tiết triển khai**:

```java
public interface ObjectStorage {
    ObjectReceipt putDocument(String tenantId, String key, byte[] content);
}

public record ObjectReceipt(String bucket, String key) {}
```

Một adapter OSS sử dụng SDK và credential provider được inject. Unit tests dùng fake `ObjectStorage`, không cần tạo AccessKey giả rồi vô tình kích hoạt HTTP request ra cloud thật.

### 30.1. Chọn provider theo chính sách ứng dụng

Một ứng dụng có thể định nghĩa các mode **nội bộ**:

```yaml
# ỨNG DỤNG TỰ ĐỊNH NGHĨA, không phải property của Alibaba SDK.
cloud:
  identity:
    mode: workload-role-required
    expected-account: production
    allow-static-access-key: false
  target:
    region: <approved-region>
    oss-bucket: <approved-bucket>
```

- `local-test`: không tạo live credentials, dùng fake adapter.
- `local-lab`: chấp nhận temporary scoped identity/profile.
- `workload-role-required`: xác minh ECS/ACK/SAE/FC identity phù hợp, từ chối static key ngoài exception.
- `cross-account`: explicit AssumeRole provider cho target resource.
- `dr`: dùng identity/role được provision ở DR Region, không mượn AccessKey production.

**Đây là policy wrapper**, không phải cách tự triển khai lại SDK credential chain. Nếu `credentials-java` hỗ trợ explicit provider đáp ứng yêu cầu, nên sử dụng nó thay vì tự viết STS logic.

### 30.2. Chống “thành công nhờ quyền sai”

Một lỗi nguy hiểm hơn 403 là request trả success nhưng đang dùng RAM user admin credential của CI thay vì RAM role của runtime. Vì vậy cần kiểm chứng expected principal/account/role ở startup hoặc pre-deployment, có audit, không chỉ kiểm tra action có thành công hay không.

## 31. Bảng chọn nguồn theo môi trường

| Môi trường | Nguồn danh tính ưu tiên khi được hỗ trợ | Kiểm tra bắt buộc |
| --- | --- | --- |
| Unit test | Fake adapter/credential source | Không gọi cloud thật |
| Developer laptop | Temporary scoped profile/federation | Sandbox account, không prod write |
| CI build untrusted code | Không cloud credential | Không cho PR từ fork assume role |
| CI deploy | OIDC/STS hoặc dedicated role | Protected environment, approval |
| ECS production | Attached RAM instance role | Metadata security, no env shadowing |
| ACK production | RRSA/OIDC per ServiceAccount | Trust issuer, subject, audience |
| SAE production | Managed application identity/role theo product | SDK runtime integration đúng |
| Function Compute | Execution role theo runtime | Không nhầm với trigger/invoke role |
| Cross-account service | Workload role → explicit AssumeRole | Trust + target permission |
| Hybrid/on-prem | Approved federation hoặc STS broker | TTL, audit, network, fail-safe |
| DR Region | DR-specific role/trust/endpoint | Reconciliation và RTO/RPO |

Không mặc định mỗi nguồn đều được **default chain** hỗ trợ ở phiên bản đang chọn. “Có workload identity” cũng không có nghĩa “Java SDK tự nhận” nếu chưa có provider integration đúng.

## 32. Mô phỏng precedence không cần secrets thật

Để học cơ chế provider chain, dùng mô hình chỉ trả **nhãn identity giả**, không trả AccessKey.

```java
import java.util.List;
import java.util.Optional;

// MÔ HÌNH GIẢNG DẠY: KHÔNG dùng class này để thay
// com.aliyun.credentials.Client trong ứng dụng thật.
interface CandidateSource {
    String name();
    Optional<String> identityMarker();
}

final class DemonstrationChain {
    private final List<CandidateSource> sources;

    DemonstrationChain(List<CandidateSource> sources) {
        this.sources = List.copyOf(sources);
    }

    Optional<String> resolveMarker() {
        for (var source : sources) {
            var marker = source.identityMarker();
            if (marker.isPresent()) return marker;
        }
        return Optional.empty();
    }
}
```

### 32.1. JUnit test cho mô hình

```java
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DemonstrationChainTest {
    @Test
    void firstConfiguredWins_onlyInThisTeachingModel() {
        CandidateSource env = new CandidateSource() {
            public String name() { return "env"; }
            public Optional<String> identityMarker() {
                return Optional.of("sandbox");
            }
        };
        CandidateSource role = new CandidateSource() {
            public String name() { return "role"; }
            public Optional<String> identityMarker() {
                return Optional.of("production-role");
            }
        };
        var chain = new DemonstrationChain(List.of(env, role));
        assertEquals("sandbox", chain.resolveMarker().orElseThrow());
    }
}
```

Kết quả chỉ chứng minh thứ tự **trong danh sách giả lập**; không chứng minh Alibaba Cloud Credentials Java mặc định thử env trước role. Muốn kết luận thứ tự thực phải test **exact SDK version và runtime conditions**.

### 32.2. Vì sao không nên tự làm một custom provider production?

Provider thực cần xử lý token expiry, refresh margin, STS signer, thread safety, error classification, metadata access, role trust, source precedence và secret lifecycle. Logic sai ở một nhánh có thể ảnh hưởng hàng trăm services. Chỉ tự viết provider khi official SDK không đáp ứng, đã có review/kiểm thử và không tự tạo protocol không được nhà cung cấp hỗ trợ.

## 33. Kiểm thử chuỗi thực của Java SDK

Quy trình kiểm thử một release:

1. Pin `credentials-java`, service SDK và JDK versions.
2. Đọc docs/source/tests của đúng release trong vòng review kỹ thuật.
3. Chạy test ở process/container **không kế thừa** credentials máy developer.
4. Test env source hợp lệ với temporary sandbox identity.
5. Test profile source **nếu provider version hỗ trợ**.
6. Test role source trên ECS/ACK sandbox theo khả năng.
7. Test **env + role** cùng tồn tại để xác minh precedence.
8. Test chỉ có AccessKey ID nhưng không có secret.
9. Test expired token/security token thiếu.
10. Test metadata/STS timeout và khả năng recovery.
11. Test token refresh khi chạy lâu hơn TTL hoặc mô phỏng clock qua test hook.
12. Test 10+ concurrent requests đúng lúc refresh.
13. Test IAM explicit deny và resource mismatch.
14. Test sai Region/endpoint để phân biệt với authentication failures.
15. Kiểm tra principal và audit, không in key/token.
16. Ghi compatibility matrix theo phiên bản để chống regression khi nâng SDK.

### 33.1. Startup không nhất thiết kiểm tra credential

Một số SDK có thể **lazy resolve** credential ở request đầu tiên. Vì vậy `new Client()` thành công không có nghĩa token đã được cấp, trust đúng hay RAM policy cho phép. Acceptance test phải thực hiện identity/read-only API theo scope sandbox.

### 33.2. Sample results template

| Case | SDK version | Expected principal | Observed principal | Result |
| --- | --- | --- | --- | --- |
| Env only | Pinned | Sandbox RAM role/user | Thực nghiệm | PASS/FAIL |
| Profile only | Pinned | Local lab identity | Thực nghiệm | PASS/FAIL |
| Env + role | Pinned | Theo policy | Thực nghiệm | PASS/FAIL |
| Partial env | Pinned | Defined fail/fallback | Thực nghiệm | PASS/FAIL |
| Expired STS | Pinned | Refresh/fail closed | Thực nghiệm | PASS/FAIL |
| STS unreachable | Pinned | No admin fallback | Thực nghiệm | PASS/FAIL |

Không điền “PASS” trước khi chạy thật. Đừng coi thứ tự đã đúng ở V1 là tự đúng ở V2.

## 34. Principal verification và contract của môi trường

Cần ràng buộc một application release với **expected credential identity**:

```text
Workload: document-service
Environment: production
Expected account: production account
Expected principal: approved OSS writer role
Allowed actions: PutObject on approved bucket/prefix
Forbidden actions: DeleteBucket, PutBucketAcl, broad ECS admin
Default credential source: validated workload identity
```

### 34.1. Cách kiểm chứng

- Gọi API nhận diện caller như STS identity API **nếu SDK/product hỗ trợ và role được phép**, hoặc dùng read-only test API/audit.
- Đối chiếu account/role ID/ARN của principal thực.
- Đối chiếu target resource/Region.
- Test một action không được phép trong sandbox, phải bị deny.
- Log role alias/source type ở dạng được cho phép; không log temporary token.

**Không chỉ kiểm tra role name.** Một role tên `ReadOnly` vẫn có thể gắn policy admin. **Không chỉ kiểm tra account ID** nếu trong account có nhiều roles quyền khác nhau.

### 34.2. Không dùng destructive probes

Không dùng `DeleteBucket`, `DeleteInstance` hoặc thay security groups trên production để kiểm tra identity. Nếu cần xác minh quyền ghi, dùng một object/key test có scope, cleanup theo change approval và idempotency.

## 35. Refresh và token lifecycle trong long-running Java apps

Token STS có thời gian sống hữu hạn, còn Spring Boot API có thể chạy nhiều tháng.

```mermaid
sequenceDiagram
    participant App as Spring Boot threads
    participant P as Credential provider
    participant STS as STS endpoint
    participant OSS as OSS API
    App->>P: Get credential
    P->>STS: Obtain/refresh session when needed
    STS-->>P: Temporary credential + expiration
    P-->>App: Credential snapshot
    App->>OSS: Signed request
    Note over App,P: Cache while valid
    App->>P: Get credential near expiry
    P->>STS: Refresh with bounded concurrency
    STS-->>P: New session
    P-->>App: Updated credential
```

Sơ đồ mô tả **hành vi mong muốn**. Mỗi SDK có cách cache/refresh khác, cần test đồng thời và xác minh SDK client lấy credential mới khi ký, không giữ static snapshot.

### 35.1. Concurrent refresh

Nếu 100 Java threads thấy session sắp hết hạn cùng lúc, một provider thiếu synchronization có thể phát 100 STS requests. Official provider có thể đã có caching; không tự thêm timer/lock làm hỏng thread safety. Nếu tự viết wrapper, dùng một refresh operation và phân phối snapshot atomic, không ghép AccessKey ID từ session A với secret/token session B.

### 35.2. Refresh failure policy

| Trạng thái | Xử lý |
| --- | --- |
| Token còn hiệu lực, STS tạm lỗi | Có thể tiếp tục theo SDK contract, alert sớm |
| Token đã hết hạn | Fail closed, không gọi API bằng token cũ |
| STS trả throttling | Backoff/jitter và hạn chế concurrency |
| Trust policy bị revoke | Tôn trọng deny, không fallback admin |
| Metadata endpoint mất | Debug network/IMDS, retry bounded |
| Nhiều pods restart cùng lúc | Startup jitter, tránh refresh storm |
| App nhận `InvalidSecurityToken` | Kiểm tra expiry/secret/token consistency |

**Không tự tăng thời hạn STS** bằng cách sửa timestamp trên client. Expiration được phía dịch vụ xác minh.

### 35.3. Không lấy STS trên mỗi request

Giả sử 2.000 business requests/giây mà mỗi request đều AssumeRole, bạn tạo 2.000 STS calls/giây không cần thiết. Reuse provider/client theo lifecycle phù hợp để giảm latency, quota pressure và failure surface.

## 36. Fail-closed và fallback: một chính sách bảo mật

Một provider chain có thể gặp ba kiểu lỗi:

```text
NO_SOURCE_CONFIGURED:
  No env/profile/role found; fail safely.

SOURCE_CONFIGURED_BUT_INVALID:
  Partial env, malformed profile, expired token; do not mask
  as a different identity unless explicitly approved and tested.

SOURCE_UNAVAILABLE:
  STS/metadata timeout; retry bounded on expected identity,
  do not silently switch to RAM admin static key.
```

### 36.1. AccessDenied sau khi ký không phải signal fallback

Khi OpenAPI trả `AccessDenied` cho action `oss:PutObject`, identity có thể hoàn toàn hợp lệ nhưng không có quyền. Đây là kết quả của authorization, **không phải lý do thử một nguồn credential mạnh hơn**.

### 36.2. Production strict mode

Một policy nghiêm có thể bắt buộc:

- Chỉ RAM role/STS workload identity được chấp nhận.
- Không có static AK từ env/profile.
- Account ID và role ARN nằm trong allowlist.
- Role permissions trong IaC được review.
- Khi không thỏa, không chạy các chức năng có side effect.
- Alarm khi source type/principal khác kỳ vọng.

Default chain giúp portability, nhưng **không thay thế security guardrails**.

## 37. Network path của credential provider

Một OpenAPI call có thể phụ thuộc vào nhiều endpoint:

```text
Spring Boot process
    -> [ECS metadata | projected OIDC token | local profile]
    -> STS endpoint (if role exchange needed)
    -> service OpenAPI endpoint (OSS/ECS/RDS/MSE)
```

Nếu VPC chặn STS, provider có thể fail dù đường tới OSS hoạt động. Nếu client cố dùng ECS metadata endpoint trên một runtime không expose, lỗi thường là timeout/provider failure.

### 37.1. Egress và TLS

- Cho phép đúng endpoint/mode được SDK support.
- Kiểm tra DNS, routing, security groups và proxy.
- Validate TLS certificate hostname/trust chain.
- Không gửi credential exchange qua URL HTTP do user điều khiển.
- Nếu provider dùng credential URI, chỉ dùng endpoint tin cậy và đúng auth contract.
- Proxy logs không được lưu Authorization header/token.
- Không hardcode `NO_PROXY` từ cloud khác mà không xác minh Alibaba Cloud ECS metadata path.

### 37.2. SSRF vẫn là nguy cơ khi source có RAM role

Một HTTP fetch service nhận URL tùy ý từ caller có thể bị dẫn tới metadata endpoint. Bảo vệ bằng allowlist, giới hạn redirects, private/link-local address filtering, DNS rebinding defense, network egress policies và metadata security mode được product hỗ trợ. Không chỉ chặn chuỗi literal `169.254`.

## 38. Secrets Manager và credential provider bổ trợ nhau

Credentials provider giúp ứng dụng có identity đầu tiên để gọi cloud API. Secrets Manager/KMS quản lý **secrets nghiệp vụ** khác như database password, third-party token hoặc encryption keys.

```mermaid
flowchart LR
    App["Java application"] --> Workload["Role/OIDC credential provider"]
    Workload --> SecretAPI["KMS / Secrets Manager"]
    SecretAPI --> DBSecret["Database secret"]
    Workload --> OSS["OSS OpenAPI"]
    App --> DB[("RDS connection")]
```

### 38.1. Bootstrap circular dependency

Nếu ứng dụng cần lấy AccessKey từ Secrets Manager **để gọi chính Secrets Manager**, phải có nguồn credential ban đầu ở nơi khác. Đừng dùng một static admin key ẩn trong image. Ưu tiên workload role/federation được phép đọc **secret cụ thể** rồi sử dụng secret cho dependency tiếp theo.

### 38.2. Không nhầm quyền OSS với KMS

Object mã hóa bằng KMS có thể cần permission KMS riêng, ngoài `oss:GetObject` hoặc `oss:PutObject`. Kiểm tra encryption mode và policy đúng; không cấp `kms:*` cho mọi app chỉ để tránh lỗi decrypt.

## 39. Tách identity cho các bounded contexts

| Service | Nhu cầu cloud API | Quyền KHÔNG nên cấp |
| --- | --- | --- |
| `order-service` | Ghi order documents vào OSS prefix riêng | OSS delete bucket, ECS admin |
| `inventory-service` | Đọc catalog objects nếu cần | Payment ledger secrets |
| `payment-service` | Lấy một secret và ghi ledger events | Toàn quyền OSS/account |
| `analytics-service` | Đọc data export theo scope | Ghi/xóa order RDS |
| `ci-deploy` | Deploy resources qua approval | Runtime payment operation |
| `sre-readonly` | Describe/monitor/audit | Delete/modify production mặc định |

**Role có tên “ReadOnly” chưa chắc chỉ có quyền đọc**. Kiểm tra effective policies/trust. Nếu mọi pod dùng node role có toàn quyền, một lỗ hổng ở analytics có thể trở thành quyền xóa documents của order-service; đó là lý do cần per-workload identity.

## 40. Observability cho credential resolution và refresh

Thiết kế metrics ở ứng dụng:

```text
cloud_credential_resolution_attempts_total
cloud_credential_resolution_failures_total
cloud_credential_refresh_attempts_total
cloud_credential_refresh_failures_total
cloud_credential_time_to_expiry_seconds
cloud_credential_wrong_principal_total
cloud_openapi_auth_failure_total
cloud_openapi_access_denied_total
cloud_openapi_request_latency_seconds
cloud_openapi_throttling_total
```

**Tên trên là custom metrics đề xuất, không phải tên metrics mặc định của Alibaba Cloud SDK.** Nếu SDK không expose source type/expiry an toàn, dùng instrumentation đúng API hoặc đo failure signals; không introspect private fields/secret object để có số liệu.

### 40.1. Alert routing

| Signal | Owner |
| --- | --- |
| No credentials / startup failed | App on-call + platform |
| Wrong principal/source | Security + platform; stop deployment |
| Repeated STS refresh failure near expiry | Platform/SRE |
| ECS metadata timeout | Compute/network owner |
| ACK OIDC AssumeRole denied | IAM/ACK platform owner |
| API `AccessDenied` after policy change | IAM owner |
| Unexpected cloud API calls | Security/audit |
| STS throttling | Platform capacity owner |
| Failed rotation/revocation | Security/credential owner |

Metric labels chỉ dùng `service`, `environment`, `credential_source_type`, `error_class` và target service có cardinality thấp. **Không dùng access key ID đầy đủ, token, session name duy nhất theo request hoặc email** làm metric label.

### 40.2. Latency breakdown

```text
credential_source_latency
+ STS_exchange_latency (only when required)
+ OpenAPI_signing_and_network_latency
+ service_processing_latency
= observed operation latency (approximate conceptual breakdown)
```

Không cộng p95 của từng stage rồi gọi đó là p95 end-to-end; đo theo operation trace/transaction. Clock skew, retries và client cache ảnh hưởng latency.

## 41. Logging và audit: chứng cứ không được lộ secrets

Một log ví dụ:

```json
{
  "timestampUtc": "2026-11-29T04:20:10Z",
  "service": "document-service",
  "environment": "production",
  "credentialSourceType": "ecs-instance-role",
  "expectedAccount": "production",
  "roleAlias": "DocumentOssWriter",
  "apiAction": "oss:PutObject",
  "resourceClass": "approved-prefix",
  "region": "approved-region",
  "result": "AccessDenied",
  "errorClass": "AUTHORIZATION",
  "secretLogged": false
}
```

Đây là **log format tự thiết kế**, không phải output mặc định của Alibaba Cloud Credentials SDK hay ActionTrail. Log request ID khi provider trả về và log policy revision nếu có; không in token/secret/full HTTP Authorization.

### 41.1. ActionTrail và dữ liệu audit

ActionTrail và service logs có thể hỗ trợ truy vết management/API calls theo coverage của từng sản phẩm. **Không mặc định mọi OSS data-plane action hoặc mọi lần SDK chọn provider có log tương ứng**. Để điều tra, ghép app request ID, credential source type, RAM policy changes, product response và service metrics.

### 41.2. Khi nghi key lộ

1. Khoanh vùng nơi lộ: Git, Docker image, logs, CI, metadata.
2. Chặn public access/stop leak, áp incident controls.
3. Revoke/rotate credentials hoặc role permissions theo cơ chế supported.
4. Audit cloud API activity trong khoảng exposure.
5. Tìm secrets trong artifacts/history/backups liên quan.
6. Triển khai role/workload identity mới nếu cần.
7. Không chỉ xóa dòng code gần đây; Git history và build caches vẫn tồn tại.
8. Viết postmortem, thêm static scanning và least-privilege constraints.

## 42. Runbook: Java SDK không tìm thấy credential

### 42.1. Khoanh vùng

- SDK V1 hay OpenAPI V2/Tea? `credentials-java` version nào?
- App local, CI, ECS, ACK, SAE hay Function Compute?
- Default chain hay explicit provider?
- Lỗi lúc tạo client hay request đầu tiên?
- Source expected theo policy là gì?
- Có SDK upgrade/role rotation/VPC change gần đây không?

### 42.2. Các bước

1. Xác minh pinned dependency versions và deployment image.
2. Kiểm tra sự **tồn tại** của env variables, không dump giá trị.
3. Kiểm tra profile/file permissions và cơ chế SDK có hỗ trợ profile không.
4. Với ECS, xác minh attached RAM role + metadata service reachability.
5. Với ACK, xem ServiceAccount, projected OIDC token, trust conditions.
6. Với SAE/FC, kiểm tra runtime identity contract theo edition.
7. Kiểm tra STS/metadata DNS, proxy, TLS, network và host clock.
8. Xem provider error classification trong sanitized logs.
9. Test identity/read-only API trên lab.
10. Không sửa bằng cách paste administrator AccessKey vào `application.yaml`.

## 43. Runbook: `InvalidSecurityToken` / `ExpiredToken`

Nguyên nhân có thể:

- STS session đã hết hạn nhưng client cache snapshot cũ.
- Provider không refresh vì lỗi implementation.
- Client ký request bằng AccessKey ID/Secret nhưng thiếu security token.
- Secret/token/ID đến từ các sessions khác nhau.
- Clock skew hoặc đồng hồ Pod lệch.
- IAM/trust/STS network thay đổi.
- SDK version bug hoặc endpoint/signature format không tương thích.

**Thao tác:** thu thập request ID, token expiration metadata theo cách không lộ secret, xác minh refresh source, kiểm tra STS quota/network/time, canary restart/refresh khi có kế hoạch, kiểm tra auth success và business SLO. Không fallback sang key lâu dài để che lỗi.

## 44. Runbook: `AccessDenied` dù credential hợp lệ

1. Xác minh principal account/role thực qua read-only call/audit.
2. Xác định action/resource ARN/Region mà service thực gọi.
3. Kiểm tra RAM policy allow/explicit deny/conditions.
4. Kiểm tra trust policy riêng khi AssumeRole bị deny.
5. Kiểm tra session policy, resource policy hoặc KMS permissions khi liên quan.
6. Xem provider request ID và audit records được phép.
7. Sửa **permission tối thiểu** và verify trên sandbox.
8. Không rotate AccessKey để “sửa” lỗi thiếu policy.
9. Không cấp `oss:*`/`ecs:*` toàn account vì một API denied.
10. Cập nhật integration test để chặn tái diễn.
## 45. Runbook: ECS instance RAM role metadata timeout

Khi Java application trên ECS không lấy được credentials:

1. Xác nhận ECS instance được gán đúng RAM role.
2. Kiểm tra metadata service đã bật, security mode và cách SDK hỗ trợ.
3. Kiểm tra DNS, routing, proxy, firewall, network namespace của process.
4. Xác nhận container không kế thừa AccessKey env làm shadow attached role.
5. Kiểm tra instance clock/time sync và quyền network vào metadata.
6. Kiểm tra phiên bản `credentials-java`, transport configuration và timeout.
7. Xem provider error class, không in metadata credential response.
8. Thử sửa/khởi động lại trên **canary instance**, không reboot toàn bộ production.
9. Verify đúng role bằng identity/read-only API rồi theo dõi business API success.
10. Ghi incident/root cause và thêm regression test.

**Không mở endpoint web để trả nguyên JSON của metadata service phục vụ debug.** Metadata response có thể chứa temporary AccessKey Secret và security token. Nếu application có tính năng fetch arbitrary URL, cần chống SSRF, DNS rebinding và redirect tới metadata endpoint.

## 46. Runbook: ACK RRSA/OIDC không AssumeRole được

### 46.1. Checklist

- ACK cluster/edition có hỗ trợ RRSA/OIDC không?
- Issuer/cluster OIDC provider đã được trust theo hướng dẫn Alibaba Cloud chưa?
- Pod chạy ServiceAccount nào trong namespace nào?
- Token projection có được mount/readable, thời hạn token có hợp lệ?
- Audience/subject/issuer trong token có khớp trust?
- RAM role có cho đúng OIDC principal AssumeRole không?
- Java Credentials SDK có provider nhận token theo đúng version không?
- STS endpoint có reachable và cấu hình Region/permissions đúng không?
- Host clock có bị lệch hoặc token đã expire?
- Một env static key có chiếm thứ tự chain không?
- Sau token rotation, provider có refresh không?

### 46.2. Negative trust test

Ngoài test `document-writer` assume được role OSS writer, hãy thử `analytics-reader` hoặc cùng ServiceAccount ở namespace khác. Nếu trust được giới hạn đúng, principal không được phép **phải bị deny**. Positive test đơn lẻ chưa chứng minh workload isolation.

### 46.3. Không khắc phục bằng node admin role

Gán `AdministratorAccess` cho ACK node RAM role để mọi Pod truy cập được STS/OSS sẽ phá cô lập. Sửa OIDC issuer/trust/ServiceAccount mapping hoặc SDK provider integration; không nới quyền vô điều kiện.

## 47. Runbook: nâng Java Credentials SDK gây đổi provider source

Một upgrade có thể ảnh hưởng source precedence, config/profile parser, env key names, metadata mode, retry/backoff, refresh margin, eager/lazy resolution hoặc signature compatibility.

Quy trình:

1. Pin và so dependencies cũ/mới.
2. Đối chiếu tài liệu/release notes đúng version.
3. Chạy lại precedence matrix ở môi trường sandbox cô lập.
4. Xác minh expected principal/account/role trên canary.
5. Test invalid/partial env, expired token, metadata outage và STS retry.
6. Kiểm tra có AccessKey shadowing sau deployment không.
7. Nếu principal sai, **chặn release/rollback SDK**, không cấp thêm quyền cho identity sai.
8. Cập nhật tests, version matrix, security review và audit.

## 48. HA/DR: identity và API client cũng là dependency

Một DR Region có thể phục hồi ứng dụng và database nhưng không thể gọi OSS nếu RAM role, trust, STS path hoặc endpoint khác với Region gốc.

| Thành phần | Kế hoạch cần có |
| --- | --- |
| ECS | Instance role attachment, metadata security |
| ACK | OIDC issuer, RAM OIDC provider, RRSA service account trust |
| SAE/Function Compute | Runtime execution identity/role tương thích |
| RAM | Role policies, trust principals và conditions |
| STS | Network endpoint, session refresh và quota |
| Application config | Client SDK, service endpoint và allowed Region |
| OSS/RDS/MSE | Target resources, resource policies và KMS permissions |
| Secrets | KMS/secret access và rotation ở DR |
| Audit | Logs, IAM change trail, monitoring/alerts |
| Data consistency | Correct account/bucket/DB và RPO/RTO |

### 48.1. Diễn tập

1. Provision IAM/role/trust bằng IaC có review.
2. Khởi động synthetic Java workload tại môi trường DR.
3. Kiểm chứng principal và gọi API read-only trên resource lab.
4. Test action allowed và denied đúng IAM policy.
5. Giả lập metadata/STS unavailable trong lab, quan sát fail-safe.
6. Test token expiry và refresh khi runtime chạy lâu.
7. Test wrong Region/account guard.
8. Ghi time-to-first-authorized-API-call trong tổng RTO.
9. Không sao chép static AccessKey production sang DR để “tiện”.
10. Cleanup lab resources mà không xóa shared roles/OIDC provider.

**Multi-AZ availability không đồng nghĩa cross-Region IAM, STS và dữ liệu luôn tự đồng bộ.** DR phải được kiểm chứng theo business workflow, không chỉ mở được port ứng dụng.

## 49. Hiệu năng, quota và chi phí của credential provider

Giả định ứng dụng xử lý **1.200 business requests/s**. Nếu mỗi request lại gọi STS AssumeRole, bạn tạo **1.200 STS calls/s** ngoài API chính, tăng latency/quota pressure và rủi ro khi STS unavailable.

Tối ưu:

- Reuse credential provider/client theo SDK lifecycle và thread-safety.
- Cache temporary session theo hợp đồng official provider.
- Refresh gần expiration với margin phù hợp, không quá thường xuyên.
- Giới hạn concurrent STS refresh và áp backoff/jitter.
- Tránh một identity API check trên **mọi** business request.
- Tránh toàn bộ 300 pods refresh cùng thời điểm.
- Đo STS/metadata latency riêng với product API latency.
- Không dùng shared public cache chứa STS secrets để giảm refresh.
- Pin dependencies và tránh recreate client mỗi HTTP request.

### 49.1. Nguồn chi phí

| Hạng mục | Tác động |
| --- | --- |
| ECS/ACK/SAE compute | Client initialization, signing, TLS, refresh |
| STS/metadata | Requests, rate/quotas, timeouts và retry |
| Network | Egress/proxy/cross-Region khi áp dụng |
| KMS/Secrets Manager | Additional API operations và secret rotation |
| Logs/ARMS/SLS | Authentication errors, traces và retention |
| Multi-account AssumeRole | Mỗi role session/cache có lifecycle riêng |
| Security incident | Key exposure/rotation/audit |
| DR | IAM provisioning, endpoint và tests |

**Không tự tuyên bố STS API có phí theo request.** Cần đọc bảng giá/quota hiện hành. Chi phí mô hình gồm cả compute, network, observability, maintenance và blast radius của outage.

## 50. Ma trận lựa chọn chiến lược credentials

| Bối cảnh | Phương án nên xem xét | Điểm kiểm soát |
| --- | --- | --- |
| Laptop developer | Temporary scoped profile/federation | Sandbox, không prod credentials |
| ECS production | Attached instance RAM role | Metadata SSRF, no static env |
| ACK production | RRSA/OIDC per ServiceAccount | Trust issuer/audience/subject |
| SAE production | Runtime application identity được hỗ trợ | SDK provider wiring/refresh thực |
| Function Compute | Execution role theo docs | Tách khỏi trigger/invocation role |
| External CI/CD | Workload federation/OIDC→STS khi hỗ trợ | Trusted branch/environment |
| Cross-account | Explicit AssumeRole target | Source permission + target trust/permission |
| Multi-Region DR | DR roles/identity + endpoints riêng | No wrong-account fallback |
| Unit tests | Fake adapter/credential source | Không network/cloud credentials |
| Legacy integration | Scoped temporary credentials qua trusted broker | Rotation và migration plan |

Bảng là gợi ý kiến trúc, **không phải cam kết runtime/SDK cụ thể hỗ trợ mọi provider**. Một default chain tiện dụng không tự bảo đảm bảo mật khi env/profile/source precedence có thể bị chiếm ưu tiên ngoài ý muốn.

## 51. Lab 1 — Kiểm thử default credential chain trên sandbox

**Điều kiện:** Java SDK phiên bản cố định, account sandbox và một read-only action được phê duyệt. Không dùng production AccessKeys.

### 51.1. Các bước

1. Khởi tạo credentials client theo documentation đúng version.
2. Gọi API identity/read-only trong process không có credential source.
3. Cấu hình một temporary sandbox source theo SDK docs.
4. Xác minh principal/account, không in token.
5. Thử local profile source **nếu SDK hỗ trợ**.
6. Thử đồng thời env + profile, ghi precedence thực.
7. Thử partial env (thiếu secret), ghi fail/fallback behavior.
8. Thử token expired và provider unavailable.
9. Thử action không có quyền; phải deny, không fallback admin.
10. Dọn credentials test và ghi version/source matrix.

| Case | Quan sát phải ghi |
| --- | --- |
| Không source | Fail closed hay lazy client failure |
| Chỉ temp env | Principal sandbox đúng |
| Chỉ profile supported | Principal sandbox đúng |
| Env và profile | Source nào thực sự được chọn |
| Partial env | SDK version xử lý ra sao |
| Expired STS | Refresh hay deny |
| Valid credentials, forbidden action | AccessDenied |
| SDK upgrade | Precedence regressions |

**Không điền trước kết quả** theo trí nhớ về thứ tự provider chain.

## 52. Lab 2 — AssumeRole, permission và token refresh

1. Tạo RAM role lab chỉ được đọc OSS object trong prefix riêng.
2. Cấu hình source principal quyền `sts:AssumeRole` phù hợp.
3. Cấu hình target trust chỉ tin đúng source principal.
4. Tạo AssumeRole provider bằng Credentials SDK version đã pin.
5. Dùng temporary session gọi API read-only, xác minh principal.
6. Gọi action ngoài policy, kỳ vọng deny.
7. Xem expiration metadata, không in secret/token.
8. Giữ app chạy đến kỳ refresh hoặc test bằng clock hook phù hợp.
9. Mô phỏng STS timeout/throttling trong lab adapter.
10. Xác minh no fallback sang AccessKey admin khi refresh fail.
11. Cleanup roles/test policies chỉ khi không được workloads khác sử dụng.

**Giải thích:** role trust quyết định ai được assume, role permission quyết định API actions nào sau khi assume. Assume thành công chưa có nghĩa được đọc mọi bucket.

## 53. Lab 3 — ECS instance role không dùng static AccessKey

1. Tạo ECS lab với attached RAM role `DocumentOssWriter`.
2. Chỉ cấp `oss:PutObject` vào bucket/prefix test được phép.
3. Xóa static AK env/profile khỏi process/container.
4. Dùng SDK provider đọc ECS role metadata theo docs.
5. Gọi PutObject object synthetic và verify đúng caller role.
6. Thử action ngoài prefix/permission, kỳ vọng deny.
7. Khởi động lại app, xem provider lấy session mới như thế nào.
8. Simulate metadata endpoint unavailable **trong môi trường test**.
9. Xem retry/refresh/logging, không in metadata response.
10. Thiết kế SSRF protections và egress constraints.
11. Cleanup object/instance lab theo ownership.

## 54. Lab 4 — ACK RRSA/OIDC hai ServiceAccounts

```text
Namespace: commerce-lab
  SA: document-writer  -> OSS writer prefix lab-documents/
  SA: analytics-reader -> OSS reader prefix lab-analytics/
```

**Điều kiện:** ACK/Region/edition có hỗ trợ RRSA và trust configuration theo official docs.

1. Bật hoặc xác minh OIDC issuer của cluster.
2. Tạo RAM OIDC provider và roles phù hợp **chỉ lab**.
3. Giới hạn role writer trust cho đúng ServiceAccount/namespace/audience.
4. Deploy pod writer, xác minh projected token có nhưng không dump file.
5. Dùng provider OIDC/STS của SDK version tương thích.
6. Kiểm tra writer gọi OSS trong scope thành công.
7. Dùng reader pod thử assume writer role; phải bị deny.
8. Test token refresh/STS endpoint lỗi và app fail-safe.
9. Kiểm tra env AccessKey không shadow RRSA.
10. Lưu sanitized request IDs và cleanup lab roles/pods.

Không thay node role sang admin để “chữa” OIDC failures. Không xóa OIDC provider shared nếu workloads khác đang dùng.

## 55. Lab 5 — Spring Boot đa tài khoản và nhiều SDK clients

Một service đọc OSS ở account A, đọc thông tin ECS ở account B.

```mermaid
flowchart LR
    App["Spring Boot service"] --> A["Base provider account A"]
    A --> OSS["OSS client A\nscoped read"]
    A --> STS["AssumeRole account B"]
    STS --> ECS["ECS client B\nread-only"]
```

Bài tập:

1. Tách ObjectStorage adapter khỏi business code.
2. Tạo base provider A theo workload identity.
3. Tạo target role B tin chính xác source role A.
4. Tạo assumed-role provider B theo SDK docs.
5. Config ECS read-only client B với provider B.
6. Test account/role identity và đúng Region.
7. Test API read-only thành công.
8. Test action write/delete ECS bị deny.
9. Simulate refresh failure/trust revoked, kiểm chứng không fallback sang A.
10. Test provider reuse và audit request IDs.

## 56. Lab 6 — Credential shadowing và sự cố giả lập

**Tình huống:** ECS production dùng instance RAM role `DocumentOssWriter`; một image/deployment mới inject AccessKey staging vào môi trường, nhiều API calls trả `AccessDenied`.

1. Ghi expected source/principal cho app.
2. Kiểm tra SDK version và precedence tests.
3. Xác định biến env nào tồn tại, không in secret values.
4. Xác nhận principal thực qua read-only identity call.
5. Quay lại deployment environment hợp lệ.
6. Nếu AccessKey staging bị lộ, revoke/rotate và audit.
7. Test SDK trở về ECS role đã duyệt.
8. Test allowed/denied OSS actions theo prefix.
9. Kiểm tra retries có gây duplicate object/business effects không.
10. Viết postmortem, thêm CI guard phát hiện static key injection.

**Tiêu chí đạt:** không có key/token lộ trong logs, ứng dụng dùng đúng principal, quyền tối thiểu và business SLO hồi phục.

## 57. Lab 7 — FinOps và refresh storm

Giả định:

```text
Peak business traffic: 1,200 requests/second
Running instances:     300
Requests/instance:     4 per second
Hypothetical STS TTL:  1 hour
Bad pattern:           AssumeRole for each business request
Better pattern:        Cached provider refresh by expiry
```

Thiết kế kém tạo khoảng **1.200 STS calls/s**. Thiết kế lý tưởng mỗi instance refresh một lần/giờ tạo trung bình lý thuyết **300/3600 ≈ 0,083 STS calls/s**, nhưng chưa tính số roles, startup bursts, retries, clock skew hoặc session refresh margins.

Yêu cầu:

- Tính peak STS calls khi 300 instances đồng thời restart.
- Nếu mỗi instance assume ba roles, số calls khác gì?
- Nếu TTL 15 phút, load refresh tăng bao nhiêu?
- Đề xuất jitter/backoff và concurrency budgets.
- Đề xuất metrics time-to-expiry, refresh errors và alert threshold.
- So security/cost trade-offs của role vs static key.
- Không coi các số này là STS quota/billing chính thức.

## 58. Ma trận nghiệm thu

| Khía cạnh | Tiêu chí |
| --- | --- |
| Identity model | Phân biệt RAM user/role, STS, source và permission |
| SDK compatibility | Pin Java SDK/Credentials versions |
| Chain precedence | Có test theo version, không suy đoán |
| Credential source | Workload identity/temporary credential phù hợp |
| Java integration | Provider được truyền vào SDK client |
| Spring Boot | Beans/adapter dùng lại provider và không chứa secrets |
| Security | Least privilege/trust, no static key fallback |
| ECS | Attached role, metadata access và SSRF guards |
| ACK | RRSA/OIDC per-SA trust và negative tests |
| SAE/FC | Runtime role integration có xác minh |
| Cross-account | Source/target roles tách |
| Expiration | Refresh, clock skew và concurrency được test |
| Observability | Source type, principal verification và auth failures |
| DR | Identity path DR provisioned/tested |
| FinOps | Không STS per request, có quota/latency model |
| Audit | Request IDs, no raw credentials trong logs |
| Cleanup | Roles/pods/resources lab được dọn đúng |

## 59. Production checklist

- [ ] Xác định Alibaba Cloud Java SDK generation, product và Region.
- [ ] Pin `credentials-java`, Tea/OpenAPI và service SDK versions.
- [ ] Test chain precedence cho phiên bản chính xác.
- [ ] Không suy thứ tự AWS/GCP SDK áp dụng cho Alibaba Cloud.
- [ ] Không hardcode RAM AccessKey/STS token trong source/Git/image.
- [ ] Local developer dùng sandbox/temp credentials, không prod key.
- [ ] CI untrusted code không được assume production role.
- [ ] ECS dùng attached RAM role và metadata security khi supported.
- [ ] ACK dùng RRSA/OIDC per ServiceAccount khi supported.
- [ ] SAE/FC identity provider được xác minh theo runtime thật.
- [ ] Multi-account dùng role-specific providers và trust/permissions.
- [ ] Không dùng RAM wildcard admin chỉ để “chạy được”.
- [ ] Xác minh expected account/role/principal trước production operations.
- [ ] Phát hiện env static AccessKey shadowing workload role.
- [ ] Token/AccessKey Secret không lộ ở environment dump/log/CI.
- [ ] Token expiration/refresh, concurrent access và retries có tests.
- [ ] Không tạo STS session mới trên mỗi business request.
- [ ] Không âm thầm fallback sang identity quyền cao hơn khi deny.
- [ ] STS/metadata endpoints có network, TLS và clock sync phù hợp.
- [ ] API client dùng SDK signing thay tự tạo HMAC thiếu token.
- [ ] Wrong Region/endpoint được phân biệt với auth errors.
- [ ] `AccessDenied` điều tra theo RAM action/resource/conditions.
- [ ] `InvalidSecurityToken` điều tra theo expiry/token/refresh.
- [ ] SSRF và metadata credential theft được giảm thiểu.
- [ ] OIDC trust giới hạn issuer/audience/subject và role scope.
- [ ] Role/permission changes có audit và approval.
- [ ] Request IDs/metrics đủ debug, không có high-cardinality secrets.
- [ ] Rotation/leak runbook có revoke/scan/audit/restore.
- [ ] SDK upgrades chạy lại precedence/identity tests.
- [ ] DR Region có roles/trust/endpoints và identity verification.
- [ ] STS/metadata/API quota/cost được đo trong load test.
- [ ] Sandbox lab resources được cleanup, không đụng shared identities.

## 60. Câu hỏi ôn tập

1. Credential provider khác RAM role và policy ở điểm nào?
2. STS token khác RAM user static AccessKey ra sao?
3. Vì sao security token là một phần của STS credentials?
4. Provider chain giải bài toán deployment đa môi trường thế nào?
5. Vì sao chain precedence phải kiểm chứng theo Java SDK version?
6. Default chain so với explicit provider khác nhau ở đâu?
7. “Credential found” có đồng nghĩa API authorized không?
8. Env credential shadowing có nguy cơ gì?
9. Khi SDK upgrade, regression tests cần kiểm tra gì?
10. Trust policy khác permission policy thế nào?
11. Vì sao AssumeRole thành công vẫn có thể 403 khi gọi OSS?
12. Token expiration và proactive refresh ảnh hưởng availability ra sao?
13. Vì sao STS mỗi request là anti-pattern?
14. Refresh thất bại khi token sắp hết hạn cần làm gì?
15. Token tạm thời vẫn phải bảo mật nghiêm ngặt vì sao?
16. ECS metadata service bị SSRF có thể gây gì?
17. Vì sao ACK node role không thay per-pod identity?
18. RRSA trust kiểm tra những field OIDC nào?
19. Wrong ServiceAccount nên assume role thành công không?
20. SAE/FC runtime role có mặc định giống ECS metadata không?
21. Alibaba Cloud CLI login có chắc Java SDK đọc được profile không?
22. Spring Boot beans nên quản lý Credentials Client thế nào?
23. Vì sao không cache một static STS snapshot vĩnh viễn?
24. Vì sao in `System.getenv()` có thể lộ secrets?
25. Làm sao kiểm chứng principal mà không in raw token?
26. Phân biệt `AccessDenied` và `InvalidSecurityToken`.
27. Sai endpoint/Region có phải vấn đề provider chain không?
28. Vì sao RAM admin fallback nguy hiểm?
29. Làm sao tránh secrets trong Docker layers và CI artifacts?
30. Khi nào cần explicit AssumeRole sang account khác?
31. Provider có tự quyết định service endpoint/Region không?
32. Một Pod bị lộ node credentials có thể làm gì?
33. Kiểm thử concurrent refresh cần quan sát những gì?
34. Vì sao nên alert theo expiry margin?
35. DR Region cần khôi phục những identity resources nào?
36. Custom credential URI có thể tạo rủi ro gì?
37. Test chain precedence làm sao không dùng prod keys?
38. 300 pods restart gây STS burst bao nhiêu?
39. Số lượng nguồn trong chain nhiều có luôn tốt hơn không?
40. Điều kiện nào cho thấy Java workload có identity production-ready?

## 61. Đồ án tổng hợp: Spring Boot credential strategy trên Alibaba Cloud

**Bối cảnh:** `document-service` ghi metadata vào RDS, lưu files lên OSS, đọc ECS configuration qua OpenAPI read-only. App chạy trên laptop dev, ECS production và ACK DR, có một target account phụ cần AssumeRole.

### 61.1. Yêu cầu

1. Vẽ ba môi trường và credential sources tương ứng.
2. Chọn default/explicit provider theo security policy.
3. Tách interface ObjectStorage khỏi Alibaba SDK adapter.
4. Pin SDK generations và phiên bản dependencies.
5. Mô tả precedence matrix và test không chứa secret.
6. Tạo RAM role chỉ `oss:PutObject` trên prefix test/approved.
7. Thiết kế ECS metadata role và SSRF protections.
8. Thiết kế ACK RRSA/OIDC trust theo ServiceAccount.
9. Tạo assumed-role provider ECS read-only ở account B.
10. Viết Spring Boot bean wiring và provider lifecycle.
11. Tạo fake adapter cho unit tests.
12. Dùng sandbox identity/read-only API để verify principal.
13. Test env shadowing, partial config và wrong-account.
14. Test STS expiry, refresh, concurrent access.
15. Test `AccessDenied`, `InvalidSecurityToken`, metadata timeout.
16. Thiết kế RAM/audit/rotation/leaked-key runbook.
17. Thiết kế CloudMonitor/SLS/ARMS metrics, không log secrets.
18. Ước lượng STS calls khi 300 instances scale/restart.
19. Thiết kế DR identity/trust/endpoint verification.
20. Viết acceptance checklist và cleanup.

### 61.2. Đánh giá

| Trục | Điều kiện đạt |
| --- | --- |
| Correctness | Một business codebase chạy đa môi trường |
| Security | Không hardcoded keys; RAM role/trust tối thiểu |
| SDK | Provider integration và precedence được test |
| Reliability | Refresh, failure handling và concurrency hợp lệ |
| Identity | Principal/account/role đúng và được audit |
| Multi-account | Tách target roles và endpoints |
| Observability | Có logs/metrics redacted và request IDs |
| DR | Credentials path hoạt động sau recovery |
| FinOps | Không STS mỗi request, kiểm soát cost/quota |
| Evidence | Test results, IAM matrix, runbooks |

## 62. Tài liệu chính thức cần đối chiếu

Trước khi triển khai thật, cần tra cứu tài liệu đúng **SDK generation, Credentials Java version, runtime, Region, edition và thời điểm**:

- **Alibaba Cloud Credentials for Java:** default chain, supported sources/order, config/env variables, refresh/cache và constructors.
- **Alibaba Cloud OpenAPI Java SDK V2 / Tea/Darabonba:** cách truyền credential vào `Config`, signing, endpoints, exceptions và retries.
- **Alibaba Cloud Java SDK V1:** interfaces/authorization conventions có thể khác V2.
- **Alibaba Cloud RAM:** RAM users/roles, trust policies, action/resource/conditions, AccessKey lifecycle.
- **Alibaba Cloud STS:** `AssumeRole`, `AssumeRoleWithOIDC` khi supported, token/session expiration, scopes, endpoints và quotas.
- **Alibaba Cloud ECS:** attached instance role, metadata security và role credentials.
- **Alibaba Cloud ACK RRSA/OIDC:** OIDC issuer, ServiceAccount injection, role mapping, trust audience/subject và SDK integration.
- **Alibaba Cloud SAE / Function Compute:** runtime execution roles, identity injection và refresh behavior.
- **Alibaba Cloud OSS/ECS/RDS/MSE OpenAPI:** Region/endpoints, resources, RAM policy scopes và error diagnostics.
- **Alibaba Cloud KMS/Secrets Manager:** secret bootstrap, encryption, rotations và role permissions.
- **Alibaba Cloud VPC/ActionTrail/CloudMonitor/SLS/ARMS:** network, IAM audit, logs, metrics, alerts và quotas.
- **Spring Framework / Spring Boot:** DI/Bean lifecycle, HTTP resources, configuration properties và testing.
- **Kubernetes docs:** ServiceAccount tokens, workload identity isolation và pod networking.
- **Security references:** SSRF mitigation, least privilege, secret scanning, CI/CD federation và incident response.

**Nguyên tắc cuối cùng:** **Credential provider tìm và cấp credentials; provider chain chọn nguồn theo quy tắc của phiên bản SDK; RAM/STS quyết định danh tính và quyền; OpenAPI client ký request tới dịch vụ.** Tránh hardcode AccessKeys, kiểm chứng đúng principal, không đoán precedence, không fallback sang admin key. Dù chạy trên laptop, ECS, ACK hay serverless, một Java workload chỉ thực sự sẵn sàng production khi **identity, expiration/refresh, policy, network, audit và DR đều có bằng chứng kiểm thử**.




