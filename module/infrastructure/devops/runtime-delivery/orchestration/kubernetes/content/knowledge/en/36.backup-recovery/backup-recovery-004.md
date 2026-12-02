# Quản lý manifest, bí mật và thông tin cấu hình cần để tạo lại cụm

## 1. Mục tiêu: dựng lại được dịch vụ, không chỉ dựng lại được node

Trong Kubernetes, API server và các controller liên tục đưa tài nguyên về **trạng thái mong muốn**. Tuy nhiên, nếu mất toàn bộ control plane hoặc phải tạo một cluster mới sau sự cố, Kubernetes không thể tự biết những Deployment, Service, RBAC, StorageClass, CRD và cấu hình kết nối bên ngoài từng được áp dụng nếu không còn nguồn dữ liệu đáng tin cậy.

Để **tạo lại cụm và khôi phục workload an toàn**, cần giữ và kiểm tra ba nhóm tài sản:

1. **Khai báo trạng thái mong muốn**: manifest YAML, Helm chart và values, Kustomize overlay, GitOps configuration, chính sách và phiên bản các thành phần.
2. **Thông tin bí mật và vật liệu tin cậy**: nguồn Secret, thông tin truy cập registry/cloud, khóa mã hóa/giải mã, CA và chứng chỉ cần thiết, cơ chế tạo lại hoặc cấp mới credential.
3. **Dữ liệu cùng cấu hình nền**: snapshot etcd nếu chọn khôi phục trạng thái cũ; backup dữ liệu volume/database; IaC và cấu hình mạng, DNS, IAM, storage, load balancer để cluster mới có thể phục vụ lưu lượng.

Bài này thuộc chủ đề **Sao lưu và phục hồi** trong vận hành Kubernetes: tập trung vào **quản lý manifest, bí mật và thông tin cấu hình cần để tạo lại cụm**, từ khâu kiểm kê, bảo quản đến diễn tập khôi phục. Ví dụ dùng Git, Kustomize và cluster Linux tự quản lý; cùng nguyên tắc áp dụng cho Helm, GitOps controller và Kubernetes managed service nếu điều chỉnh theo công cụ nhà cung cấp.

**Tình huống xuyên suốt:** một cluster chạy API `orders-api`, Ingress, HPA, ServiceAccount có quyền RBAC hạn chế, Secret kết nối database và PVC. Sau sự cố hạ tầng, nhóm cần tạo cluster thay thế tại vùng khác. Chỉ có file Deployment không đủ: ứng dụng còn cần cluster networking, image registry, ingress DNS, database đã phục hồi, Secret hợp lệ và storage phù hợp.

## 2. Chọn rõ mục tiêu khôi phục trước khi sao lưu

Có hai con đường lớn, có thể bổ trợ nhau:

| Cách khôi phục | Nguồn dữ liệu chính | Điểm mạnh | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Khôi phục trạng thái cluster từ snapshot etcd** | Snapshot nhất quán của etcd, cấu hình control plane/PKI và runbook tương thích. | Phục hồi nhiều tài nguyên API về thời điểm chụp snapshot, hữu ích với sự cố control plane. | Không tự chứa dữ liệu PV hoặc tài nguyên cloud bên ngoài; phụ thuộc topology, phiên bản, danh tính cluster, khóa mã hóa và quy trình restore an toàn. |
| **Tạo cluster mới rồi áp trạng thái khai báo** | IaC + manifest/Helm/GitOps + nguồn Secret + backup dữ liệu ứng dụng. | Kiểm toán được, phù hợp thay thế hạ tầng, kiểm thử lại từ đầu, tránh phụ thuộc toàn bộ vào trạng thái etcd cũ. | Có thể không khôi phục trạng thái động/đối tượng phát sinh ngoài Git; cần quản lý thứ tự phụ thuộc và dữ liệu stateful. |

**RPO (Recovery Point Objective)** là lượng dữ liệu có thể chấp nhận mất tính theo thời gian, còn **RTO (Recovery Time Objective)** là thời gian mục tiêu để phục hồi dịch vụ. Ví dụ: mục tiêu RPO 15 phút và RTO 2 giờ nghĩa là phải thiết kế lịch backup và quy trình phục hồi đủ để chứng minh hai ngưỡng đó, bao gồm database/volume, không chỉ tài nguyên API.

Cần phân biệt thêm:

- **Sao lưu manifest** giữ mô tả mong muốn, không giữ data trong database hoặc nội dung filesystem của volume.
- **Snapshot etcd** giữ dữ liệu API tại thời điểm chụp, có thể bao gồm Secret nếu lưu trong etcd, nhưng **không sao lưu byte dữ liệu PV**.
- **VolumeSnapshot/backup database** giữ dữ liệu ứng dụng ở mức được công cụ hỗ trợ; cần tính đến tính nhất quán, replication, log và restore sang storage khác.
- **Backup của cloud/provider** có thể chứa hạ tầng, nhưng chưa chắc chứa phiên bản GitOps, khóa bí mật hoặc khả năng nối lại workload.

Với dịch vụ quan trọng, lựa chọn khôi phục phải gắn với **tính nhất quán giữa trạng thái API, dữ liệu ứng dụng và cấu hình bên ngoài**. Dựng lại thành công một Deployment nhưng Secret dẫn tới database đã mất không phải là khôi phục thành công dịch vụ.

