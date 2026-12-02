# Mô hình GitOps

## Quản lý bí mật bên ngoài nội dung công khai của kho mã

GitOps dùng Git làm nguồn khai báo trạng thái mong muốn của hệ thống. Manifest, policy và cấu hình triển khai được review, version hóa rồi controller đồng bộ vào môi trường đích. Cách làm này tạo lịch sử thay đổi rõ ràng, nhưng cũng đặt ra một yêu cầu quan trọng: repository có thể được nhiều người, pipeline và công cụ đọc, vì vậy không được đưa giá trị bí mật dạng rõ vào nội dung công khai của kho mã.

Secret như password database, API token, private key, certificate private key, signing key và credential của cloud account có thể cho phép truy cập hệ thống hoặc dữ liệu nhạy cảm. Nếu commit secret vào Git, việc xóa file ở commit sau không xóa bản sao trong lịch sử, clone, fork, cache hoặc artifact đã tạo. Một secret bị lộ cần được xem là đã bị xâm phạm và phải được thu hồi hoặc xoay vòng.

Quản lý secret trong GitOps cần tách phần khai báo khỏi giá trị bí mật. Git lưu tên tham chiếu, metadata, policy và cấu hình cần thiết; secret manager hoặc một cơ chế mã hóa được kiểm soát giữ giá trị. Controller hoặc workload nhận secret bằng danh tính được phân quyền, đúng thời điểm và đúng phạm vi.

### 1. Secret khác với cấu hình thông thường

Không phải mọi cấu hình đều là secret. Phân biệt đúng giúp chọn cách lưu trữ và cấp quyền:

| Loại dữ liệu | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Cấu hình công khai | Log level, port, feature default không nhạy cảm | Git, ConfigMap hoặc hệ thống cấu hình |
| Thông tin định tuyến | Service name, endpoint nội bộ, region | Git theo chính sách phân loại thông tin |
| Secret xác thực | Database password, API token, client secret | Secret manager, workload identity hoặc secret mã hóa |
| Khóa mật mã | Private key, signing key, encryption key | KMS/HSM hoặc hệ thống quản lý khóa chuyên dụng |
| Certificate | Certificate chain và private key | Certificate manager/secret manager; public certificate có thể được phân loại riêng |
| Thông tin tạm thời | Access token ngắn hạn, session credential | Cấp động hoặc federation, hạn chế lưu lâu dài |

Một endpoint nội bộ không nhất thiết là secret, nhưng có thể vẫn là thông tin cần hạn chế công bố theo chính sách tổ chức. Ngược lại, một token có vẻ chỉ là chuỗi ký tự ngẫu nhiên vẫn là secret nếu nó cấp quyền truy cập.

Khi phân loại, hãy xem xét khả năng mà dữ liệu mang lại cho người sở hữu: đọc dữ liệu, thay đổi tài nguyên, giả mạo dịch vụ, ký artifact hoặc giải mã dữ liệu. Giá trị càng có quyền rộng và thời hạn dài thì yêu cầu bảo vệ, audit và rotation càng nghiêm ngặt.

### 2. Vì sao không lưu secret dạng rõ trong Git?

Git được thiết kế để giữ lịch sử thay đổi. Một secret có thể tồn tại trong nhiều nơi ngay cả khi file hiện tại đã được sửa:

- Commit cũ và các branch chưa được merge.
- Tag release và repository mirror.
- Fork hoặc clone trên máy developer.
- Pull request diff, CI log và artifact.
- Cache, backup và bản sao của hệ thống review.
- Image hoặc package được build từ file chứa secret.

Xóa dòng secret khỏi phiên bản mới chỉ ngăn nó xuất hiện trong nội dung hiện tại. Nó không thu hồi credential ở hệ thống đích và không xóa mọi bản sao lịch sử.

Không nên commit secret dạng rõ trong:

- YAML/JSON manifest, Helm values hoặc Kustomize overlay.
- Dockerfile, build argument hoặc image layer.
- Terraform variable file, state hoặc plan được lưu không bảo vệ.
- Pipeline definition, shell script và test fixture.
- Documentation, issue, pull request hoặc chat log.
- File .env nếu file đó được track hoặc đưa vào artifact.

Thêm đường dẫn vào .gitignore là biện pháp phòng ngừa hữu ích nhưng không bảo vệ một file đã được Git track, không ngăn secret xuất hiện trong log và không thay thế secret scanning.

### 3. Mô hình GitOps: Git lưu reference, secret store giữ giá trị

