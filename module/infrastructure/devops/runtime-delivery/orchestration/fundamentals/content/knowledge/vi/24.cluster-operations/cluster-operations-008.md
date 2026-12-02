# Quản lý chứng chỉ, thông tin xác thực và cấu hình vận hành cụm

Kubernetes dùng TLS certificate, token, kubeconfig và nhiều cấu hình thành phần để bảo vệ API, xác thực người dùng, cho phép node tham gia cluster và giúp các workload giao tiếp an toàn. Khi chứng chỉ hết hạn, credential bị lộ hoặc cấu hình thay đổi không đồng bộ, cluster có thể mất khả năng đăng nhập, node không kết nối được API server, controller ngừng hoạt động hoặc ứng dụng không xác minh được endpoint.

Quản lý vận hành cụm vì vậy cần kiểm soát vòng đời của ba nhóm tài sản: **chứng chỉ và trust**, **thông tin xác thực và danh tính**, **cấu hình của control plane, node và workload**. Mỗi thay đổi phải có owner, phạm vi ảnh hưởng, thời điểm hiệu lực, cách xác minh và phương án khôi phục. Không nên đợi đến khi certificate hết hạn hoặc token bị lộ mới bắt đầu tìm cách xoay vòng.

## Bản đồ danh tính và chứng chỉ trong cluster

Một cluster thường có nhiều kết nối TLS và nhiều loại danh tính khác nhau:

| Thành phần/luồng | Danh tính được xác minh | Cơ chế thường gặp |
|---|---|---|
| `kubectl` đến API server | Client xác thực server; API server xác thực user/client. | CA bundle của cluster, client certificate, bearer token hoặc exec credential plugin. |
| Kubelet đến API server | Node xác thực với control plane. | Kubelet client certificate hoặc credential bootstrap/rotation. |
| API server đến kubelet | API server xác thực endpoint kubelet. | Kubelet serving certificate và trust configuration phù hợp. |
| API server đến etcd | Client/server xác thực lẫn nhau theo cấu hình etcd. | Etcd client certificate, peer certificate và CA. |
| Control plane components | Các thành phần xác thực API server hoặc nhau theo cấu hình. | Client certificate, service account identity hoặc credential riêng. |
| Pod đến Kubernetes API | Workload xác thực bằng danh tính ServiceAccount. | Projected service account token, RBAC và TLS server trust. |
| Pod đến service nội bộ/ngoài cluster | Client và server xác minh endpoint theo yêu cầu ứng dụng. | TLS certificate, workload identity, Secret hoặc mTLS/service mesh. |

Không phải mọi cluster đều dùng cùng mô hình. Cluster do cloud provider quản lý có thể giữ private key của control plane và vận hành CA bên ngoài quyền truy cập của người dùng. Cluster tự quản lý bằng kubeadm thường có bộ PKI trên control-plane node. Cần xác định mô hình triển khai trước khi chạy lệnh quản trị certificate.

```mermaid
flowchart TD
    A[Quản trị viên / kubectl] -->|TLS + user credential| B[API server]
    C[Kubelet trên node] -->|Client certificate/token| B
    B -->|TLS client identity| D[etcd]
    B -->|TLS client identity| E[Kubelet endpoint]
    F[Pod] -->|ServiceAccount token| B
    F -->|TLS / workload identity| G[Service hoặc API khác]
    H[CA và trust bundle] --> A
    H --> B
    H --> C
    H --> D
    H --> E
```

Một chứng chỉ gồm public key, subject/identity, issuer, thời hạn, mục đích sử dụng và chữ ký của CA. Client phải tin CA hoặc trust chain phù hợp và xác minh tên server khớp Subject Alternative Name (SAN). Một certificate còn hạn nhưng SAN sai, CA không được tin hoặc EKU không đúng vẫn có thể làm TLS handshake thất bại.

## Phân biệt CA, certificate, private key và kubeconfig

- **Certificate Authority (CA):** tổ chức hoặc hệ thống phát hành và ký certificate. Root/intermediate CA tạo trust chain.
- **Server certificate:** xác nhận danh tính server với client, thường có SAN chứa DNS name/IP được sử dụng.
- **Client certificate:** xác thực client với server; trong Kubernetes, thông tin subject của certificate có thể ánh xạ thành username và group.
- **Private key:** bí mật dùng để tạo chữ ký hoặc chứng minh quyền sở hữu public key. Không được chia sẻ như certificate public.
- **CA bundle:** tập certificate CA mà client dùng để xác minh peer.
- **Kubeconfig:** cấu hình cluster endpoint, user credential, context và namespace mặc định cho công cụ Kubernetes.

