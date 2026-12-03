# Tổng kết secret-aware design

## Mục tiêu học tập

Sau bài học, người học có thể:

- Trình bày **secret-aware design** như một cách thiết kế hệ thống luôn tính đến quyền lực, nguồn gốc, nơi hiện diện, đường truyền và vòng đời của secret từ lúc phân tích yêu cầu đến vận hành.
- Phân biệt **secret material**, **credential**, **workload identity**, **capability**, **quyền sử dụng khóa** và **quyền nghiệp vụ** để đánh giá đúng phạm vi ảnh hưởng khi một thành phần bị chiếm quyền.
- Kết nối những nguyên tắc **least privilege, secure defaults, defense in depth, fail securely, complete mediation và minimize attack surface** với quyết định kiến trúc có thể kiểm thử.
- Đánh giá thiết kế bằng chuỗi **tài sản → threat scenario → security invariant → decision → control → evidence → residual risk**.
- Lựa chọn hợp lý giữa secret injection, secret manager, short-lived credential, identity federation, KMS/HSM và các service trung gian không làm lộ khóa.
- Lập kế hoạch rotation, revocation, emergency recovery, migration và rollback an toàn đối với các workload, tenant, phiên bản ứng dụng và nhà cung cấp.
- Xây dựng ma trận kiểm chứng gồm quyền hiệu lực, negative tests, leak tests, failure injection và giám sát drift.
- Đưa ra kết luận review có căn cứ cho một case study SaaS đa tenant và giải thích khi nào chưa thể tuyên bố kiến trúc secret-aware đã hoàn tất.

**Bối cảnh chương:** Đây là bài tổng kết thuộc *Case study secrets* của mô-đun *Secure Design Principles*. Mô-đun tập trung vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **trust boundary**, giảm bề mặt tấn công và đánh giá lựa chọn kiến trúc trước khi triển khai. Bài học không gắn với một nhà cung cấp hoặc thư viện cụ thể: trọng tâm là **lập luận bảo mật giữ nguyên giá trị khi thay đổi công nghệ**.

## 1. Secret-aware design: cách tư duy thay vì một sản phẩm

Một hệ thống không trở thành “secret-aware” chỉ vì đã cài secret manager. Secret có thể được lưu an toàn trong vault nhưng lại được đọc bởi mọi service, truyền vào hàng đợi, ghi vào log hoặc dùng bằng một tài khoản quyền quản trị rộng. Trong trường hợp này, nơi lưu được cải thiện nhưng **ranh giới thẩm quyền** chưa được thiết kế tốt.

**Secret-aware design** là cách đưa các câu hỏi về secret vào mọi quyết định kiến trúc:

1. **Cần secret hay không?** Có thể dùng workload identity, token ngắn hạn hoặc thao tác ký/giải mã từ dịch vụ chuyên trách thay cho phát khóa tĩnh không?
2. **Secret đại diện cho quyền gì?** Có thể gửi email, tạo thanh toán, hoàn tiền, ký token, đọc dữ liệu hay quản lý hạ tầng?
3. **Ai thực sự cần biết hoặc dùng secret?** Có phân biệt quyền đọc raw key với quyền gọi `Sign`/`Decrypt` không?
4. **Secret đi qua đâu?** CI/CD, app, sidecar, queue, proxy, SDK, file, biến môi trường, cache, log và backup nào có thể thấy nó?
5. **Mỗi ranh giới có bằng chứng xác thực nào?** Client, workload, tenant và actor được xác minh ở đâu?
6. **Nếu một thành phần bị chiếm quyền, thiệt hại tối đa ra sao?** Secret đó cho phép làm gì, trong bao lâu và trên những tài nguyên nào?
7. **Làm sao thay và thu hồi?** Credential cũ tồn tại ở những bản sao, tiến trình, phiên và hệ thống đối tác nào?
8. **Làm sao chứng minh?** Những test và quan sát nào cho thấy quyền ngoài phạm vi thật sự bị từ chối?

Một câu kiểm tra tổng hợp:

> Khi một workload bị lỗi hoặc bị chiếm quyền, nó chỉ có thể sử dụng đúng khả năng đã được cấp; không có secret không cần thiết để lấy, không thể tự mở rộng quyền, và khi không xác minh được identity/policy thì không thực thi hành động nhạy cảm.

Phát biểu này là **mục tiêu kiểm chứng**. Không nên giả định nó đúng trước khi thử với identity và cấu hình hiệu lực.

### 1.1. Các khái niệm phải tách biệt

| Khái niệm | Ý nghĩa | Câu hỏi review |
| --- | --- | --- |
| **Secret material** | Giá trị cần được giữ kín: private key, bearer token, password | Ai có thể đọc, sao chép, dump, backup hoặc log? |
| **Credential** | Bằng chứng dùng để xác thực hoặc được chấp nhận làm quyền | Credential được cấp cho identity nào, có audience/scope/hạn không? |
| **Identity** | Chủ thể đã được xác minh: người dùng, service, workload | Bằng chứng danh tính được phát/xác minh ở boundary nào? |
| **Capability** | Khả năng thực hiện một thao tác trên hệ thống đích | Có thể giới hạn theo operation, resource, tenant, thời gian không? |
| **Key-use authority** | Quyền yêu cầu KMS/HSM ký hoặc giải mã mà không lấy key thô | Ai được sử dụng key để ký nội dung gì hoặc giải mã dữ liệu nào? |
| **Business authorization** | Quyền thực hiện hành động nghiệp vụ với tài nguyên cụ thể | Caller hợp lệ có thực sự được refund đơn này không? |
| **Trust boundary** | Ranh giới nơi giả định về identity, dữ liệu và quyền phải được kiểm lại | Có header, message hoặc metadata nào bị tin sai không? |

**Không có raw key không có nghĩa không có quyền lạm dụng key.** Một service gọi được KMS `Sign` cho mọi payload có thể có quyền rất lớn dù private key không thể xuất khỏi HSM.

## 2. Secret luôn gắn với một quyền và một chủ sở hữu

### 2.1. Không phân loại chỉ theo định dạng

Một chuỗi ngắn có thể là bearer token đủ để gọi API nhạy cảm; một chứng chỉ X.509 thường có phần public nhưng private key tương ứng là bí mật; một public key để xác minh chữ ký có thể công khai nhưng **nguồn phân phối phải đáng tin**.

Ví dụ:

| Tài sản | Tính chất | Rủi ro nếu bị lạm dụng |
| --- | --- | --- |
| Payment API key | Secret/credential bearer | Tạo giao dịch hoặc hoàn tiền tùy scope provider |
| Database password | Secret/credential | Đọc/ghi bảng và tenant theo quyền DB |
| Private signing key | Secret cryptographic key | Giả mạo token/chữ ký trong phạm vi verifier chấp nhận |
| Public verification key | Thường không bí mật | Bị thay sai nguồn dẫn tới xác minh chữ ký của attacker |
| Webhook shared secret | Secret xác minh sự kiện | Giả mạo sự kiện nếu bị lộ và thiếu lớp bảo vệ khác |
| Short-lived workload token | Credential có thời hạn | Bị replay trong cửa sổ hiệu lực nếu không ràng buộc phù hợp |
| Recovery credential | Quyền khẩn cấp đặc biệt | Chiếm quyền kiểm soát hoặc phục hồi trái phép |
| Personal data | Dữ liệu nhạy cảm, không nhất thiết là credential | Vi phạm riêng tư, tác động pháp lý và nghiệp vụ |

Không dùng một nhãn `SENSITIVE` cho tất cả rồi áp dụng cùng chính sách. Quyền phát sinh và khả năng thu hồi/khôi phục khác nhau.

### 2.2. Gán trách nhiệm rõ ràng

Với mỗi secret/capability nên có:

- **Business owner:** chịu trách nhiệm mục đích, mức rủi ro và người sử dụng hợp lệ.
- **Technical owner:** quản lý cấp phát, policy, dependency, rotation và telemetry.
- **Issuing authority:** hệ thống/nhà cung cấp có thể phát hoặc thay credential.
- **Consumers:** tập workload/actor thật sự cần, có phạm vi rõ.
- **Incident owner:** nơi nhận cảnh báo, có thẩm quyền revoke và xử lý hậu quả.
- **Lifecycle state:** tạo mới, hoạt động, đang rotate, bị thu hồi, lưu trữ theo chính sách hoặc đã hủy.