Một mô hình phổ biến là khai báo trong Git một resource tham chiếu đến secret bên ngoài. Controller chạy trong cluster hoặc môi trường triển khai dùng workload identity để xác thực với secret provider, lấy giá trị rồi cung cấp cho workload.

Luồng khái niệm:

~~~mermaid
flowchart TD
    A["Git repository: manifest + secret reference"] --> B["GitOps controller"]
    B --> C["Apply ExternalSecret / SecretProviderClass"]
    C --> D["Secret controller hoặc CSI driver"]
    D --> E["Workload identity / federation"]
    E --> F["External secret manager"]
    F --> D
    D --> G["Cấp secret cho workload"]
    G --> H["Application sử dụng credential"]
    F --> I["Audit, versioning và rotation"]
    I --> D
~~~

Git lưu thông tin như tên secret, key hoặc path, namespace, policy refresh và workload cần sử dụng. Giá trị thực tế nằm trong secret manager. Việc lấy secret phải được giới hạn theo service identity và resource scope.

Một số hệ thống có thể đồng bộ giá trị về Kubernetes Secret; một số hệ thống mount trực tiếp secret dưới dạng file qua CSI driver hoặc agent. Dù dùng cách nào, cần xác định nơi secret xuất hiện trong bộ nhớ, filesystem, etcd, process environment và log để áp dụng kiểm soát phù hợp.

### 4. Các mô hình cung cấp secret thường gặp

Có nhiều cách kết nối GitOps với hệ thống quản lý secret:

| Mô hình | Cách hoạt động | Điểm cần lưu ý |
|---|---|---|
| External secret controller | Custom resource tham chiếu secret provider; controller lấy giá trị và tạo/cập nhật Kubernetes Secret | Giá trị có thể được lưu trong etcd; cần encryption at rest và RBAC |
| Secrets Store CSI Driver | CSI driver mount secret từ provider vào filesystem của Pod | Nếu bật đồng bộ sang Kubernetes Secret thì giá trị vẫn được lưu trong etcd |
| Agent/sidecar | Agent xác thực với secret manager và ghi hoặc cung cấp secret cho ứng dụng | Cần quản lý lifecycle, quyền, tài nguyên và khả năng refresh |
| Runtime API retrieval | Ứng dụng tự lấy secret bằng workload identity khi khởi động hoặc lúc chạy | Ứng dụng cần xử lý cache, refresh, timeout và lỗi provider |
| Encrypted secrets in Git | Giá trị được mã hóa trước khi commit; controller hoặc pipeline giải mã bằng key ngoài repository | Ciphertext vẫn nằm trong Git; private/decryption key phải được bảo vệ riêng |

Không có mô hình nào tự động an toàn chỉ vì dùng một công cụ cụ thể. Cần kiểm tra nơi giá trị plaintext được giải mã, ai có thể đọc, cách rotation lan truyền và cách log được xử lý.

### 5. External secret controller và secret reference

Với mô hình external secret controller, repository lưu một custom resource mô tả secret cần lấy. Controller dùng SecretStore hoặc ClusterSecretStore để biết provider và phương thức xác thực.

Ví dụ minh họa với External Secrets Operator:

~~~yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-api-database
  namespace: production
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: production-secret-store
    kind: SecretStore
  target:
    name: orders-api-database
    creationPolicy: Owner
  data:
    - secretKey: username
      remoteRef:
        key: production/orders-api/database
        property: username
    - secretKey: password
      remoteRef:
        key: production/orders-api/database
        property: password
~~~

Đây là ví dụ minh họa cho một phiên bản API của External Secrets Operator; cần dùng apiVersion và trường phù hợp với phiên bản được cài trong cluster. File chỉ chứa tên secret và đường dẫn/property trong provider, không chứa username hoặc password thực tế.

SecretStore cần xác định provider và danh tính truy cập. Ưu tiên workload identity, cloud identity federation hoặc cơ chế tương đương thay vì lưu một access key dài hạn trong Secret khác để controller đọc. Nếu buộc phải dùng credential bootstrap, cần giới hạn quyền, lưu trong vùng bảo vệ và có kế hoạch thay thế.

Controller có thể refresh secret theo chu kỳ hoặc policy của provider. Cần hiểu refresh policy, cách báo lỗi và hành vi khi secret provider không truy cập được. Không giả định mọi thay đổi trong provider lập tức cập nhật vào mọi Pod.

### 6. Secrets Store CSI Driver và mount trực tiếp

