# Tích hợp kho bí mật bên ngoài qua CSI hoặc controller phù hợp

> **Chương: Secret.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Bài này tập trung vào cách đưa thông tin nhạy cảm từ **kho bí mật bên ngoài** tới workload Kubernetes mà không hard-code credential vào image hoặc manifest Git, thông qua **Secrets Store CSI Driver**, **External Secrets Operator (ESO)** hoặc cơ chế tích hợp phù hợp khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kho bí mật bên ngoài**, **Kubernetes Secret**, **tệp mount trong Pod** và **giá trị ứng dụng thực sự dùng**.
2. Mô tả đường đi của Secrets Store CSI Driver từ `SecretProviderClass`, provider, workload identity đến volume gắn trong Pod.
3. Mô tả cơ chế controller đồng bộ qua `SecretStore/ClusterSecretStore` và `ExternalSecret` thành Kubernetes `Secret` để ứng dụng dùng theo cách quen thuộc.
4. Chọn **CSI mount trực tiếp**, **đồng bộ thành Kubernetes Secret** hoặc tích hợp khác dựa trên nhu cầu API, khả năng xoay vòng và mô hình đe dọa.
5. Phân tích vòng đời **rotation → refresh → cập nhật volume/env → ứng dụng reload**, cùng các trường hợp dữ liệu không cập nhật tự động.
6. Đọc manifest minh họa và dùng `kubectl` kiểm tra trạng thái **không in giá trị bí mật**, tìm nguyên nhân lỗi quyền, cấu hình provider, mount, sync và rollout.
7. Thiết kế quy trình production an toàn: quyền tối thiểu, identity ngắn hạn, audit, mã hóa, HA, rollback và phản ứng khi credential bị lộ.

## 1. Vì sao không chỉ ghi Secret trong YAML?

Kubernetes cung cấp đối tượng `Secret` để các workload sử dụng dữ liệu nhạy cảm như API token, mật khẩu database hoặc chứng chỉ TLS. Nhưng một hệ thống production thường có nhiều nguồn bí mật và yêu cầu:

- **Nguồn chân lý tập trung:** credential có thể nằm trong cloud secret manager, HashiCorp Vault hoặc kho nội bộ được phê duyệt.
- **Cấp quyền theo workload:** Pod A chỉ đọc đúng đường dẫn/key của ứng dụng A, không được xem toàn bộ secret của namespace hoặc account cloud.
- **Rotation, thu hồi và audit:** biết ai đọc bí mật, khi nào xoay vòng và phản ứng thế nào nếu bị lộ.
- **Giảm rò rỉ trong Git và pipeline:** không đưa token thật vào repository, CI logs, artifact hoặc các lệnh triển khai.
- **Tách trách nhiệm:** nhóm nền tảng quản lý integration/provider, nhóm ứng dụng khai báo tham chiếu và phương án reload; không chia sẻ tài khoản quản trị kho bí mật.

**Base64 không phải mã hóa.** Dữ liệu trong `Secret.data` của Kubernetes thường được base64-encode trong manifest/API; ai đọc được dữ liệu đó có thể giải mã dễ dàng. Ngay cả khi dùng `stringData` và không tự viết base64, Kubernetes vẫn phải lưu secret theo cơ chế của API. Cần RBAC, mã hóa at rest trong etcd và các biện pháp bảo vệ backup/control plane.

Quan trọng hơn: đưa secret vào **container** nghĩa là tiến trình hoặc người có quyền tương ứng trên node/Pod có thể tiếp cận nó theo phạm vi cho phép. **Không có cơ chế CSI/Operator nào khiến secret hoàn toàn không thể bị lộ** sau khi ứng dụng đã nhận giá trị. Mục tiêu là giảm bề mặt tấn công và làm rõ vòng đời/quyền truy cập.

### 1.1 Bốn lớp khác nhau của một bí mật

| Lớp | Ví dụ | Câu hỏi cần kiểm tra |
|---|---|---|
| **Kho bên ngoài** | AWS Secrets Manager, Azure Key Vault, Google Secret Manager, Vault. | Ai có quyền đọc key nào? Version nào là active? |
| **Lớp tích hợp Kubernetes** | CSI driver + provider, hoặc External Secrets Operator. | Identity nào gọi API bên ngoài? Có cache/refresh không? |
| **Lớp tiêu thụ trong Kubernetes** | Volume file, Kubernetes Secret, env `secretKeyRef`. | Giá trị có được lưu trong Kubernetes API/etcd không? Khi nào Pod thấy bản mới? |
| **Ứng dụng/tiến trình** | Client DB, TLS server, webhook caller. | Có hot reload không? Đã thật sự chuyển sang credential mới chưa? |

Bốn lớp có **nhịp cập nhật độc lập**. Một secret đã được đổi ở Vault không đồng nghĩa mọi Pod đã có file mới; file mới xuất hiện cũng không đồng nghĩa connection pool của ứng dụng đã dùng password mới.

## 2. Ba mô hình tích hợp thường gặp

Có hai mô hình trọng tâm và một số phương án thay thế:

| Tiêu chí | **Secrets Store CSI Driver** | **External Secrets Operator (ESO)** | **Agent/injector hoặc ứng dụng gọi API** |
|---|---|---|---|
| Tài nguyên khai báo thường gặp | `SecretProviderClass`, CSI volume, provider-specific config. | `SecretStore` hoặc `ClusterSecretStore`, `ExternalSecret`, target `Secret`. | Annotation/pod injector, sidecar, SDK theo sản phẩm. |
| Dữ liệu tới Pod bằng cách nào? | Secret được mount thành **file** trong volume CSI. | Controller tạo/cập nhật **Kubernetes Secret**, rồi dùng `secretKeyRef`, `secret` volume hoặc API. | File do agent ghi, sidecar endpoint, SDK/memory. |
| Có cần lưu giá trị trong Kubernetes Secret/etcd? | **Không**, nếu chỉ mount CSI trực tiếp. | **Có**: target là Kubernetes Secret. | Phụ thuộc cách thiết kế. |
| Có phụ thuộc Pod đang mount không? | Mount diễn ra theo vòng đời Pod/volume; đồng bộ thêm Kubernetes Secret nếu bật tính năng tùy chọn có phụ thuộc consumer. | Controller refresh Secret **độc lập với việc có Pod đang chạy**, theo cấu hình. | Phụ thuộc agent/controller/app. |
| App cần tích hợp gì? | Đọc tệp/certificate từ đường dẫn mount. | Dùng Kubernetes Secret như thông thường. | Có thể cần SDK, endpoint hoặc hook reload. |
| Rotation | Phụ thuộc provider, phiên bản và cấu hình **auto-rotation/polling**; app phải đọc lại file. | ESO refresh target Secret; Pod nhận cập nhật theo cơ chế Kubernetes và app reload. | Phụ thuộc agent/SDK và auth/token lifecycle. |
| Phụ thuộc/chi phí vận hành | CSI driver trên node, provider plugin, identity, egress. | Controller/operator, CRD, identity, API access, RBAC ghi Secret. | Injector/webhook, sidecar hoặc SDK/lifecycle riêng. |
| Trường hợp thường phù hợp | Cần **file trực tiếp** mà không tạo Kubernetes Secret; TLS/certificate, app hỗ trợ file. | App/Helm chart cần `secretKeyRef` hoặc Secret chuẩn; controller sync nhiều secret. | App có native secret manager client, dynamic credential/lease hoặc yêu cầu đặc thù. |

