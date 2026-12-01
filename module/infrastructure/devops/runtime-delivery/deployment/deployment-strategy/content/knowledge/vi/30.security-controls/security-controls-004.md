# Bảo vệ nhóm thử nghiệm khỏi truy cập ngoài phạm vi cho phép

## 1. Vì sao nhóm thử nghiệm cần được bảo vệ riêng?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi phát hành phiên bản mới, nhóm vận hành thường tạo phạm vi thử nghiệm giới hạn: nhân viên QA, tenant beta, tester được chỉ định, một số request được chọn hoặc một pool backend chỉ phục vụ kiểm tra. Nhóm này giúp xác minh candidate trước khi mở rộng ra toàn bộ người dùng.

Nếu phạm vi thử nghiệm không được bảo vệ, người ngoài nhóm có thể truy cập candidate hoặc dữ liệu thử nghiệm. Các rủi ro thường gặp:

- Người dùng đoán được URL preview và truy cập trực tiếp.
- Client tự gửi header X-Test-Group để giả danh tester.
- Ingress có xác thực nhưng origin hoặc Service vẫn truy cập được trực tiếp.
- Một tenant được phép thử nghiệm có thể đọc dữ liệu tenant khác.
- Feature flag bật candidate cho sai user hoặc sai môi trường.
- Pod candidate gọi được API quản trị hoặc database vượt quyền cần thiết.
- Token cũ tiếp tục được chấp nhận sau khi tester bị gỡ khỏi nhóm.
- Cache dùng chung key khiến response của candidate hoặc tenant này lộ sang nhóm khác.
- Log, trace hoặc dashboard để lộ payload và dữ liệu nhạy cảm.
- Route hoặc quyền truy cập còn mở sau khi kết thúc thử nghiệm.

Bảo vệ nhóm thử nghiệm cần nhiều lớp: xác định thành viên, xác thực danh tính, kiểm tra quyền ở từng request, giới hạn đường mạng, cô lập dữ liệu, giới hạn quyền service và ghi audit. Tỷ lệ Canary nhỏ hoặc URL khó đoán không phải cơ chế kiểm soát truy cập.

Sau bài học, người học có thể:

1. Xác định phạm vi thử nghiệm và tài sản cần bảo vệ.
2. Phân biệt cohort routing với authorization.
3. Xác thực người dùng và service bằng identity đáng tin cậy.
4. Áp dụng deny-by-default và least privilege.
5. Ngăn truy cập trực tiếp vào origin, Pod hoặc backend candidate.
6. Cô lập tenant, dữ liệu, session và cache.
7. Giới hạn quyền Kubernetes RBAC, NetworkPolicy và ServiceAccount.
8. Bảo vệ secret, pipeline và cấu hình feature flag.
9. Kiểm thử cả đường truy cập hợp lệ và các trường hợp bị từ chối.
10. Thu hồi quyền và đóng phạm vi thử nghiệm an toàn sau release.

## 2. Xác định nhóm thử nghiệm và phạm vi được phép

### 2.1. Nhóm thử nghiệm là gì?

Nhóm thử nghiệm (test cohort) là tập user, tenant, request, thiết bị hoặc workload được phép tiếp cận phiên bản candidate trong một khoảng thời gian và phạm vi xác định.

Ví dụ:

- Nhân viên thuộc nhóm QA.
- Một số tenant beta đã được phê duyệt.
- Tài khoản nội bộ được chỉ định.
- Một tỷ lệ request được chọn bằng thuật toán Canary.
- Một nhóm thiết bị hoặc region dùng để kiểm tra tương thích.

Một user thuộc nhóm thử nghiệm có thể được phép dùng một tính năng candidate, nhưng không mặc nhiên được quyền truy cập dữ liệu tenant khác, môi trường staging khác hoặc chức năng quản trị.

### 2.2. Phân biệt ba loại phạm vi

| Phạm vi | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Cohort membership | Ai được tham gia thử nghiệm? | User thuộc nhóm QA hoặc tenant beta |
| Application authorization | Thành viên được làm gì và trên tài nguyên nào? | Được gọi API candidate cho tenant của mình |
| Network/environment scope | Request được đi tới đâu? | Chỉ gateway nội bộ được gọi Service candidate |

Routing có thể chọn request đi tới candidate nhưng không chứng minh caller có quyền. Ngược lại, user đã được xác thực vẫn có thể không được phép dùng candidate.

### 2.3. Viết phạm vi thử nghiệm thành policy

Mỗi đợt thử nghiệm nên có record hoặc policy xác định:

- Release ID và candidate version.
- Service, API route hoặc feature được thử nghiệm.
- Environment, region và tenant scope.
- Nhóm user/service được phép.
- Quyền đọc/ghi cụ thể.
- Thời gian bắt đầu và hết hạn.
- Owner phê duyệt.
- Cách thu hồi quyền.
- Dữ liệu được phép sử dụng.
- Giới hạn rate, quota và side effect.

Không dùng một nhóm chung như testers để cấp quyền không giới hạn cho mọi service. Nên tạo scope cụ thể theo release, environment và capability.

### 2.4. Phân biệt môi trường thử nghiệm và cohort thử nghiệm

Staging là một environment. Canary cohort là nhóm request hoặc user trong production được chọn để nhận candidate. Chúng không giống nhau:

- Staging có thể chỉ truy cập qua VPN và identity nội bộ.
- Canary có thể nhận request từ user thật nhưng chỉ khi policy xác nhận user thuộc cohort.
- Preview environment có thể dùng dữ liệu synthetic và endpoint riêng.
- Blue-Green có thể chạy hai pool production nhưng route chỉ mở cho nhóm được phép trong giai đoạn kiểm tra.

Không cho rằng môi trường staging an toàn chỉ vì tên namespace có chữ staging. Cần xác thực, authorization và network isolation thực sự.