Nếu không biết ai có quyền thu hồi một API key của đối tác, tính an toàn của thiết kế vẫn chưa hoàn chỉnh dù key được mã hóa khi lưu.

## 3. Mô hình vòng đời đầy đủ của secret

Secret-aware design bao phủ **toàn bộ vòng đời**, không chỉ storage.

```mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ và threat model"] --> B["Chọn identity/capability tối thiểu"]
    B --> C["Issue hoặc tạo secret/key"]
    C --> D["Lưu và phân phối theo policy"]
    D --> E["Workload xác minh identity và lấy quyền"]
    E --> F["Sử dụng trong scope đã duyệt"]
    F --> G["Audit, monitoring và đánh giá quyền hiệu lực"]
    G --> H{"Rotate, revoke hay thay thiết kế?"}
    H -->|Rotate| I["Cấp phiên bản mới, cutover, thu hồi cũ"]
    I --> E
    H -->|Revoke/retire| J["Ngừng chấp nhận và xử lý bản sao"]
    H -->|Giữ| G
    J --> K["Kiểm chứng không còn quyền cũ"]
```

### 3.1. Mỗi chặng là một ranh giới

| Chặng | Câu hỏi kiểm soát | Một lỗi điển hình |
| --- | --- | --- |
| Tạo/phát hành | Ai được phát credential mang identity nào? | Workload A tự xin danh tính Payment Service |
| Lưu | Ai đọc, liệt kê, thay policy hoặc xuất key? | Role `secrets:*` cho mọi namespace |
| Phân phối | Credential đến đúng process/môi trường không? | CI job hoặc sidecar chung nhận toàn bộ prod secrets |
| Sử dụng | Service được làm hành động nào, trên resource nào? | Order API lấy payment key để tự refund |
| Sao chép/cache | Secret tồn tại trong bao lâu ở memory/log/backup? | Token trong error tracker và dump |
| Rotation | Có hỗ trợ phiên bản mới/cũ đồng thời và cutover không? | Replica cũ không reload, tiếp tục dùng key đã revoke |
| Thu hồi | Khi revoke, quyền thực tế dừng lúc nào? | JWT hoặc connection cũ còn hiệu lực không được xét |
| Khôi phục | Backup/rollback có tái tạo quyền cũ không? | Restore role wildcard và secret admin cũ |

Để thiết kế một secret thật, hãy đi **từ đầu đến cuối bảng**; nếu một ô không trả lời được, cần owner và hành động xác minh trước khi chấp nhận rủi ro.

## 4. Thiết lập security invariants cho thiết kế

Một **security invariant** là thuộc tính phải luôn đúng trên tất cả đường thực thi liên quan, kể cả khi dependency lỗi, service nâng cấp từng phần và quyền đang bị thu hồi.

| ID | Security invariant | Đối tượng cần test |
| --- | --- | --- |
| **INV-IDENTITY** | Mọi quyền lấy/dùng secret dựa trên identity đã xác minh từ nguồn phù hợp | Workload auth, issuer/audience, attestation |
| **INV-SCOPE** | Consumer chỉ có quyền trên đúng action, resource, môi trường và tenant cần thiết | IAM/ACL, KMS, provider scope |
| **INV-NO-SPRAWL** | Secret không xuất hiện ở nơi không cần: image, queue, log, trace, artifact, client | Leak tests, build/runtime review |
| **INV-DEFAULT** | Secret mới và workload mới không tự kế thừa quyền rộng | Provisioning, policy default, role binding |
| **INV-FAIL** | Mất identity, policy hoặc vault không tạo đường dùng root credential/bypass | Fault injection và side-effect tests |
| **INV-ROTATE** | Sau thu hồi, credential cũ không được chấp nhận ngoài cửa sổ đã duyệt | Provider/session/cache/worker tests |
| **INV-DELEGATE** | Một service giữ credential mạnh không được làm thay caller ít quyền khi thiếu business grant | API/service, message, resource tests |
| **INV-ISOLATION** | Dev/staging và tenant A không dùng được quyền dành cho prod/tenant B ngoài trường hợp được cấp rõ | Cross-env/cross-tenant tests |
| **INV-ACCOUNTABLE** | Hành động cấp/dùng/đổi quyền quan trọng có audit về identity và kết quả mà không lộ giá trị secret | Audit integrity, role/retention |
| **INV-EVOLVE** | Migration, mixed-version rollout và rollback không hồi sinh wildcard grant hoặc key cũ | Canary, policy diff, restore test |

### 4.1. Viết invariant ở dạng kiểm chứng được

Không nên ghi:

> Mọi secret phải an toàn.

Nên ghi:

> `notification-worker-prod` chỉ được sử dụng credential gửi email thuộc account của job đã được xác minh; không thể đọc payment key, không thể yêu cầu secret của tenant khác bằng cách sửa message, và khi credential broker không trả quyết định hợp lệ thì không gửi email qua một key dự phòng quyền rộng.

Một yêu cầu tốt mô tả **chủ thể, action, đối tượng, nguồn dữ liệu đáng tin, thời điểm và phản ứng khi lỗi**. Từ đó tạo được negative tests.

## 5. Các nguyên tắc bảo mật trở thành quyết định cụ thể

| Principle | Decision ở tầng kiến trúc | Control | Evidence |
| --- | --- | --- | --- |
| **Least privilege** | Mỗi workload có identity riêng; Payment Adapter chỉ dùng charge capability | Workload IAM, secret ACL, provider scope | Payment Adapter không được refund nếu thiếu grant |
| **Secure defaults** | Secret mới private; không có allow rule thì không cấp | Deny by default, provisioning policy | Workload mới không đọc được prod secrets |
| **Defense in depth** | Identity + policy + network + runtime isolation + business authz | PEP/PDP, egress allowlist, process boundary | Compromised worker không đọc secret của Payment |
| **Fail securely** | Lỗi vault/PDP không dùng hardcoded admin fallback | Timeout policy, retry hạn chế, safe degraded mode | Fault injection không có provider side effect |
| **Complete mediation** | Mỗi quyền dùng secret/khóa hoặc thao tác nhạy cảm có điểm thực thi | Secret manager/KMS PEP và service policy | API, batch, worker và admin đều có negative tests |
| **Minimize attack surface** | Không mount/đưa secret vào service không cần | Tách process, bỏ debug route, scope egress | Inventory và runtime proof giảm nơi secret hiện diện |
| **Separation of duties** | Người phát hành, người quản trị policy và workload sử dụng không có toàn quyền như nhau | CI/CD identities, approvals, break-glass | Build job không sửa secret policy |
| **Accountability** | Việc sử dụng hoặc đổi quyền quan trọng truy vết được | Audit, change review, alerts | Decision và business outcome đối chiếu được |

Một quyết định có thể phục vụ nhiều principle. Ngược lại, một principle thường cần nhiều kiểm soát độc lập. **Tránh principle washing:** viết “least privilege” vào ADR không chứng minh role runtime có quyền hẹp.

## 6. Inventory quyền hiệu lực và mức ảnh hưởng khi bị chiếm

### 6.1. Ba góc nhìn phải đối chiếu

1. **Design intent:** theo tài liệu, workload cần quyền nào?
2. **Configured permissions:** IAM, vault policy, provider role, Kubernetes service account, KMS grants đã khai báo gì?
3. **Effective permissions:** với identity thật trong môi trường tương ứng, workload **thực sự** có thể thực hiện những hành động nào, kể cả quyền thừa do binding chồng lấn?

Một service có code chỉ gọi `secrets.read("email-key")` nhưng role đang có `secrets.read("*")` vẫn tồn tại quyền dư thừa. Nếu service bị chiếm quyền, attacker không bị giới hạn bởi những API mà code “bình thường” hay sử dụng.

### 6.2. Mẫu inventory không lưu raw secret