Secrets Store CSI Driver cho phép Pod mount secret từ provider vào volume. Ứng dụng đọc secret từ file trong container thay vì cần một giá trị được commit hoặc khai báo trực tiếp trong manifest.

Ưu điểm có thể gồm:

- Không cần tạo Kubernetes Secret nếu chỉ dùng volume mount.
- Secret có thể được cập nhật theo cơ chế rotation mà driver/provider hỗ trợ.
- Ứng dụng có thể đọc file và reload khi nội dung thay đổi, nếu được thiết kế để làm vậy.
- Quyền truy cập có thể gắn với identity của workload và SecretProviderClass.

Nếu bật tính năng sync secret thành Kubernetes Secret, giá trị sẽ được lưu ở Kubernetes API/etcd và cần bảo vệ như mọi Kubernetes Secret khác. Cần phân biệt chế độ mount-only với chế độ sync.

Một volume được cập nhật không bảo đảm ứng dụng tự nạp giá trị mới. Ứng dụng có thể chỉ đọc file một lần lúc startup; khi đó cần reload signal, watcher hoặc rollout restart. Hãy kiểm tra chính xác hành vi của driver, provider và runtime.

### 7. Encrypted secrets trong Git: SOPS và Sealed Secrets

Một số tổ chức muốn giữ cả manifest và ciphertext trong cùng repository để review thay đổi secret reference/version theo Git. Có thể dùng công cụ mã hóa như SOPS hoặc Sealed Secrets, nhưng cần hiểu rõ ranh giới bảo mật.

**SOPS** mã hóa các giá trị được chọn trong YAML, JSON, ENV hoặc định dạng được hỗ trợ. Khóa giải mã có thể được quản lý bởi cloud KMS, age hoặc PGP. Repository lưu ciphertext; quyền giải mã được giới hạn cho pipeline/controller hoặc người được phép.

**Sealed Secrets** dùng public key của controller để mã hóa Kubernetes Secret thành SealedSecret có thể commit. Chỉ controller có private key tương ứng mới giải mã được. Private key của controller cần được backup và bảo vệ; mất key có thể khiến ciphertext cũ không giải mã được.

Các nguyên tắc chung:

- Chỉ ciphertext được đưa vào Git; không commit plaintext hoặc file tạm đã giải mã.
- Khóa giải mã/private key phải nằm ngoài repository và có RBAC riêng.
- Quy trình decrypt không được in plaintext ra log hoặc artifact công khai.
- Kiểm tra quyền ai có thể chạy pipeline/controller có khả năng decrypt.
- Quản lý rotation của encryption key và khả năng giải mã dữ liệu lịch sử.
- Xem xét fork, clone và bản sao ciphertext theo chính sách bảo mật.

Mã hóa secret trong Git bảo vệ giá trị khi lưu trữ nhưng không làm Git trở thành secret manager. Nó không tự cung cấp rotation credential, audit việc sử dụng secret ở runtime hoặc cấp credential động. Khi secret cần xoay vòng thường xuyên hoặc có nhiều workload, external secret manager có thể phù hợp hơn.

### 8. Chọn mô hình quản lý secret

Lựa chọn phụ thuộc vào yêu cầu vận hành và kiến trúc:

| Tiêu chí | External secret manager | Encrypted secret in Git |
|---|---|---|
| Nơi giữ giá trị chính | Provider bên ngoài | Ciphertext trong Git, key ngoài Git |
| Rotation | Có thể dùng chức năng version/rotation của provider | Thường cần mã hóa và commit ciphertext mới hoặc quy trình riêng |
| Runtime access | Controller, CSI, agent hoặc app lấy secret | Controller/pipeline giải mã rồi cung cấp |
| Audit truy cập | Provider thường ghi nhận API access và identity | Cần kết hợp audit của Git, KMS và controller |
| Offline/air-gapped | Phụ thuộc khả năng truy cập provider | Có thể phù hợp nếu key management nội bộ đáp ứng |
| Bootstrap | Cần thiết lập identity và provider access | Cần thiết lập decryption key/controller |
| Rủi ro chính | Credential truy cập provider, quyền controller và plaintext ở runtime | Lộ decryption key, plaintext trong pipeline hoặc ciphertext bị quản lý sai |

Một tổ chức có thể kết hợp hai cách: Git chứa ExternalSecret reference; provider giữ giá trị; SOPS mã hóa một số cấu hình nhạy cảm cần được version hóa. Cần tránh nhiều hệ thống cùng làm chủ một secret mà không có quy tắc đồng bộ.

