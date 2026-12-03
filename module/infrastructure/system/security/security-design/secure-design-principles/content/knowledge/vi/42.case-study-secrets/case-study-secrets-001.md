# Thiết kế secret boundary

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **secret boundary** là ranh giới về **ai được biết, giữ, sử dụng, chuyển tiếp, sao chép hoặc thay đổi** một bí mật, trên cả thiết kế lẫn hệ thống đang chạy.
- Phân biệt secret, credential, cryptographic key, workload identity, token được ủy quyền và dữ liệu nghiệp vụ nhạy cảm; nhận ra các quyền khác nhau dù đều cần bảo vệ.
- Vẽ các **trust boundary** cho luồng từ nhà phát hành identity đến secret manager, service, worker, CI/CD, bên thứ ba và hệ thống quan sát.
- Thiết kế secret access theo **least privilege, secure defaults, defense in depth và fail securely**, không sử dụng credential dùng chung toàn hệ thống chỉ để tiện triển khai.
- So sánh cách cung cấp secret qua biến môi trường, file được mount, agent/sidecar và SDK, nhận diện rủi ro tồn lưu, sao chép, log và quyền truy cập quá rộng.
- Giải quyết bootstrap identity, rotation, revocation, credential ngắn hạn, xử lý sự cố và continuity mà không làm lộ secret hoặc mở quyền ngầm.
- Thiết kế kiểm thử dương tính, âm tính và fault injection chứng minh workload không thể đọc secret ngoài scope, secret không đi qua kênh sai và hành động nhạy cảm không chạy khi thiếu thẩm quyền.
- Ghi lại quyết định kiến trúc, rủi ro còn lại, bằng chứng triển khai và kế hoạch migration an toàn cho một hệ thống SaaS đa tenant.

**Bối cảnh module:** Bài thuộc chương *Case study secrets* của mô-đun *Secure Design Principles*. Mô-đun yêu cầu vận dụng nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai. Thiết kế secret boundary chính là cách áp dụng những nguyên tắc đó vào **vật mang quyền lực**: khóa, token, mật khẩu và khả năng yêu cầu một hệ thống khác làm việc thay mình.

## 1. Secret boundary là gì?

### 1.1. Secret không chỉ là một chuỗi cần che giấu

Trong một hệ thống phần mềm, **secret** là thông tin mà người không có thẩm quyền không được biết và thường có thể dùng để thực hiện hoặc chứng minh một quyền. Ví dụ:

- API key gọi nhà cung cấp thanh toán hoặc email.
- Mật khẩu database và credential đăng nhập hệ thống quản trị.
- Private key ký token hoặc chứng chỉ TLS của workload.
- Refresh token, access token, signing key của webhook.
- Khóa mã hóa dữ liệu, key-encryption key hoặc vật liệu khóa có thể truy xuất.
- Mã khôi phục, bootstrap credential hoặc secret dùng khi cấu hình hệ thống.

Không phải dữ liệu nhạy cảm nào cũng là secret dùng để xác thực: địa chỉ email và hóa đơn cần bảo vệ quyền riêng tư nhưng không nên được dùng làm credential. Ngược lại, một **public key** được thiết kế để công khai không phải secret, dù vẫn cần kiểm soát tính toàn vẹn và nguồn tin cậy.

**Credential** là bằng chứng cho phép một chủ thể chứng minh danh tính hoặc quyền. Nó có thể là secret dạng bearer token, cặp khóa bất đối xứng hoặc cơ chế không yêu cầu ứng dụng đọc vật liệu khóa. **Workload identity** là danh tính của thành phần đang chạy; secret có thể là phương tiện để chứng minh identity đó, nhưng hai khái niệm không đồng nhất.

### 1.2. Ranh giới được mô tả bằng quyền, không chỉ đường mạng

Một secret boundary phải trả lời được:

1. **Ai sở hữu?** Nhóm hoặc hệ thống nào có thẩm quyền tạo, phê duyệt và thu hồi?
2. **Ai có thể cấp?** Identity provider, secret manager, KMS hoặc dịch vụ ký được tin cậy nào?
3. **Ai có thể đọc/xuất?** Service, operator, job và runtime nào thực sự nhận được secret?
4. **Ai được sử dụng?** Caller nào được phép ký, giải mã, xác thực hoặc gọi API bằng credential?
5. **Ở đâu?** Dev, staging, production, khu vực triển khai, tenant, process/container, host nào?
6. **Trong bao lâu?** Thời điểm cấp, TTL, thời điểm hết hạn và cách thu hồi?
7. **Qua kênh nào?** TLS, secret mount, SDK, process memory, queue, CI/CD, log hoặc backup?
8. **Khi thất bại thì sao?** Hệ thống từ chối, chờ, dùng bản cũ có hạn hay mở credential quyền rộng?

Một sơ đồ chỉ vẽ “service → secret vault” nhưng không nêu **service account nào, hành động nào trên secret nào** chưa thể hiện đầy đủ boundary.

### 1.3. Hai kiểu ranh giới đặc biệt cần phân biệt

- **Confidentiality boundary:** ai có thể nhìn thấy vật liệu secret thô? Ví dụ service sử dụng một khóa ký trong HSM mà không thể xuất khóa.
- **Authority boundary:** ai có thể yêu cầu thực hiện hành động nhờ secret, dù không thấy khóa thô? Ví dụ service gọi KMS `Sign` hoặc `Decrypt`.

Kể cả khi khóa là **non-exportable**, workload có quyền gọi `Decrypt` cho mọi bản mã vẫn có phạm vi ảnh hưởng lớn. Không được đánh đồng “không đọc được private key” với “không có quyền lạm dụng private key”.

## 2. Case study: SaaS thanh toán và thông báo

Một nền tảng bán hàng cho nhiều tenant gồm:

- **API Gateway:** nhận yêu cầu công khai, xác thực client và chuyển request tới service nghiệp vụ.
- **Order Service:** tạo, đọc đơn và điều phối các bước thanh toán.
- **Payment Adapter:** gọi nhà cung cấp thanh toán bằng một credential giới hạn.
- **Notification Worker:** lấy job gửi hóa đơn và dùng credential của nhà cung cấp email.
- **Webhook Receiver:** xác thực thông báo từ payment provider với secret hoặc public key theo giao thức của đối tác.
- **Secrets Manager / KMS:** lưu hoặc thực hiện các thao tác mật mã được kiểm soát.
- **CI/CD và operator:** xây dựng, triển khai, cấu hình và hỗ trợ sự cố; không mặc định cần đọc credential runtime.

Bản thiết kế legacy dùng một secret environment chung cho nhiều service:

```text
PAYMENT_API_KEY=<secret>
EMAIL_PROVIDER_KEY=<secret>
DB_ADMIN_PASSWORD=<secret>
WEBHOOK_SIGNING_SECRET=<secret>
JWT_SIGNING_PRIVATE_KEY=<secret>
```

Cùng bộ biến trên được đưa vào container của Order API, Payment Adapter, Notification Worker và một số job thử nghiệm. Một job debug có thể in toàn bộ environment khi lỗi. Công cụ triển khai dùng chung quyền quản trị cloud để đọc mọi secret production.

**Vấn đề:** ngay cả một service không cần gửi email cũng có thể lấy khóa gửi email; một lỗ hổng trong Order API có thể dẫn tới credential thanh toán và database admin; một người chỉnh pipeline test có thể tiếp cận secret production.

### 2.1. Sơ đồ trước refactor

```mermaid
flowchart LR
    U["Người dùng / Client"] --> G["Public Gateway"]
    G --> O["Order API"]
    O --> P["Payment Adapter"]
    O --> Q[("Notification Queue")]
    Q --> N["Notification Worker"]
    P --> V["Payment Provider"]
    N --> E["Email Provider"]
    D[("Shared ENV + Admin credential")] --> O
    D --> P
    D --> N
    C["CI/CD runner chung"] --> D
    O --> L[("Debug logs / error tracker")]
    P --> L
    N --> L
```

Một lỗi ở một thành phần có thể lan sang nhiều hệ thống vì secret được **chia sẻ ngoài nhu cầu nghiệp vụ**. Network segmentation hoặc TLS nội bộ không sửa được vấn đề nếu secret đã nằm trong memory/environment của những service không cần nó.

### 2.2. Mục tiêu kiến trúc đích