Cả hai mô hình chính là **phần mở rộng được cài đặt** trong cluster; chúng không tự hiện diện chỉ vì Kubernetes có đối tượng `Secret`. Driver CSI và ESO là các dự án/cơ chế khác nhau, không phải hai tên gọi cho cùng một tính năng.

```mermaid
flowchart TD
    V["Kho bí mật ngoài cluster<br/>Key / version / IAM"] --> C["CSI driver + provider<br/>identity của Pod"]
    C --> F["Volume CSI chứa file bí mật"]
    F --> A["Container đọc file"]
    V --> E["External Secrets Operator<br/>identity của controller/store"]
    E --> KS["Kubernetes Secret (API/etcd)"]
    KS --> ENV["Env secretKeyRef<br/>hoặc Secret volume"]
    ENV --> B["Container đọc env/file"]
    C -. "Tùy chọn syncSecret" .-> KS
```

Đường nét đứt **không được bật mặc định**: CSI có thể cung cấp tính năng đồng bộ Secret vào Kubernetes nhưng đòi hỏi cấu hình và điều kiện riêng. Khi bật, ưu điểm “không có giá trị trong etcd” **không còn áp dụng** cho secret đã sync.

## 3. Chuẩn bị kiến trúc và kiểm soát quyền

Trước khi viết manifest, cần xác minh bốn nhóm điều kiện:

1. **Cluster có thành phần tích hợp:** Secrets Store CSI Driver, provider tương ứng, hoặc ESO đã được cài và được nền tảng quản trị. Kiểm tra CRD/API được phục vụ; không suy đoán theo tên namespace.
2. **Kho ngoài có key/version cần thiết:** dùng dữ liệu **lab giả** ở kho thử nghiệm. Dữ liệu thật phải được cấp qua quy trình của đội security/platform.
3. **Danh tính đọc được cấp quyền tối thiểu:** workload identity / federated identity / OIDC / IAM role hoặc auth của Vault; tránh static access key trong YAML, image và logs.
4. **Mạng, TLS và policy hoạt động:** Pod/node/controller có thể liên lạc endpoint provider, DNS đúng, certificate trust và network egress được cho phép.

### 3.1 Workload identity so với mật khẩu lưu sẵn trong cluster

Kịch bản nên ưu tiên khi nền tảng hỗ trợ:

- Pod hoặc controller có **ServiceAccount** riêng trong namespace.
- Nền tảng liên kết ServiceAccount với một danh tính/role ở kho hoặc cloud provider.
- Provider xác thực token danh tính, có thể nhận credential **ngắn hạn**, được ủy quyền chỉ đọc một tập key/secret version được phép.
- Secret bytes được đưa đến Pod hoặc target Secret trong phạm vi đã duyệt; log/audit ghi hoạt động **theo danh tính**, không ghi giá trị.

Không lấy một `Secret` chứa access key cloud có quyền rộng rồi đặt nó trong namespace để “làm cho integration hoạt động” nếu workload identity/OIDC có thể được dùng. Nếu cần bootstrap credential trong trường hợp đặc biệt, phải có luồng cấp/thu hồi/rotation, kho quản trị và phân quyền riêng.

### 3.2 Những quyền nào phải tách nhau?

| Chủ thể | Quyền thông thường cần | Không nên mặc định cấp |
|---|---|---|
| Pod của ứng dụng dùng CSI | Quyền đọc key ngoài kho qua identity phù hợp; quyền truy cập file mount trong Pod. | Quyền đọc mọi Kubernetes Secret hoặc quản trị secret manager. |
| CSI provider/node plugin | Quyền hệ thống/node và cloud API cần cho mount; quản trị bởi platform. | Credential root hoặc role đọc tất cả secret. |
| ESO controller | Quyền Kubernetes API cần đọc CRD và tạo/cập nhật Secret theo thiết kế; auth tới kho ngoài. | Quyền quản trị toàn bộ cloud account không giới hạn resource. |
| Nhóm vận hành ứng dụng | Quyền quản lý `SecretProviderClass`/`ExternalSecret` được duyệt, quan sát trạng thái. | Quyền đọc tất cả secret bytes của namespace/cluster, quyền sửa RBAC tuỳ ý. |
| CI/CD | Quyền áp manifest tham chiếu/target, image; không nhất thiết biết secret value. | In secret vào pipeline output hoặc nhúng vào chart values. |

**Chú ý về trust boundary:** một người được quyền tạo/chỉnh Pod trong namespace có thể có khả năng mount Kubernetes Secret mà ServiceAccount/workload đó được phép sử dụng, hoặc lợi dụng cấu hình identity để đọc secret ngoài. RBAC chỉ giới hạn ai thao tác tài nguyên, không tự biến namespace thành ranh giới bảo mật cứng. Cần kiểm soát quyền tạo Pod, ServiceAccount, CRD cấu hình, admission và policy toàn cụm.

## 4. Secrets Store CSI Driver: cấp file trực tiếp cho Pod

### 4.1 Các đối tượng và đường đi dữ liệu

**Secrets Store CSI Driver** triển khai giao diện CSI cho Pod mount dữ liệu bí mật lấy từ provider ngoài. Nó thường gồm:

- Driver CSI triển khai trên node, tích hợp kubelet volume lifecycle.
- **Provider plugin** cụ thể (AWS, Azure, GCP, Vault...), thực hiện xác thực và lấy secret từ backend.
- `SecretProviderClass` — tài nguyên **namespaced** mô tả provider và các object cần lấy.
- `Pod.spec.volumes[].csi` — khai báo volume sử dụng driver và tham chiếu SecretProviderClass.
- Danh tính workload/ServiceAccount và quyền cloud/vault cần thiết.

Một Pod trong namespace `secrets-lab` phải tham chiếu một `SecretProviderClass` phù hợp ở **cùng namespace**. SecretProviderClass là **mô tả nguồn/đường lấy bí mật**, không phải dữ liệu secret bytes được nhúng trực tiếp vào YAML.

### 4.2 Ví dụ minh họa provider AWS Secrets Manager

Giả sử platform đã cài **Secrets Store CSI Driver** và **AWS provider**, và node/workload đã có quyền truy cập AWS Secrets Manager qua cơ chế identity đã được cấu hình. Trong tài khoản lab có một secret giả tên `lab/demo/api-token`.

Lưu `secret-provider.yaml`:

```yaml
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: demo-external
  namespace: secrets-lab
spec:
  provider: aws
  parameters:
    objects: |
      - objectName: "lab/demo/api-token"
        objectType: "secretsmanager"
        objectAlias: "api-token"
```

Trong AWS provider, trường `objects` là **chuỗi YAML có cú pháp do provider định nghĩa**, không phải trường chung cho mọi provider CSI. Tên `objectName`, `objectAlias` và `objectType` cần khớp tài liệu của provider đang cài. Với Azure Key Vault, Google Secret Manager hoặc Vault provider, **tham số không giống hệt** ví dụ AWS; không đổi `provider: aws` thành tên khác rồi kỳ vọng phần `parameters` tự tương thích.

