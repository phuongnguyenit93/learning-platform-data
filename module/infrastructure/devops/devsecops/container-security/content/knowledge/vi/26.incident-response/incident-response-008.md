# Thu hồi token, xoay vòng bí mật và chặn image bị ảnh hưởng

## Mục tiêu và phạm vi bài học

Trong module **`DEVSECOPS_CONTAINER_SECURITY`**, việc bảo vệ container không kết thúc khi image được quét bằng Trivy/Grype, tạo SBOM, ký artifact, hạn đặc quyền Linux và áp chính sách Kubernetes. Khi nghi ngờ **token bị lộ, bí mật bị sử dụng trái phép hoặc image đã bị thay đổi/đầu độc**, đội ứng phó sự cố (incident response, IR) phải **ngăn lạm dụng tiếp diễn** trong khi vẫn bảo toàn bằng chứng, duy trì dịch vụ thiết yếu và khôi phục từ nguồn tin cậy.

Bài học tập trung vào ba hành động có quan hệ mật thiết nhưng **không thay thế được nhau**:

1. **Thu hồi hoặc hạn chế quyền của token/identity:** giảm khả năng kẻ tấn công sử dụng bearer token, refresh token, service account, OIDC federation, cloud session hoặc registry credential. Kỹ thuật thu hồi phụ thuộc **loại credential và hệ thống xác minh**.
2. **Xoay vòng bí mật (secret rotation):** tạo giá trị mới, phân phối cho đúng consumers, xác nhận sử dụng được, ngừng chấp nhận giá trị cũ và kiểm tra không còn bản sao bị lộ; thực hiện theo thứ tự phù hợp nguy cơ và khả dụng.
3. **Chặn image bị ảnh hưởng:** xác định **digest bất biến** của artifact, chặn release/admission/pull và xử lý Pods đang chạy, rồi thay bằng artifact đã xác minh. Gỡ tag hoặc xóa artifact trong registry **không tự dừng container đã chạy**.

**Kết quả mong đợi:** Người học có thể lập một runbook IR có owner/approval, xác định blast radius từ identity–secret–image–workload, lựa chọn revoke-first/rotate-first tùy rủi ro, phân biệt Kubernetes ServiceAccount token bound/legacy với registry pull secret, thiết kế image digest denylist và verified recovery; tạo test evidence **old credential fails, new credential succeeds, affected image denied, clean image admitted** mà không sử dụng token/secret thật trong lab.

> **An toàn và quyền sở hữu:** Không tự thu hồi tài khoản, xóa Kubernetes Secret/ServiceAccount, sửa admission policy, cách ly node, xóa image hoặc restart workload trên cluster dùng chung khi chưa được **IR commander, identity/registry/platform owners và SRE** phê duyệt. Các lệnh nguy hiểm được mô tả bằng *change plan/pseudocode*; bài thực hành chỉ dùng dữ liệu giả hoặc đọc metadata trong phạm vi được cấp phép. Các tên và giá trị credential trong bài đều là **giả lập, không sử dụng thực tế**.

## 1. Kết nối khâu điều tra với các hành động containment

### 1.1. Vì sao “đổi mật khẩu” hoặc “xóa image” chưa phải kết thúc sự cố?

Một bearer token bị lộ có thể đã được sao chép ra ngoài Pod; thay Kubernetes Secret không nhất thiết chặn token cũ ở bên xác minh. Một image chứa mã độc đã được pull và chạy có thể còn tồn tại trên nodes ngay cả khi registry xóa tag. Một Pod mới chạy image sạch vẫn có thể sử dụng **ServiceAccount RBAC quá rộng**, cloud identity hoặc credentials cũ nằm trong ứng dụng/bộ nhớ. Ba nhánh xử lý phải được phối hợp:

```mermaid
flowchart TD
    D[Detection: suspected credential/image compromise] --> E[Preserve evidence & identify scope]
    E --> I[Identity/token containment]
    E --> S[Secret/key rotation]
    E --> M[Image digest/release containment]
    I --> V[Verify old token cannot authorize]
    S --> W[Verify new secret distributed and old value rejected]
    M --> X[Verify blocked digest cannot be newly admitted]
    V --> R[Trusted workload rebuild/rollout]
    W --> R
    X --> R
    R --> Q[Check running Pods, sessions, logs, data integrity]
    Q --> F[Close only with evidence and residual risk approval]
```

### 1.2. Phân biệt tình huống

| Tình huống phát hiện | Nguy cơ cần khoanh vùng | Hành động ưu tiên | Bằng chứng đóng finding |
| --- | --- | --- | --- |
| Token CI/OIDC bị rò | Kẻ xấu có thể gọi CI, registry hoặc cloud API | Hạn quyền/revoke token hoặc vô hiệu federation, chặn pipeline phát hành | Token cũ bị từ chối tại **đúng verifier**, job mới dùng identity được duyệt |
| Kubernetes ServiceAccount token bị lộ | Truy cập Kubernetes API theo RBAC của SA | Đánh giá TokenRequest vs legacy, khóa quyền khẩn cấp hoặc thay object identity theo runbook | Authn/authz từ token cũ không còn hiệu lực theo API server, token mới làm đúng chức năng |
| Secret DB/API key lộ trong env/log | Truy cập backend độc lập Kubernetes API | Thu hồi old key trên backend, tạo và phân phối key mới | Old key denied; workload dùng key mới; sessions/caches được đánh giá |
| Registry pull credential bị lộ | Pull private images hoặc scope push nếu cấp quá rộng | Revoke/replace registry token, giảm scopes, kiểm registry audit | Old credential không pull/push được; authorized consumers pull image sạch |
| Image digest bị nghi compromise | New Pods và running Pods có thể chạy code không tin cậy | Block digest qua release/admission; xem running Pods, rebuild từ trusted source | Affected digest bị deny, inventory không còn running instance chưa xử lý |
| Signing identity/private key lộ | Attacker có thể tạo artifact “được ký” bằng danh tính cũ | Revoke/rotate signer trust và đánh giá toàn bộ attestations trong window | Trust policy từ chối signer/release cũ theo scope, verified artifacts được tái chứng thực |

### 1.3. Mục tiêu containment khác eradication và recovery

- **Containment:** giảm khả năng bị lợi dụng tiếp, ví dụ block old token, chặn digest có vấn đề, giảm quyền/egress, tạm dừng release lane. Chưa khẳng định hệ thống sạch.
- **Eradication:** sửa nguyên nhân gốc như leaked secret trong Git/logs, quyền CI quá rộng, builder không tin cậy, compromised dependencies, webhook bypass hoặc node compromise.
- **Recovery:** phát hành trusted image, cập nhật credential, kiểm nghiệp vụ/khả dụng, quan sát dấu hiệu tái xâm nhập.
- **Post-incident:** học từ timeline, cải thiện rotation automation, TTL, policy enforcement, drill/test coverage và owner/approval.

### 1.4. Hai trục quyết định: mức nguy hiểm và tính liên tục

Một token có quyền cluster-admin bị xác nhận lộ có thể cần **revoke-first** dù ứng dụng bị gián đoạn; một credential API read-only có thể xoay vòng với thời gian chồng lấn rất ngắn để giữ SLO nếu chưa có bằng chứng lạm dụng. Không biến “zero downtime” thành lý do tiếp tục chấp nhận bí mật đã compromise. IR commander cùng service owner phê duyệt thứ tự, fallback và timeout rõ ràng.

### 1.5. Hỏi đúng câu trước khi hành động

1. Credential/image nào bị nghi vấn? ID, issuer, scope, audience, TTL, digest, owner?
2. Có bằng chứng bị sử dụng trái phép hay chỉ là **exposure**? Cần phân biệt hai trạng thái.
3. Những Pod/Nodes/Namespaces/CI jobs/registries/cloud resources nào phụ thuộc?
4. **Ai xác minh token** và cơ chế invalidate thực tế của hệ thống đó là gì?
5. **Ai còn cache** credential/image/connection? Có phiên đã mở vẫn dùng được?
6. Có nguồn recovery đáng tin chưa? Artifact được ký bởi signer không bị ảnh hưởng? Backup an toàn?
7. Thao tác nào có thể làm mất bằng chứng, hỏng dữ liệu hoặc gián đoạn tenant khác?
8. Ai có quyền phê duyệt và ai kiểm positive/negative tests sau containment?

## 2. Xây dựng bản đồ blast radius trước khi revoke/rotate/block

### 2.1. Tài sản và quan hệ tin cậy

```mermaid
flowchart LR
    CI[CI / workload identity] --> REG[OCI registry]
    CI --> SIGN[Signer / KMS / OIDC]
    CI --> K8S[Kubernetes API]
    REG --> IMAGE[Image digest / manifest index]
    IMAGE --> NODE[Container runtime cache]
    NODE --> POD[Running Pod / container ID]
    K8S --> POD
    POD --> SA[Projected ServiceAccount token]
    POD --> SEC[Secret, CSI, env, projected volume]
    SA --> API[Kubernetes API RBAC]
    SEC --> DB[Database / cloud / third-party API]
    SIGN --> TRUST[Admission trust policy]
    TRUST --> POD
```

Một token CI có thể có cả `pull` và `push`, hoặc quyền ký phát hành; một Pod có thể dùng cả ServiceAccount token và cloud workload identity, cùng secret backend. Một image có thể được tham chiếu bằng **tag, digest hoặc multi-platform manifest index**. Điều tra phải phân biệt những đường đó; chỉ revoke một registry pull secret không ngăn một GitOps controller vẫn có quyền push/deploy.

### 2.2. Inventory theo nhiều loại identity

| Identity/credential | Thực thể phát hành/kiểm | Nguồn hiện diện | Tình trạng thu hồi |
| --- | --- | --- | --- |
| K8s bound ServiceAccount JWT | Kubernetes API server, bound Pod/SA/other object | Projected token volume, TokenRequest | Thường không có revoke từng token; lifetime/bound-object lifecycle quan trọng |
| K8s legacy Secret-based SA token | Kubernetes control plane | Secret type `kubernetes.io/service-account-token` | Delete token Secret/SA theo runbook và kiểm API server |
| Registry PAT/robot token | Registry provider | CI secrets, dockerconfigjson imagePullSecret | Revoke/rotate trong registry; phạm vi pull/push cần kiểm |
| CI OIDC federated token | CI issuer + relying party (cloud/registry) | Job runtime | Short TTL, audience/trust conditions; revoke session khác TTL tùy provider |
| Cloud access/refresh session | Cloud IAM/STS/provider | Workload identity, agent, SDK cache | Thu hồi/downgrade theo provider; hiện hữu session có thể cần deny/expiry |
| DB password/API key | Database/API issuer | K8s Secret, external manager, env, connection pool | Rotate trên **backend verifier**, rồi kiểm connections/sessions |
| TLS private key/cert | CA/service/mTLS trust | Secret, CSI, ingress, sidecar | Reissue/revoke, update trust/CRL/OCSP theo client/server behavior |
| Signing key/identity | KMS/signer OIDC/trust root | CI signing service | Vô hiệu signer/trust path, đánh giá artifacts ký trong exposure window |

### 2.3. “Token” và “secret” không phải cùng một loại đối tượng

**Token** thường là credential để truy API, có issuer/audience/expiry/scope và một hệ thống xác minh. **Secret** là cách lưu trữ/phân phối dữ liệu nhạy cảm (password, private key, registry config, token...). **Kubernetes Secret** là API object chứa data; cập nhật nó không tự revoke giá trị trên server ngoài Kubernetes. **OCI image** là artifact được phân phối qua registry; chặn image là kiểm **artifact identity/pull/admission/runtime**, không phải chỉ đổi Secret.

### 2.4. Tập evidence tối thiểu, không thu raw bí mật

| Loại evidence | Field nên giữ | Không lưu vào ticket chung |
| --- | --- | --- |
| Credential | Non-secret ID, issuer, last 4 ký tự nếu chính sách cho phép, audience/scope, created/expires, status | Raw JWT, API key, DB password, private keys |
| Kubernetes | Cluster/context, Namespace, SA UID, Pod UID, container ID/imageID, RBAC revision | Raw `kubectl get secret -o yaml` hoặc mounted tokens |
| Registry | Image repository, tag history, **sha256 digest**, push event ID, signer/provenance IDs | Registry password, CI deploy keys |
| Runtime | Node, container status/imageID, time window, sensors/hook coverage | Process environment/credential-bearing argv |
| Change/IR | Ticket, approver, actor, UTC timestamps, tested scope, rollback plan | Unredacted customer data, credential screenshots |

**Chain of custody:** lưu audit exports vào hệ thống giới hạn quyền, có source, timestamps, checksum/retention và người thu; không xóa Pods/Secrets/image manifests trước khi forensic owner xác nhận đã giữ evidence cần thiết.

## 3. Quy trình ưu tiên trong những phút đầu

### 3.1. Xác minh incident và lập chỉ huy

Ghi `incident_id`, severity và blast radius tạm thời; chỉ định **IR commander**, Identity owner, Registry/CI owner, Kubernetes platform owner, application SRE và người giữ bằng chứng. Mở timeline UTC. Có thể phát hiện qua secret scanning, SIEM, eBPF/Falco/Tetragon events, registry audit, admission alerts hoặc người dùng báo cáo.

### 3.2. Ngăn thay đổi làm vấn đề lan rộng

Khi nghi CI signer/registry compromised, **tạm dừng tuyến phát hành bị ảnh hưởng** với owner approval, bảo vệ branch/tag và release pipeline, kiểm cluster admission. Việc chặn toàn bộ CI/registry có thể ảnh hưởng cập nhật bảo mật và rollback; ưu tiên **scope hẹp theo project/identity/repository/digest**. Với credential bị lộ, hạn quyền truy cập đang bị lạm dụng; không tắt mọi ServiceAccount cùng tên hoặc tất cả tenants nếu chưa đánh giá phụ thuộc.

### 3.3. Ưu tiên bảo toàn evidence trước hành động khó đảo ngược

- Lưu metadata từ API/Kubernetes/events/audit, registry tag→digest history, CI run/signer audit và cloud API logs vào kho bằng chứng.
- Ghi **Pod UID, containerID, imageID và node** trước rollout; tên Pod có thể tái dùng.
- Nếu nghi node compromise, thu thập qua IR platform; không tạo một privileged debug Pod mới để đọc toàn host.
- Không công bố giá trị secret/token dưới danh nghĩa làm forensic: chỉ metadata/hashed fingerprint theo chính sách.
- Khi phải revoke ngay để dừng nguy cơ lớn, **ghi nhận sự cần thiết và hành động**, sau đó thu evidence còn lại; không trì hoãn containment cấp thiết chỉ để lấy log hoàn hảo.

### 3.4. Decision log giúp tránh đổi sai thứ tự

```yaml
# DỮ LIỆU MẪU; không phải quyết định sự cố thực tế.
incident_id: IR-CONTAINER-LAB-008
decision_at_utc: "2026-12-14T06:00:00Z"
risk_tier: HIGH_SIMULATED
suspected_assets:
  - registry_robot_credential: demo-ci-publisher
  - image_digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ir_commander: NOT_ASSIGNED
identity_owner: NOT_ASSIGNED
registry_owner: NOT_ASSIGNED
service_owner: NOT_ASSIGNED
evidence_snapshot: NOT_COLLECTED
containment_order: PENDING_APPROVAL
production_actions_authorized: false
decision: INCONCLUSIVE
```

Giá trị sha256 ở đây là **một digest giả dùng để lọc dữ liệu lab**, không phải một image có thể pull. Mọi trường `NOT_ASSIGNED`/`NOT_COLLECTED` phải được điền từ evidence thật bởi owner; không tự coi phần template là kết quả.