Kubeconfig không phải lúc nào cũng chứa certificate/key. Phần `users` có thể chứa client certificate/key nhúng, bearer token, đường dẫn file credential hoặc `exec` plugin lấy credential động. Một kubeconfig có thể cấp quyền rất rộng, vì vậy cần xem nó như tài sản nhạy cảm.

Ví dụ cấu trúc kubeconfig đã lược bỏ credential:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: production
    cluster:
      server: https://api.production.example.net:6443
      certificate-authority: /secure/cluster/ca.crt
contexts:
  - name: production-readonly
    context:
      cluster: production
      user: analyst
      namespace: monitoring
current-context: production-readonly
users:
  - name: analyst
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        interactiveMode: Never
        command: company-login
        args: ["get-token", "--cluster", "production"]
```

Ví dụ dùng `exec` plugin minh họa cơ chế cấp credential động; tên lệnh, API version và tham số phải theo identity provider của tổ chức. Không lưu token thật hoặc private key vào tài liệu, repository hay ticket.

## Quản lý kubeconfig và quyền truy cập quản trị

Kubeconfig xác định cluster, user và context mà `kubectl` sử dụng. Context kết hợp cluster, user và namespace; chọn nhầm context có thể khiến thao tác thay đổi chạy lên production thay vì development.

Các lệnh kiểm tra cơ bản:

```bash
# Liệt kê context
kubectl config get-contexts

# Xem context hiện tại
kubectl config current-context

# Chuyển context sau khi xác nhận đúng môi trường
kubectl config use-context production-readonly

# Xem namespace mặc định của context
kubectl config view --minify
```

Không dùng `kubectl config view --raw` trong terminal được chia sẻ hoặc khi ghi log, vì tùy cấu hình lệnh có thể hiển thị token, certificate và private key. Khi cần kiểm tra, chỉ trích xuất trường không nhạy cảm và che credential trước khi gửi.

### Nguyên tắc cấp quyền

- Cấp danh tính riêng cho từng người, workload và automation; không dùng chung một kubeconfig admin.
- Dùng RBAC Role/RoleBinding cho quyền trong namespace; chỉ dùng ClusterRole/ClusterRoleBinding khi cần phạm vi cluster.
- Ưu tiên quyền tối thiểu theo resource và verb; tránh `cluster-admin` cho công việc thường ngày.
- Dùng credential ngắn hạn hoặc exec/workload identity thay cho token dài hạn nếu nền tảng hỗ trợ.
- Gắn quyền với nhóm/role từ identity provider và thu hồi qua quy trình tập trung khi người dùng rời nhóm.
- Ghi audit log cho thao tác thay đổi tài nguyên quan trọng.
- Tách danh tính người dùng, CI/CD, operator và node để giới hạn phạm vi khi một credential bị lộ.

Kiểm tra quyền hiệu lực của danh tính hiện tại:

```bash
kubectl auth can-i get pods -n production
kubectl auth can-i patch deployments -n production
kubectl auth can-i '*' '*' --all-namespaces
```

Lệnh cuối kiểm tra quyền rất rộng; chỉ dùng để audit quyền của danh tính đã xác định. `can-i` kiểm tra authorization theo RBAC và authorizer được cấu hình; nó không chứng minh thao tác sẽ thành công nếu admission policy, quota hoặc validation từ chối request.

## Certificate của control plane

Trong cluster tự quản lý, control plane có thể sử dụng certificate cho API server, etcd và các thành phần liên quan. Với kubeadm, các file thường nằm dưới `/etc/kubernetes/pki`, còn kubeconfig của control-plane components thường nằm trong `/etc/kubernetes`.

Một số nhóm certificate thường gặp trong mô hình kubeadm:

| Nhóm | Mục đích |
|---|---|
| Kubernetes CA | Ký và xác minh một số certificate client/server trong cluster. |
| API server serving certificate | Cho client xác minh API server; SAN phải khớp endpoint sử dụng. |
| API server client certificate | Cho API server xác thực khi kết nối một số dịch vụ như kubelet/etcd tùy cấu hình. |
| Front-proxy CA/client certificate | Phục vụ request-header authentication/proxy theo cấu hình API server. |
| Etcd CA/server/peer/client certificate | Bảo vệ kết nối client-server và peer giữa các etcd member. |
| Controller-manager/scheduler client certificate | Cho các control-plane component xác thực với API server trong mô hình certificate-based. |
| Service account signing key | Ký và xác minh service account token theo cấu hình control plane; không phải TLS CA thông thường. |

Danh sách cụ thể phụ thuộc topology và phiên bản Kubernetes. Không được xóa hoặc thay CA/private key chỉ vì một certificate leaf sắp hết hạn; thay CA là hoạt động phức tạp hơn vì mọi client và server liên quan phải tin trust chain mới trong giai đoạn chuyển tiếp.

### Kiểm tra thời hạn certificate

Với cluster kubeadm, có thể dùng:

```bash
sudo kubeadm certs check-expiration
```

Lệnh này hiển thị thời hạn của các certificate do kubeadm quản lý trong cấu hình node hiện tại. Nó không phải công cụ kiểm kê mọi certificate trong cluster, không bao gồm mọi certificate do external CA, cloud provider, cert-manager hoặc ứng dụng tự quản lý. Cần kiểm tra thêm certificate của ingress, webhook, service mesh, kubelet serving và các endpoint ngoài.

Có thể kiểm tra một certificate PEM cụ thể:

```bash
openssl x509 -in /path/to/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Đường dẫn chỉ là ví dụ. Không in hoặc gửi private key. Kiểm tra `notBefore`, `notAfter`, issuer, SAN và mục đích sử dụng; đối chiếu thời gian hệ thống vì clock skew có thể làm certificate bị xem là chưa hiệu lực hoặc hết hạn.