## 3. Threat model: những đường truy cập cần kiểm soát

### 3.1. Tài sản cần bảo vệ

- Candidate application và API.
- Dữ liệu test, dữ liệu tenant và bản sao dữ liệu production.
- Database, cache, object storage và message broker.
- Secret, signing key, certificate và service credential.
- Feature flag, routing policy và deployment control plane.
- Kubernetes API, VM management API và cloud account.
- Log, trace, metric và artifact registry.
- Các dịch vụ downstream mà candidate có thể gọi.

### 3.2. Tác nhân và tình huống đe dọa

| Tác nhân/tình huống | Ví dụ | Kiểm soát chính |
|---|---|---|
| Người dùng ngoài cohort | Biết URL preview và gọi API | Authentication + authorization |
| User giả mạo cohort | Tự gửi header hoặc sửa cookie | Token đã ký, membership lookup phía server |
| Tenant khác | Thay tenant ID trong request | Tenant authorization ở application/data layer |
| Bypass gateway | Gọi origin IP hoặc Service trực tiếp | Private origin, network policy, mTLS |
| Service nội bộ bị xâm nhập | Pod candidate gọi API admin | Workload identity và least privilege |
| Pipeline bị lạm dụng | Job tự bật feature flag production | Environment approval và scoped CI identity |
| Credential bị lộ | Token trong log hoặc image | Secret manager, rotation và redaction |
| Cấu hình lỗi | Route preview mở công khai | Policy validation và negative test |

### 3.3. Trust boundary

Cần xác định nơi danh tính và quyền được kiểm tra:

1. Internet/client.
2. CDN, WAF hoặc API gateway.
3. Ingress/load balancer.
4. Service mesh hoặc internal gateway.
5. Application/API.
6. Data store và downstream service.
7. CI/CD và control plane.

Mỗi ranh giới phải có trách nhiệm rõ. Không nên tin một header chỉ vì nó đi qua proxy nếu proxy không xóa giá trị do client gửi và ghi đè bằng identity đã xác thực.

### 3.4. Đe dọa nội bộ cũng cần kiểm soát

Người dùng nội bộ hoặc tester đã đăng nhập vẫn có thể truy cập quá phạm vi do role được cấp rộng, nhầm environment, tenant context sai, credential dùng chung, ServiceAccount có quyền quản trị, dashboard chứa dữ liệu nhiều tenant hoặc preview route không hết hạn.

Least privilege và audit áp dụng cho cả user nội bộ lẫn workload.

## 4. Authentication: xác minh danh tính trước khi xét quyền

### 4.1. Dùng identity provider đáng tin cậy

Đối với người dùng, có thể dùng OIDC/OAuth 2.0 hoặc hệ thống identity doanh nghiệp. Đối với service, dùng workload identity, ServiceAccount, short-lived credential hoặc mTLS tùy kiến trúc.

Khi xác minh access token, cần kiểm tra:

- Chữ ký và key phù hợp.
- Issuer (iss) đúng.
- Audience (aud) đúng service.
- Expiration (exp) và thời điểm phát hành (iat).
- Subject (sub) có danh tính hợp lệ.
- Scope/role/claim cần thiết.
- Token không bị thu hồi theo cơ chế của hệ thống nếu có yêu cầu.

Không chấp nhận token chỉ vì payload JWT có trường group=qa; payload phải được xác minh chữ ký và nguồn phát hành.

### 4.2. Không tin header do client tự khai

Một anti-pattern:

~~~http
GET /preview/orders
X-Test-Group: qa
X-Tenant-ID: tenant-123
~~~

Client có thể tự gửi các header này. Nếu backend tin trực tiếp, người ngoài có thể giả mạo nhóm hoặc tenant.

Cách an toàn hơn:

1. Gateway xác thực token.
2. Gateway xóa các header identity do client gửi.
3. Gateway lấy membership/claim từ nguồn tin cậy.
4. Gateway truyền identity đã xác minh bằng cơ chế được bảo vệ, ví dụ signed context hoặc mTLS tới backend.
5. Application vẫn kiểm tra quyền trên resource và tenant cụ thể.

Nếu dùng header nội bộ, chỉ tin header đó khi backend chỉ nhận traffic từ gateway tin cậy và có cơ chế bảo vệ tính toàn vẹn. Không để client gọi trực tiếp backend để tự đặt header.

### 4.3. Token và session có thời hạn phù hợp

Khi user bị gỡ khỏi cohort, access token cũ có thể còn hiệu lực tới khi hết hạn. Có thể giảm cửa sổ này bằng:

- Access token ngắn hạn.
- Membership lookup hoặc entitlement cache có TTL ngắn.
- Revocation/introspection cho luồng cần thu hồi nhanh.
- Session invalidation.
- Re-authentication với quyền nhạy cảm.
- Policy version hoặc cohort epoch để vô hiệu hóa membership cũ.

Cân bằng thời hạn token với khả năng chịu tải của identity provider. Không gọi identity provider đồng bộ quá nhiều lần trên mỗi request nếu có thể dùng cache có kiểm soát.

## 5. Authorization: chỉ cho phép hành động đúng phạm vi

### 5.1. Deny by default

Mặc định từ chối nếu không có rule cho phép rõ ràng. Một quyết định authorization nên xét:

- Ai đang gọi?
- Gọi service/API nào?
- Đang ở environment nào?
- Truy cập tenant/resource nào?
- Hành động là read, write, admin hay export?
- Release/candidate nào đang được mở?
- Quyền còn hiệu lực không?

Không suy ra quyền từ việc request đã vào được URL preview hoặc đã đi qua VPN.

### 5.2. RBAC và ABAC

RBAC gán quyền theo role:

- qa-viewer: xem kết quả test.
- beta-tester: dùng một số chức năng candidate.
- release-operator: điều khiển promotion theo policy.
- platform-admin: quản trị hạ tầng trong phạm vi riêng.

ABAC quyết định quyền dựa trên thuộc tính:

- User thuộc tenant beta.
- Release đang ở trạng thái preview.
- Environment là staging.
- Request route nằm trong allowlist.
- Thời gian thử nghiệm chưa hết hạn.
- Data classification cho phép truy cập.

Có thể kết hợp RBAC và ABAC. Role xác định khả năng chung; policy thuộc tính giới hạn resource và điều kiện.

### 5.3. Kiểm tra quyền ở application layer

Gateway là lớp bảo vệ đầu tiên, nhưng application vẫn cần kiểm tra quyền vì có thể có nhiều đường gọi nội bộ, một endpoint có thể được dùng bởi nhiều gateway, quyền trên resource phụ thuộc business context và tenant ID trong path/body có thể khác identity claim.

Ví dụ pseudocode:

~~~python
def get_order(request, order_id):
    principal = verify_trusted_identity(request)
    order = orders_repository.get(order_id)

    if order is None:
        return not_found()

    if not policy.can_read_order(
        subject=principal.subject,
        tenant=principal.tenant_id,
        resource_tenant=order.tenant_id,
        release_scope=principal.allowed_release_scope,
    ):
        return forbidden()

    return ok(order)
~~~

Đây là pseudocode. Trong ứng dụng thật, cần xử lý lỗi token, quyền truy cập, audit và chống enumeration theo policy.

### 5.4. Kiểm tra quyền cho từng hành động

Một tester được quyền xem candidate không nhất thiết được:

- Export toàn bộ dữ liệu.
- Đọc log chứa payload.
- Thay đổi feature flag.
- Chạy migration.
- Gọi API quản trị.
- Truy cập secret.
- Thay route weight.
- Đọc tenant khác.

Tách quyền read, write, export, admin và release operation. Không dùng một role tester-admin cho mọi nhu cầu.

## 6. Routing cohort không phải security boundary

### 6.1. Canary percentage không phải quyền truy cập

Nếu candidate nhận 5% traffic, điều đó chỉ nói cách phân phối request. Nó không nói ai được phép gọi candidate.

Nếu gateway cho mọi client gọi route candidate trực tiếp, người ngoài cohort vẫn có thể truy cập dù traffic split production chỉ là 5%.

### 6.2. Preview URL không phải bí mật

Không dựa vào URL khó đoán, subdomain không công bố, query parameter preview=true, cookie tự đặt, header X-Beta=true, IP allowlist duy nhất hoặc DNS không được quảng bá.

Những cơ chế này có thể hỗ trợ routing hoặc giảm bề mặt truy cập, nhưng không thay authentication và authorization.

### 6.3. Gắn cohort assignment với danh tính ổn định

Có thể gán user hoặc tenant vào cohort dựa trên subject/tenant đã xác minh:

~~~text
cohort = assignment_policy(
  release_id,
  verified_subject,
  verified_tenant,
  allowed_segments
)
~~~

Không hash một header do client tự gửi. Assignment cần ổn định trong workflow để tránh user đổi qua lại giữa stable và candidate giữa các request liên quan.

### 6.4. Gateway phải xóa dữ liệu định danh giả mạo

Nếu gateway tạo header nội bộ:

- Xóa header trùng tên từ client.
- Xác minh token trước khi gắn claim.
- Ký context hoặc dùng mTLS.
- Backend chỉ chấp nhận kết nối từ gateway.
- Ghi rõ claim nào được phép truyền.
- Không truyền token thô tới log hoặc downstream không cần nó.

## 7. Bảo vệ ingress, origin và đường truy cập trực tiếp

### 7.1. Không để origin bypass gateway

Một cấu hình sai thường gặp là preview domain đi qua gateway có authentication nhưng public load balancer hoặc VM origin vẫn mở trực tiếp. Người ngoài biết IP/hostname origin có thể bỏ qua gateway.

Biện pháp:

- Origin chỉ nhận traffic từ gateway/CDN/load balancer được phép.
- Dùng private endpoint hoặc security group/firewall giới hạn source.
- Dùng mTLS giữa gateway và origin nếu phù hợp.
- Chặn public listener không cần thiết.
- Không công bố NodePort hoặc backend port ra internet.
- Kiểm tra IPv4 và IPv6, không chỉ một đường mạng.

### 7.2. Ingress và Service

Với Kubernetes:

- Dùng Ingress/Gateway làm điểm vào có kiểm soát.
- Service candidate nên là ClusterIP hoặc internal-only nếu không có yêu cầu khác.
- Không tạo Service type LoadBalancer công khai cho candidate chỉ để tiện test.
- Hạn chế NodePort và hostNetwork.
- Dùng NetworkPolicy để giới hạn Pod nào có thể gọi candidate.
- Kiểm tra cả service discovery và DNS nội bộ.

### 7.3. Ví dụ NetworkPolicy deny-by-default

Ví dụ dưới đây giới hạn ingress/egress của Pod candidate. Label namespace, Pod và database phải được thay theo cluster thực tế. NetworkPolicy chỉ có hiệu lực khi CNI hỗ trợ enforcement.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: candidate-default-deny
  namespace: preview
spec:
  podSelector:
    matchLabels:
      app: orders-api
      track: candidate
  policyTypes:
    - Ingress
    - Egress
~~~

Policy trên cô lập Pod candidate theo hướng ingress và egress. Sau đó cần thêm rule allow cụ thể, ví dụ cho phép gateway gọi vào và cho phép DNS/DB/telemetry cần thiết. Không thêm allow-all để sửa lỗi kết nối.

