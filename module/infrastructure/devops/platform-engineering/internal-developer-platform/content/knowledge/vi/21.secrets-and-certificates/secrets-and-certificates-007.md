# Xoay vòng bí mật và xác minh ứng dụng đã nhận giá trị mới

## 1. Rotation chỉ hoàn tất khi consumer thực sự dùng credential mới

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). **Service catalog** cung cấp metadata/ownership; **software template** chuẩn hóa cấu hình; **self-service API** điều phối provision, secret binding và rotation theo policy. Một service có thể nhận database password, API token, cloud credential, signing key hoặc certificate thông qua secret manager và workload identity. Những giá trị này có vòng đời: được tạo, cấp cho consumer, sử dụng, gia hạn, xoay vòng và thu hồi.

**Secret rotation** là quá trình thay một credential hoặc key version bằng một version mới, cập nhật mọi consumer phụ thuộc và làm cho version cũ không còn được sử dụng theo policy. Mục tiêu không chỉ là tạo giá trị mới trong secret manager. Mục tiêu là **ứng dụng đang chạy, mọi replica và các job liên quan đều sử dụng được giá trị mới**, sau đó version cũ mới được thu hồi an toàn.

Hãy xét dịch vụ **orders-api** kết nối PostgreSQL staging bằng password do secret manager quản lý. Nếu ứng dụng đọc password một lần khi khởi động, các Pod đang chạy vẫn giữ password cũ trong memory và connection pool. Nếu controller lập tức thu hồi password cũ, kết nối mới có thể thất bại dù secret manager hiển thị version mới.

Đó là lý do cần phân biệt:

- **Secret version created:** giá trị mới đã được tạo.
- **Secret version published:** version mới có thể được consumer được phép đọc.
- **Consumer updated:** process/configuration đã nhận version mới.
- **Consumer verified:** có bằng chứng ứng dụng đang xác thực bằng version mới.
- **Old version retired/revoked:** version cũ không còn được dùng hoặc chấp nhận.

Chỉ bước cuối sau khi các consumer trong scope đã xác minh mới cho phép đóng rotation thông thường. Trong sự cố compromise, thứ tự có thể thay đổi vì cần thu hồi khẩn cấp; khi đó phải chấp nhận impact và có kế hoạch phục hồi.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt rotation, renewal, reissue, version update và revocation.
2. Lập inventory consumer trước khi thay password, token, key hoặc certificate.
3. Thiết kế chiến lược overlap hai version, dynamic lease và staged rollout.
4. Cập nhật ứng dụng, connection pool, sidecar, job và replica theo cách có kiểm soát.
5. Xác minh consumer thực sự dùng version mới bằng bằng chứng có ý nghĩa.
6. Thiết kế state machine, idempotency, retry, reconciliation và rollback.
7. Xử lý rotation thất bại, provider outage, consumer không reload và sự cố compromise.
8. Đo tỷ lệ rotation hoàn tất, thời gian chuyển đổi, consumer coverage và nợ credential.

## 2. Phân biệt rotation, renewal, reissue và revoke

Các từ này có thể được dùng khác nhau giữa provider, secret manager và đội vận hành. IDP nên định nghĩa rõ trong API, catalog và audit để không đánh đồng các hành động.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rotation** | Thay credential/key bằng giá trị hoặc key version mới, chuyển consumer sang dùng và retire version cũ | Database password cũ → password mới |
| **Renewal** | Gia hạn thời hạn của một credential/certificate theo cơ chế issuer; có thể giữ hoặc thay key tùy policy | Certificate được cấp mới trước NotAfter |
| **Reissue** | Cấp lại credential/certificate, thường do cần sửa profile, SAN, owner hoặc issuer | Cấp certificate đúng SAN |
| **Version update** | Tạo version mới trong secret store | Secret manager có version 12 |
| **Revocation** | Làm credential/version cũ không còn được chấp nhận trước expiry tự nhiên | Revoke API token hoặc certificate |
| **Lease renewal** | Kéo dài thời gian của một credential động đang được thuê | Database lease được gia hạn |
| **Credential replacement** | Thay bằng một cơ chế hoặc identity khác | Chuyển static cloud key sang workload identity |

Tạo version mới không tự động là rotation hoàn chỉnh. Certificate renewal có thể không thay private key. Token refresh có thể cấp access token mới nhưng giữ refresh token cũ. Dynamic lease renewal kéo dài credential hiện tại chứ không nhất thiết thay secret value.

### 2.1. Rotation theo mục tiêu

- **Routine rotation:** thay theo lịch hoặc policy để giới hạn tuổi credential.
- **Event-driven rotation:** thay khi owner, permission, environment hoặc dependency đổi.
- **Compromise rotation:** thay khẩn cấp vì nghi credential/key đã lộ.
- **Migration rotation:** chuyển từ credential tĩnh sang identity federation hoặc dynamic credential.
- **Algorithm/key rotation:** thay thuật toán, key size hoặc keypair do crypto policy.

Mỗi loại có mức overlap và thứ tự khác nhau. Routine rotation thường ưu tiên không gián đoạn. Compromise rotation ưu tiên chặn khả năng sử dụng credential cũ, kể cả có thể gây gián đoạn có kiểm soát.

### 2.2. Phân biệt version với credential identity

Một secret có thể có alias logic orders-db-writer, version v12 và provider-side database user orders_app_v2. Các định danh này khác nhau:

- Alias xác định mục đích/binding.
- Version xác định phiên bản secret value trong store.
- Database principal xác định identity tại database.
- Consumer state xác định process nào đang dùng version nào.

Không dùng version number như bằng chứng duy nhất rằng database đã nhận password mới. Secret store có thể tăng version trong khi database chưa đổi password hoặc consumer vẫn giữ cache cũ.

## 3. Vì sao phải xoay vòng và rủi ro khi làm sai

Credential có thể tồn tại lâu hơn dự định trong memory, file, CI variables, cache hoặc hệ thống bên ngoài. Rotation giảm thời gian một giá trị có thể bị sử dụng nếu bị sao chép, đồng thời cho phép chuyển sang quyền hoặc thuật toán mới.

### 3.1. Lý do rotation

- Giới hạn thời gian sử dụng của password/token/key.
- Đáp ứng policy, compliance hoặc yêu cầu của issuer/provider.
- Thay credential sau khi người dùng/nhân sự/nhà cung cấp thay đổi.
- Thu hẹp quyền và thay credential có scope quá rộng.
- Phản ứng với nghi ngờ lộ secret hoặc compromise workload.
- Chuyển sang identity-based authentication hoặc dynamic credentials.
- Thay key/algorithm theo crypto policy.
- Đảm bảo service không phụ thuộc credential bootstrap lâu dài.

### 3.2. Rủi ro nếu rotate mà không kiểm consumer

| Sai sót | Hậu quả |
| --- | --- |
| Thu hồi cũ ngay sau khi ghi version mới | Replica chưa reload mất kết nối |
| Chỉ kiểm secret manager có version mới | Ứng dụng có thể vẫn dùng cache cũ |
| Chỉ kiểm một Pod | Các replica/region khác có thể còn credential cũ |
| Không kiểm connection pool | Process có thể giữ session cũ hoặc tạo connection mới thất bại |
| Retry không idempotent | Tạo nhiều credential, không biết version nào active |
| Không có owner cho consumer | Consumer bị bỏ quên tới khi version cũ bị revoke |
| Rollback bằng cách khôi phục secret cũ | Có thể kích hoạt lại credential đã compromise |
| Rotation controller có quyền quá rộng | Một lỗi/compromise ảnh hưởng nhiều service |
| Không giữ trạng thái operation | Timeout tạo trạng thái unknown, thao tác lặp gây outage |

### 3.3. Định nghĩa outcome trước khi triển khai

Trước mỗi rotation, xác định:

1. Credential nào sẽ thay và version cũ là gì?
2. Provider có hỗ trợ hai credential đồng thời hay không?
3. Consumer nào phải chuyển, bao gồm batch jobs và integration bên ngoài?
4. Consumer có thể reload nóng, cần restart hay phải deploy?
5. Bằng chứng nào chứng minh consumer dùng version mới?
6. Khi nào được retire/revoke version cũ?
7. Nếu chuyển đổi không hoàn tất, rollback hoặc emergency revoke ra sao?

Nếu không trả lời được các câu hỏi này, chưa nên chạy rotation production tự động.

## 4. Phân loại credential và chiến lược chuyển đổi

Không phải loại credential nào cũng hỗ trợ overlap. Chiến lược rotation phải theo semantics của hệ thống xác thực ở phía consumer.

| Loại | Chiến lược thường dùng | Điều cần xác minh |
| --- | --- | --- |
| Database password | Hai user/credential song song nếu DB hỗ trợ; đổi password theo thứ tự có kiểm soát | New connection, pool, transaction và replica |
| API key/token | Hai key active trong thời gian overlap | Consumer nào dùng key nào, provider usage telemetry |
| OAuth client secret | Thêm secret mới/credential mới nếu provider hỗ trợ | Token issuance và client instances |
| Cloud access key | Tạo key mới, cập nhật workload, disable key cũ sau xác minh | Tất cả jobs/regions và IAM usage |
| SSH key | Thêm public key mới vào authorized set, chuyển client, loại key cũ | Batch, automation, bastion và external systems |
| TLS/mTLS certificate | Cấp cert/key mới, phân phối, reload và kiểm handshake | SAN, trust, mọi replica/peer và session |
| Signing key | Key version mới, verifier tin public key set phù hợp | Token/artifact lifetime, key ID và verifier rollout |
| Encryption key | Re-encrypt hoặc envelope-key rotation theo thiết kế | Ciphertext inventory, data migration và decrypt capability |
| Dynamic lease | Renew hoặc tạo lease mới, chuyển consumer rồi revoke lease cũ | Lease ID, expiry, consumer disconnect |

