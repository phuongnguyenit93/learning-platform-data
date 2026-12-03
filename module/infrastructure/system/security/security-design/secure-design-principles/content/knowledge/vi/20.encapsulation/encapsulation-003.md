# Không trả raw secret ra ngoài

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **encapsulation** (đóng gói/che giấu chi tiết bên trong) dưới góc nhìn an toàn: thành phần cần thực hiện một hành động không mặc nhiên cần biết **giá trị bí mật thô** dùng để thực hiện hành động đó.
2. Xác định raw secret và các nơi dễ vô tình làm lộ: JSON response, DTO, log, exception, message queue, event, file cấu hình, build artifact, telemetry, cache và giao diện debug.
3. Thiết kế API **sử dụng bí mật theo mục đích** như `sign()`, `verify()`, `encrypt()`, `sendNotification()` thay vì trả `getSecret()` hoặc cấp credential quản trị cho consumer.
4. Phân biệt **Secret Manager, KMS, HSM, private key không xuất được, key reference, bearer credential và quyền gọi dịch vụ**; không hiểu sai rằng đổi tên secret thành handle đã đủ an toàn.
5. Giới hạn danh tính, hành động, tài nguyên, tenant, môi trường và thời gian; ngăn một dịch vụ bị lợi dụng như **signing oracle**, proxy cấp quyền hoặc công cụ giải mã toàn cục.
6. Kiểm thử khả năng giữ kín và thu hồi secret khi một consumer, worker hoặc dependency bị lỗi, đồng thời đánh giá những tình huống **buộc phải phát hành một secret mới**.
7. Viết quyết định kiến trúc, checklist và kiểm thử âm tính cho ranh giới secret trước khi triển khai.

## 1. Tình huống: tính năng hợp lệ, dữ liệu trả về nguy hiểm

Một nền tảng SaaS cho phép khách hàng xuất tài liệu đã được duyệt. **Export API** cần ký một đường dẫn tải để client truy cập file trong thời gian ngắn. Một kỹ sư viết helper:

```ts
// Phản ví dụ: đưa bí mật ký ra ngoài module sở hữu khóa.
async function getSigningConfig() {
  return {
    keyId: "export-signing-key",
    privateKey: process.env.EXPORT_SIGNING_PRIVATE_KEY
  };
}

// Controller có thể vô tình JSON-serialize cả cấu hình.
app.get("/internal/export/signing-config", async (_req, res) => {
  res.json(await getSigningConfig());
});
```

Từ một nhu cầu **ký URL**, thiết kế đã chuyển thành **đọc và phân phối private key**. Dù endpoint mang tiền tố `/internal`, bất kỳ consumer nào được phép gọi hoặc bất kỳ đường log/cache nào lưu response đều có thể tạo bản sao của khóa.

Một khi private key bị lộ, kẻ tấn công có thể ký thông điệp ngoài quy trình phân quyền cho đến khi khóa không còn được các verifier chấp nhận. Thậm chí nếu ứng dụng đã vá endpoint, **bản sao khóa bị lấy trộm vẫn tồn tại**.

Thiết kế tốt hơn là để thành phần có thẩm quyền **thực hiện hành động ký**, còn consumer chỉ nhận **kết quả ký đúng tài nguyên, thời hạn và phạm vi đã được cho phép**.

> **Câu hỏi cốt lõi:** Thành phần B cần **biết bí mật** của A, hay chỉ cần **A thực hiện một thao tác được phép** bằng bí mật đó?

Đây là ứng dụng trực tiếp của **encapsulation** kết hợp với **least privilege, need-to-know, complete mediation và compartmentalization**.

## 2. Raw secret là gì, và “không trả ra ngoài” có nghĩa chính xác gì?

**Raw secret** là giá trị bí mật ở dạng có thể trực tiếp sử dụng hoặc tái tạo quyền: private key, API key, refresh token, mật khẩu, database credential, secret dùng ký MAC, session secret hoặc khóa giải mã. Nó khác với một tên tham chiếu hoặc kết quả của một phép toán đã được phép.

| Loại thông tin | Ví dụ minh họa | Có phải raw secret? | Ghi chú |
| --- | --- | --- | --- |
| Private signing key | Khóa riêng ký token | **Có** | Không đưa sang API consumer chỉ cần chữ ký |
| Provider API key | Credential gọi dịch vụ gửi email | **Có** | Consumer thường chỉ cần yêu cầu gửi email |
| Database password | Mật khẩu truy cập database | **Có** | Không dùng chung cho frontend, worker và analytics |
| Refresh token | Credential xin access token mới | **Có** | Không đưa vào log, event hoặc resource API |
| Bearer access token | Token có thể sử dụng theo quyền | **Có, dưới góc độ credential** | Quyền và thời gian sống có thể hẹp nhưng vẫn phải bảo vệ |
| HMAC signing secret | Bí mật dùng tạo/kiểm tra MAC | **Có** | Không công bố cho những service chỉ cần xác minh qua API |
| KMS key ID | Định danh khóa | **Thường không phải giá trị khóa** | Vẫn có thể là metadata cần kiểm soát; ID không cấp quyền |
| Public verification key | Public key dùng kiểm chữ ký | **Không** | Có thể phân phối theo thiết kế, phải bảo đảm tính xác thực |
| Secret reference | `secret://notification/provider` | **Không nhất thiết** | Reference có thể làm lộ metadata; resolver phải kiểm tra quyền |
| Signed URL | URL có chữ ký và còn hạn | **Là bearer capability** | Dù không phải private key, người có link có thể dùng quyền đã cấp |
| Mật khẩu đã hash | Kết quả hàm hash mật khẩu phù hợp | **Không phải mật khẩu thô** | Vẫn là dữ liệu xác thực nhạy cảm; không được tùy tiện công bố |
| Kết quả `sign()` | Chữ ký số theo thông điệp đã duyệt | **Không phải private key** | Kết quả có thể là capability nguy hiểm nếu cho ký tùy ý |

### 2.1. Không phải “secret không bao giờ xuất hiện ở bất cứ đâu”

Một số nghiệp vụ **bắt buộc** có thời điểm phân phối credential:

- Người dùng tạo **API token** mới và cần nhận giá trị một lần để lưu vào công cụ của họ.
- Identity Provider cấp **access token** cho client được phép nhận.
- Một workload cần dùng **credential của bên thứ ba** khi provider không hỗ trợ ủy nhiệm hay thao tác thông qua dịch vụ trung gian.
- Ứng dụng có thể phải nhận **plaintext data key** để mã hóa nội dung cục bộ trong thiết kế envelope encryption.

Không thể tuyên bố “không có byte bí mật từng ra khỏi một process” nếu nghiệp vụ yêu cầu phân phối như vậy. Mục tiêu chính xác hơn:

**Không trả secret thô cho consumer không cần giữ hoặc trực tiếp sử dụng nó; với mọi ngoại lệ, xác định rõ chủ thể nhận, mục đích, phạm vi, kênh truyền, thời gian sống, lưu giữ và thu hồi.**

### 2.2. Encapsulation không đồng nghĩa mã hóa hoặc ẩn field trên UI

Che nút “Xem secret” không giúp gì nếu API vẫn trả `secretValue` trong JSON. Đổi tên field thành `_privateKey` hoặc đánh dấu `private` trong TypeScript cũng không ngăn secret bị lộ qua serialization, debug hoặc mã thực thi trong cùng process.

Mã hóa dữ liệu khi lưu và khi truyền là một lớp cần thiết, nhưng **recipient có khóa hoặc quyền giải mã** vẫn có thể thấy plaintext. Bảo vệ bằng encryption không thay thế quyết định **ai được phép nhận bản rõ**.

## 3. Từ information hiding đến security boundary

Encapsulation trong thiết kế phần mềm nói chung là che giấu trạng thái và cách triển khai sau một giao diện nhỏ. Trong thiết kế an toàn, nguyên tắc này đặc biệt quan trọng khi trạng thái ẩn là **credential hoặc năng lực quyền cao**.

### 3.1. Hai kiểu API

| Giao diện | Consumer nhận được | Rủi ro |
| --- | --- | --- |
| `getRawSigningKey()` | Bản sao private key | Consumer có thể ký mọi thứ ngoài hợp đồng |
| `signApprovedExport(jobId)` | Chữ ký/link trong phạm vi job | Quyền được đánh giá ở nơi giữ khóa |
| `getProviderApiKey()` | Credential gọi provider | Caller có thể bỏ qua quota/audit của hệ thống |
| `sendApprovedNotification(jobId)` | Trạng thái gửi và request ID | Provider key ở trong gateway được kiểm soát |
| `getDbAdminPassword()` | Quyền truy vấn DB rộng | Có thể bỏ qua nghiệp vụ và quyền tenant |
| `getDocumentForAuthorizedJob(grant)` | DTO theo tài nguyên/tenant | Dữ liệu và mục đích được cưỡng chế bởi Data API |
| `getMasterEncryptionKey()` | Khóa gốc có quyền giải mã nhiều dữ liệu | Làm lan rủi ro sang consumer |
| `kms.encrypt(keyId, plaintext)` | Ciphertext theo policy của key | Key material có thể ở trong KMS/HSM, nhưng plaintext vẫn tồn tại ở caller |

Đừng biến `useSecret()` thành một cách gọi khác của `getSecret()`. Nếu service nhận lệnh `sign(arbitraryBytes)` không giới hạn, caller vẫn có thể tạo chữ ký nguy hiểm. **Hành động dùng khóa cũng là năng lực phải phân quyền**.

### 3.2. Ranh giới mã nguồn và ranh giới thực thi khác nhau