- Order Service **không nhìn thấy** payment provider secret, email secret hoặc signing key webhook.
- Payment Adapter có identity riêng, chỉ được dùng credential thanh toán đúng môi trường và hành động cần thiết.
- Notification Worker chỉ nhận quyền gửi thông báo đã duyệt, không có quyền tạo giao dịch thanh toán.
- Webhook Receiver chỉ có quyền xác minh sự kiện, không tự động có quyền quản trị payment provider.
- CI/CD triển khai định danh, policy và tham chiếu secret theo quy trình có thẩm quyền, **không cần in hoặc giải mã secret runtime**.
- Không có đường sao chép credential qua queue, log, tracing, crash report, artifact và support ticket.
- Khi secret bị lộ, có thể xoay vòng hoặc thu hồi **riêng phạm vi bị ảnh hưởng** thay vì đổi mọi secret của nền tảng.

## 3. Inventory: xác định secret, chủ sở hữu và tác động

### 3.1. Vì sao inventory là bước đầu tiên?

“Dùng secret manager” không giải quyết được hệ thống nếu không biết:

- Những secret nào tồn tại và ai tạo chúng?
- Service nào **thực sự sử dụng**, service nào chỉ đang được cấp do thuận tiện?
- Secret nằm trong source, build history, deployment config, process env, log, backup và hệ thống bên thứ ba nào?
- Một credential cấp những hành động nào trên tài nguyên nào?
- Nếu credential bị lấy đi, attacker có thể làm gì trước khi thu hồi?

**Secret inventory không được chứa giá trị secret thật.** Chỉ lưu alias/tham chiếu, phân loại, owner và metadata an toàn.

### 3.2. Bảng inventory minh họa

| Secret / capability | Owner | Workload cần sử dụng | Quyền hiệu lực cần giới hạn | Không nên cấp cho |
| --- | --- | --- | --- | --- |
| `payment-provider/charge` | Payments Team | `payment-adapter` | Tạo giao dịch trong account và giới hạn được duyệt | Order API, Email Worker, CI runner |
| `payment-provider/refund` | Payments + Finance | Refund workflow riêng | Hoàn tiền trong điều kiện phê duyệt | Worker tạo thanh toán thường |
| `email-provider/send` | Communications | `notification-worker` | Gửi template/domain được duyệt | Payment Adapter |
| `database/order-readwrite` | Data Platform | `order-api` | Read/write bảng và tenant theo nhiệm vụ | CI build, public gateway |
| `webhook-verification` | Integrations | `webhook-receiver` | Xác minh chữ ký/event của provider | Frontend, Notification Worker |
| `token-signing-key` | Identity Team | Signing service/KMS operation | Ký đúng loại token theo policy | Mọi service xác minh token |
| `production/deployment-control` | Platform | Pipeline deploy đã phê duyệt | Triển khai artifact theo môi trường | Job build không được phép |
| `recovery-key` | Security/DR owners | Recovery procedure được kiểm soát | Chỉ phục hồi theo quy trình | Runtime ứng dụng |

Với mỗi mục cần thêm: phân loại rủi ro, trạng thái rotation, TTL, môi trường, phụ thuộc, nơi lưu, nguồn phát, điều kiện thu hồi, phương án fallback, audit và owner ra quyết định.

### 3.3. Phân loại theo mức ảnh hưởng, không chỉ độ dài chuỗi

Một token 16 ký tự được scope chỉ để gửi 10 email thử nghiệm có mức rủi ro khác với private key cho phép ký JWT của mọi user. Một database password dài nhưng cấp quyền administrator trên toàn production vẫn tạo **blast radius** lớn.

Có thể dùng phân nhóm:

- **Cực kỳ nhạy cảm:** root CA key, KMS master/admin authority, identity signing key toàn nền tảng.
- **Nhạy cảm:** payment credential production, database write credential, access token phạm vi dữ liệu riêng.
- **Giới hạn:** credential thử nghiệm với scope/hạn rất hẹp, không truy cập dữ liệu thật.

Mọi nhóm vẫn phải được quản trị; cách chia chỉ giúp đặt yêu cầu kỹ thuật, phê duyệt, giám sát và thời hạn tương xứng.

## 4. Security invariants của secret boundary

Trước khi chọn sản phẩm hay SDK, viết những điều phải luôn đúng:

| ID | Bất biến bảo mật | Bằng chứng cần có |
| --- | --- | --- |
| **INV-SEC-01** | Chỉ identity đã xác minh và được cấp phép đúng action/resource mới lấy hoặc sử dụng secret | Thử bằng credential workload hợp lệ/sai |
| **INV-SEC-02** | Secret của môi trường production không cấp cho dev/staging hay build job không được phép | Test phân tách môi trường, IAM effective permissions |
| **INV-SEC-03** | Order API không thể đọc payment/email secret không cần cho nhiệm vụ | Negative test secret read và container mount |
| **INV-SEC-04** | Một tenant/partner không dùng được secret hoặc capability dành riêng cho tenant/partner khác | Cross-tenant/partner tests |
| **INV-SEC-05** | Secret thô không xuất hiện trong image, source, log, trace, queue, error report hoặc response ngoài phạm vi | Canary/redaction tests và artifact inspection |
| **INV-SEC-06** | Thiếu quyền, hết hạn, lỗi cấp phát hoặc secret manager không sẵn sàng **không** tự dẫn đến admin fallback | Fault injection và side-effect tests |
| **INV-SEC-07** | Thu hồi/rotation secret giới hạn thời gian một credential cũ còn được chấp nhận theo chính sách | Rotation/revocation rehearsal |
| **INV-SEC-08** | Secret được bảo vệ lúc lưu, chuyển và sử dụng theo boundary; không dựa vào một lớp duy nhất | Storage ACL, TLS/mTLS, runtime isolation |
| **INV-SEC-09** | Thao tác truy cập secret hoặc quyền ký/giải mã quan trọng có audit không chứa giá trị secret | Audit decision/outcome tests |
| **INV-SEC-10** | Mixed-version rollout và rollback không tái cấp quyền rộng đã loại bỏ | Contract/compatibility tests |

Các invariant chỉ có giá trị khi xác định **phạm vi**. Ví dụ INV-SEC-05 cần bao phủ log của ứng dụng, proxy, agent, provider SDK và error monitoring, không chỉ một hàm logging trong Payment Adapter.

## 5. Vẽ trust boundary và data flow trước khi chọn vault

### 5.1. Kiến trúc đích minh họa

```mermaid
flowchart TD
    U["Client bên ngoài"] --> G["Gateway"]
    G --> O["Order Service: không có payment key"]
    O --> P["Payment Adapter: identity riêng"]
    O --> Q[("Queue: job reference")]
    Q --> N["Notification Worker: identity riêng"]
    W["Webhook Receiver"] --> O
    V["Payment Provider"] --> W
    P --> V
    N --> E["Email Provider"]
    P --> S["Secrets Manager / Credential Broker"]
    N --> S
    W --> S
    S --> K["KMS / non-exportable key operations"]
    C["CI/CD: deploy permission hạn chế"] --> O
    C --> P
    C --> N
    S --> A[("Audit bảo vệ")]
    P --> A
    N --> A
```

Sơ đồ không ngụ ý rằng mọi secret đều phải đi qua KMS dưới dạng thô hoặc mọi provider đều hỗ trợ dynamic credential. Nó thể hiện **quyền lấy hoặc sử dụng** secret được quyết định tại boundary riêng, dựa trên workload identity và policy.

### 5.2. Các boundary cần phân biệt

1. **Internet → Gateway:** client không bao giờ được nhận payment key, database credential hoặc khóa ký nội bộ.
2. **Order → Payment Adapter:** Order gửi yêu cầu nghiệp vụ được ủy quyền, **không chuyển provider credential**.
3. **Workload → Secret Manager:** workload chứng minh identity; secret manager quyết định action và secret path/scope.
4. **Secret Manager → KMS/HSM:** dịch vụ khóa có policy tách quyền use, manage, rotate và export khi phù hợp.
5. **Payment Adapter → Provider:** credential chỉ đến provider được phê duyệt, qua kênh phù hợp, không đi vào URL/query/log.
6. **API → Queue → Worker:** message không mang secret thô và cũng không tự chứng minh quyền thực thi.
7. **CI/CD → Runtime:** quyền build/deploy không tự đồng nghĩa được đọc mọi credential production.
8. **Runtime → Observability:** audit/metrics nhận metadata cần thiết, không nhận raw secret.
9. **Production → Dev/Test:** dữ liệu và credential production không đi qua đường debug hoặc test không được phê duyệt.

### 5.3. Ranh giới tin cậy thực tế khác sơ đồ tổ chức

“Team Payments sở hữu Payment Service” không có nghĩa mọi tiến trình trong namespace payments được phép đọc payment key. Một service account có thể bị tái sử dụng, một pod có thể mount nhiều volume, và một operator có thể có quyền exec vào workload.

Vì vậy cần đánh giá ở mức **identity, process/container, node, secret-store ACL, network policy và quyền thao tác thực tế**, không chỉ tên đội hoặc tên namespace.

## 6. Threat model: secret có thể vượt boundary bằng cách nào?