### 4.1. Provider hỗ trợ dual credential

Nếu provider cho phép hai credential active cùng lúc, có thể tạo **overlap window** để cập nhật consumer. Nhưng cần giới hạn thời gian overlap và scope. Hai credential đồng thời làm tăng số giá trị có thể bị lạm dụng, vì vậy không để overlap kéo dài vô hạn.

### 4.2. Provider chỉ cho một password active

Một số hệ thống chỉ có một password cho database user hoặc tài khoản. Thay password sẽ vô hiệu hóa giá trị cũ ngay tại provider. Có thể cần:

- Tạo database user thứ hai với role tương đương nhưng scope tối thiểu.
- Dùng cơ chế credential rotation của provider/database hỗ trợ atomic switch.
- Dùng proxy/credential broker quản lý chuyển đổi.
- Chấp nhận maintenance window nếu không có cơ chế overlap an toàn.

Không giả định mọi provider đều hỗ trợ dual password. Phải xác minh semantics và thử ở staging.

### 4.3. Static credentials và dynamic credentials

Static credential có thể sống lâu, nên cần rotation và inventory consumer. Dynamic credential thường được cấp theo lease, scope và TTL; giảm thời gian tồn tại nhưng tăng phụ thuộc vào secret broker, renewal và xử lý lease expiry. Cả hai đều cần xác minh consumer.

## 5. Bản đồ consumer trước khi rotation

Một secret binding có thể được dùng bởi nhiều process hơn những gì catalog hiển thị. Trước khi thay giá trị, phải lập **consumer graph** và gán owner.

### 5.1. Những consumer thường bị bỏ quên

- Deployment/StatefulSet/DaemonSet và mọi replica.
- Worker, cron job, scheduled task và batch pipeline.
- CI/CD deploy jobs, release automation và migration jobs.
- Sidecar, init container, agent và service mesh proxy.
- Serverless functions và autoscaling instances.
- Data integration, ETL, webhook consumer và partner connector.
- Developer local tooling nếu được phép dùng credential đó.
- Disaster recovery region, standby cluster và warm pool.
- Process cũ đang chạy nhưng không còn được quản lý bởi deployment hiện tại.

### 5.2. Consumer inventory

| Trường | Mục đích |
| --- | --- |
| Secret/binding alias | Xác định credential logic |
| Consumer ID | Deployment, job, function hoặc external client |
| Service/environment | Phân biệt ownership và môi trường |
| Owner | Người/nhóm chịu trách nhiệm |
| Delivery mode | File mount, SDK, env injection, CSI, sidecar, federation |
| Refresh behavior | Poll, watch, TTL, restart, manual |
| Verification method | Version report, auth telemetry, connection test |
| Criticality | Tác động khi consumer không chuyển |
| Last seen | Consumer còn hoạt động gần nhất |
| Status | Discovered, active, stale, unknown, retired |

Không lưu credential value trong inventory. Dùng reference, consumer identity và metadata đã được phân quyền.

### 5.3. Khám phá consumer qua nhiều nguồn

IDP có thể tổng hợp:

- Catalog service-to-resource bindings.
- Secret manager access audit.
- Workload identity/token issuance logs.
- Deployment manifests và runtime metadata.
- CI/CD workflow definitions.
- KMS/HSM usage audit.
- Database/API provider authentication telemetry.
- Service mesh identity/connection records.
- Owner declarations trong template và service catalog.

Mỗi nguồn có giới hạn. Audit access có thể thiếu consumer chưa hoạt động gần đây; manifest có thể không chứa job ngoài cluster; provider usage có thể không ánh xạ trực tiếp về service owner. Cần đối chiếu và ghi rõ mức độ chắc chắn.

### 5.4. Consumer unknown phải được xử lý

Nếu không biết một consumer có còn dùng credential hay không:

- Đánh dấu unknown hoặc needs_review.
- Tìm owner và nguồn sử dụng gần nhất.
- Xác định criticality và lịch chạy (ví dụ batch hàng tuần).
- Đưa vào pilot/verification plan.
- Không đánh dấu rotation hoàn tất chỉ vì consumer không xuất hiện trong một lần quét.

Đối với credential compromise, có thể phải revoke dù chưa tìm hết consumer; khi đó cần incident owner và chấp nhận xử lý outage theo mức rủi ro.

## 6. Overlap hai version và chuyển đổi có kiểm soát

Khi provider cho phép nhiều credential active, chiến lược phổ biến là tạo version mới trước, cập nhật consumer, xác minh, rồi mới thu hồi version cũ. Đây là **overlap rotation**.

### 6.1. Hai version không có nghĩa hai giá trị cùng quyền vô hạn

Trong thời gian chuyển đổi, secret store có thể giữ:

~~~yaml
binding: orders-db-writer
versions:
  - id: v11
    state: active_for_existing_consumers
    created_at: "2026-10-01T08:00:00Z"
  - id: v12
    state: staged
    created_at: "2026-11-01T08:00:00Z"
rotation:
  operation_id: rot-orders-2026-11
  phase: consumer_rollout
  old_version: v11
  new_version: v12
  overlap_deadline: "2026-11-01T12:00:00Z"
~~~

Ví dụ minh họa metadata, không phải secret value. Hai version phải có trạng thái và deadline rõ. Không để version cũ tiếp tục active chỉ vì chưa ai dọn dẹp.

### 6.2. Phân biệt staged, current và retiring

- **Staged:** giá trị mới đã tạo, chưa cấp rộng cho consumer.
- **Current:** version được policy chọn cho lần đọc mới.
- **Retiring:** version cũ không còn được cấp cho consumer mới nhưng có thể còn hiệu lực trong overlap.
- **Revoked:** provider không còn chấp nhận version cũ.
- **Destroyed/deleted:** vật liệu được xóa theo khả năng và retention policy.

Một số secret manager chỉ có current version và previous version, không có trạng thái retiring. IDP có thể lưu rotation state riêng, nhưng không được giả định metadata của IDP làm provider tự thu hồi credential.

### 6.3. Thứ tự chuyển đổi

~~~mermaid
flowchart TD
    A[Inventory consumers] --> B[Create new credential]
    B --> C[Store new version as staged]
    C --> D[Validate new credential independently]
    D --> E[Publish/select new version]
    E --> F[Roll out to consumer cohort]
    F --> G[Reload or reconnect]
    G --> H[Verify new version at runtime]
    H --> I{All required consumers verified?}
    I -- No --> J[Retry / remediate / extend bounded overlap]
    J --> F
    I -- Yes --> K[Stop issuing old version]
    K --> L[Revoke old credential]
    L --> M[Confirm old credential rejected]
    M --> N[Close rotation and update inventory]
~~~

Đây là flow routine. Với compromise, có thể bỏ overlap hoặc rút ngắn mạnh thời gian, nhưng cần incident owner đánh giá consumer impact và phương án khôi phục.

### 6.4. Overlap deadline và exception

Mỗi rotation cần:

- Deadline kết thúc overlap.
- Owner cho từng consumer chưa chuyển.
- Cơ chế escalation khi gần deadline.
- Điều kiện cho phép gia hạn overlap.
- Người có quyền phê duyệt exception.
- Bằng chứng vì sao chưa thể revoke.

Không gia hạn overlap tự động vô hạn chỉ vì một consumer không phản hồi. Một consumer stale có thể là nợ kỹ thuật hoặc tài khoản bị bỏ quên.

## 7. State machine cho rotation

Rotation là một workflow nhiều bước, có thể kéo dài và thất bại giữa chừng. Cần state machine tường minh để không nhầm timeout với thành công, không chạy trùng thao tác và có thể đối soát sau outage.

### 7.1. Các trạng thái gợi ý

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> inventory_checked
    inventory_checked --> approved
    inventory_checked --> blocked
    approved --> new_credential_created
    new_credential_created --> staged
    staged --> provider_validated
    provider_validated --> rollout_started
    rollout_started --> consumers_verifying
    consumers_verifying --> partial
    partial --> consumers_verifying: retry / remediate
    consumers_verifying --> all_verified
    all_verified --> old_credential_disabled
    old_credential_disabled --> old_credential_rejected
    old_credential_rejected --> completed
    staged --> failed
    rollout_started --> failed
    consumers_verifying --> blocked
    old_credential_disabled --> recovery_required
    recovery_required --> consumers_verifying
    blocked --> [*]
    failed --> [*]
    completed --> [*]
~~~

State machine thực tế có thể bổ sung các trạng thái unknown, reconciling, cancel_requested, expired, manual_review hoặc emergency. Không chuyển state chỉ dựa trên HTTP 200 của một API; mỗi transition cần điều kiện và bằng chứng.

### 7.2. Điều kiện chuyển trạng thái

| Transition | Điều kiện tối thiểu |
| --- | --- |
| requested → inventory_checked | Consumer inventory đã tạo, owner/criticality rõ |
| inventory_checked → approved | Policy và approval phù hợp loại credential |
| approved → new_credential_created | Provider xác nhận operation và version/reference |
| staged → provider_validated | Credential mới xác thực được bằng test principal/consumer phù hợp |
| rollout_started → consumers_verifying | Có danh sách consumer, rollout plan và deadline |
| consumers_verifying → all_verified | Tất cả consumer bắt buộc có bằng chứng mới |
| all_verified → old_credential_disabled | Không còn consumer hợp lệ phụ thuộc old version |
| old_credential_disabled → old_credential_rejected | Test/telemetry chứng minh credential cũ không còn được chấp nhận |
| old_credential_rejected → completed | Inventory, audit và status đã đồng bộ |

### 7.3. Trạng thái partial phải được hiển thị

Nếu 8/10 consumer đã chuyển, rotation là **partial** chứ không phải completed. Catalog cần hiển thị:

- Tổng consumer trong scope.
- Số đã verified.
- Số pending/failed/unknown.
- Owner của consumer còn lại.
- Deadline overlap.
- Hành động tiếp theo và correlation ID.