Một class có private field và chỉ expose `sign()` là API tốt hơn getter. Nhưng nếu mã không đáng tin chạy **trong cùng process** với khóa và có thể thực thi tùy ý (RCE), nó có thể khai thác các năng lực của process, hook môi trường hoặc đọc nơi khóa được lưu theo quyền đã cấp.

Để chống consumer bị chiếm, cần **ranh giới ngoài process** phù hợp:

- Service giữ secret với **workload identity riêng**.
- HSM/KMS thực thi chính sách sử dụng key tại dịch vụ giữ khóa.
- Network policy giới hạn đích giao tiếp.
- Consumer không có credential hoặc IAM permission để đọc raw secret.
- API kiểm tra action, audience, tenant, resource, purpose và TTL trước khi dùng secret.

**Một interface nhỏ giúp giảm lỗi thiết kế; một ranh giới quyền độc lập giúp giảm tác động khi thực thi mã bị chiếm.**

## 4. Sơ đồ: giữ secret ở nơi nó có thẩm quyền

Giả sử nền tảng cần ký link xuất file và gửi thông báo qua provider.

```mermaid
flowchart LR
    USER["User / Browser<br/>không đáng tin"]
    API["Document API<br/>xác thực + AuthZ"]
    EXPORT["Export Worker<br/>job identity hẹp"]
    SIGN["Signing Service<br/>policy theo job"]
    KMS["KMS / HSM<br/>khóa ký không xuất ra"]
    SEND["Notification Gateway<br/>kiểm tra recipient/purpose"]
    SEC["Secret Manager<br/>provider credential"]
    PROVIDER["Provider API<br/>vùng tin cậy khác"]
    AUD[("Audit Store<br/>không lưu raw secret")]

    USER -->|"Request export"| API
    API -->|"Job được duyệt"| EXPORT
    EXPORT -->|"Sign approved job"| SIGN
    SIGN -->|"Sign bằng key theo policy"| KMS
    API -->|"Send approved notification"| SEND
    SEND -->|"Read credential theo workload"| SEC
    SEND -->|"Call provider"| PROVIDER
    SIGN -. "Event hành động ký" .-> AUD
    SEND -. "Event gửi" .-> AUD
```

Trong ví dụ này:

1. Browser chỉ yêu cầu xuất tài liệu; không nhận signing key hoặc provider key.
2. Document API kiểm tra user, tenant, tài nguyên và quyền tạo job.
3. Export Worker giữ job grant hẹp và không có quyền `kms:GetKeyMaterial` hay lấy provider secret.
4. Signing Service dùng identity riêng, chỉ ký **artifact đã được duyệt**; có quota/audit.
5. Notification Gateway có quyền nhận provider credential nhưng không xuất credential cho caller.
6. KMS/HSM có thể giữ **private key không xuất được** nếu công nghệ/key type hỗ trợ; không nên giả định mọi API KMS đều bảo đảm non-extractability cho mọi loại secret.
7. Audit ghi actor, executor, job, key ID, hành động và kết quả, **không ghi khóa hoặc token**.

**Điều kiện quan trọng:** Nếu Signing Service cho worker truyền `payload` tùy ý và ký không kiểm tra, kiến trúc vẫn tạo một **signing oracle**. Cần giới hạn **nội dung được ký và ý nghĩa của chữ ký**, không chỉ giấu private key.

## 5. Phân loại secret và chọn interface theo nhu cầu

| Nhu cầu thật | Không nên cấp mặc định | Interface được cân nhắc |
| --- | --- | --- |
| Xác minh JWT đã ký | Private signing key | Verifier dùng issuer metadata/public key đúng audience |
| Phát JWT cho service hợp lệ | Key material trực tiếp cho mọi service | Token issuer kiểm policy, phát token theo audience/scope |
| Ký URL tải một file | Private key ký toàn hệ thống | `issueDownloadUrl(resource, grant, ttl)` |
| Gửi email qua provider | Provider API key cho mọi consumer | `sendNotification(authorizedJob)` |
| Mã hóa một đoạn dữ liệu | Master encryption key | `encrypt(authorizedKeyRef, plaintext)` theo KMS/policy |
| Giải mã dữ liệu | Master encryption key | `decrypt(authorizedCiphertext)` chỉ cho đúng workload/resource |
| Kết nối database | DB admin password dùng chung | Workload identity/role tối thiểu, data service có scope |
| Thanh toán | Payment-provider secret cho browser | Backend payment orchestration với nghiệp vụ và audit |
| Đọc tài liệu của job | DB credential đọc mọi tenant | Data API `readForJob` kiểm tenant/resource/action |

**Nguyên tắc hỏi trước:** Consumer cần **dữ liệu/bằng chứng/kết quả nào** để hoàn thành nhiệm vụ? Có thể trả kết quả thay vì cấp năng lực thô không?

### 5.1. Secret reference không phải quyền truy cập

Một key ID hoặc reference như `secret://prod/payments/provider-key` giúp tách tên khỏi giá trị. Nhưng nếu consumer có quyền `read any secret by path`, nó vẫn có thể đưa reference của hệ thống khác vào API rồi lấy bí mật.

Tại nơi resolver, kiểm tra:

- **Caller identity** đến từ kênh/trust domain đã xác minh.
- **Action** là `use/sign` hay `read-secret`, tránh nhầm chúng.
- **Resource/key ID** được phép cho workload và chức năng nào.
- **Environment/tenant/purpose** phù hợp.
- **Thời hạn, quota, trạng thái key, rotation/revocation**.
- **Audit** cho việc dùng bí mật.

Không để user hoặc worker tự chỉ định raw `secretPath` rồi sử dụng một role quản trị có quyền đọc mọi secret.

## 6. Chống trả secret qua HTTP/API và serialization

### 6.1. Entity không phải DTO

Một bản ghi cấu hình có thể chứa:

```ts
type ProviderConfigurationRow = {
  providerId: string;
  tenantId: string;
  displayName: string;
  endpoint: string;
  apiKeyCiphertext: string;
  secretReference: string;
  updatedAt: Date;
};
```

Nếu controller trả nguyên ORM entity, response có thể lộ ciphertext, metadata, secret reference hoặc các trường nhạy cảm mới được thêm vào sau này. **Không chỉ xóa vài field nguy hiểm rồi spread những field còn lại.**

### 6.2. DTO allowlist

```ts
type ProviderConfigurationView = {
  providerId: string;
  displayName: string;
  configured: boolean;
  updatedAt: string;
};

function toProviderView(row: ProviderConfigurationRow):
  ProviderConfigurationView {
  return {
    providerId: row.providerId,
    displayName: row.displayName,
    configured: Boolean(row.secretReference),
    updatedAt: row.updatedAt.toISOString()
  };
}

// Controller chỉ trả response sau khi AuthZ tenant/resource.
const view = toProviderView(authorizedProviderRow);
res.json(view);
```

**Hạn chế:** DTO không tự thay thế AuthZ. Bên gọi vẫn cần được phép xem cấu hình provider của tenant. Ngay cả trường `configured` có thể tiết lộ sự tồn tại của một integration; quyết định trả trường nào phải dựa trên use case.

### 6.3. Những đường serialization dễ bỏ sót

- Trả `res.json(entity)`, `return {...config}` hoặc serializer tự động của framework.
- GraphQL schema/phương thức resolver expose nguyên model nội bộ.
- REST `GET /settings` trả luôn object cấu hình chứa credential.
- Exception/validation error chứa `request.body` hoặc object config.
- Debug endpoint, health check, actuator hoặc metrics label in environment/config.
- OpenAPI/SDK generator lấy nhầm type nội bộ có trường secret.
- Cache lưu response chứa raw secret rồi phát cho caller khác.
- Server-sent events, WebSocket hoặc gRPC stream truyền một object dư field.

**Review contract từ phía người nhận:** dùng integration test gọi HTTP thực tế và xem payload serialized, không chỉ kiểm tra type/interface trong mã.

## 7. Mẫu TypeScript: hành động được cấp phép, không trả signing key

Đây là **mã giả ở mức kiến trúc**, không phải một token issuer hay cryptographic implementation để triển khai trực tiếp. Các interface giả định được cung cấp bởi hệ thống có thẩm quyền, với xác thực/ủy quyền thật và thư viện crypto được hỗ trợ.

```ts
type VerifiedWorkload = {
  workloadId: string;
  environment: "production" | "staging";
};

type VerifiedExportGrant = {
  grantId: string;
  actorId: string;
  tenantId: string;
  documentId: string;
  action: "download-url:issue";
  expiresAtMs: number;
};

type DownloadUrlResult = {
  url: string;          // Bearer capability có TTL, cần bảo vệ!
  expiresAt: string;
};

class ExportLinkIssuer {
  constructor(
    private readonly policy: ExportPolicy,
    private readonly keyService: ProtectedKeyService,
    private readonly audit: SecurityAudit
  ) {}

  async issue(
    caller: VerifiedWorkload,
    grant: VerifiedExportGrant
  ): Promise<DownloadUrlResult> {
    if (caller.environment !== "production" ||
        caller.workloadId !== "export-worker-prod" ||
        grant.action !== "download-url:issue" ||
        !grant.tenantId || !grant.documentId ||
        Date.now() >= grant.expiresAtMs) {
      throw new ForbiddenError();
    }

    // Policy thực tế phải xác minh grant/issuer/audience/subject
    // và trạng thái job ở nơi có thẩm quyền; không tin object tự tạo.
    const approved = await this.policy.verifyActiveGrant(caller, grant);
    if (!approved) {
      throw new ForbiddenError();
    }

    // URL/object key phải đến từ dữ liệu job đã kiểm chứng.
    const request = await this.policy.createScopedLinkRequest({
      grantId: grant.grantId,
      tenantId: grant.tenantId,
      documentId: grant.documentId,
      maxTtlSeconds: 120
    });

    // Key service chỉ ký theo policy và định dạng link được duyệt.
    const result = await this.keyService.issueApprovedDownloadLink(request);

    await this.audit.record({
      action: "download-url:issue",
      actorId: grant.actorId,
      executorId: caller.workloadId,
      grantId: grant.grantId,
      documentId: grant.documentId,
      outcome: "ISSUED"
      // Không log URL/token/private key.
    });
    return result;
  }
}
```