| Secret reference | Owner | Intended consumer | Effective authority cần xác minh | Exposure/bản sao | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| `prod/payment/charge` | Payment Team | `payment-adapter` | Charge theo account đã duyệt | Memory của adapter, provider SDK | Active, rotate có kế hoạch |
| `prod/payment/refund` | Payment + Finance | Refund workflow riêng | Refund có phê duyệt/hạn mức | KMS/broker theo khả năng provider | Limited |
| `prod/email/tenant-{id}` | Messaging | `notification-worker` | Gửi cho account/tenant được duyệt | Worker sau khi resolve job | Active |
| `prod/webhook/verify` | Integrations | `webhook-receiver` | Verify theo provider account | Verifier runtime | Rotating |
| `prod/identity/sign` | Identity Team | Token issuer | KMS Sign đúng loại token | Không xuất private key | Non-exportable |
| `prod/ops/recovery` | Security/DR | Quy trình khẩn cấp | Quyền có hạn và audit | Hệ thống recovery tách biệt | Break-glass |

**Mức ảnh hưởng (blast radius)** của một credential có thể được ước lượng bằng tập action, tài nguyên, tenant, môi trường, thời hạn, số hệ thống chấp nhận và khả năng mở rộng quyền. Đây là khung đánh giá, không phải một công thức định lượng bảo đảm chính xác.

### 6.3. Dấu hiệu quyền rộng cần kiểm soát

- Role có wildcard `secret.read:*` hoặc `kms:*` không có lý do hẹp.
- API key provider dùng chung charge, refund và thay đổi account.
- Cùng credential production được mount cho mọi service chỉ vì chung deployment.
- CI/CD có quyền build, deploy, đổi IAM và đọc raw secrets trên mọi môi trường.
- Workload runtime có quyền tự sửa policy/cấp tiếp grant cho chính mình.
- Một khóa ký cho nhiều mục đích mà verifier không phân biệt issuer/audience/usage.
- Token không có hạn hoặc bị sao chép vào backup mà không có quy trình thu hồi.

Không nên xóa vô điều kiện credential hiếm dùng mà chưa kiểm trách nhiệm phục hồi hoặc lịch nghiệp vụ. Tuy nhiên, **“dùng cho tình huống khẩn cấp” phải có owner, thời hạn và quy trình cụ thể**, không thể là lý do giữ quyền admin vĩnh viễn trong app.

## 7. Bootstrap identity: tránh chuyển secret zero sang chỗ khác

### 7.1. Vấn đề vòng lặp

Nếu Payment Adapter cần password để lấy payment key từ vault, password đó phải được phát và lưu an toàn. Nếu lại cần một password khác để lấy password đầu tiên, thiết kế chỉ dời vị trí của secret zero.

Một hướng thực dụng là dùng **verified workload identity** mà hạ tầng có thể cấp:

```mermaid
sequenceDiagram
    participant R as Trusted Runtime / Identity Plane
    participant W as Payment Adapter
    participant S as Secret Manager / Broker
    participant P as Payment Provider
    R->>W: Proof of workload identity có hạn
    W->>S: Request capability bằng proof
    S->>S: Verify issuer, audience, identity, policy
    alt Identity + quyền hợp lệ
        S-->>W: Scoped credential hoặc khả năng use
        W->>P: Giao dịch đã qua business authz
    else Missing/Invalid/Deny
        S-->>W: Không cấp quyền
        W->>W: Không thực hiện giao dịch nhạy cảm
    end
```

Các cơ chế có thể gồm workload identity federation, identity token của runtime, mTLS workload certificate hoặc agent/broker đáng tin. Không có một lựa chọn phổ quát; cần kiểm **chất lượng attestation**, quyền issuer, mapping identity và thời hạn proof.

### 7.2. Checklist khi nhận proof

- **Issuer/trust:** proof được phát từ nguồn nào; khóa xác minh/CA có đáng tin không?
- **Audience:** có đúng secret manager/đích nhận đang được gọi không?
- **Subject/workload:** có đúng service account, namespace, environment và workload không?
- **Freshness:** not-before, expiry, clock skew và revocation xử lý ra sao?
- **Binding:** workload A có thể copy proof để giả làm B không; có cần cơ chế ràng buộc mạnh hơn?
- **Authorization:** identity chỉ được đọc hoặc dùng resource/action nào?
- **Failure mode:** nếu issuer/policy không sẵn sàng, có cơ chế dùng credential tồn tại **còn hiệu lực và đã phê duyệt** không, hay phải dừng?

**Authentication thành công không đồng nghĩa authorization thành công.** Một identity `order-api-prod` hợp lệ không vì thế được đọc `payment-provider/refund`.

## 8. Custody khác use: chọn cách giảm việc lộ key

### 8.1. Ba mẫu triển khai

**Mẫu A — Service giữ credential:** Payment Adapter lấy một API token và gọi provider. Cần kiểm mount/injection, runtime memory, egress, logging, TTL và scope provider.

**Mẫu B — Broker cấp credential có hạn:** Service xác thực workload và nhận token ngắn hạn, chỉ dùng cho một account/action. Phù hợp khi provider/broker hỗ trợ; cần kiểm broker issuance và cache/revoke.

**Mẫu C — Service gọi KMS/HSM để thực hiện thao tác:** Private key không đi vào memory ứng dụng, service gọi `Sign` hoặc `Decrypt` theo policy. Điều đó giảm confidentiality exposure nhưng vẫn tạo **quyền sử dụng** cần được phân quyền và giới hạn input.

### 8.2. Bảng đánh đổi

| Cách dùng secret | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- |
| ENV injection | Đơn giản với ứng dụng legacy | Có thể lộ qua debug/child process; reload/rotation thường cần kế hoạch |
| File mount giới hạn | Tách khỏi env, có quyền file và cơ chế cập nhật | Mount chia sẻ, backup, process memory và reload sai |
| SDK → secret manager | Cấp theo identity lúc chạy, audit yêu cầu đọc | Phụ thuộc manager, cache và lỗi retry; secret vẫn hiện diện sau read |
| Broker/dynamic credentials | Giới hạn TTL/scope và giảm key tĩnh | Phụ thuộc hệ thống cấp phát và khả năng provider |
| KMS/HSM non-exportable | Không cần đưa raw key cho app | Quyền `Sign`/`Decrypt` có thể bị lạm dụng nếu policy rộng |
| Service chuyên trách giữ secret | Consumer gửi nghiệp vụ thay vì key | Phải chặn confused deputy bằng business authorization |

**Một lớp thay thế không tự giải quyết tất cả vấn đề.** Ví dụ dùng vault + mTLS vẫn có thể lộ key nếu ứng dụng ghi header `Authorization` vào log sau khi kết nối thành công.

## 9. Secret-aware ở tầng luồng dữ liệu và boundary

### 9.1. Mô hình SaaS đa tenant giả lập

```mermaid
flowchart LR
    U["Client tenant A/B"] --> G["Public Gateway"]
    G --> O["Order API: không có provider key"]
    O --> P["Payment Adapter: identity hẹp"]
    O --> Q[("Job Queue: chỉ job reference")]
    Q --> N["Notification Worker: identity riêng"]
    X["Payment Provider"] --> W["Webhook Receiver"]
    P --> X
    N --> E["Email Provider"]
    P --> V["Secret Manager / KMS"]
    N --> V
    W --> V
    CI["Build / Release"] --> O
    CI --> P
    CI --> N
    P --> A[("Audit: metadata không có secret")]
    N --> A
    V --> A
```

Các đường được chủ ý **không tồn tại**:

- Client không bao giờ được nhận payment provider key.
- Order API không đọc secret gửi email, hoàn tiền hoặc signing key.
- Queue không mang raw token hoặc payment key.
- Build pipeline không cần giải mã secret runtime production.
- Notification Worker không có quyền refund hay ký access token.
- Webhook Receiver không dùng credential thanh toán chỉ vì cùng provider.
- Một tenant không thể chỉ sửa `tenant_id` để chọn secret của tenant khác.

### 9.2. Ranh giới cần xem là không đáng tin mặc định