Không hiển thị secret value hoặc raw provider response để giải thích trạng thái.

## 8. Orchestration, idempotency và reconciliation

Một rotation có thể gặp timeout sau khi provider đã tạo credential nhưng trước khi workflow nhận response. Nếu retry mù, có thể tạo nhiều credential hoặc disable nhầm version.

### 8.1. Operation ID và idempotency key

Mỗi rotation nên có:

- Rotation operation ID ổn định.
- Idempotency key cho từng thao tác provider nếu được hỗ trợ.
- Binding ID và old/new version references.
- State version hoặc optimistic concurrency token.
- Correlation ID xuyên suốt các component.

Không dùng secret value làm idempotency key hoặc correlation ID.

### 8.2. Timeout không đồng nghĩa thao tác thất bại

Khi request tạo credential timeout:

1. Đánh dấu state unknown hoặc reconciling.
2. Tra provider bằng operation ID/idempotency key nếu có.
3. Kiểm inventory provider-side và binding state.
4. Xác định credential đã tạo hay chưa.
5. Tiếp tục từ state thực tế, không tạo thêm nếu đã thành công.

Không coi timeout là permission để lặp lại mọi thao tác.

### 8.3. Pseudocode điều phối

~~~typescript
async function rotateBinding(bindingId: string, operationId: string) {
  const state = await loadRotationState(operationId);
  if (state.phase === "completed") return state;

  const providerState = await reconcileProviderOperation(operationId);
  if (providerState.newVersion) {
    await recordNewVersion(operationId, providerState.newVersion.ref);
  } else if (state.phase === "approved") {
    const created = await createCredential({
      bindingId,
      idempotencyKey: operationId
    });
    await recordNewVersion(operationId, created.versionRef);
  }

  return await continueRotation(operationId);
}
~~~

Đây là pseudocode. Hàm provider cần idempotency hoặc reconciliation thực tế; ví dụ không bao gồm credential value và không nên trả plaintext vào workflow state.

### 8.4. Concurrency và rotation chồng lấn

Hai controller có thể cùng yêu cầu rotate một binding do schedule, manual trigger hoặc incident. Cần:

- Distributed lock hoặc compare-and-swap trên binding state.
- Một operation active cho mỗi binding/purpose, trừ khi policy cho phép.
- State transition có version.
- Reject hoặc queue request trùng.
- Không cho old operation retire version mà operation mới đang dùng.
- Audit người/automation khởi tạo operation.

Lock có TTL cần xử lý lease expiry và fencing token; chỉ có lock name không ngăn một worker cũ tiếp tục ghi state sau khi lock hết hạn.

## 9. Tạo và kiểm chứng credential mới trước khi phát hành rộng

Không nên phát hành một giá trị mới đến mọi consumer trước khi biết provider đã chấp nhận nó và profile/quyền phù hợp.

### 9.1. Bước validate độc lập

Tùy loại credential, có thể:

- Database: tạo connection test bằng identity/role mới, kiểm database/schema và quyền cần thiết.
- API token: gọi endpoint health hoặc một thao tác read-only có scope hẹp.
- Cloud identity/key: thực hiện một API operation an toàn, chỉ đọc và trong scope.
- SSH key: xác minh public key đã được cài ở đúng account/host test.
- TLS certificate: kiểm chain, SAN, validity, EKU và handshake test.
- Signing key: ký một payload test và xác minh bằng public key version mới.
- Encryption key: kiểm decrypt một fixture/test ciphertext theo quy trình được phê duyệt.

Không dùng thao tác production có side effect để thử credential nếu có thể chọn test endpoint/read-only operation.

### 9.2. Kiểm quyền của version mới

Credential mới phải có quyền đúng với mục đích:

- Không rộng hơn version cũ nếu không có quyết định thay đổi quyền.
- Không vô tình kế thừa quyền admin từ template/provider default.
- Có owner và expiry/lease nếu hỗ trợ.
- Gắn với environment và workload identity đúng.
- Có audit khi được sử dụng.

Rotation không nên là cơ hội âm thầm tăng quyền. Nếu cần đổi quyền, ghi thành policy change riêng hoặc một quyết định được phê duyệt.

### 9.3. Không log giá trị khi validate

Test kết nối chỉ cần ghi:

~~~json
{
  "operation_id": "rot-orders-2026-11",
  "credential_version_ref": "v12",
  "validation": "passed",
  "test_type": "database_read_only",
  "reason_code": null,
  "correlation_id": "trace-rot-12"
}
~~~

Đây là metadata minh họa. Không in password, Authorization header hoặc connection string để chứng minh test đã chạy.

## 10. Cập nhật ứng dụng để nhận version mới

Secret manager có thể công bố version mới, nhưng ứng dụng cần một cơ chế **refresh**. Mỗi delivery mode có hành vi khác nhau; controller không nên giả định ghi file hoặc đổi environment là process đã nhận giá trị.

### 10.1. Các cách phân phối

| Delivery mode | Cách consumer nhận thay đổi | Điểm cần kiểm |
| --- | --- | --- |
| SDK/API trực tiếp | Poll/watch hoặc đọc lại trước khi tạo kết nối | Cache, TTL, refresh error và atomic update |
| Environment variable | Thường chỉ được đọc lúc process start | Cần restart/redeploy hoặc cơ chế riêng |
| File/volume mount | Runtime/agent cập nhật file hoặc symlink | App có watch/reopen file không; update atomic không |
| CSI/secret sync | Driver/controller cập nhật mounted content | Refresh interval, propagation delay và app reload |
| Sidecar/agent | Agent nhận version mới và báo/ghi cho app | Local socket/file permissions, health và acknowledgement |
| Dynamic lease | App renew hoặc lấy lease mới | Lease expiry, credential replacement và disconnect |
| Service mesh | Proxy/agent cập nhật identity/certificate | Proxy reload, trust bundle và connection draining |

### 10.2. Environment variable không tự thay đổi trong process

Nếu container được tạo với DB_PASSWORD, giá trị trong environment của process thường không đổi chỉ vì secret manager đã cập nhật. Một Pod mới có thể nhận value mới khi được tạo lại, trong khi Pod cũ vẫn giữ value cũ.

Vì vậy:

- Dùng rollout/restart có kiểm soát nếu app chỉ đọc env lúc startup.
- Đợi readiness và health check trước khi loại replica cũ.
- Không restart toàn bộ service cùng lúc nếu không cần.
- Không in environment để chứng minh version đã đổi.
- Ghi version reference hoặc generation metadata riêng nếu cần quan sát.

### 10.3. File mount và atomic reload

Với file-based secret delivery, một ứng dụng có thể:

1. Theo dõi directory hoặc signal từ agent.
2. Đọc file mới vào buffer riêng.
3. Kiểm định format, version và khả năng sử dụng.
4. Tạo client/connection config mới.
5. Chuyển traffic sang config mới.
6. Đóng resource cũ sau khi hoàn tất hoặc hết grace period.

Không nên đọc file đang được ghi dở. Agent có thể dùng atomic rename/symlink switch hoặc cơ chế snapshot được tài liệu hóa. Ứng dụng cần xử lý file watch events có thể bị gộp, lặp hoặc mất; kiểm tra version thực tế sau khi đọc.

### 10.4. Refresh qua SDK

Một SDK có thể cung cấp callback hoặc refresh loop. Cần:

- Refresh trước khi credential hết hạn.
- Single-flight để nhiều thread không cùng lấy version mới.
- Backoff khi secret manager lỗi.
- Không thay credential hiện tại bằng response lỗi/rỗng.
- Xác thực cấu trúc và quyền của version mới trước khi swap.
- Bảo vệ cache khỏi process dump/log.
- Theo dõi last_successful_refresh và version reference.

Nếu refresh thất bại, behavior phụ thuộc loại credential và threat model. Có thể tiếp tục dùng version hiện tại trong grace period cho routine outage, nhưng không được dùng version đã bị revoke trong incident compromise.

## 11. Connection pool và session đang mở

Một trong những lỗi thường gặp là ứng dụng báo đã nhận secret mới nhưng các connection hiện tại vẫn được tạo bằng credential cũ hoặc pool không được làm mới.

### 11.1. Credential được dùng ở thời điểm tạo connection

Với database password, connection pool thường xác thực khi mở connection. Sau khi connection đã được thiết lập, việc đổi password ở database không nhất thiết đóng session đang tồn tại. Tuy nhiên, connection mới được mở từ pool có thể thất bại nếu pool vẫn giữ password cũ.

Do đó, rotation cần xem:

- Credential được đọc lúc process start hay lúc tạo connection?
- Pool có thể tạo pool mới song song không?
- Connection idle/max lifetime là bao lâu?
- Có transaction dài hoặc job đang chạy không?
- Có thể drain pool cũ mà không mất request không?
- Driver có cache auth token/credential không?

### 11.2. Blue-green connection pool

Một cách triển khai có thể:

1. Giữ pool cũ đang phục vụ.
2. Đọc credential version mới.
3. Tạo pool mới và mở connection kiểm tra.
4. Xác minh quyền đọc/ghi cần thiết.
5. Chuyển request mới sang pool mới.
6. Drain pool cũ sau khi transaction hoàn tất.
7. Đóng connection cũ và báo consumer verified.

Nếu ứng dụng không hỗ trợ hai pool, có thể cần restart rolling hoặc maintenance window. Không giả định thay password tại secret store tự làm pool thay credential.

### 11.3. Phân biệt session cũ và xác thực mới

Một query thành công qua connection cũ không chứng minh credential mới hoạt động. Để xác minh:

- Tạo **connection mới** sau khi cập nhật.
- Kiểm principal/role mà database xác thực.
- Thực hiện một thao tác read-only hoặc probe an toàn.
- Ghi version/reference mà consumer đã nạp.
- Xác nhận pool cũ đã drain nếu mục tiêu là không còn session cũ.