Điểm tốt của cấu trúc:

1. Caller chỉ nhận URL **đúng tài nguyên và thời gian**, không nhận khóa ký.
2. Việc phát hành link có **nghiệp vụ cụ thể** thay vì `sign(anyBytes)`.
3. Key Service có identity, IAM policy và nơi lưu khóa riêng.
4. Job grant có phạm vi hẹp; quyền phải được thực thi ngoài worker ở nơi có thẩm quyền.
5. Audit ghi **hành động**, không biến thành kho copy credential.

### 7.1. Những điều mã ví dụ không bảo đảm

- `VerifiedExportGrant` và `VerifiedWorkload` chỉ là type; không chứng minh runtime input đáng tin. Chỉ layer đã xác minh token/chứng thư thật mới tạo chúng.
- KMS/key service có thể ký đúng yêu cầu do consumer gửi nhưng yêu cầu ấy vẫn có thể gian lận; bên giữ khóa cần kiểm soát **định dạng và purpose** của chữ ký.
- Signed URL đã phát là một credential mới; không đưa vào log, referrer không kiểm soát, telemetry hoặc event phát rộng.
- Nếu client đã tải file, thu hồi URL không thể thu hồi bản sao dữ liệu đã tải.
- Hệ thống cần cơ chế timeout, rate limit, replay/idempotency, revoke và xử lý audit outage phù hợp.

### 7.2. API an toàn còn phải quản lý nơi sử dụng kết quả

Trả `url` cho user đã được phân quyền có thể hợp lệ, nhưng gửi URL đó trong email broadcast hoặc message queue của nhiều tenant lại không phù hợp. Một kết quả được phép cho recipient A không tự động được phép phân phối sang B.

**Encapsulation bảo vệ raw key; authorization và data handling bảo vệ capability được phát ra từ việc sử dụng key.**

## 8. KMS, HSM và Secret Manager: không nhầm thuật ngữ

| Thành phần | Thường phục vụ | Cảnh báo cần nhớ |
| --- | --- | --- |
| **Secret Manager** | Lưu, cấp phát, phiên bản hóa và xoay secret cho workload được phép | Một API `GetSecretValue` vẫn trả **raw secret** nếu caller được quyền; access policy là ranh giới quan trọng |
| **KMS** | Quản lý key và thực hiện phép toán mật mã theo policy | Khả năng trả plaintext phụ thuộc operation; không tự đảm bảo mọi dữ liệu bí mật luôn nằm trong KMS |
| **HSM** | Bảo vệ key và thực hiện phép toán crypto trong ranh giới phần cứng/chính sách tương ứng | Chất lượng bảo vệ phụ thuộc thiết kế, cấu hình, key attributes và vận hành |
| **Signing service** | Chỉ phát kết quả ký cho nghiệp vụ đã duyệt | Có thể thành signing oracle nếu chấp nhận payload tùy ý |
| **Integration gateway** | Giữ provider credential, cho consumer gọi nghiệp vụ được phép | Có thể thành confused deputy nếu caller chọn đích hoặc nội dung quá tự do |
| **Workload identity** | Chứng minh danh tính service/pod/job khi truy cập | Không tự trao quyền trên mọi secret; phải có resource-specific policy |

### 8.1. Tránh giả định sai về envelope encryption

Một số thiết kế envelope encryption cần:

1. Dùng KMS bảo vệ **key-encryption key (KEK)**.
2. Sinh **data-encryption key (DEK)** cho một tập dữ liệu theo chính sách.
3. Ứng dụng có thể nhận DEK dạng plaintext để mã hóa dữ liệu cục bộ, đồng thời lưu DEK đã được bao bọc bởi KEK.
4. Khi giải mã, caller được phép có thể yêu cầu KMS unwrap DEK, rồi dùng nó giải mã dữ liệu trong phạm vi ứng dụng.

Trong mô hình đó, **plaintext DEK đã đi ra khỏi KMS**. Đây không phải điều “tự động sai”, nhưng phải thừa nhận vùng nhớ/tiến trình ứng dụng đang giữ secret và đánh giá giới hạn quyền, thời gian sống, log, crash dump và thu hồi.

Nếu mục tiêu là private signing key **không bao giờ xuất sang consumer**, hãy dùng key type và crypto API hỗ trợ **non-exportable signing** trong KMS/HSM hoặc môi trường chuyên dụng, xác minh đặc tính thực tế của provider.

### 8.2. Khóa không xuất được vẫn có thể bị lạm dụng

Nếu workload bị chiếm có `kms:Sign` trên key toàn hệ thống, kẻ tấn công có thể tạo chữ ký qua KMS mà **không cần trích xuất private key**. Vì vậy:

- Không cấp `Sign` cho mọi workload.
- Ràng buộc key, action, purpose, context và audience theo chính sách/nền tảng hỗ trợ.
- Với chữ ký mang ý nghĩa nghiệp vụ, đặt **signing service** kiểm tra request trước khi gọi KMS.
- Có rate limit, audit, phát hiện bất thường, revocation/disable key phù hợp.
- Đừng tự chế giao thức ký hay cho client chọn thuật toán/định dạng token tùy ý.

**Không thể thay việc xác minh nghiệp vụ bằng một nút “không export khóa” trên giao diện quản trị.**

## 9. Secret đi vào process: giới hạn phạm vi và vòng đời

Trong nhiều hệ thống, workload phải nhận raw secret để dùng một API chưa hỗ trợ workload federation hoặc delegation. Khi đó, mục tiêu là **thu hẹp vùng có thể nhìn thấy secret**, thay vì giả vờ secret chưa từng tồn tại trong bộ nhớ.

### 9.1. Đường đi cần kiểm kê

```text
Secret được tạo
  ↓
Secret Manager / KMS / Identity Provider
  ↓  (chỉ principal được cấp quyền)
Workload đã được xác thực
  ↓
Vùng nhớ / thư viện sử dụng
  ↓
Request đúng đích / phép toán được phép
  ↓
Rotation, revocation, dọn bản sao theo chính sách
```

Ở từng bước, hỏi:

- **Ai** có thể đọc hoặc dump raw bytes?
- Có cần secret sống qua nhiều request/job không?
- Có bị copy vào child process, environment, argv, file tạm, core dump hoặc telemetry không?
- Có bị trộn giữa staging và production, hoặc giữa nhiều tenant không?
- Có thể thay secret mà không restart mọi service và không mất an toàn không?
- Nếu process bị RCE, secret nào nằm trong blast radius?

### 9.2. Environment variable và config file

Đặt secret trong environment variable hoặc file mount có thể là lựa chọn triển khai theo nền tảng, nhưng không phải “nơi bất khả xâm phạm”:

- Process được cấp quyền thường có thể đọc giá trị mà nó cần dùng.
- Child process có thể kế thừa environment nếu không giới hạn.
- Dump tiến trình, công cụ debug hoặc error reporter có thể thu thập environment/config tùy quyền và cấu hình.
- Secret có thể lộ qua lệnh in cấu hình, công cụ `env`, startup logs hoặc shell history.
- Một container được mount toàn bộ secret của namespace có quyền đọc rộng hơn nhiệm vụ.

Chỉ cấp secret cho workload cần nó; cân nhắc cách phân phối/rotation được nền tảng hỗ trợ; giới hạn process/file permissions và quyền debug. Tránh đưa secret vào **container build argument, image layer hoặc client bundle**, nơi một bản sao có thể sống ngoài runtime.

### 9.3. Bộ nhớ và “xóa secret khỏi RAM”

Với runtime quản lý bộ nhớ như JavaScript, Java hoặc .NET, không nên khẳng định gọi `secret = ""` đã xóa mọi bản sao khỏi bộ nhớ. String có thể đã được copy, nằm trong heap, snapshot, log hoặc thư viện nội bộ; garbage collection không phải cơ chế hủy secret có thời gian đảm bảo.

Khi thư viện crypto hỗ trợ buffer có thể ghi đè, hãy áp dụng API an toàn theo tài liệu; nhưng việc zeroize một buffer chỉ giảm một phần nguy cơ và không bảo đảm mọi bản sao biến mất. Biện pháp hiệu quả hơn thường là:

- **Không nhận raw key** nếu có thể dùng non-exportable operation.
- Hạn chế **scope của tiến trình** có thể nhận secret.
- Không copy secret sang object dùng chung hoặc qua các callback không cần.
- Rút ngắn thời gian giữ bí mật khi khả thi; không cache vô hạn.
- Hạn chế dump/diagnostic và quy trình vận hành có quyền xem memory.
- Thu hồi/rotate credential nếu nghi lộ, không coi việc dọn biến là revocation.

## 10. Log, exception và telemetry: đường xuất dữ liệu ngoài ý muốn

Một codebase có thể không expose API `GET /secret` nhưng vẫn làm lộ secret thông qua error message, distributed tracing hoặc tính năng debug.

### 10.1. Các anti-pattern phổ biến

```ts
// KHÔNG AN TOÀN: các ví dụ dưới đây không nên chạy trong production.
logger.info("Provider config", providerConfig);
logger.debug("HTTP request headers", request.headers);
logger.error("Provider rejected credential", {
  error,
  apiKey: providerConfig.apiKey
});

// Rủi ro: exception có thể nhúng request/response body và header.
throw new Error("Provider failed: " + JSON.stringify(providerResponse));
```