### 7.4. Ví dụ allow ingress từ gateway

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: candidate-allow-gateway
  namespace: preview
spec:
  podSelector:
    matchLabels:
      app: orders-api
      track: candidate
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: trusted-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Trong một phần tử from, namespaceSelector và podSelector cùng nằm trong một object nghĩa là phải khớp đồng thời. Cần kiểm tra label namespace và gateway thực tế. Rule allow phải được phối hợp với policy deny và các policy khác trong namespace.

### 7.5. Egress cần giới hạn theo dependency

Pod candidate chỉ nên gọi DNS resolver, database/proxy được chỉ định, cache/broker cần thiết, secret/config endpoint, telemetry collector và API downstream đã được phê duyệt.

Không cho candidate egress toàn internet nếu service không cần. Nếu dùng NetworkPolicy default deny egress, phải thêm DNS và dependency cần thiết để Pod không bị lỗi khởi động.

## 8. Cô lập tenant và dữ liệu thử nghiệm

### 8.1. Tenant boundary phải được kiểm tra phía server

Không tin tenant_id do client tự gửi nếu chưa đối chiếu với identity. Backend phải xác minh user/service có quyền trên tenant và resource.

Ví dụ:

- User thuộc tenant A chỉ được đọc order của tenant A.
- Beta tester của tenant A chỉ được dùng candidate trong tenant A.
- Không cho phép sửa URL từ /tenants/A/orders sang /tenants/B/orders để vượt quyền.

Cần kiểm thử cả API list, detail, search, export, batch job và background worker.

### 8.2. Tách database/schema khi cần

Các mức cô lập có thể gồm database riêng cho preview environment, schema riêng, role database riêng với quyền giới hạn, tenant row-level policy, partition/namespace dữ liệu riêng, dataset synthetic/masked hoặc read-only replica cho thử nghiệm đọc.

Chọn mức cô lập theo classification, blast radius và yêu cầu pháp lý. Nếu candidate có thể ghi dữ liệu production, phải xác định rõ scope và guardrail.

### 8.3. Không sao chép dữ liệu nhạy cảm không kiểm soát

Nếu cần dữ liệu gần production:

- Dùng synthetic data khi có thể.
- Mask/tokenize dữ liệu cá nhân.
- Loại credential, access token và secret.
- Giữ referential integrity sau masking.
- Giới hạn quyền truy cập snapshot.
- Mã hóa at-rest và in-transit.
- Đặt retention và quy trình xóa.
- Ghi audit cho export và access.

Không cho phép tester tải toàn bộ snapshot chỉ vì họ được thêm vào cohort.

### 8.4. Read-only và write scope

Một nhóm beta có thể cần dùng chức năng mới nhưng không được phép thay đổi dữ liệu nhạy cảm. Có thể dùng tenant thử nghiệm riêng, chỉ bật write cho resource test, dùng sandbox payment/email provider, chặn payout/transfer hoặc side effect thật, yêu cầu approval cho thao tác rủi ro cao và giới hạn số lượng giao dịch.

Test cohort không nên được xem như tài khoản đặc quyền toàn hệ thống.

## 9. Session, cookie và cache isolation

### 9.1. Session cần gắn với danh tính và tenant

Không chỉ dựa vào cookie beta=true. Session cần được bảo vệ bằng:

- Cookie Secure, HttpOnly và SameSite phù hợp.
- Session ID ngẫu nhiên và khó đoán.
- Rotation sau login/privilege change.
- TTL và revocation.
- Binding với subject/tenant theo policy.
- Kiểm tra quyền mỗi lần truy cập resource.

Không đặt claim nhạy cảm hoặc quyền truy cập có thể tự sửa trong cookie không được ký/bảo vệ.

### 9.2. Cache key phải bao gồm scope cần thiết

Nếu response khác nhau theo tenant, role, cohort hoặc release, cache key phải phân biệt các yếu tố ảnh hưởng nội dung.

Ví dụ khái niệm:

~~~text
cache_key =
  tenant_id
  + authorization_scope
  + release_variant
  + resource_id
~~~

Không đưa access token thô vào cache key hoặc log. Cần cân nhắc invalidation khi membership hoặc permission thay đổi.

### 9.3. Không dùng shared cache thiếu partition

Candidate có thể ghi object theo format mới; stable có thể đọc sai hoặc ngược lại. Cache dùng chung cũng có thể làm rò response giữa tenant nếu key thiếu tenant scope.

Trong thời gian rollout:

- Version hóa cache key/schema.
- Dùng namespace riêng nếu cần.
- TTL và invalidation rõ ràng.
- Không cache response chứa dữ liệu nhạy cảm ngoài policy.
- Test cross-tenant và cross-version cache collision.

## 10. Service-to-service identity và least privilege

### 10.1. Mỗi workload có danh tính riêng

Không dùng một credential chung cho stable, candidate và admin. Mỗi workload nên có identity riêng để giới hạn quyền và hỗ trợ audit.

Ví dụ:

- orders-api-candidate chỉ đọc/ghi bảng orders trong phạm vi cần.
- orders-migration có quyền DDL theo thời gian được phê duyệt.
- preview-gateway chỉ route tới candidate service.
- test-runner chỉ gọi synthetic test endpoint.
- release-controller có quyền cập nhật route trong môi trường được phép.

### 10.2. mTLS và service mesh

mTLS có thể xác thực workload peer và mã hóa traffic service-to-service. Kết hợp authorization policy để chỉ workload được phép mới gọi candidate.

mTLS không thay thế authorization business. Một service đã có certificate hợp lệ vẫn không mặc nhiên được đọc mọi tenant hoặc gọi mọi endpoint.

### 10.3. Database role riêng

Candidate không nên dùng database superuser. Tạo role theo nhu cầu:

- Chỉ SELECT/INSERT/UPDATE trên bảng cần thiết.
- Không có quyền tạo user hoặc database.
- Không có quyền truy cập schema quản trị.
- Migration role tách khỏi runtime role.
- Credential rotation có quy trình.
- Audit query hoặc privileged operation theo policy.

Nếu candidate cần schema mới, cấp quyền migration qua job riêng và thu hồi sau khi hoàn tất.

## 11. Kubernetes RBAC và ServiceAccount

### 11.1. Tách quyền runtime và deploy

Pod runtime thường không cần quyền sửa Deployment, đọc Secret toàn namespace hoặc tạo Pod khác. Deployment controller/CI/CD mới cần quyền cập nhật workload theo phạm vi.

Dùng ServiceAccount riêng cho candidate và tắt auto-mount token nếu ứng dụng không cần gọi Kubernetes API.

### 11.2. Ví dụ Role chỉ đọc Pod trong namespace preview

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: preview
  name: candidate-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

Ví dụ Role này chỉ cho phép đọc Pod trong namespace preview. Không gán quyền secrets, pods/exec, wildcard hoặc cluster-admin nếu không có nhu cầu cụ thể.

### 11.3. Không chia sẻ quyền quản trị namespace

Một tester có thể cần xem dashboard hoặc log đã lọc nhưng không cần:

- kubectl exec vào Pod.
- Đọc mọi Secret.
- Tạo privileged Pod.
- Sửa NetworkPolicy.
- Thay Service/Ingress.
- Đọc node credential.
- Tạo RoleBinding.

Tách quyền xem log/metric qua hệ thống quan sát khỏi quyền Kubernetes API. Log cần redaction và tenant scoping.

### 11.4. Admission policy

Có thể dùng admission policy để ngăn cấu hình candidate không an toàn:

- Không cho Service candidate tạo public LoadBalancer nếu chưa được phê duyệt.
- Không cho Pod chạy privileged hoặc hostNetwork.
- Bắt buộc resource limits và security context.
- Bắt buộc image từ registry tin cậy và digest bất biến.
- Bắt buộc ServiceAccount riêng.
- Chặn hostPath hoặc capability nguy hiểm.
- Yêu cầu label release/environment.

Admission policy cần được test để tránh chặn workload hợp lệ hoặc tạo đường bypass qua namespace khác.

## 12. Bảo vệ feature flag và cohort membership

### 12.1. Feature flag không phải authorization

Feature flag quyết định code path nào được bật. Nó không tự xác minh người gọi có quyền truy cập dữ liệu hoặc chức năng.

Một tester có thể được bật feature mới nhưng vẫn phải qua authorization cho từng API/resource.

### 12.2. Membership source of truth

Cohort membership nên được quản lý trong hệ thống có owner và audit:

- Identity group.
- Entitlement service.
- Experiment platform.
- Allowlist có approval.
- Tenant beta registry.

Không chỉnh trực tiếp danh sách user trong source code hoặc client bundle.

### 12.3. Feature flag policy

Mỗi flag quan trọng nên có flag ID và owner, environment, release/candidate version, cohort rule, tenant/user scope, expiration date, default khi flag service lỗi, audit history, kill switch và quy trình thu hồi.

Với chức năng nhạy cảm, default nên fail closed hoặc dùng behavior an toàn đã được xác định. Không để lỗi kết nối flag service tự bật feature candidate cho mọi user.

### 12.4. Assignment ổn định

Cohort assignment nên ổn định trong một phiên hoặc workflow. Nếu user được gán candidate cho request tạo đơn nhưng request thanh toán sau đó bị gán stable, hai version có thể xử lý state khác nhau.

Dùng sticky assignment theo subject/tenant hoặc workflow ID có kiểm soát. Không lưu assignment ở client theo cách có thể tự sửa để vượt quyền.

## 13. CI/CD và quyền kiểm soát phát hành

### 13.1. Tách danh tính pipeline

CI build artifact không nhất thiết có quyền deploy production. Tách:

- Build identity: tạo artifact và ghi registry.
- Test identity: chạy test trong môi trường thử nghiệm.
- Promotion identity: cập nhật desired state theo approval.
- Runtime identity: quyền gọi dependency khi ứng dụng chạy.
- Operator identity: thao tác khẩn cấp theo quy trình.

Mỗi identity có scope riêng và thời hạn credential phù hợp.

### 13.2. Approval và environment protection

Production/preview release có thể cần required reviewers, protected branch/environment, policy check, artifact signature/provenance, change ticket, approval có thời hạn và separation of duties cho thay đổi rủi ro cao.

Không để pipeline từ pull request không tin cậy truy cập secret production hoặc tự cập nhật route production.

### 13.3. Bảo vệ artifact và manifest

- Dùng image digest hoặc artifact version bất biến.
- Verify signature/provenance trước deploy.
- Giới hạn ai có thể push image production.
- Không cho phép tag mutable thay thế digest đã được phê duyệt.
- Review thay đổi Ingress, Service, NetworkPolicy và RBAC.
- Lưu release ID và desired-state revision.
- Có rollback policy và audit.

### 13.4. Không để candidate tự mở quyền

Application candidate không được tự cấp thêm quyền cho chính nó bằng cách sửa role, policy hoặc feature flag. Những thay đổi control plane cần đi qua identity riêng và approval tương ứng.

## 14. Secrets, certificates và dữ liệu nhạy cảm

### 14.1. Secret management

- Lưu secret trong secret manager hoặc cơ chế bảo vệ tương đương.
- Cấp secret theo environment và workload identity.
- Không bake secret vào image.
- Không commit secret vào Git.
- Không truyền secret qua query string.
- Không ghi secret vào log/trace.
- Rotate credential sau khi kết thúc thử nghiệm nếu đã cấp tạm thời.