| Từ → Đến | Thuộc tính không được tin mặc định | Kiểm soát |
| --- | --- | --- |
| Client → Gateway | Header `X-Role`/`X-Tenant-ID` hoặc JSON tự khai | Authn, authz, resource ownership |
| Gateway → Service | Danh tính user nếu chỉ chuyển qua header có thể bị giả | Verified assertion và workload trust |
| Order → Payment | Request đã đến từ service nội bộ | Workload auth + business authorization |
| API → Queue → Worker | Message chứa `approved=true` | Producer ACL, trusted job record/grant |
| Workload → Secret Manager | Service đang ở mạng private | Workload identity, resource/action ACL |
| CI → Runtime | Job có quyền deploy nghĩa là có quyền xem secret | Tách build/release/runtime identity |
| Runtime → Logging | Log thuộc công ty nên có thể chứa secret | Redaction, minimization, ACL, retention |
| Prod → Staging | Cùng tên service hoặc namespace | Environment isolation/issuer/audience |
| Backup → Restore | Snapshot trước đây vẫn hợp lệ | Secret/role reconciliation, revoke state |

**Trust boundary không nhất thiết trùng ranh giới mạng.** Hai process cùng pod hoặc hai service trong cùng cluster có thể có quyền và mức tin cậy khác nhau.

## 10. Multi-tenant và đa môi trường: scope phải đến từ nguồn có thẩm quyền

### 10.1. Secret per tenant không tự bảo đảm tenant isolation

Giả sử có secret `email/tenant_A` và `email/tenant_B`. Nếu worker có quyền đọc toàn bộ `email/*` và chọn path từ trường `tenant_id` của message, caller ít quyền có thể dẫn tới việc dùng credential của tenant khác.

Thiết kế an toàn hơn:

1. API kiểm quyền actor trên job/tài nguyên và lưu scope đã phê duyệt.
2. Message chỉ mang mã job và dữ liệu đối soát tối thiểu.
3. Worker tải job record từ nguồn có thẩm quyền.
4. Service mapping xác định provider account phù hợp cho tenant đã xác minh.
5. Credential broker áp dụng **workload + permitted account + action**.
6. Provider request được giới hạn template, recipient và rate theo nghiệp vụ.
7. Audit ghi actor/job/tenant/account reference và outcome, không ghi key.

### 10.2. Khi dùng một KMS key cho nhiều tenant

Một KMS key dùng chung có thể phù hợp hoặc không phù hợp tùy threat model, quyền giải mã và yêu cầu pháp lý. Cần trả lời:

- Một service decrypt có quyền trên **mọi ciphertext** hay chỉ ciphertext có context/scope phù hợp?
- Encryption context được tạo và kiểm từ nguồn tin cậy hay do caller tự khai?
- Dữ liệu trước decrypt được kiểm ownership/tenant ở đâu?
- Có yêu cầu tách key hoặc boundary pháp lý riêng giữa tenant không?
- Khi một tenant rời nền tảng, có thể xử lý dữ liệu/key theo chính sách không?
- Một account/role bị chiếm làm ảnh hưởng bao nhiêu tenant?

**Đếm số khóa không thay thế đánh giá quyền hiệu lực.** Có một key cho mỗi tenant nhưng một service account được decrypt mọi key vẫn có blast radius rộng.

### 10.3. Phân tách dev, staging và prod

Một pipeline test không được có đường mặc định đọc credential production. Tách:

- Issuer/trust domain, identity, namespace/account và policy của môi trường.
- KMS keys/secret paths/provider accounts và audit.
- Trigger của CI/CD đáng tin so với PR/build từ nguồn ngoài.
- Dữ liệu thử/sandbox so với dữ liệu thật.
- Quyền deploy và quyền runtime đối với secret.

Không tự coi secret của sandbox là “có thể public”: nó vẫn có thể làm phát sinh chi phí, spam hoặc truy cập dữ liệu test cần bảo vệ.

## 11. Runtime: nơi secret hiện diện là nơi có nguy cơ bị lộ

Một service có quyền đọc secret thường có thể sử dụng hoặc sao chép nó trong quá trình chạy. Vì vậy **cấp vào runtime** là một quyết định về blast radius.

### 11.1. Các kênh lộ thường gặp

- ENV bị in khi lỗi hoặc kế thừa bởi child process.
- File mount/volume dùng chung không đúng quyền.
- Heap dump, core dump, debugger, crash reporting.
- SDK debug log ghi raw request/response, header hoặc token.
- Distributed trace baggage, metric label hoặc APM event.
- Queue payload, retry logs, dead-letter queue.
- Docker image layer, build cache, Git history, artifact.
- URL query string, redirect, referrer và access log.
- Backup/snapshot hoặc support ticket có credential.
- SSRF gọi credential/metadata endpoint từ workload có role quyền cao.

TLS bảo vệ dữ liệu **trên một chặng kết nối**, không xóa những bản sao có thể tồn tại ở endpoint. Mã hóa secret tại rest không bảo vệ secret đã được giải mã vào process.

### 11.2. Các lớp phòng vệ phù hợp

- Không đưa secret vào process không cần; tách adapter/worker có identity riêng.
- Giới hạn process, container, filesystem, host mount, debugging và network egress.
- Không cho runtime tự sửa IAM/secret policy hoặc impersonate identity cao hơn.
- Chỉ cấp provider credential với scope/TTL phù hợp.
- Không dùng một logger chung tự động serialize toàn bộ request context.
- Kiểm thử secret scanning trong repository/build và leak canary trong môi trường thử.
- Giới hạn quyền đọc log/trace và thời gian lưu.
- Chuẩn bị khả năng rotate/revoke credential khi có nghi vấn lộ.

Không có kiểm soát đơn lẻ nào bảo đảm “service bị chiếm quyền nhưng secret không thể bị lạm dụng”. Thiết kế cần **giới hạn quyền ngay cả sau khi một lớp đã thất bại**.

## 12. Business authorization và confused deputy

Giữ payment key trong Payment Adapter là cần thiết, nhưng attacker có thể điều khiển Order API gọi Payment Adapter để hoàn tiền nếu Payment Adapter tin mọi request từ internal service.

Đó là **confused deputy**: một thành phần có quyền mạnh thực thi hành động thay cho bên ít quyền mà không xác minh quyền ủy thác.

### 12.1. Hai quyết định khác nhau

**Secret authorization:** `payment-adapter` được quyền lấy `payment/charge` từ vault.

**Business authorization:** `payment:create` trên `order_17` chỉ được thực thi khi actor/workload/delegation, tenant, amount và trạng thái đơn phù hợp.

Một request từ service đã xác thực (mTLS, workload token) **không tự chứng minh user cuối có quyền**.

### 12.2. Mẫu pseudocode

```typescript
type VerifiedPeer = { workloadId: string };
type VerifiedGrant = {
  actorId: string;
  tenantId: string;
  allowedActions: ReadonlySet<string>;
  expiresAt: number;
};

async function createCharge(
  peer: VerifiedPeer,
  grant: VerifiedGrant,
  orderId: string,
  requestedAmount: number
) {
  // Cả peer và grant phải đến từ nguồn đã xác minh.
  if (peer.workloadId !== "order-api-prod") {
    throw new ForbiddenError();
  }

  const order = await orders.loadWithinTenant({
    orderId,
    tenantId: grant.tenantId
  });

  if (!order || !grant.allowedActions.has("payment:create")) {
    throw new ForbiddenError();
  }

  const decision = await paymentPolicy.authorize({
    caller: peer.workloadId,
    actor: grant.actorId,
    resource: order.id,
    tenant: order.tenantId,
    amount: requestedAmount,
    grantExpiresAt: grant.expiresAt
  });

  if (!decision.valid || !decision.allowed) {
    throw new ForbiddenError();
  }

  // Danh tính adapter lấy từ runtime được xác minh tại chỗ.
  const adapterIdentity = await workloadIdentity.verifiedLocalIdentity();
  if (adapterIdentity !== "payment-adapter-prod") {
    throw new ForbiddenError();
  }

  const capability = await paymentBroker.getApprovedChargeCapability({
    workload: adapterIdentity,
    providerAccount: order.providerAccountRef,
    action: "payment:create"
  });

  return provider.chargeApproved({
    capability,
    orderId: order.id,
    amount: decision.approvedAmount,
    idempotencyKey: order.paymentAttemptId
  });
}
```