Lưu `pod-csi-demo.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: csi-demo
  namespace: secrets-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: csi-demo
  namespace: secrets-lab
  labels:
    app: csi-demo
spec:
  serviceAccountName: csi-demo
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          # Chỉ kiểm tra file tồn tại/không rỗng; KHÔNG in bí mật.
          test -s /mnt/external/api-token || exit 1
          echo "External credential file mounted"
          sleep 120
      volumeMounts:
        - name: external-secrets
          mountPath: /mnt/external
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
  volumes:
    - name: external-secrets
      csi:
        driver: secrets-store.csi.k8s.io
        readOnly: true
        volumeAttributes:
          secretProviderClass: demo-external
```

**Đây là ví dụ tích hợp, không phải manifest tự chạy trên cluster trống.** Chưa có driver/provider, quyền identity, secret lab và network egress thì Pod có thể bị kẹt `ContainerCreating`/`FailedMount`. Việc khai báo `ServiceAccount: csi-demo` **không tự tạo quyền đọc secret trên AWS**: IAM Roles for Service Accounts, EKS Pod Identity, federated identity hoặc cơ chế provider đã chọn phải được thiết lập **theo tài liệu hỗ trợ** và role chỉ đọc secret lab. Từng cơ chế identity có yêu cầu trên node/provider khác nhau; không mặc định cấu hình IRSA giống EKS Pod Identity.

Nếu ứng dụng cần dùng token, nó có thể đọc file `/mnt/external/api-token` với quyền file/UID phù hợp và xử lý giá trị trong bộ nhớ. **Không** chạy `cat /mnt/external/api-token` hoặc `kubectl exec ... -- printenv` rồi gửi giá trị lên chat/log; các lệnh ấy làm lộ credential.

### 4.3 Tại sao CSI không nhất thiết tạo Kubernetes Secret?

Pod sử dụng CSI trực tiếp nhận file tại đường mount, không bắt buộc tạo `kind: Secret` trong API. Đây là điểm khác biệt quan trọng với ESO:

- Giá trị không phải lưu trong `Secret.data`/etcd **chỉ vì** có volume CSI.
- Tuy nhiên, node/driver/provider và tiến trình Pod vẫn cần tiếp cận secret bytes. Node bị chiếm hoặc process có quyền file có thể làm lộ giá trị.
- SecretProviderClass, provider logs và các object trạng thái có thể chứa **tên, đường dẫn, version** hoặc metadata; không nhúng secret values vào cấu hình hay log.
- Kubernetes RBAC trên `Secret` không thay thế IAM/ACL của kho ngoài cho đường CSI.

CSI mount dùng volume theo vòng đời Pod; **không phải endpoint API để ứng dụng tự đọc bất kỳ lúc nào** nếu Pod không có mount và quyền phù hợp.

### 4.4 Tùy chọn syncSecret: tạo bản sao Kubernetes Secret từ CSI

Secrets Store CSI Driver có thể hỗ trợ **đồng bộ** dữ liệu đã mount sang Kubernetes Secret bằng cấu hình `secretObjects` và thành phần/quyền hỗ trợ của driver. Ví dụ mở rộng `SecretProviderClass.spec`:

```yaml
spec:
  provider: aws
  parameters:
    objects: |
      - objectName: "lab/demo/api-token"
        objectType: "secretsmanager"
        objectAlias: "api-token"
  secretObjects:
    - secretName: demo-api-token
      type: Opaque
      data:
        - objectName: api-token
          key: API_TOKEN
```

Đây là **biến thể minh họa**, không áp đồng thời vào manifest khác nếu chưa kiểm tra phương thức sync/phiên bản driver. Hãy lưu ý:

1. Sync Kubernetes Secret thường được kích hoạt khi có **Pod thực sự mount** SecretProviderClass tương ứng; chỉ tạo SecretProviderClass không đảm bảo Secret được tạo ngay.
2. Đặc tính vòng đời/sự dọn Kubernetes Secret khi không còn Pod consumer và cơ chế rotation phụ thuộc triển khai driver/version; đọc tài liệu driver đang chạy trước khi dựa vào Secret đồng bộ như nguồn ổn định cho nhiều workload.
3. Sau khi sync, **giá trị đã tồn tại trong Kubernetes Secret**, chịu thêm rủi ro ở API/etcd/backup/RBAC. Lợi ích “không lưu ở etcd” không còn cho key này.
4. Nếu ứng dụng cần `env.secretKeyRef`, nên cân nhắc ESO để controller đảm bảo target Secret độc lập với việc CSI Pod đã mount hay chưa. Tránh tạo vòng phụ thuộc trong đó Pod cần Secret để chạy nhưng Secret chỉ xuất hiện sau khi chính Pod đó mount CSI thành công.
5. Sync có thể yêu cầu RBAC/quyền tạo và cập nhật Secret cùng cấu hình chart/driver đã được nền tảng bật; không mặc nhiên coi tính năng có sẵn.

## 5. External Secrets Operator: đồng bộ thành Kubernetes Secret

### 5.1 Ba đối tượng thường gặp

**External Secrets Operator (ESO)** là controller đọc yêu cầu `ExternalSecret`, truy vấn provider qua `SecretStore` hoặc `ClusterSecretStore`, rồi **tạo/cập nhật Kubernetes Secret đích**.

| Thành phần | Phạm vi/công dụng |
|---|---|
| `SecretStore` | Tài nguyên **namespaced** chỉ định backend và cách xác thực. Phù hợp khi nhóm chỉ nên dùng một store trong namespace. |
| `ClusterSecretStore` | Tài nguyên **cluster-scoped** có thể được nhiều namespace tham chiếu theo chính sách ESO. Cần kiểm soát namespace consumer, provider và quyền. |
| `ExternalSecret` | Tài nguyên namespaced định nghĩa **key ngoài nào** được đưa vào **key nào của Kubernetes Secret**, tần suất refresh và chính sách target. |
| `Secret` đích | Kubernetes Secret do controller tạo/cập nhật, sau đó Pod dùng `secretKeyRef` hoặc volume thông thường. |

```mermaid
flowchart LR
    X["Kho ngoài: lab/demo/api-token"] --> ST["SecretStore: demo-store"]
    ST --> ES["ExternalSecret: demo-token"]
    ES -->|"Reconcile / refresh"| K["Secret: demo-api-token"]
    K --> EN["Pod env secretKeyRef"]
    K --> V["Pod Secret volume"]
```

Không nhầm `SecretStore` của ESO với `SecretProviderClass` của CSI: chúng thuộc **hai API group/controller khác nhau**, cách auth, provider options và lifecycle cũng khác nhau.

### 5.2 Ví dụ ESO với AWS Secrets Manager và workload identity

Giả sử ESO đã được cài, cluster phục vụ `external-secrets.io/v1`, SecretStore backend AWS được platform cho phép và một ServiceAccount `external-secrets-reader` đã liên kết với IAM role chỉ được đọc secret lab. Lưu `external-secret-demo.yaml`:

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: demo-store
  namespace: secrets-lab
spec:
  provider:
    aws:
      service: SecretsManager
      region: ap-southeast-1
      auth:
        jwt:
          serviceAccountRef:
            name: external-secrets-reader
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: demo-token
  namespace: secrets-lab
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: demo-store
    kind: SecretStore
  target:
    name: demo-api-token
    creationPolicy: Owner
  data:
    - secretKey: API_TOKEN
      remoteRef:
        key: lab/demo/api-token
