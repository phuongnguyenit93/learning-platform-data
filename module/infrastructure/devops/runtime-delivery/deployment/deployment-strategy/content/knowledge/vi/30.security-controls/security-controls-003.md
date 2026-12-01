# Phân tách môi trường và quyền truy cập của phiên bản thử nghiệm

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, phiên bản thử nghiệm (candidate) thường được chạy song song với phiên bản ổn định (stable) để kiểm tra startup, readiness, tải, hành vi nghiệp vụ và khả năng tương thích trước khi mở rộng traffic. Nhưng việc chỉ gắn nhãn `test`, tạo một namespace riêng hoặc giảm traffic xuống 5% chưa đủ để bảo vệ production. Candidate vẫn có thể đọc dữ liệu thật, gọi API nội bộ, sử dụng secret production hoặc ghi dữ liệu ngoài phạm vi nếu identity và network permission của nó quá rộng.

Phân tách môi trường và quyền truy cập cần được thiết kế như một ranh giới bảo mật xuyên suốt: tài khoản/project/cluster, namespace và workload, service identity, RBAC/IAM, network, secret, dữ liệu, routing và quyền của người vận hành. Mức cô lập phải tương ứng với mức độ tin cậy của code thử nghiệm và hậu quả nếu code bị lỗi hoặc bị khai thác.

Bài học này hướng dẫn lựa chọn mức isolation phù hợp, cấp quyền tối thiểu cho candidate, bảo vệ dữ liệu và secret, kiểm soát truy cập vào endpoint thử nghiệm, phối hợp CI/CD và GitOps, quản lý quyền promote/rollback, ghi audit và áp dụng các kiểm soát này cho Kubernetes hoặc cloud.

## 1. Vì sao cần tách môi trường và quyền của candidate?

Candidate có thể chứa code mới chưa được kiểm chứng đầy đủ. Khi chạy, nó có thể:

- Đọc hoặc sửa dữ liệu production vượt quá phạm vi test.
- Gọi nhầm payment, email, notification hoặc API đối tác thật.
- Ghi message vào queue production hoặc tiêu thụ message của workload khác.
- Truy cập secret, signing key, database credential hoặc cloud metadata không cần thiết.
- Gây tải lên database, broker hoặc dịch vụ dùng chung.
- Bị gọi trực tiếp qua endpoint preview mà không qua gateway xác thực.
- Bị người dùng hoặc pipeline không có thẩm quyền thay đổi traffic, image hay cấu hình.

Mục tiêu của isolation là giới hạn **blast radius** khi candidate có lỗi hoặc bị xâm nhập. Một candidate chỉ nên có quyền với tài nguyên cần cho bài kiểm thử, trong thời gian cần thiết và trong phạm vi được phê duyệt.

### 1.1. Phân biệt môi trường thử nghiệm và production canary

Hai tình huống thường bị gọi chung là “test version” nhưng có rủi ro khác nhau:

| Tình huống | Traffic/data | Quyền cần thiết | Mục tiêu kiểm soát |
|---|---|---|---|
| Test/staging candidate | Dữ liệu synthetic hoặc đã masking; traffic nội bộ/test | Identity riêng, quyền thấp, không có quyền ghi production | Kiểm thử chức năng, tích hợp, startup, tải và bảo mật |
| Preview trước production | Traffic từ tester/nhóm được phép; dữ liệu test hoặc subset được phê duyệt | Quyền giới hạn theo tester, route và dependency | Xác minh hành vi gần production mà không mở công khai |
| Production canary | Một phần traffic production và có thể xử lý dữ liệu thật | Quyền production tối thiểu theo đúng nghiệp vụ của candidate | Đo hành vi thực tế với blast radius được giới hạn |

Production canary không phải staging. Khi candidate nhận request thật, nó đang xử lý dữ liệu và side effect production. Không thể dùng quyền staging để giả định an toàn nếu candidate cần ghi đơn hàng hoặc gọi payment provider; thay vào đó cần cấp đúng quyền production nhưng giới hạn theo service, operation, tenant/cohort và quota có thể áp dụng.

## 2. Xác định ranh giới bảo mật theo nhiều lớp

Không có một lớp duy nhất đảm bảo isolation. Có thể thiết kế theo các lớp sau:

1. **Organization/account/project/subscription:** tách billing, IAM boundary, quota và tài nguyên cloud.
2. **Network/VPC/VNet:** tách subnet, route, firewall, private endpoint và egress.
3. **Cluster/node pool:** tách control plane, node, kernel và workload có mức tin cậy khác nhau.
4. **Namespace/workload:** tách resource quota, service account, policy và lifecycle.
5. **Identity/authorization:** mỗi workload và operator có danh tính, quyền riêng.
6. **Data/secret:** tách database, schema, bucket, key, credential và dữ liệu test.
7. **Ingress/routing:** giới hạn ai được gọi preview/candidate và candidate nhận loại traffic nào.
8. **CI/CD/GitOps:** giới hạn ai được build, approve, deploy, đổi route và promote.
9. **Audit/observability:** ghi nhận truy cập, thay đổi và hoạt động nhạy cảm.

Mức cô lập càng mạnh thì chi phí vận hành và độ phức tạp càng cao. Chọn ranh giới dựa trên threat model, compliance, độ nhạy dữ liệu, mức tin cậy của code và khả năng chịu rủi ro.

### 2.1. Các mức isolation thường gặp

| Mức | Cách triển khai | Ưu điểm | Giới hạn/rủi ro |
|---|---|---|---|
| Cùng process/function, khác version | Nhiều version trong cùng function hoặc runtime; routing theo alias | Chi phí thấp, chuyển version nhanh | Có thể dùng chung một số cấu hình, identity, quota hoặc tài nguyên tùy nền tảng |
| Cùng cluster, khác namespace | Namespace riêng cho staging/candidate | Tách namespaced resources, quota và một số policy | Namespace không phải ranh giới kernel/network tuyệt đối; cluster-scoped resources và node vẫn dùng chung |
| Cùng cluster, khác node pool | Candidate chạy trên node riêng, có taint/affinity | Tách compute và giảm ảnh hưởng noisy neighbor | Vẫn dùng chung control plane, kernel nếu cùng loại node và một số network/control resources |
| Khác cluster, cùng cloud account/project | Cluster độc lập, có network/IAM riêng | Tách control plane và cấu hình cluster | Account/project-level permission, quota hoặc network có thể vẫn dùng chung |
| Khác account/project/subscription | Tách identity, network, quota, billing và resource ownership | Ranh giới mạnh hơn, phù hợp workload không tin cậy hoặc dữ liệu nhạy cảm | Quản trị, kết nối và đồng bộ phức tạp hơn |

Namespace hữu ích cho quản trị và policy nhưng không nên được xem như một sandbox chống lại mọi workload độc hại. Với code không tin cậy, workload có yêu cầu compliance cao hoặc cần cách ly tenant mạnh, cân nhắc cluster/account riêng, node isolation và runtime hardening.

## 3. Nguyên tắc cấp quyền tối thiểu

Candidate cần quyền ít nhất để hoàn thành test hoặc xử lý phần traffic được phân bổ. Áp dụng các nguyên tắc:

- **Deny by default:** không có quyền thì mặc định bị từ chối.
- **Least privilege:** chỉ cấp action/resource cần thiết, tránh `*` nếu không bắt buộc.
- **Separate identities:** stable, candidate, CI deployer và human operator có identity riêng khi kiến trúc cho phép.
- **Short-lived access:** dùng token/credential có thời hạn ngắn và rotation tự động.
- **Environment-scoped:** identity staging không được kế thừa quyền production.
- **Resource-scoped:** giới hạn theo ARN/resource ID, namespace, database/schema, bucket hoặc topic cụ thể.
- **Operation-scoped:** tách read, write, delete, publish, consume, admin và key-use.
- **Auditable:** mọi quyền nhạy cảm và thay đổi quyền đều có owner, lý do và audit event.
- **Revocable:** có thể thu hồi candidate identity hoặc route mà không làm ảnh hưởng stable.

Không dùng chung một admin credential cho cả stable và candidate chỉ để cấu hình đơn giản. Nếu hai version dùng chung một role, hãy kiểm tra role đó có quyền rộng hơn nhu cầu của candidate hay không; tách workload hoặc thu hẹp policy khi có thể.

## 4. Phân tách Kubernetes Namespace, ServiceAccount và RBAC

### 4.1. Tạo namespace riêng

Có thể tạo namespace riêng cho preview hoặc candidate:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-preview
  labels:
    environment: preview
    app.kubernetes.io/part-of: checkout
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Namespace giúp giới hạn nhiều resource namespaced và làm cơ sở áp dụng quota, network policy, RBAC và admission policy. Pod Security Admission labels cần được cluster hỗ trợ và cấu hình đúng; nhãn namespace không tự thay thế toàn bộ security context của Pod.

### 4.2. ServiceAccount riêng cho candidate

Mỗi workload nên dùng service identity phù hợp. Nếu ứng dụng không cần gọi Kubernetes API, tắt tự động mount token:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-candidate
  namespace: checkout-preview