Provider audit có thể cho biết principal nào xác thực, nhưng cần đối chiếu với operation/consumer identity. Không ghi password vào query hoặc log.

## 12. Rotation database credential

Database credential thường gắn với user, role, connection pool, migration job và batch process. Chiến lược tốt phụ thuộc database engine, quyền tạo nhiều login, replication và khả năng quản lý user/role.

### 12.1. Hai database user với role dùng chung

Nếu database hỗ trợ, có thể tạo hai login riêng nhưng cấp cùng quyền qua group role:

~~~sql
-- Ví dụ khái niệm PostgreSQL; password được cấp riêng qua secret manager.
CREATE ROLE orders_app_role NOLOGIN;
GRANT CONNECT ON DATABASE orders TO orders_app_role;
GRANT USAGE ON SCHEMA app TO orders_app_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO orders_app_role;

CREATE ROLE orders_app_v2 LOGIN;
GRANT orders_app_role TO orders_app_v2;
~~~

Đây là ví dụ quyền tối thiểu cần điều chỉnh theo ứng dụng, default privileges, sequence, function và schema thực tế. Không đưa password vào SQL script lưu trong repository. Secret manager cấp credential cho login mới; sau khi mọi consumer chuyển, disable login cũ.

### 12.2. Trình tự database rotation

1. Xác định database, user cũ, role, mọi consumer và pool.
2. Kiểm database hỗ trợ nhiều login/credential.
3. Tạo user/credential mới với quyền tương đương tối thiểu.
4. Lưu secret version mới và validate bằng connection test.
5. Cập nhật consumer theo cohort.
6. Mở connection mới bằng login mới và kiểm quyền cần thiết.
7. Drain connection cũ và xác minh mọi batch/job.
8. Disable/revoke login cũ.
9. Thử xác thực bằng credential cũ phải thất bại.
10. Cập nhật catalog, audit và inventory.

### 12.3. Tránh cấp quyền quá mức trong lúc tạo user mới

Khi copy role từ user cũ, có thể vô tình mang theo quyền không còn cần. Nên dùng group role được duyệt hoặc policy template để cấp đúng scope. Nếu rotation đi kèm quyền mới, tách thành change được review để dễ audit.

### 12.4. Khi chỉ có một database user

Nếu database hoặc managed service không cho dual login:

- Kiểm tra cơ chế native rotation/overlap của provider.
- Xác định password change có hiệu lực ngay với connection mới hay cả session hiện hữu.
- Chuẩn bị pool refresh/reconnect.
- Chọn maintenance window nếu không thể chuyển không gián đoạn.
- Thực hiện change và update consumer theo thứ tự được thử nghiệm.
- Có đường phục hồi theo semantics của database; không giả định có thể khôi phục password cũ.

## 13. Rotation API key, OAuth client secret và cloud access key

Các credential này thường có provider-side key identifier hoặc audit telemetry, giúp xác minh consumer đã chuyển.

### 13.1. API key dual-active

Nếu provider hỗ trợ hai key:

1. Tạo key mới với scope tương đương hoặc hẹp hơn.
2. Lưu key mới trong secret manager.
3. Cập nhật consumer theo cohort.
4. Dùng provider usage/audit để quan sát key ID mới.
5. Xác minh tất cả client đã dùng key mới trong khoảng thời gian phù hợp.
6. Disable key cũ.
7. Kiểm request dùng key cũ bị từ chối.

Không ghi API key vào log để phân biệt; dùng key ID/reference không mang giá trị xác thực.

### 13.2. OAuth client secret

Provider có thể hỗ trợ nhiều client secrets hoặc yêu cầu tạo một client credential mới. Cần phân biệt:

- Client secret dùng để lấy access token.
- Access token đã được cấp và đang còn hiệu lực.
- Refresh token/session có thể tiếp tục cấp access token.
- Consumer instances có thể cache client secret hoặc token.

Sau khi thay client secret, không phải access token cũ tự hết hiệu lực. Nếu sự cố compromise, cần xem xét revoke grant/session/token theo semantics của issuer. Khi xác minh, kiểm token mới được cấp bởi client credential mới và consumer thực sự dùng token đó.

### 13.3. Cloud access key

Khi chuyển static access key:

- Tạo key mới cho principal đúng scope.
- Cập nhật mọi CI job, function, VM, cluster và DR region.
- Quan sát provider audit theo access key ID/principal.
- Disable key cũ sau khi không còn usage hợp lệ.
- Kiểm key cũ bị từ chối và không có workload nào còn retry bằng key cũ.

Nếu có thể, dùng rotation như bước chuyển sang workload identity federation để loại bỏ static key dài hạn.

### 13.4. SSH key

SSH rotation thường dùng public key overlap:

1. Tạo keypair mới ở nơi bảo vệ private key.
2. Thêm public key mới vào authorized set đúng account/host.
3. Cập nhật client, automation, bastion và scheduled jobs.
4. Xác minh login bằng key mới từ các consumer được phép.
5. Loại public key cũ.
6. Kiểm key cũ bị từ chối.

Không gửi private key qua chat hoặc ticket để “cài giúp”. Nếu private key đã bị lộ, loại public key cũ ngay theo incident policy và phát keypair mới.

## 14. Rotation signing key và encryption key

Key dùng để ký hoặc mã hóa có lifecycle khác password. Cần quản lý cả producer, verifier, ciphertext và dữ liệu đã được tạo bằng version cũ.

### 14.1. Signing key: verifier phải tin key mới trước

Khi thay signing key:

1. Tạo key version mới trong KMS/HSM hoặc boundary được bảo vệ.
2. Phân phối public key/JWK mới tới verifier.
3. Verifier chấp nhận key ID mới và có thể tạm thời giữ public key cũ.
4. Producer chuyển sang ký bằng key mới.
5. Quan sát token/artifact mới có key ID mới.
6. Chờ token/artifact cũ hết hạn hoặc xử lý theo policy.
7. Loại public key cũ khỏi trust set khi không còn dữ liệu hợp lệ phụ thuộc.

Không xóa public key cũ ngay khi producer đã chuyển nếu verifier vẫn cần xác minh token hợp lệ đã ký trước đó. Nếu private signing key cũ bị compromise, phải đánh giá token/artifact đã ký và có thể cần revoke/reject sớm.

### 14.2. Encryption key: rewrap khác re-encrypt

Với envelope encryption, data key mã hóa dữ liệu; key-encryption key (KEK) bảo vệ data key. Rotation KEK có thể chỉ cần **rewrap** data keys nếu kiến trúc hỗ trợ, không nhất thiết giải mã và mã hóa lại toàn bộ payload.

| Hành động | Thay đổi | Bằng chứng |
| --- | --- | --- |
| KEK rotation + rewrap | Data keys được bọc lại bằng KEK mới | Metadata version của wrapped key và decrypt test |
| Data key rotation | Dữ liệu được mã hóa lại bằng data key mới | Migration coverage và decrypt/read validation |
| Algorithm migration | Thay thuật toán/format | Consumer tương thích và dữ liệu đã chuyển |

Không xóa key cũ trước khi mọi ciphertext/wrapped data key cần đọc đã được chuyển hoặc có kế hoạch archive/restore rõ. Với dữ liệu lâu dài, inventory ciphertext và key version là bắt buộc.

### 14.3. Signing/encryption key có thể cần dual control

Thao tác tạo key, đổi policy, export, ký, decrypt và destroy nên có quyền tách biệt theo risk. Rotation tự động không có nghĩa controller được phép thay đổi mọi key trong mọi environment.

## 15. Dynamic secrets và lease rotation

Dynamic credential được tạo theo yêu cầu và thường gắn với lease ID, TTL, owner và policy. Việc chuyển lease cũng cần consumer update và verification.

### 15.1. Lease lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> issued
    issued --> delivered
    delivered --> active
    active --> renewal_due
    renewal_due --> renewed
    renewed --> active
    active --> replacement_requested
    replacement_requested --> new_lease_active
    new_lease_active --> old_lease_revoked
    old_lease_revoked --> completed
    active --> expired
    active --> revoked
~~~

Một lease renewal có thể kéo dài cùng credential, còn replacement tạo credential/lease mới. Cần biết provider thực hiện hành vi nào.

### 15.2. Consumer phải quản lý lease expiry

Ứng dụng cần:

- Theo dõi lease expiry và renewal deadline.
- Renew đủ sớm để xử lý retry/provider outage.
- Không renew sau khi owner/workload bị thu hồi.
- Tạo kết nối mới bằng lease mới trước khi lease cũ hết hạn nếu có overlap.
- Đóng connection/session dùng lease cũ theo semantics.
- Báo trạng thái khi renewal bị từ chối hoặc lease revoked.

### 15.3. Không để lease dài hơn identity cần thiết

TTL cần phù hợp với workload, task duration và khả năng renew. Một batch job dài có thể cần lease đủ dài hoặc renewal loop; một tác vụ ngắn không cần credential tồn tại cả ngày. Không dùng TTL ngắn đến mức mọi workload phụ thuộc control plane liên tục mà không có resilience.

### 15.4. Revocation khi workload kết thúc

Khi job/Pod kết thúc hoặc identity bị disable, controller có thể revoke lease. Cần xử lý race condition: job có thể đang hoàn tất transaction hoặc cleanup. Policy phải xác định khi nào graceful shutdown được phép và khi nào revoke ngay vì compromise.

## 16. Xác minh consumer đã nhận version mới

Đây là bước quyết định của rotation. **Secret manager cho biết version nào được lưu hoặc phát hành; consumer verification phải cho biết process nào đã nạp và sử dụng version mới.**

### 16.1. Bốn mức bằng chứng