```

**Cảnh báo tương thích:** ESO là thành phần cài bổ sung; `external-secrets.io/v1` cần được **CRD đang triển khai hỗ trợ**. Cụm dùng phiên bản cũ có thể chỉ phục vụ `v1beta1` hoặc có schema/provider auth khác; trước khi áp dụng phải xem `kubectl api-resources` và `kubectl explain` của cluster thực. Những tên `region`, `key` và ServiceAccount trong ví dụ là **lab giả định**; IAM/OIDC/Pod Identity và quyền truy cập phải được thiết lập đúng nhà cung cấp và cách cài ESO, không chỉ bằng YAML này.

Khi reconciling thành công, ESO tạo một Kubernetes Secret có tên `demo-api-token` trong `secrets-lab`, với key `API_TOKEN`. Không cần in giá trị để xác nhận: xem trạng thái `ExternalSecret`, điều kiện Ready và metadata an toàn của Secret đích.

### 5.3 Pod tiêu thụ Secret đồng bộ

Một ứng dụng có thể đọc Kubernetes Secret bằng `secretKeyRef`:

```yaml
# Trích đoạn PodSpec; chỉ dùng khi Kubernetes Secret đích đã tồn tại.
containers:
  - name: app
    image: registry.example.com/demo/app:1.0
    env:
      - name: API_TOKEN
        valueFrom:
          secretKeyRef:
            name: demo-api-token
            key: API_TOKEN
```

Ví dụ image trên **không phải artifact được xác nhận tồn tại**; đoạn YAML chỉ minh họa cách tham chiếu. Ứng dụng đọc giá trị `API_TOKEN` lúc container khởi động. Khi ESO làm mới Kubernetes Secret, **biến môi trường của process đang chạy không tự thay đổi**; thường cần rollout/restart container mới để dùng giá trị mới.

Nếu thay bằng Secret **volume mount toàn thư mục**, kubelet có thể cập nhật file trong Pod đang chạy theo cơ chế bất đồng bộ, nhưng app phải tải lại file. Nếu mount key bằng `subPath`, file mount hiện tại **không nhận cập nhật live**. Không chọn ESO chỉ vì tưởng controller sẽ tự restart tất cả workload khi target Secret đổi; **đó không phải chức năng mặc định của ESO**.

### 5.4 Đồng bộ, ownership và chính sách làm mới

ESO có cơ chế refresh/policy ở cấp `ExternalSecret`, có thể thay đổi theo phiên bản:

- `refreshInterval` chỉ định nhịp controller kiểm tra/lấy dữ liệu, ví dụ `1h`; **không cam kết** tất cả Pod áp dụng secret mới trong một giờ.
- Một số phiên bản hỗ trợ `refreshPolicy` như `Periodic`, `OnChange` hoặc `CreatedOnce`. Chỉ đặt khi phiên bản CRD thực tế cho phép và hành vi phù hợp yêu cầu.
- `target.creationPolicy` ảnh hưởng ownership của Kubernetes Secret do controller tạo; `Owner` phù hợp với mô hình ESO quản lý target, nhưng cần xác nhận hành vi dọn/xóa theo phiên bản và quy trình.
- `deletionPolicy`, mapping key/properties, template/decoding, version selection là các tùy chọn **phụ thuộc CRD/provider**, không copy vô điều kiện giữa các backend.

Nếu `ExternalSecret` báo không Ready, **đừng sửa trực tiếp giá trị target Secret để che lỗi** trong hệ thống controller đang reconcile: ESO có thể ghi đè giá trị sửa tay ở vòng sau. Hãy sửa nguồn ngoài, xác thực, mapping hoặc cấu hình controller, rồi kiểm tra target sau khi reconcile.

## 6. Chọn mô hình đúng: ma trận quyết định

| Nhu cầu | Lựa chọn ưu tiên cần đánh giá | Tại sao / đánh đổi |
|---|---|---|
| Ứng dụng đọc certificate/key từ **file**, muốn tránh bản sao Kubernetes Secret | **CSI mount trực tiếp**. | Không cần target Secret trong etcd, nhưng phải cài driver/provider và app hỗ trợ file. |
| Helm chart yêu cầu `env.secretKeyRef` hoặc Kubernetes Secret có tên cố định | **ESO** hoặc CSI sync có chủ đích. | ESO quản lý target độc lập với Pod consumer; secret lưu trong Kubernetes API. |
| Phần mềm hỗ trợ API Vault native, credential động/lease riêng | **SDK/agent Vault** hoặc cơ chế tương đương đã được duyệt. | Có thể có renewal/revocation chuyên biệt nhưng tăng phụ thuộc SDK/agent. |
| Cần CSI file và đồng thời một Kubernetes Secret cho app cũ | **CSI + syncSecret** khi platform hỗ trợ. | Có thêm bản sao, phụ thuộc lifecycle Pod và phải theo dõi rotation hai đường. |
| Cần nhiều namespace dùng một backend chung | **ClusterSecretStore** có policy phạm vi, hoặc nhiều SecretStore riêng. | Đổi lấy sự thuận tiện là trust boundary rộng; đánh giá quyền từng tenant. |
| Cần secret khả dụng khi kho bên ngoài tạm gián đoạn | Xem **cache/runtime đã mount**, ESO target Secret và chính sách HA. | Không mô hình nào bảo đảm an toàn vô hạn khi external manager mất kết nối; phải diễn tập. |
| Muốn tránh mọi bản sao secret ở node và app memory | **Không có lựa chọn CSI/ESO nào đáp ứng tuyệt đối.** | App sử dụng secret thì phải tiếp cận secret bytes hoặc một năng lực được cấp thay thế (ví dụ ký thay). |
| Muốn xoay vòng không restart workload | Volume CSI có rotation được bật hoặc ESO Secret volume + **app hot reload**. | Cần kiểm tra đồng bộ, ứng dụng và credential overlap; env không hot reload. |

Một quy tắc thực dụng: **chọn nơi ứng dụng cần nhận secret trước**, sau đó chọn cơ chế quản lý/rotation, thay vì bắt mọi workload dùng một driver/operator chỉ vì nó đang được cài trên cluster.

## 7. Rotation không phải chỉ có một bước

### 7.1 Chuỗi cập nhật với CSI mount trực tiếp

Một quy trình xoay API token có thể đi theo thứ tự:

1. Người quản trị đổi/tạo **version mới** trong kho ngoài.
2. Provider trả version mới khi được truy vấn, theo IAM và chính sách/alias/version stage.
3. Nếu **CSI auto-rotation** được cài/bật và provider hỗ trợ, driver có thể refresh nội dung volume trong Pod theo chu kỳ/hành vi phiên bản.
4. Ứng dụng phải **đọc lại file**, mở lại file descriptor hoặc thực hiện reload đúng cách; nếu app nạp token một lần, có thể vẫn dùng token cũ.
5. Hệ thống ngoài phải **chấp nhận credential mới**; xác minh request/health trước khi thu hồi credential cũ.
6. Khi an toàn, thu hồi version cũ, kiểm tra audit, failure rate và cơ chế rollback.

**Lưu ý phiên bản:** auto-rotation của Secrets Store CSI Driver phụ thuộc cấu hình cài đặt và phiên bản (chẳng hạn cờ/Helm option và interval), không được mặc định coi là bật. Kiểm tra chart/driver/provider của cluster do platform quản trị. Với `subPath` mount một key từ CSI hoặc copied file khác, **không tự giả định** file/ứng dụng sẽ đổi theo volume nguồn; nên mount thư mục theo hướng dẫn driver và thử thực tế.

### 7.2 Chuỗi cập nhật với ESO

1. Secret version mới xuất hiện tại kho ngoài.
2. ESO đọc version mới vào vòng reconcile/refresh theo policy, ghi Kubernetes Secret đích.
3. Kubelet cung cấp dữ liệu mới vào **Secret volume mount thông thường** của Pod sau một khoảng trễ, hoặc **giữ nguyên env** nếu container đang chạy.
4. Ứng dụng **reload file**, **nhận tín hiệu** hoặc được triển khai Pod mới để nhận secret.
5. Xác minh request thực tế dùng credential đúng và kho ngoài chấp nhận nó.
6. Thu hồi credential cũ theo kế hoạch có khoảng **overlap** khi cần, monitor lỗi và audit.

```mermaid
flowchart LR
    O["Secret manager: version mới"] --> C["ESO refresh"]
    C --> K["Kubernetes Secret được cập nhật"]
    K --> M["Secret volume đổi sau độ trễ"]
    K --> E["Env của container cũ vẫn giữ nguyên"]
    M --> R["Ứng dụng cần hot reload"]
    E --> P["Thay Pod / rollout nếu muốn env mới"]
    R --> OK["Kiểm chứng credential hiệu lực"]
    P --> OK