automountServiceAccountToken: false
```

Nếu cần gọi Kubernetes API, chỉ cấp quyền cụ thể. Ví dụ candidate chỉ được đọc ConfigMap trong namespace của nó:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-candidate-config-reader
  namespace: checkout-preview
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["checkout-preview-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-candidate-config-reader
  namespace: checkout-preview
subjects:
  - kind: ServiceAccount
    name: checkout-candidate
    namespace: checkout-preview
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-candidate-config-reader
```

RoleBinding chỉ cấp quyền trong namespace tương ứng. Tránh gán `cluster-admin`, `edit` hoặc `admin` cho service account của ứng dụng. Quyền đọc Secret cũng cần được cấp riêng và chỉ cho đúng secret name nếu ứng dụng thật sự cần truy cập Kubernetes Secret API.

### 4.3. Tách quyền operator và deployer

Người phát triển có thể cần xem log của candidate nhưng không nhất thiết được đọc Secret hoặc sửa production Service. CI deployer có thể cập nhật Deployment ở namespace preview nhưng không được cấp quyền sửa ClusterRole, admission policy hoặc namespace production.

| Identity | Quyền phù hợp | Không nên mặc định có |
|---|---|---|
| Developer/tester | Xem Pod status, log và test endpoint theo quyền | Đọc Secret, exec vào Pod production, sửa traffic production |
| Preview deployer | Tạo/cập nhật resource trong namespace preview được chỉ định | Cluster admin, quyền trên namespace production |
| Production approver | Phê duyệt promotion theo policy | Dùng chung credential của runtime workload |
| Runtime candidate | Truy cập dependency được cấp riêng | Quyền quản trị Kubernetes hoặc truy cập mọi namespace |
| Auditor | Đọc audit/release record | Sửa workload, secret hoặc decision history |

## 5. Network isolation và kiểm soát egress

Candidate không nên được phép kết nối mọi địa chỉ nội bộ chỉ vì nó chạy trong VPC hoặc cluster. Áp dụng network policy/firewall theo hướng deny-by-default, sau đó chỉ mở các luồng cần thiết.

Với Kubernetes, NetworkPolicy cần CNI hỗ trợ enforcement. Ví dụ policy dưới đây chặn ingress/egress mặc định cho Pod trong namespace preview; các policy bổ sung sẽ mở các luồng cụ thể:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: checkout-preview
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Ví dụ chỉ cho phép traffic từ preview gateway vào port 8080 và egress đến DNS cùng một service dependency đã gắn label. Cần điều chỉnh selector, namespace và port theo cluster thực tế:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-candidate-allow-listed-flows
  namespace: checkout-preview
spec:
  podSelector:
    matchLabels:
      app: checkout-api
      track: candidate
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: preview-gateway
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              name: checkout-dependencies
          podSelector:
            matchLabels:
              app: checkout-test-db
      ports:
        - protocol: TCP
          port: 5432
