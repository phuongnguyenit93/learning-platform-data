# Bảo vệ secret đúng chỗ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **open design**: bảo mật không được dựa vào việc giấu thuật toán, kiến trúc hay tên endpoint; những bí mật thật sự vẫn phải được bảo vệ.
2. Phân biệt **secret**, thông tin định danh công khai, dữ liệu nhạy cảm và thông tin vận hành; xác định ai thực sự cần biết hoặc sử dụng từng loại.
3. Vẽ luồng dữ liệu bí mật, xác định ranh giới tin cậy và thiết kế vòng đời secret từ tạo, cấp phát, sử dụng, rotation đến thu hồi.
4. Ngăn secret xuất hiện sai chỗ: source, repository, CI/CD, image, frontend/mobile, URL, log, telemetry và backup không được bảo vệ.
5. Sử dụng secret manager, KMS và danh tính workload kết hợp với đặc quyền tối thiểu, mặc định từ chối và phòng vệ chiều sâu.
6. Kiểm chứng thiết kế bằng kiểm thử âm tính và kịch bản secret bị lộ trước khi triển khai.

## 1. Open design: an toàn dù người khác hiểu cơ chế

Nguyên tắc **open design** nói rằng tính an toàn của hệ thống không nên phụ thuộc vào việc giữ kín thiết kế và cách các cơ chế bảo vệ hoạt động. Đây là tư tưởng gần với nguyên tắc Kerckhoffs trong mật mã: ngay cả khi phương pháp mã hóa đã được công bố, hệ thống vẫn phải giữ được bảo đảm an toàn **khi khóa cần giữ bí mật không bị lộ**.

Ví dụ, một API không trở nên an toàn chỉ vì đường dẫn quản trị là `/secret-admin-panel-8492`. Nếu bất kỳ ai biết URL đều có thể sửa tài khoản, hệ thống không có kiểm soát phân quyền thực sự.

Thiết kế tốt có thể công bố API, sử dụng giao thức và thuật toán tiêu chuẩn nhưng vẫn an toàn nhờ:

- Xác thực đúng danh tính; phân quyền theo hành động và tài nguyên.
- Chỉ cấp secret, khóa và credential cho chủ thể cần sử dụng.
- Giới hạn thời gian và phạm vi quyền; có đường thu hồi và kiểm toán.
- Bảo vệ dữ liệu trên đường truyền, tại nơi lưu trữ và trong lúc xử lý.
- Khi không xác minh được điều kiện bảo mật, từ chối thao tác nhạy cảm thay vì bỏ qua kiểm tra.

> **Ý chính:** Có thể cho người khác biết **cơ chế**; không được cho người không có quyền biết hoặc sử dụng **secret**. Đừng coi việc giấu thuật toán, URL hay tên biến như một lớp kiểm soát truy cập.

Open design không bắt buộc công khai toàn bộ source code hoặc sơ đồ production. Thông tin về tài sản, kiến trúc hạ tầng và quy trình vận hành có thể nhạy cảm và cần hạn chế truy cập. Tuy vậy, sự bí mật của chúng chỉ nên là biện pháp bổ trợ, không phải điều kiện duy nhất để hệ thống an toàn.

### 1.1. Phân biệt che giấu với bảo vệ

| Tình huống | Dựa vào che giấu | Kiểm soát bảo mật thực sự |
| --- | --- | --- |
| API quản trị | Đổi tên endpoint thành chuỗi khó đoán | Xác thực mạnh, phân quyền, giới hạn mạng, audit |
| Giao thức mã hóa | Dùng thuật toán tự viết, không công bố | Primitive được kiểm chứng, quản lý khóa, toàn vẹn bản mã |
| API token | Base64 mã người dùng cộng thời gian | Token không thể giả mạo, issuer/audience/scope/expiry |
| Database | Giấu số cổng, không ghi trong tài liệu | Network boundary, IAM/DB role và quyền dữ liệu |
| Dịch vụ nội bộ | Tin rằng chỉ người trong mạng biết endpoint | Workload identity, xác thực mTLS hoặc cơ chế phù hợp, AuthZ |
| Secret cấu hình | “Tên biến môi trường không ai biết” | Quản lý bí mật, quyền đọc có giới hạn, rotation và thu hồi |

Một tên endpoint khó đoán có thể giảm việc dò quét ngẫu nhiên nhưng không bảo đảm an toàn khi URL được lộ qua log, lỗi ứng dụng hoặc tài liệu.

## 2. Cái gì thật sự là secret?

**Secret** là thông tin mà việc lộ ra có thể cho một bên không được phép khả năng xác thực, ký, giải mã, gọi API hoặc thao tác trên tài nguyên. Ví dụ: mật khẩu dịch vụ, private key, token truy cập, cookie phiên, credential cơ sở dữ liệu và API key có quyền sử dụng.

Ngược lại, không phải mọi giá trị được gọi là `key`, `token` hoặc `id` đều cần được giữ bí mật.