### 14.2. Short-lived credential

Ưu tiên credential ngắn hạn thay vì key dùng chung lâu dài. Khi tester rời cohort hoặc release kết thúc, thu hồi session/entitlement và credential liên quan.

### 14.3. Certificate và mTLS

Certificate cần subject/SAN xác định workload, issuer tin cậy, thời hạn hợp lý, rotation tự động hoặc runbook rõ, khả năng thu hồi khi identity bị xâm phạm và không chia sẻ private key giữa candidate và stable nếu không cần.

### 14.4. Data classification

Phân loại dữ liệu public, internal, confidential và restricted/regulated. Mỗi loại cần rule truy cập, export, retention và masking khác nhau. Test cohort không làm giảm classification của dữ liệu.

## 15. Logging, monitoring và audit

### 15.1. Audit cần ghi những gì?

Ghi nhận:

- Ai được thêm vào hoặc gỡ khỏi cohort.
- Ai phê duyệt preview access.
- User/service nào gọi candidate.
- Release/version/route được sử dụng.
- Quyết định allow/deny.
- Tenant/resource scope.
- Feature flag thay đổi.
- Network/security policy thay đổi.
- Secret access metadata.
- Ai promote, pause, abort hoặc rollback.

Không ghi access token, password, private key hoặc toàn bộ payload nhạy cảm vào audit log.

### 15.2. Log và trace có tenant/release context

Gắn các thuộc tính có kiểm soát: Release ID, service/version, environment, cohort label, tenant reference đã được bảo vệ hoặc pseudonymous ID, authorization decision và route/region.

Tránh label cardinality cao như user ID thô trên metric. Dữ liệu chi tiết có thể nằm trong audit log có quyền truy cập riêng.

### 15.3. Alert

Alert khi request ngoài cohort gọi candidate, deny rate tăng bất thường, có truy cập trực tiếp origin, Pod candidate gọi dependency ngoài allowlist, secret access khác thường, Role/NetworkPolicy thay đổi ngoài pipeline, cross-tenant access test thất bại, preview route vẫn mở sau expiration hoặc feature flag được bật ngoài release scope.

## 16. Kiểm thử bảo mật nhóm thử nghiệm

### 16.1. Kiểm thử positive path

Xác nhận tester hợp lệ:

- Đăng nhập bằng identity được phê duyệt.
- Có membership còn hạn.
- Được route tới đúng candidate.
- Chỉ truy cập đúng tenant/resource.
- Thực hiện đúng các action được cấp.
- Có thể sử dụng luồng test mà không cần quyền admin.

### 16.2. Kiểm thử negative path

Phải chứng minh request không hợp lệ bị từ chối:

- Không có token.
- Token sai chữ ký.
- Token hết hạn.
- Issuer/audience sai.
- User ngoài cohort.
- User đã bị thu hồi membership.
- Tự gửi X-Test-Group hoặc X-Tenant-ID.
- Truy cập tenant khác.
- Gọi trực tiếp origin hoặc Pod.
- Gọi API admin.
- Dùng credential staging để gọi production.
- Gọi route candidate sau khi preview hết hạn.

Kiểm tra cả response code, log, audit và việc không có side effect.

### 16.3. Kiểm thử đường bypass

Không chỉ test qua URL public. Thử các đường có thể bỏ qua gateway:

- Origin IP/hostname.
- Internal load balancer.
- NodePort.
- ClusterIP từ namespace khác.
- API Gateway alternate route.
- IPv6 endpoint.
- Direct service-to-service call.
- Cloud management endpoint.
- Preview alias cũ.

Các test phải chạy trong môi trường được phép và không dò quét hệ thống ngoài phạm vi.

### 16.4. Kiểm thử isolation

- Tenant A không đọc được dữ liệu tenant B.
- Candidate không đọc Secret của namespace khác.
- Tester không exec vào Pod.
- Candidate không gọi API quản trị.
- Cache không trả response của cohort khác.
- Log/trace không lộ payload nhạy cảm.
- Test runner không có quyền ghi production data.

### 16.5. Kiểm thử fail closed

Nếu identity provider, membership service hoặc feature flag service không truy cập được, hành vi phải được xác định trước.

Với chức năng giới hạn cho cohort, thường nên từ chối hoặc giữ stable behavior an toàn thay vì mở candidate cho tất cả. Nếu cần availability, có thể dùng entitlement cache có TTL và policy rõ ràng; không dùng cache vô thời hạn.

## 17. Tích hợp với Recreate, Rolling Update, Blue-Green và Canary

### 17.1. Recreate

Khi Recreate, phiên bản cũ dừng trước khi phiên bản mới phục vụ. Bảo vệ cần chặn candidate route cho tới khi xác thực và authorization sẵn sàng, dùng secret và service identity đúng environment, không mở public listener trước khi policy được áp dụng, kiểm tra dữ liệu và quyền trước khi mở traffic, và có phương án đóng route nếu smoke test phát hiện lỗi bảo mật.

### 17.2. Rolling Update

Trong thời gian old/new Pod cùng tồn tại:

- Cả hai version phải thực thi cùng security policy.
- Không để Pod mới có quyền rộng hơn chỉ vì cần debug.
- NetworkPolicy cần áp dụng cho candidate label và namespace đúng.
- Shared cache/session phải giữ tenant isolation.
- Audit phải phân biệt version.
- Rollback không được đưa về image có lỗ hổng đã bị chặn nếu policy không cho phép.

### 17.3. Blue-Green

Hai pool có thể cùng tồn tại nhưng chỉ gateway được phép route. Blue và Green cần identity riêng nếu quyền khác nhau, secret scope rõ, network access giới hạn, data compatibility và tenant boundary, route cutover có approval/policy, origin không thể bị gọi trực tiếp. Khi rollback, route về pool cũ vẫn qua cùng lớp authorization.