```

Ví dụ là cấu trúc minh họa; một số CNI xử lý DNS, namespace labels hoặc policy composition khác nhau. Cần xác minh policy được enforce bằng connectivity test. NetworkPolicy chuẩn của Kubernetes không cung cấp mọi khả năng FQDN egress hoặc kiểm soát layer 7; dùng firewall, service mesh hoặc egress gateway nếu cần kiểm soát hostname/API bên ngoài.

### 5.1. Egress thường quan trọng hơn ingress

Một candidate bị lộ endpoint có thể nguy hiểm, nhưng một candidate có quyền egress rộng cũng có thể truy cập metadata endpoint, database production hoặc API đối tác. Hãy xác định:

- DNS resolver và endpoint nội bộ cần thiết.
- Database/test broker riêng.
- API mock hoặc sandbox của đối tác.
- Secret manager/KMS endpoint cần dùng.
- Telemetry collector.
- Các destination bị cấm, đặc biệt production control plane hoặc metadata endpoint không cần thiết.

Không cho phép `0.0.0.0/0` egress chỉ để test nhanh nếu có thể thay bằng danh sách destination rõ ràng. Nếu cần internet package download, thực hiện ở build stage hoặc qua proxy có policy; runtime candidate thường không cần tải dependency tùy ý.

## 6. Tách secret, credential và workload identity

Candidate không nên dùng chung database password, API key, signing key hoặc cloud role với production stable nếu nó không cần quyền tương đương.

### 6.1. Secret theo môi trường

- Staging dùng database/broker/bucket riêng hoặc dữ liệu đã masking.
- Preview dùng secret scope theo preview environment và có TTL.
- Production canary chỉ nhận secret production tối thiểu cho nghiệp vụ mà candidate thực sự phục vụ.
- Không bake secret vào container image, source code, ConfigMap hoặc build log.
- Không copy production secret sang staging để “giống môi trường thật”.

Secret nên được lấy từ secret manager hoặc cơ chế workload identity; hạn chế lưu giá trị bí mật trực tiếp trong Git. Nếu GitOps dùng encrypted secret, kiểm soát ai được giải mã và nơi key giải mã tồn tại.

### 6.2. Workload identity thay cho credential tĩnh

Trên cloud, ưu tiên federated workload identity, IAM role/service account binding hoặc managed identity thay cho access key dài hạn. Ràng buộc trust policy theo:

- Cluster/account/project và namespace.
- Kubernetes ServiceAccount hoặc workload identity subject.
- Environment/namespace cụ thể.
- Audience và token issuer hợp lệ.
- Role chỉ có action/resource cần thiết.

Không cho candidate assume role chỉ dựa trên tên service dễ đoán nếu một workload khác có thể giả mạo subject. Kiểm tra chính xác trust relationship, issuer, audience và subject condition.

### 6.3. Quyền với signing/encryption key

Candidate thường chỉ cần gọi một operation cụ thể qua service hoặc KMS key, không cần quyền export private key. Tách các quyền:

- Verify public signature so với sign bằng private key.
- Encrypt so với decrypt.
- Generate data key so với administer key policy.
- Use key so với rotate/delete key.

Không cấp quyền `kms:*`, `secretsmanager:*` hoặc quyền tương đương trên toàn account nếu chỉ cần đọc một secret hoặc gọi `Decrypt` trên một key được chỉ định.

## 7. Bảo vệ dữ liệu và side effect của phiên bản thử nghiệm

### 7.1. Ưu tiên synthetic hoặc masked data

Staging/preview nên dùng dữ liệu synthetic, dữ liệu đã masking hoặc dataset được phê duyệt. Khi copy dữ liệu production để kiểm thử, cần:

- Loại bỏ hoặc thay thế PII, token, credential và dữ liệu nhạy cảm.
- Giữ tính nhất quán quan hệ nếu test cần dữ liệu liên kết.
- Giới hạn người được truy cập dataset.
- Đặt retention/TTL và xóa bản sao sau khi test.
- Ghi nguồn dữ liệu, thời điểm tạo snapshot và phương pháp masking.
- Ngăn candidate ghi ngược vào hệ thống production.

Masking cần tránh giữ nguyên giá trị có thể nhận diện hoặc suy ra danh tính. Hash đơn giản trên email/số điện thoại không phải lúc nào cũng đủ bảo vệ nếu miền giá trị nhỏ và có thể dò ngược.

### 7.2. Mock và sandbox cho side effect

Trong test, chuyển payment, email, SMS, shipment, webhook và notification sang sandbox/mock. Nếu phải test tích hợp production thật, giới hạn theo test account/merchant/tenant, số tiền thử nghiệm, allowlist destination và idempotency key riêng.

Candidate cần được bảo vệ khỏi việc vô tình:

- Capture khoản thanh toán thật.
- Gửi email/SMS đến khách hàng.
- Tạo shipment hoặc refund thật.
- Publish message vào topic production.
- Gọi webhook đối tác ngoài scope.

### 7.3. Production canary và quyền ghi

Khi candidate nhận production traffic, không thể mặc định tất cả side effect đều mock. Cần giới hạn quyền theo nghiệp vụ, ví dụ candidate chỉ được ghi bảng/field mà release cần, publish event version tương thích hoặc gọi payment operation đã được phê duyệt. Nếu không thể tách quyền đủ an toàn, giảm phạm vi canary hoặc kiểm thử trong môi trường riêng trước.

## 8. Kiểm soát truy cập vào endpoint candidate

Endpoint preview không nên trở thành một đường vòng bỏ qua authentication/authorization của production.

Các biện pháp thường dùng:

- Internal ingress hoặc private load balancer cho tester nội bộ.
- SSO/OIDC authentication và group-based authorization.
- mTLS/service identity cho service-to-service preview.
- Allowlist VPN/IP hoặc identity-aware proxy nếu phù hợp.
- Short-lived test token với audience/scope riêng.
- Rate limit, request size limit và quota để tránh abuse.
- Không công bố URL preview trong DNS/public route nếu không cần.
- Tách host/path hoặc route identifier rõ ràng để tránh nhầm với stable.

Nếu dùng header như `X-Preview-Version`, gateway phải xác thực caller và ghi đè header do client tự gửi. Không để người dùng công khai tự chọn version bằng header chưa được kiểm soát.

### 8.1. Canary routing không thay thế authorization

Weighted routing quyết định request đi đến version nào; nó không quyết định caller có quyền truy cập dữ liệu hay operation đó. Candidate phải kiểm tra authentication/authorization giống stable hoặc chặt hơn. Không bỏ qua auth để giảm độ trễ canary.

Nếu muốn chỉ tester nội bộ gọi candidate, dùng route riêng có auth policy riêng và không đưa route đó vào public traffic split. Nếu candidate nhận 5% production traffic, những request đó vẫn phải qua authorization và policy dữ liệu production.

## 9. CI/CD và GitOps: ai được build, deploy và promote?

Pipeline cần tách quyền theo giai đoạn:

| Vai trò | Được phép | Cần bị giới hạn |
|---|---|---|
| Build identity | Build artifact, ký provenance, đẩy image vào registry được phép | Không tự cấp production IAM role hoặc sửa policy runtime |
| Preview deployer | Deploy vào preview namespace/account | Không deploy production hoặc đọc secret production |
| Test runner | Gọi preview endpoint, chạy test và đọc telemetry | Không sửa deployment, secret hoặc route |
| Production promoter | Cập nhật desired state/alias/traffic sau approval | Không sửa source artifact hoặc tự bỏ qua gate |
| Security approver | Phê duyệt policy/exception theo phạm vi | Không dùng credential runtime của candidate |
| Auditor | Đọc release record, policy và audit event | Không sửa event hoặc workload |

### 9.1. Promote cùng artifact đã kiểm thử

Build một artifact có digest bất biến, kiểm thử artifact đó trong preview, sau đó promote đúng digest qua staging/canary/production. Không rebuild từ cùng tag hoặc branch rồi giả định binary giống nhau.

Release record nên liên kết:

- Source commit và build ID.
- Artifact digest và provenance/signature.
- Config/manifest revision.
- Test environment và kết quả security scan.
- Identity đã deploy và identity đã approve.
- Candidate scope, traffic weight và thời điểm promote.

### 9.2. GitOps permission boundary

GitOps controller nên có quyền đúng cluster/namespace và repository path được giao. Tách repo/path hoặc controller identity cho preview và production nếu mức rủi ro yêu cầu. Branch protection, CODEOWNERS hoặc approval policy cần ngăn một contributor tự thay đổi manifest production cùng với code candidate.

Không cấp quyền sửa ClusterRole, NetworkPolicy production, admission policy hoặc secret store chỉ vì pipeline cần cập nhật Deployment. Dùng resource allowlist và policy-as-code để giới hạn loại resource và field có thể thay đổi.

## 10. Kiểm soát theo từng chiến lược triển khai

| Chiến lược | Rủi ro isolation chính | Kiểm soát cần có |
|---|---|---|
| Recreate | Workload cũ bị dừng; candidate có thể trở thành workload duy nhất trước khi được kiểm chứng đủ | Xác minh artifact, identity, secret và network policy trước cutover; có maintenance/restore plan |
| Rolling Update | Stable và candidate cùng chạy trong một Deployment/selector; có thể dùng chung ServiceAccount và Secret | Nếu cần quyền khác nhau, tách workload identity/Deployment; theo dõi mixed-version và compatibility |
| Blue-Green | Hai môi trường cùng tồn tại; Green có thể truy cập dữ liệu/secret production giống Blue | Green dùng identity/config riêng; route cutover có approval; test dữ liệu và quyền trước khi mở traffic |
| Canary | Candidate nhận một phần production traffic; có thể xử lý dữ liệu thật và tạo side effect thật | Least privilege theo operation, traffic cap, auth giống stable, guardrail theo version và kill switch |

### 10.1. Rolling Update không tự tạo identity riêng cho revision

Trong một Kubernetes Deployment, các ReplicaSet revision thường kế thừa Pod template của Deployment. Nếu Pod template dùng một ServiceAccount và cùng secret reference, Pod cũ và mới thường có cùng quyền. Chỉ thay image không tự làm candidate có quyền thấp hơn.

Nếu cần candidate có quyền riêng, có thể dùng Deployment riêng với ServiceAccount, policy và config riêng; điều này cũng giúp route và metric theo version rõ hơn. Khi đó cần thiết kế Service selector/traffic split tránh vô tình gửi toàn bộ traffic đến candidate.

### 10.2. Blue-Green cần kiểm tra quyền của cả hai môi trường

Blue và Green có thể dùng chung database hoặc external service. Nếu Green được cấp quyền ghi giống Blue, lỗi trong Green có thể ảnh hưởng dữ liệu production ngay cả trước khi cutover nếu có synthetic/background traffic. Nếu Green chỉ test bằng dữ liệu riêng, xác minh quyền và connection không thể ghi nhầm vào database Blue.

### 10.3. Canary cần giới hạn side effect theo exposure

Giảm traffic xuống 1% không có nghĩa chỉ 1% rủi ro. Một request candidate có thể thực hiện thao tác tài chính lớn, xóa dữ liệu hoặc publish event gây hiệu ứng dây chuyền. Cần đánh giá rủi ro theo operation, không chỉ theo tỷ lệ traffic.

## 11. Ví dụ Kubernetes: preview workload có identity và network riêng

Một cấu hình preview có thể gồm Namespace, ServiceAccount, ResourceQuota, LimitRange và NetworkPolicy. Ví dụ dưới đây minh họa một phần policy; cần điều chỉnh theo CNI, cluster và workload thực tế.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-budget
  namespace: checkout-preview
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "20"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: preview-defaults
  namespace: checkout-preview
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-candidate
  namespace: checkout-preview
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-candidate
  namespace: checkout-preview
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-candidate
  template:
    metadata:
      labels:
        app: checkout-candidate
        track: candidate
    spec:
      serviceAccountName: checkout-candidate
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:0123456789abcdef
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
```