```

Dù CSI hoặc ESO, **rotation thành công ở lớp controller** không chứng minh ứng dụng đã dùng được credential mới. Các credential như password DB còn có vòng đời **kết nối đang mở** và server-side authentication khác; đôi khi cần tạo lại pool hoặc cho phép đồng thời hai credential trong thời gian chuyển đổi.

### 7.3 Các dấu mốc nên quan sát

| Dấu mốc | Bằng chứng an toàn cần lưu |
|---|---|
| External secret được rotate | Version ID/timestamp/metadata từ kho, không lưu giá trị. |
| Provider/controller đã refresh | Condition, reconcile timestamp, status hoặc metric (không chứa secret bytes). |
| Kubernetes Secret (nếu có) được cập nhật | Metadata, trạng thái ESO; không in `.data`. |
| CSI file/Secret volume được cập nhật | Tín hiệu version/hash **không lộ nội dung** từ ứng dụng hoặc công cụ kiểm tra được phê duyệt. |
| Ứng dụng đã áp dụng | Metric config version, reload success, readiness và request thực. |
| Credential cũ được thu hồi | Audit từ provider, kết quả xác thực bằng credential mới và thời điểm hết overlap. |

**Không gửi secret value vào log để “chứng minh version mới”.** Có thể dùng ID phiên bản do kho ngoài cung cấp, fingerprint an toàn đã được policy cho phép hoặc các metric boolean như `credential_loaded=true`. Không ghi toàn bộ đường dẫn/metadata nhạy cảm nếu việc đó tiết lộ cấu trúc hệ thống không cần thiết.

## 8. Vòng đời Pod, lỗi ngoài cluster và tính sẵn sàng

### 8.1 Nếu kho ngoài tạm mất kết nối

- **CSI mount mới** có thể thất bại vì node/provider không lấy được secret; Pod có thể ở `ContainerCreating` với `FailedMount`.
- **Pod CSI đang chạy** có thể tiếp tục dùng file cũ đã mount, tùy vòng đời node/volume và cơ chế refresh; không coi đó là bảo đảm HA hoặc giá trị vẫn hợp lệ sau khi thu hồi.
- **ESO** có thể không refresh target Secret; Kubernetes Secret đã tồn tại có thể vẫn được workload dùng, nhưng trở nên **stale** và rotation không kịp.
- **Ứng dụng** có thể thất bại ngay khi token hết hạn dù Pod đang Ready nếu probe không kiểm tra dependency cần thiết.

Thiết kế SLO phải xem đồng thời khả năng đọc secret lúc startup, độ mới của dữ liệu, thời hạn token, tính sẵn sàng provider và khả năng ứng dụng hoạt động trong thời gian gián đoạn.

### 8.2 Nếu bị thu hồi credential

Thu hồi token ở kho ngoài **không xóa ngay mọi bản sao đã được cấp** trong file, env, heap, logs, snapshot hay cache. Tuy nhiên, dịch vụ nhận token có thể bắt đầu từ chối yêu cầu khi xác thực. Do đó xử lý lộ bí mật phải gồm: revoke/rotate **ở hệ thống xác thực**, kiểm kê Pod/controller đã nhận key, tìm log/artifact bị lộ, theo dõi truy cập bất thường, kiểm tra secret bản sao Kubernetes và kiểm thử workload với credential mới.

### 8.3 Lưu ý thao tác xóa

- Xóa `SecretProviderClass` khi còn Pod phụ thuộc có thể gây lỗi khi tạo/re-mount Pod mới.
- Xóa `ExternalSecret` có thể làm thay đổi vòng đời target Secret tùy `creationPolicy`/controller; không tự coi đó chỉ là “xóa cấu hình controller”.
- Xóa `SecretStore`/`ClusterSecretStore` có thể ảnh hưởng nhiều ExternalSecret.
- Xóa Kubernetes Secret sync có thể khiến Pod restart không tạo được, dù Pod đang chạy vẫn có giá trị env cũ.
- Xóa IAM role/permission hoặc secret version ngoài có thể gây lỗi đọc/mount/refresh hàng loạt.

**Không dùng xóa resource hoặc force-edit finalizer làm cách debug đầu tiên.** Kiểm tra ownership, reference, số workload/namespace bị ảnh hưởng và cơ chế restore trước khi thay đổi.

## 9. Thực hành kiểm tra không làm lộ secret

> Bài lab tích hợp phụ thuộc thành phần được platform cài đặt sẵn, không phải môi trường Kubernetes trống. Chỉ sử dụng **key giả** và namespace **secrets-lab** thuộc quyền thực hành. Các lệnh `apply`, `create`, `delete` thay đổi cluster. Các lệnh bên dưới **không in giá trị secret** nếu dùng đúng như mô tả.

### Bước 1 — Kiểm tra context, namespace và CRD (chỉ đọc)

```bash
kubectl config current-context
kubectl get namespace secrets-lab
kubectl api-resources --api-group=secrets-store.csi.x-k8s.io
kubectl api-resources --api-group=external-secrets.io
kubectl get csidrivers
```

Kỳ vọng tùy theo mô hình được nền tảng hỗ trợ:

- CSI: có CRD `secretproviderclasses` và CSI driver tên `secrets-store.csi.k8s.io`, đồng thời có **provider** tương ứng chạy trên node.
- ESO: có CRD `externalsecrets`, `secretstores` và có thể `clustersecretstores`, controller ESO đang hoạt động.
- Nếu chỉ thấy CRD nhưng controller/provider không chạy, manifest có thể được API chấp nhận mà **không có ai reconcile**. Cần đội platform kiểm tra deployment/daemonset cài đặt và health của chúng.

Kiểm tra schema hiện tại trước khi copy ví dụ:

```bash
kubectl explain secretproviderclass.spec --api-version=secrets-store.csi.x-k8s.io/v1
kubectl explain externalsecret.spec --api-version=external-secrets.io/v1
kubectl explain secretstore.spec --api-version=external-secrets.io/v1
```

Nếu CRD/version khác, `kubectl explain` có thể báo không tìm thấy resource/version; **đừng cố apply YAML không tương thích**. Tra version từ `kubectl api-resources`/CRD và tài liệu bản ESO/CSI đã cài.

### Bước 2 — Xác minh quyền mà không đọc nội dung

```bash
kubectl auth can-i create secretproviderclasses.secrets-store.csi.x-k8s.io -n secrets-lab
kubectl auth can-i create externalsecrets.external-secrets.io -n secrets-lab
kubectl auth can-i create pods -n secrets-lab
kubectl auth can-i get secrets -n secrets-lab
```

Quyền `get secrets` có thể tiết lộ **secret bytes**, nên chỉ cấp cho người thực sự cần. Người học **không cần** quyền này để hiểu cơ chế CSI trực tiếp. Có `kubectl auth can-i ... --as=...` để mô phỏng danh tính khác trong một số hoàn cảnh nhưng việc impersonate cần quyền riêng; đừng giả định quyền được cấp.

### Bước 3 — Kiểm tra manifest trước khi ghi

Với **CSI** khi đã có provider/identity hợp lệ, chuẩn bị `secret-provider.yaml` và `pod-csi-demo.yaml` ở phần 4. Với **ESO**, chuẩn bị `external-secret-demo.yaml` ở phần 5. Không bắt buộc triển khai cả hai mô hình cùng lúc.

```bash
# Không ghi object lên cluster:
kubectl apply --dry-run=server -f secret-provider.yaml
kubectl apply --dry-run=server -f pod-csi-demo.yaml