| Loại thông tin | Ví dụ | Quy tắc xử lý |
| --- | --- | --- |
| **Secret thực** | Private key, mật khẩu DB, API key có quyền, signing key | Bảo vệ giá trị và quyền sử dụng, giới hạn nơi tồn tại |
| **Credential tạm thời** | Access token, refresh token, session cookie, signed URL | Bảo vệ trong thời hạn hiệu lực; scope, expiry và thu hồi |
| **Thông tin công khai theo thiết kế** | Public key, OAuth client ID, ID ứng dụng | Có thể lộ; không coi chúng là bằng chứng đủ để cấp quyền |
| **Thông tin cấu hình** | Thuật toán dùng, tên protocol, số cổng | Không lấy sự bí mật làm cơ chế bảo vệ duy nhất |
| **Thông tin vận hành nhạy cảm** | Sơ đồ mạng, inventory, lịch backup | Hạn chế phân phối thích hợp nhưng vẫn cần kiểm soát độc lập |
| **Dữ liệu nghiệp vụ nhạy cảm** | Hóa đơn, hợp đồng, thông tin khách hàng | Bảo vệ theo chính sách dữ liệu và phân quyền tài nguyên |

**Public key** dùng xác minh chữ ký có thể công khai; **private key** tương ứng phải được bảo vệ. OAuth `client_id` không phải secret, đặc biệt với ứng dụng trình duyệt/mobile; nó không được sử dụng như bằng chứng duy nhất để tin một request.

### 2.1. Secret dưới hình dạng khó nhận biết

- URL đặt lại mật khẩu mang token còn hạn.
- Link tải có chữ ký, ai sở hữu link cũng có thể dùng như bearer credential.
- Webhook secret hoặc key xác minh nguồn gửi.
- Access token bị ghi trong HTTP header của proxy log.
- File cấu hình chứa password hoặc khóa nằm trong artifact build.

Nếu chỉ cần **sở hữu giá trị** đã đủ để làm điều gì đó, hãy đối xử với nó như một credential, dù nó là URL, cookie hay chuỗi header.

## 3. Đặt secret tại đúng ranh giới tin cậy

Giả sử nền tảng quản lý tài liệu nhiều tenant gồm browser, Document API, worker và hệ thống quản lý bí mật.

```mermaid
flowchart LR
    U["Browser / người dùng<br/>môi trường không đáng tin"]
    EDGE["Public API / BFF<br/>xác thực request"]
    APP["Document Service<br/>workload identity"]
    W["Preview Worker<br/>quyền theo job"]
    SM["Secret Manager / KMS<br/>quyền theo mục đích"]
    DB[("Kho dữ liệu<br/>quyền theo tenant")]
    AUD[("Audit riêng<br/>không chứa secret")]

    U -->|"HTTPS, không có backend API key"| EDGE
    EDGE -->|"Ngữ cảnh đã xác minh"| APP
    APP -->|"Danh tính workload"| SM
    APP -->|"Phân quyền tài nguyên"| DB
    APP -->|"Job giới hạn"| W
    W -->|"Credential đúng nhiệm vụ"| SM
    W -->|"Đọc/ghi đúng job"| DB
    APP -.->|"Sự kiện sử dụng"| AUD
    SM -.->|"Audit truy cập secret"| AUD
```

**Ranh giới 1 — Client và server.** Trình duyệt/mobile có thể sở hữu credential phiên **của chính người dùng** theo cơ chế phù hợp, nhưng không giữ được secret lâu dài dùng chung của backend. Bundle có thể bị trích xuất, kể cả khi minify hoặc obfuscate.

**Ranh giới 2 — Server và secret manager.** Backend chứng minh danh tính workload để yêu cầu đúng secret hoặc thực hiện thao tác KMS được phép. Không vì gọi được vault mà dịch vụ có quyền xem mọi secret.

**Ranh giới 3 — Backend và dữ liệu.** Một credential DB hợp lệ không được mặc nhiên cho đọc tất cả tenant. Dịch vụ dữ liệu vẫn phải áp dụng quyền theo tài nguyên hoặc ràng buộc dữ liệu đáng tin.

**Ranh giới 4 — Worker và control plane.** Worker xử lý tệp không đáng tin không nên có quyền đọc signing key, khóa quản trị, sửa IAM hoặc xóa log.

**Ranh giới 5 — Ứng dụng và audit.** Log cần ghi ai dùng secret, cho mục đích gì và kết quả ra sao, nhưng không ghi **giá trị** của secret.

Ranh giới chỉ có hiệu lực khi được thực thi tại service đích hoặc thành phần độc lập. Một biến `allowedTenantId` do chính worker bị chiếm quyền tự gán không ngăn nó sử dụng một credential DB toàn quyền.

## 4. Vòng đời secret: từ phát hành đến vô hiệu hóa

Một secret được lưu trong vault vẫn có thể lộ khi build, sử dụng, ghi log hoặc phục hồi từ backup. Do đó cần quản lý **toàn bộ vòng đời**.

```mermaid
flowchart LR
    A["Tạo secret<br/>nguồn đáng tin"]
    B["Lưu / version<br/>giới hạn quyền"]
    C["Cấp quyền sử dụng<br/>theo workload"]
    D["Sử dụng trong runtime<br/>tránh bản sao dư"]
    E["Rotation / Revocation<br/>có kiểm chứng"]
    F["Hủy theo chính sách<br/>và kiểm toán"]
    A --> B --> C --> D --> E --> F
    E -. "Phiên bản mới" .-> B
```