ResourceQuota giới hạn mức tiêu thụ của preview namespace; nó không phải ranh giới bảo mật thay cho IAM/network. Pod security context giảm quyền của process trong container; nó không thay thế node isolation hoặc runtime sandbox khi chạy code không tin cậy.

## 12. Ví dụ cloud: identity riêng cho candidate

Trong cloud, có thể dùng account/project/subscription riêng cho staging và workload identity riêng cho candidate. Một policy nên ràng buộc principal theo workload cụ thể, chỉ cho phép đọc secret preview và truy cập database test.

Ví dụ policy giả lập:

```yaml
identity:
  name: checkout-candidate-runtime
  trust:
    issuer: https://cluster.example.internal
    subject: system:serviceaccount:checkout-preview:checkout-candidate
    audience: cloud-workload-identity
  permissions:
    - action: secrets.read
      resource: secret://preview/checkout/db-credential
    - action: database.connect
      resource: database://preview/checkout
    - action: telemetry.write
      resource: telemetry://preview/checkout
  deny:
    - action: secrets.read
      resource: secret://production/*
    - action: database.write
      resource: database://production/*
    - action: iam.admin
      resource: "*"
```

Đây là pseudoconfiguration để thể hiện nguyên tắc; cú pháp IAM thật phụ thuộc cloud provider. Trong policy thực tế, dùng đúng ARN/resource ID, condition key và principal format của nền tảng. Explicit deny chỉ có hiệu lực theo semantics của IAM provider; cần kiểm tra policy evaluation end-to-end.