# Hoặc kiểm tra mô hình ESO:
kubectl apply --dry-run=server -f external-secret-demo.yaml
```

Server-side dry-run cần namespace tồn tại, quyền RBAC và admission webhook tương thích; có thể từ chối dù cú pháp YAML đúng. Dry-run thành công **không xác nhận** token IAM, network hoặc provider ngoài sẽ trả giá trị thật.

### Bước 4 — Chỉ áp dụng ở lab đã được cấp quyền

Khi team platform xác nhận secret lab, provider, IAM/OIDC và namespace:

```bash
# Mô hình CSI: tạo class trước rồi tạo Pod sử dụng volume.
kubectl apply -f secret-provider.yaml
kubectl apply -f pod-csi-demo.yaml

# Chỉ đọc trạng thái, không in secret value:
kubectl get secretproviderclass -n secrets-lab
kubectl describe pod csi-demo -n secrets-lab
kubectl get pod csi-demo -n secrets-lab -o wide
kubectl logs pod/csi-demo -n secrets-lab
```

Pod ví dụ chỉ in dòng `External credential file mounted` khi file tồn tại/không rỗng; nó **không in nội dung**. Không dùng ví dụ trên để kiểm tra provider thật trên production.

Nếu chọn **ESO** thay vì CSI:

```bash
# Mô hình ESO: chỉ khi ServiceAccount/auth của store đã được cấu hình.
kubectl apply -f external-secret-demo.yaml