### 6.1. Tình huống tấn công và lỗi vận hành

| Threat scenario | Đường secret đi sai | Kiểm soát cần thiết |
| --- | --- | --- |
| Order API bị khai thác | Đọc secret env vốn được mount chung | Không cấp/mount secret không cần; identity hẹp |
| CI job không tin cậy | In secret trong build log hoặc upload artifact | Không đưa production secret vào build; tách quyền runner |
| SSRF từ service xử lý URL | Gọi metadata/credential endpoint và lấy token có quyền rộng | Egress control, giảm credential scope, chống SSRF |
| Quyền vault wildcard | Workload đọc mọi path production | ACL cụ thể theo identity, action, môi trường |
| Debug/exception logging | Raw token xuất hiện trong stack/error tracker | Redaction tại nguồn và sink, canary tests |
| Secret đưa vào queue | Producer/consumer/DLQ/monitoring đọc được token | Queue chỉ mang job reference, không chứa credential |
| Dùng chung key nhiều tenant | Một tenant bị ảnh hưởng làm lộ secret tenant khác | Partition secret/grant theo tenant hoặc capability |
| Cert/secret không rotate | Credential bị lộ vẫn có hiệu lực dài | TTL, rotation, revocation và alert |
| Fallback admin | Vault lỗi → dùng hardcoded root password | Fail securely, không tăng quyền khi dependency lỗi |
| Mount host/sidecar sai | Process khác trên node/container đọc được key | Runtime isolation, permission, mount scope |
| Backup/debug snapshot | Secret còn trong file, memory dump hoặc bản sao | Backup ACL, encryption, retention, access reviews |
| Key issuer/CI control plane bị chiếm | Attacker tự cấp credential hợp lệ | Separation of duties, attestation, auditing, giới hạn issuance |

**Boundary càng rộng, blast radius càng lớn.** Một secret dùng chung có thể biến sự cố ở worker ít quan trọng thành sự cố toàn bộ nền tảng. Cần đặc biệt xem xét **chủ thể hợp lệ nhưng bị chiếm quyền** chứ không chỉ caller hoàn toàn vô danh.

### 6.2. Phân biệt truy cập secret và lạm dụng chức năng

Giả sử attacker không đọc được raw payment credential nhưng kiểm soát Order Service. Nếu Payment Adapter chấp nhận mọi yêu cầu `refund` do Order gửi mà không kiểm quyền nghiệp vụ, attacker vẫn có thể lạm dụng Payment Adapter như **confused deputy**.

Vì vậy cần hai lớp:

- **Secret boundary:** Order không sở hữu payment credential; chỉ Payment Adapter được dùng capability.
- **Business authorization boundary:** Payment Adapter chỉ gọi provider khi actor, action, order, tenant, số tiền và phê duyệt phù hợp.

Không có lớp thứ hai, “giữ key trong vault” chỉ che giấu vật liệu key, không giới hạn hành động mà attacker có thể gián tiếp kích hoạt.

## 7. Giải bài toán bootstrap: secret zero

### 7.1. Workload lấy quyền đọc secret đầu tiên bằng cách nào?

Nếu một ứng dụng phải gửi mật khẩu cố định để đăng nhập secret manager, mật khẩu đó lại phải được lưu ở đâu đó. Đây là **bài toán bootstrap** hoặc *secret zero*.

Một hướng thiết kế thường tốt là dùng **workload identity được nền tảng cấp**:

1. Scheduler/runtime xác nhận workload theo cơ chế attestation/identity được chọn.
2. Workload nhận bằng chứng danh tính ngắn hạn từ hệ thống đáng tin.
3. Secret manager xác minh issuer, audience, thời hạn, identity và điều kiện policy.
4. Manager chỉ cấp secret cụ thể hoặc quyền thực hiện thao tác trong scope đã duyệt.
5. Hệ thống có cơ chế renew/revoke và audit.

```mermaid
sequenceDiagram
    participant R as Runtime / Identity Plane
    participant W as Payment Adapter
    participant S as Secrets Manager
    participant P as Payment Provider
    R->>W: Workload identity proof ngắn hạn
    W->>S: Yêu cầu capability với proof
    S->>S: Verify issuer, audience, workload, policy
    alt Allow đúng secret và phạm vi
        S-->>W: Secret/credential có giới hạn hoặc quyền gọi
        W->>P: Request đã kiểm nghiệp vụ
    else Deny / Unverified
        S-->>W: Không cấp credential
        W->>W: Không thực hiện payment nhạy cảm
    end
```

Không có một cơ chế bootstrap bắt buộc chung. Mỗi nền tảng có thể dùng workload federation, service account identity, mTLS workload certificate, signed identity token hoặc phương án tương đương. Điều quan trọng là **không nhúng root credential tĩnh vào image để giải quyết bootstrap**.

### 7.2. Những điều phải xác minh ở identity proof

- **Issuer:** có đúng nguồn đáng tin không?
- **Audience:** proof có được phát cho secret manager/đích thích hợp không?
- **Subject/workload:** có đúng service account, namespace, môi trường và workload không?
- **Validity:** token/certificate còn hiệu lực và theo đúng clock policy không?
- **Binding/attestation:** caller có thể dùng proof từ workload khác không?
- **Authorization:** identity này được đọc secret nào, action nào, và có giới hạn cấp tiếp không?
- **Revocation:** mất quyền hoặc mất kiểm soát workload thì credential tồn tại đến khi nào?

Một token có chữ ký hợp lệ nhưng dành cho **audience khác** không được tự động chấp nhận. Một identity đã xác thực nhưng không được cấp path secret cụ thể cũng phải bị từ chối.

## 8. Least privilege trong Secrets Manager và KMS

### 8.1. Không cấp quyền wildcard khi chỉ cần một secret

Ví dụ policy **pseudocode độc lập nhà cung cấp**:

```yaml
workload: payment-adapter
environment: production
verified_identity: prod/payments/payment-adapter

secret_manager:
  allowed:
    - action: secret.read_current
      resource: production/payment-provider/charge
  denied:
    - action: secret.list_all
      resource: production/*
    - action: secret.manage_policy
      resource: "*"
    - action: secret.read_current
      resource: production/email-provider/send

kms:
  allowed:
    - action: key.decrypt
      resource: production/payments/provider-credential-envelope
  denied:
    - action: key.admin
      resource: "*"

network:
  egress:
    - destination: secrets-manager
    - destination: approved-payment-provider
    - destination: audit-collector

default: deny
```

Đây là cách mô tả mục tiêu. Policy thật phụ thuộc semantics IAM/secret manager/KMS; phải kiểm **effective permissions**, kể cả role binding, trust policy, policy chồng lấn, alias và điều kiện tài nguyên.

### 8.2. Phân biệt quyền quản trị và quyền sử dụng

| Capability | Người/cấu phần có thể cần | Người/cấu phần thường không cần |
| --- | --- | --- |
| Tạo secret hoặc key | Provisioning workflow được phê duyệt | API runtime |
| Thay policy secret | Security/platform owners theo quy trình | Notification Worker |
| Đọc credential thanh toán | Payment Adapter đúng scope | Order API, CI build |
| Gọi KMS `Sign` | Token signing service | Token verifier, analytics |
| Gọi KMS `Decrypt` | Service có mục đích giải mã được duyệt | Mọi service chỉ vì dùng cùng KMS |
| Rotate/revoke | Automation đặc quyền đã kiểm soát | Request của user không có quyền |
| Xem metadata/audit | Nhân sự vận hành/kiểm toán được phân quyền | Caller công khai |
| Export private key | Thường không cần nếu dùng non-exportable key | Tất cả application runtime không có lý do |

Một hệ thống có thể giữ key trong KMS/HSM để service chỉ gọi thao tác mật mã mà không nhận key thô. Tuy nhiên, quyền `Sign` hoặc `Decrypt` vẫn cần hạn chế input, mục đích, rate, context và subject vì đó là **quyền sử dụng**, không chỉ quyền xem.

### 8.3. Quyền trong secret store không thay thế authorization ở service

Payment Adapter có thể được cấp quyền sử dụng provider credential; nó **không nên** cho phép mọi caller nội bộ tạo giao dịch. Trước khi dùng capability:

- Xác minh workload caller hoặc delegated request.
- Kiểm action nghiệp vụ: charge, refund, capture hay void.
- Xác minh tenant, resource, hạn mức và trạng thái giao dịch.
- Giới hạn provider credential theo khả năng provider cho phép.
- Ghi audit actor và workload, không in credential hoặc thông tin thẻ.

## 9. Cấp secret vào runtime: chọn cơ chế phù hợp

### 9.1. Biến môi trường

**Ưu điểm:** dễ tích hợp với ứng dụng hiện có; nhiều SDK hỗ trợ.