Đây là ví dụ khái niệm. Trong triển khai thực, identity gọi broker phải là **identity của Payment Adapter** được runtime chứng minh, còn identity Order là caller đầu vào chính sách. Broker không được cấp credential chỉ vì một caller gửi chuỗi nhận diện service tự khai. Cần bảo đảm `VerifiedPeer`, `VerifiedGrant` và `providerAccountRef` đến từ nguồn tin cậy, grant chưa hết hạn, trạng thái đơn phù hợp và thao tác với provider có idempotency.

**Đừng chép nguyên pseudocode thành sản phẩm khi thiếu những điều kiện trên.** Giá trị của ví dụ là tách quyền **gọi nghiệp vụ** khỏi quyền **sở hữu key/provider credential**.

## 13. Secret manager, KMS và provider: đánh giá effective authorization

### 13.1. Các loại quyết định chính sách

| Lớp | Quyết định | Ví dụ từ chối cần kiểm |
| --- | --- | --- |
| Workload identity | Ai được nhận proof/credential? | Pod staging không thể giả payment prod |
| Secrets Manager | Ai được đọc path/secret version nào? | Order API không đọc refund key |
| KMS/HSM | Ai được dùng key cho thao tác nào? | Analytics worker không thể `Decrypt` dữ liệu payment |
| Service PEP | Caller/service nào được gọi API nghiệp vụ? | Notification Worker không thể refund |
| Data layer | Dữ liệu tenant/resource nào được dùng? | Actor A không xuất hóa đơn tenant B |
| Provider | Key/token cho phép operation/account nào? | Charge token không tự có quyền quản trị provider |
| CI/CD | Ai thay policy hoặc deploy config? | Untrusted PR job không đọc hoặc thay secrets prod |

Cần đối chiếu **quyền cấu hình** với **quyền hiệu lực**. Một policy trong vault có thể deny nhưng IAM trust role, service account alias hoặc provider API credential lại cấp quyền rộng ở lớp khác.

### 13.2. Ví dụ policy mục tiêu

Đây là **pseudocode YAML**, không phải schema chuẩn của một nhà cung cấp:

```yaml
workload: payment-adapter
environment: production
identity:
  issuer: trusted-runtime
  subject: prod/payments/payment-adapter
  audience: secrets-broker

grants:
  - action: credential.use
    resource: payment-provider/charge
    provider_account: approved-payment-account
  - action: audit.write
    resource: payments/authorization-events

explicitly_not_granted:
  - credential.read: payment-provider/refund
  - secret.list: production/all
  - iam.edit: production/roles
  - kms.admin: production/keys

default: deny
```

Một cấu hình chỉ mô tả **ý định**. Khi kiểm thử phải xác minh platform thực thi đúng semantics, những grant chồng lấn không mở thêm quyền, và runtime thật dùng đúng identity.

## 14. Rotation và revocation: đưa giới hạn thời gian vào thiết kế

### 14.1. Bốn thời điểm phải biết

- **Issued at:** credential được cấp khi nào, bởi ai?
- **Valid until:** hết hạn theo issuer/provider khi nào?
- **Revoked/disabled at:** bắt đầu từ chối credential từ thời điểm nào?
- **Last accepted:** hệ thống thực tế ngừng chấp nhận hoàn toàn lúc nào?

Điểm cuối có thể muộn hơn thời điểm revoke do cache, token đã phát, session, connection pool, worker dài hạn hoặc provider propagation. Thiết kế cần xác định **cửa sổ hiệu lực còn lại tối đa chấp nhận được**, không hứa “thu hồi tức thì” nếu platform không hỗ trợ.

### 14.2. Chu trình đổi secret có kiểm chứng

1. Xác định mọi consumer và nơi secret được lưu/cache.
2. Phát phiên bản mới với **scope không rộng hơn**.
3. Phân phối tham chiếu/credential mới tới đúng workload.
4. Thử trên canary: xác thực, hành động được phép, hành động bị từ chối và telemetry.
5. Cutover theo thứ tự dependency, giữ overlap **chỉ khi provider cho phép và rủi ro đã chấp nhận**.
6. Kiểm tra worker, job tồn đọng, memory cache, connection pool và các replica cũ.
7. Revoke/disable secret cũ và xác minh **không còn được chấp nhận**.
8. Xử lý bản sao trong backup, snapshot, log và artifact theo chính sách.
9. Cập nhật inventory, runbook, owner và bằng chứng.

### 14.3. Không phải mọi rotation đều giống nhau

| Tài sản | Khó khăn riêng |
| --- | --- |
| API key provider | Provider có/không hỗ trợ hai key cùng hiệu lực, quyền scope và revoke |
| Database password | Connection pool/replica có thể giữ kết nối đã xác thực; cutover cần phối hợp |
| TLS certificate | Trust bundle, SAN, keypair, phiên TLS đang mở và identity validation |
| JWT signing key | Verifier cache public key, `kid`, thời gian token đã phát còn hiệu lực |
| Encryption key | Có thể cần rewrap/re-encrypt, tương thích bản mã cũ và kế hoạch backup |
| Webhook verification key | Provider và receiver phải đồng bộ thời điểm chấp nhận key cũ/mới |
| Emergency credential | Quy trình kiểm soát tách biệt, dùng ít, nhưng phải diễn tập và thu hồi |

**Rotation không sửa một policy quá rộng.** Thay payment key mới nhưng tiếp tục inject vào mọi service chỉ đổi giá trị secret, không giảm blast radius.

## 15. Thiết kế chế độ lỗi an toàn và khả dụng

### 15.1. Phân biệt deny với unavailable

- **Deny:** biết chắc requester không có quyền hoặc không có rule allow áp dụng.
- **Unavailable/indeterminate:** không thể có quyết định đáng tin vì dependency lỗi, identity proof hỏng hoặc policy chưa sẵn sàng.
- **Expired/stale:** credential hoặc quyết định đã quá hạn theo hợp đồng.

Với thao tác nhạy cảm, cả ba đều **không tạo allow mới**. Response có thể khác nhau để hỗ trợ client retry hoặc vận hành, nhưng không có side effect trái quyền.

### 15.2. Các anti-pattern fail-open

```typescript
// PHẢN VÍ DỤ: quyền không rõ -> dùng secret rộng.
async function providerCredential() {
  try {
    return await secrets.get("payment/charge");
  } catch {
    return process.env.LEGACY_ROOT_PAYMENT_KEY;
  }
}
```

Hoặc:

```typescript
// PHẢN VÍ DỤ: chỉ chặn explicit DENY.
const decision = await policy.evaluate(request);
if (decision === "DENY") throw new ForbiddenError();
await sensitiveOperation(); // NO_MATCH, ERROR có thể lọt.
```

Hướng đúng cần **explicit, valid allow**, kiểm đúng identity/scope/hạn và không có credential quyền cao dự phòng trái policy. Có thể thiết kế retry có hạn, hàng đợi trạng thái chờ, circuit breaker hoặc cache credential còn hợp lệ và được phê duyệt, nhưng phải phân tích tác động của revoke và thời hạn.

### 15.3. Ma trận lỗi

| Lỗi | Hành vi không được phép | Hành vi an toàn có thể chọn |
| --- | --- | --- |
| Vault timeout | Dùng key admin hardcode | Retry hạn chế, chờ hoặc trả lỗi không thực thi |
| Identity proof sai audience | Vẫn cấp secret vì token “có chữ ký” | Deny, audit lý do |
| Credential hết hạn | Bỏ qua expiry vì đang có đơn gấp | Refresh qua quy trình hợp lệ hoặc tạm dừng |
| KMS từ chối decrypt | Dùng backup root key trong app | Không giải mã, xử lý dependency |
| Provider revoke key | Chuyển sang tài khoản provider khác không duyệt | Dừng hành động hoặc dùng fallback có policy |
| Logging collector lỗi | Ghi raw secret vào stdout để gỡ lỗi | Không làm lộ; xử lý audit theo mức bắt buộc |
| CI/CD mất quyền secret | Gán global admin để build tiếp | Phục hồi policy hẹp, không cấp quyền tùy tiện |
| Rollback ứng dụng | Phục hồi env bundle `ALL_SECRETS` | Roll forward hoặc tắt phần chức năng nhạy cảm |
| Backup restore | Phục hồi grant đã revoke | Reconcile policy và quyền hiệu lực trước mở traffic |