### 3.5. “Revoke” phải nói rõ verifier và outcome

Khi nói “token đã revoke”, ghi cụ thể: **token ID/scope**, **verifier nào** (kube-apiserver, DB, registry, cloud provider, IdP), **biện pháp** (disable identity, revoke credential, deny grant, delete bound object, wait expiry), **thời gian có hiệu lực** và **negative verification**. Một lệnh thành công ở client chưa chứng minh backend từ chối credential đã lộ.

## 4. Thu hồi token — từ mô hình đến kiểm chứng

### 4.1. Bearer token bị lộ khác quyền RBAC sai

Bearer token cho bên giữ chuỗi token đóng vai principal cho tới khi hết hạn hoặc bên xác minh ngừng chấp nhận. **Xóa RoleBinding** có thể chặn authorization của principal đối với một verb/resource, nhưng không làm token hết hiệu lực authentication; token có thể còn dùng được cho các quyền khác. **Vô hiệu hóa token** có thể chặn authentication, nhưng nếu chưa rà scope tài khoản khác, có thể vẫn còn đường vào. Kiểm **cả authentication và authorization** với đúng hệ thống sau remediation.

### 4.2. Các cơ chế revoke thường gặp

| Cơ chế | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Revoke/disable credential ở issuer/backend | Server không chấp nhận credential đó theo chính sách | Có cache, retry, propagation, session đang mở |
| Expire/short TTL | Token tự hết giá trị trong thời gian giới hạn | Không tức thời; attacker vẫn dùng trước expiry |
| Remove permission / explicit deny | Giảm API operations principal còn làm được | Token có thể còn authenticate; deny phải đúng backend |
| Delete bound object/rotate identity | Kéo token bound phụ thuộc sự tồn tại/UID object | Có thể gây downtime; chỉ có ý nghĩa với verifier có kiểm bound |
| Rotate signing/trust key | Không chấp nhận các tokens/chữ ký dưới trust cũ nếu policy đổi | Blast radius lớn; cần kế hoạch trust rollover |
| Revoke refresh token/session | Ngăn cấp access token mới | Access token đang tồn tại có thể vẫn sống tới expiry |
| Network containment | Hạn nơi credential có thể gọi dịch vụ | Không thay revoke, có thể có các đường network khác |

### 4.3. Trình tự tùy mức xác nhận lộ

**Confirmed privileged compromise:** containment/revoke old credential và limit authorization ngay khi được duyệt, kiểm backend status, phát hành identity mới trong phạm vi hẹp, rồi phục hồi chức năng. **Suspected low-risk exposure:** tạo credential mới và kiểm consumer trước khi thu hồi cũ có thể giảm downtime, nhưng **thời gian chồng lấn là cửa sổ rủi ro**; đặt TTL, network scope và giám sát. **Known attacker active:** không tiếp tục cho giá trị cũ dùng được chỉ vì muốn rollout êm.

### 4.4. Kiểm chứng negative/positive có đạo đức

Không paste token lộ vào `curl` hoặc SIEM ticket. Có thể nhờ identity owner vận hành **test identity/credential giả trong sandbox**, dùng backend không chứa dữ liệu thật; expected:

- Old test credential bị **401/unauthenticated** hoặc deny đúng phương thức, phân biệt authn vs authz.
- New test credential thực hiện **đúng operation cho phép**, không được ghi giá trị vào log.
- Scope ngoài quyền của new credential vẫn bị từ chối.
- Retry/cached sessions được đo bằng metadata; không kết luận mọi session bị hủy nếu chỉ kiểm HTTP request mới.
- Trường hợp backend chưa có revoke API: document expiry/compensating deny controls và trạng thái `PARTIAL_CONTAINMENT`.

### 4.5. Thao tác nhiều hệ thống cần tránh “thành công giả”

Ví dụ xóa Kubernetes Secret chứa registry auth **không bảo đảm PAT trên registry đã bị revoke**. Vô hiệu registry PAT **không hủy image layers đã cache**. Xóa một Pod dùng ServiceAccount token **không rotate DB key** mà Pod từng đọc. Một runbook tốt liệt kê rõ từng verifier, mỗi credential version và mỗi consumer; không dùng nhãn “ROTATED” chung cho cả hệ thống khi thiếu nhiều bằng chứng.

## 5. Kubernetes ServiceAccount token: trường hợp phải phân biệt kỹ

### 5.1. Projected bound tokens và TokenRequest

Trong Kubernetes hiện đại, kubelet thường dùng **TokenRequest API** để lấy ServiceAccount token có thời hạn, mount vào Pod qua **projected volume** và chủ động thay mới trước khi hết hạn. Token có `audience`, thời hạn và có thể bound với Pod; kube-apiserver có thể kiểm sự tồn tại và UID của object ràng buộc. Cơ chế này tốt hơn kiểu Secret-based token tồn tại lâu trước đây. Tuy nhiên **không có bảng quản lý trung tâm cho phép revoke từng TokenRequest token tùy ý**: muốn invalidate một bound Pod token trước expiry, cần xử lý lifecycle Pod/object hoặc ServiceAccount mà token dựa vào, và xác minh API server đã từ chối. <https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/>

### 5.2. Xóa Pod ảnh hưởng token gắn với Pod, không phải mọi credential trong Pod

Một token bound với Pod có thể mất hiệu lực khi Pod bị xóa; nhưng Pod cũng có thể chứa **DB password, cloud token, registry config, refresh token hoặc API key** không bound với Pod. Xóa Pod **không làm credential đó hết hiệu lực ở backend**. Cũng không được giả “sau khi delete API trả về OK thì mọi xác minh đều tức thời”: tùy bound-object deletion timestamp, grace semantics và cách verifier cache. Với cluster có finalizers, bound token authentication có các điều kiện riêng về deletion timestamp và UID; test theo Kubernetes version/issuer thực tế.

### 5.3. Revoke bằng thay ServiceAccount UID là hành động có blast radius

Nếu cần vô hiệu sớm các TokenRequest tokens của ServiceAccount mà không có cơ chế revoke individual, tài liệu Kubernetes mô tả **xóa và tái tạo ServiceAccount** để thay UID làm các tokens cũ không còn hợp lệ. Đó là **thao tác phá vỡ danh tính workload**, có thể ảnh hưởng mọi Pod/CI dùng SA, RoleBinding subjects, operators và automation. Chỉ thực hiện theo approved IR change plan, sau khi inventory owner/consumer, giữ forensic metadata và biết cách rollout workload. Một số external relying party tự validate JWT mà không gọi lại Kubernetes có behavior khác, cần kiểm **từng audience/verifier**.

### 5.4. Legacy Secret-based ServiceAccount tokens

Các cluster cũ hoặc tài nguyên được tạo thủ công có thể chứa Secret type `kubernetes.io/service-account-token` với token sống lâu. Để invalidate token này tại Kubernetes API server, tài liệu Kubernetes mô tả **xóa Secret đại diện cho token**, nhưng đó là thao tác destructive và **không được đưa vào lab trực tiếp**. Trước khi làm, xác định đó có phải Secret credential của đúng SA/cluster không, sao lưu metadata/evidence cần thiết và xác minh không còn apps phụ thuộc. Không nhầm legacy SA token Secret với Secret loại `Opaque` chứa DB password hoặc `kubernetes.io/dockerconfigjson` chứa pull credential.

### 5.5. Có nên chỉ xóa RoleBinding/ClusterRoleBinding?

Trong containment khẩn cấp, giảm RoleBinding/ClusterRoleBinding permissions hoặc deny một principal có thể **ngăn hành vi API gây hại ngay** mà không phụ thuộc token expiry. Nhưng token vẫn có thể authenticate, và có thể còn quyền mặc định/other bindings hoặc access ngoài Kubernetes. Không xóa RoleBindings của shared platform agents mà không kiểm blast radius. Sau thao tác, đánh giá effective authorization cho **đúng principal** (user/group/ServiceAccount namespace), bao gồm quyền create Pods/exec, Secrets, tokens, webhook configs, RBAC escalate/bind và cloud IAM gián tiếp.

### 5.6. Audience và issuer khi token được dùng ngoài API server

Một ServiceAccount token có `aud` phù hợp để gọi kube-apiserver không tự an toàn khi mang sang dịch vụ khác. External services có thể dùng TokenReview để xác thực hoặc tự kiểm JWT qua OIDC/JWKS và TTL. **Kubernetes API server chỉ kiểm token tại cổng nó kiểm soát**; external verifier có thể không biết object bound đã bị xóa nếu chỉ kiểm chữ ký và `exp`. Khi incident ảnh hưởng external relying party, cần phối hợp owner của **mỗi verifier** để kiểm cache/revocation/audience và đảm bảo token cũ thật sự bị từ chối.

### 5.7. Bảng chọn thao tác đúng

| Credential nghi lộ | Hành động kỹ thuật có thể cần, do owner phê duyệt | Kiểm chứng | Không nên mặc định |
| --- | --- | --- | --- |
| Projected Pod-bound token | Xác định affected Pod, có thể replace/delete Pod có kiểm soát, hạn RBAC | API server từ chối token cũ theo bound semantics | “Đã revoke tất cả tokens của cả ServiceAccount” |
| TokenRequest không Pod-bound cụ thể | Kiểm bound object/SA identity, TTL, issuer, SA recreation khi cần | Đúng verifier từ chối, đúng audience | Có nút revoke per-token |
| Legacy SA token Secret | Invalidate token Secret đúng ID, rà SA consumers | Kubernetes API server không accept token cũ | Xóa mọi Secret có chữ “token” |
| ServiceAccount RBAC sai | Hạn RoleBinding/ClusterRoleBinding sau review | Negative `can-i`/API authorization test đúng principal | Token tự hết hạn authentication |
| Workload uses cloud federation | Hạn trust/bindings/role/short-lived sessions tại cloud verifier | Cloud API deny test và session age audit | API server SA deletion luôn revoke cloud session |

### 5.8. Ví dụ cấu hình an toàn để giảm tương lai lộ token

```yaml
# POD TEMPLATE MINH HỌA: image digest placeholder; không apply nguyên mẫu.
apiVersion: v1
kind: Pod
metadata:
  name: invoice-api
  namespace: payments-lab
spec:
  serviceAccountName: invoice-api
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/payments/invoice-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 100m, memory: 128Mi}
        limits: {cpu: 500m, memory: 256Mi}
```

`automountServiceAccountToken: false` phù hợp **nếu ứng dụng không dùng Kubernetes API**; nó không ngăn credential từ external secret injection/CSI, cloud identity hoặc biến môi trường. Nếu app thật sự cần Kubernetes API, dùng projected short-lived token với `audience` phù hợp và RBAC tối thiểu, không tạo legacy long-lived token chỉ để “dễ chạy”.

### 5.9. Câu lệnh chỉ đọc cho điều tra ServiceAccount — có giới hạn

```bash
# READ-ONLY: thay <approved-namespace> bằng tên được owner cấp.
kubectl config current-context
kubectl -n <approved-namespace> get serviceaccounts \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid'
kubectl -n <approved-namespace> get rolebindings \
  -o custom-columns='NAME:.metadata.name,ROLE:.roleRef.name'
kubectl -n <approved-namespace> get pods \
  -o custom-columns='POD:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName'
```

Các lệnh không đọc Secret values. Nếu auditor thiếu RBAC, ghi `INCONCLUSIVE`, không tự leo quyền hoặc mặc định không có RoleBindings. Chỉ `get rolebindings` cũng không kiểm được mọi ClusterRoleBindings; cần platform owner làm full effective permission review.

## 6. Token của CI, registry, OIDC và cloud IAM

### 6.1. CI credential có thể nối nhiều hệ thống

Một job build có thể có OIDC token để lấy cloud session, PAT để push OCI image, quyền gọi signing service và kubeconfig để deploy. Khi runner bị lộ, **chỉ rotate pull secret của workload production** sẽ không ngăn job attacker tiếp tục push một digest khác hoặc ký artifact. Điều tra cần inventory **issuer→subject→audience→roles→artifacts/registries→deployments**. Đối với `CI_JOB_TOKEN`/PAT/OIDC, lấy metadata và audit logs, không in raw env.

### 6.2. Revoke refresh token không chắc revoke access token hiện có

Với OIDC/OAuth2, access token có thể là self-contained JWT được relying party kiểm chữ ký và `exp` offline; revoke refresh token/session có thể ngăn cấp token mới nhưng access token vẫn được chấp nhận tới expiry, trừ khi provider/verifier hỗ trợ invalidation/introspection/deny. **Không khẳng định tất cả OAuth JWT có revoke tức thời**. Trong incident cấp cao, dùng thêm IAM explicit deny/policy restrictions ở relying party và giám sát trong thời gian token còn hạn theo provider documentation.

### 6.3. Quản lý federated workload identity

Khi sử dụng short-lived federation thay static cloud keys, đánh giá claims như `issuer`, `audience`, repository/workflow/environment/branch, Kubernetes SA namespace/name/UID (theo provider), trust policy và session TTL. Một issuer bị compromise hoặc claims chưa giới hạn có thể cho bên ngoài lấy sessions mới. Thu hồi/tighten trust config phải đi kèm xác minh **new tokens denied/allowed đúng scope**. Tuyệt đối không copy trust policy mẫu cho production mà thiếu review subject restrictions.

### 6.4. Registry credentials có pull/push/delete scopes khác nhau

Khi registry token bị lộ, xác định token có thể làm gì: pull private repo, push tag/digest, delete manifests, edit image signing metadata, hay quản lý project ACL. Thu hồi token đã lộ **tại registry server**, phát hành credential mới với scope hẹp, cập nhật CI secrets/`imagePullSecrets`/kubelet credential provider tương ứng, và kiểm audit pull/push history. **Thay `kubernetes.io/dockerconfigjson` Secret mà không revoke robot/PAT ở registry không khóa credential cũ.**

### 6.5. Không in registry token trong shell history

Các lệnh như `docker login -p ...` hoặc `curl -H 'Authorization: Bearer ...'` với secret thật có thể bị ghi trong process list, shell history, CI logs hoặc tracing. Trong vận hành thực, dùng credential helper, stdin/secret manager/provider integration với masked logs và short-lived credentials; không yêu cầu học viên gõ raw token. Trong lab, mọi credential là marker giả không dùng được.

### 6.6. Cloud session có thể sống sau khi source secret bị revoke

Nhiều cloud providers cấp short-lived sessions/temporary credentials. Việc revoke source static key hoặc thay ServiceAccount có thể không cắt ngay sessions đã phát hành; hành vi khác theo AWS/Azure/GCP/IdP và policy. Kiểm active sessions/role permissions/audit theo provider; khi cần containment, áp explicit deny hoặc identity/session invalidation được vendor hỗ trợ và đánh giá propagation. Không dùng một câu lệnh nhà cung cấp khác làm hướng dẫn chung.

### 6.7. Ký image và xác thực builder provenance

Nếu signing key, OIDC identity hoặc CI builder bị lộ, một image **có chữ ký hợp lệ** vẫn có thể không đáng tin trong khoảng exposure. Xem `subject digest`, `issuer/subject`, key/cert validity, trusted builder identity, SLSA-style provenance và policy revision. Có thể cần revoke/thay trust key, thu hồi release approvals và rebuild images từ **trusted source/builder**, không chỉ “ký lại” image cũ. Lưu bằng chứng cũ trong kho hạn quyền để phục vụ điều tra, không xóa tất cả signatures trước khi xuất audit.

### 6.8. Ma trận verifier sau revoke