**Rủi ro:**

- Có thể bị kế thừa bởi child process, lộ trong debug, snapshot hoặc crash report tùy hệ điều hành/công cụ.
- Khi secret thay đổi, ứng dụng có thể cần reload hoặc restart; không tự động dùng giá trị mới.
- Nếu cả pod/container được inject bộ secret chung, dependency hoặc tiến trình bị chiếm có thể đọc nhiều credential ngoài nhu cầu.
- Công cụ quan sát hoặc cơ chế in cấu hình có thể ghi nhầm giá trị.

Không nói “environment variables luôn không an toàn”; chúng có thể phù hợp với điều kiện kiểm soát nhất định. Nhưng với secret nhạy cảm, cần đánh giá **người có thể xem process env, cơ chế injection, rotation và redaction**.

### 9.2. File được mount có phân quyền

**Ưu điểm:** có thể dùng filesystem permission, hạn chế mount, tránh sao chép vào environment; một số agent có thể cập nhật file khi rotation.

**Rủi ro:**

- Nhiều container dùng chung volume hoặc quyền file quá rộng.
- Ứng dụng/SDK giữ credential cũ trong memory dù file đã cập nhật.
- Secret bị copy vào backup hoặc diagnostics.
- Symbolic link/atomic file replace và thời điểm reload phải được xử lý đúng.
- Một pod bị chiếm có thể đọc file mà chính pod được cấp quyền, nên mount không thay thế runtime isolation.

### 9.3. SDK trực tiếp hoặc credential broker

Service dùng verified workload identity để yêu cầu secret/credential khi cần, thường có thể cache ngắn hạn theo policy.

**Ưu điểm:** tránh phải mang credential tĩnh khi deploy; có cơ hội cấp scope/TTL phù hợp, audit việc cấp và dùng.

**Rủi ro:** secret manager hoặc identity service trở thành dependency; retry và cache có thể sai; SDK có thể log request hoặc vô tình gửi token đến đích không được phép. Cần giới hạn quyền, TTL, khả năng chịu lỗi và phạm vi caching.

### 9.4. KMS/HSM thao tác bằng khóa không xuất được

Với khóa ký hoặc khóa mã hóa, có thể ưu tiên **không xuất private key thô** nếu nền tảng hỗ trợ. Ứng dụng gửi yêu cầu ký/giải mã đã được authorize và nhận kết quả.

**Lưu ý:** capability vẫn có thể bị lạm dụng. Nếu signing service cho phép ký bất kỳ JWT claims nào theo yêu cầu của workload ít quyền, khóa không xuất được vẫn không bảo vệ authorization nghiệp vụ.

### 9.5. Bảng lựa chọn

| Phương án | Phù hợp khi | Điều cần chứng minh |
| --- | --- | --- |
| ENV injection | Ứng dụng legacy, quyền container đã kiểm soát, rotation được lên kế hoạch | Không inject thừa, không in env/log, có reload/restart an toàn |
| File mount | Workload có thể đọc file được giới hạn, agent hỗ trợ cập nhật | Permission đúng, reload hoạt động, không lộ qua volume/backup |
| SDK secret manager | Có workload identity và API phù hợp | Identity/ACL đúng, cache TTL, xử lý unavailable không fail-open |
| Broker/dynamic credential | Hệ thống đích hỗ trợ credential hẹp/ngắn hạn | Scope, issuance, expiry, revoke và quan sát |
| KMS/HSM operation | Không cần ứng dụng lấy raw key | Quyền use được giới hạn và không cho gọi tùy ý |

**Không có một lựa chọn luôn thắng.** Chọn cách giảm khả năng lộ và phạm vi lạm dụng trong mô hình vận hành cụ thể.

## 10. Secret boundary trong hệ thống multi-tenant

### 10.1. Tách secret theo tenant, provider và môi trường

Giả sử nền tảng cho mỗi tenant tích hợp một tài khoản email provider. Nếu Notification Worker nhận một secret `EMAIL_GLOBAL_KEY` có quyền gửi email thay mọi tenant, một lỗi mapping tenant có thể khiến nó dùng nhầm tài khoản.

Phương án cần xem xét:

- Secret hoặc capability được gắn tenant/provider/account theo dữ liệu có thẩm quyền.
- Worker chỉ nhận job đã được kiểm actor, tenant, template và provider account.
- Secret manager xác minh workload identity và **scope của request được phép**; không cho phép caller chọn tùy ý path secret chỉ nhờ `tenant_id` tự khai.
- Có mapping được bảo vệ từ job/tenant tới credential ref.
- Cơ chế revoke/rotate từng tenant không ảnh hưởng tenant khác quá mức cần thiết.
- Audit việc dùng provider account theo tenant và workload, không log API key.

### 10.2. Tránh tenant-supplied path traversal về mặt logic

Pseudocode phản diện:

```typescript
// KHÔNG AN TOÀN: tenantId do client tự khai được ghép thành đường secret.
async function sendMail(request: HttpRequest) {
  const secretPath = "production/email/" + request.body.tenantId;
  const apiKey = await secrets.read(secretPath);
  return provider.send(apiKey, request.body.message);
}
```

Ngay cả khi secret path được format đúng, caller có thể yêu cầu tenant khác nếu boundary không kiểm nguồn tenant. Cách phù hợp hơn:

```typescript
type VerifiedJob = {
  jobId: string;
  tenantId: string;
  providerAccountId: string;
  permittedTemplate: string;
};

async function sendApprovedMail(jobId: string, worker: VerifiedWorkload) {
  if (worker.identity !== "notification-worker-prod") {
    throw new ForbiddenError();
  }

  const job: VerifiedJob = await jobStore.loadAuthorizedJob(jobId);
  if (!job) throw new ForbiddenError();

  const account = await tenantAccounts.resolveApprovedAccount({
    tenantId: job.tenantId,
    providerAccountId: job.providerAccountId
  });

  const credential = await credentialBroker.getForApprovedAccount({
    workload: worker.identity,
    accountRef: account.credentialRef,
    action: "email:send"
  });

  return emailAdapter.sendApprovedTemplate({
    credential,
    template: job.permittedTemplate,
    jobId
  });
}
```

Đây là pseudocode; `loadAuthorizedJob`, `resolveApprovedAccount` và `getForApprovedAccount` phải được triển khai bằng dữ liệu có thẩm quyền. Cần kiểm retry/idempotency, trạng thái grant và cleanup để không lộ credential qua exception. Không cho caller gửi `credentialRef` tùy ý rồi tin rằng nó đã được phê duyệt.

### 10.3. Tách khóa mã hóa dữ liệu và quyền giải mã

Một hệ thống có thể dùng mô hình envelope encryption: khóa dữ liệu mã hóa dữ liệu; khóa quản lý trong KMS bảo vệ khóa dữ liệu. Thiết kế thực tế cần xác định key hierarchy, context, quyền decrypt, rotation và phương án backup.

Ngay cả với **key riêng từng tenant**, một service có quyền decrypt mọi tenant vẫn tạo rủi ro chéo tenant. Ngược lại, dùng một KMS key cho nhiều tenant không nhất thiết tự phá tenant isolation nếu policy, encryption context và data access được thiết kế đúng. Phải đánh giá **quyền hiệu lực và mô hình cách ly**, không chỉ đếm số key.

## 11. Ngăn secret chảy qua các kênh ngoài chủ đích

### 11.1. Những nơi secret có thể bị sao chép

Secret có thể xuất hiện không mong muốn trong:

- URL query string, redirect, referrer, browser history hoặc access log.
- HTTP header hoặc request body bị proxy, WAF hay APM ghi lại.
- Exception message, debug statement, stdout/stderr, crash dump, core dump.
- Distributed trace attributes, baggage, metric labels, analytics event.
- Message queue, dead-letter queue hoặc snapshot job payload.
- Container image layer, build cache, package artifact, source history.
- Hệ thống ticket/chat/email/support và màn hình chia sẻ khi khắc phục sự cố.
- Backup, database dump, file tạm và đối tượng storage có ACL không phù hợp.

**Dù dữ liệu được TLS bảo vệ trên đường truyền**, nó vẫn có thể bị log tại hai đầu hoặc tại một proxy có quyền xem plaintext sau termination.

### 11.2. Data minimization và redaction

Nguyên tắc:

1. Không truyền secret nếu bên nhận chỉ cần kết quả của hành động. Ví dụ Order API yêu cầu Payment Adapter thu tiền, **không lấy payment provider key**.
2. Không truyền secret trong queue khi có thể truyền `job_id` và để worker lấy grant hợp lệ lúc thực thi.
3. Chỉ ghi metadata audit như secret alias, workload identity, action, policy version, outcome; không ghi giá trị secret.
4. Giới hạn SDK/proxy logging, đặc biệt request header `Authorization`, cookie, raw body và error payload.
5. Xem xét cơ chế phát hiện canary token trong môi trường test để xác minh không có leak qua các sink quan trọng.
6. Lọc ở **nguồn** và tại collector/sink theo yêu cầu, không tin rằng một regex redaction cuối đường sẽ bắt mọi encoding hoặc secret format.
7. Tách quyền đọc log/trace và thời hạn lưu theo phân loại dữ liệu.

### 11.3. Log một quyết định mà không log secret

```json
{
  "event": "secret.access.decision",
  "time": "2026-12-03T08:00:00Z",
  "workload": "payment-adapter",
  "environment": "production",
  "secret_ref": "payment-provider/charge",
  "action": "read_current",
  "policy_version": "v12",
  "decision": "allow",
  "outcome": "credential_delivered",
  "request_ref": "opaque_request_72"
}
```

Đây là dữ liệu giả lập. Đối với một dịch vụ chỉ gọi KMS `Sign`, outcome thích hợp là “operation accepted/completed” chứ không phải “credential delivered”. Audit phải mô tả **đúng hành động thực tế** và có kiểm soát integrity/retention phù hợp.

## 12. Runtime isolation: secret đã vào process thì ai đọc được?

### 12.1. Workload có quyền đọc secret là một trust boundary mới

Một khi secret đi vào memory của Payment Adapter, người khai thác được code execution trong process đó có thể có khả năng dùng hoặc lấy secret trong phạm vi quyền process. Không có một “vault” nào tự bảo vệ được dữ liệu đã trao cho process nếu process bị chiếm quyền hoàn toàn.

Vì vậy cần hạn chế:

- Lượng secret cấp cho mỗi process.
- Quyền của workload identity trên các tài nguyên khác.
- Quyền root, khả năng nâng quyền, mount host/secret volume, runtime socket và đường truy cập node.
- Egress không cần thiết, đặc biệt đến endpoint ngoài allowlist hoặc metadata service.
- Quyền debug/exec và quyền đọc process memory/core dump của operator.
- Thời gian lưu credential trong bộ nhớ và khả năng buộc refresh/revoke.

### 12.2. Không nhúng secret cho dependency không cần

Một thư viện convert PDF, xử lý ảnh hoặc parse file do user upload có thể bị khai thác. Nếu chạy trong cùng process với secret thanh toán, nó có thể thừa hưởng quyền và môi trường ứng dụng.

Giải pháp tùy threat model:

- Tách xử lý input không tin cậy sang worker có identity riêng **không mang secret thanh toán**.
- Chỉ truyền dữ liệu tối thiểu, không truyền request context chứa token hoặc toàn bộ object config.
- Giới hạn network/filesystem của worker.
- Chỉ service có trách nhiệm gọi provider mới nhận credential.
- Kiểm thử tác động khi dependency bị lỗi hoặc chiếm quyền ở từng boundary.

**Chạy container bằng user không phải root là tốt nhưng không đủ** nếu container vẫn có role cloud đọc mọi secret production.

### 12.3. Token exfiltration và SSRF

Một service có thể bị lạm dụng để truy cập metadata/credential endpoint thông qua URL do client cung cấp. Nếu token hạ tầng có quyền rộng, attacker có thể mượn quyền của workload.

Phòng vệ chiều sâu:

- Không nhận URL tùy ý cho chức năng không cần.
- Nếu phải tải URL, kiểm tra scheme, host, DNS resolution, redirect và các dải địa chỉ nội bộ/metadata phù hợp thiết kế.
- Giới hạn egress và kết nối tới control plane.
- Dùng workload identity với quyền tối thiểu; không để credential metadata có quyền admin.
- Không tự gắn Authorization header hoặc secret vào redirect/đích chưa được duyệt.
- Có test SSRF bảo vệ boundary mà không cần thử gây hại cho hệ thống thật.

Không xem kiểm tra URL ở một điểm duy nhất là bảo đảm đầy đủ; DNS, redirect và proxy có thể thay đổi đích hiệu lực.

## 13. Rotation và revocation là một phần của thiết kế, không phải lịch tác vụ

### 13.1. Phân biệt rotate, revoke và disable

- **Rotate:** phát credential/key mới và chuyển workload hợp lệ sang sử dụng.
- **Revoke:** làm một credential/grant cũ không còn được chấp nhận theo khả năng của issuer/provider.
- **Disable:** tạm ngưng một credential hoặc capability.
- **Expire:** chứng chỉ/token hết hạn theo thời gian.
- **Re-encrypt / rewrap:** cập nhật lớp bảo vệ dữ liệu mã hóa khi đổi key theo phương án đã chọn.
- **Recover:** phục hồi khả năng truy cập hợp lệ từ backup/quy trình sự cố.

Không phải provider nào cũng hỗ trợ revoke tức thì, credential đồng thời hay token ngắn hạn. Thiết kế phải nêu **độ trễ thu hồi tối đa chấp nhận được**, hành vi phiên đang mở và cách giảm rủi ro trong cửa sổ chuyển đổi.

### 13.2. Quy trình rotation có kiểm soát

```mermaid
flowchart TD
    A["Phát credential/version mới"] --> B["Kiểm identity, scope và quyền"]
    B --> C["Phân phối tham chiếu/secret đến workload hợp lệ"]
    C --> D["Test kết nối / hành động được phép"]
    D --> E["Canary và chuyển traffic theo kế hoạch"]
    E --> F["Đánh giá session, cache và job dùng credential cũ"]
    F --> G["Thu hồi/disable phiên bản cũ"]
    G --> H["Xác minh quyền cũ không còn hiệu lực"]
    H --> I["Audit + cập nhật inventory/runbook"]
```

Khi provider hỗ trợ **overlap** hai credential, có thể giữ bản cũ và mới một khoảng ngắn để tránh gián đoạn. Nhưng overlap tạm thời tăng tổng số credential có hiệu lực, nên phải có phạm vi và hạn rõ.

Khi provider chỉ cho một active key, cần thiết kế thời điểm cutover, cơ chế reload, xử lý retry và phương án vận hành. Không tự kết luận rằng có thể rotate “không downtime” với mọi provider.

### 13.3. Những chỗ thường quên khi rotation

- Process cache credential trong memory và không đọc lại secret mount.
- Connection pool hoặc SDK giữ token phiên bản cũ.
- Worker chạy lâu, job đã xếp hàng hoặc tác vụ đang retry.
- Chứng chỉ/token đã phát nhưng trust policy hoặc quyền resource thay đổi.
- Một vùng triển khai chưa nhận secret version mới.
- Backup chứa secret cũ và có thể được restore.
- Một webhook verifier chỉ chấp nhận một signing key trong khi provider đang chuyển giữa hai key.
- Rollback code đòi secret cũ đã được thu hồi.

Không nên giữ secret cũ vĩnh viễn chỉ để “đề phòng rollback”. Nếu bản cũ không hoạt động an toàn với credential mới, cần thiết kế roll forward hoặc tạm dừng phần chức năng bị ảnh hưởng.

## 14. Fail securely khi secret manager hoặc provider lỗi

### 14.1. Lỗi cấp phát quyền không tạo quyền mới

Một phản ví dụ:

```typescript
// KHÔNG AN TOÀN: secrets manager lỗi thì dùng credential admin.
async function getPaymentCredential() {
  try {
    return await secrets.get("production/payment/charge");
  } catch {
    return process.env.LEGACY_PLATFORM_ADMIN_KEY;
  }
}
```

Đường lỗi này mở rộng quyền đúng lúc chính sách hoặc credential đang có vấn đề. Nó còn kéo dài việc dùng credential legacy quyền cao.

Mẫu có chủ ý:

```typescript
async function usePaymentCapability(
  verifiedWorkload: VerifiedWorkload,
  approvedRequest: AuthorizedPaymentRequest
) {
  const capability = await secretBroker.obtain({
    workload: verifiedWorkload,
    action: "payment:create",
    resource: "provider-account-approved"
  });

  if (!capability.valid || !capability.scopeAllows(approvedRequest)) {
    throw new AuthorizationNotGrantedError();
  }

  return paymentAdapter.createApprovedPayment({
    capability,
    request: approvedRequest
  });
}
```

Đây là pseudocode. Khi secret manager timeout, `obtain` không được âm thầm trả một capability rộng. Ứng dụng có thể trả lỗi tạm thời, giữ job trong trạng thái chờ hoặc dùng credential cache **còn hợp lệ và nằm trong chính sách được phê duyệt**. Không mặc định “cache có gì dùng nấy” khi revocation có thể đã xảy ra.

### 14.2. Bảng xử lý lỗi