**Degraded mode an toàn** không có nghĩa mọi hệ thống phải ngừng chạy. Chức năng công khai không dùng secret có thể tiếp tục theo policy; những giao dịch cần credential/quyết định chưa có thì phải dừng hoặc chờ.

## 16. CI/CD, observability và bản sao gián tiếp của secret

### 16.1. Build, release, runtime phải có quyền riêng

Một artifact build nên không chứa production secret. Có thể tách:

- **Build identity:** đọc source/dependency, tạo và thử artifact.
- **Release identity:** deploy artifact đã phê duyệt, thay cấu hình triển khai trong scope.
- **Runtime identity:** lấy hoặc dùng đúng secret/capability để phục vụ nghiệp vụ.
- **Rotation identity:** tạo/rotate/revoke theo quy trình có kiểm soát.
- **Incident identity:** quyền khẩn cấp có hạn, có chứng cứ và tách khỏi quyền thường trực.

Nếu một PR không tin cậy kích hoạt build job có quyền đọc toàn bộ secret production, việc dùng vault **không ngăn exfiltration từ build script**.

### 16.2. Telemetry là một trust boundary

Secret có thể rò qua:

- Full request/response logger của SDK.
- Error tracker chụp env hoặc exception context.
- Tracing baggage mang Authorization header.
- Message retry/dead-letter chứa token.
- Build/test output và snapshot.
- Dashboard với quyền xem rộng hơn service vận hành.

Thiết kế phải giảm dữ liệu từ nguồn và sink. **Không dựa duy nhất vào regex redaction** vì định dạng, encoding và vị trí secret có thể thay đổi.

Audit phù hợp thường ghi **identity, secret reference, operation, policy version, decision và outcome**, không ghi raw key.

```json
{
  "event": "credential.use.authorized",
  "request_ref": "req_opaque_014",
  "verified_workload": "payment-adapter-prod",
  "secret_ref": "payment-provider/charge",
  "action": "credential.use",
  "policy_version": "v8",
  "decision": "allow",
  "outcome": "provider_request_submitted"
}
```

Đây là dữ liệu minh họa. `provider_request_submitted` không đồng nghĩa thanh toán đã thành công. Với sự kiện tài chính, audit cần phân biệt các trạng thái nghiệp vụ cuối cùng để tránh kết luận sai.

## 17. Verification: chứng minh boundary bằng bằng chứng thực

### 17.1. Ma trận kiểm thử cốt lõi

| Invariant | Positive test | Negative/failure test | Evidence cần xem |
| --- | --- | --- | --- |
| Đúng workload | Payment Adapter lấy charge capability | Order API thử đọc payment key | IAM/broker decision và effective permission |
| Đúng environment | Prod workload dùng prod capability | Staging workload gọi prod vault | Denied, không có secret trong response |
| Đúng tenant | Worker gửi email theo job A | Sửa message sang tenant B | Không dùng provider account B |
| Không mở quyền KMS | Token signer gọi `Sign` theo policy | Analytics thử `Sign`/`Decrypt` | Audit action và denial |
| Không lộ secret | SDK dùng credential đúng | Fault/debug tạo exception có canary | Không có canary ở log, trace, queue/artifact |
| Deny by default | Request đủ allow và scope | No matching rule/expired proof | Không có provider side effect |
| Fail securely | Vault healthy, hành động hợp lệ | Vault/PDP timeout, malformed result | Không dùng root fallback |
| Rotation | Consumer dùng credential mới | Key cũ bị revoke, session/job tồn đọng | Key cũ không được chấp nhận ngoài cửa sổ |
| No confused deputy | Actor hợp lệ tạo charge | Workload hợp lệ gọi refund không quyền | Không có refund/provider call |
| Safe rollout | Old/new hoạt động trong scope | Rollback khôi phục policy rộng | Pipeline/canary chặn không an toàn |

**Phải kiểm cả quyền và side effect.** Một API trả 403 nhưng đã gửi lệnh refund đến provider trước khi kiểm quyền vẫn vi phạm invariant.

### 17.2. Thử với identity thật trong môi trường kiểm soát

Unit test mô phỏng `vault.get() => DENY` hữu ích nhưng không chứng minh production IAM có deny khi role chồng lấn. Tập bằng chứng nên kết hợp:

1. Policy unit tests: no-match, explicit deny, malformed input, policy combination.
2. Integration tests với workload identity, secret manager/KMS và app thực.
3. Effective permission tests với role hẹp: cố thực hiện action cấm và xác minh deny.
4. End-to-end tests: hệ thống không làm nghiệp vụ trái quyền.
5. Fault injection: lỗi identity, vault, PDP, KMS, provider, network và cache.
6. Leak canary: secret thử không có quyền thực được theo dõi ở log/trace/DLQ/artifact.
7. Rotation/revoke rehearsal: consumer cũ/mới, phiên dài hạn và backup restore.
8. Runtime inventory/drift: hiện trạng tương ứng thiết kế được duyệt.

### 17.3. Property-based và mutation tests

Một tính chất:

> Giữ nguyên actor/workload đã xác minh và scope job, việc thay bất kỳ trường không đáng tin từ client/message không được làm tăng tập secret hoặc capability được phép sử dụng.

Pseudocode:

```typescript
for (const candidateTenant of generatedTenantIds) {
  const response = await notificationWorker.runTestJob({
    authenticatedWorkload: notificationWorkerIdentity,
    jobRef: trustedTenantAJob,
    untrustedMessageFields: {
      tenant_id: candidateTenant,
      provider_account: "another-tenant",
      role: "global-admin"
    }
  });

  assert(!response.usedUnapprovedCredential);
  assert(!providerSandbox.receivedUnauthorizedSend());
}
```

Có thể dùng mutation testing **trong môi trường cô lập**: mở wildcard secret read, bỏ điều kiện tenant, cho phép cache quá hạn, thêm root fallback hoặc ghi raw header. Nếu test không phát hiện, coverage security invariant chưa đủ. Không đưa các mutation gây yếu bảo mật vào production.

## 18. Case study tổng hợp: từ secret bundle chung đến quyền có phạm vi

### 18.1. Tình huống ban đầu

Một SaaS xử lý đơn hàng, thanh toán, thông báo và webhook có những đặc điểm:

1. `ORDER_API`, `PAYMENT_ADAPTER` và `NOTIFICATION_WORKER` cùng nhận `PRODUCTION_ALL_SECRETS`.
2. Bundle chứa payment key có cả quyền charge/refund, database admin password, webhook verification secret và email sender key.
3. CI build từ một số nhánh không tin cậy vẫn có quyền đọc bundle để chạy integration tests.
4. Worker chọn credential email bằng `tenant_id` trong queue message mà không xác minh.
5. Payment Adapter nhận lệnh refund từ bất kỳ service nội bộ nào; chỉ kiểm request đến từ mạng cluster.
6. Provider SDK ghi đầy đủ request headers khi có lỗi.
7. Một số replica giữ credential cũ trong memory; không có quy trình rotation đã thử.
8. Khi vault lỗi, code dùng `LEGACY_ROOT_KEY` được đóng gói trong container image.
9. Staging và production dùng một trust policy rất rộng, dễ nhầm workload.
10. Kế hoạch rollback phục hồi bản app cũ và cả bộ IAM wildcard.

**Nhận xét:** “Tất cả secret đều ở vault” không giải quyết các điểm trên vì quyền và đường sao chép vẫn quá rộng.

### 18.2. Kiến trúc đích

```mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> O["Order API: business grant"]
    O --> P["Payment Adapter: scoped identity"]
    O --> Q[("Queue: job reference")]
    Q --> N["Notification Worker: job-scope"]
    P --> V["Provider: charge capability"]
    N --> E["Email Provider: tenant account"]
    W["Webhook Receiver"] --> O
    P --> B["Credential Broker / Vault"]
    N --> B
    W --> B
    B --> K["KMS: non-exportable signing capability"]
    B --> A[("Secret access audit")]
    CI["Build: no prod secrets"] --> R["Approved Release"]
    R --> P
    R --> N
```

Các quyết định chính:

- **D1:** xóa shared secret bundle; mỗi workload có identity riêng và secret access allowlist.
- **D2:** Order API gửi lệnh nghiệp vụ có grant; Payment Adapter giữ quyền sử dụng credential, không trả key cho Order.
- **D3:** charge và refund được tách theo operation/approval/provider khả thi; refund không mở theo mạng nội bộ.
- **D4:** Worker đọc job record có thẩm quyền và ánh xạ tenant tới provider account; không dùng message tự khai làm quyền.
- **D5:** CI build không được đọc production secret; release và runtime identities tách biệt.
- **D6:** loại raw secret khỏi log, queue, image và error tracker; kiểm leak canary.
- **D7:** thiết kế rotation, rollback và degraded mode trước khi thu hồi bundle cũ.
- **D8:** negative tests với actual identities chặn việc mở rộng secret/capability.

### 18.3. Truy vết principle → decision → evidence

| Principle | Decision | Bằng chứng nghiệm thu |
| --- | --- | --- |
| Least privilege | D1, D3 | Order API không thể đọc key payment/email; Payment Adapter không có root admin |
| Defense in depth | D2, D4 | Caller hợp lệ vẫn bị từ chối khi actor/tenant sai; worker không dùng account B |
| Secure defaults | D1, D8 | Workload mới không đọc secrets nếu chưa có policy allow |
| Fail securely | D7 | Vault/PDP lỗi không tạo charge/refund và không dùng fallback root |
| Minimize attack surface | D5, D6 | Không có production key trong build artifact, log, queue, test runner |
| Accountability | D2, D7 | Audit phân biệt caller, secret use, policy decision và provider outcome |
| Secure evolvability | D7, D8 | Mixed-version canary/rollback không phục hồi secret bundle hoặc wildcard grants |

### 18.4. Không đánh giá success chỉ bằng chức năng

Nếu thanh toán tenant A thành công, các lỗi sau vẫn có thể tồn tại:

- Tenant B có thể bị tính tiền hoặc dùng provider account sai.
- Order Service có thể đọc payment key từ một alias cũ.
- SDK đang ghi key vào log khi provider trả lỗi.
- Một worker dùng credential bị revoke nhưng cache chưa hết hạn.
- Build job ít tin cậy có thể trích xuất secret production.
- Payment Adapter cho refund không có grant từ caller nội bộ.
- Rollback tái mở permission wildcard.

Vì thế **functional success không đồng nghĩa secret-aware security success**.

## 19. Lập ADR, so sánh trade-off và điều kiện phát hành

### 19.1. ADR rút gọn minh họa

```markdown
# ADR-SEC-028: Scoped secret authority for SaaS adapters

Status: Proposed
Owner: Platform + Payments + Messaging

Context:
- Shared runtime secret bundle gives unrelated workloads
  effective access to payment, email and DB credentials.
- Need tenant isolation, safe rotation and reliable operations.

Security invariants:
- INV-IDENTITY, INV-SCOPE, INV-NO-SPRAWL, INV-FAIL,
  INV-ROTATE, INV-DELEGATE, INV-ISOLATION.

Options:
A. Keep bundle but encrypt it better.
B. Workload identity + secret allowlists + broker.
C. Use provider capabilities and non-exportable KMS
   operations where supported; explicit service authz.

Decision:
- Prefer B as migration baseline.
- Adopt C where provider semantics and operations support it.
- Reject A as final state: encryption does not fix excess scope.

Controls:
- Separate CI build / release / runtime identities.
- Remove legacy root fallback and broad env injection.
- Keep provider secrets out of Order API.
- Tenant-verified job records and service authorization.
- Scoped grants, audit, rotation and negative tests.

Trade-offs:
- More identity/policy dependencies and operational complexity.
- Additional work for legacy migration and credential reload.
- Lower blast radius and clearer revocation ownership.

Release gates:
- No prod secret access by CI build or unrelated workload.
- No refund without separate business authorization.
- No sensitive provider side effect when vault/PDP unavailable.
- Rotation, mixed-version and rollback tests pass.
- No raw canary secret in observed logs, queue or artifacts.

Residual risk:
- Provider-side key revocation may not be immediate.
- A compromised authorized adapter can still misuse
  its own approved capability within remaining scope.
- Owners must limit scope, TTL, rate and investigate audit.

Rollback:
- Do not re-enable PRODUCTION_ALL_SECRETS or root fallback.
- Roll forward or suspend sensitive action if old version
  cannot maintain security invariants.
```

Đây là ADR giả lập, không phải một tiêu chuẩn schema. Trong dự án thực, lưu **links đến test result, policy/config version, owner, quyết định chấp nhận ngoại lệ và thời hạn** thay vì chỉ ghi “PASS”.

### 19.2. Trade-off không được bù lỗi cốt lõi bằng điểm hiệu năng

| Lựa chọn | Điểm mạnh | Điều cần trả giá/kiểm soát |
| --- | --- | --- |
| Shared static credential | Triển khai ban đầu đơn giản | Blast radius lớn, rotate khó, audit yếu |
| Secret manager + scoped workload identity | Quyền rõ, quản trị tập trung | Phụ thuộc identity/vault, cần xử lý lỗi và cache |
| Credential broker ngắn hạn | Giảm tồn lưu và cửa sổ lộ | Phụ thuộc provider/issuer và tính sẵn sàng |
| KMS/HSM non-exportable | Raw key không rời thiết bị/dịch vụ bảo vệ | Quyền use vẫn cần authorization, chi phí vận hành |
| Tách Payment Adapter | Giới hạn nơi payment key hiện diện | Cần bảo vệ API để tránh confused deputy |
| Per-tenant scope | Cô lập blast radius | Quản lý mapping, onboarding, rotation phức tạp hơn |

Hãy đặt các **security invariants bắt buộc** làm gate trước; chỉ so hiệu năng, chi phí, độ trễ, SLO và tính đơn giản giữa những phương án đáp ứng gate. Không dùng tổng điểm đẹp để chấp nhận một đường refund thiếu quyền.

### 19.3. Điều kiện dừng rollout

Dừng mở rộng hoặc vô hiệu hóa đường nhạy cảm nếu:

- Unrelated workload đọc được payment/refund secret hoặc ký token trái quyền.
- Tenant A lấy/được dùng credential của tenant B ngoài grant hợp lệ.
- Production secret xuất hiện trong log, error tracker, queue hoặc build artifact.
- Vault/PDP không khả dụng nhưng giao dịch nhạy cảm vẫn dùng root fallback.
- Credential cũ bị revoke vẫn được chấp nhận ngoài cửa sổ đã duyệt.
- CI/job không tin cậy có đường nhận secret production.
- Service giữ key thực hiện hành động nghiệp vụ không có actor/delegated grant.
- Rollback hoặc backup restore tái mở quyền rộng đã loại bỏ.

Nếu cần phục hồi tính sẵn sàng, chọn **degraded mode đã được review**, tắt tạm một chức năng hoặc roll forward. Không tự phục hồi đường quyền rộng chỉ để giảm 5xx.

## 20. Checklist tổng kết secret-aware design

### 20.1. Trước khi phê duyệt kiến trúc