| Mức | Bằng chứng | Điều chứng minh | Giới hạn |
| --- | --- | --- | --- |
| 1. Published | Secret store có version mới | Version đã tồn tại/có thể đọc | Không chứng minh consumer đã đọc |
| 2. Delivered | Agent/CSI/SDK báo đã chuyển version | Kênh phân phối đã gửi tới target | Không chứng minh process đã nạp |
| 3. Loaded | Process/agent xác nhận generation/version đã nạp | Runtime đã cập nhật cấu hình | Không nhất thiết chứng minh request thật dùng version đó |
| 4. Used and verified | Consumer tạo kết nối/request mới và provider xác nhận credential/principal mới | Đường sử dụng thực tế đã chuyển | Cần telemetry/identity đủ phân biệt old và new |

Với rotation quan trọng, cần mức 4 cho mọi consumer bắt buộc; mức 2 hoặc 3 chỉ là trạng thái trung gian.

### 16.2. Vì sao một ACK đơn giản chưa đủ

Agent có thể báo file mới đã mount nhưng ứng dụng vẫn giữ config trong memory. Process có thể reload config nhưng connection pool vẫn dùng connection cũ. Một request health check có thể chạy qua cache hoặc session đã xác thực từ trước.

Vì vậy phải xác minh ở **đúng điểm mà credential được sử dụng**:

- Mở connection mới bằng credential mới.
- Thực hiện API request mới bằng key/token mới.
- Ký một payload test bằng key version mới và xác minh bằng public key tương ứng.
- Handshake TLS/mTLS mới với certificate version mới.
- Quan sát provider audit hoặc key ID/principal mới.

### 16.3. Consumer verification contract

Một consumer có thể báo:

~~~json
{
  "rotation_operation_id": "rot-orders-2026-11",
  "consumer_id": "orders-api-staging-pod-7",
  "binding_id": "sb-orders-db-staging",
  "loaded_version_ref": "v12",
  "last_successful_use": "2026-11-01T10:42:00Z",
  "verification_type": "new_database_connection",
  "verification_result": "passed",
  "correlation_id": "trace-rot-12"
}
~~~

Đây là metadata minh họa. Consumer report phải được xác thực bằng workload identity; không chấp nhận một client tùy ý tự khai rằng nó đã dùng version mới. Nếu có thể, đối chiếu với provider-side audit hoặc key ID.

### 16.4. Không gửi fingerprint của secret value

Không cần hash password/token rồi gửi về control plane để xác minh. Hash giá trị entropy thấp có thể bị dò, và vẫn tạo một định danh liên kết bí mật. Dùng version reference, key ID, principal, lease ID hoặc provider-issued identifier không mang quyền xác thực.

### 16.5. Verification freshness

Một consumer từng dùng version mới hôm qua có thể đã restart và quay lại config cũ hôm nay. Bằng chứng cần gắn:

- Consumer instance identity/generation.
- Rotation operation/version.
- Timestamp.
- Verification type/result.
- Workload deployment revision hoặc runtime generation khi phù hợp.
- Provider-side evidence nếu có.

Verification phải đủ mới để hỗ trợ quyết định retire old version. Với batch job chạy hàng tuần, cần tính lịch thực thi hoặc khởi chạy test có kiểm soát thay vì suy ra từ việc chưa thấy old usage trong vài phút.

## 17. Xác minh theo loại credential

Mỗi loại credential cần bằng chứng phù hợp với cách provider xác thực.

### 17.1. Database password

**Bằng chứng mạnh:**

- Consumer tạo connection mới sau khi cập nhật.
- Database audit/connection metadata xác định principal mới nếu rotation dùng user mới.
- Query read-only hoặc health check đạt qua connection mới.
- Pool cũ đã drain hoặc không còn được dùng.

Nếu password thay trên cùng một database user, provider có thể không cho biết password version nào đã được dùng sau khi xác thực. Khi đó cần phối hợp bằng chứng từ runtime generation, thời điểm mở connection mới và kết quả xác thực; không khẳng định chỉ từ principal name.

### 17.2. API key

- Provider có key ID riêng cho mỗi key.
- Usage telemetry cho thấy key ID mới nhận request thành công.
- Mọi consumer trong inventory có request/ACK mới.
- Key cũ bị disable và test request bằng key cũ bị từ chối.

Không ghi raw key vào telemetry; key ID không có quyền xác thực mới là định danh phù hợp.

### 17.3. OAuth client secret và access token

- Consumer lấy access token mới sau khi thay client credential.
- Token issuer/audience/scope phù hợp.
- Resource server nhận request thành công từ token mới.
- Client instance nào còn cache token/refresh token được kiểm soát.
- Nếu compromise, revoke grant/session/token cũ theo semantics.

Một access token còn hiệu lực không chứng minh client secret cũ vẫn đang được dùng; cần phân biệt thời điểm cấp token và client credential version.

### 17.4. Cloud access key

- Workload dùng access key ID/principal mới.
- Cloud audit ghi thao tác thành công từ identity mới.
- Mọi region, CI job, function và DR workload đã chuyển.
- Key cũ bị disable, request dùng key cũ thất bại.

### 17.5. TLS/mTLS certificate

- Endpoint trình certificate fingerprint/serial mới.
- SAN, issuer, EKU và validity đúng.
- Client handshake thành công và kiểm trust.
- Mọi replica, ingress, region và peer cần thiết đã nhận trust/certificate mới.
- Certificate/key cũ không còn được trình bày theo policy.

### 17.6. Signing key

- Producer ký payload test bằng key ID/version mới.
- Verifier chấp nhận signature với public key mới.
- Token/artifact mới mang key ID đúng.
- Verifier vẫn xử lý dữ liệu hợp lệ được ký bằng key cũ trong thời gian cho phép.
- Sau deadline, key cũ bị loại khỏi signing path; public verification key được giữ hoặc retire theo retention.

### 17.7. Dynamic lease

- Consumer có lease ID mới và expiry hợp lệ.
- Consumer tạo kết nối/request mới với lease mới.
- Lease cũ được revoke/expire theo kế hoạch.
- Không còn connection/session phụ thuộc lease cũ ngoài grace period.

## 18. Rollout theo cohort, canary và xác minh toàn bộ fleet

Không phải lúc nào cũng nên cập nhật mọi consumer cùng lúc. Rollout theo cohort giúp phát hiện vấn đề ở phạm vi nhỏ và giới hạn impact.

### 18.1. Chọn cohort

Có thể chia theo:

- Development → staging → production.
- Region/zone.
- Replica group hoặc deployment.
- Consumer criticality.
- Loại delivery mode.
- Service owner/team.
- Batch/scheduled workloads theo lịch.

Không để canary duy nhất là một instance có cấu hình khác biệt hoàn toàn với production; nó phải đại diện cho đường sử dụng thực.

### 18.2. Điều kiện tiến tới cohort tiếp theo

- Credential mới đã validate.
- Canary đã load và dùng version mới.
- Health/readiness đạt.
- Error rate, auth failure và latency trong giới hạn.
- Không có consumer ngoài dự kiến bị ảnh hưởng.
- Owner/automation ghi nhận kết quả.

Nếu điều kiện không đạt, dừng rollout và giữ trạng thái partial/blocked. Không tiếp tục chỉ vì lịch rotation đã tới hạn.

### 18.3. Fleet verification

Để đóng rotation, lập tập consumer bắt buộc và kiểm từng instance/job:

| Consumer | Owner | Loaded version | Last successful use | State |
| --- | --- | --- | --- | --- |
| orders-api pod-1 | orders-team | v12 | recent | verified |
| orders-api pod-2 | orders-team | v12 | recent | verified |
| orders-api pod-3 | orders-team | v11 | old | pending |
| nightly-reconcile | finance-platform | unknown | not run | scheduled |

Bảng dùng dữ liệu giả. Consumer không hoạt động gần đây phải có lịch test/đánh thức phù hợp. Không đánh dấu verified chỉ vì process không báo lỗi.

### 18.4. Autoscaling và instance churn

Trong lúc rotation, autoscaler có thể tạo Pod/VM mới hoặc scale-to-zero rồi khởi động lại. Cần bảo đảm:

- Instance mới mặc định lấy current version.
- Instance cũ không thể tiếp tục đọc old version sau cutoff.
- Template/manifest không pin một version cũ ngoài chủ ý.
- Init container/sidecar không cache vô hạn.
- HPA/rollout không tạo thêm consumer ngoài inventory.
- Instance identity/generation được ghi để đối chiếu.

### 18.5. Batch và consumer ít hoạt động

Với cron job hàng tuần/tháng, không thể đợi lần chạy tự nhiên nếu overlap window ngắn hơn lịch. Có thể:

- Trigger một verification run an toàn.
- Cập nhật credential reference trước lần chạy kế tiếp.
- Kiểm bằng dry-run hoặc test endpoint có scope hẹp.
- Tạm dừng/revoke job cũ theo owner.
- Đưa consumer vào exception có deadline rõ.

Không xem “không có usage” là bằng chứng đã chuyển; nó có thể chỉ chưa tới lịch chạy.

## 19. Retire và thu hồi version cũ

Sau khi tất cả consumer cần thiết verified, cần dừng việc phát hành old version và thu hồi ở provider. Đây là một hành động riêng, có authorization và bằng chứng.

### 19.1. Điều kiện trước khi revoke routine

- Consumer inventory đủ coverage và có owner.
- Consumer bắt buộc đã verified bằng version mới.
- Batch/DR/external integrations đã xử lý.
- Provider usage không còn old credential trong khoảng quan sát phù hợp.
- Old version không còn được cấp cho consumer mới.
- Overlap deadline và approval được đáp ứng.
- Có phương án phục hồi nếu revoke tạo impact ngoài dự kiến.

### 19.2. Revoke và kiểm tra bị từ chối

Sau khi revoke:

1. Provider xác nhận old credential disabled/revoked.
2. Một test được phép chứng minh old credential không còn xác thực.
3. Consumer health và error rate vẫn đạt.
4. Provider audit không ghi nhận old credential tiếp tục được sử dụng.
5. Secret manager/IDP đánh dấu version cũ retired/revoked.
6. Inventory và catalog đồng bộ.