### 9. Workload identity và xác thực không cần khóa dài hạn

Controller hoặc ứng dụng cần một danh tính để đọc secret. Nếu danh tính đó được cấp bằng access key tĩnh lưu trong cluster, hệ thống lại tạo ra một secret bootstrap khác cần bảo vệ.

Workload identity giúp workload chứng minh danh tính với cloud provider hoặc secret manager mà không cần lưu credential dài hạn trong manifest. Cơ chế cụ thể có thể là:

- Kubernetes service account được liên kết với cloud IAM role.
- OIDC federation giữa cluster và cloud identity provider.
- Managed identity của nền tảng.
- Vault Kubernetes auth hoặc phương thức workload authentication tương đương.
- Certificate/mTLS identity được cấp và xoay vòng tự động.

Một cấu hình identity cần giới hạn:

- Service account hoặc workload cụ thể được phép xác thực.
- Namespace, cluster, audience và subject claim được chấp nhận.
- Secret path/resource scope mà identity được đọc.
- Thời hạn token và cách làm mới.
- Điều kiện network/TLS khi gọi provider.

Không nên cấp cho mọi Pod trong cluster quyền đọc toàn bộ secret. Nếu một workload bị xâm nhập, phạm vi thiệt hại cần được giới hạn trong secret mà workload đó thực sự cần.

### 10. Quy trình bootstrap an toàn

GitOps controller và secret controller cần có quyền để khởi động. Đây là bài toán bootstrap: làm sao cấp credential đầu tiên mà không đưa nó vào Git?

Một quy trình có thể là:

1. Quản trị viên hoặc nền tảng tạo identity cho controller/cluster trong hệ thống identity provider.
2. Cấu hình trust relationship, audience và subject để chỉ workload được phép nhận token.
3. Cấp quyền tối thiểu cho identity đọc đúng secret path hoặc namespace.
4. Cài đặt secret controller/CSI driver bằng artifact đã xác minh.
5. Tạo SecretStore hoặc SecretProviderClass tham chiếu identity và provider.
6. Kiểm tra một secret thử nghiệm không nhạy cảm hoặc secret kiểm thử có scope hẹp.
7. Xác minh controller đọc được secret, workload nhận đúng giá trị và audit log ghi đúng identity.
8. Loại bỏ credential bootstrap tạm thời hoặc thu hồi quyền không còn cần.

Nếu phải dùng một credential ban đầu, hãy tạo qua kênh được kiểm soát, đặt thời hạn ngắn và xoay vòng ngay khi identity federation hoạt động. Không đưa credential bootstrap vào repository để khởi động chính secret controller.

### 11. Cấp secret cho ứng dụng

Sau khi secret được lấy từ provider, có nhiều cách đưa vào workload:

**File mount:** secret xuất hiện dưới dạng file trong volume. Cách này thường phù hợp với private key, certificate, database credential hoặc ứng dụng có hỗ trợ đọc file. Cần kiểm soát permission, ownership, mount path và cách reload.

**Environment variable:** tiện cho ứng dụng hoặc thư viện đọc cấu hình lúc startup. Tuy nhiên, giá trị có thể xuất hiện trong process environment, diagnostic dump, crash report hoặc log nếu ứng dụng in toàn bộ environment. Thay đổi environment thường yêu cầu restart Pod/process để nhận giá trị mới.

**Runtime API retrieval:** ứng dụng gọi secret manager trực tiếp bằng workload identity. Cách này hỗ trợ credential động và refresh, nhưng ứng dụng phải xử lý timeout, retry, cache, rotation và lỗi provider.

| Cách cấp | Ưu điểm | Cần kiểm soát |
|---|---|---|
| File mount | Ứng dụng đọc file, dễ dùng với certificate/key | File permission, refresh, reload và volume exposure |
| Environment | Tương thích với nhiều framework | Process environment, dump, restart khi thay đổi |
| Runtime API | Có thể lấy credential ngắn hạn và refresh động | Identity, retry, cache, provider availability và code phức tạp hơn |

Không có một cách cấp secret phù hợp với mọi ứng dụng. Chọn phương thức được runtime hỗ trợ tốt nhất và giới hạn quyền đọc trong container/process cần thiết.

### 12. Rotation và vòng đời credential

Secret không nên tồn tại vô thời hạn. Rotation giảm thời gian một credential bị lộ có thể bị sử dụng và giúp tuân thủ yêu cầu bảo mật.

Một quy trình rotation thường gồm:

1. Tạo credential mới ở provider hoặc hệ thống đích.
2. Cập nhật version/value trong secret manager.
3. Cho phép credential cũ và mới cùng hợp lệ trong một khoảng chuyển tiếp nếu hệ thống hỗ trợ.
4. Secret controller/CSI/app nhận phiên bản mới.
5. Ứng dụng reload hoặc restart theo cơ chế đã thiết kế.
6. Xác minh kết nối mới thành công và không còn consumer dùng credential cũ.
7. Thu hồi credential cũ.
8. Ghi audit, thời điểm và kết quả rotation.

Nếu hệ thống đích chỉ cho phép một password tại một thời điểm, cần thiết kế cửa sổ chuyển đổi phù hợp hoặc dùng hai principal để tránh gián đoạn. Không thu hồi credential cũ trước khi mọi workload đã chuyển, trừ trường hợp credential bị xâm phạm và cần containment khẩn cấp.

Với token ngắn hạn, nên ưu tiên cấp động hoặc federation thay cho rotation thủ công. Với certificate, cần quản lý thời hạn, renewal, trust chain và reload của ứng dụng.

### 13. Cập nhật secret và rollout ứng dụng

Khi giá trị secret thay đổi, workload không nhất thiết tự nhận giá trị mới ngay. Hành vi phụ thuộc cách cấp:

- Kubernetes Secret được cập nhật nhưng Pod dùng environment variable thường vẫn giữ giá trị cũ cho đến khi process/Pod được tạo lại.
- Volume mount có thể được cập nhật theo cơ chế của Kubernetes/provider, nhưng ứng dụng cần đọc lại file.
- CSI driver có thể hỗ trợ rotation nhưng cần cấu hình và kiểm tra phiên bản.
- Agent có thể ghi file mới nhưng ứng dụng cần reload.
- Runtime API có thể lấy credential mới theo lần refresh tiếp theo.

GitOps controller quản lý manifest không đồng nghĩa nó tự restart mọi workload khi secret thay đổi. Có thể cần checksum annotation, reloader controller, rollout restart có kiểm soát hoặc ứng dụng hỗ trợ reload trực tiếp. Cần tránh vòng lặp liên tục nếu controller liên tục cập nhật annotation hoặc secret metadata.

Sau rotation, xác minh theo thứ tự:

1. Secret provider có version mới.
2. Controller/driver đã đọc version mới.
3. Workload nhận được giá trị mới theo phương thức đã chọn.
4. Ứng dụng sử dụng credential mới thành công.
5. Không còn replica hoặc job nào dùng credential cũ.
6. Credential cũ được thu hồi.

### 14. Kubernetes Secret không tự động được mã hóa

Kubernetes Secret là API resource để phân phối dữ liệu nhạy cảm cho Pod. Dữ liệu trong manifest thường được biểu diễn bằng base64, nhưng base64 chỉ là encoding, không phải encryption.

Nếu Kubernetes Secret được lưu trong etcd, cần cấu hình encryption at rest cho dữ liệu nhạy cảm và bảo vệ backup của etcd. Ngoài ra:

- Giới hạn RBAC quyền get, list và watch Secret.
- Không cấp quyền đọc Secret cho service account không cần thiết.
- Giới hạn quyền truy cập API server và audit.
- Bảo vệ node, kubelet, filesystem và container runtime.
- Tránh mount secret vào mọi container trong Pod nếu chỉ một container cần.
- Kiểm soát quyền exec/debug vào container có secret.
- Không in secret vào log, event hoặc diagnostic output.

Mã hóa at rest không bảo vệ secret sau khi một principal đã được phép đọc nó. Quyền runtime, network, process và log vẫn cần được kiểm soát.

### 15. GitOps ownership và tránh hai controller ghi đè nhau

Trong GitOps, cần xác định thành phần nào làm chủ từng resource:

- GitOps controller quản lý ExternalSecret hoặc SecretProviderClass manifest.
- External secret controller quản lý Kubernetes Secret được tạo từ provider.
- CSI driver quản lý volume mount trong vòng đời Pod.
- Ứng dụng chỉ đọc secret qua file, environment hoặc API theo thiết kế.

Không nên để GitOps controller đồng thời áp dụng một Kubernetes Secret với giá trị tĩnh trong Git và external secret controller cập nhật cùng Secret đó. Hai controller có thể ghi đè hoặc tạo drift liên tục.