| Giai đoạn | Câu hỏi an toàn | Sai lầm thường gặp |
| --- | --- | --- |
| **Tạo** | Có dùng nguồn ngẫu nhiên mật mã hoặc quy trình phát hành phù hợp? | Dùng timestamp, tên người dùng hoặc giá trị dễ đoán |
| **Lưu** | Có được bảo vệ bằng quyền, phiên bản, backup và audit? | Hardcode, commit vào `.env`, lưu trong wiki công khai |
| **Cấp phát** | Ai được phép đọc raw secret hay chỉ dùng thao tác ký/giải mã? | Cho mọi service quyền `getAllSecrets` |
| **Sử dụng** | Secret có xuất hiện trong log, memory dump, subprocess hoặc URL không? | Dump toàn bộ environment khi gặp lỗi |
| **Rotation** | Có kế hoạch chuyển phiên bản cho consumer? | Đổi ở vault nhưng ứng dụng vẫn dùng giá trị cũ |
| **Thu hồi** | Credential cũ đã thực sự bị từ chối bởi provider/IdP/API chưa? | Chỉ xóa record khỏi secret manager |
| **Hủy bỏ** | Đã xét bản sao ở artifact, lịch sử repo, log và backup? | Tin rằng xóa một file sẽ xóa mọi bản sao |

### 4.1. Hạn chế phải phân phối bí mật

Một thiết kế tốt thường **giảm số hệ thống cần sở hữu raw secret**:

- Resource API xác minh chữ ký qua public key thay vì chứa private key phát hành.
- Workload gọi KMS thực hiện thao tác được phép thay vì mỗi container chứa khóa gốc.
- Worker dùng identity riêng để lấy credential ngắn hạn theo job thay vì password dùng chung không hết hạn.
- Backend đại diện cho browser gọi provider có API key; browser không nhận credential server.

Việc hạn chế raw key không tự động giới hạn quyền sử dụng. Nếu mọi workload đều được KMS cho ký token quản trị, nguy cơ vẫn lớn. Cần bảo vệ **năng lực** ký hoặc giải mã, không chỉ bảo vệ khả năng trích xuất khóa.

## 5. Những nơi không được xem là kho secret

### 5.1. Source code, Git và lịch sử

Đặt password, API key hoặc private key trong code, file cấu hình đã commit, fixture test thật hay IaC dưới dạng literal là rủi ro. Repo có thể được clone, fork, cache, backup và đưa vào hệ thống review; xóa một dòng ở commit mới **không xóa các bản sao trước đó**.

```ts
// Sai: không hardcode credential, kể cả trong repo riêng tư.
const providerKey = "THIS_IS_ONLY_A_PLACEHOLDER_NOT_A_REAL_KEY";
```

Nếu secret thật bị commit, hãy xem như một sự cố: xác định nơi phát tán, thu hồi credential tại provider, cấp mới, kiểm tra việc sử dụng bất thường và xử lý lịch sử/artifact theo quy trình. Secret scanning giúp phát hiện nhiều trường hợp nhưng không bảo đảm tìm được mọi bí mật.

### 5.2. Frontend và mobile

Không đặt server API key vào JavaScript bundle, mã mobile, file assets hoặc biến build được xuất công khai, ví dụ những giá trị có prefix `NEXT_PUBLIC_` trong framework sử dụng quy ước này. Người dùng có thể xem code và network.

Nếu một nhà cung cấp phân phối “public key” theo thiết kế client, đó phải là định danh/công cụ được nhà cung cấp cho phép công khai; cần quota, hạn chế quyền và các kiểm soát dịch vụ đích theo mô hình threat.

### 5.3. Build artifact và container image

Secret có thể nằm trong image layer, build cache, lịch sử lệnh, metadata hoặc file được copy vào image. Xóa file ở layer sau không chắc xóa dữ liệu khỏi layer trước.

Khi build cần quyền tải dependency/private registry, hãy dùng secret mount hoặc cơ chế credential cho build được nền tảng hỗ trợ, có scope và thời gian giới hạn. Không đưa credential production vào image để tiết kiệm một bước lấy secret lúc chạy.

### 5.4. CI/CD, logs và telemetry

Lệnh debug in toàn bộ environment, log request header, exception chứa cấu hình HTTP client, snapshot memory và tracing attributes đều có thể làm rò secret. Tính năng mask của CI là lớp giảm thiểu nhưng **không phải bảo đảm mọi secret được che hoàn toàn**.

Nên log bằng allowlist trường: loại sự kiện, timestamp, principal/resource ID an toàn, correlation ID và trạng thái. Tránh serialize toàn bộ request, response hoặc cấu hình runtime. Không ghi mật khẩu, token, private key hoặc signed URL còn hiệu lực vào log.

### 5.5. URL và query string

Không đưa session token, API key hoặc credential dài hạn vào URL; URL có thể được lưu trong browser history, referrer, proxy log hoặc analytics. Với signed URL vốn là bearer credential, phải giới hạn TTL, hành động, tài nguyên, đối tượng nhận nếu cơ chế hỗ trợ, và quản lý nơi có thể bị ghi lại.

TLS bảo vệ dữ liệu **trên đường truyền được cấu hình đúng**, nhưng không ngăn secret lộ tại ứng dụng nhận hoặc log proxy. Cần đánh giá cả nơi dữ liệu tồn tại **sau** khi kết nối kết thúc.