Không tạo một đường debug public để truy cập Green trong lúc Blue đang phục vụ.

### 17.4. Canary

Canary cần cả routing rule và membership/authorization:

- Cohort assignment dựa trên identity đã xác minh.
- Candidate weight không vượt policy.
- User ngoài cohort không thể tự chọn candidate.
- Tenant và route được giới hạn.
- Kill switch đưa candidate về 0.
- Audit ghi cohort decision và version.
- Nếu membership service lỗi, hành vi fail closed hoặc stable fallback.

### 17.5. Bảng tổng hợp

| Strategy | Kiểm soát truy cập chính | Kiểm tra bổ sung |
|---|---|---|
| Recreate | AuthN/AuthZ và route gate trước khi mở traffic | Không mở origin sớm; validate policy trên instance mới |
| Rolling Update | Policy nhất quán giữa Pod cũ và mới | NetworkPolicy, ServiceAccount và cache/session |
| Blue-Green | Gateway chỉ route tới pool được phép | Origin private, identity và quyền hai pool |
| Canary | Cohort membership đã xác minh cộng traffic split | Chặn header spoofing, tenant isolation, kill switch |

## 18. Thu hồi quyền và đóng thử nghiệm

Khi thử nghiệm kết thúc:

1. Đặt candidate route/weight về trạng thái theo release policy.
2. Tắt feature flag hoặc đóng preview endpoint.
3. Gỡ user/tenant khỏi cohort.
4. Thu hồi session/token hoặc giảm TTL theo policy.
5. Xóa temporary credential và rotate secret đã cấp.
6. Thu hồi role/RoleBinding và quyền CI tạm thời.
7. Xóa hoặc khóa preview DNS/Ingress.
8. Kiểm tra origin và internal route không còn mở ngoài phạm vi.
9. Dọn dataset/snapshot theo retention.
10. Giữ audit log và release evidence theo policy.
11. Xác minh stable/candidate không còn đường truy cập ngoài ý muốn.

Không chỉ xóa URL khỏi tài liệu rồi coi thử nghiệm đã đóng. Cần xác minh route, identity, network và credential thực tế.

## 19. Incident response khi phát hiện truy cập ngoài phạm vi

Nếu phát hiện user hoặc service ngoài cohort truy cập candidate:

1. Ghi nhận thời điểm, identity, release, route và resource bị truy cập.
2. Xác định đường vào: gateway, origin, internal service hay credential.
3. Tạm dừng promotion và đóng route candidate nếu cần.
4. Thu hồi token/session/credential có liên quan.
5. Chặn nguồn truy cập hoặc policy sai.
6. Kiểm tra access log, audit, trace và data access.
7. Xác định dữ liệu đã bị đọc/thay đổi/export.
8. Đối chiếu tenant và business record.
9. Khôi phục cấu hình/network policy từ revision đã biết là tốt.
10. Kiểm tra candidate không còn đường bypass.
11. Thông báo theo quy trình incident/security của tổ chức.
12. Chỉ mở lại khi negative tests và authorization gates đạt.

Nếu nghi ngờ credential bị lộ, không chỉ block IP; phải rotate/revoke credential và kiểm tra các identity khác có cùng quyền.

## 20. Bài thực hành: bảo vệ Canary cohort của orders-api

### Mục tiêu

Tạo candidate orders-api V2 chỉ cho phép một nhóm tester và tenant beta đã được phê duyệt. Người học phải chứng minh user ngoài nhóm không thể truy cập candidate qua gateway, origin hoặc internal service; tester hợp lệ chỉ truy cập được dữ liệu trong tenant được cấp.

### Chuẩn bị

- Kubernetes cluster hoặc môi trường cloud thử nghiệm.
- Stable V1 và candidate V2.
- Gateway/Ingress có OIDC authentication.
- Identity provider và nhóm QA/beta.
- Service/tenant authorization.
- NetworkPolicy hoặc firewall/security group.
- Database test với ít nhất hai tenant.
- Feature flag/cohort assignment service.
- Audit log và dashboard.
- Synthetic test data.

### Bước 1 — Định nghĩa cohort

1. Tạo nhóm orders-beta-testers.
2. Gán một số identity test đã được phê duyệt.
3. Gán tenant A vào beta scope.
4. Đặt release ID và expiration.
5. Ghi owner và quyền được cấp.
6. Không thêm quyền admin hoặc quyền export nếu không cần.

### Bước 2 — Bảo vệ gateway và origin

1. Bật OIDC authentication trên preview route.
2. Xóa header identity do client gửi.
3. Gắn cohort context từ claim đã xác minh.
4. Giới hạn origin chỉ nhận traffic từ gateway.
5. Đặt candidate Service internal-only.
6. Áp dụng NetworkPolicy cho gateway và dependency được phép.
7. Thử truy cập trực tiếp origin/Service và xác nhận bị chặn.

### Bước 3 — Kiểm tra authorization

Chạy các trường hợp:

- Tester thuộc tenant A gọi order tenant A: cho phép.
- User ngoài cohort gọi candidate: từ chối.
- Tester tenant A đọc order tenant B: từ chối.
- Client tự gửi X-Test-Group: không được cấp quyền.
- Token hết hạn: từ chối.
- Tester gọi API admin: từ chối.
- Service candidate gọi database ngoài scope: bị chặn.

Ghi status code, audit decision và xác nhận không có side effect.

### Bước 4 — Kiểm tra Canary routing

1. Đặt candidate weight theo policy.
2. Xác minh chỉ cohort hợp lệ được route tới candidate.
3. Kiểm tra user ngoài cohort luôn đi stable hoặc bị từ chối theo policy.
4. Thử sửa cookie/header để ép vào candidate.
5. Kiểm tra assignment ổn định trong cùng workflow.
6. Kiểm tra log phân biệt stable/candidate mà không lộ token.