# Quan sát trạng thái controller và metadata target:
kubectl get secretstore -n secrets-lab
kubectl get externalsecret -n secrets-lab
kubectl describe externalsecret demo-token -n secrets-lab
kubectl get secret demo-api-token -n secrets-lab
```

`kubectl get secret demo-api-token` mặc định chỉ hiện tên, loại, số key và tuổi, **không in bytes**. **Không thêm `-o yaml` hoặc `-o json`** cho Secret khi không có mục đích/ủy quyền cụ thể vì hai định dạng đó có thể chứa `data` base64 của bí mật. `kubectl describe externalsecret` hoặc events đôi khi tiết lộ tên/đường dẫn key ngoài hoặc metadata nhạy cảm; xử lý output như dữ liệu nội bộ.

### Bước 5 — Kiểm tra chuỗi rotation trong môi trường giả lập

1. Ghi lại **version ID** của secret lab tại kho ngoài, không sao chép value vào Git.
2. Yêu cầu platform đổi sang một version lab mới hoặc thực hiện qua quy trình được phép.
3. Với CSI, xác nhận tùy chọn rotation đang bật và provider hỗ trợ, quan sát Pod mount/status/metric theo hướng dẫn platform.
4. Với ESO, quan sát `ExternalSecret.status.conditions` và thời điểm refresh; Kubernetes Secret đích có thể được cập nhật dù Pod chưa restart.
5. Đối chiếu **ứng dụng có thực sự nạp credential mới** bằng tín hiệu version/health an toàn, không in giá trị.
6. Thu hồi credential cũ chỉ sau khi đã xác minh luồng dùng phiên bản mới; có phương án khôi phục nếu gặp lỗi.

**Đừng dùng cách thay credential production để làm bài tập.** Nếu không có hệ thống lab đầy đủ, dừng ở bước đọc CRD/YAML, phân tích quy trình và checklist; không tạo access key cloud tạm thời bằng tay để vượt qua rào cản platform.

## 10. Runbook chẩn đoán theo mô hình

### 10.1 CSI: Pod không mount được hoặc file không hiện ra

```bash
kubectl config current-context
kubectl get pod csi-demo -n secrets-lab -o wide
kubectl describe pod csi-demo -n secrets-lab
kubectl get secretproviderclass demo-external -n secrets-lab -o yaml
kubectl get events -n secrets-lab --sort-by=.metadata.creationTimestamp
```

Các bước tiếp theo:

1. **Có driver/provider không?** CRD tồn tại không đủ; Node CSI plugin và provider phải chạy khỏe.
2. **Đúng `SecretProviderClass`?** `volumeAttributes.secretProviderClass` khớp tên và namespace?
3. **Đúng provider parameters?** `provider: aws` và chuỗi `objects` có đúng phiên bản/provider đang cài?
4. **Identity hợp lệ?** ServiceAccount được federate/associate đúng role? Trust/OIDC/token audience, IAM policy đọc key và KMS decrypt nếu cần?
5. **Mạng/TLS?** Node/plugin có gọi được endpoint kho và DNS cần thiết? Không mở outbound rộng một cách tùy tiện.
6. **Object còn tồn tại?** Tên/ARN/version/alias/key đúng? Secret manager cho phép đọc version đó?
7. **Quyền file/app?** Container chạy non-root có đọc được file theo UID/GID/mode không? App có đang đọc đúng path?
8. **Rotation?** Driver/Helm option và provider hỗ trợ không? App có reload sau khi file mới được mount không?

Không dump CSI driver/provider log lên kênh công cộng mà chưa lọc vì có thể chứa thông tin cấu hình, đường dẫn key hoặc diagnostic nhạy cảm; **không bật logging secret bytes**.

### 10.2 ESO: ExternalSecret không Ready hoặc target Secret cũ

```bash
kubectl get secretstore,externalsecret -n secrets-lab
kubectl describe secretstore demo-store -n secrets-lab
kubectl describe externalsecret demo-token -n secrets-lab
kubectl get externalsecret demo-token -n secrets-lab -o yaml
kubectl get secret demo-api-token -n secrets-lab
```

Đối chiếu:

1. CRD/version ESO và controller có hoạt động? `external-secrets.io/v1` có đúng schema?
2. `spec.secretStoreRef` và `kind` có trỏ đúng store cùng namespace (hoặc ClusterSecretStore được phép) không?
3. Store authenticate được chưa? ServiceAccount/IAM role/trust, quyền read key/version và KMS decrypt?
4. `remoteRef.key`, `property`, decoding/version stage có đúng định dạng provider? Object có tồn tại?
5. Target Secret có bị policy/RBAC/admission từ chối khi ESO tạo hoặc cập nhật?
6. `refreshInterval/refreshPolicy` có làm dữ liệu chưa tới lượt refresh hay không?
7. Người khác/GitOps/operator có đồng thời sửa target Secret, tạo drift/tranh chấp ownership không?
8. App dùng Secret qua **env** hay **volume**? Nếu env/subPath, bản mới ở API **không tự đổi giá trị tiến trình**.

Cảnh báo: `kubectl get externalsecret -o yaml` thường bao gồm **tham chiếu** và metadata, không nhất thiết secret bytes, nhưng có thể lộ cấu trúc tên secret ngoài, policy và trạng thái nội bộ; chỉ truy vấn/ghi log trong phạm vi được cấp quyền.

### 10.3 Bảng triệu chứng tổng hợp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý phù hợp |
|---|---|---|
| `no matches for kind SecretProviderClass` | CRD CSI thiếu hoặc API version sai. | Nhờ platform kiểm tra cài CSI/CRD; không sửa Secret của app để “né” lỗi. |
| `driver name secrets-store.csi.k8s.io not found` | CSI driver chưa được đăng ký trên node. | Kiểm tra `CSIDriver`, CSI node plugin và rollout platform. |
| Pod `ContainerCreating`, event `FailedMount` | Provider error, IAM, key không tồn tại, DNS/TLS, không đúng class. | Đọc event đã lọc, xác minh identity/provider và backend object. |
| Pod chạy, app báo `permission denied` khi đọc file | File mode/UID/GID hoặc securityContext không tương thích. | Xem ownership/mode, nhóm truy cập, không mặc định chạy privileged/root. |
| CSI mount có file nhưng Kubernetes Secret không xuất hiện | Dùng **mount trực tiếp** không sync; hoặc sync chưa bật/chưa có consumer/quyền. | Chọn có cần target Secret không; kiểm tra `secretObjects` và lifecycle sync. |
| CSI file giữ secret cũ sau khi provider rotate | Rotation không bật/hỗ trợ, poll chưa diễn ra, app đọc cache/subPath. | Kiểm tra option, driver/provider, mount path và reload app. |
| `no matches for kind ExternalSecret` | ESO CRD thiếu hoặc `apiVersion` không được phục vụ. | Xác minh controller/CRD/version. |
| `ExternalSecret Ready=False` | Store auth, remote key, RBAC ghi Secret hoặc schema mapping sai. | `describe externalsecret/secretstore` và condition/events. |
| ESO đã cập nhật target nhưng app vẫn dùng password cũ | Env inject lúc start, `subPath` hoặc app chưa reload. | Cân nhắc rollout Pod/hot reload có kiểm soát, kiểm tra credential overlap. |
| ESO target Secret bị mất sau xóa ExternalSecret | Ownership/cleanup policy của controller tác động. | Kiểm tra `creationPolicy`/lifecycle; restore theo nguồn và runbook. |
| Pod restart hàng loạt khi rotate | Controller reloader/CI pipeline đã tự rollout; chưa có capacity/readiness. | Xác định automation, giới hạn tốc độ, giữ rollout an toàn. |
| Rollback image nhưng token mới vẫn được dùng | Secret object/volume/backend ngoài là state độc lập. | Đối chiếu phiên bản config/secret, không coi rollout undo là restore kho. |
| Secret ngoài hết hạn dù ESO/CSI báo khỏe | Refresh chưa tới app hoặc server-side token đã bị revoke. | Kiểm tra vòng đời credential end-to-end, log xác thực và metric. |

## 11. Thiết kế vận hành production an toàn

### 11.1 Identity và least privilege

- Mỗi workload/namespace/environment dùng danh tính riêng hoặc phạm vi role đủ hẹp.
- Quyền secret manager nên giới hạn **đúng resource path, version/stage cần thiết**, tránh wildcard nếu không bắt buộc.
- Role tin cậy ServiceAccount phải kiểm tra đúng cluster, namespace, tên service account, issuer/audience của OIDC hoặc ràng buộc federation tương ứng.
- Controller ESO có quyền tạo/sửa Secret theo nhu cầu; người được quyền sửa `ExternalSecret`/`SecretStore` cần được đánh giá vì có thể điều hướng secret từ kho vào một target Secret họ đọc được.
- Chặn việc một nhóm tự chọn role có quyền cao hơn bằng admission, policy, IAM và quy trình platform review.

### 11.2 Bảo vệ bản sao dữ liệu

Khi secret đi vào Kubernetes Secret:

- Bật/kiểm tra **encryption at rest** cho Secret/etcd theo khả năng cluster, quản lý KMS key và backup.
- Giới hạn `get/list/watch secrets` bằng RBAC; một người có quyền rộng trên Pod có thể tiếp cận dữ liệu qua volume/env.
- Kiểm soát backup/restore, hỗ trợ xóa bản sao theo retention và phản ứng incident.
- Không nhúng raw Secret trong manifests Git, Helm values, pipeline environment logs hoặc output của `kubectl get -o yaml`.
- Kiểm soát object `SecretStore`/`ExternalSecret`/`SecretProviderClass` bằng policy và review, vì chúng xác định **dữ liệu nào sẽ được truy xuất**.

Khi dùng CSI trực tiếp, giảm một bản sao trong Kubernetes API nhưng vẫn phải bảo vệ **node agent, volume file, service account, plugin privileges** và ứng dụng. Không nên tuyên bố CSI “bí mật tuyệt đối” hoặc ESO “không an toàn”; hai cách có ranh giới tin cậy khác nhau.

### 11.3 Quan sát mà không lộ dữ liệu

Theo dõi: số lần refresh thành công/thất bại, tuổi secret version, thời gian mount, tỷ lệ lỗi xác thực, số Pod không Ready, latency upstream và expiry horizon. Log nên chứa mã lỗi, component, namespace, resource name an toàn và version ID nếu được phép; **không** chứa secret bytes, Authorization header, password trong URL hay command line.

Nếu cần kiểm thử thông tin bí mật, dùng ứng dụng/lệnh kiểm thử tạo **kết quả boolean** (ví dụ xác thực thành công/thất bại với endpoint lab) thay vì in token. Hạn chế người có quyền `exec` và quyền đọc log của Pod nhạy cảm.

### 11.4 Độ sẵn sàng và thay đổi có thể phục hồi

- Không cắt quyền/thu hồi version cũ **trước** khi app đã áp dụng version mới và đo được lưu lượng khỏe.
- Với password DB, thiết kế dual credential hoặc cửa sổ chồng phiên bản khi backend hỗ trợ; không tùy tiện đổi một mật khẩu duy nhất rồi giả định mọi kết nối tự làm mới.
- Bảo đảm registry/provider và egress có SLO, circuit breaker hoặc caching theo mức độ an toàn dữ liệu.
- Đánh giá chiến lược rollout, `maxSurge/maxUnavailable`, readiness, graceful shutdown và autoscaling khi rotation gây tạo lại nhiều Pod.
- Có runbook xử lý trường hợp kho ngoài/ESO/CSI mất kết nối; xác định RTO/RPO và yêu cầu thời hạn token.

### 11.5 Các lựa chọn cần phối hợp giữa đội nền tảng và ứng dụng

| Nhóm | Trách nhiệm ví dụ |
|---|---|
| Security/IAM | Quản trị key/role, trust, rotation policy, audit, thu hồi credential bị lộ. |
| Platform/Kubernetes | Cài và nâng cấp CSI/ESO/CRD, Node/plugin security, RBAC/admission, mạng/TLS, metrics/alerts. |
| Application | Đọc secret từ path/Secret đúng, reload/rollout, idempotent reconnect, health check, tránh log token. |
| SRE/On-call | Theo dõi expire/reconcile/mount, xử lý incident, rollback/rotate theo runbook và kiểm tra phụ thuộc. |
| CI/CD/GitOps | Quản lý **tham chiếu và policy** ở dạng khai báo, không giữ raw secret trong source code. |

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

**Bối cảnh:** Nhóm Commerce vận hành API trên Kubernetes. Token thanh toán nằm trong một kho secrets bên ngoài. Các ứng dụng khác nhau cần tiêu thụ token theo hai cách: một dịch vụ hiện đại đọc file và reload được; một ứng dụng cũ chỉ biết `secretKeyRef`. Việc xoay vòng token phải tránh gián đoạn dịch vụ, và môi trường dev không được đọc token prod.

### 12.1 Bài tập thiết kế

1. Chọn mô hình cho dịch vụ đọc file và ứng dụng cũ. So sánh **CSI mount trực tiếp** với **ESO tạo Kubernetes Secret**; chỉ ra khi nào CSI `syncSecret` có thể là phương án thay thế.
2. Vẽ đường đi từ `workload ServiceAccount` tới kho ngoài, sau đó tới app. Xác định identity nào cần quyền read key và controller/node nào cần quyền API.
3. Đề xuất phân tách IAM role, namespace, SecretStore/SecretProviderClass và RBAC giữa `commerce-dev` và `commerce-prod`.
4. Với CSI, trình bày vai trò của `SecretProviderClass.spec.provider`, `parameters.objects`, `volumeAttributes.secretProviderClass` và `volumeMounts`.
5. Với ESO, trình bày vai trò của `SecretStore`, `ExternalSecret.spec.data[].remoteRef.key`, `target.name` và Kubernetes Secret `data`.
6. Token đã đổi tại kho ngoài nhưng app `secretKeyRef` vẫn dùng giá trị cũ: xác định lớp cần xử lý, lệnh kiểm tra an toàn và biện pháp rollout.
7. Nếu CSI Pod đang chạy nhưng file không đổi sau rotation, cần kiểm tra những thành phần nào trước khi sửa app?
8. Nếu ESO ngừng reconcile trong 30 phút, app có thể vẫn hoạt động không? Khi nào credential sẽ hết hiệu lực?
9. Thiết kế trình tự rotation với **overlap**, xác minh request mới, thu hồi token cũ và phương án rollback.
10. Giải thích tại sao không được dùng `kubectl get secret -o yaml` rồi gửi output lên ticket như bằng chứng đã sync thành công.

### 12.2 Câu hỏi ôn tập

1. Vì sao base64 trong Kubernetes Secret không phải mã hóa bảo mật?
2. CSI mount trực tiếp có bắt buộc phải tạo Kubernetes Secret không?
3. Điều kiện nào để một Pod mount được SecretProviderClass dùng AWS provider?
4. Vì sao quyền đọc một Kubernetes Secret không mặc nhiên cho phép truy cập secret ngoài qua CSI?
5. ESO `ExternalSecret` có thể tạo Kubernetes Secret khi không có Pod tiêu thụ không?
6. Vì sao ESO refresh thành công nhưng env của container đang chạy vẫn là token cũ?
7. Thế nào là khác biệt giữa `refreshInterval` và `rollout restart`?
8. Khi dùng CSI `secretObjects`, điều gì thay đổi trong mô hình bảo mật dữ liệu?
9. Vì sao `subPath` là lựa chọn cần cân nhắc với credential được rotate?
10. Khi SecretProviderClass sai namespace, Pod có thể gặp loại lỗi gì?
11. Vì sao Kubernetes CRD `external-secrets.io/v1` cần được kiểm tra theo version cài thực tế?
12. Cần làm gì khi một token ngoài bị lộ, ngoài việc tạo Pod mới?
13. Vì sao một `ClusterSecretStore` cần rào chắn namespace/identity chặt hơn một SecretStore riêng?
14. Cần phân biệt những tín hiệu nào để kết luận **ứng dụng** đã sử dụng credential mới?
15. Vì sao không nên coi Secret sync CSI và ESO như hai controller cùng quản lý một target Secret nếu chưa thiết kế ownership?

**Gợi ý đáp án:** (1) Base64 có thể giải mã, không phải encryption. (2) Không, CSI có thể chỉ mount file. (3) Driver/provider cài, class cùng namespace, identity/IAM, key và mạng hợp lệ. (4) Quyền backend ngoài là IAM/ACL riêng. (5) Có, controller ESO reconcile target độc lập với Pod. (6) Env inject tại lúc tạo container. (7) Refresh cập nhật target/volume theo tầng; rollout thay Pod để app nhận config mới. (8) Thêm bản sao trong API/etcd và mở rộng RBAC/backup threat model. (9) Bind mount subPath không live update. (10) Pod mount lỗi/FailedMount. (11) CRD có version/schema theo bản cài; manifest sai bị từ chối. (12) Revoke/rotate tại hệ thống xác thực, kiểm tra logs/cache/bản sao và audit. (13) Phạm vi nhiều namespace tăng blast radius. (14) Version tại kho, reconcile, volume/Secret, app reload, request thực. (15) Tranh chấp cập nhật, lifecycle/xóa và rủi ro ghi đè.

## Tài liệu tham khảo

- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret object, RBAC, lifecycle và giới hạn bảo mật.
- [Kubernetes: Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — giảm lộ dữ liệu, mã hóa, quyền.
- [Kubernetes: Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — tiêu thụ Secret từ Pod.
- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — `SecretProviderClass`, mount, provider và tính năng sync/rotation theo bản cài.
- [External Secrets Operator](https://external-secrets.io/latest/) — `SecretStore`, `ExternalSecret`, provider authentication, refresh policy.
- [Kubernetes: Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — CSI volume, projected volume và `subPath`.

## Kết luận

Tích hợp kho bí mật bên ngoài không chỉ là “đọc một chuỗi từ Vault/cloud”. Cần chọn đúng **đường tiêu thụ** và **ranh giới bảo mật**: **Secrets Store CSI Driver** phù hợp khi ứng dụng nhận file trực tiếp và muốn tránh bản sao Kubernetes Secret; **External Secrets Operator** phù hợp khi workload cần Kubernetes Secret chuẩn, còn CSI `syncSecret` là phương án mở rộng có điều kiện. Với cả hai cách, phải thiết kế identity/least privilege, quyền đọc key ngoài, trạng thái controller/provider, độ trễ refresh, reload của ứng dụng, khả năng dự phòng và kiểm tra rotation **không in secret bytes**. Chỉ khi credential mới được **ứng dụng sử dụng thành công**, hệ thống ngoài chấp nhận nó và bản cũ được thu hồi đúng cách mới có thể coi vòng xoay bí mật hoàn tất an toàn.