## 6. Secret Manager và KMS giải quyết những gì?

**Secret Manager** thường hỗ trợ lưu, phiên bản, phân quyền, audit và phân phối secret. **KMS/HSM** quản lý khóa và có thể cho phép thao tác ký/giải mã theo policy mà không xuất raw private key, tùy sản phẩm và API.

| Tài sản | Cách tiếp cận | Rủi ro cần đánh giá |
| --- | --- | --- |
| DB credential | Dynamic/short-lived credential nếu khả thi; nếu không, vault cùng rotation | Một tài khoản DB có thể đọc mọi tenant |
| Provider API key | Secret Manager và giới hạn scope/quota tại provider | Key bị dùng chung nhiều môi trường |
| Signing key | Dịch vụ ký hoặc KMS với policy theo hành động/danh tính | Worker có thể ký token admin nếu policy quá rộng |
| Khóa mã hóa dữ liệu | KMS/envelope encryption theo API được hỗ trợ | API có thể giải mã dữ liệu ngoài phạm vi |
| Public verification key | Nguồn phân phối khóa công khai đáng tin | Dùng khóa do client/token chỉ định tùy ý |
| Workload credential | Identity workload + quyền tối thiểu + TTL | Quyền gốc quá rộng dù credential sống ngắn |

**Không đủ:** chuyển `MASTER_KEY` từ file `.env` vào vault rồi cấp quyền đọc khóa đó cho mọi microservice. Hệ thống đã đổi nơi lưu nhưng vẫn có một điểm xâm phạm diện rộng.

### 6.1. Tách môi trường và mục đích

Không dùng cùng một credential cho production, staging và development. Không tái sử dụng một khóa cho nhiều mục đích không liên quan như ký token quản trị, mã hóa tài liệu và xác thực webhook.

Tùy threat model, secret có thể được phân tách theo service, môi trường, tenant hoặc nhóm tenant. Mô hình quá phân mảnh cũng tạo chi phí vận hành và khả năng cấu hình sai, nên cần ADR nêu rõ đánh đổi và cách kiểm chứng.

## 7. Ví dụ backend: sử dụng secret lúc chạy, không trả về frontend

Đoạn TypeScript sau là **mã giả về ranh giới quyền**, không phải mã production hoàn chỉnh. Danh tính người dùng phải được xác minh phía server và API phải kiểm tra quyền trên báo cáo trước khi gọi provider bằng credential backend.

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

interface SecretProvider {
  getSecret(name: string): Promise<string>;
}

async function exportReport(
  principal: VerifiedPrincipal,
  reportId: string,
  secrets: SecretProvider
): Promise<ReportExportResult> {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  const report = await reportRepository.findByIdAndTenant(
    reportId,
    principal.tenantId
  );
  if (!report || !(await reportPolicy.canExport(principal, report))) {
    throw new ForbiddenError();
  }

  let credential: string;
  try {
    // Workload identity chỉ có quyền đọc secret của report exporter.
    credential = await secrets.getSecret("prod/report-exporter/provider-key");
  } catch {
    // Không ghi nguyên error hoặc request config có thể chứa secret.
    recordSecurityDependencyFailure("report-export", "secret-unavailable");
    throw new ServiceUnavailableError();
  }

  // Provider client phải bảo vệ credential và không ghi vào URL/log.
  return trustedProviderClient.exportReport({
    credential,
    reportId: report.id,
    tenantId: principal.tenantId
  });
}
```

Ngoài ví dụ, triển khai thực tế cần: xác minh workload identity độc lập, scope API key phía provider, timeout/quota, xử lý rotation/cache và hạn chế quyền egress. Không thể bảo đảm xóa sạch một chuỗi trong bộ nhớ JavaScript ngay sau khi dùng; cần giảm thời gian và số bản sao có thể truy cập.

### 7.1. Hai phản ví dụ

```ts
// Sai: endpoint trả secret server cho bất cứ caller nào.
async function unsafeGetSecret() {
  return { key: await secrets.getSecret("prod/provider-key") };
}

// Sai: khi vault lỗi, lấy một khóa dùng chung hardcode.
async function unsafeFallback() {
  try {
    return await secrets.getSecret("prod/provider-key");
  } catch {
    return "PLACEHOLDER_HARDCODED_BACKUP_NOT_A_VALID_SECRET";
  }
}
```

Các giá trị trong ví dụ chỉ là placeholder, không phải credential thật. Một đường emergency access nếu thật sự cần phải được thiết kế riêng: chủ thể được xác minh, scope và thời hạn rõ, có audit, cảnh báo và thu hồi; không đặt khóa dự phòng trong source.

## 8. Kubernetes: đối tượng Secret không tự giải quyết bảo mật

Kubernetes `Secret` dùng để lưu dữ liệu cho workload, nhưng trường `data` của Secret thường được biểu diễn bằng **Base64**, không phải cơ chế mã hóa bảo mật. Cần quản lý quyền đọc/list/watch đối tượng Secret, quyền sửa workload có thể mount Secret, bảo vệ control plane, backup và cơ chế mã hóa lưu trữ phù hợp.

Một `Deployment` có thể tham chiếu Secret đã được tạo bằng quy trình quản lý riêng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-exporter
  namespace: reports
spec:
  replicas: 1
  selector:
    matchLabels:
      app: report-exporter
  template:
    metadata:
      labels:
        app: report-exporter
    spec:
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: example.invalid/report-exporter@sha256:<verified-digest>
          env:
            - name: PROVIDER_TOKEN
              valueFrom:
                secretKeyRef:
                  name: report-provider-credential
                  key: token
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
```