| Nguồn bị nghi lộ | Test negative trên môi trường phê duyệt | Test positive |
| --- | --- | --- |
| CI PAT | Token cũ không push/delete repo test | CI identity mới push/pull đúng project |
| Registry robot token | Credential cũ không pull protected test manifest | Authorized consumer mới pull image sạch |
| OIDC federated token | Issuer/subject không được duyệt không thể assume role | Workflow/subject hợp lệ vẫn được phép |
| Cloud static API key | Key cũ bị provider từ chối | Replacement role có phép nhỏ nhất |
| Signing identity | Signature từ compromised trust bị policy deny theo scope | Release digest mới với trusted signer được admit |
| K8s SA token | Token cũ bị API/TokenReview từ chối theo semantics thích hợp | Pod mới có API quyền đúng chức năng |

Nếu không được phép dùng credential thật để kiểm, **identity owner phải cung cấp attestation/evidence đã redact**. Ghi `NOT_TESTED` thay vì tự phát minh kết quả.

## 7. Bí mật cần xoay vòng: phân loại và tìm toàn bộ consumers

### 7.1. Không phải mọi Secret có cùng lifecycle

| Loại | Backend thực sự kiểm giá trị | Consumers hay gặp | Vấn đề rotation |
| --- | --- | --- | --- |
| DB username/password | Database | API Pods, batch jobs, analytics | Pool connections, DB user grants, sessions |
| API key dịch vụ ngoài | Third-party API | Workers, webhooks, CI | TTL/dual-key support và remote revocation |
| Encryption key/data key | KMS/crypto service/ứng dụng | Databases, storage volumes, secrets manager | Mất key có thể mất khả năng giải mã dữ liệu cũ |
| TLS cert/private key | TLS clients/server/CA policy | Ingress, mesh, app servers | Chain/trust rollover, cert cache, CRL/OCSP |
| Registry pull credentials | OCI registry | Node kubelet, imagePullSecrets | Cached images, pull scope, registry availability |
| CI signing secrets | KMS/signer | Build/publish pipelines | Trust-root rotation và artifact provenance |
| ServiceAccount JWT | Kubernetes API/TokenReview/external verifier | Pods, controllers | Bound-object/issuer/audience/expiry semantics |
| External secret provider leases | Vault/cloud secret backend | CSI/External Secrets/app | Lease renewal/revocation và sync controller timing |

### 7.2. Kiểm nơi credential có thể còn tồn tại

**Source:** Git commits/history, CI variables, deployment manifests, secret manager version.  
**Storage:** Kubernetes Secret object, etcd encryption configuration, external store, backup/snapshots.  
**Delivery:** projected volume, CSI volume, env vars, init scripts, files, sidecars.  
**Runtime:** process memory, connection pools, local caches, debug dumps, crash reports.  
**Evidence:** logs, traces, APM, shell history, tickets, container layers, registry build metadata.  
**Consumers:** replica sets, cron jobs, CI runners, external integrations, disaster recovery systems.

Đổi một ô trong secrets manager **không xóa token khỏi Git history, backups hoặc attacker device**; cần revoke ở verifier, xử lý nguồn leak, lịch retention và huấn luyện/automation phòng ngừa.

### 7.3. Secret mapping worksheet

```yaml
incident_id: IR-CONTAINER-LAB-008
credential_id: payments-db/demo-readwrite
credential_kind: DATABASE_PASSWORD
secret_value: NEVER_CAPTURE
issuer_verifier: SANDBOX_DATABASE
owner: app-payments
exposed_since: NOT_VERIFIED
scopes: [payments_schema_only]
consumers:
  - deployment/payments/invoice-api
  - cronjob/payments/monthly-reconcile
delivery:
  - env_var_or_projected_volume: NOT_VERIFIED
old_version_id: version-demo-a
new_version_id: NOT_CREATED
backend_revoke_status: NOT_RUN
application_rollout_status: NOT_RUN
active_session_review: NOT_RUN
cleanup_backup_review: NOT_RUN
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

Đây là **metadata synthetic**. Không đưa `secret_value` vào worksheet, và không dùng fingerprint ngắn của secret như một bằng chứng duy nhất: hashing tokens có entropy thấp hoặc lộ format có thể vô tình hỗ trợ dictionary attacks; lưu credential identifier của provider khi có.

## 8. Quy trình xoay vòng bí mật an toàn và có thể kiểm chứng

### 8.1. Xác định chiến lược: revoke-first hay rotate-first

Không tồn tại một thứ tự chính xác cho mọi credentials. **Revoke-first** phù hợp khi một credential có quyền lớn đã lộ chắc chắn hoặc attacker đang dùng; chấp nhận rủi ro gián đoạn trong phạm vi có kiểm soát. **Rotate-first** có thể phù hợp khi backend cho phép hai credential versions đồng thời, chưa thấy lạm dụng và uptime rất quan trọng; nhưng **overlap period khiến giá trị cũ còn dùng được** nên phải có thời hạn, monitoring và giới hạn quyền. Trong cả hai trường hợp, incident commander phải ghi rõ trade-off.

| Tiêu chí | Revoke-first | Rotate-first có overlap giới hạn |
| --- | --- | --- |
| Mức giảm khả năng tiếp tục lạm dụng credential cũ | Nhanh hơn khi verifier revoke được | Chậm cho tới khi thực sự revoke cũ |
| Availability | Có thể đứt consumer nếu chưa thay | Có thể duy trì SLO khi cutover |
| Điều kiện áp dụng | Đã biết threat đang active hoặc secret có quyền cao | Risk owner chấp nhận overlap, backend hỗ trợ nhiều versions |
| Evidence | Old credential negative ngay, consumers fail rồi recover | New credential positive trước, old negative sau cutover |
| Nguy cơ lớn | Outage/data loss nếu xử lý nhầm shared account | Attacker tiếp tục dùng secret cũ trong overlap |

### 8.2. Quy trình chuẩn có owner, checkpoints và rollback

1. **Inventory:** xác định owner, issuer/verifier, principal, permissions, API consumers, active sessions, service dependencies và thời gian cần cutover.
2. **Containment:** giới hạn network/IAM/CI release trong lúc chuẩn bị; nếu high-severity, revoke old ngay hoặc thêm explicit deny được phê duyệt.
3. **Tạo giá trị mới:** dùng secret manager/KMS/provider rotation API, không tạo bằng tay rồi dán vào manifest/Slack.
4. **Phân phối bí mật mới:** qua approved Secret Store/CSI/External Secrets/Kubernetes Secret có RBAC, encryption at rest/backup policy; không để lộ qua command history hoặc logs.
5. **Chuyển consumers:** kiểm watchers, ứng dụng có tự reload hay phải rollout, CronJobs/Jobs chưa chạy, sidecars, CI và disaster-recovery systems.
6. **Positive test:** ứng dụng dùng **chỉ credential mới** thực hiện chức năng cần thiết với synthetic account/resource; đo error rate/canary.
7. **Thu hồi old:** revoke/disable old credential tại backend verifier; hết overlap trong deadline đã duyệt.
8. **Negative test:** old credential bị từ chối với test fixture an toàn của issuer/owner; kiểm cached sessions và lệnh ngoài quyền.
9. **Clean up:** loại old version khỏi active secret stores, config/templates, CI variables; xử lý backup retention và historic exposure theo policy.
10. **Reverify và đóng:** snapshot trạng thái consumers, issuer audit, token scopes, metrics, GitOps drift, IR timeline và residual risk.

### 8.3. Rolling rotation cho password database có pool connections

Một DB có thể hỗ trợ **hai identities riêng** (`app-v1` và `app-v2`) trong thời gian ngắn. Hệ thống tạo user/credential mới cùng **quyền tối thiểu**, cập nhật consumer dần, test connections mới dưới identity mới, rồi thu hồi grants/password của account cũ theo phê duyệt. Nếu backend chỉ hỗ trợ một user/password, thay password có thể làm hỏng active connection pool hoặc scheduled jobs, nên cần phối hợp rolling restart/reconnect và thiết kế maintenance window. **Cắt connection cũ** có thể bắt buộc khi nghi phiên đã bị chiếm; không giả đổi password sẽ tự đóng mọi TCP session.

### 8.4. Encryption keys không xoay vòng như API keys

Nếu nghi private encryption key bị lộ, cần đánh giá **dữ liệu đã mã hóa bằng key cũ**, khả năng giải mã sau khi revoke, key hierarchy, backup/restore, envelope encryption và legal retention. **Xóa key cũ trước khi re-encrypt/rewrap dữ liệu** có thể gây data loss vĩnh viễn. Security và data owner phải quyết định có cần decrypt/rewrap, giữ key cũ trong HSM với access hạn chế hay thu hồi quyền và schedule destroy sau. Không dùng một script chung để “rotate everything”.

### 8.5. TLS certificate/key rotation và trust transition

Với TLS/mTLS, thay private key/certificate cần cập nhật server, sidecar, Ingress, Gateway, clients/trust bundles và có thể CA revocation status. Một cert cũ có thể còn được chấp nhận vì client cache hoặc revocation checking không được enforce. Kiểm **certificate serial, issuer, SNI/hostname, mTLS client-auth identity, handshake path** bằng probe hợp lệ; không chỉ đọc file Secret mới. Nếu CA/root key bị compromise, blast radius lớn hơn một leaf certificate: cần trust-root rollover theo PKI runbook.

### 8.6. API key rotation cần kiểm cả phạm vi giảm quyền

Credential mới không nên copy quyền `admin` của credential cũ nếu app chỉ cần `read` hoặc `write` vào một resource hẹp. Tận dụng incident để chuyển từ **static long-lived keys** sang scoped short-lived credentials/federation khi phù hợp. Nhưng đây là thay đổi kiến trúc có rủi ro; không kết hợp “key rotation khẩn cấp” với migration lớn chưa được kiểm thử nếu làm kéo dài cửa sổ lộ.

### 8.7. Secret Manager/ESO/CSI có nhiều lớp đồng bộ

Với external secrets controller, `SecretStore` hoặc CSI driver, cần biết **backend version → controller reconciliation → Kubernetes Secret/volume → process reload**. Sync thành công của controller không chứng minh ứng dụng đã đọc giá trị mới; process có thể cache, env vars có thể stale hoặc connection pool vẫn dùng key cũ. Với pull-through clients, phải biết cache TTL/lease renewal/revocation; tránh tạo hai “sources of truth” mà không có owner.

### 8.8. Các trạng thái nên dùng trong dashboard

| State | Nghĩa chính xác |
| --- | --- |
| `NEW_VERSION_CREATED` | Issuer/secret manager đã tạo value mới; chưa chắc consumer dùng |
| `NEW_VERSION_DISTRIBUTED` | Cơ chế phân phối xác nhận đã cập nhật; process có thể chưa reload |
| `NEW_VERSION_ACTIVE` | Positive test chứng minh backend chấp nhận request mới từ đúng consumer |
| `OLD_VERSION_DISABLED` | Backend issuer xác nhận old version không còn được chấp nhận theo scope |
| `SESSIONS_REVIEWED` | Session/connection/cache behavior được đánh giá và xử lý |
| `ROTATION_VERIFIED` | Positive + negative + consumers + blast radius checks đều đạt |
| `PARTIAL_CONTAINMENT` | Một số verifier/sessions/consumers còn chưa đảm bảo |
| `INCONCLUSIVE` | Missing audit/permission/test, không được coi thành công |

## 9. Kubernetes Secret: cập nhật đối tượng không đồng nghĩa ứng dụng dùng giá trị mới

### 9.1. Phân biệt bốn đường cung cấp bí mật

| Cơ chế cung cấp | Khi backend/K8s Secret thay đổi | Điều phải xác minh |
| --- | --- | --- |
| Secret qua `env.valueFrom.secretKeyRef` | Env của **process đã chạy không tự thay đổi** | Rollout/recreate Pods mới, kiểm app lấy secret mới và backend accepts |
| Secret mounted volume bình thường | Kubelet có thể cập nhật projection theo **eventual consistency** | Watch TTL/kubelet sync, app reload, process read new file |
| Secret mounted bằng `subPath` | **Không nhận automated Secret updates** | Recreate Pod/mount và xác minh |
| External Secrets/CSI/mTLS sidecar | Phụ thuộc provider/controller/driver/cache/reload | Backend version, sync, projected file, process state |

Theo tài liệu Kubernetes, độ trễ volume projection có thể tới **kubelet sync period + cache propagation delay**; không mặc định là ngay lập tức. <https://kubernetes.io/docs/concepts/configuration/secret/>

### 9.2. Cập nhật Secret không hủy process memory hoặc connections

Process có thể đã đọc DB password vào heap, log hoặc config struct rồi giữ suốt vòng đời; việc thay volume file không xóa credential trong memory. Một số client đọc lại Secret theo mỗi request, nhưng đa số app dùng connection pools. Để hoàn tất rotation, yêu cầu **application-aware reload/rolling rollout** và backend invalidation, không đơn thuần so sánh `metadata.resourceVersion`.

### 9.3. Container restart vs Pod recreation

Nếu Secret được inject qua env tại Pod creation, một container restart trong **cùng Pod** có thể lấy env từ Pod/container runtime config đã được khởi tạo trước; để chắc chắn rollout secret mới theo đúng semantics, thường cần **Pod recreation có kiểm soát** và xác minh. Đừng tự coi restart container bằng exec/kill là chiến lược rotation an toàn. Với controller, thay Pod template annotation/revision và rolling rollout theo owner-approved process; kiểm Deployment/StatefulSet/CronJob cùng dùng Secret.

### 9.4. `imagePullSecrets` là credential để kéo image, không phải token runtime app

Secret type `kubernetes.io/dockerconfigjson` chứa registry auth thông tin cho kubelet/container runtime; nó không được xem là credential ứng dụng gọi API. Cập nhật/revoke pull secret có thể ảnh hưởng new Pod scheduling/pulls, **nhưng không làm Pods đã chạy mất quyền truy backend** và không xoá layers đã cache. Registry robot token vẫn phải revoke tại registry, không chỉ xóa hoặc đổi K8s Secret.

### 9.5. Không kiểm secret bằng lệnh in nội dung

Tránh các lệnh sau trên data thật:

```text
# KHÔNG CHẠY trên hệ thống thật:
kubectl get secret <name> -o yaml
kubectl get secret <name> -o jsonpath='{.data.password}' | base64 -d
kubectl exec <pod> -- printenv
docker inspect <container>    # có thể chứa env/credentials
```

Các lệnh in raw secret/Env có thể làm leak sang terminal history, CI logs, chat hoặc ticket. Dùng **metadata-only views**, issuer version IDs và application-level safe health probes; để identity owner test old/new credentials mà không tiết lộ giá trị.

### 9.6. Ví dụ Pod consumption an toàn — chỉ minh họa

```yaml
# SAMPLE; Secret thực tế phải do backend/owner provision.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: payments-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: invoice-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile: {type: RuntimeDefault}
      containers:
        - name: app
          image: registry.example.invalid/payments/invoice-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: {drop: ["ALL"]}
          volumeMounts:
            - name: db-credentials
              mountPath: /run/secrets/db
              readOnly: true
          resources:
            requests: {cpu: 100m, memory: 128Mi}
            limits: {cpu: 500m, memory: 256Mi}
      volumes:
        - name: db-credentials
          secret:
            secretName: invoice-db-credentials