Ngay cả log `error` nguyên object đôi khi có thể chứa URL, header, cookie, token, payload hoặc serialized config do thư viện bên ngoài gắn vào. Đừng chỉ dựa vào việc trường `apiKey` không xuất hiện ở lời gọi logger.

### 10.2. Logging theo allowlist

```ts
type ProviderCallAudit = {
  providerId: string;
  operation: "send-email";
  jobId: string;
  result: "success" | "rejected" | "retryable-error";
  providerRequestId?: string;
};

function logProviderCall(event: ProviderCallAudit): void {
  logger.info("provider_call", {
    providerId: event.providerId,
    operation: event.operation,
    jobId: event.jobId,
    result: event.result,
    providerRequestId: event.providerRequestId
  });
}
```

**Cần kiểm tra đầu vào của log**: `providerRequestId` có thể là chuỗi đến từ bên thứ ba; cần giới hạn độ dài/định dạng để tránh phá cấu trúc log hoặc đưa dữ liệu ngoài dự kiến. Nếu provider trả request ID đáng tin theo contract thì vẫn không được dùng ID đó thay bằng chứng danh tính.

### 10.3. Điểm rò ngoài application logger

| Vị trí | Điều dễ bị ghi ngoài ý muốn | Kiểm soát |
| --- | --- | --- |
| Gateway/reverse proxy | Query string có token, `Authorization` header | Không đặt bearer secret trong query nếu tránh được; cấu hình log allowlist |
| APM / distributed tracing | Request/response body, URL, header nhạy cảm | Tắt capture field nhạy cảm, sampling và giới hạn truy cập |
| Error reporting | Stack trace, environment, local variables | Redaction/allowlist và policy truy cập |
| Metrics | Credential hoặc email trong label giá trị cao | Chỉ dùng label định danh đã cho phép, không dùng secret |
| CI/CD logs | Token, env, config và output của script | Không echo secret; giảm quyền runner và giữ log có thời hạn |
| Message broker/DLQ | Full payload, error serialization | Schema tối thiểu, retention, consumer ACL, redaction |
| Client-side telemetry | Token từ localStorage hoặc response config | Không phát raw secret xuống client; kiểm soát SDK telemetry |
| Debug/admin endpoint | Cấu hình đã giải mã, environment variables | Tắt hoặc bảo vệ độc lập; không expose raw value |
| Database audit | Query literal chứa secret | Parameter binding và cấu hình audit phù hợp |

**Redaction ở nơi tiếp nhận log chỉ là một lớp bù trừ.** Nếu secret đã được phát sang một nền tảng telemetry bên thứ ba, việc xóa chuỗi trên dashboard không chứng minh mọi bản sao đã bị xóa. Hạn chế xuất ngay tại **nguồn tạo log**.

### 10.4. Kiểm tra response và log cùng nhau

Một endpoint trả DTO đúng có thể vẫn log full ORM entity trước khi map. Một worker giấu provider key trong response nhưng trace recorder ghi request outbound đầy đủ. Khi review, hãy đi theo **toàn bộ data flow**, không chỉ đối tượng cuối cùng gửi cho user.

## 11. Browser và mobile: những nơi không giữ server secret

Browser và app mobile là môi trường do người dùng cuối kiểm soát ở mức đáng kể. Không nên nhúng database password, private signing key, provider API key quyền cao hoặc cloud root credential vào JavaScript bundle, mobile binary hoặc source map.

### 11.1. Biến môi trường build không đảm bảo bí mật ở frontend

```ts
// KHÔNG AN TOÀN nếu giá trị được nhúng vào bundle client:
const providerAdminKey = clientBuildEnv.PROVIDER_ADMIN_KEY;
await fetch("https://provider.example.invalid/admin/send", {
  headers: { Authorization: "Bearer " + providerAdminKey }
});
```

Tên biến có chữ `ENV`, `PRIVATE` hoặc `SECRET` không bảo đảm nó không được bundle vào mã tải xuống trình duyệt. Nếu frontend cần dùng chức năng của provider, hãy thiết kế backend/proxy kiểm AuthN/AuthZ và thực hiện thao tác cụ thể.

### 11.2. Browser vẫn có credential của riêng nó

Nhiều ứng dụng cho browser nhận session cookie hoặc access token. Điều này có thể hợp lệ theo kiến trúc xác thực, nhưng token vẫn là **credential**:

- Cookie phiên có thể dùng `HttpOnly`, `Secure`, `SameSite` thích hợp để giảm một số đường lộ và gửi chéo site.
- `HttpOnly` ngăn JavaScript đọc cookie, **không ngăn** JavaScript độc hại thực hiện request trong phiên đang mở; phòng vệ XSS và AuthZ vẫn cần.
- `SameSite` hỗ trợ giảm một số rủi ro CSRF, **không nên là biện pháp CSRF duy nhất** khi threat model yêu cầu biện pháp bổ sung.
- Nếu dùng bearer token trong bộ nhớ client, đánh giá rủi ro XSS, exfiltration, refresh/rotation và phạm vi quyền.
- Không lưu private server key hoặc credential của service khác vào client chỉ vì browser đã có session.

### 11.3. Public key và public configuration

Không mọi biến cấu hình đều cần giữ kín. Public key xác minh chữ ký, client ID công khai hoặc endpoint public có thể xuất sang frontend khi thiết kế yêu cầu.

Nhưng **public client ID không phải client secret**. Một hệ thống dùng OAuth/OIDC phải phân biệt public client và confidential client theo khả năng giữ secret thực tế; không cho browser giả làm confidential backend vì nó có một chuỗi `client_secret` trong bundle.

## 12. Queue, event và worker: không gửi credential theo message

Worker đôi khi cần gọi provider hoặc object store. Một anti-pattern là API gửi luôn credential trong message:

```json
{
  "jobId": "job-271",
  "tenantId": "tenant-A",
  "documentId": "doc-901",
  "providerApiKey": "DO_NOT_SEND_RAW_SECRET_IN_EVENT",
  "databasePassword": "DO_NOT_SEND_RAW_SECRET_IN_EVENT"
}
```

Ngay cả nếu queue được mã hóa khi lưu hoặc truyền, consumer có quyền subscribe, broker admin, DLQ, retry processor và log debug có thể nhận các bản sao. Message có thể bị replay sau khi nhu cầu ban đầu đã kết thúc.

### 12.1. Thiết kế message tối thiểu

```json
{
  "eventType": "document.export.requested.v1",
  "eventId": "evt-320",
  "jobId": "job-271"
}
```

Worker dùng danh tính workload để yêu cầu **Job Service** cung cấp scope đã được phê duyệt. Data API/Storage kiểm grant theo job/tenant/document/action/TTL. Worker chỉ gọi các **capability service** cần thiết, không nhận key quản trị.

### 12.2. Giấu secret không có nghĩa bỏ qua quyền

| Tầng | Kiểm tra cần có | Sai lầm cần tránh |
| --- | --- | --- |
| Producer | Có được tạo job và publish sự kiện không? | Mọi service đều publish với admin credential chung |
| Broker | Producer/consumer có ACL topic đúng không? | Topic chứa dữ liệu dư và replay tự do |
| Job Service | Job tồn tại, đúng tenant/actor, còn hiệu lực? | Tin `role`/`tenantId` trong JSON queue |
| Worker | Có đúng identity, lease/job và action không? | Dùng grant của job A cho job B |
| Data API | Resource, tenant, TTL và action được ràng buộc? | Tin worker nội bộ rồi trả mọi record |
| Secret/Key Service | Caller có quyền **dùng** đúng key cho đúng purpose? | Trả raw key hoặc ký arbitrary payload |
| Storage | Có được đọc/ghi đúng object cho job? | Cho worker quyền bucket admin |
| Audit | Ghi decision và outcome không chứa secret? | Log toàn bộ message/token |

### 12.3. Khi webhook cần secret xác minh

Một receiver có thể cần xác minh chữ ký HMAC của provider. Không đưa webhook secret sang mọi worker hoặc vào payload queue. Một ingress service có trách nhiệm xác minh **raw request body** theo giao thức provider, timestamp/replay nếu cần, rồi chuyển sự kiện đã kiểm chứng ở dạng **metadata tối thiểu**.

Consumer downstream vẫn kiểm job và quyền nghiệp vụ. Một message đã được ingress xác minh nguồn không tự trở thành bằng chứng user được đọc tài liệu hoặc thanh toán hóa đơn nào đó.

### 12.4. Shared credential nhà cung cấp

Nếu provider chỉ hỗ trợ một API key cho cả tổ chức, **Integration Gateway** có thể giữ key đó. Các service nội bộ dùng identity riêng gọi `sendApprovedMessage(jobId)` với quota và policy. Provider có thể vẫn chỉ nhìn thấy API key chung; audit nội bộ cần nối actor/workload/job với provider request ID, nhưng không được tuyên bố provider đã quy thuộc được từng actor.

Nếu raw provider key đã bị consumer hoặc attacker biết trước đó, thêm gateway không làm bản sao key mất hiệu lực. Cần **rotate/revoke ở provider** khi chuyển kiến trúc.

## 13. Khi bắt buộc cấp credential mới: ngoại lệ có kiểm soát

Chủ đề “không trả raw secret ra ngoài” **không nên biến thành cấm mọi chức năng cấp token**. Điểm cần kiểm soát là **đích nhận được ủy quyền** và **mức quyền token mới**.

### 13.1. Ví dụ tạo API key cho chủ tài khoản

Một quy trình thường có:

1. Actor đăng nhập, được xác thực mạnh tương xứng rủi ro và có quyền **tạo key** cho đúng tenant/tài khoản.
2. Server tạo giá trị secret có entropy đủ cao bằng bộ sinh ngẫu nhiên mật mã đáng tin; không dùng timestamp, ID có thể đoán hoặc `Math.random()` cho token bảo mật.
3. Key có ID/prefix để quản lý, **scope, resource, người sở hữu, ngày hết hạn và trạng thái**.
4. Server lưu **verifier** thay vì nhất thiết lưu plaintext key, khi giao thức cho phép (ví dụ hash mật mã của API key entropy cao).
5. Trả raw key **một lần** trong response qua kênh được bảo vệ, cho đúng actor đã được cấp quyền. Không cho trang lịch sử gọi endpoint “xem lại” raw key.
6. Không ghi raw key vào application logs, telemetry, analytics, email hoặc event.
7. Có cơ chế rotate/revoke, hiển thị metadata an toàn như prefix, ngày tạo, scope và lần dùng gần nhất theo chính sách.

**Lưu ý về hashing:** API key entropy cao có thể dùng verifier hash phù hợp thiết kế và không cần lưu plaintext để so khớp; mật khẩu do con người tạo thường cần **password hashing có salt và chi phí phù hợp**, không nên thay bằng fast hash đơn giản. Nếu API cần dùng key để gọi provider khác, chỉ lưu hash là **không đủ để tái tạo key**; cần vault/secret manager và quyền đọc đúng nơi hoặc phương án proxy/federation.

### 13.2. Response “hiển thị một lần” vẫn là secret đã đi ra ngoài

```json
{
  "keyId": "ak-741",
  "scope": ["documents:read"],
  "expiresAt": "2027-01-01T00:00:00Z",
  "secretValue": "ONLY_RETURN_ON_CREATION_TO_AUTHORIZED_OWNER"
}
```

Payload chỉ mô tả giao diện. Giá trị `secretValue` **không phải key thật** và không nên được copy vào code sản phẩm. Khi triển khai cần kiểm soát browser cache, response logs, quyền tạo key, masking, CSRF nếu dùng cookie, anti-automation và thông báo người dùng lưu ở nơi an toàn.

Nếu người dùng mất secret mới cấp, nên **tạo/rotate key mới** thay vì tìm cách đọc lại giá trị thô từ hệ thống. Nếu hệ thống đã chọn lưu plaintext key để gọi downstream, việc chỉ hiển thị một lần ở UI **không có nghĩa backend không thể đọc key**; cần mô tả trung thực thuộc tính thực tế.

### 13.3. Password reset không trả mật khẩu cũ

Một hệ thống lưu verifier mật khẩu đúng cách không cần biết mật khẩu cũ dạng plaintext để xác thực hoặc khôi phục. Password reset nên là **quy trình đặt mật khẩu mới** sau xác minh chủ thể, không phải gửi lại mật khẩu cũ qua email.

Không đưa password, reset token hoặc session token vào log/debug. Reset link/token tự nó là bearer capability; cần thời gian sống và chống tái sử dụng theo thiết kế.

### 13.4. Bootstrap và break-glass

Một số sự kiện ban đầu cần chuyển giao credential quản trị hoặc recovery secret. Đó phải là quy trình **ngoại lệ được bảo vệ riêng**, không phải API `GET /admin/raw-secret` hoạt động thường trực:

- Định danh người được phép nhận và người phê duyệt nếu cần.
- Kênh chuyển giao phù hợp và giảm bản sao không cần thiết.
- Thời hạn, vị trí lưu, quyền truy cập và cơ chế thay/thu hồi.
- Audit ghi **ai nhận, khi nào và vì mục đích gì**, không ghi giá trị secret.
- Xử lý được khi người giữ credential rời tổ chức hoặc thiết bị thất lạc.

## 14. Kubernetes, cloud IAM và quy tắc cấp secret theo workload

Một secret được đặt trong nền tảng Kubernetes hoặc cloud vault không tự đảm bảo mọi workload chỉ thấy thông tin cần thiết.

### 14.1. Kubernetes Secret không phải encryption boundary hoàn chỉnh

Ở Kubernetes, manifest Secret thường chứa giá trị `data` được **base64 encode**, không phải tự động mã hóa an toàn chỉ nhờ base64. Nền tảng có cơ chế mã hóa at rest tùy cấu hình và cloud provider, nhưng ứng dụng được cấp quyền mount/read vẫn có thể nhận plaintext.

Những điều cần đánh giá:

- RBAC có cho phép workload/listener xem `Secret` hoặc sửa Pod để mount secret không?
- Service account và Pod identity có quyền ngoài nhiệm vụ?
- Có bật và kiểm chứng encryption at rest/KMS integration phù hợp?
- Secret được mount thành environment hay file, tiến trình nào có thể đọc?
- Secret có bị copy vào `kubectl describe`, log của controller/CI hoặc backup?
- Ai có quyền thay image, inject sidecar hoặc debug process đang giữ secret?
- Có biện pháp rotation/rollout mà không đưa raw secret vào Git?

### 14.2. Cấu hình workload không cần Kubernetes API token

```yaml
# Minh họa một worker gọi Signing Service, KHÔNG mount raw signing key.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: export-worker
  namespace: documents
spec:
  replicas: 2
  selector:
    matchLabels:
      app: export-worker
  template:
    metadata:
      labels:
        app: export-worker
    spec:
      serviceAccountName: export-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: example.invalid/export-worker:reviewed
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          env:
            - name: SIGNING_SERVICE_URL
              value: "https://signing-service.documents.svc"
```

**Đây là minh họa, không phải manifest production hoàn chỉnh.** Địa chỉ Signing Service không phải secret. Cấu hình chưa mô tả workload identity cho giao tiếp Signing Service, TLS, NetworkPolicy, quota job hoặc cơ chế output tạm. `automountServiceAccountToken: false` chỉ tắt mount token Kubernetes API mặc định; một số cơ chế workload identity khác có cách cấp token riêng phải được thiết kế và kiểm chứng tương ứng.

### 14.3. Đổi `secretKeyRef` sang vault chưa đủ

Nếu worker không có `secretKeyRef` nhưng lại có quyền gọi vault lấy mọi secret, nó vẫn có đường đọc raw signing key. Cần kiểm tra **IAM policy thực tế** của identity và quyền `get/read`, không chỉ kiểm tra Pod spec.

Tương tự, nếu Signing Service chạy trong cùng pod với worker không đáng tin và hai container chia sẻ volume/process namespace/credential, ranh giới bảo vệ có thể yếu hơn dự kiến. Xác định ranh giới thực thi theo threat model.

## 15. Tenant, environment và key purpose

Secret của một hệ thống nhiều tenant nên được phân chia theo những chiều rủi ro có ý nghĩa:

| Chiều | Ví dụ tách phạm vi | Rủi ro nếu dùng chung quá rộng |
| --- | --- | --- |
| **Môi trường** | Production signing key khác staging | Chiếm staging có thể giả kết quả production |
| **Chức năng** | Key ký link khác key ký session/token | Một key lộ làm giả nhiều loại capability |
| **Service** | Provider credential chỉ trong Notification Gateway | Worker bị chiếm có thể gửi request provider tùy ý |
| **Tenant / customer** | Key context/grant hoặc storage policy theo tenant khi phù hợp | Một credential bị lộ ảnh hưởng nhiều khách hàng |
| **Hành động** | `kms:Sign` khác `kms:Decrypt` và `getSecretValue` | Caller dùng quyền không cần thiết |
| **Tài nguyên** | Ký đúng object/job, không ký mọi đường tải | Tạo link cho tài liệu ngoài scope |
| **Thời gian** | Grant ngắn hạn/rotate key có kiểm soát | Credential còn hiệu lực lâu sau khi không còn nhu cầu |
| **Quyền quản trị** | Runtime không đổi key policy/IAM | RCE tự cấp quyền đọc nguyên khóa |

Tách key cho từng tenant không phải lúc nào cũng bắt buộc hoặc tối ưu; chi phí, giới hạn KMS, độ trễ, rotation và vận hành phải được xem xét. Nhưng nếu nhiều tenant chia sẻ cùng key, cần kiểm tra **resource authorization và cryptographic context** có được áp dụng thật, thay vì coi key chung là quyền đọc tất cả.

### 15.1. Phân biệt key ID và ownership

Một caller biết `keyId` chưa chắc được sử dụng key. Resource server/KMS phải kiểm tra IAM/resource policy. Ngược lại, nếu caller có quyền `Sign` trên một key bất kỳ, **ẩn key ID** không phải cơ chế phân quyền đáng tin.

### 15.2. Key rotation không tự sửa dữ liệu đã lộ

Rotate signing key có thể làm token/link cũ không xác minh được **nếu verifier đã ngừng tin key cũ** theo chính sách. Nếu vẫn giữ key cũ làm key xác minh vô hạn, credential đã được ký trước đó có thể tiếp tục hợp lệ đến hết TTL hoặc lâu hơn tùy format.

Rotate encryption key không nhất thiết re-encrypt toàn bộ dữ liệu ngay. Cần phân biệt **key versioning, unwrap/decrypt permissions, rewrapping và dữ liệu đã từng xuất plaintext**. Thu hồi key có thể làm mất khả năng giải mã dữ liệu hợp lệ nếu không có phương án recovery được duyệt.

## 16. Threat model: secret không lộ nhưng capability vẫn bị lạm dụng

Giả sử Notification Gateway giữ provider API key và Document Signing Service giữ private key; consumer chỉ được gọi API chức năng. Khi một consumer bị RCE, vẫn cần đánh giá:

| Tình huống | Điều kẻ tấn công thử | Ranh giới ngăn chặn cần có |
| --- | --- | --- |
| Worker bị chiếm | Gọi `sign()` cho file tenant khác | Signing Service kiểm job, actor, tenant, resource và TTL |
| Token service bị chiếm | Phát token `admin` với arbitrary claims | Issuer policy cố định, quyền grant hẹp, audit và control plane riêng |
| Notification bị chiếm | Gửi hàng triệu email hoặc dữ liệu nhạy cảm ra ngoài | Recipient/payload validation, per-tenant quota, egress và audit |
| SecretRef bị sửa | Dùng `secret://prod/admin` thay provider secret | Secret resolver IAM/purpose policy, không cho chọn path tùy ý |
| Queue bị giả message | Kèm job ID/tenant ID của người khác | Producer ACL, Job Service và Data API kiểm chứng độc lập |
| Controller trả raw entity | Secret/ciphertext bị JSON-serialize | DTO allowlist, schema và tests |
| Logger lỗi | In toàn bộ environment hoặc header | Logging allowlist, redaction và audit giới hạn |
| CI bị chiếm | Đưa key vào artifact, đổi permission để đọc vault | Build/deploy/IAM separation, artifact review và policy gate |
| KMS principal bị chiếm | Gọi `Decrypt` hoặc `Sign` ngoài nhiệm vụ | Key policy, IAM conditions, audit, scope và phát hiện bất thường |
| Integration Gateway bị chiếm | Dùng provider key trực tiếp | Ranh giới runtime/network, provider quota, khả năng revoke |
| Control plane bị chiếm | Gắn signing key cho workload mới | Separation of duties, approval, độc lập audit, giám sát drift |
| Backup/debug bị truy cập | Đọc bản sao secret hoặc process dump | Access policy, retention, encryption và giám sát |

### 16.1. Kết luận từ giả định một component bị chiếm

Encapsulation **không loại bỏ hoàn toàn năng lực của component**. Signing Service đúng cách vẫn có thể phát chữ ký cho job hợp lệ; Notification Gateway vẫn có thể gửi một thông báo được phép. Mục tiêu là khi một consumer bị chiếm:

1. Nó **không lấy được raw key** để mang đi sử dụng ở nơi khác.
2. Nó **không yêu cầu thao tác vượt scope**, hoặc việc vượt đó bị từ chối ở nơi thực thi độc lập.
3. Nó có **quota và thời hạn** để giảm tác động.
4. Audit có thể xác định job/actor/workload/action mà không lưu raw secret.
5. Tổ chức có thể **thu hồi grant/credential**, cô lập workload và điều tra khi cần.

Nếu KMS signer nhận mọi byte và không phân quyền theo nội dung, việc khóa non-exportable chỉ giải quyết **key exfiltration** chứ không giải quyết **misuse of signing authority**. Đây là một ranh giới rất quan trọng khi review secure design.

## 17. Xử lý lỗi và thay đổi quyền theo hướng bảo vệ

Một hệ thống có interface nhỏ nhưng khi lỗi lại trả raw config hoặc cấp credential admin để “chạy tạm” vẫn không đạt mục tiêu.

| Lỗi | Hành vi an toàn | Phản ví dụ nguy hiểm |
| --- | --- | --- |
| Secret Manager tạm không khả dụng | Từ chối tác vụ cần secret mới, hoặc dùng phiên bản cache còn hợp lệ theo chính sách đã duyệt | Hardcode master key làm fallback |
| KMS `Sign` trả lỗi quyền | Ghi loại lỗi tối thiểu, từ chối hoặc xử lý retry có giới hạn | Gọi `GetSecretValue` để ký tại consumer |
| Caller thiếu AuthN/AuthZ | Không phát kết quả ký hay provider request | Cho phép vì endpoint là `/internal` |
| Grant hết hạn hoặc bị thu hồi | Từ chối thao tác mới; xử lý job theo chính sách | Dùng lại grant của job cũ |
| Signing Service bị quá tải | Rate limit, bounded retry và cơ chế backpressure | Tắt kiểm tra policy để tăng throughput |
| Provider API lỗi xác thực | Cô lập, rotate/revoke nếu có dấu hiệu lộ; không in secret | Log nguyên header `Authorization` |
| DTO serialization lỗi | Trả lỗi an toàn và audit phù hợp | Trả raw ORM object để “debug” |
| Policy/audit service timeout | Không cấp quyền nhạy cảm khi điều kiện bắt buộc chưa được xác minh | `catch { return true; }` |
| Rotation thất bại | Roll forward/rollback có kiểm soát theo trạng thái key còn an toàn | Khôi phục credential đã xác nhận bị lộ |
| Export job bị hủy | Dừng cấp link mới và áp dụng hạn dùng/thu hồi phù hợp | Signed URL sống dài không giới hạn |

**Fail securely không đồng nghĩa mọi request luôn thất bại.** Những chức năng public không cần secret có thể tiếp tục; những thao tác đã được ủy quyền trước và có grant còn hợp lệ có thể có chính sách riêng. Điều không được phép là tạo **quyền mới, rộng hơn** chỉ vì dependency bảo mật đang lỗi.

### 17.1. Cached secret có phù hợp không?

Cache trong bộ nhớ có thể giúp khả năng sẵn sàng, nhưng làm tăng nơi secret tồn tại. Khi dùng:

- Giới hạn **process và identity** có quyền đọc cache.
- Không đặt secret vào cache dùng chung với nhiều module/tenant.
- Xác định TTL, cách reload và chính sách khi revoke/rotate.
- Kiểm tra khi credential cũ bị thu hồi, client thực sự ngừng sử dụng.
- Không dùng cache làm lý do duy trì quyền vô hạn.

Với private key không xuất được, ưu tiên **API thực hiện phép toán** thay vì sao chép key ra cache ứng dụng. Với provider secret bắt buộc dùng tại runtime, chọn cache theo rủi ro/hiệu năng và ghi rõ ranh giới thực tế.

### 17.2. Audit cả yêu cầu và kết quả

Một event `sign.requested` chỉ chứng minh có yêu cầu, không chứng minh chữ ký đã được phát. Một event `policy.allowed` chưa chắc kết quả đã thành công. Thiết kế audit có thể phân biệt:

- Caller và actor đã được xác minh.
- Operation, key/resource identifier không nhạy cảm quá mức, job/tenant, policy version.
- Quyết định `ALLOW/DENY`.
- Kết quả `ISSUED/FAILED/REVOKED` và thời điểm.
- Correlation ID đã được tạo hoặc kiểm soát theo chính sách.

Không ghi **raw signature payload nhạy cảm** nếu nó chứa thông tin riêng tư, không ghi bearer token/link và không ghi private key. Audit phải đặt ngoài quyền sửa/xóa của consumer được giám sát.

## 18. Migration: bỏ các getter trả raw secret trong hệ thống cũ

Một ứng dụng lâu năm có thể đã có nhiều method như `getDbPassword()`, `getSigningKey()`, `getEmailProviderKey()`. Không nên đổi tên chúng thành `getCredentialHandle()` mà giữ nguyên dữ liệu/khả năng sử dụng.

### 18.1. Lộ trình từng bước

**Bước 1 — Kiểm kê:** Xác định secret nào được tạo ở đâu, consumer nào đang nhận, đường truyền, log, cache, backup, version, quyền và cách thu hồi. Chú ý cả các **bản sao đã phát** chứ không chỉ entry trong vault.

**Bước 2 — Phân loại mục đích:** Với từng consumer, hỏi có thật sự cần raw bytes không. Tách các nhu cầu thành `sign`, `verify`, `send`, `decrypt-for-purpose`, `read-for-job` và những ngoại lệ bắt buộc phân phối credential.

**Bước 3 — Xây capability service:** Cung cấp API nhỏ có AuthN/AuthZ, resource/action/tenant scope, quota, timeout, audit và chính sách lỗi. Không cung cấp fallback `getRawKey`.

**Bước 4 — Tách danh tính và quyền:** Gỡ `read secret` khỏi consumer chuyển sang API; cấp riêng identity hẹp cho signing/integration gateway. Kiểm chứng IAM thực tế, không chỉ sửa code import.

**Bước 5 — Chuyển consumer:** Ưu tiên consumer dễ bị chiếm như parser/worker/client integration; giữ contract mới có test dương tính và âm tính.

**Bước 6 — Kiểm tra kênh phụ:** HTTP response, serializer, logs, tracing, DLQ, CI artifacts, crash dumps và backup. Thực hiện quét/kiểm tra phù hợp chính sách nhưng đừng phụ thuộc duy nhất vào regex.

**Bước 7 — Rotate/revoke raw secret cũ:** Sau khi consumer hợp lệ đã chuyển, vô hiệu credential cũ ở **nơi chấp nhận credential**. Nếu key bị nghi đã lộ, ưu tiên phản ứng sự cố thay vì chờ lịch migration.

**Bước 8 — Xóa đường cũ:** Bỏ getter, route/debug endpoint và quyền read secret dư. CI/admission và API contract tests phải chặn việc tái xuất.

**Bước 9 — Theo dõi drift:** Kiểm tra runtime identities, vault/KMS policies, secret mounts, dependency graph và actual requests. Đặt owner cho mọi ngoại lệ còn lại.

### 18.2. Lưu ý về đường chuyển đổi song song

Nếu tạm thời vừa có API cũ trả raw key vừa có Signing Service mới, **rủi ro chưa biến mất**. Cần hạn chế caller cũ, đặt thời hạn loại bỏ, audit việc sử dụng và thu hồi quyền theo từng giai đoạn.

Không giữ endpoint trả raw key vô hạn chỉ vì một consumer cũ chưa được sửa. Trong thời gian chờ, giảm quyền/nguồn truy cập và đánh giá rủi ro được chấp thuận theo quy trình.

### 18.3. Rollback phải giữ invariant bảo mật

Nếu Signing Service lỗi sau deploy, rollback về phiên bản ứng dụng tự đọc master key có thể khôi phục chức năng nhưng phá ranh giới vừa thiết kế. Nên chuẩn bị:

- Kiểm thử tương thích trước rollout.
- Key/version rotation có giai đoạn chuyển tiếp được kiểm soát.
- Khả năng scale/restart Signing Service và khôi phục dịch vụ lưu khóa.
- Điều kiện từ chối thao tác nhạy cảm khi hệ thống không thể xác minh quyền.

Một rollback không được tái sử dụng key đã bị xác nhận lộ hoặc mở quyền `secrets:readAll` cho mọi workload.

## 19. Kiểm thử âm tính: chứng minh không thể nhận raw secret

Một test chỉ xác minh `getSigningKey()` không được gọi trong happy path là **chưa đủ**. Cần chứng minh cả hợp đồng response và **quyền thực tế** từ identity của consumer.

| Đường kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **HTTP serialization** | Gọi endpoint cấu hình provider bằng user chỉ có quyền xem | Không có `apiKey`, `privateKey`, `secretValue`, ciphertext nhạy cảm hay raw vault response |
| **Mass assignment** | Client cố đặt `signingKey`/`providerSecret` trong body update | Field bị từ chối hoặc xử lý theo policy, không bị lưu/phát ngoài ý muốn |
| **GraphQL/SDK** | Query các field được schema công bố | Không có resolver/field trả raw credential |
| **Logging** | Gây lỗi provider AuthN, schema, KMS và HTTP timeout | Không ghi header `Authorization` hoặc raw token |
| **Tracing/APM** | Thử luồng export có bearer signed URL | Trace không chứa private key hoặc signed URL |
| **Queue/DLQ** | Chạy job lỗi rồi xem payload/event/DLQ theo quyền kiểm thử | Không chứa raw provider API key, DB password hoặc token |
| **Worker IAM** | Dùng identity thật của Export Worker yêu cầu đọc signing key từ vault | Bị từ chối ở Secret Manager/IAM |
| **KMS permission** | Worker gọi trực tiếp operation không thuộc nhiệm vụ | Bị từ chối theo key/resource policy |
| **Signing oracle** | Dùng grant job A yêu cầu ký link cho tài liệu B | Signing Service từ chối |
| **Wrong audience** | Dùng token của Document API gọi Signing Service | Bị từ chối |
| **Wrong tenant** | Caller tenant A yêu cầu cấp link tenant B | Bị từ chối, không tiết lộ tài nguyên |
| **Expired grant** | Dùng grant đã hết hạn hoặc đã revoke | Không phát chữ ký/link mới |
| **Arbitrary payload** | Caller cố đưa thông điệp/thuật toán ký ngoài contract | Bị từ chối, không tạo chữ ký tùy ý |
| **Provider proxy** | Consumer tự chọn URL/HTTP method/credential name | Gateway không trở thành proxy toàn quyền |
| **Production separation** | Workload staging gọi signing key production | IAM/service policy từ chối |
| **Kubernetes mount** | Manifest worker thử mount secret quản trị trái policy | Admission/IAM từ chối |
| **CI boundary** | Build job thử đọc raw production secret hoặc sửa key policy | Bị từ chối |
| **Audit tampering** | Consumer cố sửa/xóa audit về việc gọi Signing Service | Bị từ chối |
| **Cache** | Người khác quyền yêu cầu response cache cấu hình | Không trả dữ liệu ngoài scope hoặc secret |
| **Rotation** | Thử dùng credential cũ sau revocation tại provider | Credential cũ bị từ chối tại điểm sử dụng |
| **Failure mode** | KMS/policy/vault unavailable | Không fail-open và không fallback tới raw key admin |
| **Schema evolution** | Thêm field secret vào entity/database model | DTO/event không tự động trả trường mới |

### 19.1. Kiểm thử dương tính

Đừng để kiến trúc chặn mọi thứ mà nghiệp vụ không hoạt động. Cần xác minh:

1. Export Worker với grant hợp lệ tạo được signed URL đúng tài liệu và TTL, **không có quyền đọc private key**.
2. Notification Service gửi được email qua gateway mà **không cần biết provider API key**.
3. Người có quyền xem cấu hình nhận được `configured=true` và metadata được phép, không nhận raw secret.
4. API key mới tạo được phát **một lần** cho chủ tài khoản đã được xác minh; trang quản trị sau đó chỉ hiển thị metadata và có chức năng thu hồi.
5. Sau rotation, consumer mới dùng đúng credential hoặc service operation theo chính sách mà không cần khôi phục quyền cũ rộng.

### 19.2. Test với quyền thật, không chỉ mock

Một mock `vault.getSecret()` trả `Forbidden` không chứng minh policy cloud production đang chặn worker. Trong integration/security test được ủy quyền:

- Dùng **workload identity thực** hoặc phiên bản test ràng buộc cùng policy.
- Gọi resource API, KMS/vault, broker, storage với những quyền đúng/sai được cấu hình.
- Kiểm tra cả **source code contract** và **permission đã triển khai**.
- Đối chiếu request/job/actor trong audit mà không in raw token.
- Kiểm thử ranh giới API từ hướng caller thực tế, không chỉ unit test một helper.

### 19.3. Mutation test: buộc bộ test phát hiện đường lộ

Trong môi trường test được phép, thử có kiểm soát:

1. Thêm `privateKey` vào cấu trúc entity nguồn: HTTP/schema test phải phát hiện nếu field lộ.
2. Tạm mở quyền `read-secret` cho worker: IAM policy test hoặc drift detection phải phát hiện.
3. Cho Signing Service bỏ điều kiện `documentId`: negative test phải thất bại.
4. Bật tracing request/response headers: telemetry inspection phải phát hiện giá trị nhạy cảm.
5. Cho một message mang raw provider key: queue/schema test phải từ chối.

Mục đích là xác nhận bộ test bắt đúng **bất biến bảo mật**, không thực hiện thử nghiệm trên hệ thống không được phép.

## 20. Bài thực hành: refactor một hệ thống làm lộ signing key

### 20.1. Kiến trúc hiện tại

```text
Browser → Document API → Export Queue → PDF Worker → Object Storage
               |                |                |
               v                v                v
         Secret Manager    Shared Logging     Cloud KMS

Document API:
  - /internal/config trả toàn bộ ProviderConfigurationRow
  - /export/signing-key trả raw privateKey
  - JWT signing key được lưu cả trong một shared utilities package

Export Worker:
  - Có quyền read tất cả secret của namespace production
  - Dùng chung database admin credential với Document API
  - Message queue chứa raw providerApiKey và signedUrl
  - Được gọi KMS Sign với arbitrary bytes

Observability:
  - Logger in request.headers, config và provider response khi lỗi
  - DLQ lưu toàn bộ event và stack trace

Frontend:
  - Có provider API key quyền cao trong build-time environment

CI:
  - Token build có thể đọc secret production và sửa IAM key policy
```

### 20.2. Nhiệm vụ

1. Chỉ ra ít nhất **tám đường** raw secret có thể bị đọc, phát tán hoặc sử dụng vượt quyền.
2. Lập **data flow/trust boundary** cho việc phát hành link và gửi thông báo; xác định secret owner và consumer nào chỉ cần capability.
3. Thiết kế public API cho **Signing Service**: action, resource, job, tenant, TTL, caller identity và audit. Vì sao `sign(arbitraryBytes)` chưa đạt yêu cầu?
4. Thiết kế **Notification Gateway** giữ provider credential, định nghĩa ai được gọi, payload tối thiểu và quota.
5. Tạo DTO `ProviderConfigurationView` không chứa secret/ciphertext và viết kiểm thử schema evolution.
6. Chỉnh quyền workload, KMS/Secret Manager, CI và Kubernetes để worker không còn đường đọc private signing key.
7. Lập quy trình **rotation/revocation** cho những key có thể đã lộ qua log, queue, build artifact.
8. Trình bày **ngoại lệ hợp lệ** khi người dùng tạo API key mới: ai nhận, nhận khi nào, cách lưu verifier, không có endpoint đọc lại, thu hồi ra sao.
9. Viết ít nhất **tám negative tests**, ba positive tests và một diễn tập worker bị RCE.
10. Ghi ADR nêu lựa chọn, đánh đổi, cách đo hiệu quả và rủi ro còn lại.

### 20.3. Gợi ý lời giải

**Đường lộ:** API trả raw signing key; DTO config trả credential/ciphertext; package shared chứa key; worker có quyền vault rộng; queue/DLQ lưu raw key; APM/logger chứa config/header; frontend bundle provider admin key; CI đọc secret production; KMS Sign arbitrary bytes cho phép misuse dù key không xuất.

**Kiến trúc thay thế:** Browser chỉ gọi Document API. API kiểm quyền actor/tenant/resource rồi tạo job. Export Worker chỉ giữ workload identity và grant theo job; Signing Service phát link đúng tài liệu qua key được bảo vệ trong KMS/HSM. Notification Gateway kiểm job và gửi provider request; chỉ gateway có quyền lấy provider key khi không có cơ chế federation phù hợp.

**Kiểm thử:** Worker không gọi được `GetSecretValue` cho signing key, không ký tài liệu ngoài grant; config endpoint không trả secret; log/DLQ không chứa token; CI không lấy vault key; staging không dùng key production; job hết hạn bị từ chối; user hợp lệ vẫn xuất file, gửi email và tạo key mới một lần.

**Rủi ro còn lại:** Worker đang có grant vẫn có thể yêu cầu thao tác hợp lệ; nếu bị chiếm có thể lạm dụng phạm vi đó trong TTL. Signing Service và Integration Gateway là điểm tập trung năng lực, cần quota, policy chặt, runtime isolation, audit độc lập và khả năng disable key. Raw provider key có thể phải tồn tại trong gateway; ghi rõ giới hạn này thay vì tuyên bố “secret không bao giờ lộ trong bộ nhớ”.