Không thử credential cũ bằng cách in nó ra terminal hoặc log. Test phải dùng cơ chế test an toàn trong boundary được phê duyệt.

### 19.3. Xóa version không phải bước duy nhất

Secret store có thể giữ version cũ theo retention, backup hoặc recovery policy. Trạng thái revoked có nghĩa provider không còn chấp nhận credential; trạng thái deleted/destroyed là một quyết định lưu trữ khác. Không xóa metadata/audit cần cho truy vết.

### 19.4. Old usage xuất hiện sau revoke

Nếu provider audit cho thấy old credential tiếp tục được sử dụng:

- Dừng đóng rotation và xác định source/consumer.
- Kiểm tra cache, job, region, replica hoặc external partner bị bỏ sót.
- Xác minh event timestamp và semantics provider.
- Thu hồi lại/disable nếu provider cho phép và incident policy yêu cầu.
- Cập nhật consumer graph và thông báo owner.
- Không cấp lại old credential chỉ để khôi phục routine operation nếu chưa đánh giá compromise.

## 20. Rollback khi một phần consumer không chuyển được

Rollback không đơn giản là khôi phục secret value cũ. Trong một rotation, có thể một số consumer đã dùng version mới, một số vẫn dùng version cũ, và provider đã thay đổi trạng thái credential. Phải rollback theo **provider semantics và trạng thái thực tế của từng consumer**.

### 20.1. Phân loại tình huống

| Tình huống | Hướng xử lý |
| --- | --- |
| New credential chưa được publish | Hủy/disable credential mới nếu an toàn; giữ old |
| New credential đã publish nhưng chưa rollout | Giữ old active, sửa lỗi rollout hoặc hủy operation |
| Một số consumer đã chuyển | Giữ overlap có deadline; hoàn tất hoặc chuyển ngược theo kế hoạch |
| Consumer đã chuyển nhưng provider new credential lỗi | Kiểm provider state; cấp credential thay thế hoặc recovery path |
| Old credential đã revoked | Không giả định có thể khôi phục; tạo credential mới và rollout lại |
| Old credential bị nghi compromise | Không rollback về old value; xử lý như incident |

### 20.2. Rollback routine khi old credential còn an toàn

Nếu chưa có dấu hiệu compromise và provider còn chấp nhận old version:

1. Dừng rollout mới.
2. Xác định consumer nào đã chuyển và consumer nào chưa.
3. Đánh giá vì sao new credential không hoạt động.
4. Nếu cần, chuyển consumer đã cập nhật về old version theo một operation riêng có audit.
5. Xác minh connection/request bằng old credential.
6. Giữ hoặc revoke new credential theo policy.
7. Sửa nguyên nhân và lên lịch rotation lại.

Rollback phải có owner và thời hạn. Không để old credential tồn tại vô thời hạn chỉ vì rotation thất bại.

### 20.3. Nếu old credential đã bị revoke

Không bật lại old credential chỉ để tiết kiệm thời gian. Tạo version mới khác, validate và rollout theo state machine. Nếu provider không thể cấp nhanh, dùng DR/maintenance plan đã duyệt. Trường hợp này có thể cần incident status vì service đang bị ảnh hưởng.

### 20.4. Không rollback state bằng cách sửa database thủ công

Workflow history, secret manager version và provider credential state phải nhất quán. Nếu state machine ghi completed nhưng provider chưa revoke, cần reconciliation/compensating action; không sửa status thành partial mà bỏ qua audit. Ghi rõ:

- State trước và sau.
- Operation nào đã thực sự xảy ra.
- Provider reference và consumer evidence.
- Ai phê duyệt recovery.
- Những hành động bù trừ còn lại.

## 21. Emergency rotation khi nghi credential bị compromise

Emergency rotation khác routine rotation. Khi credential có thể đang bị attacker sử dụng, overlap kéo dài để bảo vệ availability có thể duy trì chính đường truy cập trái phép.

### 21.1. Mục tiêu và ưu tiên

1. Chặn hoặc giới hạn khả năng sử dụng credential bị ảnh hưởng.
2. Thu hồi session/lease/key/permission liên quan khi cần.
3. Cấp credential/key mới trong boundary sạch.
4. Cập nhật consumer quan trọng và xác minh.
5. Điều tra hoạt động đã xảy ra và phạm vi truy cập.
6. Xử lý bản sao ở log, Git, artifact, cache và backup theo incident policy.

### 21.2. Khi nào không nên giữ overlap thông thường

- Bearer token có thể đang được sử dụng trái phép.
- Cloud key có quyền rộng hoặc hoạt động bất thường.
- Private key/signing key bị lộ.
- Database credential có thể bị truy cập từ bên ngoài.
- Workload identity/agent bị compromise.
- Provider xác nhận credential bị đánh cắp hoặc cần revoke ngay.

Incident commander/security owner quyết định mức gián đoạn chấp nhận được. Developer không tự gia hạn overlap cho một credential đang bị nghi compromise.

### 21.3. Emergency state machine

~~~mermaid
flowchart TD
    A[Suspected compromise] --> B[Declare incident and scope]
    B --> C[Contain old credential]
    C --> D[Disable sessions / revoke / restrict]
    D --> E[Create replacement in trusted boundary]
    E --> F[Update critical consumers]
    F --> G[Verify new authentication and service health]
    G --> H[Search for remaining old usage]
    H --> I[Investigate activity and copies]
    I --> J[Close incident actions and improve controls]
~~~

Có thể cần revoke trước khi mọi consumer đã chuyển. Khi đó trạng thái phải thể hiện degraded/blocked và có owner phục hồi; không giả vờ rotation đã hoàn tất.

### 21.4. Xử lý token đã phát hành từ client secret

Nếu client secret bị lộ, thay client secret không nhất thiết vô hiệu hóa access token đã phát hành. Cần xem:

- Token TTL và audience/scope.
- Refresh token/grant/session.
- Khả năng revoke token hoặc disable client.
- Resource server có kiểm introspection/revocation hay không.
- Token có thể được cache hoặc copy ở đâu.

Emergency response phải theo semantics của identity provider, không chỉ thay một field trong secret manager.

## 22. Những failure mode thường gặp trong rotation

### 22.1. Secret manager outage

- Không ghi đè current version bằng response lỗi hoặc rỗng.
- Giữ state reconciling và retry có backoff.
- Theo dõi thời gian còn lại của credential cũ.
- Không tự xuất credential từ backup plaintext để bypass control plane.
- Kích hoạt DR/failover đã thử nghiệm nếu cần.
- Không thu hồi old version khi new version chưa được validate, trừ emergency policy.

### 22.2. Provider API timeout sau khi đổi password

Provider có thể đã thay password nhưng response bị mất. Không lặp lại thao tác đổi password mù quáng. Tra provider state, thử xác thực bằng credential candidate qua test path an toàn, và reconcile operation. Nếu không thể xác định, đánh dấu unknown và kích hoạt recovery owner.

### 22.3. Consumer không reload

Kiểm:

- Process có đọc file/env lúc startup hay không.
- Sidecar/CSI/agent có cập nhật đúng path/version không.
- File watcher có nhận event hoặc symlink switch không.
- Application có giữ config trong singleton/cache không.
- Connection pool có cần recreate/drain không.
- Readiness probe có kiểm đường kết nối mới không.

Không restart toàn fleet ngay nếu chưa biết nguyên nhân và mức ảnh hưởng. Dùng cohort và quan sát.

### 22.4. Consumer không còn owner

Nếu owner đã rời nhóm hoặc service bị bỏ quên:

- Tìm owner qua catalog/repo/deployment metadata.
- Gán tạm platform/security owner để đánh giá.
- Xác định có traffic hoặc job schedule còn dùng không.
- Tạo deadline cho owner mới hoặc retire resource.
- Nếu credential có nguy cơ compromise, ưu tiên containment theo incident policy.

### 22.5. Consumer không hoạt động trong cửa sổ quan sát

Một batch job tháng có thể không tạo request trong overlap window. Để chứng minh đã chuyển:

- Trigger một lần chạy kiểm soát nếu an toàn.
- Cập nhật config và xác minh ở môi trường test tương đương.
- Dùng provider audit theo principal/key ID nếu có.
- Đặt deadline cho lần chạy thực tế trước khi retire old.
- Ghi exception có owner và risk acceptance.

Không kết luận consumer đã chuyển chỉ từ việc không thấy old usage.

### 22.6. Clock skew và TTL

Token/lease có thể hết hạn sớm hơn hoặc muộn hơn dự kiến nếu đồng hồ lệch. Cần đồng bộ thời gian, tính renewal buffer, xử lý expiry theo clock đáng tin và tránh retry quá sát NotAfter.

## 23. Bảo vệ rotation controller và quyền tự phục vụ

Rotation controller có thể tạo, publish và revoke credential. Nó là thành phần đặc quyền, nên cần tách quyền và giới hạn blast radius.

### 23.1. Phân tách quyền

| Action | Principal phù hợp |
| --- | --- |
| Request rotation | Service owner hoặc automation được phép |
| Approve sensitive rotation | Owner/security approver theo policy |
| Create credential | Rotation worker với scope binding cụ thể |
| Update consumer | Deployment/runtime controller |
| Verify consumer | Workload identity hoặc trusted verifier |
| Revoke old version | Rotation controller sau điều kiện verified; emergency authority riêng |
| Change rotation policy | Platform/security policy owner |
| View status | Developer/owner/operator theo scope |

Không cấp một service account quyền rotate mọi secret production nếu mỗi worker có thể được giới hạn theo binding, environment và purpose.

### 23.2. Không để caller chọn old/new reference tùy ý

API cần kiểm binding ownership và state hiện tại. Caller không được yêu cầu revoke một version bất kỳ chỉ bằng cách gửi version ID. Policy phải xác định:

- Version nào đang current/old.
- Version nào thuộc operation hiện tại.
- Consumer scope.
- Approval và overlap deadline.
- Transition nào được phép.

### 23.3. Approval và break-glass

Routine rotation có thể tự động nếu profile/policy cho phép. Các action rủi ro cao như revoke production key, rotate signing key hoặc đổi trust domain có thể cần approval/dual control.

Break-glass cần:

- Principal và scope rõ.
- Lý do/incident ID.
- Thời hạn.
- Audit.
- Hành động được phép và hậu kiểm.

Không dùng break-glass làm cách xử lý thường ngày cho consumer không reload.

### 23.4. Bảo vệ dữ liệu trong workflow

Rotation workflow chỉ lưu:

- Binding ID và operation ID.
- Old/new version references.
- Consumer list/status.
- Approval/policy version.
- Deadline, retry và reason code.
- Verification evidence metadata.

Không lưu plaintext credential, private key, provider raw response hoặc credential-bearing URL trong workflow history, task output, retry queue hay notification.

## 24. Metrics, SLI/SLO và vận hành rotation

Một dashboard chỉ đếm số lần tạo secret version không thể cho biết rotation có thành công. Đo outcome theo consumer và việc old credential thực sự bị thu hồi.

### 24.1. Chỉ số gợi ý

| Chỉ số | Định nghĩa |
| --- | --- |
| Rotation completion rate | Tỷ lệ operation hoàn tất đủ consumer verification và old credential retirement |
| Consumer verification coverage | Consumer bắt buộc có bằng chứng version mới / tổng consumer trong scope |
| Time to verified rotation | Thời gian từ request tới consumer cuối cùng verified |
| Overlap duration | Thời gian hai credential cùng active |
| Old credential usage after cutoff | Số lần sử dụng old credential sau thời điểm yêu cầu ngừng |
| Rotation failure rate | Tỷ lệ operation blocked/failed/unknown |
| Reconciliation backlog | Operation ở unknown/reconciling quá ngưỡng |
| Consumer discovery coverage | Consumer đã có owner và delivery/verification metadata |
| Emergency rotation time | Thời gian containment và chuyển consumer theo severity |
| Stale credential count | Credential còn active nhưng owner/consumer không rõ |

### 24.2. Phân biệt success rate với issue rate

Một operation tạo credential mới thành công nhưng không cập nhật được consumer là **không hoàn tất**. SLI nên dùng mẫu số là rotation đủ điều kiện đã bắt đầu và định nghĩa success bao gồm:

- Consumer coverage đạt.
- Version mới được dùng thực tế.
- Old version đã bị retire/revoke theo policy.
- Inventory/catalog/audit đồng bộ.

Các case bị hủy theo change request hoặc bị policy deny cần được phân loại riêng, không tùy tiện tính vào thành công.

### 24.3. SLO theo loại credential và criticality

Không áp một SLO giống nhau cho mọi credential:

- Database production có thể yêu cầu chuyển đổi không gián đoạn.
- API key đối tác phụ thuộc cửa sổ phối hợp bên ngoài.
- Signing key có verifier rollout và token lifetime.
- Dynamic lease có TTL ngắn và yêu cầu refresh tự động.
- Emergency rotation ưu tiên containment hơn availability.

Đặt baseline theo loại credential, environment, số consumer và khả năng provider; công bố exception và cách tính.

### 24.4. Dashboard cần hiển thị

- Rotation operations theo phase.
- Consumer verified/pending/failed/unknown.
- Overlap deadline sắp tới.
- Old usage sau cutoff.
- Credential/version sắp hết hạn.
- Provider/secret manager error và retry backlog.
- Owner của consumer chưa chuyển.
- Emergency rotation đang mở.

Không đưa secret value, password hash hoặc token fingerprint vào metric labels.

## 25. Tình huống A: xoay vòng database credential cho nhiều replica

### 25.1. Bối cảnh

orders-api staging có sáu Pod và một nightly reconciliation job cùng dùng database login. Secret manager lưu binding database-write. Ứng dụng đọc credential khi khởi động và dùng connection pool. Database hỗ trợ hai login cùng được cấp group role.

### 25.2. Consumer inventory

| Consumer | Delivery mode | Refresh behavior | Verification |
| --- | --- | --- | --- |
| orders-api Pod 1–6 | Secret file/agent | App reload và tạo pool mới | New DB connection và runtime generation |
| nightly-reconcile | Job environment | Đọc khi job start | Trigger test run hoặc lần chạy có kiểm soát |
| migration job | CI workload identity | Lấy credential lúc job start | Migration dry-run/read-only probe |
| DR cluster | CSI/secret integration | Có thể scale từ zero | Test trước khi chuyển traffic |

### 25.3. Thực hiện rotation

1. Tạo database login mới, gắn group role tối thiểu.
2. Tạo password mới và lưu dưới binding version mới.
3. Dùng test connection xác minh login mới và quyền cần thiết.
4. Publish version mới cho consumer.
5. Rollout một Pod canary, tạo pool mới và chạy query read-only.
6. Mở rộng tới các Pod còn lại; theo dõi auth failures và latency.
7. Trigger nightly job trong môi trường phù hợp hoặc cập nhật job để lần chạy tiếp theo dùng reference mới.
8. Kiểm DR cluster và migration pipeline.
9. Xác nhận pool cũ đã drain và không còn connection phụ thuộc login cũ.
10. Disable login cũ, kiểm credential cũ bị từ chối.
11. Cập nhật inventory/catalog và đóng operation.

### 25.4. Nếu nightly job chưa chạy

Không thể kết luận job đã chuyển chỉ vì không thấy old usage. Trigger một verification run an toàn hoặc giữ exception có owner/deadline. Nếu không thể xác minh trước overlap deadline, quyết định gia hạn overlap có phê duyệt hay disable job theo risk. Không để job cũ âm thầm dùng login cũ vô hạn.

### 25.5. Acceptance criteria

- Tất cả Pod đã tạo connection mới bằng login mới.
- Nightly/migration/DR consumers đã được xác minh.
- Database audit không còn old login usage trong cửa sổ phù hợp.
- Old login bị disable và test xác thực bằng credential cũ thất bại.
- Health, latency và error rate ổn định.
- Catalog thể hiện completed và có bằng chứng operation.

## 26. Tình huống B: API provider hỗ trợ hai API key

### 26.1. Bối cảnh

payments integration có một API key được dùng bởi orders-api, refund-worker và reconciliation job. Provider cho phép hai key active cùng lúc và cung cấp key ID trong usage audit.

### 26.2. Kế hoạch

1. Inventory ba consumer và xác định owner.
2. Tạo key mới với scope tương đương hoặc hẹp hơn.
3. Lưu key mới vào secret manager; workflow chỉ giữ key ID/reference.
4. Kiểm key mới bằng một request read-only hoặc sandbox operation.
5. Cập nhật orders-api canary và xác minh provider audit ghi key ID mới.
6. Rollout refund-worker và reconciliation job.
7. Theo dõi mọi consumer và request errors.
8. Kiểm key cũ không còn usage hợp lệ trong khoảng quan sát phù hợp.
9. Disable key cũ và xác minh request dùng key cũ bị từ chối.
10. Cập nhật catalog, owner và rotation evidence.

### 26.3. Bằng chứng và giới hạn

Provider key ID mới là bằng chứng tốt hơn việc consumer báo đã đọc secret version. Nhưng nếu provider audit bị trễ hoặc aggregate theo account, cần kết hợp runtime loaded-version report và request success. Không log raw API key để kiểm tra.

### 26.4. Nếu key cũ vẫn có usage

Xác định source theo provider audit, client version, IP/workload identity hoặc request metadata được phép. Có thể là một consumer bị bỏ quên, một bản deploy cũ hoặc traffic ngoài dự kiến. Không disable finding bằng cách loại source khỏi inventory mà chưa có owner và quyết định.

## 27. Tình huống C: OAuth client secret bị lộ và emergency rotation

### 27.1. Bối cảnh

Một client secret production có thể đã xuất hiện trong CI log. Client dùng nó để lấy access token, còn một số refresh token/session đang tồn tại. Security yêu cầu containment nhanh.

### 27.2. Phân tích

Thay client secret chỉ ngăn client tiếp tục dùng giá trị cũ để lấy token mới theo semantics của provider. Access token đã cấp có thể vẫn hợp lệ tới expiry; refresh token/grant có thể tiếp tục tạo access token. Cần xác định:

- Client ID và secret version bị ảnh hưởng.
- Access token TTL, audience và scope.
- Refresh token/session/grant có thể revoke hay không.
- Resource servers kiểm token bằng cách nào.
- CI jobs và production instances nào dùng client.
- Provider audit có thể chỉ ra lần cấp token theo client identity không.

### 27.3. Emergency response

1. Mở incident và hạn chế truy cập CI logs bị ảnh hưởng.
2. Disable/revoke client secret cũ theo provider API.
3. Nếu có nguy cơ lạm dụng, revoke refresh grant/session và access token theo khả năng.
4. Tạo client credential mới hoặc client identity mới nếu cần.
5. Cập nhật workload/CI qua secret manager hoặc workload identity.
6. Lấy token mới và xác minh resource request từ consumer.
7. Kiểm tra old client secret bị từ chối.
8. Điều tra token đã cấp và hoạt động đáng ngờ.
9. Xử lý log copies và sửa pipeline để không lộ token.

### 27.4. Tiêu chí hoàn tất

Credential cũ không còn cấp token; session/token cũ đã được xử lý theo policy; mọi consumer bắt buộc đã xác minh; không có CI job dùng secret cũ; incident ghi rõ phần nào không thể revoke ngay và thời điểm hết hiệu lực tự nhiên.

## 28. Tình huống D: signing key rotation với nhiều verifier