Đây là **manifest minh họa**, digest và các điều kiện vận hành cần được thay/hoàn thiện khi triển khai. Việc inject secret qua **biến môi trường** không có nghĩa bí mật an toàn tuyệt đối:

- Giá trị có thể lộ qua debug, crash dump hoặc truy cập vào môi trường tiến trình; tiến trình giữ bí mật vẫn có thể bị chiếm.
- Thay đổi Secret không tự động cập nhật giá trị env trong container đã chạy; cần cơ chế reload/restart phù hợp.
- Mount Secret thành file có thể giúp một số mô hình cập nhật nhưng vẫn cần hạn chế quyền file, đường mount và cách sử dụng.
- Danh tính có quyền tạo pod hoặc sửa Deployment đôi khi có khả năng đọc secret gián tiếp bằng workload; kiểm tra **effective privileges**, không chỉ RBAC `get secret`.
- Nếu có workload identity hoặc provider có thể cấp credential động, hãy cân nhắc loại bỏ việc phân phối raw secret khi không cần.

Không nên mặc định mọi ứng dụng đều cần mount token Kubernetes API. Nếu workload không gọi API này, tắt automount như ví dụ có thể giảm bề mặt; nếu thật sự cần, dùng service account và RBAC hẹp.

## 9. Rotation, revocation và xóa secret không đồng nghĩa nhau

| Hành động | Mục tiêu | Điểm cần xác minh |
| --- | --- | --- |
| **Rotation** | Chuyển sang khóa/credential mới | Consumer đã đổi; có thể dùng phiên bản mới |
| **Revocation** | Chấm dứt hiệu lực credential/phiên cũ | Provider, IdP hoặc service đích thật sự từ chối giá trị cũ |
| **Deletion** | Xóa bản sao khỏi nơi lưu | Không đồng nghĩa đã thu hồi tại service đích hoặc xóa khỏi log/history |

Ví dụ: xóa `PAYMENT_API_KEY` khỏi vault không ngăn kẻ tấn công tiếp tục dùng bản sao đã lấy nếu key vẫn còn được nhà cung cấp chấp nhận. Phải thu hồi hoặc vô hiệu nó **tại nhà cung cấp**, rồi cấp lại qua đường đáng tin.

### 9.1. Quy trình khi nghi secret bị lộ

1. Xác định bí mật nào, môi trường nào, quyền gì, các tài sản và tenant có thể bị ảnh hưởng.
2. Hạn chế phơi lộ và **vô hiệu hóa credential ở nơi thực thi quyền** khi khả thi.
3. Cấp mới qua hệ thống quản lý phù hợp, không gửi thủ công qua chat hoặc file công khai.
4. Chuyển consumer sang phiên bản mới có kiểm soát; với dịch vụ chỉ cho một key hoạt động, cần kịch bản chuyển đổi và phục hồi.
5. Điều tra những lần sử dụng key và hành động bất thường, đặc biệt quyền admin, giải mã và truy cập dữ liệu.
6. Loại bỏ bản sao trong source, artifact, log, pipeline; sửa quy trình tạo ra sự cố.
7. Thử dùng credential cũ để xác minh bị từ chối, và thử credential mới chỉ có scope cần thiết.

**Giới hạn quan trọng:** Không thể “thu hồi” dữ liệu đã bị đọc hoặc giải mã. Thay khóa cũng không hoàn tác hậu quả của việc lộ bản rõ. Khi private key mã hóa bị nghi lộ, cần đánh giá dữ liệu cũ, chiến lược re-encryption và khả năng khôi phục, không chỉ thực hiện rotation theo lịch.

## 10. Phòng vệ chiều sâu khi một thành phần bị chiếm quyền

Một worker xử lý PDF có thể bị chiếm qua thư viện đọc file. Nếu worker có quyền đọc mọi secret, dùng master key, sửa IAM và xóa audit log, nó trở thành **single point of complete compromise**.

Thiết kế cần giới hạn:

- **Danh tính:** worker dùng workload identity riêng, không có quyền quản trị.
- **Tài nguyên:** chỉ lấy secret cho job/dịch vụ, không được list/get toàn bộ vault.
- **Thời gian:** credential và grant có thời hạn; khả năng phát hành lại bị kiểm soát.
- **Mạng:** egress chỉ tới đích cần thiết; không mở đường tùy ý tới control plane.
- **Dữ liệu:** API/kho dữ liệu cưỡng chế quyền theo tenant/job; worker không tự quyết định phạm vi.
- **Audit:** thành phần bị chiếm không được tự xóa log của chính nó hoặc backup.
- **Phục hồi:** có thể thu hồi quyền, cô lập worker và cấp lại credential mà không làm hỏng cả nền tảng.

Một credential có TTL 5 phút nhưng quyền đọc tất cả tenant vẫn có thể gây thiệt hại lớn trong 5 phút. **Giới hạn thời gian không thay thế giới hạn hành động và tài nguyên.**