## 3. Kiểm kê những gì cần giữ: manifest, nguồn và người chịu trách nhiệm

Mỗi loại tài sản phải có **source of truth**, phiên bản, nơi backup, quyền truy cập khi khẩn cấp, bước tạo lại và cách kiểm chứng.

| Nhóm tài sản | Ví dụ cần quản lý | Nguồn nên giữ | Lưu ý khi phục hồi |
| --- | --- | --- | --- |
| **Hạ tầng cluster** | Node pool, máy ảo, subnet, route, firewall, IP, load balancer, IAM, DNS, region/zone. | IaC, provider configuration, version module, tài liệu topology. | Không dựa vào IP ngẫu nhiên hoặc thao tác tay không ghi nhận. |
| **Cấu hình control plane** | Kubernetes version, endpoint API, service/pod CIDR, DNS domain, admission/audit, encryption provider, topology etcd. | Cấu hình provisioning được bảo vệ, tài liệu bản phát hành, runbook. | Một số thuộc tính khó/không thể thay đổi sau khi tạo cluster. |
| **Thành phần nền** | CNI, CoreDNS, CSI, ingress/gateway controller, metrics-server, certificate manager, secret controller, GitOps controller. | Chart/release/digest, values, operator configuration, compatibility matrix. | Nhiều workload không khởi tạo/không nhận traffic trước khi add-on sẵn sàng. |
| **API mở rộng** | CRD, conversion webhook, APIService, operators. | Helm/chart/operator manifests, CRD version và conversion config. | Phải có CRD và controller tương thích trước khi áp CR theo loại đó. |
| **Workload khai báo** | Namespace, ConfigMap, Deployment, StatefulSet, DaemonSet, Service, Ingress/Gateway, Job/CronJob. | Manifest, Kustomize overlay, Helm values, image digest/version. | Không sao chép trạng thái runtime như `Pod.status` làm nguồn khai báo. |
| **Policy và danh tính** | RBAC, ServiceAccount, NetworkPolicy, Pod security, quota, PDB, webhook. | Git có review, danh sách quyền, cấu hình IdP/IAM. | Danh tính và binding tới IAM bên ngoài phải được tạo lại trước khi workload dùng. |
| **Thông tin bí mật** | Secret ứng dụng, token registry, khóa ký, cert TLS, credential DNS/cloud. | Secret manager, encrypted Git hoặc kho dự phòng mã hóa riêng. | Cần phương án lấy/giải mã và rotate mà không làm lộ plaintext. |
| **Dữ liệu bền vững** | Database, PV/PVC, object storage, snapshot/backup, recovery logs. | Công cụ backup dữ liệu, snapshot phù hợp CSI, database PITR. | Tên PV, zone, StorageClass hoặc CSI driver có thể khác khi phục hồi. |
| **Tích hợp ngoài** | DNS public, webhook bên thứ ba, external database, message broker, OAuth redirect URL, registry. | IaC, secret manager, runbook, tài liệu owner. | Cluster mới có thể cần hostname, credential, callback và allowlist mới. |
| **Quan sát và vận hành** | Alert rules, dashboard, SLO, audit sink, backup schedule, runbook, contact/escalation. | Git/config được version hóa và kho vận hành được bảo vệ. | Sau phục hồi cần đo được dịch vụ đã khỏe, không chỉ Pod đã Running. |

**Nguyên tắc:** backup cần **cả dữ liệu lẫn khả năng đọc/áp dữ liệu**. Ví dụ, file mã hóa còn nguyên nhưng mất key/KMS policy, chart lưu trong registry đã bị xóa hoặc repo Git nằm trong cùng hạ tầng đang gặp sự cố đều làm thời gian phục hồi tăng mạnh.

## 4. Quản lý manifest như nguồn trạng thái mong muốn

### 4.1. Chọn cách khai báo và phân tách theo trách nhiệm

GitOps/IaC giúp ghi nhận phiên bản, review, tái tạo cấu hình và so sánh thay đổi. Một cấu trúc tham khảo:

~~~text
recovery-source/
├── infrastructure/
│   ├── networking/              # VPC/subnet/firewall/DNS/LB bằng IaC
│   ├── cluster/                 # Kubernetes version, node pools, IAM
│   └── dependencies/            # Registry, external data services
├── platform/
│   ├── bootstrap/               # CNI, DNS và bước mở đường cho GitOps
│   ├── operators/               # CSI, ingress, cert manager, metrics...
│   ├── crds/                    # API extension theo phiên bản
│   └── policies/                # RBAC, NetworkPolicy, admission, quota
├── apps/
│   └── orders-api/
│       ├── base/                # Workload chung, không chứa plaintext Secret
│       └── overlays/
│           ├── staging/
│           └── production/
├── clusters/
│   └── production/
│       └── kustomization.yaml   # Thành phần cần áp cho cluster production
├── versions.lock                # Bảng version/image digest/chart đã chốt
└── runbooks/
    └── cluster-rebuild.md       # Thứ tự thao tác, điều kiện và kiểm chứng
~~~