### 12.1. Khi candidate cần production read-only

Một số kiểm thử cần đọc dữ liệu production đã được phê duyệt nhưng không được ghi. Có thể cấp role riêng chỉ có quyền read trên view/table/bucket cụ thể, đồng thời:

- Dùng replica/read-only endpoint nếu phù hợp consistency requirement.
- Mask hoặc tokenization field nhạy cảm trước khi candidate nhận dữ liệu.
- Giới hạn row/tenant scope nếu database hỗ trợ.
- Audit query/access và đặt quota/rate limit.
- Chặn đường ghi ở cả IAM lẫn database privilege, không chỉ dựa vào code.

Nếu candidate cần ghi vào production để thực hiện canary, phải coi đây là quyền production thực sự. Dùng operation-specific permission, idempotency, audit và rollback/compensation plan; không giả định read-only vì traffic chỉ chiếm tỷ lệ nhỏ.

## 13. Kiểm soát quyền theo vòng đời candidate

Quyền candidate nên được cấp và thu hồi theo trạng thái release:

1. **Build:** CI build identity tạo artifact và provenance; không cần secret runtime production.
2. **Preview deploy:** preview deployer cập nhật namespace/account preview; candidate runtime nhận identity preview.
3. **Test:** test runner được gọi endpoint và đọc telemetry; không được đọc secret hoặc sửa workload nếu không cần.
4. **Approval:** approver kiểm tra test, scan, scope và release record.
5. **Production canary:** cấp identity production tối thiểu cần cho operation được phép; mở traffic theo cap.
6. **Promote:** cập nhật routing và cấu hình qua pipeline/GitOps có approval; không thay artifact digest ngoài quy trình.
7. **Complete:** candidate trở thành stable theo release process; thu hồi preview-only credential và route tạm.
8. **Abort/rollback:** đưa traffic về trạng thái an toàn nếu tương thích; thu hồi candidate access nếu có sự cố.
9. **Cleanup:** xóa namespace, ephemeral environment, test data và secret tạm theo TTL; giữ audit record theo retention.