### Gia hạn certificate kubeadm

Trong cluster kubeadm dùng CA local, `kubeadm certs renew` có thể gia hạn certificate do kubeadm quản lý bằng thông tin subject/SAN của certificate hiện tại và CA tương ứng. Cần đọc hướng dẫn theo phiên bản kubeadm đang chạy, xác nhận CA/private key cần thiết có sẵn và kiểm tra cấu hình trước khi thực hiện.

Ví dụ lệnh gia hạn toàn bộ certificate do kubeadm quản lý trên một control-plane node:

```bash
sudo kubeadm certs renew all
```

Đây là thao tác thay đổi trên control-plane node, không phải lệnh kiểm tra. Trước khi chạy, cần có maintenance plan, backup cấu hình và PKI, xác định thứ tự với các control-plane node còn lại và hiểu cách restart static Pod của phiên bản triển khai. Sau khi renew, các control-plane component sử dụng certificate cũ trong memory có thể cần được restart có kiểm soát để nạp file mới.

Lệnh renew không tự phân phối certificate mới đến mọi node hoặc mọi kubeconfig người dùng. Trong cluster HA, quy trình phải áp dụng đúng trên từng control-plane node theo tài liệu kubeadm và topology thực tế. Với external CA hoặc managed control plane, dùng quy trình của CA/provider; không áp dụng máy móc lệnh kubeadm.

## Kubelet certificate rotation

Kubelet cần xác thực với API server để đăng ký node, gửi status, nhận Pod spec và thực hiện hoạt động quản lý node. Kubelet có thể dùng bootstrap credential để xin client certificate, sau đó tự xoay vòng certificate theo cấu hình.

Các điểm cần kiểm tra:

- Kubelet bootstrap kubeconfig và client certificate có đúng cluster/CA không.
- Kubelet client certificate rotation có được bật và CSR flow có hoạt động không.
- API server có nhận CSR và signer phù hợp không.
- Đồng hồ node có đồng bộ để kiểm tra thời hạn certificate chính xác không.
- Node có kết nối được API server và có quyền truy cập các endpoint cần thiết không.

Xem các CertificateSigningRequest:

```bash
kubectl get csr
kubectl describe csr <csr-name>
```

CSR chứa thông tin yêu cầu cấp certificate. Chỉ approve CSR sau khi xác minh requester, signer, usages, subject và node identity đúng với quy trình. Không approve hàng loạt CSR đang Pending chỉ để làm node Ready; kẻ tấn công có thể lợi dụng quyền approve để xin danh tính không được phép.

Kubelet serving certificate là luồng khác với kubelet client certificate. Việc cấp serving certificate có thể cần `serverTLSBootstrap` và quy trình approver riêng; CSR signer `kubernetes.io/kubelet-serving` không nên được tự động approve nếu chưa xác minh SAN và node identity. Kubelet client rotation thành công không có nghĩa serving certificate cũng được cấp/rotate.

## ServiceAccount token và workload identity

Pod cần gọi Kubernetes API thường dùng ServiceAccount. Token được mount vào Pod để client xác thực với API server. Cấu hình hiện đại thường dùng projected, bound service account token có thời hạn và audience phù hợp thay cho token Secret dài hạn.

Ví dụ ServiceAccount và Pod:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: production
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: catalog-maintenance
  namespace: production