Đây là ví dụ tổ chức, không phải chuẩn duy nhất. Có thể dùng Helm chart, Terraform, Kustomize hoặc GitOps controller; quan trọng là **nơi giữ cấu hình gốc phải rõ ràng**, không tồn tại nhiều nguồn cùng thay thế một tài nguyên mà không có quy tắc ưu tiên.

Quy tắc thực tế:

- **Pin phiên bản** Kubernetes, IaC provider, module, Helm chart, operator, CRD, container image; với image quan trọng có thể pin digest để tránh tag bị thay đổi.
- **Phân tách base và overlay môi trường**: số replicas, storage class, domain, region, policy và endpoint có thể khác staging/production.
- **Có review và CI** cho schema, policy, cú pháp và dependency. Đảm bảo kho Git được backup sang failure domain khác và có cách truy cập khi IdP chính bị lỗi.
- **Giữ thay đổi thực tế đồng bộ với Git**: nếu sửa nóng bằng `kubectl patch`, phải đối chiếu và đưa phần được chấp nhận về nguồn khai báo; tránh drift kéo dài.
- **Lưu version lock và provenance**: biết chính xác đã dùng chart/operator/image nào khi cần khôi phục, kể cả khi registry/charts repository đã đổi.

### 4.2. Không lấy toàn bộ `kubectl get -o yaml` làm manifest khôi phục

Object đang chạy chứa nhiều phần do hệ thống sinh ra: `metadata.uid`, `resourceVersion`, `generation`, `managedFields`, annotations của controller, `status`, owner references và thông tin địa chỉ cấp phát. Việc chép nguyên trạng vào Git và áp sang cluster khác có thể thất bại hoặc khôi phục sai ngữ nghĩa.

Ví dụ, `Service.spec.clusterIP`, `metadata.uid`, `PersistentVolume.spec.claimRef`, `ServiceAccount` token cũ và `Pod.status` là các dữ liệu phải xem xét khi chuyển cluster; không nên coi là cấu hình cần tái sử dụng mặc định.

**Nguồn khai báo** nên mô tả phần người vận hành kiểm soát được: spec/labels/annotations chủ đích, secrets references, selectors, policies, version; để controller và API server mới tạo lại trạng thái runtime. Khi phải xuất YAML từ cluster vì không có source, cần rà từng loại tài nguyên, loại bỏ field hệ thống và kiểm tra không làm lộ dữ liệu nhạy cảm trước khi dùng làm nguồn tạm.

## 5. Bí mật: phải khôi phục được, nhưng không lưu plaintext vào Git

Kubernetes `Secret` chứa dữ liệu nhạy cảm dưới dạng `data` được **mã hóa base64 để biểu diễn trong YAML**, **không phải mã hóa bảo mật**. Người có quyền đọc Secret qua API có thể lấy giá trị gốc. Secret có thể được mã hóa khi lưu trong etcd nếu cluster cấu hình encryption at rest, nhưng điều đó **không tự bảo vệ** file YAML đã xuất ra, backup hay log.

Các mô hình quản lý có thể chọn:

| Mô hình | Nguồn cần backup | Điều kiện cần để khôi phục | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Secret manager ngoài** (Vault/cloud secret manager) | Metadata tham chiếu, IAM/policy, version hoặc tên secret; nguồn dữ liệu của secret manager và phương án DR của nó. | Credential/bootstrap identity, mạng, secret controller, secret versions còn tồn tại. | Nếu secret manager ở vùng sự cố hoặc IAM chưa được dựng, workload không lấy được secret. |
| **Secret mã hóa trong Git** (ví dụ SOPS) | Ciphertext, policy/recipient, quy trình giải mã, lịch sử thay đổi. | Khóa giải mã hoặc KMS cùng quyền truy cập có thể phục hồi độc lập. | Mất key làm backup vô dụng; lộ key và ciphertext dẫn tới lộ secret. |
| **Controller tạo Secret từ nguồn khác** (External Secrets, cert manager, operator) | CRD/config/controller version, Store, issuer và nguồn bí mật ban đầu. | Controller + CRD được bootstrap đúng thứ tự; nguồn bên ngoài sẵn sàng. | Tạo lại custom resource trước khi controller và identity có thể dẫn tới Pending lâu. |
| **Backup trực tiếp đối tượng Secret** | Bản backup đã mã hóa, kiểm soát truy cập, checksum và khóa. | Công cụ restore tương thích; xử lý token/key/cert sau restore. | Có dữ liệu nhạy cảm trong snapshot; có thể chứa credential hết hạn hoặc cần rotate. |

Không có một mô hình phù hợp cho mọi workload. Điều quan trọng là **chọn rõ source of truth cho từng secret**, tránh để nhiều controller hoặc thao tác tay cùng ghi đè giá trị.

### 5.1. Ví dụ tham chiếu Secret trong Deployment

Giả sử `orders-db-credentials` được cung cấp bằng cơ chế bí mật đã chọn và tồn tại trong cùng namespace trước khi Deployment bắt đầu nhận traffic:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
          readinessProbe:
            httpGet:
              path: /ready
              port: http
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