### 13.1. Quyền tạm thời phải có TTL

Quyền mở rộng tạm thời cần có:

- Owner chịu trách nhiệm.
- Lý do và ticket/release ID.
- Resource/action cụ thể.
- Thời điểm bắt đầu và hết hạn.
- Approver phù hợp với mức rủi ro.
- Audit và cảnh báo khi sắp hết hạn.
- Cơ chế tự động thu hồi hoặc xác minh thu hồi.

Không để role preview được quyền production tồn tại vô thời hạn sau khi release kết thúc.

## 14. Quan sát và audit security controls

Theo dõi cả hành vi workload và thay đổi quyền:

| Tín hiệu | Điều cần phát hiện |
|---|---|
| Kubernetes API audit | Candidate hoặc operator gọi API ngoài quyền dự kiến |
| IAM/Cloud audit | Assume role, secret access, key use hoặc policy change bất thường |
| Network flow logs | Egress đến database, metadata endpoint hoặc API không nằm trong allowlist |
| Secret access events | Candidate đọc secret production hoặc đọc secret ngoài scope |
| Authentication/authorization failures | Caller trái phép thử truy cập preview/candidate |
| Runtime security events | Privilege escalation, shell/process bất thường, file write ngoài policy |
| Deployment/config drift | Workload chạy image, ServiceAccount, network policy hoặc config khác release record |
| Data access audit | Candidate đọc/ghi dataset hoặc tenant ngoài phạm vi |
| Temporary grant expiry | Role, token hoặc route tạm chưa bị thu hồi |

Metric nên gắn environment, workload identity, namespace, release ID và action category với cardinality được kiểm soát. Không ghi secret value hoặc token vào log.

## 15. Quy trình kiểm tra trước khi mở traffic candidate

Trước khi candidate nhận traffic từ tester hoặc production:

1. Xác minh image digest/provenance và scan kết quả theo policy.
2. Kiểm tra namespace/account/cluster đúng môi trường.
3. Xác minh ServiceAccount/workload identity và quyền thực tế bằng policy simulation hoặc access test.
4. Xác minh candidate không đọc được secret production ngoài scope.
5. Kiểm tra NetworkPolicy/firewall và thử kết nối đến destination được phép/bị cấm.
6. Xác minh database, broker, bucket và API endpoint đang trỏ đúng môi trường.
7. Xác minh dữ liệu test đã masking/synthetic và side effect đang dùng sandbox.
8. Kiểm tra preview endpoint có auth, rate limit và route scope đúng.
9. Xác minh telemetry có version, caller group, region và release ID.
10. Chạy smoke test, negative authorization test và test egress.
11. Chỉ mở traffic theo checkpoint sau khi approver/policy gate đạt.

Negative test rất quan trọng: không chỉ xác nhận candidate đọc được tài nguyên cần thiết mà còn phải chứng minh candidate bị từ chối khi truy cập secret, database, namespace hoặc API ngoài phạm vi.

## 16. Ví dụ thực hành: candidate checkout chạy ở preview và production canary

Giả sử `checkout-api:v2.5.0` được kiểm thử trước khi phát hành. Stable `v2.4.3` đang phục vụ production. Candidate cần đọc database, publish order event và gọi payment provider.

**Bước 1 — Preview isolation.** Tạo namespace `checkout-preview`, ServiceAccount `checkout-candidate`, quota và NetworkPolicy riêng. Candidate dùng database/broker test, payment sandbox và secret preview. CI deployer chỉ có quyền trên namespace này.

**Bước 2 — Negative security tests.** Xác minh candidate đọc được secret preview nhưng bị từ chối khi yêu cầu secret production; kết nối được test database nhưng không kết nối được production database; chỉ nhận ingress từ preview gateway.

**Bước 3 — Functional/load tests.** Chạy smoke, readiness, ramp-up và sustained load. Ghi artifact digest, test report, error rate, latency, dependency calls và caller group.

**Bước 4 — Approval.** Approver kiểm tra provenance, scan, access test, data handling, network egress và release record. Nếu đạt, tạo production rollout plan.

**Bước 5 — Production canary identity.** Candidate production dùng workload identity riêng có quyền kết nối database production và publish đúng order topic; không có quyền quản trị IAM hoặc đọc secret không liên quan. Payment operation chỉ được cấp theo quyền cần thiết và có idempotency.

**Bước 6 — Mở traffic nhỏ.** Router chuyển 1% traffic production đến candidate. Authentication/authorization vẫn chạy đầy đủ. Dashboard theo dõi error, latency, payment outcome, duplicate event, database access và egress theo version.