### Bước 5 — Thu hồi và đóng thử nghiệm

1. Gỡ một tester khỏi cohort.
2. Kiểm tra access token/session cũ bị thu hồi theo SLA.
3. Tắt preview route hoặc hết hạn release scope.
4. Thu hồi credential tạm thời.
5. Xác minh origin không truy cập được.
6. Xác minh NetworkPolicy và RBAC vẫn ở trạng thái mong muốn.
7. Lưu audit record.

### Bảng ghi kết quả

| Test case | Identity/tenant | Đường truy cập | Kết quả mong đợi | Kết quả thực tế |
|---|---|---|---|---|
| Tester hợp lệ | QA / tenant A | Preview gateway | Allow trong scope |  |
| User ngoài cohort | External / tenant A | Preview gateway | Deny hoặc stable theo policy |  |
| Giả mạo header | External / tenant A | Preview gateway | Không được nhận candidate |  |
| Cross-tenant | QA / tenant A đọc B | Application API | Deny |  |
| Direct origin | External | Origin IP/hostname | Block |  |
| Direct Service | Pod không tin cậy | ClusterIP | Block |  |
| Expired token | QA / tenant A | Preview gateway | Deny |  |
| Revoked member | QA đã bị gỡ | Preview gateway | Deny trong SLA thu hồi |  |
| Admin API | Beta tester | Candidate API | Deny |  |

### Câu hỏi phân tích

- Vì sao traffic split 5% không bảo vệ candidate khỏi user ngoài cohort?
- Vì sao header X-Test-Group do client gửi không thể dùng làm bằng chứng membership?
- Gateway đã xác thực nhưng backend vẫn cần kiểm tra quyền vì lý do gì?
- Làm thế nào chặn truy cập trực tiếp origin?
- NetworkPolicy có thay thế application authorization không?
- Vì sao tenant ID trong URL/body cần được đối chiếu với identity?
- Cache key thiếu tenant hoặc release variant có thể gây rò dữ liệu thế nào?
- Khi membership service không truy cập được, nên fail open hay fail closed?
- Tester cần quyền gì để kiểm thử nhưng không trở thành admin?
- Khi release kết thúc, cần thu hồi những quyền và route nào?

### Tiêu chí hoàn thành

- Cohort có owner, scope và expiration.
- Authentication xác minh token và issuer/audience.
- Authorization deny-by-default.
- Header do client gửi không thể giả mạo membership.
- Tenant isolation được kiểm tra ở application layer.
- Origin và candidate Service không có đường bypass.
- NetworkPolicy/RBAC/ServiceAccount giới hạn đúng scope.
- Secret và data test được bảo vệ.
- Negative tests chứng minh request ngoài phạm vi bị từ chối.
- Revocation và cleanup được kiểm chứng.
- Audit log ghi được allow/deny và thay đổi policy.

## 21. Checklist bảo vệ nhóm thử nghiệm

- [ ] Cohort có release ID, owner, scope và expiration.
- [ ] Membership lấy từ identity/entitlement source tin cậy.
- [ ] Token kiểm tra signature, issuer, audience và expiry.
- [ ] Không tin header/cookie/query do client tự khai.
- [ ] Gateway xóa header giả mạo và chỉ truyền context đã xác minh.
- [ ] Application kiểm tra quyền trên từng resource và tenant.
- [ ] Authorization mặc định deny.
- [ ] Preview URL không được xem là bí mật.
- [ ] Origin chỉ nhận traffic từ gateway/backend được phép.
- [ ] Candidate Service không public nếu không cần.
- [ ] NetworkPolicy/firewall giới hạn ingress và egress.
- [ ] ServiceAccount và RBAC theo least privilege.
- [ ] Runtime role tách khỏi deploy/migration role.
- [ ] Secret không bake vào image hoặc log.
- [ ] Database role và data scope giới hạn.
- [ ] Test data được synthetic hoặc masked theo policy.
- [ ] Cache/session phân tách tenant và release khi cần.
- [ ] Feature flag không thay thế authorization.
- [ ] Canary assignment dựa trên identity đã xác minh.
- [ ] CI/CD có environment protection và artifact verification.
- [ ] Có audit cho membership, route, policy và secret access.
- [ ] Negative tests gồm direct origin, spoofed header và cross-tenant.
- [ ] Có hành vi fail closed hoặc stable fallback khi identity service lỗi.
- [ ] Có quy trình revoke user/session/credential.
- [ ] Preview route và temporary access được đóng sau thử nghiệm.
- [ ] Có incident runbook khi phát hiện truy cập ngoài phạm vi.

## 22. Tự đánh giá

Người học hoàn thành bài khi có thể chứng minh chỉ identity thuộc cohort đã được phê duyệt mới truy cập được candidate trong đúng tenant, route và thời hạn cho phép. Người học cần chứng minh các đường bypass như direct origin, spoofed header, internal Service và credential hết hạn đều bị chặn.

**Sai lầm cần tránh:** coi Canary percentage là authorization; dùng URL khó đoán hoặc IP allowlist làm lớp bảo vệ duy nhất; tin header do client tự gửi; chỉ kiểm tra quyền tại gateway; cấp tester quyền admin; để candidate có egress và database permission quá rộng; chia sẻ cache thiếu tenant scope; và quên thu hồi preview route sau release.

Kết quả cuối cùng là một nhóm thử nghiệm có ranh giới rõ ràng: danh tính được xác minh, quyền được kiểm tra ở từng lớp, traffic chỉ đi qua đường đã phê duyệt, dữ liệu và dependency được cô lập, mọi quyết định được audit và quyền truy cập được thu hồi khi thử nghiệm kết thúc.