| Lỗi | Phản ứng cần tránh | Hành vi thiết kế an toàn |
| --- | --- | --- |
| Workload identity không xác minh được | Tin `X-Service-Name` hoặc token từ request body | Từ chối cấp secret/capability |
| Secret path không tồn tại | Đọc secret admin chung thay thế | Không thực thi, báo lỗi có kiểm soát |
| Secrets Manager timeout | Fail-open và bỏ qua quyền | Chờ/retry có hạn; không tăng quyền |
| KMS `Decrypt` bị deny | Dùng root key hardcode | Không giải mã, audit đúng mã lỗi |
| Token hết hạn | Coi token expired vẫn hợp lệ | Refresh theo policy hoặc dừng tác vụ |
| Rotation chưa đồng bộ | Copy secret sang mọi service để “thử” | Khôi phục cấu hình, giới hạn phạm vi chuyển đổi |
| Provider credential bị revoke | Dùng tài khoản provider khác không được duyệt | Tạm dừng action; only approved fallback |
| Audit bắt buộc không ghi được | Tiếp tục thao tác đặc quyền không có bằng chứng | Hành vi theo chính sách: dừng/chờ hoặc audit bền vững thay thế |
| Credential bị phát hiện trong log | Chỉ xóa dòng log hiện tại | Cô lập quyền, đánh giá lộ lọt, thu hồi/rotate và xử lý bản sao |
| Backup restore chứa credential cũ | Phục hồi quyền rộng đã loại bỏ | Reconcile policy/secret, xác minh sau restore |

**Tối ưu khả dụng không đồng nghĩa bỏ kiểm soát.** Cần xây degraded mode an toàn trước khi sự cố xảy ra.

## 15. Secret boundary với đối tác: thanh toán, email và webhook

### 15.1. Outbound provider token

Payment Adapter cần token gọi nhà cung cấp thanh toán. Một thiết kế tốt:

- Credential thuộc tài khoản provider cụ thể và scope hẹp nhất provider hỗ trợ.
- Chỉ Payment Adapter hoặc workflow được phê duyệt có quyền đọc/sử dụng.
- Request đến endpoint provider đã duyệt qua TLS và policy egress phù hợp.
- Token không nằm trong query string; hạn chế việc proxy/SDK ghi Authorization header hoặc request đầy đủ.
- Có rate limit, hạn mức giao dịch, idempotency và cảnh báo lạm dụng độc lập với việc key được bảo vệ.
- Charge và refund có thể cần capability/approval riêng nếu provider và nghiệp vụ hỗ trợ.

**Secret custody** và **business authorization** bảo vệ hai lớp khác nhau: giữ token không lộ không tự ngăn service hợp lệ gửi yêu cầu hoàn tiền sai.

### 15.2. Inbound webhook verification

Đối tác có thể ký payload bằng shared secret hoặc private key và cung cấp public key để xác minh, tùy giao thức. Cần xác định:

- Đúng nguồn secret/key verification, environment và provider account.
- Input và canonicalization để xác minh chữ ký theo đúng hợp đồng; không thay payload trước khi verify theo cách làm mất tính đúng.
- Giới hạn thời gian/event ID và chống replay khi giao thức hỗ trợ.
- Chỉ xử lý event được xác thực và hợp lệ theo trạng thái nghiệp vụ, tránh dùng `payment_succeeded` từ JSON chưa verify làm sự thật.
- Secret dùng để **verify** không mặc nhiên có quyền **charge/refund**.
- Rotation có thể yêu cầu chấp nhận cả key cũ/mới trong khoảng kiểm soát nếu provider hỗ trợ.

Có trường hợp public verification key không cần giữ bí mật, nhưng **nguồn và tính toàn vẹn của nó** vẫn phải đáng tin. Không ghi raw webhook signing secret vào log khi chữ ký không hợp lệ.

### 15.3. Key ký token và key xác minh

Một identity service có thể giữ private signing key trong KMS/HSM, còn các API khác chỉ nhận public key để xác minh. Đây là cách thu nhỏ **confidentiality boundary** của khóa ký.

Phải kiểm:

- Chỉ signing service được gọi thao tác ký theo đúng loại token.
- Claim quan trọng, issuer, audience, scope và TTL được validate trước khi ký.
- Verifier lấy public key từ nguồn tin cậy, tránh trust nhầm khóa của attacker.
- Key rotation có kế hoạch `kid`/version và cache kiểm soát theo giao thức.
- Khi khóa ký bị nghi lộ, cần kế hoạch invalidate/token lifetime và thay trust.

Không để một service verifier được quyền đọc private signing key chỉ vì “nó phải làm việc với JWT”.

## 16. CI/CD, môi trường thử và quyền quản trị

### 16.1. Tách build, release và runtime

Một đường pipeline điển hình:

```mermaid
flowchart LR
    S["Source / Build job"] --> A["Artifact registry"]
    A --> R["Approved release job"]
    R --> C["Runtime deployment config"]
    C --> W["Payment workload identity"]
    W --> M["Secrets Manager"]
    M --> K["KMS / credential store"]
    R -. "Không cần raw payment key" .-> M
    S -. "Không có production secret" .-> M
```

**Build** thường chỉ cần source, dependency và quyền xuất artifact. **Release** cần quyền triển khai có kiểm soát. **Runtime** cần quyền sử dụng secret cho một chức năng.

Nếu CI build job có quyền đọc mọi secret production, mã từ dependency hoặc pull request không đáng tin có thể chạy trong môi trường có credential giá trị cao. Cần phân loại trust của job/trigger, tách identity của pipeline và tránh đưa production secrets vào bước build không cần thiết.

### 16.2. Secret ở development và testing

- Dùng credential **test/sandbox** có scope và dữ liệu thử, không copy production token cho tiện.
- Không đưa real secret vào fixture, test snapshot hay file sample.
- Test integration bằng credential thử theo quyền tối thiểu và môi trường cách ly.
- Với negative tests, dùng secret alias và token thử có thể thu hồi, tránh làm lộ thông tin thật.
- Nếu cần thử rotation, fault injection hoặc incident recovery, dùng môi trường giả lập/có kiểm soát và review ảnh hưởng.
- Đảm bảo logging trong test không in giá trị secret trong CI artifact.

Một secret sandbox vẫn là secret nếu có thể bị lạm dụng để gây chi phí hoặc truy cập dữ liệu thử nhạy cảm; không mặc định đưa nó vào repository công khai.

### 16.3. Separation of duties và break-glass

Các vai trò nên được xem xét tách biệt:

| Vai trò | Quyền chính | Hạn chế quan trọng |
| --- | --- | --- |
| Developer | Đọc code, cấu hình không bí mật, chạy sandbox | Không mặc định đọc production secret |
| Build pipeline | Tạo/test artifact | Không đọc payment provider key production |
| Release pipeline | Deploy artifact đã phê duyệt | Không cần export raw signing key |
| Service runtime | Dùng đúng credential/capability cần cho chức năng | Không thay IAM/secret policy |
| Secret rotation automation | Phát/rotate/thu hồi theo scope đã duyệt | Không tự cấp quyền vô hạn |
| Security/incident responder | Điều tra, thu hồi và khôi phục theo quy trình | Quyền cao có hạn, phê duyệt và audit |

**Break-glass** không nên là một biến môi trường admin nằm sẵn trong mọi container. Nếu cần quyền khẩn cấp, phải có identity, scope, hạn, chứng cứ, cảnh báo, quy trình sau sự cố và cách thu hồi rõ ràng.

## 17. Incident response: khi nghi ngờ secret bị lộ

### 17.1. Không chỉ “đổi mật khẩu”

Khi phát hiện một token trong log hoặc một workload bị chiếm quyền, cần xác định:

1. **Credential/capability nào** có khả năng lộ; secret thô hay chỉ metadata?
2. **Nguồn lộ:** log, artifact, container, support ticket, backup hay service account bị lạm dụng?
3. **Phạm vi:** token cho một action/tenant hay toàn bộ production?
4. **Thời gian:** từ khi nào có thể bị lộ, token hết hạn lúc nào, có phiên đang mở không?
5. **Nơi chấp nhận:** provider, DB, storage, KMS và các service nào có thể dùng credential?
6. **Hành động đã xảy ra:** audit cho biết ai sử dụng và outcome gì; dữ liệu/giao dịch nào bị tác động?
7. **Khả năng cô lập:** có thể revoke ngay, disable account, chặn egress hoặc tạm dừng action nhạy cảm không?
8. **Phục hồi:** thay credential, cập nhật trust, kiểm test và mở lại chức năng theo gate nào?

Cần phân biệt **loại bỏ bản sao quan sát được** với **làm credential không còn sử dụng được**. Xóa một dòng log không thu hồi token đã bị sao chép; rotate token không tự xóa những bản sao đang lưu trên artifact.