Không nên nhầm “bảo mật bằng nhiều lớp” với việc mọi lớp cùng dựa vào một secret chung. Nếu cùng một khóa có thể ký token quản trị, giải mã mọi dữ liệu và chứng thực webhook, lộ khóa đó có thể làm sụp đổ nhiều lớp đồng thời.

## 11. Xử lý lỗi: không fallback sang secret dễ lấy hơn

| Lỗi hoặc tình huống | Phản ứng an toàn | Phản ví dụ nguy hiểm |
| --- | --- | --- |
| Secret Manager timeout | Trả lỗi tạm thời, retry có giới hạn; chỉ dùng cache còn hợp lệ theo chính sách | Lấy khóa dự phòng trong code |
| Workload không được cấp quyền | Từ chối và điều tra IAM | Tự đổi sang admin credential dùng chung |
| Secret thiếu hoặc sai định dạng | Không khởi động hoặc tắt chức năng nhạy cảm có kiểm soát | Dùng chuỗi rỗng làm tín hiệu bỏ xác thực |
| KMS không giải mã được | Không phát bản rõ, ghi lỗi phù hợp | Đọc file chưa mã hóa từ thư mục tạm |
| Token/secret hết hạn | Từ chối, cấp mới theo chính sách | Kéo dài thời hạn vô điều kiện |
| Credential bị nghi lộ | Thu hồi ở provider, điều tra và cấp mới | Chỉ xóa khỏi HEAD của Git |
| Lỗi logging chứa thông tin nhạy cảm | Dùng allowlist/redaction, ghi sự kiện tối thiểu | Serialize toàn bộ error/request/env |
| Rotation chưa đồng bộ | Giữ quy trình chuyển đổi/rollback có kiểm soát | Tắt kiểm tra chữ ký để hệ thống tiếp tục chạy |

**Fail securely** không nhất thiết dừng toàn hệ thống. Các chức năng không phụ thuộc secret bị lỗi có thể tiếp tục. Nhưng khi không có đủ bằng chứng cho thao tác ký, giải mã hoặc xuất dữ liệu nhạy cảm, hệ thống không được tự mở quyền.

## 12. Secret flow review trước deployment

Trước mỗi thay đổi có liên quan secret, nhóm có thể dùng chín câu hỏi:

1. **Tài sản:** secret bảo vệ dữ liệu hoặc năng lực nào; mất nó gây tác động gì?
2. **Nguồn gốc:** secret do ai tạo, theo chuẩn/API nào và được lưu ở đâu?
3. **Chủ thể:** ai cần sử dụng; có thực sự cần raw value hay chỉ cần một thao tác ký/giải mã?
4. **Đường đi:** secret đi qua source, build, CI, image, runtime, log, cache, backup và client thế nào?
5. **Phạm vi:** credential cấp hành động, resource, tenant và môi trường nào?
6. **Thời hạn:** bao lâu phải hết hiệu lực; có cơ chế rotation và thu hồi trước hạn không?
7. **Phân quyền:** điểm thực thi cuối có độc lập với code và identity của consumer bị chiếm không?
8. **Lỗi:** mất secret manager/KMS hoặc sai cấu hình thì thao tác nhạy cảm có bị từ chối không?
9. **Bằng chứng:** có kiểm thử âm tính, kiểm tra runtime và audit để chứng minh các ranh giới không?

### 12.1. Bảng phân bổ secret của nền tảng tài liệu

| Secret | Được phép sử dụng | Không nên xuất hiện | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| Signing private key | Token issuer hoặc thao tác KMS được cấp quyền | Browser, preview worker, mọi verifier | Xác minh issuer/audience/expiry; quyền ký hẹp |
| Public verification key | Gateway và resource server | Không cần coi là bí mật | Nguồn phân phối khóa đáng tin |
| DB credential | Document API phù hợp | Frontend, image, log | Quyền DB và tenant scope |
| Provider API key | Backend tích hợp được phép | JS bundle, response client | Quota, scope và audit |
| Session identifier | Trình duyệt/phiên server theo mô hình | URL, telemetry, debug log | Cookie/session policy, TTL, CSRF khi cần |
| Grant đọc tài liệu theo job | Worker và kho tài liệu | Job khác, log, queue public | Scope theo object, TTL và revocation |
| Recovery credential | Đường khẩn cấp có thẩm quyền | Source, chat công khai, tài khoản dùng chung | Phê duyệt, thời hạn, giám sát |

## 13. Kiểm thử hành vi thay vì chỉ kiểm tra có vault

