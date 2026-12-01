# Lựa chọn External Secrets, Sealed Secrets hoặc giải mã có kiểm soát

Trong GitOps, Git lưu trạng thái mong muốn của ứng dụng, nhưng không nhất thiết phải chứa giá trị bí mật. Một bản tham chiếu tới secret manager, một SealedSecret mã hóa cho cluster đích và một file SOPS được giải mã khi render có thể cùng tạo ra Kubernetes Secret, nhưng đưa quyền giải mã tới những nơi khác nhau.

Bài này giúp chọn cách quản lý bí mật cho ứng dụng do Argo CD phân phối. Ta đánh giá nơi giữ plaintext, danh tính được lấy/giải mã, cách cập nhật tới workload và khả năng khôi phục. Các ví dụ dùng dữ liệu lab vô hại; giá trị production phải đi qua cơ chế cấp phát/rotation và quyền truy cập của hệ thống.

## 1. Bắt đầu từ ranh giới bảo mật

Kubernetes Secret dùng trường `data` mã hóa base64 để biểu diễn byte; base64 không phải cơ chế mã hóa bảo mật. Đưa Secret YAML có password base64 vào Git vẫn đưa một dạng có thể khôi phục trực tiếp của password vào lịch sử repository. `stringData` còn là plaintext ngay trong YAML. Xem [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Với mỗi bí mật, trả lời năm câu hỏi:

1. Nơi nào là nguồn giá trị chính thức: secret manager, ciphertext trong Git hay hệ thống phát hành credential?
2. Ai được thay giá trị và ai được thay tham chiếu/chính sách lấy nó?
3. Plaintext xuất hiện ở tiến trình, cluster, cache, log và bản sao lưu nào?
4. Khi nguồn đổi, controller nào cập nhật Kubernetes Secret và ứng dụng nhận giá trị mới bằng cách nào?
5. Khi mất cluster/key/identity/provider hoặc credential bị lộ, ai khôi phục và thu hồi được?

“Không có plaintext trong Git” là một thuộc tính cần thiết của nhiều thiết kế, chưa đủ để kết luận bí mật được bảo vệ. Người được tạo workload trong namespace có thể khiến Pod sử dụng secret mà họ không được đọc trực tiếp qua API nếu các quyền/policy khác cho phép. Quyền exec, debug, thay image và sửa Pod cũng phải nằm trong đánh giá.

## 2. Ba cách đặt nơi giải mã/lấy bí mật

```mermaid
flowchart TB
    G[Git: cấu hình được review] --> E[ExternalSecret tham chiếu nguồn ngoài]
    G --> S[SealedSecret chứa ciphertext]
    G --> C[File mã hóa cho pipeline giải mã]
    E --> O[ESO ở cluster đích]
    M[Secret manager và danh tính được giới hạn] --> O
    S --> B[Sealed Secrets controller ở cluster đích]
    C --> P[CMP hoặc pipeline được cấp quyền giải mã]
    P --> A[Manifest Secret đi qua Argo CD]
    O --> K[Kubernetes Secret]
    B --> K
    A --> K
    K --> W[Workload sử dụng theo hợp đồng reload]
```

Argo CD hiện khuyến nghị mô hình quản lý secret ở cluster đích. Nếu chèn plaintext trong bước sinh manifest, plaintext cũng đi vào luồng/cache manifest của Argo CD; tài liệu nêu Redis và repo-server là các điểm cần bảo vệ. Xem [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

Đây là định hướng chọn kiến trúc: nếu cần Argo CD không giữ khóa giải mã và không render giá trị bí mật, ưu tiên đánh giá External Secrets hoặc Sealed Secrets trước. Một tổ chức đã có pipeline giải mã được vận hành tốt vẫn có thể chọn hướng đó sau khi xác định rõ trust boundary và biện pháp kiểm soát.

## 3. Ma trận lựa chọn

| Tiêu chí | External Secrets Operator | Sealed Secrets | Giải mã có kiểm soát, ví dụ SOPS qua CMP |
| --- | --- | --- | --- |
| Git chứa gì? | Tham chiếu, ánh xạ key và policy | Ciphertext và metadata của SealedSecret | File mã hóa cùng metadata/recipient policy |
| Nguồn giá trị chính | Secret manager/provider | Ciphertext được người/quy trình seal | Ciphertext; khả năng giải mã phụ thuộc key/KMS/identity |
| Thành phần lấy/giải mã | ESO tại cluster đích | Sealed Secrets controller | Tiến trình giải mã trong pipeline/CMP |
| Argo CD cần khóa/credential đọc giá trị không? | Không cần cho riêng việc sync tham chiếu | Không cần private sealing key | Tiến trình render được tích hợp phải có khả năng giải mã |
| Rotation từ nguồn ngoài | Phù hợp khi provider/policy hỗ trợ | Thường cần tạo ciphertext mới và cập nhật Git | Cần cập nhật dữ liệu mã hóa và đưa qua pipeline; phụ thuộc cách tích hợp |
| Liên kết với cluster | Qua identity, store và policy ở đích | Qua private key tương ứng và scope mã hóa | Qua recipient/KMS/identity được cấp cho nơi giải mã |
| Dependency mới | Provider, identity, ESO và kết nối | Controller, private keys và quy trình seal | Tool/plugin, key/KMS, runtime render và luồng plaintext |
| Bài toán khôi phục chính | Provider dữ liệu/version và identity/policy | Khóa phù hợp ciphertext hoặc cấp lại credential | Khóa/quyền KMS, ciphertext và plugin/runtime |

Các lựa chọn theo tình huống:

- Đã có secret manager, cần audit tập trung và rotation độc lập với commit ứng dụng: bắt đầu với External Secrets.
- Muốn lưu ciphertext khai báo trong Git, số secret vừa phải và có quy trình quản lý/khôi phục sealing key: cân nhắc Sealed Secrets.
- Đã chuẩn hóa SOPS/KMS hoặc định dạng bí mật mã hóa cần tích hợp vào render: đánh giá pipeline giải mã sau khi chấp nhận và giới hạn nơi plaintext đi qua.
- Không muốn tạo Kubernetes Secret: cần đánh giá cơ chế khác như workload identity truy cập trực tiếp hoặc CSI tương ứng; ba ví dụ trong bài không tự đáp ứng yêu cầu đó.

Không cần dùng một công cụ cho mọi loại credential. Có thể dùng ESO cho credential ứng dụng và Sealed Secrets cho một số bootstrap secret, nhưng mỗi target Secret/field phải có chủ sở hữu rõ ràng. Không để hai controller cùng đối soát một target chỉ vì cả hai đều “quản lý secret”.

## 4. External Secrets: Git khai báo tham chiếu, provider giữ giá trị

### 4.1. Mô hình tài nguyên và quyền

ESO dùng ExternalSecret để mô tả dữ liệu cần lấy và cách tạo Secret. SecretStore mô tả kết nối/xác thực trong namespace; ClusterSecretStore có phạm vi cluster và cần policy sử dụng phù hợp. Tổng quan tại [ESO resource model](https://external-secrets.io/latest/introduction/overview/).

Một tham chiếu không chứa password vẫn là một quyết định quyền: nếu người sửa Git đổi `remoteRef.key` từ credential lab sang credential nhạy cảm khác mà identity của store đọc được, họ có thể làm giá trị đó xuất hiện tại target. Vì vậy phải giới hạn cả provider identity và quyền sửa ExternalSecret/Store/workload.

Các lớp cần khớp:

| Lớp | Ví dụ điều kiện cần |
| --- | --- |
| Git review | Chỉ nhóm được phép thay remote key/property/version hoặc target |
| Kubernetes RBAC/admission | Ai tạo/sửa ExternalSecret, chọn store và tạo workload tiêu thụ |
| Store | Provider/endpoint đúng, trust đúng, không cho tenant tùy ý đổi identity |
| Provider policy | Identity chỉ đọc secret/version thuộc phạm vi cần thiết |
| Controller | Phạm vi namespace và quyền Kubernetes được kiểm soát |
| Runtime | Pod/ứng dụng chỉ nhận key cần dùng và không xuất giá trị ra log |

Dùng SecretStore namespaced không tự làm cloud identity chỉ đọc được secret cùng tên namespace. Đó là hai miền quyền khác nhau. Với ClusterSecretStore, điều kiện namespace và quyền thay label namespace cũng phải được quản trị. Xem [ESO Security Best Practices](https://external-secrets.io/latest/guides/security-best-practices/).

### 4.2. Ví dụ ExternalSecret hiện hành

Ví dụ dưới dùng API `external-secrets.io/v1` theo tài liệu hiện hành. Kiểm tra controller/CRD đã cài; không chỉ sửa apiVersion của manifest cũ để bỏ qua khác biệt schema.

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: app-runtime
  namespace: secret-choice-lab
spec:
  refreshPolicy: Periodic
  refreshInterval: 5m
  secretStoreRef:
    name: lab-secret-store
    kind: SecretStore
  target:
    name: app-runtime
    creationPolicy: Owner
    deletionPolicy: Retain
    template:
      type: Opaque
  data:
    - secretKey: token
      remoteRef:
        key: learning/argo-cd/secret-choice-lab
        property: token
```

Điều kiện của ví dụ: nền tảng đã tạo `lab-secret-store` trong đúng namespace, provider có object tại key trên với property token và identity của store được đọc đúng phạm vi đó. Tên key/property là minh họa hợp đồng, không phải cấu hình provider dùng được ở mọi hệ thống. Kiểu auth/endpoint/identity phải theo provider cụ thể; xem [SecretStore API](https://external-secrets.io/latest/api/secretstore/).

`data` ánh xạ chính xác một key, giúp thấy rõ thứ được lấy. Nếu dùng dataFrom, wildcard hoặc template, phải review toàn bộ tập dữ liệu sẽ thành target, tránh nhập thêm credential không cần thiết.

`Periodic` cho phép controller kiểm tra theo interval; `OnChange` và `CreatedOnce` có hành vi khác. Đối chiếu [ExternalSecret refresh policies](https://external-secrets.io/latest/api/externalsecret/#update-behavior-with-3-different-refresh-policies) với phiên bản thực. Không coi refreshInterval là SLA tổng thể từ provider tới tiến trình ứng dụng.

### 4.3. Lifecycle không chỉ có một nút Retain

Trong ví dụ, `creationPolicy: Owner` gắn ownership từ ExternalSecret tới target Secret. `deletionPolicy: Retain` nói về trường hợp dữ liệu bị xóa ở provider; nó không phải lệnh giữ Secret bất kể ai xóa ExternalSecret hoặc namespace.

Nếu Argo CD prune ExternalSecret có ownerReference tới Secret, Kubernetes garbage collection có thể xóa Secret phụ thuộc. Muốn giữ target khi bỏ ExternalSecret cần thiết kế creation policy/ownership khác và kế hoạch dọn dữ liệu còn lại. Không sửa policy chỉ để “hết lỗi” mà bỏ qua người sẽ quản lý target sau đó.

Tránh hai hiểu nhầm khác:

- Orphan không đồng nghĩa ngừng cập nhật dữ liệu: controller vẫn có thể ghi theo refresh policy.
- CreatedOnce không đảm bảo một giá trị được sinh sẽ tồn tại qua mọi lần xóa/tạo lại ExternalSecret. Một object mới có trạng thái reconcile mới; đặc biệt cần thận trọng với generator tạo mật khẩu bootstrap.

Các tương tác thay đổi theo API/phiên bản; xem [ESO ownership và deletion policy](https://external-secrets.io/latest/guides/ownership-deletion-policy/). Trước adoption một Secret đã có, kiểm tra ownerReferences và nguồn đang ghi, không cho controller tiếp quản mù quáng.

### 4.4. Đồng bộ Argo CD và đồng bộ ESO là hai vòng khác nhau

Argo CD có thể Synced vì ExternalSecret trong cluster khớp Git, trong khi ESO không lấy được credential hoặc target Secret vẫn chưa tồn tại. Ngược lại, provider có thể đổi giá trị và ESO cập nhật target dù Git SHA không đổi.

Sync window hoặc manual sync của Application không tự dừng refresh Periodic của ESO. Nếu quy trình phát hành yêu cầu mỗi phiên bản credential được duyệt, phải thiết kế version pin/provider policy hoặc cơ chế promotion phù hợp, thay vì chỉ dựa vào Argo CD sync policy. Cú pháp version và ý nghĩa “current” khác nhau theo provider.

## 5. Sealed Secrets: mã hóa cho controller đích

### 5.1. Public certificate không phải private key

Người tạo ciphertext dùng public certificate; controller giữ private key để tạo Kubernetes Secret. Public certificate có thể phân phối cho người seal, nhưng phải xác thực nó thuộc controller/cluster mong muốn. Mã hóa bằng certificate sai có thể làm app không khởi động hoặc gửi dữ liệu tới bên có private key ngoài ý định.

Ciphertext trong Git không cần Argo CD giải mã khi dùng mô hình này. Argo CD apply SealedSecret; controller ở đích tạo Secret. Tài liệu chính thức tại [Sealed Secrets](https://github.com/bitnami/sealed-secrets).

Scope cần chọn cùng tên/namespace cuối cùng:

| Scope | Ràng buộc khi unseal | Khi nào cần thận trọng |
| --- | --- | --- |
| strict, mặc định | Gắn với name và namespace | Đổi tên/namespace qua Helm/Kustomize sau khi seal có thể làm không giải mã được |
| namespace-wide | Cho phép đổi tên trong namespace đó | Mở rộng khả năng tái sử dụng ciphertext trong cùng namespace |
| cluster-wide | Không ràng name/namespace theo strict | Mở rộng phạm vi phát lại; vẫn phụ thuộc private key phù hợp |

Cluster-wide không có nghĩa mọi cluster tự giải mã được. Nó nói về scope của ciphertext đối với controller/key đang dùng. Dùng strict khi không có nhu cầu mở rộng rõ ràng; tạo ciphertext riêng cho từng đích khi cần.

### 5.2. Hình dạng manifest để review

```yaml
apiVersion: bitnami.com/v1alpha1
kind: SealedSecret
metadata:
  name: app-runtime
  namespace: secret-choice-lab
spec:
  encryptedData:
    token: CIPHERTEXT_DO_KUBESEAL_SINH_RA
  template:
    metadata:
      name: app-runtime
      namespace: secret-choice-lab
    type: Opaque
```

Đây chỉ là hình dạng, placeholder không phải ciphertext hợp lệ. Sinh manifest bằng kubeseal tương thích thay vì tự viết một chuỗi base64. Review metadata/template và mọi trường phụ; tên kind SealedSecret không tự chứng minh toàn bộ file không còn plaintext ngoài vùng encryptedData.

Dù không giải mã được ciphertext đã đọc, người có public certificate vẫn có thể seal giá trị do họ chọn. Mã hóa bảo vệ bí mật trên đường lưu trữ, không thay thế quyền ai được thay credential ứng dụng. Git review/admission/RBAC phải quyết định ai được apply đề xuất.

### 5.3. Đổi key và đổi password là hai công việc

Sealing key mới không tự đổi password/token mà dịch vụ đang sử dụng. Re-encrypt một SealedSecret cũng có thể chỉ thay ciphertext/khóa bọc trong khi plaintext giữ nguyên.

Khóa cũ có thể còn cần để đọc ciphertext trong Git và bản sao lưu. Nếu private key bị lộ, xem toàn bộ ciphertext từng mã hóa bằng key đó là có nguy cơ bị đọc; đổi key nhưng giữ credential cũ không thu hồi khả năng đăng nhập đã lộ. Cần quy trình phát hành credential mới, seal bằng key được tin cậy và thu hồi giá trị cũ.

Khôi phục cần private key phù hợp hoặc khả năng cấp lại credential từ nguồn chính thức. Public certificate cùng repository ciphertext không đủ để phục hồi plaintext. Backup key phải ở kho được kiểm soát riêng, cập nhật theo key lifecycle và được diễn tập phục hồi; không commit backup private key vào cùng Git repo.

## 6. Giải mã có kiểm soát: SOPS và điểm plaintext xuất hiện

### 6.1. SOPS là công cụ, không phải tính năng giải mã mặc định của Argo CD

SOPS hỗ trợ file mã hóa với recipient/key backend như age hoặc KMS. Argo CD không tự giải mã mọi file có hậu tố `.enc.yaml`; cần integration cụ thể như CMP/renderer đã được nền tảng cấu hình. Không apply trực tiếp file SOPS chứa ENC vào Kubernetes rồi kỳ vọng cluster tự đổi thành secret gốc.

Một policy tạo file có thể định nghĩa recipient và chỉ mã hóa data/stringData:

```yaml
creation_rules:
  - path_regex: '^apps/secret-choice/sops/secret[.]enc[.]yaml$'
    encrypted_regex: '^(data|stringData)$'
    age: age1_RECIPIENT_CONG_KHAI_DA_DUOC_XAC_THUC
```

Thay recipient bằng giá trị thật của môi trường đã thiết kế. File `.sops.yaml` là policy mã hóa, không chứa private identity. Metadata/name/namespace và tên key có thể vẫn lộ theo cấu hình lựa chọn vùng mã hóa. Bảo vệ cả metadata nếu phân loại dữ liệu yêu cầu điều đó.

Người được phép có thể dùng `sops edit` để sửa file mã hóa qua editor được kiểm soát; editor/temporary files vẫn là điểm plaintext. Xem [SOPS First steps](https://getsops.io/docs/usage/first-steps/) và [Common operations](https://getsops.io/docs/usage/common-operations/). Không dùng decrypt in-place trong checkout Git có theo dõi rồi để file plaintext nằm lại chờ git add.

### 6.2. Hợp đồng generate tối thiểu

Nếu đã chọn giải mã tại CMP, ví dụ hợp đồng plugin cho một Application chỉ sinh Secret từ `secret.enc.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: controlled-sops-secret
spec:
  generate:
    command:
      - sops
      - decrypt
      - --input-type
      - yaml
      - --output-type
      - yaml
      - secret.enc.yaml
  preserveFileMode: false
  provideGitCreds: false
```

Đây là cấu hình plugin do nền tảng đặt trong sidecar CMP, không phải CRD để kubectl apply vào workload namespace. Nó chỉ minh họa entrypoint generate; chưa phải manifest cài sidecar, cấp KMS identity, trust/network policy hay cấu hình Application hoàn chỉnh. Xem [Argo CD Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Generate phải trả manifest hợp lệ trên stdout và trả lỗi khi giải mã lỗi. Không thêm lệnh echo/debug plaintext; không chuyển lỗi giải mã thành output rỗng “thành công”. Nếu generator trả rỗng mà hệ thống hiểu là desired inventory rỗng, rủi ro còn liên quan prune chứ không chỉ thiếu Secret.

Dùng entrypoint/tool được đóng gói và pin trong image plugin do nền tảng kiểm soát. Không cho repository tùy ý chọn shell command, tự tải binary khi render hoặc chèn tham số không kiểm tra vào câu lệnh có quyền decrypt. Plugin discovery chỉ chọn renderer, không tạo ra sandbox giữa các tenant.

### 6.3. Kiểm soát không dừng ở việc giữ key ngoài Git

Nơi giải mã có thể đọc ciphertext và sử dụng key/KMS. Khi kết quả là manifest Secret, Argo CD tiếp nhận plaintext cần thiết để apply. Vì vậy cần xem quyền truy cập repo-server/Redis, dump/backup, artifact CI, API/UI phù hợp và log của plugin như một phần luồng dữ liệu bí mật.

Biện pháp theo thiết kế có thể gồm: tách Argo CD/renderer theo miền tin cậy, identity giải mã theo môi trường/key, giới hạn egress và quyền exec, không chia sẻ tmp giữa repo-server và sidecar, bảo vệ cache/backup và chỉ xuất dữ liệu chẩn đoán đã loại secret. Chúng giảm phạm vi rủi ro; không làm plaintext chưa từng xuất hiện.

Không cache decrypted file vào một thư mục chung rồi dùng lại giữa các app. Không cấp một private age key toàn tổ chức cho sidecar nhận nguồn Git từ nhiều nhóm không cùng miền tin cậy. AppProject hoặc tên plugin không tự cắt quyền KMS của tiến trình đang chạy.

## 7. Chọn theo yêu cầu vận hành, không chỉ độ tiện của YAML

Một quyết định có thể được ghi gọn như sau:

```text
Ứng dụng/môi trường: payments / production
Nguồn giá trị: secret manager do nhóm identity quản lý
Cách phân phối: ExternalSecret qua store đã giới hạn
Bí mật trong Git: chỉ remote reference và policy
Chủ sở hữu quyền provider/store: nhóm nền tảng
Chủ sở hữu ánh xạ và workload: nhóm dịch vụ qua PR
Cách rollout khi rotation: cơ chế reload đã kiểm thử, có cửa sổ credential chồng lấp
Khôi phục: phục hồi identity/policy/provider rồi kiểm chứng ESO và dịch vụ
```

Đây là ví dụ quyết định, không phải yêu cầu dùng ESO cho mọi hệ thống. Với Sealed Secrets, thay nguồn giá trị/ciphertext và mô tả private key backup/restore. Với CMP, phải thêm nơi giải mã, quyền key/KMS và các bản sao plaintext sinh ra.

Tình huống cần từ chối một lựa chọn dù demo chạy được:

| Tình huống | Vấn đề còn thiếu |
| --- | --- |
| SealedSecret hoạt động nhưng không có người giữ backup key hoặc cách cấp lại credential | Không có đường phục hồi khi mất cluster/key |
| ESO đọc được mọi secret production qua một identity dùng cho tenant lab | Ranh giới provider không khớp quyền của người sửa reference |
| CMP giải mã được nhưng repository tùy ý cung cấp script thực thi | Người sửa nguồn có thể dùng quyền decrypt của renderer |
| Git không có secret nhưng CI lưu manifest giải mã làm artifact công khai | Plaintext đã đi sang vùng tin cậy khác |
| Secret xoay vòng nhưng process vẫn giữ credential cũ | Thiếu hợp đồng reload/chuyển credential |
| Revert Git được coi là đủ thu hồi credential đã lộ | Trạng thái tại dịch vụ cấp credential chưa được xử lý |

## 8. Lab: chọn một backend và xác nhận Secret được cấp ở đích

### 8.1. Phạm vi và điều kiện

Lab chạy một trong hai profile ESO hoặc Sealed Secrets trên namespace mới do bạn kiểm soát. Không chạy cả hai profile cùng ghi `app-runtime` và không chuyển backend trên target đang dùng mà chưa có kế hoạch bàn giao ownership.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Config repository | `https://git.example.com/lab/secret-choice.git` |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `lab-control` |
| Namespace workload | `secret-choice-lab` |
| Application/project | `secret-choice-lab` |
| Namespace Application | `argocd` |
| Target Secret/key | `app-runtime` / `token` |
| Dữ liệu thử | `LAB_ONLY_NOT_A_REAL_CREDENTIAL_V1` |

Nền tảng đã cài controller/CRD cho profile bạn chọn, có quyền tạo Secret trong namespace lab và có thông tin phiên bản. Với ESO, cần namespaced SecretStore/provider lab theo hợp đồng ở phần 4. Với Sealed Secrets, cần public certificate đã xác thực của controller lab. Không cài/nâng/xóa thành phần dùng chung để thử bài.

Kiểm tra namespace/tài nguyên cùng tên chưa thuộc ứng dụng khác. Nếu đã có tài nguyên, xác minh ownership trước, không xóa để làm sạch lab. Quản trị viên tạo namespace riêng và chuẩn bị provider/store hoặc certificate:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace secret-choice-lab
```

Cây nguồn dự kiến:

```text
secret-choice/
├── apps/secret-choice/
│   ├── eso/
│   │   └── external-secret.yaml
│   └── sealed/
│       └── sealedsecret.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

Application chỉ đọc một profile đã chọn. `consumer.yaml` sẽ được thêm vào đúng profile sau khi xác nhận target Secret đã sẵn sàng. Không để file plaintext input hoặc backup key nằm dưới các source path này.

### 8.2. Chuẩn bị profile ESO

Kiểm tra API đang phục vụ và schema tương ứng:

```powershell
kubectl --context gitops-lab get crd externalsecrets.external-secrets.io
kubectl --context gitops-lab explain externalsecrets.spec --api-version=external-secrets.io/v1
kubectl --context gitops-lab -n secret-choice-lab get secretstore lab-secret-store
```

Nền tảng tạo dữ liệu lab giả ở provider tại key `learning/argo-cd/secret-choice-lab`, property token và xác nhận identity chỉ đọc phạm vi lab. Không lấy một secret production làm dữ liệu thử quyền.

Lưu ExternalSecret đầy đủ ở phần 4 vào `apps/secret-choice/eso/external-secret.yaml`. Không tạo thêm manifest Kubernetes Secret có cùng target. Nếu schema không có v1, dùng API đúng bản đã xác nhận hoặc xử lý nâng cấp qua quy trình nền tảng; bài không yêu cầu sửa CRD dùng chung.

### 8.3. Chuẩn bị profile Sealed Secrets

Chỉ thực hiện phần này nếu đã chọn Sealed Secrets. Dùng public certificate được nền tảng cấp và đã xác thực đúng cluster/controller; ví dụ đường dẫn ngoài checkout:

```powershell
$certPath = 'C:/lab-public/sealed-secrets-lab.pem'
kubeseal --help
kubectl --context gitops-lab get crd sealedsecrets.bitnami.com
```

Sinh Secret JSON tạm trong bộ nhớ với dữ liệu giả. Lệnh kubectl bên dưới có dry-run client, không tạo Secret trong cluster:

```powershell
$rawSecret = kubectl --context gitops-lab -n secret-choice-lab create secret generic app-runtime --dry-run=client --from-literal=token=LAB_ONLY_NOT_A_REAL_CREDENTIAL_V1 -o json
if ($LASTEXITCODE -ne 0) { throw 'Cannot create the dummy input object' }

$rawSecret | kubeseal --cert $certPath --scope strict --format yaml --sealed-secret-file apps/secret-choice/sealed/sealedsecret.yaml
if ($LASTEXITCODE -ne 0) { throw 'Sealing failed; do not commit or apply incomplete output' }
$rawSecret = $null
```

`--from-literal` ở đây chỉ dùng chuỗi giả công khai. Với giá trị thật, không truyền secret qua command line/history; dùng luồng nhập được bảo vệ do nền tảng cung cấp. Gán biến về null không phải cam kết xóa mọi bản sao trong bộ nhớ.

Review file ciphertext sinh ra, name/namespace/template cuối cùng và scope strict. Nếu Helm/Kustomize sẽ đổi name/namespace, phải thống nhất đích trước khi seal; không đổi metadata sau đó để “tái sử dụng” ciphertext strict.

CLI có cờ validate để kiểm tra khả năng controller giải mã mà không in giá trị; nếu dùng, chỉ định kubeconfig/context và controller lab theo bản cài. Ví dụ với kubeconfig riêng chỉ chứa đích lab, thay đường dẫn/tên controller bằng thông tin thật:

```powershell
Get-Content -LiteralPath apps/secret-choice/sealed/sealedsecret.yaml -Raw | kubeseal --validate --kubeconfig C:/lab-access/gitops-lab-only.kubeconfig --controller-name sealed-secrets-controller --controller-namespace kube-system
if ($LASTEXITCODE -ne 0) { throw 'SealedSecret validation failed' }
```

Không lấy kubeconfig mặc định chưa kiểm tra để validate nhầm cluster. Các cờ input/output và validate được định nghĩa trong [kubeseal CLI](https://github.com/bitnami/sealed-secrets/blob/main/cmd/kubeseal/main.go). Validate thành công chưa chứng minh Secret đã được tạo, workload đọc được hoặc credential hợp lệ tại dịch vụ đích.

## 9. Argo CD chỉ apply tài nguyên của profile được chọn

### 9.1. Project giới hạn source, destination và kinds

Ví dụ `control/project.yaml` cho profile ESO:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: secret-choice-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/secret-choice.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: secret-choice-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: external-secrets.io
      kind: ExternalSecret
    - group: apps
      kind: Deployment
```

Nếu chọn Sealed Secrets, thay mục ExternalSecret bằng:

```yaml
- group: bitnami.com
  kind: SealedSecret
```

Không thêm cả hai chỉ để tránh lỗi chọn profile. SecretStore, controller, keys và provider identity thuộc cấu hình nền tảng riêng. Project này không cho workload source tạo chúng. Controller tạo target Secret bằng quyền của controller; AppProject không phải cơ chế giới hạn mọi API call của ESO/Sealed Secrets.

### 9.2. Application manual sync

`control/application.yaml` cho profile ESO:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: secret-choice-lab
  namespace: argocd
spec:
  project: secret-choice-lab
  source:
    repoURL: https://git.example.com/lab/secret-choice.git
    targetRevision: main
    path: apps/secret-choice/eso
  destination:
    server: https://kubernetes.default.svc
    namespace: secret-choice-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay Git URL ở cả Project/Application. Nếu chọn Sealed Secrets, đặt path `apps/secret-choice/sealed` ngay từ đầu. Cluster đích là cluster chứa Argo CD lab. Manual sync giúp quan sát từng bước; nó không dừng reconcile của backend sau khi CR đã được tạo.

Review/commit/push nguồn profile và control theo quy trình lab, rồi seed Project/Application:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get secret-choice-lab --refresh --argocd-context lab-control
```

Ở bước này profile chỉ có ExternalSecret hoặc SealedSecret, chưa có consumer. Xác minh repo/path/revision/destination và inventory chỉ có CR dự kiến. Không dùng lệnh xuất toàn bộ manifest khi một integration khác có thể đã giải mã Secret vào output.

Khi nguồn đúng, sync:

```powershell
argocd app sync secret-choice-lab --argocd-context lab-control
argocd app wait secret-choice-lab --sync --timeout 180 --argocd-context lab-control
```

App Synced chứng minh lớp khai báo đã được áp, chưa thay thế status của backend hoặc kiểm tra target. Nếu health assessment chưa hiểu CRD, không đổi mọi CR thành Healthy bằng một rule chung để vượt qua gate.

## 10. Xác minh chuỗi cung cấp mà không in giá trị

### 10.1. Kiểm tra backend và target

Với ESO:

```powershell
kubectl --context gitops-lab -n secret-choice-lab wait externalsecret/app-runtime --for=condition=Ready --timeout=180s
kubectl --context gitops-lab -n secret-choice-lab get externalsecret app-runtime -o jsonpath='{.status.conditions}'
kubectl --context gitops-lab -n secret-choice-lab get externalsecret app-runtime -o jsonpath='{.status.refreshTime}'
```

Đọc điều kiện/thời điểm gắn với lần cấu hình/refresh đang kiểm tra; một Ready cũ không tự xác nhận reference mới đã được xử lý. Nếu API có thêm observed-generation/version fields, đối chiếu theo schema thực; không bịa một field chung cho mọi controller.

Với Sealed Secrets:

```powershell
kubectl --context gitops-lab -n secret-choice-lab get sealedsecret app-runtime -o jsonpath='{.status.conditions}'
kubectl --context gitops-lab -n secret-choice-lab get sealedsecret app-runtime -o jsonpath='{.status.observedGeneration}'
```

Đối chiếu status với generation/name/namespace và tìm sự kiện/lỗi unseal trong phạm vi lab nếu cần. Không trích toàn bộ controller log chưa kiểm tra vào báo cáo.

Với tài khoản đã được phép get Secret, chỉ xuất metadata cần thiết:

```powershell
kubectl --context gitops-lab -n secret-choice-lab get secret app-runtime -o 'custom-columns=NAME:.metadata.name,TYPE:.type,RESOURCE_VERSION:.metadata.resourceVersion,OWNER_KIND:.metadata.ownerReferences[0].kind'
```

Việc chọn cột chỉ giới hạn output của CLI, không biến quyền get Secret thành quyền “chỉ đọc metadata” trong Kubernetes RBAC. Không cấp quyền đọc Secret rộng cho mọi người chỉ để họ chạy lệnh quan sát này; nền tảng có thể cung cấp bằng chứng trạng thái đã được giới hạn qua kênh khác.

Không dùng `-o yaml`, `-o json`, base64 decode, `printenv`, `cat` file mount hoặc hash của password ngắn làm bằng chứng chung. Ngay cả một giá trị băm cũng có thể giúp dò credential ít entropy. Ưu tiên condition, version ID không nhạy cảm, sự kiện được kiểm soát và kết quả chức năng.

### 10.2. Consumer chỉ xác nhận file được cấp

Chuẩn bị image lab đã được duyệt, ví dụ `registry.example.com/lab/secret-reader:1.0.0`, có `/bin/sh`, `test`, `sleep`, chạy được với UID/GID 10001 và đúng platform node. Thay bằng image thật có hợp đồng đó; bài không yêu cầu lấy image ngẫu nhiên từ Internet.

Thêm `consumer.yaml` vào đúng profile đã chọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-consumer
  namespace: secret-choice-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-consumer
  template:
    metadata:
      labels:
        app: secret-consumer
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: consumer
          image: registry.example.com/lab/secret-reader:1.0.0
          command:
            - /bin/sh
            - -c
            - while true; do sleep 30; done
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -r /run/app-secret/token && test -s /run/app-secret/token
            periodSeconds: 5
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: runtime-secret
              mountPath: /run/app-secret
              readOnly: true
      volumes:
        - name: runtime-secret
          secret:
            secretName: app-runtime
            defaultMode: 0440
            items:
              - key: token
                path: token
```

Probe chỉ kiểm tra file đọc được và không rỗng, không in/so sánh giá trị. Nó chứng minh đường cấp file hoạt động, chưa chứng minh token xác thực thành công với một dịch vụ bên ngoài. Với ứng dụng thật, cần test chức năng chỉ báo thành công/thất bại và được thiết kế không lộ credential.

Review/commit/push consumer rồi kiểm tra source/diff theo cách không xuất dữ liệu bí mật. Sync và theo dõi:

```powershell
argocd app get secret-choice-lab --refresh --argocd-context lab-control
argocd app sync secret-choice-lab --argocd-context lab-control
argocd app wait secret-choice-lab --sync --health --timeout 180 --argocd-context lab-control
kubectl --context gitops-lab -n secret-choice-lab rollout status deployment/secret-consumer --timeout=180s
kubectl --context gitops-lab -n secret-choice-lab get pods -l app=secret-consumer
```

Nếu health CR chưa được đánh giá phù hợp, kiểm tra riêng backend và Deployment theo bằng chứng đã nêu; không lấy một lần timeout chung làm bằng chứng secret value sai. Không thêm plaintext Secret vào Git để “sửa nhanh” Pod đang chờ volume.

## 11. Rotation phải đi tới tiến trình và nơi xác thực

Một rotation đầy đủ có thể cần các bước: cấp credential mới ở hệ thống nguồn, đưa tới Kubernetes Secret, làm tiến trình sử dụng giá trị mới, xác minh chức năng rồi thu hồi giá trị cũ. Với credential hỗ trợ chồng lấp, lập kế hoạch chuyển đổi trước khi thu hồi để tránh ngắt dịch vụ.

| Cách phân phối | Khi nào target có thể đổi? | Việc còn phải xử lý ở ứng dụng |
| --- | --- | --- |
| ESO Periodic | Khi controller refresh được dữ liệu mới theo policy | Reload/restart/chuyển connection theo hợp đồng |
| Sealed Secrets | Khi ciphertext mới được sync và unseal thành công | Nhận Secret mới, kiểm tra authentication |
| Giải mã khi render | Khi render lấy đúng dữ liệu và sync Secret thành công | Nhận Secret mới; tránh gộp rotation ngoài ý định vào release khác |

Secret dạng volume thường được cập nhật theo cơ chế eventual consistency; mount subPath không tự nhận thay đổi theo cách đó. Env lấy từ secretKeyRef không tự đổi trong process đang chạy khi Secret đổi. Ứng dụng đọc file một lần rồi cache cũng có thể tiếp tục dùng giá trị cũ. Xem [Distribute credentials securely](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

Không coi resourceVersion của Secret đổi là chứng minh process đã dùng credential mới. Controller status, file projection, quá trình reload và authentication là các bước riêng. Với lab, có thể thay dữ liệu giả sang hậu tố V2 để quan sát vòng cung cấp; với production không in cả V1/V2 để so sánh trong log.

Nếu cần rollout khi rotation, chọn cơ chế rõ ràng: ứng dụng tự reload đã kiểm thử, controller reload được quản lý hoặc thay đổi Pod template qua nguồn sở hữu. Thêm hash của một ciphertext vào annotation có thể kích hoạt rollout nhưng không tự chứng minh plaintext cần đổi; reseal cùng giá trị vẫn đổi ciphertext. Với ESO, provider có thể đổi mà Git/ciphertext không đổi nên checksum Git không tự phát hiện mọi rotation.

Không dùng restart hàng loạt toàn cluster để làm mới credential. Xác định đúng workload, readiness/capacity và quy tắc kết nối trước khi thay đổi có tác động runtime.

## 12. Bootstrap, khôi phục và sự cố lộ bí mật

### 12.1. Tránh vòng phụ thuộc bootstrap

Một cluster mới có thể cần credential đọc Git để Argo CD lấy repo chứa chính cấu hình tạo credential ấy. Tương tự, ESO có thể cần provider identity, Sealed Secrets cần key trước khi đọc ciphertext cũ và CMP cần key/KMS trước khi render.

Phân định phần seed nền tảng tối thiểu qua kênh quản trị riêng: danh tính/trust/controller/key cần thiết, sau đó để Git quản lý tài nguyên được phép. Không đặt root credential có thể giải mã toàn bộ hệ thống trong cùng repository rồi yêu cầu hệ thống tự giải mã nó để khởi động.

### 12.2. Khôi phục cần kiểm chứng cả quyền và dữ liệu

| Hướng chọn | Tài nguyên/khả năng phải phục hồi | Điều cần chứng minh trong diễn tập |
| --- | --- | --- |
| ESO | Provider data/version, auth identity/policy, store/controller/trust/network | Store được xác thực, ExternalSecret Ready cho nguồn đúng, target được tạo, app dùng được |
| Sealed Secrets | Private key phù hợp ciphertext hoặc quy trình cấp lại credential | Controller giải mã được đúng namespace/name và target có ownership đúng |
| SOPS/CMP | Ciphertext, recipient/key/KMS access, plugin image/config và trust | Render được bằng identity dự kiến, không xuất plaintext sang log/artifact ngoài phạm vi |

Giữ backup key được mã hóa và kiểm soát truy cập riêng. Diễn tập ở cluster/namespace cô lập; không thử restore key production vào cluster lab mà nhiều người quản trị có thể đọc Secret hoặc exec controller.

Không xóa key cũ chỉ vì key mới đã được tạo. Đánh giá ciphertext lịch sử và bản sao lưu cần giữ. Với SOPS, thay recipient/updatekeys, xoay data key và xoay credential ứng dụng là những thao tác khác nhau; xem [SOPS Key management](https://getsops.io/docs/usage/key-management/). Việc bỏ recipient ở commit mới không thu hồi khả năng giải mã những bản ciphertext cũ người đó đã giữ.

### 12.3. Khi giá trị hoặc khóa đã lộ

Ưu tiên thu hồi khả năng sử dụng credential ở hệ thống cấp phát và kiểm soát danh tính/key bị xâm phạm. Sau đó cấp giá trị mới qua luồng tin cậy, xác nhận workload chuyển đổi và xử lý bản sao ở cache/log/artifact/backup theo phạm vi sự cố.

Xóa một dòng ở commit mới không xóa lịch sử Git. Re-encrypt bằng key khác không làm password cũ ngừng có hiệu lực. Nếu khóa giải mã bị lộ, xem xét toàn bộ ciphertext/key scope liên quan và bảo đảm credential mới không tiếp tục được bọc cho danh tính đã bị lộ.

Giữ bằng chứng điều tra theo quy trình của tổ chức và tránh đưa secret thật vào ticket/chat để mô tả sự cố. Bản báo cáo nên chỉ ra secret ID/version, thời điểm, phạm vi quyền và kết quả thu hồi bằng metadata phù hợp.

## 13. Prune, migration và quyền đọc runtime

### 13.1. Trước khi prune

Argo CD quản lý CR, backend quản lý Secret phụ thuộc; deletion của một lớp có thể tác động lớp kia qua ownerReference/garbage collection. Xóa namespace còn ảnh hưởng toàn bộ đối tượng trong đó. Một annotation giữ/prune ở Argo CD không thay thế việc hiểu ownerReference của Secret.

Trước đổi path/profile hoặc bỏ CR khỏi Git, xác nhận target còn ai dùng, retention mong muốn, policy backend, finalizer/ownerReferences và nguồn nào sẽ ghi tiếp. Không bật tùy chọn cascade/force theo thói quen để xử lý controller chưa sẵn sàng.

### 13.2. Chuyển backend cần một chủ sở hữu

Ví dụ chuyển từ Sealed Secrets sang ESO trên cùng tên Secret phải có kế hoạch ownership/cutover. Không apply ExternalSecret rồi chờ hai controller tự thỏa thuận.

Một kế hoạch thường gồm: inventory người dùng Secret, chuẩn bị nguồn mới và policy quyền, thử với target tên khác ở phạm vi lab, xác minh chức năng, dừng/loại đường ghi cũ theo cơ chế được hỗ trợ, bàn giao ownership và chuyển consumer có kiểm soát. Sau đó mới dọn CR/ciphertext/key không còn cần theo retention. Chi tiết adoption phụ thuộc controller/version; không tự xóa ownerReference để vượt qua lỗi mà chưa bảo đảm ai chịu trách nhiệm dữ liệu.

### 13.3. Bảo vệ Secret sau khi đã tạo

Cả ESO và Sealed Secrets trong ví dụ đều tạo Kubernetes Secret. Vì vậy vẫn cần RBAC, kiểm soát workload/exec/debug, bảo vệ etcd/backup và encryption at rest theo cấu hình cluster. Việc secret không đi qua render không có nghĩa Argo CD service account hoặc quản trị viên cluster tuyệt đối không thể đọc live Secret nếu họ đã có quyền ấy.

Chỉ mount key cần dùng vào container cần dùng, tránh chia sẻ cho sidecar không liên quan và không truyền credential qua args/log. Các khuyến nghị Kubernetes tại [Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) áp dụng sau bước phân phối, bất kể ciphertext được tạo bằng công cụ nào.

## 14. Chẩn đoán theo lớp

| Hiện tượng | Lớp kiểm tra trước | Cách xử lý theo nguyên nhân |
| --- | --- | --- |
| Argo CD Synced nhưng chưa có Secret | Backend CR status/controller/provider | Kiểm tra reconcile đích; không coi Synced là đã lấy được giá trị |
| ESO Forbidden hoặc không đọc được key | Provider identity/policy/store reference | Sửa đúng quyền/key của lab; không mở quyền tất cả secret |
| Store Ready nhưng ExternalSecret lỗi | Key/property/version/mapping và quyền dữ liệu cụ thể | Store kết nối được chưa chứng minh mọi reference hợp lệ |
| SealedSecret không unseal sau đổi namespace | Strict scope/metadata hoặc certificate sai | Seal lại cho đích cuối bằng certificate đúng |
| Ciphertext cũ không dùng được sau mất cluster | Private key phục hồi chưa phù hợp | Khôi phục key đúng qua runbook hoặc cấp lại credential |
| CMP lỗi generate | Tool/version/key/trust/format và exit code | Giữ lỗi rõ ràng; không nuốt lỗi thành inventory rỗng |
| Secret cập nhật nhưng app vẫn lỗi auth | Process cache, env, connection, credential phía dịch vụ | Kiểm tra reload và vòng chuyển credential, không in giá trị |
| Giá trị thay dù Git SHA không đổi | ESO refresh/provider mutable version hoặc nguồn ngoài | Đối chiếu các vòng reconcile và policy version |
| Target thay qua lại | Hai controller/writer hoặc nguồn ownership chưa thống nhất | Chọn một chủ sở hữu và thực hiện cutover có kiểm chứng |
| Xóa CR làm mất Secret ngoài dự kiến | OwnerReference/GC và deletion semantics | Dùng retention/cutover đã thiết kế; không suy từ tên Retain |
| Secret bị lộ trong artifact/diff/log | Luồng plaintext sau giải mã/quan sát | Thu hồi credential và xử lý bản sao, không chỉ sửa Git |

Bắt đầu ở bước cuối đã có bằng chứng thành công: apply CR, lấy/giải mã, tạo target, project file/env, reload, rồi authentication. Không lấy lỗi ở lớp sau để tự động mở rộng quyền ở lớp trước.

## 15. Tiêu chí hoàn thành và dọn lab

Bạn đạt mục tiêu khi chọn được một hướng theo yêu cầu cụ thể, chỉ ra nơi plaintext/key/identity tồn tại và giải thích được quyền của người sửa tham chiếu/ciphertext/workload. Phải có câu trả lời cho rotation tới tiến trình, provider/key outage, khôi phục và tác động prune.

Với lab, bằng chứng tối thiểu là Application dùng đúng profile/revision/namespace, backend xử lý cấu hình hiện tại, target có type/name/owner dự kiến và consumer đọc được file không rỗng mà không xuất nội dung. Với dịch vụ thật, bổ sung kiểm tra authentication và rotation; probe file của lab chưa chứng minh các bước ấy.

Khi dọn, dừng consumer qua nguồn sở hữu và xác nhận không còn người dùng target. Quyết định rõ giữ hay xóa Secret theo ownership/policy thực, rồi xử lý CR/Application/namespace lab. Không đổi profile bằng cách prune mù quáng trên target đang phục vụ ứng dụng.

Chỉ dọn dữ liệu giả, credential/identity/certificate file và tài nguyên chắc chắn dành riêng cho lab. Public certificate không phải secret, nhưng private key, provider credential và kubeconfig phải theo quy trình retention/thu hồi riêng. Không xóa controller, CRD, private key hoặc secret store dùng chung để kết thúc một bài thực hành.