spec:
  serviceAccountName: catalog-reader
  automountServiceAccountToken: false
  containers:
    - name: task
      image: registry.example.com/tools/catalog-maintenance@sha256:<approved-digest>
      volumeMounts:
        - name: api-identity
          mountPath: /var/run/secrets/workload
          readOnly: true
  volumes:
    - name: api-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: api-server-audience
              expirationSeconds: 3600
```

Pod trên không tự động mount token mặc định; nó chỉ mount projected token tại `/var/run/secrets/workload/token`. `api-server-audience` là placeholder và phải thay bằng audience mà API server được cấu hình để chấp nhận. Audience phải khớp với API server hoặc resource server sẽ xác minh token. Token projected được kubelet làm mới theo cơ chế của Kubernetes; ứng dụng cần đọc lại token từ file thay vì chỉ đọc một lần rồi giữ mãi trong memory. Không gửi token lên log hoặc truyền cho service không có lý do.

Với cloud API, ưu tiên workload identity của nhà cung cấp để ánh xạ ServiceAccount sang danh tính cloud có quyền tối thiểu. Cơ chế cụ thể khác nhau theo nền tảng. Tránh lưu cloud access key dài hạn trong image, ConfigMap hoặc Secret nếu có phương thức identity federation an toàn hơn.

## Secret và quản lý thông tin xác thực

Kubernetes Secret lưu dữ liệu nhạy cảm như password, token và private key dưới dạng object. Trường `data` dùng base64 encoding; base64 không phải mã hóa. Việc bảo vệ Secret cần kết hợp:

- Encryption at rest cho dữ liệu lưu trong etcd.
- RBAC giới hạn ai được `get`, `list`, `watch`, `create`, `update` và `delete` Secret.
- Network/TLS bảo vệ đường truyền đến API server và external secret manager.
- Giới hạn mount Secret vào đúng container và namespace cần dùng.
- Không đưa Secret vào image, source, log, event, shell history hoặc output CI.
- Xoay credential, thu hồi credential cũ và kiểm tra workload đã nạp giá trị mới.
- Audit các lần đọc/thay đổi Secret theo policy.

Ví dụ Secret đơn giản:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: database-credentials
  namespace: production
type: Opaque
stringData:
  username: app_user
  password: REPLACE_WITH_SECRET_MANAGER_VALUE
```

Giá trị trong ví dụ là placeholder. Không commit password thật vào Git. `stringData` giúp khai báo chuỗi khi tạo object nhưng API server chuyển dữ liệu vào `data`; nó không tự mã hóa dữ liệu trong etcd.

Với GitOps, không lưu Secret plaintext trong repository. Có thể dùng Sealed Secrets, SOPS với KMS, External Secrets Operator hoặc tích hợp secret manager tương đương. Chọn giải pháp dựa trên trust boundary, key management, audit và khả năng khôi phục.

## Encryption at rest cho Secret trong etcd

Kubernetes Secret được lưu trong etcd. Để bảo vệ dữ liệu khi storage/backup bị truy cập trái phép, control plane có thể cấu hình encryption at rest cho các resource nhạy cảm. Cơ chế này do API server thực hiện khi ghi và đọc object; nó không thay thế RBAC và TLS.

Encryption configuration thường chỉ định provider và thứ tự provider để mã hóa/giải mã. Provider có thể dùng key tĩnh, KMS plugin hoặc cơ chế tích hợp với key management system. Thiết kế cần có key rotation, backup key, audit và kiểm thử phục hồi.

Khi bật encryption cho resource đã tồn tại, các object cũ có thể vẫn đang ở dạng trước đó trong etcd cho đến khi được ghi lại hoặc được chạy storage migration theo quy trình hỗ trợ. Vì vậy, bật cấu hình encryption chưa đủ để khẳng định toàn bộ Secret cũ đã được mã hóa. Cần xác minh trạng thái migration và phương thức re-encrypt theo phiên bản Kubernetes/provider.

Key mã hóa bị mất có thể khiến dữ liệu đã mã hóa không đọc được. Khi xoay key, giữ provider cũ trong danh sách giải mã cho đến khi toàn bộ object được mã hóa lại bằng key mới và quá trình đã được xác minh. Không xóa key cũ ngay sau khi thêm key mới.

## Xoay vòng credential theo quy trình có overlap

Một quy trình rotation an toàn thường dùng giai đoạn overlap để client chuyển sang credential mới trước khi credential cũ bị thu hồi:

1. Xác định owner, tất cả consumer và nơi credential đang được sử dụng.
2. Tạo credential mới với quyền tối thiểu và thời hạn phù hợp.
3. Cập nhật Secret manager hoặc nguồn cấp credential.
4. Triển khai/reload workload để nạp credential mới.
5. Xác minh kết nối và audit cho thấy consumer đang dùng credential mới.
6. Thu hồi credential cũ sau khi hết overlap và không còn consumer hợp lệ.
7. Kiểm tra log xác thực, lỗi kết nối và cảnh báo sau rotation.
8. Ghi nhận thời điểm, owner và bằng chứng hoàn tất.

Không xoay đồng thời CA, client certificate, server certificate và token nếu không cần thiết. Thay đổi từng trust domain theo kế hoạch giúp khoanh vùng lỗi và giảm nguy cơ mất kết nối diện rộng.

### Xoay CA cần kế hoạch riêng

Thay CA khác với gia hạn leaf certificate. Trong một lần CA rotation, client và server cần tin CA cũ và CA mới trong một giai đoạn chuyển tiếp; sau khi toàn bộ certificate liên quan được phát hành lại và xác minh, mới loại CA cũ khỏi trust bundle.

Quy trình khái quát:

1. Kiểm kê mọi client/server tin CA cũ.
2. Phân phối trust bundle có cả CA cũ và CA mới.
3. Xác minh mọi thành phần đã nạp trust bundle mới.
4. Cấp lại certificate leaf theo CA mới.
5. Xác minh handshake và danh tính trên tất cả đường kết nối.
6. Loại CA cũ khỏi trust bundle sau khi không còn certificate phụ thuộc.
7. Thu hồi hoặc hủy key CA cũ theo chính sách lưu trữ và điều tra.

Nếu loại CA cũ quá sớm, kubelet, API client, etcd peer hoặc workload có thể không xác minh được certificate còn đang được ký bởi CA đó. Nếu giữ CA cũ quá lâu sau khi nghi ngờ key bị xâm nhập, ranh giới trust vẫn còn yếu. Cần quyết định thời gian overlap theo threat model và khả năng cập nhật toàn bộ thành phần.

## Certificate cho ứng dụng và cert-manager

Certificate của ứng dụng như HTTPS ingress, mTLS giữa service hoặc webhook có vòng đời riêng với PKI control plane. cert-manager có thể tự động cấp và renew certificate thông qua Issuer/ClusterIssuer, CA nội bộ hoặc ACME provider đã cấu hình.

Ví dụ Certificate resource:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: catalog-api-tls
  namespace: production
spec:
  secretName: catalog-api-tls
  dnsNames:
    - catalog.example.com
  issuerRef:
    name: production-issuer
    kind: ClusterIssuer
```

Ví dụ yêu cầu cert-manager tạo certificate và lưu key/certificate trong Secret `catalog-api-tls`. `production-issuer` phải tồn tại và được cấu hình đúng; resource này không tự tạo CA tin cậy. Ingress/controller hoặc ứng dụng phải tham chiếu Secret tương ứng và nạp lại certificate khi Secret được cập nhật.

cert-manager không tự quản lý mọi certificate của API server, kubelet, etcd hoặc control-plane components. Không nhầm `Certificate` resource cho ứng dụng với PKI do kubeadm hoặc managed Kubernetes provider quản lý.

Kiểm tra trạng thái:

```bash
kubectl get certificates -A
kubectl describe certificate catalog-api-tls -n production
kubectl get certificaterequests -A
kubectl get challenges,orders -A
```

Resource `CertificateRequest`, `Challenge` và `Order` chỉ có trong một số luồng issuer như ACME; không phải mọi issuer đều dùng đủ các loại object đó.

## Cấu hình vận hành cụm: nguồn sự thật và phạm vi thay đổi

Cấu hình cluster nằm ở nhiều lớp:

| Lớp cấu hình | Ví dụ | Cách quản lý thường gặp |
|---|---|---|
| Control plane | API server flags, admission, audit policy, controller-manager, scheduler, etcd. | Managed control plane API hoặc file/manifest cấu hình có version và change control. |
| Node/kubelet | Cluster DNS, cgroup driver, eviction thresholds, rotate certificates, image garbage collection. | Node image/bootstrap, kubelet config file hoặc công cụ quản lý node. |
| Network | CNI, IPAM, NetworkPolicy, Service data plane, ingress/egress. | Helm/operator/provider config và policy version hóa. |
| Storage | CSI driver, StorageClass, snapshot class, volume topology. | Operator/Helm/provider config và storage policy. |
| Workload platform | Namespace defaults, quotas, admission, RBAC, priority classes. | GitOps hoặc pipeline triển khai cấu hình cluster. |
| Ứng dụng | ConfigMap, Secret reference, environment, probes, resource requests/limits. | Manifest/Helm/Kustomize và secret manager. |

Không phải mọi cấu hình đều có thể thay đổi bằng một ConfigMap. Một số thuộc tính được nạp khi component khởi động, một số được API server đọc động, một số chỉ được provider cho phép chỉnh qua control plane riêng. Trước khi sửa, xác định nguồn sự thật, cách áp dụng, thành phần cần restart và khả năng rollback.

### ConfigMap và Secret cho cấu hình workload

ConfigMap phù hợp với cấu hình không nhạy cảm; Secret dành cho dữ liệu nhạy cảm. Ví dụ ứng dụng đọc cấu hình từ ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api-config
  namespace: production
data:
  LOG_LEVEL: info
  REQUEST_TIMEOUT: 3s
  UPSTREAM_URL: https://inventory.internal
```