| Kịch bản | Cách kiểm thử trong môi trường được phép | Kết quả mong đợi |
| --- | --- | --- |
| Frontend artifact | Kiểm tra bundle/config được phân phối | Không chứa backend secret |
| CI/build | Secret scan và rà soát log/artifact | Không in/lưu credential thật |
| Worker ít quyền | Dùng identity worker thử đọc secret admin | Bị từ chối bởi secret manager |
| API chéo tenant | Token hợp lệ nhưng yêu cầu dữ liệu tenant khác | Resource API/DB từ chối |
| Sai quyền KMS | Dùng identity khác yêu cầu ký hoặc giải mã | Bị từ chối |
| Secret Manager lỗi | Mô phỏng timeout/unavailable | Không bật bypass hoặc dùng credential hardcode |
| Rotation | Cấp phiên bản mới, đổi consumer | Consumer hoạt động với version mới |
| Revocation | Thu hồi tại provider rồi dùng key cũ | Key cũ bị từ chối |
| Log khi lỗi | Gây lỗi login, export, giải mã và xem log | Không có raw token, password, private key |
| Kubernetes | Kiểm tra RBAC và khả năng sửa pod mount secret | Identity không có quyền không thể lấy secret gián tiếp |
| Khôi phục dữ liệu | Restore backup và quyền sử dụng khóa hợp lệ | Khôi phục không mở rộng quyền và không mất khóa |

Chỉ xác nhận secret tồn tại trong vault là **chưa đủ**. Nếu bất kỳ worker nào cũng có quyền `list` và `get` trên mọi secret, điểm kiểm soát không giới hạn được ảnh hưởng của một thành phần bị chiếm.

### 13.1. Kiểm thử giả định một worker bị chiếm

Giả định kẻ tấn công điều khiển mã chạy bên trong preview worker, với danh tính và quyền thực tế của worker. Hãy xác minh:

- Worker không đọc/list được signing key, database credential hoặc secret khác phạm vi.
- Không thể đổi IAM/RBAC, thay Deployment thành workload đặc quyền hoặc tắt audit.
- Không thể dùng grant của tenant A để đọc tài liệu tenant B.
- Không thể gia hạn credential tùy ý hoặc dùng credential đã bị thu hồi.
- Sự kiện trái quyền được ghi mà không làm lộ raw secret.

Những thử nghiệm này giúp đánh giá **blast radius** của một thành phần bị chiếm, thay vì chỉ tin vào tên policy hoặc sơ đồ đẹp.

## 14. Tình huống thực hành

Một hệ thống hóa đơn nhiều tenant có cấu hình:

```text
Frontend:
  API_KEY_PROVIDER được đóng gói trong JavaScript bundle.
  URL admin rất khó đoán và không kiểm tra vai trò.

Backend:
  MASTER_SECRET vừa ký token vừa giải mã mọi hóa đơn.
  API và worker đều nhận MASTER_SECRET qua environment.
  Khi vault lỗi, ứng dụng dùng khóa dự phòng hardcode.

CI/CD:
  Pipeline in toàn bộ environment khi deploy thất bại.
  File .env production được copy vào container image.

Runtime:
  Một role đọc được tất cả secret production.
  Secret bị lộ chỉ được xóa khỏi vault, chưa thu hồi tại provider.
```

**Nhiệm vụ:**

1. Phân loại ít nhất sáu vấn đề vi phạm open design, đặc quyền tối thiểu hoặc xử lý lỗi an toàn.
2. Xác định cái gì là secret, cái gì là chi tiết triển khai công khai hoặc dữ liệu nghiệp vụ cần bảo vệ.
3. Vẽ đường đi đúng của các secret từ nguồn phát hành đến server/worker cần sử dụng, không đi qua frontend hoặc log.
4. Thiết kế tách quyền ký token, giải mã hóa đơn và gọi provider; nêu điểm kiểm soát độc lập.
5. Đề xuất ba kiểm thử âm tính chứng minh frontend, worker và CI không được phép lấy secret trái nhiệm vụ.
6. Mô tả kế hoạch xử lý nếu `MASTER_SECRET` bị nghi lộ: đánh giá dữ liệu, thu hồi, cấp mới, kiểm tra và quản lý các bản sao.

### Gợi ý giải

Backend API key không được nhúng vào frontend, bất kể bundle có được obfuscate. URL quản trị phải xác thực và phân quyền. Không chia sẻ một `MASTER_SECRET` cho nhiều mục đích không liên quan và mọi workload. Thay cơ chế fallback hardcode bằng lỗi có kiểm soát. CI tránh ghi môi trường; image không chứa giá trị bí mật. Mọi workload dùng identity riêng để đọc **đúng secret** và thực thi quyền dữ liệu riêng.

Khi nghi khóa gốc lộ, phải xem xét những năng lực khóa từng cấp: giả mạo token, giải mã dữ liệu, khả năng truy cập backup và các hoạt động bất thường đã diễn ra. Việc rotation không tự đảo ngược hậu quả dữ liệu đã bị đọc trái phép.

## 15. Mẫu Architecture Decision Record