Khi dùng ExternalSecret, GitOps nên quản lý custom resource reference; controller chuyên trách quản lý target Secret. Cần kiểm tra owner reference, resource tracking, prune behavior và thứ tự sync của công cụ GitOps để tránh xóa Secret được tạo hoặc khiến workload khởi động trước khi secret sẵn sàng.

Với Argo CD, Flux hoặc công cụ tương tự, cấu hình cụ thể về health assessment, sync wave, ignore difference và resource tracking khác nhau. Không áp dụng một annotation hoặc ignore rule chung nếu chưa xác minh với phiên bản đang dùng. Mục tiêu là chỉ một controller có thẩm quyền ghi mỗi resource.

### 16. RBAC, phạm vi secret và phân tách môi trường

Secret của development, staging và production nên được tách theo môi trường, namespace, account hoặc project tùy nền tảng. Không dùng một credential production chung cho mọi môi trường.

Các nguyên tắc:

- Một service chỉ đọc secret của chính service đó nếu không có yêu cầu khác.
- Identity của staging không có quyền đọc secret production.
- Tách SecretStore theo namespace hoặc scope phù hợp.
- Tránh ClusterSecretStore có quyền rộng nếu namespace-scoped store đủ dùng.
- Dùng policy path/prefix cụ thể ở provider.
- Tách quyền đọc secret khỏi quyền tạo, sửa hoặc xóa secret.
- Giới hạn ai được sửa ExternalSecret, SecretStore và identity binding.
- Audit mọi thao tác đọc, ghi, rotate và revoke.

Một người có quyền sửa manifest để trỏ workload sang secret khác có thể làm thay đổi nơi ứng dụng lấy credential. Vì vậy, review quyền thay đổi secret reference và identity policy quan trọng không kém bảo vệ giá trị secret.

### 17. Secret scanning và xử lý khi lộ secret

Secret scanning có thể chạy ở nhiều điểm:

- Pre-commit hook trên máy developer.
- Pull request hoặc CI check.
- Repository scanning theo lịch.
- Image/package scanning.
- Log và artifact scanning theo chính sách.

Scanner có thể phát hiện token hoặc private key theo pattern, entropy hoặc fingerprint. Tuy nhiên, không công cụ nào bảo đảm phát hiện mọi secret; cần kết hợp hướng dẫn developer, quyền hạn chế và quy trình phản ứng.

Nếu secret đã bị commit hoặc xuất hiện trong log:

1. Coi credential đó đã bị lộ, không chỉ xóa dòng trong commit mới.
2. Xác định loại secret, quyền, phạm vi tài nguyên và thời gian có thể bị truy cập.
3. Thu hồi hoặc rotate credential theo quy trình khẩn cấp.
4. Kiểm tra audit log của provider, hệ thống đích và repository.
5. Xác định các bản sao trong branch, tag, fork, clone, artifact, cache và log.
6. Loại bỏ secret khỏi các vị trí lưu trữ theo chính sách; nếu cần rewrite Git history, thực hiện có kế hoạch và phối hợp với người dùng repository.
7. Xác minh credential cũ không còn dùng được.
8. Cập nhật secret manager và workload, sau đó ghi nhận incident.

Rewrite Git history không thay thế rotate. Một clone hoặc fork có thể vẫn giữ commit cũ; credential cũ phải được thu hồi để nội dung lịch sử không còn khả năng cấp quyền.

### 18. Logging, pipeline và công cụ phát triển

Secret có thể bị lộ ngoài repository nếu pipeline hoặc ứng dụng in dữ liệu nhạy cảm:

- Bật shell tracing hoặc debug log khi biến môi trường chứa secret.
- In toàn bộ manifest đã render sau khi decrypt.
- Đưa token vào command line hoặc URL.
- Lưu output có secret vào artifact hoặc test report.
- Chụp environment dump khi xử lý crash.
- Dùng secret production trong test hoặc local development.
- Cache file đã giải mã trên runner dùng chung.

Các biện pháp:

- Mask secret trong log và vẫn tránh in giá trị ngay từ đầu.
- Dùng file/credential helper hoặc identity thay cho command-line argument.
- Xóa file tạm sau khi dùng và giới hạn workspace runner.
- Không lưu plaintext trong artifact hoặc cache.
- Dùng secret test riêng cho CI.
- Giới hạn quyền đọc log và thời gian lưu.
- Kiểm tra output của công cụ decrypt, template rendering và debug.

Masking chỉ là lớp bảo vệ bổ sung. Nó có thể không nhận diện được secret đã được biến đổi, chia nhỏ hoặc encode. Cách an toàn hơn là không đưa secret vào output.