**Digest ở ví dụ là placeholder**; phải thay bằng SHA-256 hợp lệ. Manifest không chứa mật khẩu. Chỉ tham chiếu Secret cũng chưa đủ cho khả năng khôi phục: quy trình phải chỉ ra **Secret được lấy từ đâu, ai có quyền lấy, làm sao xác minh đã lấy đúng version và khi nào cần rotate**. Secret được cấp lại có thể khiến ứng dụng cần restart hoặc rollout để cập nhật nếu nó dùng environment variable.

### 5.2. Khóa giải mã, chứng chỉ và quyền bootstrap

Chuẩn bị trước khi xảy ra sự cố:

1. **KMS/khóa giải mã:** nếu dùng SOPS hay encryption at rest, lưu key theo chính sách, tách quyền truy cập và kiểm thử mở khóa trên môi trường DR. Quyền KMS có thể phụ thuộc IAM của cluster cũ; cần phương án cấp danh tính khẩn cấp.
2. **CA và chứng chỉ:** xác định loại nào cần khôi phục cùng danh tính cũ (để client vẫn tin cậy) và loại nào phải phát hành lại; lưu certificate chain, metadata, runbook rotation. Bảo vệ private key bằng kho riêng, không đưa vào repo công khai.
3. **Bootstrap credential:** cách cài secret controller/GitOps controller khi chưa có controller nào để lấy secret cho chính nó. Phải tránh vòng phụ thuộc.
4. **Registry pull credential:** bảo đảm image/chart vẫn tải được từ vùng khôi phục; có bản sao registry hoặc phương án chuyển nguồn nếu registry gốc không truy cập được.
5. **Đồng bộ rotation:** việc sao lưu ciphertext hoặc snapshot sau mỗi lần đổi secret phải đồng bộ với vòng đời secret manager, ứng dụng và database.

**Mã hóa dữ liệu Secret trong etcd:** nếu dùng `EncryptionConfiguration` tại API server hoặc KMS provider, phải bảo vệ **cấu hình, key material và đường tới KMS** theo quy trình tương thích. Nếu chỉ còn snapshot etcd chứa ciphertext mà mất khả năng giải mã, một số tài nguyên có thể không thể đọc/khôi phục như mong muốn. Việc rotate/reencrypt cần thực hiện theo hướng dẫn của phiên bản đang vận hành.

**Không đưa** kubeconfig thô, ServiceAccount token, private key, `Secret.data`, giá trị `stringData` hoặc file `etcd.db` chưa mã hóa vào Git, CI log, ticket hoặc tài liệu học tập. Kể cả backup ở kho riêng cũng phải có hạn dùng, access audit và quy trình hủy/thu hồi.

## 6. Những cấu hình cần nhớ để cluster mới tương thích

### 6.1. Nhận diện và cấu hình hạ tầng

Những thông số thường cần chốt trong runbook:

- **Kubernetes distribution và version**, cách cài/upgrade, control plane topology và các ràng buộc version skew.
- **Service CIDR, Pod CIDR, cluster DNS domain**, DNS resolver, địa chỉ API endpoint/VIP, certificate SAN và network overlay/routing.
- **CNI, kube-proxy hoặc cơ chế thay thế**, network policy, IPAM, egress NAT, proxy và đường tới registry/secret manager.
- **CSI driver, StorageClass, snapshot class, topology zone**, volume encryption, access mode và reclaim policy.
- **Ingress/Gateway, load balancer, TLS issuer, ExternalDNS**, hostname, DNS TTL, cloud public IP và cách chuyển traffic.
- **OIDC/IdP, cloud IAM, workload identity, ServiceAccount và RBAC**, admission/audit policy, Pod Security Admission, NetworkPolicy và quota.
- **Cluster Autoscaler/HPA/metrics**, node pool sizing, taints/tolerations, topology spread và vùng dự phòng.
- **Monitoring, logs, audit sinks, tracing, backup agent**, địa chỉ lưu trữ và đường truy cập hỗ trợ trực ca.

Một số giá trị có thể được nhà cung cấp đặt và không đổi được sau khi tạo cluster. Cần biết đâu là **giá trị bắt buộc tái tạo**, đâu có thể đổi nếu đồng bộ client/integration, và đâu do provider quản lý.

### 6.2. PKI và danh tính cluster

Nếu chọn dựng **cluster mới** thay vì restore cùng control plane identity, có thể cần **CA, issuer, ServiceAccount token issuer/key, kubeconfig và endpoint mới**. Client, webhook, agent và hệ thống tích hợp phải được tin cậy lại theo quy trình. Không sao chép token ServiceAccount hoặc client certificate cũ với giả định nó sẽ được cluster mới chấp nhận.

Nếu chọn **restore snapshot etcd** trong một quy trình đã được kiểm chứng, tính tương thích giữa snapshot, encryption keys, CA/cert, kube-apiserver flags, topology và version là điều kiện tiên quyết. Không thể chỉ có file snapshot mà bỏ qua PKI/cấu hình control plane rồi mặc định mọi kết nối sẽ hoạt động.

### 6.3. Cấu hình ngoài Kubernetes

Một cluster mới có thể chạy Pod đủ số replicas nhưng vẫn chưa có traffic vì:

- DNS public còn trỏ load balancer cũ hoặc IP nguồn chưa nằm trong allowlist đối tác.
- OAuth callback URL, webhook callback hoặc OIDC trust vẫn dùng hostname/issuer cũ.
- Cloud IAM role, trust policy hoặc workload identity binding chưa liên kết với danh tính cluster mới.
- Database/private network endpoint không reachable, Secret hợp lệ nhưng hết hạn hoặc user không đủ quyền.
- Hạn mức cloud (quota, IP, volume attachment, LB) và placement zone không đáp ứng.

**Cấu hình ngoài cluster** cần có người sở hữu, IaC/version và bước kiểm chứng như manifest bên trong cluster.

## 7. Stateful workload: manifest không phải dữ liệu

Deployment/StatefulSet/PVC mô tả cách ứng dụng chạy, nhưng **dữ liệu thật** nằm ở PV, database, object store, message broker hoặc dịch vụ cloud. Các tài sản này cần kế hoạch backup riêng.

| Dữ liệu | Cần giữ thêm ngoài manifest | Bẫy khi dựng lại |
| --- | --- | --- |
| **Database** | Snapshot, WAL/binlog/PITR, schema migration, credential và consistency point. | Database được tạo mới rỗng hoặc ứng dụng kết nối nhầm database cũ. |
| **PV/PVC** | Backup volume hoặc VolumeSnapshot, driver, StorageClass, zone, mã hóa và chính sách restore. | `PVC Bound` không chứng minh dữ liệu cũ đã được gắn; PV cũ có thể không attach được sang cluster mới. |
| **Object storage** | Bucket policy, versioning, lifecycle, replication/backup và key access. | Bucket tồn tại nhưng object thiếu hoặc IAM khác khiến request thất bại. |
| **Queue/stream** | Topic/queue definition, offset/checkpoint, retention, replication, producer/consumer contract. | Message mất/đọc lặp; cần thiết kế idempotency và xác nhận điểm phục hồi. |
| **Certificate/PKI được cấp tự động** | Issuer, CA trust, policy và nguồn xác thực DNS/HTTP. | Issuer được dựng nhưng không cấp chứng chỉ vì thiếu quyền DNS hoặc quota. |

`VolumeSnapshot` là API tùy vào **CSI driver và snapshot controller/CRD** được cài, và tính portable sang cluster/zone khác phụ thuộc provider. Nó không mặc nhiên là bản backup độc lập có thể chuyển vùng. Với cơ sở dữ liệu, nên dùng cơ chế backup có **consistency** phù hợp và kiểm thử restore, tránh suy luận rằng chụp snapshot filesystem nóng luôn tạo dữ liệu ứng dụng hợp lệ.

Khi khôi phục, phải xác định **thứ tự phục hồi dữ liệu và workload**: có lúc nên giữ replicas ở 0 cho đến khi database/volume sẵn sàng; với operator-managed database, cần làm theo quy trình restore của operator thay vì tự áp StatefulSet cũ.

## 8. Chuỗi phụ thuộc để tạo lại cluster

Không thể `kubectl apply -f` mọi manifest theo thứ tự ngẫu nhiên. Nhiều tài nguyên cần API extension, controller hoặc Secret trước khi reconciliation hoàn tất.

~~~mermaid
flowchart TD
    A["IaC: mạng, IAM, storage, registry access"] --> B["Tạo cluster/control plane và node"]
    B --> C["CNI, DNS, CSI, network nền"]
    C --> D["CRD và platform controllers"]
    D --> E["Secret source / KMS / workload identity"]
    E --> F["Namespaces, RBAC, policies, config"]
    F --> G["Khôi phục dữ liệu database / PV"]
    G --> H["Workload: Deployments, StatefulSets, Services"]
    H --> I["Ingress/Gateway, TLS, DNS và chuyển traffic"]
    I --> J["Quan sát SLO, xác minh và bàn giao"]
~~~

Đây là **đồ thị phụ thuộc minh họa**, không phải thứ tự cứng cho mọi cluster. Ví dụ: Secret để khởi động một controller có thể phải cấp **trước** controller đó; operator database có thể cần chạy trước khi restore dữ liệu. Điều quyết định là **xác định các phụ thuộc cụ thể và không tạo vòng bootstrap**.

Một runbook thực dụng nên chia thành các pha có điều kiện chuyển:

| Pha | Công việc | Điều kiện để tiếp tục |
| --- | --- | --- |
| **0. Xác nhận phạm vi DR** | Chọn snapshot restore hoặc cluster rebuild; chốt RPO/RTO, nguồn Git, backup và quyền. | Truy cập được tài liệu, dữ liệu backup và phương tiện giải mã. |
| **1. Tạo hạ tầng nền** | Tạo networking/IAM/cluster/node pool, API endpoint. | API reachable bằng danh tính được cấp, node có đường mạng. |
| **2. Bootstrap platform** | CNI/DNS/CSI, ingress/controller, CRD/operator theo dependency. | Controller Ready, API resources phục vụ và webhook/CSI hoạt động. |
| **3. Khôi phục danh tính/config** | Namespace, RBAC, Secret source, issuer, ConfigMap, policy. | Secret được lấy đúng version, permission hợp lệ, workload identity dùng được. |
| **4. Khôi phục dữ liệu** | Database, volume và external dependencies theo checkpoint. | Dữ liệu nhất quán, ứng dụng thử kết nối được từ mạng mới. |
| **5. Khôi phục ứng dụng** | Apply GitOps/Helm/Kustomize, chờ probes/rollout. | Pod Ready, Deployment available, Job/CronJob xử lý đúng, không lỗi reconciliation. |
| **6. Chuyển traffic** | DNS/LB/route, TLS, ingress, allowlist. | Canary và health check qua đường người dùng thực đạt SLO; có cách chuyển ngược nếu cần. |
| **7. Xác minh và bảo quản** | So cấu hình/số lượng, backup mới, monitor/audit và cập nhật runbook. | Có bằng chứng RPO/RTO, owner ký nhận khả dụng và sao lưu chạy lại. |