```text
ADR-041: Phân bổ secret theo workload, không dựa vào bí mật của cơ chế

Bối cảnh:
- Hệ thống có frontend công khai, Document API, preview worker,
  dịch vụ phát hành token và nhà cung cấp bên ngoài.
- Một credential bị lộ có thể ảnh hưởng nhiều tenant và môi trường.

Quyết định:
- Không dùng URL/thuật toán bí mật thay thế xác thực và phân quyền.
- Không đưa backend secret vào frontend, source, image, CI log hoặc URL.
- Workload identity chỉ được đọc/sử dụng secret cần cho nhiệm vụ.
- Tách quyền ký token, giải mã dữ liệu và gọi external provider.
- Mỗi secret có owner, scope, phiên bản, rotation và revocation rõ.
- Hạn chế quyền đọc/list secret, quyền gắn identity và sửa policy.
- Lỗi Secret Manager/KMS không được tự động mở quyền hay trả dữ liệu.
- Audit hành động sử dụng nhưng không ghi giá trị secret.

Lựa chọn không dùng:
- Một MASTER_SECRET được chia cho mọi container và giữ kín cách dùng.

Lý do:
- Một lần lộ khóa hoặc worker có thể tạo đường xâm phạm diện rộng.
- Che giấu cơ chế không phải kiểm soát độc lập.

Đánh đổi:
- Quản lý nhiều identity/policy, rotation và quyền KMS hơn.
- Dependency về secret provider cần kiểm thử lỗi và phục hồi.

Kiểm chứng:
- Frontend/image/CI log không chứa server secret.
- Worker không đọc được signing key hoặc secret ngoài nhiệm vụ.
- API không đọc được dữ liệu tenant khác chỉ nhờ credential hợp lệ.
- Key cũ bị từ chối tại provider sau revocation.
- Khi vault/KMS lỗi, thao tác nhạy cảm fail-secure.

Rủi ro còn lại:
- Worker bị chiếm khi đang nắm grant hợp lệ vẫn có thể lạm dụng
  phạm vi quyền hiện có; cần giới hạn scope, TTL, network và giám sát.
- Admin của secret manager/KMS vẫn là ranh giới đặc quyền cao,
  cần phân tách trách nhiệm và bảo vệ riêng.
```

## 16. Checklist trước triển khai

- [ ] Thiết kế không dựa chủ yếu vào việc giấu thuật toán, URL hoặc tên endpoint.
- [ ] Đã phân loại secret, public identifier và dữ liệu/thông tin vận hành nhạy cảm.
- [ ] Mỗi secret có owner, lý do, tài sản được bảo vệ và chủ thể sử dụng.
- [ ] Có sơ đồ luồng secret qua build, CI, runtime, cache, log và backup.
- [ ] Không có backend secret trong frontend/mobile, repository hay image.
- [ ] Không ghi password, token, private key hoặc signed URL nhạy cảm vào log/telemetry.
- [ ] Secret được tạo bằng cơ chế phù hợp, không chỉ ghép timestamp và identifier.
- [ ] Secret Manager/KMS có quyền theo workload, môi trường, hành động và mục đích.
- [ ] Không một worker không đáng tin nào được tự liệt kê/đọc toàn bộ secret.
- [ ] Ưu tiên cho phép thao tác ký/giải mã được kiểm soát thay vì xuất raw key khi khả thi.
- [ ] Phân tách signing key, khóa mã hóa, provider credential và quyền quản trị.
- [ ] Credential có scope/TTL phù hợp; có rotation và thu hồi tại nơi thực thi quyền.
- [ ] Các thay đổi IAM, secret mount, workload identity được kiểm tra ở deploy và runtime.
- [ ] Lỗi khi đọc/kiểm tra secret không dẫn tới bypass xác thực hoặc fallback không an toàn.
- [ ] Có kiểm thử âm tính cho client, worker, pipeline và tenant khác.
- [ ] Đã thử tình huống lộ key, thu hồi và xác minh credential cũ không còn hiệu lực.
- [ ] Có phương án phục hồi dữ liệu mã hóa và backup mà không mở rộng quyền bất hợp lý.
- [ ] Đã ghi quyết định, đánh đổi, phụ thuộc chung và rủi ro còn lại trong ADR.

## 17. Câu hỏi tự đánh giá

1. Open design có bắt buộc công khai mã nguồn sản xuất hoặc toàn bộ sơ đồ mạng cho Internet không? Vì sao?
2. Một URL admin khó đoán có thể thay thế AuthN và AuthZ không?
3. Public key và OAuth client ID khác private key hoặc access token ở điểm nào?
4. Vì sao cất secret trong vault vẫn có thể dẫn đến xâm phạm diện rộng?
5. Vì sao backend API key không nên có mặt trong frontend, kể cả khi build đã minify?
6. Khi xóa secret khỏi HEAD Git, vì sao phải xét lịch sử và thu hồi tại provider?
7. Base64 trong Kubernetes Secret có phải mã hóa bảo mật không?
8. Một API dùng KMS có tự động không thể giải mã dữ liệu tenant khác không?
9. Vì sao giảm số nơi có raw private key có thể tốt hơn cố giấu nó trong mọi container?
10. Khi Secret Manager lỗi, hệ thống nên phản ứng ra sao với thao tác cần dùng khóa?
11. Rotation, revocation và deletion khác nhau như thế nào?
12. Cách nào chứng minh worker bị chiếm không thể đọc secret quản trị?

**Ghi nhớ:** **Open design không yêu cầu công khai secret; nó yêu cầu hệ thống không dựa vào sự bí mật của cơ chế để an toàn.** Bảo vệ secret đúng chỗ nghĩa là giảm số bản sao và quyền sở hữu raw secret, đặt quyền tại ranh giới thực thi, giới hạn theo chủ thể–hành động–tài nguyên–thời gian và quản lý vòng đời. Kết hợp mặc định từ chối, phòng vệ chiều sâu, xử lý lỗi an toàn và kiểm thử âm tính để việc biết thiết kế hoặc chiếm một workload không tự động trở thành quyền kiểm soát toàn nền tảng.