### 28.1. Bối cảnh

Một platform service ký JWT hoặc artifact attestation bằng signing key trong KMS. Nhiều API gateway, worker và verifier dùng public key set để xác minh chữ ký. Key cũ cần được thay theo policy.

### 28.2. Thứ tự đúng

1. Tạo key version mới trong KMS/HSM.
2. Publish public key mới và key ID tới verifier.
3. Kiểm tất cả verifier đã tải public key set mới.
4. Ký payload test bằng key mới; xác minh trên từng loại verifier.
5. Chuyển producer sang ký bằng key ID mới.
6. Theo dõi token/artifact mới và verifier success.
7. Giữ public key cũ trong thời gian cần xác minh token/artifact hợp lệ cũ.
8. Ngừng signing bằng key cũ.
9. Sau thời hạn và policy, loại public key cũ khỏi trust set.
10. Disable/destroy private key cũ theo retention và incident requirements.

### 28.3. Nếu private key cũ bị compromise

Không giữ public key cũ chỉ vì routine overlap nếu attacker có thể tạo chữ ký giả. Đánh giá token/artifact đã ký bằng key cũ, revoke/deny theo policy, thông báo consumer và thực hiện key rollover khẩn cấp. Có thể cần chấp nhận dữ liệu hợp lệ cũ không còn được xác minh.

## 29. Workshop: thiết kế rotation có bằng chứng

### 29.1. Bối cảnh

IDP có ba binding:

**A. orders-db-writer:** database password được dùng bởi API, cron job và DR cluster.

**B. payments-api-key:** key của đối tác hỗ trợ dual-active, usage audit có key ID.

**C. platform-signing-key:** signing key dùng bởi producer và nhiều verifier.

Đội platform hiện chỉ có dashboard secret version, chưa có consumer inventory hoặc verification contract. Một số ứng dụng chỉ đọc env lúc startup.

### 29.2. Nhiệm vụ A — lập consumer graph

Với từng binding, ghi:

- Consumer/instance/job/region.
- Owner và criticality.
- Delivery mode và refresh behavior.
- Lịch chạy, cache/connection pool.
- Bằng chứng có thể thu để xác minh.
- Consumer nào unknown và cần remediation.

### 29.3. Nhiệm vụ B — chọn chiến lược

Xác định:

- Có hỗ trợ dual credential hay không.
- Overlap window và deadline.
- Thứ tự tạo/publish/update/verify/revoke.
- Cohort và canary.
- Điều kiện dừng/rollback.
- Điều kiện emergency revoke.

### 29.4. Nhiệm vụ C — thiết kế verification contract

Điền ví dụ:

| Consumer | Loaded version proof | Used version proof | Revoke condition |
| --- | --- | --- | --- |
| orders-api Pod | Runtime generation | New DB connection/provider principal | All Pod verified, pool old drained |
| cron job | Job config/version ref | Controlled execution using new login | Job run verified or exception approved |
| payments worker | Loaded key ID | Provider audit with new key ID | No old key usage, old key rejected |
| signing producer | Active KMS key ID | Signature verifies with new public key | No old signing operation |
| verifier | Public key set version | New token/artifact accepted | Old token lifetime/policy satisfied |

### 29.5. Nhiệm vụ D — mô phỏng lỗi

Thử các trường hợp:

1. Provider tạo credential nhưng response timeout.
2. Hai rotation operation cùng chạy cho một binding.
3. Một Pod không reload file.
4. Cron job không chạy trong overlap window.
5. Old credential vẫn được sử dụng sau cutoff.
6. Secret manager outage khi còn ít thời gian trước expiry.
7. New credential được publish nhưng provider chưa chấp nhận.
8. Credential bị nghi compromise giữa lúc rollout.

Với mỗi trường hợp, ghi state machine, owner, hành động, bằng chứng và điều kiện đóng operation.

### 29.6. Mẫu rotation plan

~~~yaml
# Mẫu workshop, không phải cấu hình provider production.
rotation:
  operation_id: rot-orders-db-2026-11
  binding_id: orders-db-writer
  mode: routine
  old_version_ref: v11
  new_version_ref: v12
  overlap_deadline: "2026-11-01T12:00:00Z"
  consumers:
    required:
      - orders-api
      - nightly-reconcile
      - dr-cluster
  rollout:
    strategy: canary_then_cohorts
    require_runtime_verification: true
  verification:
    loaded_version_report: required
    new_authentication: required
    provider_audit: required_when_available
  retirement:
    stop_old_distribution: after_all_verified
    revoke_old_credential: after_consumer_coverage
    verify_old_rejected: true
  recovery:
    owner: orders-team
    escalation: platform-security
status: planned
~~~

### 29.7. Câu hỏi tự kiểm tra

1. Vì sao secret version mới chưa chứng minh ứng dụng đã dùng giá trị mới?
2. Khác biệt giữa delivered, loaded và used là gì?
3. Vì sao connection pool cần được xử lý riêng khi rotate database password?
4. Khi nào dùng hai database user thay vì đổi password một user?
5. Provider hỗ trợ dual API key đem lại lợi ích và rủi ro gì?
6. Vì sao thay OAuth client secret không nhất thiết vô hiệu hóa access token đã cấp?
7. Vì sao verifier phải nhận public key mới trước khi producer chuyển signing key?
8. Dynamic lease renewal khác lease replacement như thế nào?
9. Tại sao timeout sau provider operation cần reconciliation?
10. Làm sao tránh hai rotation controller cùng thay một binding?
11. Vì sao không thể coi batch job không có traffic là đã chuyển?
12. Khi nào overlap cần được rút ngắn hoặc bỏ qua?
13. Rollback sau khi old credential bị revoke nên thực hiện ra sao?
14. Những bằng chứng nào cần có trước khi đánh dấu completed?
15. Làm sao đo consumer verification coverage và old credential usage?

## 30. Checklist nghiệm thu rotation

### 30.1. Trước khi rotation

- [ ] Xác định binding, loại credential, owner và mục tiêu rotation.
- [ ] Phân biệt routine, event-driven, migration hay compromise rotation.
- [ ] Có inventory consumer gồm Pod, job, CI, sidecar, DR và external clients.
- [ ] Consumer unknown có owner/deadline và cách xử lý.
- [ ] Xác minh provider semantics: dual-active, immediate revoke, lease, session và audit.
- [ ] Chọn overlap window, deadline, cohort và canary.
- [ ] Có approval cho production/high-impact operations.
- [ ] Có rollback/recovery và emergency plan.

### 30.2. Tạo và phát hành version mới

- [ ] Credential mới được tạo trong boundary tin cậy.
- [ ] Quyền của credential mới không rộng hơn mục đích.
- [ ] Version/reference được lưu, không ghi plaintext vào workflow.
- [ ] Credential mới được validate độc lập.
- [ ] Publish/current selection được kiểm soát.
- [ ] Consumer nhận version mới theo cohort.
- [ ] App reload/restart/reconnect được xử lý rõ.
- [ ] Connection pool/session cũ được drain theo kế hoạch.

### 30.3. Xác minh consumer

- [ ] Mỗi consumer có identity đã xác thực khi báo trạng thái.
- [ ] Có bằng chứng delivered và loaded.
- [ ] Có bằng chứng new authentication/use ở runtime.
- [ ] Có provider-side audit/key ID/principal khi hỗ trợ.
- [ ] Mọi replica/region/job/DR consumer trong scope đã kiểm.
- [ ] Batch job chưa chạy được xử lý bằng verification run hoặc exception có owner.
- [ ] Verification có timestamp, operation ID và consumer generation.
- [ ] Không dùng secret hash/fingerprint hoặc log plaintext làm bằng chứng.

### 30.4. Retire và đóng rotation

- [ ] Không còn consumer hợp lệ phụ thuộc old version.
- [ ] Old credential ngừng được phân phối.
- [ ] Provider revoke/disable old credential.
- [ ] Test/telemetry xác nhận old credential bị từ chối.
- [ ] Old usage sau cutoff đã được điều tra.
- [ ] Catalog, inventory, workflow history và audit đồng bộ.
- [ ] Overlap exception được đóng hoặc có quyết định rõ.
- [ ] Rotation chỉ completed sau khi các điều kiện bắt buộc đạt.

### 30.5. Vận hành và bảo mật

- [ ] Rotation controller có quyền theo binding/environment/purpose.
- [ ] Idempotency, locking, fencing và reconciliation được thiết kế.
- [ ] Retry không tạo duplicate credential hoặc revoke nhầm version.
- [ ] Workflow state/log/notification chỉ chứa metadata.
- [ ] Có alert cho partial/unknown/reconciling và overlap deadline.
- [ ] Có runbook cho provider outage, consumer reload failure và compromise.
- [ ] Có metrics về completion, coverage, duration và old usage.
- [ ] Có test dùng fixture không phải credential production.
- [ ] Có owner chịu trách nhiệm cho từng consumer và operation.

## 31. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, rotation là một capability vận hành đầu-cuối. Secret manager tạo và quản lý version; IDP xác định consumer, owner và policy; runtime integration phân phối version; ứng dụng reload hoặc tạo resource mới; provider telemetry và consumer identity cung cấp bằng chứng; rotation controller chỉ retire version cũ khi điều kiện đã đạt.

Một rotation đáng tin không dừng ở trạng thái **version mới đã được tạo**. Nó chứng minh **mọi consumer bắt buộc đã nạp và sử dụng credential mới**, xử lý connection/session cũ, thu hồi version cũ và đồng bộ inventory/audit. State machine, idempotency, reconciliation, overlap deadline, cohort rollout và emergency path giúp thực hiện việc này an toàn khi có timeout, outage hoặc consumer không phản hồi.

Đây là cách biến xoay vòng bí mật từ một thao tác thay giá trị đơn lẻ thành quy trình có thể tự phục vụ, quan sát, kiểm chứng và phục hồi được trong IDP.