## 9. Mẫu Kustomize nhỏ để khôi phục khai báo

Giả sử đã tạo namespace `orders`, cài CNI/DNS và có controller/nguồn tạo `orders-db-credentials`. Thư mục khai báo có thể gồm:

~~~text
apps/orders-api/base/
├── kustomization.yaml
├── configmap.yaml
├── deployment.yaml
└── service.yaml
~~~

Ví dụ `kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: orders
resources:
  - configmap.yaml
  - deployment.yaml
  - service.yaml
~~~

Ví dụ `configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
data:
  LOG_LEVEL: "info"
  DB_HOST: "orders-db.internal.example"
~~~

Ví dụ bổ sung vào Deployment để đọc ConfigMap theo cách khai báo:

~~~yaml
envFrom:
  - configMapRef:
      name: orders-config
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: password
~~~

Các đoạn `envFrom`/`env` ở trên là **mảnh cấu hình container**, cần đặt dưới `spec.template.spec.containers[]` của Deployment; không phải manifest Kubernetes độc lập. Ví dụ giả định ConfigMap chỉ giữ thông tin **không bí mật**, còn mật khẩu lấy qua Secret đã được quản lý riêng.

Trên máy có source:

~~~bash
# Render manifest, không thay đổi cluster
kubectl kustomize apps/orders-api/base

# Khi namespace/CRD/controller/Secret đã sẵn và có quyền, kiểm tra phía server
kubectl apply --dry-run=server -k apps/orders-api/base

# Chỉ thực thi tại môi trường khôi phục được phép
kubectl apply -k apps/orders-api/base
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get deployment,service,pods -o wide
~~~

Lệnh `apply` thực làm thay đổi cluster; cần kiểm tra context trước. `dry-run=server` chỉ kiểm tra phần lớn request API/admission liên quan, không chứng minh image, DB, Secret hay PVC hoạt động. Nếu dùng GitOps controller, thường để controller đồng bộ từ revision đã chốt và quan sát status, tránh hai tác nhân cùng quản lý một tài nguyên.

## 10. Thu thập inventory khi cluster còn hoạt động

Các lệnh **đọc metadata** sau giúp phát hiện những phụ thuộc chưa có trong Git. Chạy trên cluster có quyền phù hợp, tránh chuyển kết quả chứa thông tin nội bộ lên nơi công khai.

~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get namespaces
kubectl get crds
kubectl get apiservices
kubectl get storageclasses
kubectl get persistentvolumes
kubectl get persistentvolumeclaims -A
kubectl get clusterroles,clusterrolebindings
kubectl get roles,rolebindings -A
kubectl get networkpolicies -A
kubectl get ingressclasses
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get deployments,statefulsets,daemonsets,services,ingresses -A
kubectl get secrets -A -o custom-columns=NAMESPACE:.metadata.namespace,NAME:.metadata.name,TYPE:.type
~~~

Tùy cluster, có thể kiểm tra thêm các API do add-on đăng ký, chẳng hạn Gateway API hoặc VolumeSnapshot API, và công cụ Helm nếu được sử dụng:

~~~bash
# Chỉ dùng nếu Helm đã được cài và là nguồn deploy thật
helm list -A

# Nếu cluster có API snapshot
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get volumesnapshots.snapshot.storage.k8s.io -A
~~~

Danh sách trên chỉ hỗ trợ **kiểm kê**; nó không phải backup đầy đủ và không thay tài liệu nguồn. Lệnh `kubectl get secrets -A` với custom columns được chọn chỉ hiện namespace/tên/loại, **không in dữ liệu Secret**, nhưng ngay cả tên resource cũng có thể nhạy cảm. Không dùng `kubectl get secrets -A -o yaml` để tạo tài liệu Git vì trường `data` có thể lộ credential dạng base64.

Nếu thấy object có trong cluster nhưng không có trong Git/IaC, phân loại:

- **Được controller tạo tự động:** có thể cần lưu cấu hình của controller và tài nguyên gốc, không cần giữ object tạm.
- **Được người vận hành tạo thủ công:** phải xác minh ý định, owner và đưa cấu hình thích hợp về nguồn khai báo.
- **Có state/số định danh ràng buộc:** cần runbook phục hồi riêng, ví dụ PV binding, identity hay DNS/LB.
- **Đã lỗi thời:** không sao lưu mù quáng; chỉ xóa/sửa theo quy trình review ở bước khác.

## 11. Backup và bảo vệ khả năng khôi phục