ConfigMap có thể được mount dưới dạng volume hoặc đưa vào environment. Environment variable thường được xác định lúc container khởi động; thay đổi ConfigMap không tự cập nhật environment của process đang chạy. Volume projection có thể cập nhật nội dung file sau một khoảng trễ, nhưng ứng dụng cần đọc lại file. Một số kiểu mount như `subPath` không nhận cập nhật tự động theo cùng cách.

Để rollout khi cấu hình thay đổi, có thể gắn checksum của ConfigMap/Secret vào Pod template hoặc dùng công cụ quản lý rollout. Không đặt credential nhạy cảm trong ConfigMap.

## Quản lý thay đổi cấu hình bằng GitOps và change control

Cấu hình cluster nên được lưu trong repository có review, version và lịch sử thay đổi. GitOps controller có thể đối chiếu trạng thái mong muốn trong Git với cluster và phát hiện drift. Với secret, dùng encrypted manifest hoặc tham chiếu external secret manager.

Một change record tối thiểu nên có:

- Mục tiêu và lý do thay đổi.
- Cluster, environment, namespace và component bị ảnh hưởng.
- Owner và người phê duyệt.
- Phiên bản trước/sau và artifact/config diff.
- Điều kiện tiên quyết, maintenance window và dependency.
- Kế hoạch triển khai theo từng node/zone hoặc từng control-plane component.
- Kiểm tra thành công, metric cần theo dõi và tiêu chí dừng.
- Rollback/forward-fix và giới hạn phục hồi.
- Thời gian lưu bằng chứng và audit.

Không để nhiều công cụ cùng quản lý một field cấu hình mà không có quy tắc ownership. Ví dụ, nếu GitOps và người vận hành cùng sửa trực tiếp Deployment, controller có thể liên tục revert thay đổi thủ công hoặc drift không được phát hiện. Với thay đổi khẩn cấp, ghi lại diff vào nguồn sự thật sau khi xử lý incident.

## Nâng cấp phiên bản Kubernetes và tương thích cấu hình

Nâng cấp cluster có thể thay đổi API version, default behavior, feature gate, component flag, admission behavior, CNI/CSI compatibility và version skew được hỗ trợ. Trước khi nâng cấp:

1. Kiểm tra phiên bản control plane, kubelet, kubectl, CNI, CSI và add-on.
2. Đọc release notes và danh sách API deprecated/removed.
3. Kiểm tra manifest, CRD, webhook và operator có tương thích không.
4. Xác minh backup etcd, encryption config và PKI theo quy trình của nền tảng.
5. Kiểm tra certificate còn đủ thời hạn cho maintenance window và thời gian rollback.
6. Thử nâng cấp ở staging hoặc cluster đại diện.
7. Nâng cấp theo thứ tự và version skew policy được Kubernetes/provider hỗ trợ.
8. Theo dõi node Ready, control-plane health, scheduling, DNS, storage và workload SLO.

Không nâng kubelet vượt quá version skew được hỗ trợ so với API server. Với managed Kubernetes, một số thành phần control plane và certificate được provider quản lý; dùng quy trình upgrade của provider và không chỉnh trực tiếp host/control-plane files ngoài phạm vi được hỗ trợ.

## Backup PKI, cấu hình và etcd

Backup cluster không chỉ là bản sao manifest. Với cluster tự quản lý, khả năng phục hồi có thể phụ thuộc vào:

- Etcd snapshot nhất quán và quy trình restore đúng version/topology.
- CA certificate và private key cần thiết để duy trì trust hoặc cấp lại certificate.
- Encryption-at-rest configuration và các key/KMS dependency cần để giải mã dữ liệu.
- Kubeadm config, control-plane manifest, kubelet config và cấu hình node.
- Cấu hình CNI/CSI, StorageClass, snapshot class và thông tin provider.
- Manifest/Helm values/GitOps repository và secret manager references.
- Danh sách endpoint, DNS, identity integration và quyền truy cập khẩn cấp.