**Bước 7 — Quyết định.** Nếu guardrail đạt, tăng traffic theo checkpoint. Nếu candidate cố truy cập secret ngoài scope hoặc ghi sai topic, dừng promote và xử lý security incident; không chỉ giảm traffic rồi bỏ qua quyền vượt phạm vi.

**Bước 8 — Hoàn tất/cleanup.** Khi candidate được promote, thu hồi preview route và secret tạm; cập nhật ownership của production workload theo quy trình. Nếu abort, đưa traffic về stable khi tương thích, thu hồi identity candidate và lưu audit evidence.

## 17. Những anti-pattern cần tránh

- **Chỉ đổi namespace rồi coi là an toàn:** namespace không tự tách node, network, cloud IAM hoặc cluster-scoped resources.
- **Dùng chung ServiceAccount:** candidate có cùng quyền với stable dù code mới chưa được tin cậy.
- **Dùng production secret ở staging:** làm lộ credential thật qua môi trường có kiểm soát yếu hơn.
- **Cho egress toàn mạng:** candidate có thể gọi metadata, database hoặc API ngoài scope.
- **Dùng dữ liệu production chưa masking:** tăng rủi ro lộ PII và dữ liệu nhạy cảm.
- **Preview endpoint công khai không auth:** tạo đường bypass cho code chưa phát hành.
- **Dựa vào traffic percentage để giới hạn quyền:** một request nhỏ vẫn có thể tạo side effect lớn.
- **CI deployer có cluster-admin:** pipeline bị xâm nhập có thể sửa mọi workload/policy.
- **Candidate và stable dùng chung role quản trị key:** code thử nghiệm có thể sign/decrypt hoặc xóa key ngoài nhu cầu.
- **Không kiểm tra quyền âm:** chỉ test quyền được phép mà không test truy cập bị cấm.
- **Quyền tạm không hết hạn:** role/route/secret test còn tồn tại sau release.
- **Rebuild artifact khi promote:** production chạy binary khác artifact đã được kiểm thử.

## 18. Checklist phân tách môi trường và quyền truy cập

### Ranh giới môi trường

- [ ] Xác định candidate là staging/preview hay production canary.
- [ ] Chọn account/project/cluster/namespace theo threat model.
- [ ] Namespace có quota, policy và ownership rõ ràng.
- [ ] Workload không tin cậy được xem xét node/runtime isolation mạnh hơn.
- [ ] Network ingress/egress deny-by-default và có test enforcement.

### Identity và quyền

- [ ] Stable, candidate, CI deployer, test runner và operator có identity phù hợp.
- [ ] ServiceAccount không tự mount token nếu workload không cần Kubernetes API.
- [ ] RBAC/IAM chỉ cấp action/resource cụ thể; không cấp quyền admin rộng.
- [ ] Workload identity trust ràng buộc đúng issuer, subject, audience và environment.
- [ ] Secret/key permission tách read/sign/decrypt/admin và có audit.
- [ ] Quyền tạm có owner, approval, TTL và cơ chế thu hồi.

### Data, secret và network

- [ ] Staging/preview dùng synthetic hoặc masked data.
- [ ] Secret staging/preview tách khỏi production.
- [ ] Database, broker, bucket và API endpoint đúng môi trường.
- [ ] Side effect dùng sandbox/mock hoặc có giới hạn nghiệp vụ rõ.
- [ ] Candidate chỉ egress đến dependency được phê duyệt.
- [ ] Preview endpoint có authentication, authorization, rate limit và route scope.

### CI/CD, promotion và audit

- [ ] Artifact digest/provenance bất biến và được promote cùng artifact đã test.
- [ ] CI deployer chỉ có quyền đúng environment/resource.
- [ ] Production promotion có approval và quality/security gates.
- [ ] Negative authorization và egress tests đã chạy.
- [ ] Audit ghi actor, action, resource, release ID và thời điểm.
- [ ] Có alert cho secret access, IAM change, policy drift và egress bất thường.
- [ ] Cleanup thu hồi preview credential/route/data theo TTL.

Phân tách môi trường và quyền truy cập của phiên bản thử nghiệm giúp giới hạn ảnh hưởng khi candidate lỗi hoặc bị xâm nhập. Hãy xác định rõ candidate đang chạy trong staging, preview hay production canary; chọn ranh giới isolation phù hợp; cấp identity và quyền tối thiểu; tách secret, dữ liệu và network; bảo vệ endpoint; rồi kiểm tra cả quyền được phép lẫn quyền bị cấm trước khi mở traffic. Với production canary, giữ nguyên authentication/authorization và giới hạn quyền theo nghiệp vụ, bởi traffic nhỏ vẫn có thể tạo side effect production thật.