```

Đây là mẫu cấu hình không có Secret value và image digest chỉ là placeholder. **Việc mount Secret as volume không đảm bảo app reload**; phải test behavior thực tế. Image đã ký và Secret đã thay cũng không thay thế permissions/NetworkPolicy/DB authorization.

### 9.7. Khi rollback một release, đừng rollback credential cũ

Một bản Git tag cũ có thể chứa tham chiếu tới secret version cũ, image digest bị ảnh hưởng hoặc config quay lại dùng static token. **Rollback application code** không đồng nghĩa rollback identity/trust data. Trước rollback, review image signature/digest, Secret references và backend revocation status; dùng manifest bản cũ **đã cập nhật credential policy** nếu cần, không tái kích hoạt compromised token vì “trước kia chạy tốt”.

## 10. Image bị ảnh hưởng: nhận diện bằng digest thay vì tag

### 10.1. Tag thay đổi được; digest định danh nội dung

OCI image thường có `repository:tag` (tên tiện dùng) và `repository@sha256:<digest>`. **Tag có thể được đẩy lại sang digest khác**; digest chỉ tới một manifest hoặc manifest index cụ thể và là identifier ổn định theo bytes. Nếu incident liên quan digest `sha256:aaa...`, deny `:latest` sẽ không đủ: attacker có thể trỏ tag khác tới cùng digest hoặc Pod dùng digest trực tiếp. Đồng thời nếu `:latest` đổi sang image sạch, chặn cả tag vĩnh viễn có thể làm tê liệt recovery mà chưa chặn mọi refs tới digest cũ.

### 10.2. Image index / manifest list và multi-architecture

Image multi-platform có **index digest** và các **child manifests/layers theo architecture**; kubelet/runtime lựa chọn artifact phù hợp với node. Inventory phải phân biệt `index digest`, platform-specific manifest digest và các `imageID` được runtime báo. Một chỉ số blocked digest ở index có thể cần mở rộng kiểm children; chặn một child manifest có thể không chặn các platform còn lại nếu incident ảnh hưởng toàn release. Không suy `imageID` luôn bằng nguyên xi digest ghi trong Deployment: tùy runtime, tag reference, manifest type và image resolution.

### 10.3. Bảng scope của một image finding

| Thuộc tính | Giá trị cần thu | Mục đích |
| --- | --- | --- |
| Repository | Registry/project/name | Xác định account/repository và permissions |
| Tag history | Tag → digest trước/sau compromise | Tìm các aliases mutable |
| Index digest | sha256:... nếu multi-platform | Liên kết toàn release index |
| Platform manifest digests | sha256... per OS/arch | Liên kết các nodes/pulls |
| ImageID/content digest | Live Pod/container runtime identity | Xác nhận container đang chạy thực sự |
| SBOM/provenance | Components, builder, source/revision | Điều tra supply-chain route |
| Signatures/attestations | Issuer/subject/key/CI run | Xác định signer trust compromised |
| Build timestamps/audit | Push/pull events, actor/IP | Khoanh khoảng exposure |
| Kubernetes refs | Deployments/Jobs/DaemonSets/Pods/init/ephemeral | Tìm toàn bộ consumers |

### 10.4. Registry deletion/quarantine không làm dừng Pods đã chạy

Một container đã start tiếp tục thực thi image layers của nó ngay cả nếu registry xóa manifest, đổi tag hoặc revoke credentials. Tùy `imagePullPolicy`, runtime cache và registry access, những Pods mới có thể vẫn start từ local layers hoặc bị `ImagePullBackOff`. `imagePullPolicy: Always` yêu cầu kubelet/runtime thực hiện pull/resolve mỗi khi start container, **nhưng không thay thế denylist admission hay signature verification**; image có thể được dùng từ cache nếu digest/layers đã có theo runtime behavior. Xem <https://kubernetes.io/docs/concepts/containers/images/>.

### 10.5. Quy trình xác minh toàn bộ workload tham chiếu affected digest

1. Từ release metadata lấy exact digest/index/child manifests theo platform; lưu trong IR case, không chỉ tag.
2. Quét **controller Pod templates**: Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, Helm hooks, custom operators.
3. Quét **actual Pods/container statuses**: main, init, sidecars và ephemeral containers, `imageID`, `containerID`, Pod UID và node.
4. Đối chiếu cluster/registry/GitOps/builder caches; một số images đã pull trên nodes nhưng không còn Pods.
5. Kế hoạch containment **theo affected digest, signer, repo và trust policy**; không chỉ “delete tag”.
6. Theo dõi Pods còn chạy, tình trạng xử lý, rollout verified digest mới và alert new admissions.

### 10.6. Không tự sử dụng image bị nghi compromise để “xác minh”

Đừng chạy `docker run`/`kubectl run` image bị ảnh hưởng hoặc execute image entrypoint trên môi trường chung chỉ để xem nó có độc không. Dùng **offline metadata/signature/SBOM/scanning, approved malware analysis sandbox** nếu đội chuyên trách yêu cầu, và preserve evidence. Pull một image nghi compromise cũng có thể là hành động có rủi ro operational/forensics; chỉ làm dưới IR policy.

## 11. Chặn image qua nhiều lớp, không chỉ registry

### 11.1. Thứ tự phòng vệ theo ranh giới

| Lớp | Có thể kiểm soát | Không tự làm được |
| --- | --- | --- |
| CI/release gate | Không publish/promote/signed release chứa digest/identity bị chặn | Chặn mọi Pod đã chạy |
| Registry quarantine/access | Hạn pull/push/manifest access theo repo/identity | Hủy layers cached trên nodes, dừng processes |
| Kubernetes admission policy | Từ chối **Pod creation/update/subresource** mang digest/ref không được phép khi rule đúng scope | Tự động sửa Pods đang chạy |
| Signature/provenance verification | Chỉ chấp nhận image signer/builder/release attestation được duyệt | Chứng minh runtime code không bị exploit |
| Runtime inventory/controller reconciliation | Phát hiện và replace affected Pods/controllers | Vô hiệu token đã bị lộ |
| Network/identity containment | Hạn egress/API permissions khi chờ rollout | Thay image code hoặc loại mã độc khỏi node |

### 11.2. Admission phải áp ở đúng thời điểm

ValidatingAdmissionPolicy (CEL), admission webhooks, Kyverno/Gatekeeper hoặc product-specific policy có thể từ chối Pod nếu reference/digest vi phạm. Nhưng **admission kiểm API request**, không tự can thiệp process đã start. Nó cũng không mặc định kiểm mọi controller template/CRD: một Deployment có thể được lưu nhưng Pods tạo sau đó bị từ chối, gây rollout outage. Cần **CI template scan trước deploy + admission deny ở Pod create + live runtime scan**. Rule cho `ephemeralcontainers` và `image volumes` cần kiểm support/version riêng, tránh giả coverage đầy đủ.

### 11.3. CEL chỉ kiểm được fields có trong request, không tự xác thực chữ ký OCI

Một rule CEL kiểu `object.spec.containers.all(c, !blockedDigests.exists(d, c.image.contains(d)))` có thể kiểm **chuỗi image trong PodSpec** nếu denylist được cung cấp, nhưng không chứng minh tag đã resolve tới digest nào, không verify remote OCI signature và không tự truy registry. Để bảo vệ mạnh phải **require immutable digest references**, kiểm signature/provenance bằng component có quyền registry/trust store phù hợp, và ràng image mutation/defaults. Nếu mọi image references được phép dùng tags mutable, một denylist string digest có thể bỏ lỡ aliases.

### 11.4. Pseudocode policy tổng thể

```text
# POLICY DESIGN PSEUDOCODE -- KHÔNG PHẢI YAML/KYVERNO/CEL CÓ THỂ APPLY.
for each Pod image source (containers, initContainers, ephemeralContainers):
    resolve canonical OCI digest using trusted verification service
    include index digest and platform-specific manifest when relevant
    if digest in incident_blocklist:
        DENY with incident_id + digest + policy_version
    else if signing_identity or provenance trust is revoked:
        DENY with signer/builder reason
    else if image is not pinned to an approved digest:
        DENY or HOLD according to namespace risk tier
    else:
        ALLOW only if image policy is satisfied

# Separately inspect controller templates, image volumes and running Pod imageIDs.
# Fail/timeout behavior and exceptions require explicit security approval.
```

### 11.5. Fail-open/fail-closed và thời gian sống của blocklist

Nếu admission webhook không truy được registry/trust policy, “allow on error” có thể cho image bị chặn đi qua; “deny on error” có thể gây outage cho mọi Pod tạo mới. Chọn theo risk tier, high availability, caching/trust data freshness, `failurePolicy`/timeouts và break-glass workflow. **Blocklist phải được cập nhật atomically theo IR case revision**, có timestamp, owner và test rollback. Không tự gỡ blocklist chỉ vì registry tag được đổi.

### 11.6. Phối hợp với GitOps và autoscaler

Nếu Deployment template vẫn tham chiếu digest cũ, controller có thể tiếp tục cố tạo Pod và admission deny liên tục; trong khi đó GitOps có thể revert hotfix. **Sửa source-of-truth** theo approved artifact và deploy; ghi old/new digest, controller revision, rollout events và sample Pod imageIDs. Autoscaler/Job/CronJob có thể bất ngờ tạo Pods từ template chưa cập nhật, nên inspect scheduled workloads dù hiện tại chưa có running Pod.

### 11.7. ImagePullPolicy và image cache không phải cơ chế revoke

`IfNotPresent` có thể dùng image cached tại node; `Never` chỉ dùng local cache; `Always` buộc runtime kiểm pull/resolve nhưng vẫn có cache reuse và không tự kiểm signature. `AlwaysPullImages` admission giúp enforce pull authorization khi tạo Pods trong cluster đa tenant nhưng **không chặn riêng compromised digest theo cryptographic identity**. Để containment, cần admission deny theo image identity, trusted signer policy, runtime inventory và rollout; registry policy/caching là lớp bổ sung.

### 11.8. Chữ ký bị compromise phải đánh giá theo thời gian và scope

Nếu signer key/builder identity bị lộ từ T0 tới T1, nhiều images ký trong window đó có thể cần **quarantine/reverify**; không chỉ digest đầu tiên gây alert. Cần registry audit/build provenance để xác định giới hạn. Phát hành signer mới, cập nhật trust policy và build artifacts mới từ môi trường sạch. Nếu không thể phân biệt trusted và suspect artifacts, đánh dấu `UNKNOWN_TRUST` và yêu cầu owner phê duyệt risk-tier handling.

## 12. Phối hợp ba hành động trên timeline có điểm kiểm

### 12.1. Hành động có phụ thuộc, không thực hiện tùy ý

Ví dụ một registry robot token có quyền `push` bị lộ, attacker có thể push image giả vào một release tag. Runbook không nên chỉ đổi token rồi cho GitOps tiếp tục chạy từ tag mutable: manifest có thể đã trỏ tới digest không tin cậy. Cần đồng thời **ngăn publish mới, chặn affected artifact, giữ logs và xây lại release từ source/builder tin cậy**; kiểm mọi Pod đã nhận artifact cũ.

```mermaid
flowchart TD
  DET[Detect CI registry/token/image incident] --> SNAP[Preserve registry + CI + K8s evidence]
  SNAP --> HOLD[Approved hold affected release channel]
  HOLD --> R1[Revoke leaked publisher token & reduce scope]
  HOLD --> R2[Block compromised digest/index/signing identity]
  R1 --> NEW[Issue new least-privilege publisher credential]
  R2 --> CLEAN[Rebuild from trusted source & trusted builder]
  NEW --> SIGN[Sign/attest clean digest with approved signer]
  CLEAN --> SIGN
  SIGN --> TEST[Canary: old denied / new allowed / digest denied / clean admitted]
  TEST --> ROLL[Approved controlled workload rollout]
  ROLL --> CHECK[Inspect all running Pod imageIDs, secrets, sessions, audit]
  CHECK --> CLOSE{Evidence complete?}
  CLOSE -->|No| INVESTIGATE[Keep incident open; record gap]
  CLOSE -->|Yes| DONE[Recovery + monitoring + postmortem]