Private key CA và encryption key có mức nhạy cảm cao. Backup phải được mã hóa, hạn chế người truy cập, tách khỏi cluster và kiểm thử khôi phục. Không lưu private key trong cùng repository công khai với manifest.

Với managed cluster, provider thường quản lý etcd và control plane backup theo hợp đồng dịch vụ. Vẫn cần xác minh phạm vi backup, retention, khả năng export/restore, RPO/RTO và trách nhiệm của khách hàng đối với workload data, PV và Secret manager.

Backup thành công không đồng nghĩa restore đã được chứng minh. Diễn tập phục hồi trong môi trường cách ly để xác minh etcd snapshot, encryption key, CA, kubeconfig và storage có thể phối hợp đúng.

## Chẩn đoán sự cố certificate và credential

Các triệu chứng thường gặp:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `x509: certificate has expired or is not yet valid` | Certificate hết hạn/chưa hiệu lực hoặc clock skew. | Thời hạn certificate, NTP/time sync và node/client clock. |
| `x509: certificate is valid for ... not ...` | SAN không khớp hostname/IP đang truy cập. | API endpoint, DNS, SAN và load balancer address. |
| `unknown authority` | Client thiếu CA hoặc trust bundle không đúng. | CA chain, kubeconfig `certificate-authority` và rotation status. |
| `Unauthorized` / HTTP 401 | Token/certificate không hợp lệ, hết hạn hoặc sai issuer/audience. | Credential source, expiry, issuer, audience và auth logs. |
| `Forbidden` / HTTP 403 | Authentication thành công nhưng RBAC/authorizer không cho phép. | User/group/ServiceAccount và `kubectl auth can-i`. |
| Node NotReady, kubelet không đăng ký | Kubelet client certificate, bootstrap, network hoặc kubelet config lỗi. | Kubelet logs, CSR, API connectivity và certificate rotation. |
| Webhook TLS handshake lỗi | Serving certificate/CA bundle không khớp hoặc Secret chưa được reload. | Certificate SAN/issuer, webhook `caBundle`, Secret và pod reload. |
| API server không kết nối etcd | Etcd client/server cert, CA, endpoint hoặc etcd health lỗi. | API server/etcd logs và certificate theo topology. |
| Ứng dụng gọi API bị lỗi sau Secret rotation | Process chưa nạp credential mới hoặc token bị cache. | Volume/env behavior, restart/reload và auth logs. |

Không tắt TLS verification hoặc thay `insecure-skip-tls-verify` để che lỗi certificate trong production. Cách đó bỏ kiểm tra danh tính server và có thể mở đường cho man-in-the-middle. Sửa CA/SAN/endpoint/time hoặc cấp certificate đúng.

### Quy trình điều tra

1. Ghi nhận chính xác client, endpoint, thời điểm và thông báo lỗi; không thu thập token/private key.
2. Xác định certificate/credential nào được dùng trên đường kết nối đó.
3. Kiểm tra thời hạn, issuer, SAN, EKU và trust bundle bằng công cụ phù hợp.
4. Xác minh clock trên client, node và server.
5. Kiểm tra RBAC nếu lỗi là Forbidden thay vì TLS/authentication.
6. Kiểm tra CSR và certificate rotation nếu liên quan kubelet.
7. Đối chiếu change gần đây: CA rotation, Secret update, DNS/load balancer, cluster upgrade hoặc identity provider.
8. Thử nghiệm bằng danh tính và endpoint đã xác định; không dùng credential admin để che lỗi phân quyền.
9. Khôi phục theo quy trình đã kiểm thử và xác minh cả kết nối lẫn quyền thực tế.
10. Ghi nhận nguyên nhân, certificate serial/digest công khai cần thiết, owner và thời hạn rotation tiếp theo.

## Runbook lập kế hoạch rotation certificate

Một kế hoạch rotation nên bắt đầu trước thời điểm hết hạn đủ lâu để có thời gian phát hiện client cũ hoặc node không cập nhật. Quy trình tham khảo:

1. Lập inventory certificate theo issuer, subject, SAN, serial, expiry, consumer và owner.
2. Phân loại certificate leaf, CA, kubelet client/server, webhook, ingress và workload.
3. Xác minh mô hình CA local/external/managed và công cụ chịu trách nhiệm cấp phát.
4. Kiểm tra thời gian còn lại, đồng bộ clock, backup PKI và khả năng restore.
5. Tạo certificate mới hoặc renew theo quy trình được hỗ trợ; xác minh SAN, EKU, chain và thời hạn.
6. Cập nhật trust bundle trước nếu thay CA; duy trì overlap có kiểm soát.
7. Triển khai certificate mới theo từng nhóm client/server, reload/restart component đúng cách.
8. Kiểm tra handshake, API access, node Ready, etcd health và workload connectivity.
9. Thu hồi certificate cũ sau khi không còn consumer; cập nhật inventory và alert.
10. Diễn tập lại quy trình và xác nhận owner cho lần rotation tiếp theo.

Không rotation tất cả certificate cùng lúc trong cluster production nếu chưa có diễn tập. Với CA, etcd và control plane, thực hiện theo tài liệu của kubeadm hoặc provider vì thứ tự và quorum rất quan trọng.

## Runbook khi credential bị lộ

Khi phát hiện token, kubeconfig, client certificate/private key hoặc Secret bị lộ:

1. Xác định loại credential, danh tính, phạm vi quyền, cluster và thời gian có thể đã bị truy cập.
2. Bảo toàn audit log và bằng chứng truy cập; hạn chế chia sẻ credential trong ticket/chat.
3. Thu hồi hoặc disable credential qua issuer/identity provider/CA phù hợp.
4. Nếu là client certificate, thu hồi theo cơ chế CA/trust và phát hành lại danh tính mới; Kubernetes không có một CRL universal tự động cho mọi CA.
5. Nếu là ServiceAccount token, thu hồi/rotate token hoặc ServiceAccount theo cơ chế phù hợp và rà soát RoleBinding.
6. Nếu là cloud credential, thu hồi key/session và kiểm tra audit của cloud provider.
7. Tìm mọi workload, pipeline và kubeconfig còn sử dụng credential cũ; cập nhật sang credential mới.
8. Rà soát hành động bất thường: Secret reads, RBAC changes, Pod exec, workload tạo mới và thay đổi admission.
9. Xác minh credential cũ không còn hoạt động và workload hợp lệ đã phục hồi.
10. Xác định nguyên nhân lộ, giảm quyền, rút ngắn thời hạn và cải thiện secret distribution.

Nếu private key của CA hoặc service account signing key bị lộ, phạm vi ảnh hưởng rộng hơn một credential người dùng thông thường. Cần incident response riêng, phối hợp control-plane owner/provider và có kế hoạch thay trust/signing key; không chỉ xóa một Secret rồi coi sự cố đã kết thúc.

## Các sai lầm thường gặp

- Dùng chung kubeconfig admin cho nhiều người hoặc pipeline.
- Cho rằng base64 trong Secret là mã hóa.
- Lưu token/private key trong Git, image, log hoặc ticket.
- Không theo dõi certificate expiry và phát hiện lỗi sau khi API/node ngừng kết nối.
- Nhầm kubelet client certificate với kubelet serving certificate.
- Approve mọi CSR mà không xác minh requester và signer.
- Gia hạn leaf certificate nhưng quên restart component cần nạp file mới.
- Dùng `kubeadm certs renew` trên cluster do provider quản lý hoặc external CA mà không theo quy trình tương ứng.
- Thay CA mà không có giai đoạn trust overlap.
- Bật encryption at rest nhưng không re-encrypt object cũ hoặc không giữ encryption key.
- Nghĩ ConfigMap/Secret environment variable tự cập nhật trong process đang chạy.
- Tắt TLS verification để khắc phục lỗi CA/SAN.
- Coi backup PKI/etcd thành công là bằng chứng restore hoạt động.
- Sửa trực tiếp cấu hình cluster mà không cập nhật nguồn sự thật GitOps.

## Ghi nhớ

Cluster dựa vào nhiều certificate và credential cho API server, kubelet, etcd, ServiceAccount, webhook và workload. Kubeconfig kết hợp endpoint, danh tính và context nên cần được bảo vệ như credential. RBAC giới hạn quyền; Secret cần encryption at rest, access control và rotation; projected service account token/workload identity giúp giảm credential dài hạn.

Theo dõi certificate expiry, xác minh SAN/issuer/EKU, quản lý CSR có kiểm soát và rotation theo từng trust domain. Gia hạn leaf certificate khác với thay CA; CA rotation cần trust overlap. Cấu hình cluster cần có nguồn sự thật, review, audit, backup và quy trình rollback. Khi credential bị lộ, thu hồi đúng issuer, rà soát phạm vi truy cập và xác minh credential cũ không còn dùng được. Luôn diễn tập restore PKI/etcd/encryption key và rotation trước khi cần thực hiện trong sự cố thật.