### 19. Availability và xử lý khi secret provider gặp sự cố

Secret manager là dependency của deployment và có thể là dependency runtime. Cần xác định ứng dụng sẽ làm gì khi provider không truy cập được:

- Workload mới có được phép khởi động bằng secret cache còn hiệu lực không?
- Workload đang chạy có tiếp tục dùng credential hiện tại không?
- Controller có retry với backoff và jitter không?
- Secret cũ có được giữ trong thời gian provider gián đoạn không?
- Có thể dùng credential ngắn hạn đã cấp trước đó đến hết TTL không?
- Khi rotation đang diễn ra, có cách xác định version nào đã được áp dụng không?

Giữ lại secret cũ trong bộ nhớ hoặc volume có thể tăng khả năng phục vụ trong một sự cố provider, nhưng cũng kéo dài thời gian credential cũ tồn tại. Chính sách cần cân bằng availability và security. Với credential đã bị thu hồi khẩn cấp, không được tiếp tục sử dụng chỉ để duy trì availability.

Không nên để controller retry liên tục không giới hạn, gây tải lên provider đang lỗi. Dùng timeout, backoff, giới hạn retry và cảnh báo. Khi secret bắt buộc chưa có, workload nên ở trạng thái không sẵn sàng thay vì khởi động với giá trị rỗng hoặc một credential mặc định không an toàn.

### 20. Backup, recovery và rotation của khóa mã hóa

Nếu dùng SOPS, Sealed Secrets hoặc cơ chế mã hóa khác, khóa giải mã là tài sản có giá trị cao. Mất khóa có thể khiến tổ chức không thể giải mã ciphertext lịch sử; lộ khóa có thể làm lộ toàn bộ secret được mã hóa bằng khóa đó.

Cần có:

- Nơi lưu key/KMS/HSM ngoài repository.
- Quyền truy cập tối thiểu và audit cho decrypt operation.
- Backup/recovery được bảo vệ và kiểm thử.
- Kế hoạch rotate key và re-encrypt dữ liệu cần thiết.
- Quy trình thu hồi key khi bị xâm phạm.
- Phân tách quyền quản lý key khỏi quyền sửa manifest.
- Kiểm soát khả năng pipeline đọc hoặc dùng key.

Khi rotate encryption key, cần xác định ciphertext cũ có cần được giải mã và mã hóa lại không, controller có hỗ trợ nhiều key trong giai đoạn chuyển tiếp không và backup có còn khôi phục được không. Không xóa key cũ trước khi xác nhận mọi secret cần thiết đã được chuyển và có bản recovery hợp lệ.

### 21. Ví dụ: GitOps cấp database credential cho orders-api

Giả sử orders-api chạy trong namespace production và cần username/password để kết nối PostgreSQL.

**Chuẩn bị provider:** secret manager có entry production/orders-api/database với các property cần thiết. Entry được sở hữu bởi nhóm vận hành database và có rotation policy.

**Identity:** service account của secret controller hoặc workload được liên kết với identity chỉ có quyền đọc đúng secret path. Không dùng access key production chung cho mọi namespace.

**Khai báo trong Git:** repository chứa ExternalSecret manifest với tên SecretStore, remote key và property. Không chứa password. Pull request có thể review tên resource, namespace, refresh interval và quyền tham chiếu.

**Reconciliation:** GitOps controller áp dụng ExternalSecret. External secret controller xác thực với provider bằng workload identity, lấy secret và tạo target Secret trong namespace.

**Cấp cho workload:** Deployment mount Secret thành file hoặc dùng environment variable theo yêu cầu ứng dụng. Chỉ container cần credential được quyền đọc.

**Rotation:** provider tạo password version mới. Controller refresh target Secret. Ứng dụng reload hoặc được rollout restart có kiểm soát. Nhóm xác minh các replica mới kết nối thành công trước khi thu hồi password cũ.

**Quan sát:** audit log của provider cho biết identity nào đọc secret; metric của controller cho biết lần sync gần nhất và lỗi; ứng dụng ghi trạng thái kết nối mà không log password.

Nếu provider tạm thời không truy cập được, controller báo trạng thái sync lỗi và retry có giới hạn. Nhóm không coi ExternalSecret tồn tại là bằng chứng secret đã được cập nhật; cần kiểm tra condition và version đã đồng bộ trước khi tiếp tục rollout.

### 22. Những sai lầm thường gặp