### 11.1. Tạo bản sao ở failure domain khác

Kho Git chính, container registry, secret manager và backup object store có thể cùng một tài khoản cloud/region. Nếu các hệ thống này mất đồng thời, runbook chỉ tồn tại trên giấy. Thiết kế DR cần chỉ rõ:

- **Bản sao ngoài vùng/tài khoản** cho cấu hình gốc và backup dữ liệu, theo chính sách cho phép.
- **Mã hóa khi lưu và truyền**, access control, versioning/immutability nếu phù hợp và audit thao tác xóa/đọc.
- **Quyền truy cập khẩn cấp** để lấy snapshot/manifest/khóa mà không phụ thuộc hoàn toàn vào IdP hay API cluster bị hỏng.
- **Kiểm tra integrity** (checksum/signature, object version, kiểm thử giải mã), lịch backup và cảnh báo backup thất bại.
- **Thời hạn lưu và thử restore** gắn với RPO/RTO, nghĩa vụ pháp lý và nhu cầu ứng dụng.

**Tránh phụ thuộc vòng:** nếu Secret manager chạy **trong chính cluster mất**, nhưng GitOps controller cần Secret từ đó để khởi động, phải có phương án bootstrap ngoài cluster hoặc backup/restore riêng cho secret manager.

### 11.2. Mẫu hồ sơ sao lưu từng tài sản

Một hồ sơ có thể được quản lý cùng runbook (chỉ ghi metadata và vị trí, **không điền khóa bí mật**):

| Trường | Ví dụ |
| --- | --- |
| Tài sản | `orders-api` |
| Nguồn khai báo | Repo `platform-config`, commit được gắn nhãn release |
| Secret nguồn | Secret manager, path định danh được quản trị |
| Dữ liệu cần restore | Backup database với checkpoint/transaction log |
| Hạ tầng phụ thuộc | Namespace, CNI, ingress, CSI, IAM, network tới DB |
| Người chịu trách nhiệm | Nhóm platform và nhóm ứng dụng |
| RPO/RTO mục tiêu | Giá trị đã được phê duyệt cho ứng dụng |
| Kiểm chứng | API readiness, smoke test, record count/data consistency, SLO |
| Lần diễn tập gần nhất | Ngày, kết quả, tồn tại chưa khắc phục |

Thông tin như path, account ID hoặc hostname nội bộ trong hồ sơ cũng có thể nhạy cảm; đặt quyền đọc phù hợp.

## 12. Diễn tập tạo lại cluster trong môi trường cô lập

Một bản backup chỉ đáng tin khi có thể **khôi phục và dùng được**. Diễn tập định kỳ trên cluster mới hoặc môi trường cô lập giúp tìm các phụ thuộc ẩn mà file Git không cho thấy.

### 12.1. Kịch bản diễn tập

**Giả định:** mất cluster production ở vùng A. Nhóm được cung cấp backup dữ liệu tại vùng B, commit Git đã chốt, kho bí mật và quyền dựng hạ tầng dự phòng. Không được truy cập control plane cũ.

Thực hiện:

1. **Khóa phạm vi/điểm khôi phục:** chốt RPO/RTO và phiên bản source, image, backup ứng dụng; ghi thời điểm bắt đầu.
2. **Tạo hạ tầng cô lập:** dựng mạng, IAM, cluster version và node pool theo IaC; xác nhận API server và CNI hoạt động.
3. **Khởi tạo platform controllers:** CRD, CSI, ingress, secret manager integration, GitOps. Giải quyết thứ tự bootstrap và webhook readiness.
4. **Lấy lại Secret an toàn:** xác minh quyền KMS, identity và secret version; không in plaintext vào log.
5. **Restore dữ liệu:** dùng công cụ phù hợp database/PV; xác minh consistency và schema/version, chuẩn bị điểm chuyển đổi traffic.
6. **Đồng bộ workload:** áp revision GitOps/Helm/Kustomize đã chốt; kiểm tra scheduler, HPA, RBAC, NetworkPolicy, readiness và Service endpoints.
7. **Chạy smoke test và test ứng dụng:** truy cập qua đường nội bộ/canary; kiểm tra API, luồng ghi dữ liệu thử, job, event và dependency ngoài.
8. **Thử chuyển traffic có kiểm soát:** xác minh DNS/LB/TLS và cách quay về, tránh để khách thật trỏ môi trường diễn tập.
9. **Đo kết quả:** thời gian đến từng mốc, dữ liệu còn thiếu, lỗi secret/PKI, cấu hình không khai báo và độ lệch so với RPO/RTO.

### 12.2. Điều kiện nghiệm thu

| Thành phần | Bằng chứng đạt |
| --- | --- |
| **API/control plane** | API reachable bằng danh tính mới hoặc đã phục hồi, `/readyz` khỏe, node `Ready`. |
| **Platform** | CNI/CSI/DNS/controllers hoạt động; CRD và webhook không làm lỗi thao tác API cần thiết. |
| **RBAC/identity** | Tài khoản ít quyền chỉ được làm đúng việc; workload identity, registry auth và secret controller truy cập thành công. |
| **Dữ liệu** | Checksum/consistency hoặc xác minh nghiệp vụ đạt; checkpoint tương ứng RPO chấp nhận. |
| **Workload** | Deployment/StatefulSet đạt trạng thái mong muốn, readiness và các request thực tế khỏe. |
| **Lưu lượng** | Ingress/TLS/DNS/LB hoạt động qua đường khách dự kiến; giám sát lỗi, latency, timeout. |
| **Backup sau phục hồi** | Lịch backup, giám sát, audit và thử restore có thể chạy tiếp trên cluster mới. |
| **Thời gian** | Mốc khôi phục dịch vụ nằm trong RTO đã đặt hoặc có phân tích nguyên nhân chưa đạt. |