## 21. Architecture Decision Record (ADR) mẫu

```text
ADR-084: Encapsulate signing key và provider credentials

Bối cảnh:
- Export/Notification cần sử dụng secret để ký URL và gọi provider.
- Một số API, worker và event hiện có thể nhận raw secret.
- Khi một consumer bị chiếm, secret có thể bị copy ra khỏi boundary
  và sử dụng ngoài kiểm soát ngay cả sau khi sửa ứng dụng.

Quyết định:
- Không cung cấp endpoint trả private signing key, DB admin credential
  hoặc provider secret cho consumer chỉ cần một nghiệp vụ.
- Signing Service cung cấp issueApprovedDownloadLink theo job/tenant/
  document/action/TTL và workload identity được xác minh.
- Key được giữ và sử dụng qua KMS/HSM có chính sách phù hợp; không cấp
  GetSecret/ExportKey cho worker khi không thật sự cần.
- Notification Gateway sở hữu provider key khi provider không hỗ trợ
  delegation, chỉ nhận job/payload đã được duyệt.
- Mọi API response dùng DTO allowlist; không tự serialize raw ORM entity.
- Không đưa raw secret/token vào queue, DLQ, log, trace, metrics,
  exception response, frontend bundle hoặc CI artifact.
- Secret/key/reference được phân quyền theo workload, environment,
  purpose, resource và thời gian; runtime không tự sửa key policy/IAM.
- Với API token mới phát cho chủ tài khoản, chỉ hiển thị giá trị mới một
  lần qua đường được cấp quyền, lưu verifier khi giao thức cho phép,
  có rotation/revocation và audit không chứa raw value.
- Thực thi policy ở nơi sử dụng, theo dõi drift và kiểm thử từ identity
  thực tế; không fail-open khi vault/KMS/policy lỗi.

Phương án không chọn:
- Tiếp tục cho worker gọi getRawSigningKey hoặc trả config entity.
- Chỉ ẩn field trong UI hoặc dùng TypeScript private modifier.
- Để mọi service gọi KMS Sign tùy ý vì key không export được.

Đánh đổi:
- Thêm API service, IAM, quota, audit, latency và quản lý vận hành.
- Cần xử lý outage, key rotation, giới hạn grant và retry phù hợp.
- Gateway giữ provider secret tạo điểm tập trung rủi ro cần cô lập.

Kiểm thử chấp nhận:
- HTTP/GraphQL/queue/DLQ/log/trace không có raw secret ngoài ngoại lệ
  cấp credential mới cho đúng chủ thể theo contract.
- Worker/CI dùng danh tính thực không được đọc private signing key.
- Signing Service từ chối sai tenant, job, resource, action, TTL,
  audience và arbitrary signing payload.
- Provider Gateway hạn chế recipient, quota, scope và audit.
- Rotation/revocation chặn credential cũ ở nơi chấp nhận.
- Export/notification hợp lệ vẫn thành công với quyền hẹp.

Rủi ro còn lại:
- Consumer có grant hợp lệ có thể yêu cầu tác vụ trong phạm vi đó.
- Key/credential bắt buộc dùng trong gateway vẫn tồn tại ở bộ nhớ.
- Signing Service/KMS/IdP/control plane là những phụ thuộc nhạy cảm
  cần protection, monitoring và quy trình ứng cứu độc lập.
```

## 22. Checklist review trước triển khai

- [ ] Đã phân loại secret, token, public key, key ID/reference, ciphertext và các bearer capability được phát.
- [ ] Với mỗi consumer, đã giải thích vì sao cần **dùng** secret hay thật sự cần **đọc raw bytes**.
- [ ] Không có endpoint `getRawSigningKey`, `getDbPassword` hoặc `getProviderSecret` không cần thiết.
- [ ] API chức năng dùng action/purpose/resource/tenant/TTL; không biến Signing Service thành oracle ký tùy ý.
- [ ] KMS/HSM/Secret Manager được chọn theo khả năng thực tế, không giả định mọi key luôn non-exportable.
- [ ] Workload identity và IAM phân biệt `Sign`, `Decrypt`, `GetSecretValue`, quản trị policy và các quyền khác.
- [ ] Key ID/secret reference không được dùng như bằng chứng cấp quyền.
- [ ] Frontend/mobile không chứa server signing key, provider admin key, DB password hoặc cloud root credential.
- [ ] API/GraphQL/gRPC dùng DTO/schema allowlist; không serialize entity/config/exception thô.
- [ ] Không mass-assign secret hoặc trường quyền từ input không đáng tin.
- [ ] Queue/event/DLQ không chứa raw provider key, password, private key hoặc bearer token không cần thiết.
- [ ] Logs/metrics/traces/error reporting không ghi raw secret, session cookie, `Authorization` hoặc signed URL nhạy cảm.
- [ ] Secret trong env/file mount được giới hạn theo đúng tiến trình, workload, volume và thời gian.
- [ ] Không mount vault credential hoặc signing key vào parser/worker chỉ cần gọi capability API.
- [ ] Có biện pháp phù hợp với dump, child process, debug và các bản sao trong memory/backup.
- [ ] API token mới được cấp đúng actor có quyền, chỉ hiển thị giá trị một lần theo thiết kế và có revoke/rotate.
- [ ] Password reset không trả lại mật khẩu cũ; password verifier được lưu bằng cơ chế phù hợp.
- [ ] Key/secret theo environment, tenant, service và purpose được phân vùng theo threat model.
- [ ] Signing/Provider Gateway xác minh caller, grant, destination, quota và không tự mở rộng quyền.
- [ ] Workload không tự thay IAM, key policy, trust relationship hoặc admission đang bảo vệ chính nó.
- [ ] Khi KMS/vault/policy/audit bắt buộc lỗi, không fallback tới raw master key hoặc fail-open.
- [ ] Có kế hoạch rotation, revocation ở nơi thực thi và xử lý các bản sao từng lộ trong CI/log/queue.
- [ ] Đã kiểm thử thực tế các API response, log, tracing, DLQ và các kênh phát dữ liệu ra ngoài.
- [ ] Đã kiểm thử âm tính với workload identity thật ở KMS/vault/data API và với wrong resource/tenant/job.
- [ ] Có kiểm thử positive path: ký URL, gửi notification, cấp API key mới và rotation hợp lệ.
- [ ] Có diễn tập một worker bị chiếm để chứng minh blast radius được thu hẹp.
- [ ] Đã ghi ngoại lệ, chủ sở hữu, đánh đổi, rủi ro còn lại và thời hạn loại endpoint legacy trong ADR.

## 23. Câu hỏi tự đánh giá

1. Vì sao `getRawSigningKey()` nguy hiểm hơn một API `issueApprovedDownloadLink(jobId)`?
2. Encapsulation trong cùng process bảo vệ tới đâu khi một dependency bị RCE?
3. Vì sao tên field `privateKey` có `private` trong TypeScript không tạo ranh giới an toàn đủ mạnh?
4. Secret Manager có bảo đảm caller được cấp `GetSecretValue` không thể thấy raw secret không?
5. KMS non-exportable key giải quyết được rủi ro nào, và vì sao vẫn phải ngăn `Sign` tùy ý?
6. Khi envelope encryption dùng plaintext DEK trong ứng dụng, giới hạn secret phải được quản lý thế nào?
7. Key ID khác raw key ra sao? Có thể dùng key ID để cấp quyền không?
8. Một signed URL có phải private signing key không? Vì sao nó vẫn cần bảo vệ?
9. Tại sao API trả DTO allowlist tốt hơn việc xóa vài field khỏi ORM entity rồi trả toàn bộ object còn lại?
10. Vì sao che raw secret ở UI không đủ nếu GraphQL hoặc REST vẫn trả field đó?
11. Những đường log/trace/DLQ nào có thể phát tán token dù endpoint trả response an toàn?
12. Khi nào browser được nhận bearer token, và vì sao browser không nên nhận provider admin key?
13. API key mới tạo được phép hiển thị một lần trong điều kiện nào? Có nên cho endpoint đọc lại raw key?
14. Khác biệt giữa verifier hash của API key entropy cao và password hash của mật khẩu con người là gì?
15. Vì sao message queue nên mang job ID thay vì raw provider key hoặc DB password?
16. Một Signing Service nhận `sign(arbitraryBytes)` có thể thành confused deputy như thế nào?
17. Tại sao worker không có `secretKeyRef` trong Pod chưa chứng minh nó không đọc được raw vault secret?
18. Rotate secret trong vault có làm bản sao credential đã lộ mất hiệu lực ở provider không?
19. Khi KMS không phản hồi, hệ thống phải tránh những đường fallback nào?
20. Bạn cần kiểm thử gì để chứng minh một workload bị chiếm không đọc được signing key dù vẫn tạo link cho job hợp lệ?

**Ghi nhớ:** **Không trả raw secret ra ngoài** là giữ giá trị bí mật trong ranh giới thật sự cần nắm giữ nó và công bố **thao tác nhỏ nhất** mà consumer được phép yêu cầu. Chỉ ẩn field, đổi tên getter hay mã hóa lúc truyền chưa tạo đủ bảo vệ. Hãy kết hợp DTO allowlist, workload identity, KMS/HSM hoặc gateway được kiểm soát, phân quyền tại nơi dùng, giới hạn key purpose/tenant/TTL, logging an toàn, rotation và kiểm thử từ quyền runtime thực tế. Khi buộc phải phát hành một credential, đó là ngoại lệ có chủ thể nhận, scope và vòng đời rõ ràng. Một hệ thống chỉ an toàn hơn khi consumer không thể **lấy khóa thô** và cũng không thể **lạm dụng quyền sử dụng khóa** ngoài nhiệm vụ.