### 17.2. Chuỗi phản ứng minh họa

```mermaid
flowchart TD
    D["Phát hiện nghi lộ credential"] --> T["Triage: loại, scope, owner, thời điểm"]
    T --> I["Cô lập workload / giảm quyền theo kế hoạch"]
    I --> R["Revoke / rotate / replace credential"]
    R --> V["Xác minh identity và quyền mới"]
    V --> A["Đối chiếu audit, outcome và dữ liệu bị ảnh hưởng"]
    A --> C["Xử lý bản sao trong log/artifact/backup phù hợp"]
    C --> P["Khôi phục chức năng có kiểm chứng"]
    P --> L["Post-incident: cập nhật policy, test, runbook"]
```

Các bước có thể diễn ra song song trong sự cố thật theo quy trình điều phối. Nếu credential provider không hỗ trợ thu hồi tức thì, cần giới hạn hành động và thời gian lộ theo các khả năng đang có thay vì giả định rotation hoàn tất là xong.

### 17.3. Cẩn trọng với audit và điều tra

Điều tra không có nghĩa sao chép secret vào ticket hoặc chat. Có thể dùng:

- Mã tham chiếu secret/certificate, fingerprint hoặc version **khi không làm lộ thông tin nhạy cảm và có kiểm soát phù hợp**.
- Timestamp, identity, secret action, environment, policy decision/outcome.
- Event từ secret manager, KMS, provider và application.
- Artefact điều tra được phân quyền, có hạn lưu và tính toàn vẹn.

Khi mối nguy là signing key bị lộ, cần xem tác động đến **token đã phát** và verifier chứ không chỉ workload giữ khóa.

## 18. Kiểm chứng secret boundary bằng positive, negative và fault tests

### 18.1. Bảng test quyền hiệu lực

| Test | Bối cảnh | Kết quả mong đợi |
| --- | --- | --- |
| Đúng workload/secret | Payment Adapter yêu cầu charge credential đúng môi trường | Allow trong scope đã duyệt, audit không lộ key |
| Sai workload | Order Service yêu cầu payment credential | Deny |
| Sai chức năng | Notification Worker yêu cầu refund credential | Deny |
| Sai môi trường | Workload staging yêu cầu secret production | Deny |
| Quyền enumerate | Payment Adapter thử list mọi secret production | Deny nếu không thuộc nhiệm vụ |
| Thay policy | Workload runtime cố cấp chính nó quyền đọc secret khác | Deny |
| Sai audience | Token cấp cho dịch vụ khác trình tại secret manager | Deny |
| Token hết hạn | Workload dùng credential/identity proof expired | Deny hoặc refresh đúng quy trình |
| Tenant chéo | Job tenant A cố lấy credential tenant B | Deny, không gọi provider |
| Provider account sai | Worker đổi accountRef không qua mapping được duyệt | Deny |
| Control plane lỗi | Workload không xác minh được identity | Không phát secret |
| Cache stale | Credential đã bị thu hồi nhưng SDK còn cache | Không vượt cửa sổ hiệu lực được duyệt |
| Mất Secrets Manager | Payment request không lấy được credential hợp lệ | Không fallback admin; lỗi/chờ có kiểm soát |
| Rotating key | Credential cũ/mới tồn tại trong cửa sổ chuyển đổi | Chỉ các phiên bản được duyệt dùng được |
| SDK debug | Gây lỗi API có canary token | Không xuất canary vào log/trace/artifact |
| CI untrusted job | Build trên PR thử đọc production secret | Deny, không có secret trong environment |
| Backup restore | Khôi phục cấu hình cũ | Không hồi sinh wildcard grant hoặc secret đã revoke |
| Workload bị chiếm | Thử hành động ngoài quyền của identity | Bị chặn bởi IAM/KMS/provider/data layer |

**Chạy các negative tests bằng đúng loại identity và policy thực tế** trong môi trường thử kiểm soát. Test mock `secrets.get() => DENY` không chứng minh IAM production sẽ từ chối một role wildcard đang chồng lấn.

### 18.2. Kiểm thử leak và side effect

Không chỉ đo API trả 403. Với một yêu cầu bị từ chối:

- Không có secret trả về response hoặc exception.
- Không có provider call được thực hiện thay người dùng trái quyền.
- Không có job hoặc email thanh toán được gửi.
- Không có token được ghi vào queue/dead-letter, metric label, trace hoặc error tracker.
- Không có bản ghi của tenant khác bị đọc do query dùng credential quá rộng.
- Audit ghi đúng actor/workload, action, policy version, kết quả.

Một từ chối vẫn có thể tạo **audit/counter của hành động bị từ chối**; đó là side effect bảo mật có chủ ý, khác với thao tác nghiệp vụ bị cấm.

### 18.3. Test bằng canary secret an toàn

Có thể sử dụng một chuỗi thử nghiệm không có quyền thật làm **canary** để phát hiện đường log hoặc artifact không mong muốn:

1. Chọn secret giả chỉ dùng cho môi trường thử, không thể gọi dịch vụ thật.
2. Tiêm canary qua cùng đường injection/SDK tương ứng, trong phạm vi được phê duyệt.
3. Tạo điều kiện debug, exception, retry, timeout, crash report giả lập.
4. Kiểm tra các sink được xác định: log, trace, alert, DLQ, CI artifact và support event.
5. Nếu canary xuất hiện ngoài boundary, sửa nguồn phát và collector rồi thử lại.

Canary test không chứng minh **mọi encoding và mọi đường lộ** đã được phủ; nó là một bằng chứng bổ sung. Không sử dụng secret production thật làm canary.

### 18.4. Mutation testing trong môi trường cô lập

Cố ý đưa lỗi vào cấu hình thử:

- Mở wildcard `secret.read production/*` cho Order API.
- Mount payment key vào Notification Worker.
- Thêm `catch { return ADMIN_KEY; }` khi secret manager lỗi.
- Đổi secret mapping theo `tenant_id` do client tự khai.
- Bỏ lọc Authorization header trong error tracker.
- Kéo dài TTL token mà không kiểm policy revocation.
- Đưa production credential vào job build không tin cậy.

Bộ kiểm thử, policy-as-code hoặc guardrails phải phát hiện những sai lệch này. **Không đưa mutation phá quyền vào production** hoặc commit nó vào artifact phát hành.

## 19. Rollout và bài tập thực hành: tách secret của SaaS legacy

### 19.1. Lộ trình chuyển đổi

| Giai đoạn | Công việc | Gate kiểm chứng |
| --- | --- | --- |
| **0. Inventory** | Secret, owner, workload, nơi lưu, quyền, người dùng, provider, backup | Không dùng raw secret trong tài liệu |
| **1. Define invariants** | Scope, boundary, môi trường, privacy, failure behavior | Có threat scenarios và negative tests |
| **2. Establish identity** | Workload identity/federation, trust anchors và policy | Workload không tự nhận danh tính khác |
| **3. Provision stores** | Secret paths, KMS keys, IAM/ACL, audit | Quyền hẹp và deny by default |
| **4. Remove shared injection** | Không đưa tất cả secret vào mọi process; tách Payment/Email/Webhook | Test mỗi workload không đọc secret không cần |
| **5. Migrate consumers** | SDK/mount/credential broker, reload, TTL | Canary hoạt động đúng và không lộ |
| **6. Rotate shared credentials** | Phát mới, chuyển service, revoke secret chung | Không còn caller hợp lệ cần credential cũ |
| **7. Restrict network/runtime** | Egress, service account, mount, debug/CI rights | Không có direct bypass |
| **8. Rollout with guardrails** | Mixed-version, canary, monitoring, fault injection | Không fail-open, không cross-tenant |
| **9. Cleanup** | Xóa quyền cũ, biến env thừa, artifact, exception và backdoor | Effective permissions khớp design |
| **10. Sustain** | Rotation định kỳ/theo sự kiện, audit review, runbook | Có owner và trigger tái đánh giá |

Đối với secret giá trị cao, không nên chờ hoàn tất toàn bộ migration mới xử lý một lỗ hổng đang làm lộ credential. Có thể ưu tiên **cô lập, thu hồi hoặc giảm scope ngay** với kế hoạch bảo vệ tính liên tục phù hợp.

### 19.2. Trạng thái phiên bản hỗn hợp

Trong canary, Payment Adapter mới lấy credential riêng nhưng một replica cũ vẫn giữ `PAYMENT_API_KEY` chung. Nếu người vận hành thu hồi khóa cũ ngay, các replica cũ có thể lỗi; nếu giữ vô hạn, boundary mới chưa thực sự có hiệu lực.

Cần xác định:

- Phiên bản nào đã bỏ đọc secret cũ?
- Có job chạy lâu, cache hoặc connection pool dùng credential cũ không?
- Service mới có chấp nhận định dạng secret version cũ không?
- Trust policy và provider credential hỗ trợ overlap không?
- Rollback code có khiến runtime yêu cầu credential quyền rộng đã bị thu hồi không?
- Hành động an toàn hơn khi không thể rollback: roll forward hoặc tạm dừng chức năng nhạy cảm?

**Mục tiêu không phải “không bao giờ có sự cố”, mà là không biến sự cố thành lý do tái mở đặc quyền toàn cục.**

### 19.3. Đề bài thực hành

Nhóm phát triển đang chuyển một SaaS bán hàng từ monolith sang microservice. Trạng thái hiện tại:

1. Order API, Payment Adapter và Notification Worker đều nhận `PRODUCTION_ALL_SECRETS` qua biến môi trường.
2. CI job chạy với role admin cloud, có thể đọc/xuất mọi secret.
3. Payment provider có một key dùng chung cả charge và refund.
4. Webhook Receiver ghi full request headers khi signature verification thất bại.
5. Notification Worker dùng `tenant_id` từ message để ghép path secret provider email.
6. Một SDK gửi raw request/response vào error tracker ở chế độ debug.
7. Trong môi trường staging, service dùng cùng issuer/trust policy với production, không tách quyền rõ.
8. Khi secret manager không hoạt động, code fallback dùng khóa admin cũ lưu trong image.
9. Một backup lưu credential cũ, có thể restore lại cả secret và quyền broad wildcard.
10. Nhóm chỉ có test chức năng thanh toán thành công cho tenant A và chưa thử rotation.

**Nhiệm vụ:**

- Vẽ trust boundary và đánh dấu đường secret đi sai.
- Lập inventory ít nhất sáu secret/capability kèm owner và workload được phép.
- Viết năm security invariant có negative test rõ.
- Đề xuất policy cho Payment Adapter, Notification Worker, Webhook Receiver và CI/CD.
- Giải thích cách tránh confused deputy khi Payment Adapter là nơi duy nhất giữ credential provider.
- Thiết kế đường lấy credential bằng workload identity và lựa chọn injection.
- Lập kế hoạch rotation để thu hồi secret chung trong trạng thái mixed-version.
- Chọn fault injection và leak tests cần đạt trước khi rollout.

### 19.4. Hướng giải quyết tham khảo

**Boundary:** bỏ shared secret injection; Payment Adapter chỉ có charge capability, refund workflow riêng khi có điều kiện; Notification Worker dùng job đã xác minh để resolve provider account, không tin tenant từ message; Webhook Receiver chỉ dùng verification key/secret đúng provider, không có quyền charge. Order API gửi lệnh nghiệp vụ đã được kiểm quyền, không truyền payment key.

**Identity và quyền:** mỗi workload production có identity riêng, secret-store ACL giới hạn action/resource/environment; CI build không đọc production secret. Runtime không được quản trị policy; thao tác KMS Sign/Decrypt tách khỏi quyền quản trị key.

**Logging:** loại raw Authorization/header/body nhạy cảm ở nguồn và error tracker; test canary trong môi trường cô lập. Không để log trở thành nơi chứa credential thứ hai.

**Rotation:** phát credential mới theo giới hạn provider, chuyển service canary, xác minh, thu hồi secret chung, rà soát replica/job/backup và cảnh báo credential cũ được dùng. Nếu provider không hỗ trợ overlap, cần cutover có kiểm soát và degraded mode an toàn.

**Fail securely:** không có secret manager hoặc policy đáng tin thì không thực thi charge/refund trái quyền; tuyệt đối không fallback admin từ image. Lỗi nên được báo đúng loại (deny, unavailable, expired), nhưng response không tiết lộ secret.

**Kiểm thử:** Order API không đọc được payment key, CI không đọc được secret prod, staging không có quyền prod, Notification Worker không đọc được credential tenant khác, log không chứa canary, token cũ không dùng vượt hạn thu hồi và policy outage không dẫn đến provider side effect.

### 19.5. Tiêu chí dừng rollout

Dừng mở rộng hoặc vô hiệu hóa đường rủi ro khi quan sát:

- Secret production xuất hiện ở log, queue, artifact, response hoặc error tracker ngoài phạm vi.
- Service ít quyền đọc được credential thanh toán/email không thuộc trách nhiệm.
- Workload staging/test truy cập được secret production.
- API không có authorization phù hợp vẫn kích hoạt provider call qua service giữ key.
- Secret manager/PDP lỗi dẫn tới dùng credential admin hardcode.
- Credential đã revoke vẫn được sử dụng vượt cửa sổ hiệu lực đã duyệt.
- Chính sách rollback tái tạo `PRODUCTION_ALL_SECRETS` hoặc quyền wildcard.

Điều kiện phát hành nên có **bằng chứng kiểm thử và phiên bản cấu hình**; thành công chức năng hoặc không có lỗi 5xx không chứng minh secret boundary được bảo vệ.

## 20. Checklist design review trước triển khai

- [ ] Đã xác định secret/capability, người sở hữu, môi trường, workload, tenant và hậu quả nếu lộ.
- [ ] Inventory không lưu raw secret; có tham chiếu, mục đích, scope, TTL/rotation và owner.
- [ ] Đã vẽ trust boundary từ issuer/secret manager đến runtime, provider, CI/CD, backup và telemetry.
- [ ] Workload identity được xác minh bằng nguồn đáng tin; không tự cấp quyền từ header/message.
- [ ] Secret manager/IAM/KMS chỉ cấp quyền theo actor, action, resource, environment và bối cảnh cần thiết.
- [ ] Không dùng service account hoặc credential root chung cho các workload khác trách nhiệm.
- [ ] Không đưa payment/email/webhook secret vào service không cần, kể cả môi trường test.
- [ ] Không nhầm quyền `read key` với quyền `Sign`/`Decrypt`; mọi capability đều có policy.
- [ ] Payment/Email Adapter thực thi business authorization trước khi dùng provider credential.
- [ ] Tenant/provider secret mapping xuất phát từ dữ liệu đã xác minh, không từ `tenant_id` tự khai.
- [ ] Có quyết định cung cấp secret bằng ENV, file mount, SDK, broker hoặc KMS operation và cách reload/rotate.
- [ ] Runtime/container, network egress, secret mount, debug/exec và metadata endpoint được giới hạn phù hợp.
- [ ] Secret không vào source, image, artifact, log, trace, queue, DLQ, crash dump hoặc URL ngoài phạm vi.
- [ ] Build/release/runtime có identity và quyền tách biệt; PR/build không tin cậy không đọc production secret.
- [ ] Có quy trình rotate/revoke và cách xử lý phiên, cache, worker đang chạy, mixed-version, provider limitations.
- [ ] Secret Manager/KMS/identity outage không làm hệ thống fallback credential admin hoặc fail-open.
- [ ] Có cơ chế ứng phó sự cố, cô lập, kiểm audit và xử lý bản sao trong log/backup.
- [ ] Positive/negative tests sử dụng identity workload thực trong môi trường thử có kiểm soát.
- [ ] Fault injection, leak canary và side-effect tests chứng minh thao tác bị deny không dùng credential trái quyền.
- [ ] Canary/rollout, rollback hoặc roll forward không hồi sinh secret chung và wildcard grants cũ.
- [ ] Audit phân biệt quyết định cấp secret với việc sử dụng và outcome nghiệp vụ, không tiết lộ giá trị secret.
- [ ] Rủi ro còn lại, ngoại lệ, chủ sở hữu và điều kiện phát hành được ghi vào thiết kế/ADR.

## 21. Kết luận

**Thiết kế secret boundary** là xác định và kiểm chứng **ranh giới lưu giữ, cấp phát và sử dụng quyền** của khóa, token, password và capability trong hệ thống. Đưa tất cả secret vào một vault là cải thiện về quản lý lưu trữ, nhưng chưa đủ nếu mọi service vẫn có thể đọc mọi secret, workload có thể tự mượn quyền của service khác hoặc một secret bị sao chép vào log và artifact.

Case study cho thấy phải bắt đầu từ **trust boundary và security invariant**, tách workload identity, giới hạn quyền ở secret manager/KMS và provider, bảo vệ dữ liệu ở runtime, không để secret đi qua các kênh không cần và kiểm tra cả quyền nghiệp vụ của service dùng key. **Least privilege, secure defaults, defense in depth và fail securely** phải đúng lúc bình thường, khi dependency lỗi, trong rotation và cả khi rollback. Chỉ khi negative tests, fault injection, leak tests và kiểm chứng quyền hiệu lực cùng đạt, secret boundary mới thực sự giảm **blast radius** mà vẫn giữ hệ thống vận hành và phát triển an toàn.