**Commit secret dạng rõ rồi xóa ở commit sau.** Lịch sử Git và bản sao vẫn giữ giá trị. Hãy rotate/revoke trước, rồi xử lý lịch sử và bản sao theo incident process.

**Cho rằng base64 là encryption.** Base64 chỉ là encoding. Kubernetes Secret cần encryption at rest, RBAC và bảo vệ runtime.

**Cho rằng .gitignore bảo vệ mọi file secret.** File đã track vẫn được commit; log và artifact cũng có thể chứa secret. Cần secret scanning và kiểm soát pipeline.

**Dùng một bootstrap credential quyền rộng.** Khi bị lộ, toàn bộ cluster hoặc nhiều môi trường có thể bị ảnh hưởng. Dùng workload identity và scope hẹp.

**Để GitOps và secret controller cùng quản lý một Kubernetes Secret.** Hai controller có thể ghi đè nhau hoặc gây drift liên tục. Xác định một owner cho từng resource.

**Cho rằng secret rotation tự cập nhật ứng dụng.** Environment variable và ứng dụng chỉ đọc file lúc startup có thể giữ giá trị cũ. Cần reload/restart và xác minh mọi replica.

**Bật sync từ CSI sang Kubernetes Secret mà không đánh giá etcd.** Giá trị sẽ được lưu trong Kubernetes API và cần encryption at rest cùng RBAC.

**Đưa plaintext vào CI log hoặc artifact.** Decrypt và template rendering có thể in giá trị. Không log secret; giới hạn runner và file tạm.

**Dùng secret production trong test.** Test report, fixture hoặc runner có thể làm lộ credential. Dùng secret riêng có quyền tối thiểu.

**Không có kế hoạch khi provider lỗi.** Workload có thể không khởi động hoặc tiếp tục dùng credential đã thu hồi. Định nghĩa cache, retry, fail-closed và emergency process.

### 23. Danh sách kiểm tra quản lý secret trong GitOps

Trước khi đưa một workload vào quản lý GitOps, nhóm nên xác nhận:

- [ ] Repository chỉ chứa secret reference hoặc ciphertext được mã hóa theo policy; không chứa plaintext.
- [ ] Secret được phân loại và có owner, scope, thời hạn hoặc rotation policy.
- [ ] Secret manager/key provider là nguồn có thẩm quyền cho giá trị.
- [ ] Workload/controller dùng workload identity hoặc credential ngắn hạn khi có thể.
- [ ] Identity chỉ đọc đúng secret path, namespace và môi trường cần thiết.
- [ ] Development, staging và production dùng secret/identity tách biệt.
- [ ] External secret controller, CSI driver hoặc agent có phiên bản và quyền được quản lý.
- [ ] Đã xác định secret có được đồng bộ vào Kubernetes Secret/etcd hay chỉ mount trực tiếp.
- [ ] Kubernetes Secret được bảo vệ bằng encryption at rest và RBAC phù hợp.
- [ ] Chỉ container/process cần thiết được đọc secret.
- [ ] Rotation có thứ tự cấp mới, refresh, reload, xác minh và thu hồi credential cũ.
- [ ] Ứng dụng có hành vi rõ khi provider hoặc controller không truy cập được.
- [ ] GitOps controller và secret controller không cùng ghi một resource.
- [ ] Sync/prune/owner reference được kiểm tra để không xóa nhầm secret do controller tạo.
- [ ] Pipeline không in plaintext vào log, artifact, cache hoặc command line.
- [ ] Secret scanning chạy ở pull request và repository theo chính sách.
- [ ] Có quy trình xử lý secret bị lộ: revoke/rotate, audit, xử lý history và xác minh.
- [ ] Encryption key có backup, recovery, rotation và quyền decrypt được audit.

### Kết luận

Quản lý secret trong GitOps cần giữ giá trị bí mật ngoài nội dung công khai của repository và chỉ đưa vào Git thông tin tham chiếu cần để triển khai. External secret manager, controller, CSI driver, workload identity hoặc encrypted secret workflow có thể đáp ứng các mô hình khác nhau, nhưng đều cần quyền tối thiểu, audit, rotation và kiểm soát nơi plaintext xuất hiện. Cần xác định rõ resource owner giữa GitOps và secret controller, bảo vệ Kubernetes Secret/etcd nếu có đồng bộ, xử lý secret provider gián đoạn và có quy trình phản ứng khi credential bị lộ. Khi secret lifecycle được quản lý cùng release lifecycle, GitOps có thể duy trì trạng thái mong muốn mà không biến repository, pipeline hoặc log thành nơi lưu credential.