**Bài thực hành ngắn:** cho một repository chỉ có Deployment, Service và ConfigMap của `orders-api` cùng snapshot database đã mã hóa. Yêu cầu người học liệt kê tối thiểu: thông tin thiếu về CNI/CSI, nguồn Secret và khóa giải mã, registry, IAM, hostname DNS, storage, chính sách RBAC, phiên bản CRD/operator; sau đó vẽ thứ tự khôi phục, điểm kiểm chứng và nguồn dữ liệu làm bằng chứng.

Một câu trả lời tốt phải phân biệt **khoảng trống nguồn khai báo**, **khóa và credential để đọc nguồn**, và **dữ liệu stateful cần khôi phục**; chỉ chạy lại lệnh `kubectl apply` không đủ.

## 13. Những lỗi phổ biến và cách phòng tránh

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ lưu YAML lấy từ `kubectl get -o yaml` | Chứa field runtime, có thể chứa Secret; khó áp sang cluster mới. | Dùng Git/IaC khai báo và phân loại dữ liệu sinh động. |
| Có ciphertext nhưng mất key/KMS access | Không thể giải mã Secret hoặc backup. | Thử khôi phục key theo đường DR độc lập và quản lý quyền khẩn cấp. |
| Chỉ snapshot etcd, không backup PV/database | Cluster API quay lại nhưng dữ liệu ứng dụng mất. | Tạo backup application-consistent riêng, kiểm thử cross-cluster/region. |
| Không pin image/chart/operator version | Rebuild lấy bản khác, hành vi đổi hoặc image không còn. | Lock phiên bản, digest và bản sao artifact cần thiết. |
| Phụ thuộc dịch vụ bí mật chạy trong cluster đã mất | Không thể bootstrap controller cần chính Secret. | Lập đường bootstrap riêng và backup secret manager độc lập. |
| Thứ tự CRD/operator sai | CR không được nhận diện hoặc webhook chặn admission. | Phân pha, kiểm tra CRD/ready endpoints trước khi apply CR. |
| Coi PVC đã Bound là dữ liệu đã về | Tạo volume trống, gây lỗi nghiệp vụ/mất dữ liệu. | Xác minh data restore và consistency trước khi mở traffic. |
| Bỏ quên DNS, IAM và allowlist bên ngoài | Pod Ready nhưng người dùng hoặc partner không kết nối được. | Quản lý cấu hình ngoài bằng IaC và kiểm thử end-to-end. |
| Chưa diễn tập khôi phục | RTO thực tế vượt xa mục tiêu, phát hiện thiếu quyền muộn. | Định kỳ tạo cluster cô lập và ghi nhận thời gian/bằng chứng. |

## 14. Checklist dành cho nhóm vận hành

Trước khi chốt kế hoạch sao lưu và phục hồi, xác nhận:

- [ ] Mọi thành phần cluster quan trọng đều có owner và nguồn cấu hình được version hóa.
- [ ] Có bản sao Git/IaC, chart/image và tài liệu triển khai nằm ngoài failure domain cần bảo vệ.
- [ ] Biết phải phục hồi bằng snapshot etcd hay dựng cluster mới; có runbook riêng cho từng cách.
- [ ] Có version lock và compatibility matrix cho Kubernetes, CNI, CSI, ingress, CRD/operator.
- [ ] Nguồn Secret được định danh; có thể lấy/giải mã/rotate bằng quyền DR mà không lộ plaintext.
- [ ] PKI/CA, KMS, workload identity, registry credential và bootstrap dependencies đã được tính.
- [ ] Database/PV/object storage có backup riêng với RPO, consistency và kiểm thử restore.
- [ ] Mạng, DNS, IAM, LB, storage và external dependencies có IaC hoặc quy trình tạo lại rõ ràng.
- [ ] Thứ tự khôi phục CRD, controller, Secret, dữ liệu và workload có kiểm chứng theo từng pha.
- [ ] Có smoke test, SLO, alert và mốc đo RTO/RPO khi diễn tập.
- [ ] Đã diễn tập trong môi trường cô lập và cập nhật runbook theo các lỗi phát hiện.

**Ghi nhớ:** **khả năng tạo lại cụm** phụ thuộc cả ba yếu tố: **mô tả được trạng thái mong muốn**, **truy cập an toàn được nguồn bí mật/khóa**, và **phục hồi được dữ liệu cùng những phụ thuộc bên ngoài Kubernetes**. Một runbook có thể kiểm chứng từ hạ tầng → platform → Secret/dữ liệu → workload → traffic là cơ sở để Kubernetes tiếp tục điều phối an toàn sau sự cố.