```

### 12.2. Một trình tự thực tế theo pha

| Pha | Owner | Đầu vào | Hành động được duyệt | Exit criteria |
| --- | --- | --- | --- | --- |
| TRIAGE | IR commander | Alert, time window, asset IDs | Phân loại exposure vs misuse, chỉ định owners | Impact map, case ID, confidence |
| FREEZE | CI/registry owner | Affected repo, project, digest | Hold release lane, hạn publish identity | Không có unauthorized promotion mới |
| PRESERVE | Forensics/IR | Audit/CI/registry/K8s | Chụp metadata/logs và chain of custody | Evidence reference + hashes |
| CREDENTIAL | Identity/DB/registry owners | Old credential IDs/scopes | Revoke/rotate theo verifier và owner approval | Old negative + new positive |
| ARTIFACT | Supply-chain security | Index/child digests, signer | Block affected digests, update trust/release | Negative admission + clean positive |
| RUNTIME | SRE/Kubernetes owner | Live Pods, imageIDs, sessions | Rolling replacement/containment; node review nếu cần | Không còn unmanaged affected running instance |
| RECOVERY | Service owner | Trusted release + new credentials | Canary then rollout + SLO checks | Business ops restored, policies effective |
| CLOSE | IR commander | Full test matrix | Residual risk/retention/postmortem | Evidence-backed closure |

### 12.3. Time-bounded change approvals

Các quyết định phải ghi **who/what/where/when/why/how**: exact registry repo, digest, namespace, SA/credential ID, test, blast radius, rollback và expiry. Một emergency exception cho phép **trusted new digest** có thể cần để phục hồi, nhưng không được mở `allow all images` hoặc bật `privileged` toàn namespace. Audit mọi break-glass và tự động cảnh báo nếu exception chưa được gỡ trước deadline.

### 12.4. Bốn phép kiểm bắt buộc

1. **Old token negative:** đúng credential cũ (hoặc bằng chứng issuer đã vô hiệu credential) bị từ chối ở đúng verifier và phạm vi nguy hiểm.
2. **New token positive:** consumer được phép hoạt động với credential mới, không có broad extra privilege.
3. **Affected image negative:** new Pod theo các references tới affected digest bị admission/CI gate từ chối theo policy active.
4. **Trusted image positive + runtime inventory:** approved clean digest được deploy và live Pod `imageID`/container IDs được xác minh; Pods cũ đã được xử lý theo scope.

Nếu chưa làm được kiểm nào, trạng thái tổng thể là **`PARTIAL_CONTAINMENT` hoặc `INCONCLUSIVE`**, không phải `RESOLVED`.

### 12.5. Đừng trộn token rotation với signing-key rotation

Registry robot token dùng để push/pull khác signing private key hoặc OIDC signer identity. Thu hồi PAT có thể ngăn push mới nhưng **không làm chữ ký cũ mất trust**; thay root CA signer có blast radius rộng và ảnh hưởng policy của nhiều teams. Lập change plan riêng cho publisher credential, image signer/trust policy và workload pull identity; mỗi dòng có owner/test/rollback.

### 12.6. Phục hồi bằng image đã xác minh, không phải chỉ “image mới hơn”

Một image tag có timestamp mới nhưng được build trên runner compromised không phải trusted. Baseline recovery cần source revision đúng, trusted builder, immutable digest, dependency/SBOM scan, signer/policy mới, admission pass và canary behavior. Đánh giá secrets trong build logs/layers/cache và **rebuild** nếu có contamination; không chỉ đổi tag để tạo cảm giác đã sửa.

## 13. Lab A — kiểm logic thu hồi và chặn image trên dữ liệu JSONL giả lập

### 13.1. Mục tiêu và điều kiện thực hành

Lab này **hoàn toàn offline**. Người học không cần registry, cluster, cloud IAM, network, root hay token thật. Dữ liệu JSONL dùng **identifier và digest giả**. Học viên dùng `jq` trên máy học tập (nếu được phép) để kiểm rule logic, phân biệt authentication/authorization và việc runtime còn instance. Không gọi bất kỳ API thật.

Các `sha256` trong fixture là **64 ký tự a/b cố ý** cho dễ đọc, không đại diện artifact thật. `credential_id` là tên giả, **không phải bearer token**.

### 13.2. Tạo dữ liệu học tập bằng cách sao chép khối JSONL

Lưu **chính xác 11 dòng** bên dưới thành `ir-events-lab.jsonl` trong thư mục sandbox cá nhân. Đây là bước của người học, không phải file mà worker tạo ra ngoài bài Markdown.

```jsonl
{"id":"evt-101","kind":"auth","credential_id":"registry-robot-v1","phase":"before","operation":"push","result":"ALLOW","verifier":"sandbox-registry"}
{"id":"evt-102","kind":"auth","credential_id":"registry-robot-v1","phase":"after","operation":"push","result":"DENY","verifier":"sandbox-registry"}
{"id":"evt-103","kind":"auth","credential_id":"registry-robot-v2","phase":"after","operation":"push","result":"ALLOW","verifier":"sandbox-registry"}
{"id":"evt-104","kind":"auth","credential_id":"registry-robot-v2","phase":"after","operation":"admin-delete","result":"DENY","verifier":"sandbox-registry"}
{"id":"evt-105","kind":"auth","credential_id":"payments-db-v1","phase":"after","operation":"db-read","result":"DENY","verifier":"sandbox-database"}
{"id":"evt-106","kind":"auth","credential_id":"payments-db-v2","phase":"after","operation":"db-read","result":"ALLOW","verifier":"sandbox-database"}
{"id":"evt-201","kind":"image","reference":"demo/payments/invoice@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","phase":"new-admission","result":"DENY"}
{"id":"evt-202","kind":"image","reference":"demo/payments/invoice@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","phase":"new-admission","result":"ALLOW"}
{"id":"evt-203","kind":"image","reference":"demo/alias/invoice@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","phase":"new-admission","result":"DENY"}
{"id":"evt-204","kind":"image","reference":"demo/payments/invoice@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","phase":"running-pod-inventory","result":"STILL_RUNNING"}
{"id":"evt-205","kind":"image","reference":"demo/unresolved:release","digest":null,"phase":"new-admission","result":"INCONCLUSIVE"}
```

### 13.3. Bài 1 — số lượng sự kiện và tình trạng ban đầu

```bash
# LOCAL ONLY: không gửi request đến registry hay Kubernetes API.
jq -s '{
  records: length,
  auth_events: ([.[] | select(.kind == "auth")] | length),
  image_events: ([.[] | select(.kind == "image")] | length),
  explicit_denials: ([.[] | select(.result == "DENY")] | length),
  unresolved_image_refs: ([.[] | select(.kind == "image" and .digest == null)] | length)
}' ./ir-events-lab.jsonl
```

**Expected:** `records=11`, `auth_events=6`, `image_events=5`, `explicit_denials=5` (old robot, new robot admin-delete, old DB, affected digest under two refs), `unresolved_image_refs=1`. Chỉ là **count synthetic records**, không chứng minh production đã revoke thành công.

### 13.4. Bài 2 — test negative của old credentials

```bash
jq -cr '
  select(.kind == "auth")
  | select(.phase == "after")
  | select(.credential_id | endswith("-v1"))
  | {id, verifier, credential_id, operation, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-102` và `evt-105`, đều `DENY`. Không gọi hai events này là bằng chứng revoke trên toàn hệ thống: registry và database là **hai verifiers khác nhau**, và những operations khác/active sessions chưa được dataset kiểm.

### 13.5. Bài 3 — test positive *và* giới hạn scope của new credential

```bash
jq -cr '
  select(.kind == "auth" and .phase == "after")
  | select(.credential_id | endswith("-v2"))
  | {id, verifier, credential_id, operation, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-103` registry push `ALLOW`, `evt-104` admin-delete `DENY` và `evt-106` DB read `ALLOW`. Một credential mới “hoạt động” nhưng cũng có quyền xóa registry không cần thiết **không đạt least privilege**; fixture giúp kiểm điểm đó.

### 13.6. Bài 4 — chặn theo digest, không theo tag/repository alias

```bash
jq -cr '
  select(.kind == "image")
  | select(.digest == "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
  | {id, reference, phase, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-201` và `evt-203` đều `DENY` cho new admission dù repo alias khác; `evt-204` có cùng digest nhưng `STILL_RUNNING` trong runtime inventory. Vì vậy câu “affected image đã bị loại hoàn toàn” vẫn **sai**. Negative admission chỉ chặn request mới; running instances phải xử lý riêng.

### 13.7. Bài 5 — image reference không resolve được

```bash
jq -cr '
  select(.kind == "image" and (.digest == null or .result == "INCONCLUSIVE"))
  | {id, reference, digest, phase, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-205` là `INCONCLUSIVE`, không phải `ALLOW`. Trong cluster thật, tag mutable hoặc registry outage có thể khiến verifier không biết digest; policy quyết định fail-closed/approved exception theo risk tier, không tự cho qua vì digest field trống.

### 13.8. Viết báo cáo kết quả Lab A

```yaml
exercise_id: IR-CONTAINER-LAB-A
data_source: SYNTHETIC_JSONL
expected_records: 11
observed_records: NOT_RUN
old_registry_credential_denied: NOT_RUN
old_db_credential_denied: NOT_RUN
new_credential_positive: NOT_RUN
new_credential_least_privilege_negative: NOT_RUN
affected_digest_blocked_under_aliases: NOT_RUN
affected_running_instance_detected: NOT_RUN
unknown_digest_kept_inconclusive: NOT_RUN
secret_values_used: false
actual_cluster_or_registry_api_called: false
result: NOT_RUN
```

Học viên chỉ chuyển `NOT_RUN` thành `PASS` nếu đã thực sự chạy các lệnh trên **file synthetic**, quan sát đúng expected outputs và ghi kết quả. Lab không chứng minh bảo mật của cluster production hoặc cho phép thực hiện thao tác phá hoại.

## 14. Lab B — tabletop xoay vòng bí mật qua hai phiên bản

### 14.1. Mục đích, mô hình và giới hạn

Lab B là bài tập **trên giấy/Markdown**, không tạo token, không kết nối database/registry thật. Giả định app `invoice-api` đang dùng database credential `db-v1` trong Kubernetes Secret. `db-v1` được báo lộ trong log; database hỗ trợ hai tài khoản song song, nhưng một Job quan trọng vẫn dùng env var được inject lúc start.

**Mục tiêu:** chọn thứ tự containment/rotation, phát hiện mọi consumers, không để old credential tồn tại vô thời hạn, kiểm cả positive/negative test và điều kiện an toàn rollback.

### 14.2. Input tình huống

```yaml
exercise_id: IR-CONTAINER-LAB-B
scenario: SUSPECTED_DB_PASSWORD_EXPOSURE
environment: FICTIONAL_TABLETOP
credential_old_id: payments-db-v1
credential_new_id: payments-db-v2
backend_supports_parallel_accounts: true
compromise_confirmed: false
active_attacker_signal: false
affected_consumers:
  - deployment/payments-lab/invoice-api
  - cronjob/payments-lab/daily-settlement
  - workflow/ci-payments-e2e-test
delivery_methods:
  invoice-api: secret-volume
  daily-settlement: env-var
  ci-payments-e2e-test: ci-secret-store
expected_containment: rotate-then-revoke-with-short-approved-overlap
old_sessions_reviewed: false
approval: NOT_ASSIGNED
```

Đây là một giả định **không có attacker active**; với xác nhận lộ mức rất cao hoặc đang bị lạm dụng, câu trả lời có thể là **revoke-first** theo owner decision, dù gây outage.

### 14.3. Bài 1 — phân tích ba consumers và hành động riêng

| Consumer | Giá trị cũ có thể nằm ở đâu? | Hành động rotation trên hệ thật cần owner phê duyệt | Positive test |
| --- | --- | --- | --- |
| `invoice-api` Deployment | Secret volume, process config/cache, DB pool | Cập nhật approved secret backend, xác minh projection, app reload/rollout | Canary tạo connection bằng `db-v2` trên DB test |
| `daily-settlement` CronJob | Env lúc Job Pod được tạo, cấu hình CronJob và job đang chạy | Cập nhật Secret + kiểm future Jobs, xử lý active Job riêng | Future scheduled run dùng account mới |
| `ci-payments-e2e-test` | CI secret store, runner cache, job logs | Revoke old CI variable/lease, thay bằng short-lived identity nếu phù hợp | CI test có quyền đúng schema test |

Một Pod env var không nhận secret update tự động; một Secret volume projection có thể cập nhật nhưng **process không chắc đã reload**. CronJob không chạy liên tục; nếu chỉ kiểm Deployment, recovery có thể fail vào lần schedule kế tiếp.

### 14.4. Bài 2 — thứ tự đúng và rollback path

**Thứ tự minh họa cho risk tier trong input:** 

1. Ghi approval và giữ DB/audit evidence trước thao tác destructive.
2. Hạn network/DB grants cũ nếu có cách giảm rủi ro trong overlap.
3. Tạo `db-v2` với least privilege, lưu trong approved secret manager.
4. Đồng bộ `db-v2` cho từng consumer đã liệt kê; không in giá trị.
5. Positive test theo từng consumer và monitoring error/reconnect rate.
6. Thu hồi `db-v1` tại **DB server** trước overlap deadline.
7. Negative test `db-v1` ở sandbox identity, rà active DB sessions, pool và delayed Jobs.
8. Theo dõi 24h hoặc thời hạn approved có căn cứ theo transaction/cron schedule; không tự chọn giá trị cố định cho production.

Nếu rollback code, **không được kích hoạt lại `db-v1` đã lộ**. Fix forward bằng code đã tương thích `db-v2` hoặc dùng temporary least-privilege identity được approve. Nếu mất khả dụng sau revoke-first, báo incident commander và sử dụng recovery protocol, không khôi phục credential compromised vì convenience.

### 14.5. Bài 3 — xác định trạng thái cuối

Giả định sau rollout:

- `invoice-api` canary dùng `db-v2` thành công.
- `daily-settlement` CronJob template đã cập nhật, nhưng **một Job cũ đang chạy** với session `db-v1` chưa xử lý.
- CI e2e test đã chuyển `db-v2` và không còn log giá trị.
- Backend đã revoke `db-v1` cho new connections, nhưng không có evidence active sessions đã chấm dứt.

**Kết luận đúng:** `PARTIAL_CONTAINMENT`, không phải `ROTATION_VERIFIED`; cần xử lý active Job/session theo owner và kiểm backend grants. “New key works” không chứng minh “old key no longer works everywhere”.

### 14.6. Worksheet Lab B

```yaml
lab: SECRET_ROTATION_TABLETOP
approval_recorded: NOT_DONE
old_credential_backend_disabled: NOT_RUN
new_secret_version_created: NOT_RUN
deployment_new_credential_positive: NOT_RUN
cronjob_next_execution_checked: NOT_RUN
ci_runner_secret_store_updated: NOT_RUN
active_sessions_reviewed: NOT_RUN
old_credential_negative_verified: NOT_RUN
backup_and_log_exposure_assessed: NOT_RUN
result: INCONCLUSIVE
```

### 14.7. Câu hỏi phản biện

- Nếu attacker active trong lúc overlap, chiến lược phải đổi ra sao?
- Nếu DB chỉ hỗ trợ đúng một password trên một user, có thể dual-account migration hay cần maintenance?
- Nếu Secret CSI driver báo sync OK nhưng app vẫn dùng connection cũ, cần evidence ở tầng nào?
- Nếu encryption key bị lộ thay vì password, tại sao không thể xóa key cũ ngay?
- Nếu một Job đã schedule trước khi Secret đổi, job đó sẽ dùng gì?

**Đáp án chung:** Đánh giá verifier/backend, active sessions, Pod lifecycle và phụ thuộc dịch vụ. Không suy từ một Kubernetes Secret resourceVersion hoặc CI green build rằng mọi consumers đã thay.

## 15. Lab C — kiểm kê Kubernetes runtime và image references chỉ đọc

### 15.1. Phạm vi và quyền

Lab C chỉ dành cho **cluster sandbox có owner cấp phép đọc metadata**. Không cài admission webhook, không đổi Namespace labels, không xóa Secret/Pod/image, không tạo ServiceAccount token và không thu runtime socket. Nếu không có quyền đọc trong namespace đã phê duyệt, ghi `NOT_RUN/NOT_AUTHORIZED` và tiếp tục bằng dataset giả của Lab A.

### 15.2. Preflight trước khi truy Kubernetes

```bash
# READ ONLY. Xác nhận kubeconfig thật sự trỏ sandbox theo platform owner.
kubectl config current-context
kubectl auth can-i list pods -n <approved-namespace>
kubectl auth can-i list deployments -n <approved-namespace>
kubectl auth can-i list jobs -n <approved-namespace>
kubectl auth can-i list serviceaccounts -n <approved-namespace>
```

`can-i=yes` chỉ chứng minh client principal có thể hỏi API verb/resource theo authorizer; không tự chứng minh được phép xử lý dữ liệu của mọi tenant theo chính sách tổ chức. Không dùng `--as`/impersonation nếu không được cấp quyền.

### 15.3. Đọc running Pod image identity và ServiceAccount association

```bash
# READ ONLY: lọc ra thông tin cần thiết; không dump env hoặc Secret values.
kubectl -n <approved-namespace> get pods -o json \
  | jq '[.items[] | {
      pod: .metadata.name,
      pod_uid: .metadata.uid,
      node: .spec.nodeName,
      service_account: .spec.serviceAccountName,
      phase: .status.phase,
      containers: [.status.containerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      init_containers: [.status.initContainerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      ephemeral_containers: [.status.ephemeralContainerStatuses[]? |
        {name, image, imageID, containerID, ready}]
    }]'
```

Đây là **metadata-only read**; trong môi trường thực vẫn có thể lộ internal paths/repo names, nên lưu trong audit store. Một `imageID` có thể biểu diễn resolved manifest digest theo runtime nhưng không đồng nhất luôn với index digest; dùng OCI registry/SBOM provenance để reconcile. Pod không có `containerStatuses` có thể chưa start; không coi nó là “không dùng affected image”.

### 15.4. Đọc controller desired image references

```bash
# READ ONLY: Deployment Pod template references trong namespace đã duyệt.
kubectl -n <approved-namespace> get deployments -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      uid: .metadata.uid,
      revision: .metadata.annotations["deployment.kubernetes.io/revision"],
      containers: [.spec.template.spec.containers[] |
        {name,image,imagePullPolicy}],
      init_containers: [.spec.template.spec.initContainers[]? |
        {name,image,imagePullPolicy}],
      image_pull_secrets: [.spec.template.spec.imagePullSecrets[]?.name]
    }]'
```

Không in dockerconfigjson Secret contents. Cần mở rộng inventory cho DaemonSets, StatefulSets, CronJobs, Jobs, ReplicaSets, custom operators, admission-injected sidecars và image volumes theo API version; chỉ scan Deployment **không đủ** để kết luận toàn cluster sạch.

### 15.5. Kiểm Kubernetes ServiceAccount mapping metadata

```bash
kubectl -n <approved-namespace> get serviceaccounts \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid'
kubectl -n <approved-namespace> get pods \
  -o custom-columns='NAME:.metadata.name,POD_UID:.metadata.uid,SA:.spec.serviceAccountName'
```

Không tạo TokenRequest token chỉ để xem `aud/exp`, không đọc Secret values hoặc `kubectl exec ... printenv`. RoleBindings/ClusterRoleBindings có thể mở quyền gián tiếp, nên nếu suspect token có quyền cao, platform security phải thực hiện effective RBAC review với đúng SA, không chỉ grep một RoleBinding.

### 15.6. Test matrix của Lab C

| ID | Kiểm tra | Expected nếu có quyền | Điều không được suy |
| --- | --- | --- | --- |
| LAB-C-01 | Context/Namespace được owner xác nhận | Scope hợp lệ | “Có quyền list” nghĩa có thể sửa |
| LAB-C-02 | Pod imageID/containerID inventory | Mỗi container có identity khi đã start | Chắc chắn không có cache/binary khác |
| LAB-C-03 | Deployment image refs | Desired template được liệt kê | Pods thực tế đã rollout xong |
| LAB-C-04 | ServiceAccount UID ↔ Pods | Có thể map Pod owner/principal metadata | Token cụ thể đã bị revoke |
| LAB-C-05 | Image digest mapping chưa resolve | `INCONCLUSIVE`/registry metadata pending | Cho phép affected digest |
| LAB-C-06 | Auditor thiếu quyền | `NOT_AUTHORIZED` | “Không có affected Pods” |

### 15.7. Worksheet Lab C

```yaml
exercise_id: IR-CONTAINER-LAB-C
environment: APPROVED_K8S_SANDBOX_ONLY
cluster_context: NOT_VERIFIED
namespace: NOT_PROVIDED
read_only_rbac: NOT_VERIFIED
pod_uid_imageid_inventory: NOT_RUN
controller_template_coverage: NOT_RUN
registry_index_child_digest_mapping: NOT_VERIFIED
serviceaccount_uid_mapping: NOT_RUN
image_admission_policy_status: NOT_VERIFIED
affected_running_pods: NOT_ASSESSED
secret_values_read: false
destructive_operations_executed: false
decision: INCONCLUSIVE
```

### 15.8. Kết luận về phạm vi lab

Lab C **không kiểm hiệu lực thu hồi token** và không chứng minh admission block, vì không có quyền truy backend verifier hoặc tạo policy. Nó chỉ thu các metadata đáng tin theo RBAC được cấp. Muốn xác minh revoke/admission thật cần identity/security owner cung cấp sanitized negative/positive outcomes từ sandbox có policy đã triển khai. Không dùng production credentials hoặc thực hiện destructive commands thay cho thiếu evidence.

## 16. Lab D — xác minh admission deny bằng server-side dry-run trong sandbox được phê duyệt

### 16.1. Mục tiêu và nguyên tắc

Đây là **lab tùy chọn**, chỉ thực hiện nếu platform owner đã provision **namespace sandbox và admission policy chặn digest giả**. Người học **không tạo/sửa policy**. Kiểm bằng `--dry-run=server`, không tạo Pod thật và không yêu cầu pull image. Nếu không có sandbox/policy đúng scope, thay bằng bảng mô phỏng và đánh dấu `NOT_RUN`. 

Lưu ý: server-side dry-run **có thể gọi admission webhooks được khai báo không side effects**, nhưng không lưu object; nếu webhook không hỗ trợ dry-run, request có thể bị từ chối vì lý do đó. Chỉ sử dụng với cluster/sandbox đã được phê duyệt, không thử trên production để đo ảnh hưởng chính sách.

### 16.2. Precondition bắt buộc

- Platform cung cấp cluster context và namespace sandbox, owner xác nhận **không chứa dữ liệu/người dùng thật**.
- Có test-only denylist đã được platform triển khai: digest `sha256:aaaaaaaa...` thuộc bài tập bị deny; digest `sha256:bbbbbbbb...` thuộc approved test release được allow.
- Image admission policy đã có `policy_revision`, signature/trust behavior được test riêng.
- User có quyền gửi Pod create dry-run; nếu RBAC từ chối, không thể kết luận image admission policy đang hoạt động.
- Không có admission namespace exclusion/exception không rõ.
- Cả hai fixtures dùng cùng Pod securityContext hợp lệ để tránh PSA deny gây nhiễu.

### 16.3. Negative fixture — image digest bị chặn

```yaml
# FILE: blocked-pod-fixture.yaml
# NEGATIVE, CHỈ DÙNG --dry-run=server trong SANDBOX phê duyệt.
apiVersion: v1
kind: Pod
metadata:
  name: deny-affected-image-fixture
  namespace: incident-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: synthetic-app
      image: registry.example.invalid/ir/synthetic@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected chỉ khi preconfigured image policy match đúng:** API request bị `DENY` và trả reason mô tả blocked digest/incident policy. Nếu trả `admitted`, đó là **FAIL của expected deny** (hoặc chưa có policy đúng scope); **không bỏ `--dry-run=server` để “thử lại”.** Một lỗi `Forbidden` từ RBAC hoặc `PodSecurity` không phải bằng chứng image deny.

### 16.4. Positive fixture — image clean được duyệt

```yaml
# FILE: clean-pod-fixture.yaml
# POSITIVE, CHỈ DÙNG --dry-run=server; digest là test placeholder.
apiVersion: v1
kind: Pod
metadata:
  name: allow-clean-image-fixture
  namespace: incident-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: synthetic-app
      image: registry.example.invalid/ir/synthetic@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

Trong một admission policy **chỉ kiểm image reference/digest string**, positive có thể được admit dù image không có thực (vì Pod chưa pull). Nếu policy gọi external registry/signature verifier, test image phải là artifact **có thật trong registry lab và được signer/trust cho phép**; các placeholder trên có thể bị reject vì không resolve được, không có nghĩa image sạch bị chặn sai. Điều này phải ghi rõ trước khi chạy.

### 16.5. Lệnh dry-run, không persist

```bash
# Chỉ trên SANDBOX được platform cấp rõ và đã xác nhận context.
kubectl config current-context
kubectl get namespace incident-lab --show-labels
kubectl auth can-i create pods -n incident-lab

# KHÔNG bỏ --dry-run=server. Các files phải là fixture do lab tạo.
kubectl apply --dry-run=server -f ./blocked-pod-fixture.yaml
kubectl apply --dry-run=server -f ./clean-pod-fixture.yaml
```

Các lệnh trên không tạo Pod thường trực. Không dùng `kubectl create/apply` thật, `kubectl delete` hay sửa admission webhook để ép expected output. Nếu một third-party admission component không hỗ trợ dry-run, ghi `NOT_RUN/INCONCLUSIVE` và nhờ owner hỗ trợ; không chuyển sang live apply trên production.

### 16.6. Expected vs observed

| ID | Fixture | Expected nếu image policy hoạt động | Điểm phải điều tra khi sai |
| --- | --- | --- | --- |
| LAB-D-01 | Blocked digest `aaaa...` | DENY bởi image incident policy | Policy selector, denylist version, digest normalization, pod scope |
| LAB-D-02 | Clean digest `bbbb...` | ALLOW bởi image policy | Registry/signer/other admission/quotas |
| LAB-D-03 | Không đủ RBAC create Pods | RBAC DENY | Không coi là image-policy PASS |
| LAB-D-04 | Namespace chỉ có PSA warn | Warning không chặn image | Cần separate image policy |
| LAB-D-05 | Registry inaccessible | Có thể DENY/FAIL theo failurePolicy | Ghi failure-mode evidence, không gán clean/blocked |
| LAB-D-06 | Existing running affected Pod | Admission không tự terminate | Cần independent running Pod inventory/approved rollout |

### 16.7. Worksheet Lab D

```yaml
exercise_id: IR-CONTAINER-LAB-D
mode: OPTIONAL_APPROVED_SERVER_SIDE_DRY_RUN
cluster_context: NOT_VERIFIED
namespace: incident-lab
image_policy_revision: NOT_VERIFIED
synthetic_block_digest_configured: NOT_VERIFIED
synthetic_clean_digest_approved: NOT_VERIFIED
auditor_create_dryrun_permission: NOT_VERIFIED
blocked_fixture_response: NOT_RUN
blocked_by_specific_image_policy: NOT_VERIFIED
clean_fixture_response: NOT_RUN
other_admission_denials_excluded: NOT_VERIFIED
existing_pod_imageid_inventory: NOT_RUN
result: INCONCLUSIVE
```

**Không biến một dry-run thành bằng chứng tất cả runtime images an toàn.** Nó kiểm một request và policy version tại thời điểm đó; cần controller template/Pods imageID và signer trust verification riêng.

## 17. Case study tích hợp: publisher token bị lộ và image tag bị thay

### 17.1. Bối cảnh giả lập

Một repository OCI giả `registry.example.invalid/payments/invoice-api` có tag `stable` trước đây trỏ tới digest **B** (known-good). Một CI job bị nghi leak robot credential có quyền push; sau đó audit phát hiện tag `stable` được cập nhật sang digest **A** (suspicious). Cluster chạy 3 replicas `invoice-api`, trong đó 2 Pods có `imageID` tương ứng A và 1 Pod vẫn chạy B do rollout chưa hoàn tất. CI cũng từng lưu database API token trong job log; chưa có bằng chứng dữ liệu thật bị truy cập.

**Điểm then chốt:** compromise của **publisher credential** và **image artifact** là hai nhánh riêng; database credential leak là nhánh thứ ba. Chặn A/thu hồi robot PAT không tự revoke DB token, và đổi DB token không làm Pod A sạch.

### 17.2. Timeline hư cấu

| Thời điểm UTC (minh họa) | Sự kiện | Bằng chứng cần yêu cầu |
| --- | --- | --- |
| T0 08:00 | Last trusted build B từ source revision được duyệt | Signed provenance, release approval |
| T1 08:12 | CI robot token hiện diện trong debug log | CI run ID, artifact retention, access list |
| T2 08:19 | Registry tag stable đổi B → A | Registry push/tag change audit, actor/token ID |
| T3 08:23 | Một phần Pods rollout thành A | Pod UID/imageID/containerID/node |
| T4 08:26 | Runtime detector ghi exec ngoài baseline | Sanitized eBPF/Falco/CRI events; hook coverage |
| T5 08:32 | IR commander mở case và hold release lane | Incident ticket, approvers, scope |
| T6 08:40 | Old publisher token được revoke theo owner report | Registry issuer status + negative authorization test |
| T7 09:00 | Image digest A được đưa vào denylist | Policy revision + negative dry-run |
| T8 09:15 | DB API credential mới được cấp | Issuer version IDs, no raw secret |
| T9 09:30 | Trusted image C được rebuild và ký lại | New source/builder/signer, SBOM/digest |
| T10 10:00 | Canary rồi rollout production theo IR/SRE approval | Pod imageIDs + availability/error SLO |
| T11 10:30 | Old DB credential bị vô hiệu và sessions được review | Backend logs, session inventory |

Thời điểm là **giả lập**; bài không xác nhận sự kiện thực tế nào. Trước một thao tác thật, phải có decision log/rollback/safe service recovery plan.

### 17.3. Sơ đồ phân nhánh recovery

```mermaid
flowchart TD
    ALERT[Tag stable points to suspicious digest A] --> SNAP[Snapshot audit, Pod imageIDs and source metadata]
    SNAP --> P[Publisher identity compromised?]
    P -->|Yes or likely| R[Revoke publisher token; restrict CI publish]
    P -->|Unknown| T[Investigate token use and registry actor]
    SNAP --> I[Block A index/child digest in release/admission]
    SNAP --> DB[Investigate separate DB credential exposure]
    I --> C[Rebuild clean C from verified source/builder]
    R --> C
    T --> C
    DB --> ROT[Rotate DB credential and verify backend]
    C --> CANARY[Approved canary rollout, clean digest C]
    ROT --> CANARY
    CANARY --> LIVE[Inventory running Pods/Nodes for remaining A]
    LIVE --> D{Old token denied, A absent or isolated, C healthy?}
    D -->|No| HOLD[Keep incident open; remediation gap]
    D -->|Yes| CLOSE[IR signoff and monitoring]
```

### 17.4. Vì sao chỉ đổi tag stable về B chưa đủ?

Tag stable trỏ B lại có thể ngăn pull mới của A từ tag, nhưng Pods đã chạy A vẫn ở node. Một attacker có thể dùng tag khác để trỏ A hoặc tham chiếu digest A trực tiếp. CI/GitOps controller có thể cache resolution, và signer/builder trust có thể đã compromise. Cần **deny index/manifest A**, chạy inventory Pod imageIDs, kiểm artifact B vẫn trusted theo source/signer và xử lý quay vòng credentials.

### 17.5. Vì sao chỉ xóa image A khỏi registry chưa đủ?

Registry delete không tác động container processes đã start và không tự xóa local image cache. Nó còn có thể làm mất bằng chứng artifact/manifest/signature metadata nếu đội IR chưa preserve. Một số external mirrors hoặc registries khác còn giữ image. SRE và IR phải quyết định artifact preservation/quarantine và runtime recovery; không thực hiện cleanup node cache tùy tiện vì có thể phá forensic data hoặc gây sự cố scheduling.

### 17.6. Vì sao không thể gộp publisher PAT và DB password thành “one credential”?

Publisher PAT được registry xác minh; database password được DB xác minh; một `imagePullSecret` chỉ là cách Kubernetes gửi registry auth. Thay PAT phải test repo push/pull, thay DB password phải test application DB operations và active sessions, còn cluster ServiceAccount có thể là identity thứ ba. **Mỗi verifier cần một negative test riêng**; không có “revoke all” một thao tác.

### 17.7. Điều kiện chấp nhận trusted image C

Image C chỉ được promote khi source revision đã review, builder trust được xác thực (không dùng runner cũ chưa xử lý), dependency/SBOM/vulnerability checks được chạy theo policy, signer identity không bị nghi compromised, OCI digest được pin, admission pass, canary health và Pod imageIDs thực tế khớp artifact C. Nếu C được build trên cùng compromised builder nhưng có digest mới, **digest mới không làm mã độc biến mất**.

### 17.8. Check từ IR/SRE sau rollout

- Old registry PAT: backend denied; no unauthorized push since revocation.
- Old DB credential: backend denied; active sessions/jobs được đánh giá.
- A: denylist active ở tất cả admission scopes, không có uncontrolled remaining running Pods.
- B/C: trusted release provenance được xác minh; rollouts và live Pod imageIDs đúng.
- Release pipelines: không có actor ngoài quyền được promote, signer trust và permissions hẹp.
- Application: latency/errors/data integrity/backup restore paths nằm trong ngưỡng được duyệt.
- Monitoring: SIEM/registry/CRI/CNI/runtime logs có coverage, không có ongoing suspicious activity theo known indicators.
- Residual risk: gaps và quyết định chấp nhận rủi ro được owner ghi rõ.

### 17.9. Bảng Gherkin nghiệm thu case study

```gherkin
Feature: Compromised publisher token and image digest containment

Scenario: Old publisher identity no longer authorizes dangerous actions
  Given the incident owner has revoked registry-robot-v1
  When an approved negative test targets the sandbox registry push operation
  Then the registry verifier denies the old credential
  And the evidence records issuer, scope, time and policy revision

Scenario: Replacement principal is least privileged
  Given registry-robot-v2 has only publish rights for a test repository
  When an approved CI job publishes a trusted test artifact
  Then the registry allows that publish
  And unrelated admin-delete operations remain denied

Scenario: Affected digest is blocked under different references
  Given sha256:aaaaaaaa... is in the active incident denylist
  When a sandbox Pod admission request refers to that digest by any approved alias
  Then the image policy denies the request
  And a separately verified clean digest is not rejected by that rule

Scenario: Existing runtime instances are not hidden by admission results
  Given an existing container has imageID mapping to affected digest A
  When the denylist begins enforcing new Pod admission
  Then the existing container is still tracked as affected until handled
  And the incident remains open until runtime inventory is reconciled

Scenario: Secret rotation is complete only after backend verification
  Given consumers have received payments-db-v2
  When the DB credential issuer rejects payments-db-v1
  And approved health checks succeed with payments-db-v2
  And active sessions have been reviewed
  Then the DB credential rotation may be marked VERIFIED
```

Những scenario là **acceptance criteria**, không phải kết quả đang PASS. Khi chuyển thành tests thật, mỗi scenario phải gắn sandbox fixture, owner, policy version, report và điều kiện failure/rollback.

## 18. Theo dõi tiến độ và bằng chứng đóng incident

### 18.1. Không đánh đồng “lệnh chạy thành công” với “rủi ro đã hết”

| Claim | Chứng cứ chưa đủ | Chứng cứ cần thêm |
| --- | --- | --- |
| “Token đã revoke” | API trả 200 cho request revoke | Negative test ở đúng verifier, expiry/cache/session context |
| “Secret đã rotate” | Secret metadata.resourceVersion đổi | Backend new positive, old denied, process/job/CSI/env consumers updated |
| “Image đã chặn” | Registry tag bị xóa | Digest deny active, CI/admission negative, runtime Pod inventory |
| “Pod đã rollout image mới” | Deployment rollout status green | Pod imageIDs/container IDs ở mọi replica/node khớp trusted digest |
| “Signer mới tin cậy” | Cert/signature mới tồn tại | Signer subject/issuer/trust policy, provenance, compromised window reviewed |
| “Không còn lạm dụng” | 0 alerts trong một dashboard | Audit/agent coverage, logs, correlation, known indicators và time window |
| “Đã khôi phục” | HTTP 200 của một endpoint | Business transactions, SLO, dependent CronJobs, backup/rollback tests |

### 18.2. Tách trạng thái theo mỗi asset

```yaml
# SYNTHETIC control dashboard contract - không phải live status.
incident_id: IR-CONTAINER-LAB-008
incident_commander: NOT_ASSIGNED
assets:
  registry_publisher_v1:
    backend_revocation: NOT_VERIFIED
    old_credential_negative: NOT_RUN
    new_credential_positive: NOT_RUN
    privilege_scope_test: NOT_RUN
  payments_db_password:
    new_version_distributed: NOT_VERIFIED
    process_and_cronjob_reload: NOT_VERIFIED
    old_version_disabled: NOT_VERIFIED
    active_sessions_reviewed: NOT_RUN
  image_digest_a:
    index_and_children_identified: NOT_VERIFIED
    ci_release_block: NOT_VERIFIED
    pod_admission_block: NOT_VERIFIED
    existing_pods_remediated: NOT_VERIFIED
  trusted_image_c:
    source_and_builder_verified: NOT_VERIFIED
    signer_verified: NOT_VERIFIED
    canary_health: NOT_RUN
    running_imageids_reconciled: NOT_RUN
evidence_custody: NOT_REVIEWED
final_decision: INCONCLUSIVE
```

### 18.3. Verification control matrix

| Test ID | Mục tiêu | Positive/negative | Nguồn evidence | Owner |
| --- | --- | --- | --- | --- |
| IR-01 | Old registry token denied | Negative | Registry auth audit/test account | Registry owner |
| IR-02 | New registry token works only in scope | Positive + negative outside scope | Registry audit/release job | CI/registry owner |
| IR-03 | Old DB credential no longer accepted | Negative | DB IAM/auth audit | DB owner |
| IR-04 | App new credential works | Positive | Canary business transaction | App SRE |
| IR-05 | Active sessions/cronjob covered | Inventory + targeted test | DB sessions/Job metadata | App/DB owners |
| IR-06 | Affected digest A blocked | Negative | CI/admission policy response | Supply-chain/platform |
| IR-07 | Clean digest C admitted | Positive | Trusted artifact and canary | Platform/SRE |
| IR-08 | No unmanaged running instance A | Inventory | Pod UID/imageID/node/status | SRE/IR |
| IR-09 | Signer provenance trusted | Identity/policy verification | Signature and attestation report | Security |
| IR-10 | No new attacker actions in covered window | Detection with limits | Registry/K8s/cloud/agent audits | SOC/IR |
| IR-11 | Evidence retained and accessible | Custody audit | Case manifest/checksums | Forensics |
| IR-12 | Rollback path does not restore old secret/image | Negative recovery test | GitOps manifests and runbook | Release owner |

### 18.4. Test evidence phải nói rõ phạm vi

Một record tốt gồm `incident_id/test_id`, exact cluster/env, actor/principal ID không bí mật, issuer/verifier, reference digest/Pod UID, expected result, observed response code/denial reason đã redact, test time UTC, policy/source revision, tool version và evidence link access-controlled. Nếu kiểm old credential bằng read operation mà nghi token có push quyền, **read-denied không chứng minh push-denied**; test phải phù hợp nguy cơ nhưng được sandbox hóa.

### 18.5. Mất visibility là một finding riêng

Nếu API audit logs không bật, registry push events đã hết retention, kubelet không cung cấp imageID hoặc Secret consumer không có health probe, có **visibility gap**. Điều này không chứng minh hệ sạch; báo `INCONCLUSIVE` và đề xuất additional controls. Các audit events có thể tự chứa metadata nhạy cảm, cần redaction/retention và chain of custody.

## 19. Sai lầm thường gặp khi thu hồi credential và chặn image

| Ngộ nhận | Điều đúng cần nhớ | Verification phù hợp |
| --- | --- | --- |
| “Đổi Kubernetes Secret là đã revoke token.” | Secret chỉ lưu/phân phối; verifier có thể là registry/DB/cloud | Old credential backend negative |
| “Xóa Pod sẽ revoke mọi credential trong nó.” | Chỉ một số bound tokens gắn Pod; DB/cloud credentials có lifecycle khác | Inventory từng issuer/verifier |
| “TokenRequest JWT nào cũng có API revoke từng token.” | Không có cơ chế Kubernetes central per-token revocation tổng quát | Bound object/SA UID/expiry semantics theo K8s docs |
| “Xóa ServiceAccount là thay đổi an toàn không ảnh hưởng ai.” | Có thể vô hiệu nhiều Pods/CI/automation và thay UID | Consumer inventory, owner/rollback approval |
| “Thu hồi RoleBinding là token đã hết hạn.” | RBAC hạn authorization, JWT có thể còn authenticate | Tách authn và authz negative tests |
| “Xóa legacy token Secret giống xóa một Opaque secret.” | Legacy SA token được Kubernetes API server kiểm; Opaque thường do backend khác kiểm | Kiểm Secret type, issuer, consumers |
| “Mọi ServiceAccount token chỉ dùng kube-apiserver.” | Có thể có custom audience/external relying party | Audience, TokenReview/JWKS/verifier mapping |
| “Access JWT và refresh token cùng hết khi revoke session.” | Self-contained JWT có thể còn sống đến exp nếu verifier không revoke | IdP/provider session behavior và expiry |
| “Rotate cloud IAM source key tức revoke sessions.” | Temporary sessions có thể còn hạn tùy provider | Explicit deny/provider session audit |
| “Một registry PAT chỉ pull image.” | Token có thể có push/delete/admin scopes | Review issuer scopes, audit operations |
| “Cập nhật imagePullSecret đã vô hiệu robot token.” | Credential cũ còn có thể dùng trực tiếp tại registry | Revoke tại registry, old auth negative |
| “Registry auth là token Kubernetes ServiceAccount.” | Hai identity/verifiers khác | Separate records và negative tests |
| “Secret volume update là app lập tức dùng giá trị mới.” | Kubelet eventual propagation và app có cache | Version projection + app/backend positive |
| “Secret env var đổi tự động khi Secret đổi.” | Env của process đã chạy không tự đổi | Controlled Pod recreation/health test |
| “SubPath Secret volume tự cập nhật như mount thường.” | SubPath không nhận automated Secret updates | Replace Pod/mount theo runbook |
| “Đổi password DB tự ngắt mọi connection cũ.” | Connection pool/sessions có thể vẫn tồn tại | DB active session inventory + backend disable |
| “Giữ cả old/new credentials lâu ngày là best practice.” | Overlap kéo dài cửa sổ compromise | Deadline, TTL, owner approval, old negative |
| “Mọi credential nên revoke-first.” | Key encryption hoặc shared service có nguy cơ data loss/outage | Phân loại asset, backend, risk tier |
| “Mọi credential nên rotate-first để zero downtime.” | Confirmed high-risk leak có thể yêu cầu revoke ngay | IR risk decision và containment evidence |
| “Xóa encryption key cũ luôn là cách an toàn nhất.” | Dữ liệu/backup mã hóa có thể mất khả năng giải mã | Rewrap/re-encrypt/restore validation |
| “Cert mới được cài thì mọi client không trust cert cũ.” | Trust bundle, cache và revocation checking khác nhau | TLS/PKI verifier tests |
| “Xóa token khỏi Git HEAD là đã hết lộ.” | Git history, CI logs, backups, attacker copies vẫn có | Issuer revoke + source remediation + retention |
| “Đổi tag stable thành digest sạch chặn image cũ.” | Attacker có thể tham chiếu digest cũ/alias | Digest block + actual Pod imageID scan |
| “Tag v1.2.3 là immutable.” | Registry có thể cho phép overwrite tag | Digest pin + registry immutability policy |
| “Digest mới hơn đồng nghĩa image sạch hơn.” | Compromised builder có thể tạo digest mới chứa code độc | Trusted builder/source/provenance/SBOM |
| “Một image luôn có một SHA trên mọi kiến trúc.” | Multi-platform index và child manifests có digests riêng | OCI index→platform mapping |
| “imageID luôn bằng digest trong Pod spec.” | Runtime/manifest/index references có thể khác | CRI status + registry manifest resolution |
| “Xóa manifest khỏi registry sẽ kill container đang chạy.” | Existing containers vẫn chạy; local cache có thể còn | Running Pod inventory/controller rollout |
| “`imagePullPolicy: Always` là image admission block.” | Nó yêu cầu pull/resolve nhưng không tự verify signer/denylist | Separate image policy deny test |
| “`AlwaysPullImages` tự kiểm chữ ký và SBOM.” | Nó ảnh hưởng pull authorization, không tự thực hiện trust checks | Signature/provenance admission policy |
| “CEL policy tự truy registry và verify Cosign signature.” | CEL chỉ đánh giá request data/params phù hợp, không mặc định có remote OCI trust | Trusted external resolver/verifier component |
| “ImagePolicyWebhook sẽ cập nhật Pods đang chạy.” | Admission áp request, không tự terminate running Pod | Runtime inventory + controlled replacement |
| “Deployment được tạo thành công nghĩa Pod đã pass image policy.” | Controller Pod create có thể bị deny sau đó | ReplicaSet events + actual Pod readiness/imageIDs |
| “Chỉ scan containers[] là đủ.” | Init/ephemeral containers, hooks/CRDs/image volumes có thể bị bỏ sót | Full Pod/template coverage theo version |
| “Blocked digest trong registry nghĩa mọi aliases đã bị chặn.” | Repo aliases/mirrors và caches khác nhau | Canonical digest/index/manifest inventory |
| “Release image có chữ ký hợp lệ thì không thể bị xâm nhập.” | Signer/build environment có thể compromised | Signer/issuer/subject + provenance + exposure window |
| “Một positive test chứng minh secret rotation hoàn tất.” | Cần old negative, all consumers và sessions | Positive + negative + coverage |
| “Old auth trả 403 nghĩa token đã bị vô hiệu authentication.” | 403 có thể là authorization denial, token còn authenticate | Provider-specific 401/403 semantics, principal test |
| “No 401 alerts nghĩa attacker không dùng token nữa.” | Logging/retention/clock coverage có thể thiếu | Issuer audit + independent detection health |
| “Ngừng hẳn CI/GitOps là an toàn tuyệt đối.” | Có thể ngăn emergency fixes, key rotations và clean rollout | Scope freeze + recovery lane controlled |
| “Xóa Kubernetes Namespace là containment sạch.” | Có thể xóa PVC, workloads và forensic evidence | IR/SRE approval, backup/reclaim review |
| “Image quarantine chỉ là xóa artifact.” | Phải preserve hash/provenance evidence và block consumers | Registry quarantine + admission + runtime controls |
| “Rollback luôn đưa hệ thống về trạng thái an toàn.” | Rollback có thể phục hồi image A/secret v1 hoặc CI trust cũ | Rollback manifest reviewed with current denylist |
| “Không có thông tin chứng minh bị lạm dụng là không cần IR.” | Exposure nguy hiểm vẫn có thể cần containment | Risk classification và evidence gaps |
| “Chỉ cần làm một lần ở production là chứng minh an toàn.” | Negative tests có thể phá dịch vụ hoặc bị log credential | Synthetic sandbox tests và approved evidence |

## 20. Checklist ứng phó sự cố theo vai trò

### 20.1. Checklist IR commander và SRE trong giai đoạn triage

- [ ] Đã tạo incident ID, severity và timeline UTC; có IR commander, Identity, Registry/CI, Platform, Service SRE và Forensics owners.
- [ ] Đã phân biệt **suspected exposure**, **observed unauthorized use** và **confirmed compromise**, không suy diễn thiếu bằng chứng.
- [ ] Đã xác định mọi credential issuers/verifiers, old IDs, scopes, audience, TTL và đặc điểm sessions.
- [ ] Đã liệt kê affected OCI repos/tags/digests/index/child manifests/signers/builders và khoảng thời gian nghi vấn.
- [ ] Đã lập graph từ CI/registry→image→Pod/runtime và SA/Secret→backend/callers.
- [ ] Đã ghi service dependencies, CronJobs/CI jobs/DR consumers, application rollout và rollback constraints.
- [ ] Đã xác định nguồn evidence/retention, quyền truy cập và bảo mật dữ liệu.
- [ ] Đã có quyết định containment scope: revoke-first hoặc rotate-first với overlap deadline.
- [ ] Đã phê duyệt release lane hold/quarantine và tránh phá recovery lane.
- [ ] Đã rà rủi ro availability, fail-open admission, registry outage, DB sessions và data integrity.

### 20.2. Checklist thu hồi identity/token

- [ ] Old credential bị revoke/disable tại **đúng backend issuer/verifier** theo policy, không chỉ xóa bản sao.
- [ ] Kubernetes bound ServiceAccount token được phân biệt với legacy SA Secret và external token.
- [ ] Nếu đổi SA UID hoặc Pod lifecycle, đã review toàn bộ consumers và phê duyệt downtime/rollback.
- [ ] Hạn hiệu lực hoặc quyền RBAC/Cloud IAM kèm positive/negative tests; không nhầm authn và authz.
- [ ] Registry token có pull/push/delete scopes được rà, credential v2 ít quyền hơn v1.
- [ ] CI OIDC trust conditions (issuer/audience/subject/environment) và temporary cloud sessions được review.
- [ ] Refresh/session invalidation được phân biệt với access JWT TTL và relying party cache.
- [ ] Signing key/trust root bị lộ có plan rotation riêng và exposure-window artifacts audit.
- [ ] Issuer audit chứng minh old identity không còn thực hiện operation nguy hiểm, có timestamp/context.
- [ ] Nếu không test được old token an toàn, đã lấy sanitized attestation của identity owner, ghi coverage gap.

### 20.3. Checklist xoay vòng bí mật

- [ ] Đã phân loại database/API/TLS/encryption/registry/CI credentials theo verifier và consumers.
- [ ] New credential được tạo bởi approved secret manager/KMS/issuer, không copy vào Git/log/ticket.
- [ ] New scopes hạn đúng operation/resource, không giữ quyền admin thừa.
- [ ] Đã xử lý Secret env stale, volume projection delay, subPath behavior, CSI/external sync và app cache.
- [ ] Tất cả Deployments/StatefulSets/Jobs/CronJobs/CI runners/DR consumers có status cutover riêng.
- [ ] Positive test new secret dùng synthetic/test resource được phê duyệt và không log giá trị.
- [ ] Old secret đã bị backend verifier từ chối; overlap deadline kết thúc.
- [ ] DB active sessions, connection pools và delayed Jobs đã được kiểm.
- [ ] Encryption keys đã có rewrap/re-encrypt và backup/restore plan trước khi destroy.
- [ ] TLS/mTLS cert trust/issuer/client behavior đã được test theo PKI owner.
- [ ] Old secret bị xóa/retired trong active stores và leak source đã được xử lý theo retention policy.
- [ ] Rollback application không tái sử dụng compromised credential hoặc mở lại overly broad roles.

### 20.4. Checklist chặn affected image

- [ ] Có exact affected digest(s) và index/child manifests theo platform, không chỉ repo:tag.
- [ ] Tag history, registry push/pull audit, builder/source revision, signer/attestation đã được preserve.
- [ ] Các mirrors/repositories aliases/digest references được review, không chỉ một tag.
- [ ] CI/release gate không promote affected digest hoặc builder/signer trust bị nghi compromised.
- [ ] Registry quarantine hạn đúng artifact/publisher permissions, không phá bằng chứng.
- [ ] Kubernetes admission policy deny affected digest khi new Pod create/ephemeral paths trong scope.
- [ ] CI scan Pod templates (Deployments/StatefulSets/DaemonSets/Jobs/CronJobs/CRDs) trước deploy.
- [ ] Có negative server-side dry-run trên sandbox cho blocked digest và positive cho trusted digest, nếu lab có policy phù hợp.
- [ ] `failurePolicy`/timeout/namespace selectors/break-glass có owner và không mở fail-open vô ý.
- [ ] Actual running Pods imageID/containerID/Pod UID/node được inventory; không coi registry block đã kill Pods.
- [ ] Image cache/node exposure được đánh giá theo incident; không xóa bừa runtime content trước forensic.
- [ ] New clean digest được build từ trusted source/builder và xác minh signer/provenance/SBOM/scan.
- [ ] Canary/rollout health + data integrity đạt, không để GitOps revert về old digest.

### 20.5. Checklist xác minh/đóng incident

- [ ] Mỗi asset có owner, verifier, old/new version, test ID, expected/observed outcome và timestamp.
- [ ] Có negative test old credential và positive test new credential với least privilege.
- [ ] Có negative test affected digest và positive test trusted image theo policy revision.
- [ ] Không còn unmanaged running Pods dùng affected image hoặc có approved isolation/risk acceptance.
- [ ] Không còn active sessions dùng old credential ngoài approved exceptions đã ghi.
- [ ] Backend/registry/K8s/API logs có coverage và telemetry health; unknown gaps được công bố.
- [ ] Evidence được giữ restricted, redact và có chain of custody.
- [ ] Root cause đã sửa ở source, CI secrets, registry rights, signing trust, Pod policy hoặc workload.
- [ ] Recovery không phục hồi old key/image/issuer trust; rollback/DR path cũng được test.
- [ ] IR commander và service owner chấp nhận residual risk có căn cứ; postmortem/regression tests được tạo.

### 20.6. Các trạng thái cuối nên dùng

| Trạng thái | Khi nào phù hợp |
| --- | --- |
| `EXPOSURE_CONFIRMED` | Credential/image leak được xác minh, misuse chưa xác lập |
| `ACTIVE_COMPROMISE_SUSPECTED` | Evidence hành động trái quyền, scope còn đang xác định |
| `CONTAINMENT_IN_PROGRESS` | Policy/credential changes đang áp, chưa đủ checks |
| `PARTIAL_CONTAINMENT` | Một số old credentials/digests/sessions/running Pods còn chưa xử lý |
| `CREDENTIAL_ROTATION_VERIFIED` | Old denied/new positive + consumers/sessions verified theo scope |
| `IMAGE_BLOCK_VERIFIED` | Affected new admission denied + trusted positive; cần thêm runtime check |
| `RUNTIME_RECOVERY_VERIFIED` | Live instances đã chuyển trusted digest hoặc cô lập theo approval |
| `INCONCLUSIVE` | Thiếu quyền, mất log, parser/scanner fail hoặc test chưa chạy |
| `RESOLVED_WITH_RESIDUAL_RISK` | Owner phê duyệt closure dù còn exception/gap được kiểm soát |
| `CLOSED_VERIFIED` | Toàn bộ exit criteria và evidence retention được đáp ứng |

## 21. Câu hỏi tự đánh giá có đáp án

### Câu 1. Tại sao thay một Kubernetes Secret chứa mật khẩu DB chưa phải là revoke?

**Đáp án:** Kubernetes Secret chỉ lưu/phân phối. Database xác minh password, nên old password phải bị DB từ chối. Process có thể giữ giá trị trong env/memory, connection pools hoặc active sessions. Cần **DB-side old negative**, application new positive và inventory consumers/sessions.

### Câu 2. Có thể revoke từng TokenRequest ServiceAccount token trước khi hết hạn bằng một API chung không?

**Đáp án:** Không có central per-token revoke mechanism tổng quát cho TokenRequest tokens. Với bound tokens, deletion/UID lifecycle của Pod/ServiceAccount/bound object và token TTL là các cơ chế quan trọng; kiểm đúng Kubernetes API server và external relying parties. Xóa/recreate SA để đổi UID có blast radius lớn và chỉ dùng theo approved IR plan.

### Câu 3. Nếu đã remove RoleBinding của ServiceAccount, token có còn valid?

**Đáp án:** Có thể token vẫn **authenticate** nhưng không còn **authorize** operations nhất định. Cần phân biệt authn và authz, xem các RoleBindings/ClusterRoleBindings khác và các hệ thống ngoài kube-apiserver; không báo token đã bị revoke nếu chỉ sửa RBAC.

### Câu 4. Tại sao rotating CI PAT chưa đủ khi image bị nghi compromise?

**Đáp án:** PAT rotation ngăn credential cũ push/pull trong registry, nhưng **artifact đã push** và running Pods vẫn tồn tại. Cần digest/index inventory, registry/release quarantine, admission deny, provenance/signer verification, trusted rebuild và rollout.

### Câu 5. Nếu `imagePullPolicy: Always`, xóa tag có chắc ngăn mọi new Pods dùng image đã bị ảnh hưởng?

**Đáp án:** Không. Policy yêu cầu runtime pull/resolve, nhưng cached content, direct digest references, mirrors và mutation có behavior khác nhau; nó không tự kiểm signature/denylist. Cần enforce image digest/trust ở admission/pipeline và kiểm runtime imageIDs.

### Câu 6. Một image index digest có đủ để kiểm tất cả running Pods không?

**Đáp án:** Phải xét manifest index và platform-specific child manifests/imageIDs. OCI runtime có thể báo ID ở mức khác. Map theo repository/index/children/OS-arch/node và actual Pod container statuses; không so một string rồi kết luận khi chưa biết semantics.

### Câu 7. Khi nào nên rotate-first và khi nào revoke-first?

**Đáp án:** Risk owner quyết định. Confirmed active privilege misuse thường ưu tiên revoke/containment nhanh. Với suspected lower-risk leak và backend hỗ trợ dual keys, rotate-first ngắn hạn có thể giữ SLO, nhưng overlap là rủi ro cần TTL/monitoring/approval. Với encryption key, đánh giá khả năng đọc dữ liệu/backup trước khi hủy.

### Câu 8. Secret volume và env var có cùng semantics update?

**Đáp án:** Không. Secret volume projection bình thường được cập nhật theo **eventual consistency**, nhưng application có thể không reload; `subPath` không tự nhận updates; env của process đã chạy không tự thay. Xem kubelet sync/cache, application reload, Pod recreation và backend verification.

### Câu 9. Vì sao không thể kết luận “image đã an toàn” khi server-side dry-run blocked fixture bị deny?

**Đáp án:** Deny chỉ chứng minh **một admission request** trong namespace/policy revision cụ thể bị từ chối. Existing running Pods không tự bị dừng; controllers khác và ephemeral containers/CRDs có thể khác scope. Cần signed clean digest positive, runtime imageID reconciliation và release source fix.

### Câu 10. Nếu quay lại image B đã từng ký trước incident thì có an toàn?

**Đáp án:** Chỉ nếu image B và signer/builder/source provenance vẫn đáng tin theo exposure window và policy hiện tại. Nếu signing identity/builder đã compromise từ trước, chữ ký cũ không đủ. Rollback không được tái kích hoạt old secrets, vulnerable runtime config hoặc affected artifact.

### Câu 11. Kết quả `Forbidden` khi auditor gọi Kubernetes API chứng minh token bị revoke chưa?

**Đáp án:** Chưa. `Forbidden` thường liên quan authorization hoặc auditor thiếu permission; `Unauthorized` liên quan authentication nhưng HTTP semantics vẫn phải kiểm theo verifier. Phải test đúng principal/operation theo phương án an toàn, có issuer/owner attestation và log.

### Câu 12. Khi một Secret chứa token bị lộ qua Git history, xóa file khỏi HEAD là đủ?

**Đáp án:** Không. History/cache/clones/CI logs/backups và attacker copy có thể còn giá trị. Phải revoke old credential ở issuer, tạo new least-privilege credential, loại nguồn leak, kiểm retention và prevent scanning. Git history rewrite có rủi ro cho collaboration và evidence; thực hiện theo repo/IR owner, không làm tự phát.

### Câu 13. Khi nào có thể đóng sự cố?

**Đáp án:** Khi có bản ghi **có scope và timestamp** cho old credential negative, new positive, affected digest deny, trusted digest accepted và live Pods được kiểm, active sessions/consumers đã xử lý, service SLO đạt, logs evidence preserved và owners ký xác nhận residual risk. Nếu thiếu một lớp quan trọng, dùng `PARTIAL_CONTAINMENT` hoặc `INCONCLUSIVE`.

### Câu 14. Tại sao không nên để CI runner tự xóa các registry artifacts ngay lúc phát hiện?

**Đáp án:** Có thể xóa chứng cứ manifest/index/signature và khiến forensic xác định blast radius khó hơn; runner đang compromised cũng không đáng tin để thực hiện containment. IR/registry owner nên preserve và quarantine theo repository/digest với approval, đồng thời cập nhật admission/runtime controls.

### Câu 15. Một token mới có quyền lớn hơn token cũ thì rotation có đạt yêu cầu?

**Đáp án:** Chưa. Một phần của recovery là **least privilege**: positive test đúng operation và **negative test operation không được phép**. Không tạo quyền admin mới chỉ vì backend rotation thuận tiện.

## 22. Nguồn tham khảo chính thức và hướng xác minh

Các nguồn sau giúp đối chiếu semantics kỹ thuật theo **phiên bản Kubernetes, issuer, runtime, registry, CI và cloud provider thực tế**. Không lấy một mẫu YAML hay lệnh delete trong docs rồi chạy trên production khi chưa được IR/platform owner phê duyệt.

### 22.1. Quản trị ServiceAccount, Secret và image trong Kubernetes

1. [Kubernetes — Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, bound tokens, legacy token Secrets, giới hạn revoke theo token và object lifecycle; là nguồn chính khi thiết kế Kubernetes token incident workflow.
2. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `automountServiceAccountToken`, projected token, audience/expiration và Pod config.
3. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity model và phạm vi ServiceAccount.
4. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret types, volume projection, eventual updates, env/subPath limitations, security considerations.
5. [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): hạn quyền, encryption, access policies và giảm bề mặt lộ.
6. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tag/digest semantics, `imagePullPolicy`, cache/pull behavior và `imageID` considerations.
7. [Kubernetes — Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): `AlwaysPullImages`, `ImagePolicyWebhook`, extension points và semantics admission.
8. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): validating/mutating webhooks, failure modes, selectors/side effects.
9. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL rules/Bindings và limitations của admission-only checks.
10. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `RoleBinding`/`ClusterRoleBinding`, effective rights và ServiceAccount identities.
11. [Kubernetes — Kubelet Image Credential Provider](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): dynamic registry credential distribution, không đồng nghĩa revoke backend token.

### 22.2. OCI, signatures và supply-chain trust

12. [OCI — Image Format Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): manifest, config, layers, digest và optional index.
13. [OCI — Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): index và platform manifest descriptors.
14. [OCI — Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): registry API và digest/reference semantics.
15. [Sigstore Cosign — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): kiểm signature gắn OCI digest, signer identity/OIDC issuer và claims.
16. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/): build provenance, trust boundaries và đảm bảo nguồn phát hành.

### 22.3. Hướng dẫn incident response và vận hành

17. [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): khung quản lý IR liên tục gắn với cybersecurity risk management (bản hoàn chỉnh xuất bản tháng 4/2025).
18. [CISA — Federal Government Cybersecurity Incident and Vulnerability Response Playbooks](https://www.cisa.gov/resources-tools/resources/federal-government-cybersecurity-incident-and-vulnerability-response-playbooks): containment, quyền truy cập, credential rotation, evidence preservation, recovery và decision records.
19. [GitHub Actions — Security hardening with OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): ví dụ identity federation/`audience`/`subject` và trust scoping; mỗi CI/IdP có claims/permissions khác.
20. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): inventory, rotation, lifecycle, audit và phòng tránh lộ secrets.

### 22.4. Nguyên tắc đọc tài liệu khi có sự cố thực tế

- **Pin phiên bản và phạm vi:** Kubernetes server minor, runtime/CRI, registry product/version, CI system, IdP issuer, SecretStore driver và admission policy revision.
- **Kiểm chính xác backend:** API server, registry, database, cloud, certificate authority và external verifier có cách revoke khác nhau.
- **Xác minh thay vì suy đoán:** use synthetic negative/positive tests, issuer attestation và runtime Pod imageID evidence.
- **Không chuyển một lệnh phá hủy trong docs thành lab:** xóa Secret/SA/Pod, destroy KMS key, purge OCI artifact hoặc đổi global trust root phải có IR-approved runbook riêng.
- **Tôn trọng privacy và pháp lý:** dữ liệu incident có thể chứa PII/credentials, nên cần authorization, access-controlled storage, redaction và retention.

## Kết luận

**Thu hồi token, xoay vòng bí mật và chặn image bị ảnh hưởng là ba luồng khắc phục riêng biệt, cùng bảo vệ một chuỗi tin cậy từ CI/registry tới Kubernetes workload và backend.** Thu hồi token chỉ thực sự có ý nghĩa khi **verifier ngừng chấp nhận old credential**; xoay vòng secret chỉ hoàn tất khi **mọi consumer được kiểm, backend chấp nhận giá trị mới và từ chối giá trị cũ**; chặn image chỉ hiệu quả khi **digest/signing identity bị ảnh hưởng không còn được promote/admit và các runtime instances hiện hữu đã được thay hoặc cô lập theo approval**.

Trong `DEVSECOPS_CONTAINER_SECURITY`, người học cần sử dụng **immutable OCI digest, signed/trusted provenance, short-lived identity, RBAC tối thiểu, managed secret distribution, Pod Security/NetworkPolicy, read-only audit, safe tests và incident decision log** để làm giảm blast radius. Không xóa Kubernetes Secret hoặc tag chỉ để báo “đã xử lý”: một process còn giữ password trong memory, một cloud session còn sống, một index digest chưa block hoặc một Pod vẫn chạy image A đều có thể khiến rủi ro tiếp diễn.

**Điều kiện đóng incident không phải lệnh trả exit code 0, mà là bộ bằng chứng rõ ràng:** old credential bị đúng verifier từ chối, replacement credential hoạt động trong đúng quyền, affected digest bị deny khi tạo workload mới, clean digest được ký/kiểm và chạy được, runtime Pod imageIDs và sessions đã được rà, evidence được giữ an toàn và IR/SRE owners chấp thuận residual risk. Nếu không có đủ bằng chứng, **ghi `PARTIAL_CONTAINMENT`/`INCONCLUSIVE` và tiếp tục xử lý theo quyền**, không đánh dấu `PASS` chỉ để hoàn tất checklist.