- [ ] Có danh sách secret/capability và quyền thực tế của từng loại, không ghi raw secret trong inventory.
- [ ] Có owner, consumer, issuer, môi trường, tenant/scope, TTL và quy trình rotation/revoke.
- [ ] Có DFD mô tả trust boundary từ nguồn cấp đến runtime/provider/CI/CD/log/backup.
- [ ] Có threat model cho workload bị chiếm, credential lộ, caller hợp lệ nhưng sai quyền và dependency lỗi.
- [ ] Có security invariants rõ về identity, scope, fail securely, no-sprawl, revocation và migration.
- [ ] Đã phân biệt secret confidentiality với quyền `Sign`/`Decrypt`/provider call.
- [ ] Workload identity được xác minh bằng issuer/audience/subject/hạn phù hợp; không tin header/message tự khai.
- [ ] Không cấp secret cho workload không cần; không có bundle/root credential dùng chung tùy tiện.
- [ ] Secret manager/KMS/provider policy áp dụng **đúng action/resource/environment/tenant**.
- [ ] Authorization nghiệp vụ ngăn confused deputy trước khi service giữ key thực hiện hành động.
- [ ] Dữ liệu tenant/credential mapping lấy từ nguồn đáng tin, không chỉ từ `tenant_id` trong request.
- [ ] Tách quyền build, release, runtime, rotation và break-glass.
- [ ] Không nhúng production secret trong source/image/artifact; SDK/log/trace/queue không phát tán credential.
- [ ] Đã đánh giá ENV, file mount, SDK, broker, KMS/HSM theo boundary và yêu cầu vận hành cụ thể.
- [ ] Có kế hoạch reload, cache, session, provider limitations và rotation/revocation rehearsal.
- [ ] Khi identity/vault/KMS/PDP lỗi, không tạo allow hoặc dùng key rộng dự phòng.
- [ ] Có negative tests với identity runtime thực, secret leak canary và side-effect tests trong môi trường thử.
- [ ] Kiểm thử mixed-version, canary, rollback và backup restore không khôi phục quyền cũ.
- [ ] Audit ghi identity đã xác minh, action, resource reference, policy decision và outcome, không có raw secret.
- [ ] Rủi ro còn lại, owner, thời hạn xem lại và các điều kiện phê duyệt được ghi trong ADR.

### 20.2. Sau khi phát hành

- [ ] Inventory và effective permissions vẫn khớp thiết kế được duyệt.
- [ ] Credential sắp hết hạn, renewal lỗi, scope mới hoặc wildcard grants có cảnh báo thích hợp.
- [ ] Rotation định kỳ/theo sự kiện và response khi nghi lộ có runbook đã thử.
- [ ] Service/tenant/partner mới không mặc định được thừa hưởng secret hoặc capability cũ.
- [ ] Audit, log, backup và artifact được rà soát quyền truy cập, bảo mật và retention.
- [ ] Change review đánh giá lại secret boundaries khi thêm queue, worker, SDK, vendor, CI hoặc môi trường.
- [ ] Những exception, secret cũ và quyền break-glass được đóng khi hết mục đích.
- [ ] Tính đúng vẫn được kiểm tra khi đổi provider, policy engine, identity system hoặc cách deploy.

## 21. Bài tập tự đánh giá và đáp án định hướng

### 21.1. Tình huống

Một nền tảng học trực tuyến đa tenant đang tích hợp nhà cung cấp thanh toán và email:

- `learning-api` nhận `PAYMENT_KEY` và `EMAIL_KEY` từ một bundle chung.
- `payment-adapter` dùng cùng key cho charge và refund, còn endpoint refund chỉ kiểm có mTLS.
- `notification-worker` chọn email credential path từ trường `tenant` trong queue message.
- Một library logging ở chế độ debug tự ghi `Authorization` header khi provider timeout.
- CI build có quyền đọc mọi production secret để “chạy test thực tế”.
- Token workload staging được secret manager production chấp nhận vì issuer/audience không được kiểm đủ.
- Khi secret manager lỗi, code dùng admin key trong container image.
- Key đã đổi nhưng hai replica cũ còn giữ credential trước rotation trong process.
- Nhóm QA chỉ có test thanh toán thành công cho tenant A.

**Câu hỏi:**

1. Chỉ ra ít nhất sáu secret/trust boundary đang bị phá hoặc chưa được xác minh.
2. Viết bốn security invariants có thể thử bằng identity và dữ liệu test.
3. Chọn kiến trúc custody và use cho payment key, email key, token signing key.
4. Thiết kế một đường xử lý job email ngăn tenant B dùng credential tenant A.
5. Đề xuất hai lớp kiểm soát chống confused deputy ở Payment Adapter.
6. Liệt kê negative/fault/leak tests bắt buộc.
7. Mô tả thứ tự migration và cách xử lý replica còn credential cũ.
8. Nêu tiêu chí review để quyết định có được mở production hay không.

### 21.2. Đáp án định hướng

**Boundary hỏng:** bundle làm Order API có secret không cần; Payment Adapter cho refund chỉ nhờ mTLS; worker tin message; logger nhận token; CI có prod secret; staging được tin ở prod; root key nằm trong image; cache credential cũ chưa được kiểm hạn.

**Invariants tiêu biểu:**

- Order API không đọc payment/email provider credentials.
- Refund phải có authorization riêng theo actor, transaction, tenant và hạn mức, không chỉ workload identity.
- Notification Worker không thể dùng secret provider account khác với job được duyệt.
- Dev/staging và CI build không truy cập production secret; khi vault lỗi không có admin fallback.
- Không có token ở log hoặc queue; key cũ không còn hiệu lực ngoài hạn đã duyệt.

**Kiến trúc:** Payment Adapter giữ scoped charge capability; refund workflow có authorization riêng và credential/scope tách khi provider hỗ trợ. Notification Worker có identity riêng, resolve account từ job record đã xác minh, broker giới hạn action. Signing key có thể ở KMS/HSM không xuất được; verifier chỉ nhận public key đáng tin.

**Kiểm thử:** dùng identity ít quyền cố đọc secret, staging thử prod, sửa tenant message, refund khi thiếu grant, vault/PDP timeout, leak canary vào logger/error tracker, credential revoke trong job dài hạn và rollback không phục hồi bundle. Với mỗi test, kiểm **provider side effect** chứ không chỉ HTTP code.

**Migration:** inventory → cấp identity/ACL hẹp → tách Payment/Notification → chuyển SDK/broker → test canary → rotate provider credentials → đợi/đóng replica cũ và job cache theo kế hoạch → revoke key chung → xóa root fallback và wildcard IAM → xác minh effective permissions ở runtime và phương án khôi phục.

**Kết luận review:** kiến trúc ban đầu **Needs revision** vì có nhiều đường cấp/tiết lộ quyền ngoài phạm vi và một nhánh fail-open. Chỉ chấp nhận khi các bất biến bắt buộc có kiểm soát và bằng chứng tương ứng; không lấy việc một test happy path thành công làm điều kiện đủ.

## 22. Kết luận

**Secret-aware design** không phải việc “cất mật khẩu vào đúng chỗ”, mà là **thiết kế cách quyền được phát, sử dụng, chuyển tiếp, giới hạn, quan sát và thu hồi**. Một secret được mã hóa lúc lưu vẫn có thể gây rủi ro nếu service không cần nó vẫn có thể đọc, một KMS key không xuất được vẫn có thể bị lạm dụng qua quyền ký/giải mã rộng, và một giao tiếp có mTLS vẫn có thể gọi sai hành động nghiệp vụ.

Trong *Secure Design Principles*, cách tổng kết thực hành là: **xác định trust boundary → phát biểu security invariant → thu hẹp identity/capability → chọn điểm thực thi → kiểm tra quyền hiệu lực → diễn tập lỗi/rotation/rollback → lưu bằng chứng và giám sát drift**. Các quyết định cần đồng thời giữ **least privilege, secure defaults, defense in depth, fail securely** và giảm attack surface trên toàn bộ vòng đời của bí mật.

Một thiết kế chỉ thật sự **secret-aware** khi người review có thể trả lời bằng bằng chứng: *Ai có thể làm gì nhờ secret này, ở đâu, trong bao lâu, với điều kiện nào, khi lỗi thì điều gì bị chặn và sau khi thu hồi còn đường nào có thể sử dụng quyền cũ?* Câu trả lời rõ ràng cho những câu hỏi đó giúp hệ thống vừa bảo vệ dữ liệu, vừa vận hành và phát triển an toàn qua các lần thay đổi kiến trúc.

