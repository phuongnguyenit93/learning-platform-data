# Secret

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt secret với cấu hình thông thường và xác định các loại credential cần bảo vệ trong container/Kubernetes.
- Mô tả vòng đời secret từ tạo, lưu trữ, phân phối, sử dụng, rotation tới thu hồi và xóa.
- Giải thích Kubernetes Secret, Base64 encoding, encryption at rest và các ranh giới tin cậy liên quan.
- Thiết kế RBAC, namespace, service account và workload identity theo least privilege.
- Chọn cách đưa secret vào container phù hợp, hạn chế rò rỉ qua environment, filesystem, log và image layer.
- Tích hợp external secret manager, CSI driver hoặc identity federation mà không tạo bản sao credential không cần thiết.
- Bảo vệ secret trong source control, CI/CD, image registry, backup và môi trường nhiều tenant.
- Giám sát truy cập, phát hiện lộ lọt và ứng phó sự cố secret compromise.

## 1. Secret trong container và Kubernetes là gì?

**Secret** là thông tin nhạy cảm được dùng để xác thực, ký, mã hóa hoặc cấp quyền truy cập tới một hệ thống hay tài nguyên. Ví dụ gồm password, API key, access token, private key, TLS certificate, database credential, registry credential và signing key.

Trong môi trường container/Kubernetes, secret thường được tiêu thụ bởi ứng dụng, sidecar, init container, controller hoặc pipeline triển khai. Một secret có thể đi qua nhiều lớp: secret manager, CI/CD, Kubernetes API, etcd, kubelet, volume mount, container filesystem và process runtime.

Bề mặt tấn công không chỉ nằm ở giá trị secret. Nó còn bao gồm ai có thể tạo, đọc, liệt kê, sửa, phân phối, mount, log, backup hoặc sử dụng secret; nơi secret được lưu; và cách thu hồi khi có sự cố.

### 1.1. Secret khác với config thông thường

Cấu hình thường mô tả hành vi ứng dụng như port, feature flag hoặc tên service. Secret cho phép truy cập hoặc chứng minh danh tính, nên cần kiểm soát chặt hơn.

Không phải mọi giá trị nhạy cảm đều được đặt tên là secret. Một endpoint nội bộ, customer identifier hoặc cấu hình kết nối có thể nhạy cảm theo bối cảnh dù không phải credential. Ngược lại, một tên biến như `API_KEY` không tự chứng minh nội dung đang được bảo vệ an toàn.

### 1.2. Các loại secret phổ biến

- **Authentication credential:** password, API key, client secret.
- **Token:** access token, refresh token, service token, bootstrap token.
- **Cryptographic key:** private key, signing key, encryption key, HMAC key.
- **TLS material:** certificate, private key và CA bundle.
- **Database credential:** username/password hoặc credential tạm thời.
- **Registry credential:** thông tin pull image từ registry riêng.
- **Cloud credential:** static key hoặc token được cấp qua workload identity.
- **Application secret:** webhook signing secret, encryption key hoặc credential của dịch vụ bên thứ ba.

Mỗi loại có vòng đời và cách sử dụng khác nhau. Certificate có expiry và rotation; password có thể cần đổi; token có audience/scope và expiry; encryption key có yêu cầu quản lý version và khả năng giải mã dữ liệu cũ.

## 2. Threat model và đường đi của secret

Một secret có thể đi qua các thành phần sau:

~~~text
Secret manager / Secure provisioning
                |
                v
          CI/CD or operator
                |
                v
          Kubernetes API
                |
                v
              etcd
                |
                v
             kubelet
                |
                v
         Pod volume / runtime
                |
                v
          Application process
                |
                v
       External service / database
~~~

Đây là mô hình khái quát; kiến trúc thực tế có thể dùng CSI driver, external secret operator, workload identity hoặc cơ chế phân phối khác.

### 2.1. Trust boundary

Xác định các ranh giới:

- Người quản trị hoặc pipeline tạo secret.
- Secret manager cấp giá trị cho workload.
- Kubernetes API xác thực và authorization request.
- etcd lưu trữ object.
- Control plane và node phân phối secret tới pod.
- Container process đọc hoặc sử dụng secret.
- Ứng dụng chuyển credential tới dịch vụ đích.
- Log, backup, telemetry và support tooling có thể nhìn thấy dữ liệu.

Mỗi ranh giới cần identity, authorization, encryption, audit và resource owner phù hợp.

### 2.2. Những câu hỏi cần trả lời

- Ai tạo và phê duyệt secret?
- Secret có được lưu trong source, manifest, CI variable, image hoặc ticket không?
- Principal nào có thể get/list/watch secret?
- Ai có thể tạo pod hoặc workload có quyền mount secret?
- Secret có bị chia sẻ giữa namespace, tenant hoặc môi trường không?
- Ứng dụng đọc secret từ file, environment hay API?
- Có cơ chế rotation và xác minh reload không?
- Có thể thu hồi secret mà không phải rebuild image không?
- Log, crash dump, backup và debug endpoint có thể chứa secret không?

### 2.3. Phân loại và owner

Mỗi secret cần có owner kỹ thuật, owner nghiệp vụ, mục đích, resource scope, môi trường, thời hạn, nguồn cấp và cách thu hồi. Không dùng một credential chung cho nhiều ứng dụng nếu có thể tách theo workload.

## 3. Kubernetes Secret object

Kubernetes cung cấp resource `Secret` để lưu dữ liệu nhạy cảm và cung cấp cho pod. Secret có thể chứa dữ liệu trong các trường như `data` hoặc `stringData`, tùy API và cách khai báo.

### 3.1. Base64 không phải encryption

Giá trị trong trường `data` được biểu diễn bằng Base64. Base64 chỉ là encoding để biểu diễn byte dưới dạng văn bản; bất kỳ ai có dữ liệu đều có thể decode. Không được coi Base64 là mã hóa hoặc cơ chế bảo mật.

Ví dụ minh họa với placeholder không phải credential:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credential
  namespace: payments
type: Opaque
data:
  username: <BASE64_PLACEHOLDER>
  password: <BASE64_PLACEHOLDER>
~~~

Không đưa secret thật vào manifest, ví dụ, tài liệu hoặc repository. Với dữ liệu nhạy cảm, nên tạo hoặc đồng bộ secret từ hệ thống quản lý được phê duyệt và bảo vệ quyền đọc.

### 3.2. Encryption at rest

Kubernetes Secret object được lưu trong backing store của control plane, thường là etcd. Cần xác minh encryption at rest đã được cấu hình cho dữ liệu Secret, dùng provider/key phù hợp và có quy trình rotation encryption key.

Encryption at rest bảo vệ dữ liệu lưu trữ khi backing store hoặc disk bị truy cập trái phép trong một số tình huống. Nó không ngăn principal có quyền hợp lệ đọc secret qua Kubernetes API, cũng không bảo vệ secret sau khi ứng dụng đã nhận được giá trị.

### 3.3. API server và TLS

Kết nối tới Kubernetes API cần được bảo vệ bằng TLS và xác thực client phù hợp. Kiểm soát quyền theo RBAC và admission policy; không expose API server rộng hơn nhu cầu. Bảo vệ audit log vì log có thể chứa metadata về secret access, nhưng không nên ghi raw secret value.

### 3.4. Immutable Secret

Kubernetes hỗ trợ Secret immutable để ngăn cập nhật dữ liệu của object đó sau khi tạo. Đây có thể là biện pháp giảm thay đổi ngoài ý muốn, nhưng không thay thế rotation. Khi cần đổi giá trị, quy trình có thể tạo version/object mới và cập nhật workload tham chiếu theo rollout có kiểm soát.

## 4. RBAC và quyền truy cập Secret

Quyền Kubernetes API là một trong những ranh giới quan trọng nhất đối với Secret.

### 4.1. Các quyền nhạy cảm

Các verb như `get`, `list` và `watch` trên resource Secret có thể làm lộ giá trị. `create`, `update`, `patch` và `delete` có thể cho phép thay đổi credential, tạo đường truy cập hoặc làm gián đoạn ứng dụng.

Quyền tạo pod, deployment, job hoặc workload trong namespace cũng cần được xem xét: người có thể tạo workload có thể tìm cách khiến workload đó sử dụng Secret trong namespace, tùy cấu hình và các kiểm soát khác. Vì vậy, chỉ rà soát quyền đọc Secret trực tiếp là chưa đủ.

### 4.2. Least privilege

- Không cấp `cluster-admin` cho ứng dụng hoặc pipeline thông thường.
- Tránh `list`/`watch` Secret nếu chỉ cần đọc một object cụ thể.
- Dùng Role/RoleBinding trong namespace thay vì ClusterRoleBinding rộng khi phù hợp.
- Tách quyền quản lý Secret khỏi quyền triển khai workload.
- Tách quyền đọc secret production khỏi staging/development.
- Không dùng service account chung cho nhiều ứng dụng.
- Review quyền của controller, operator và CI runner.

### 4.3. Service account

Mỗi workload nên dùng service account có mục đích rõ. Không tự động gán quyền đọc toàn bộ Secret trong namespace cho service account chỉ để một ứng dụng lấy được một credential.

Kiểm tra RoleBinding, ClusterRoleBinding, group mapping và quyền kế thừa. Quyền hiệu lực có thể rộng hơn biểu hiện trong một manifest riêng lẻ.

### 4.4. Namespace không phải ranh giới bảo mật tuyệt đối

Namespace giúp tổ chức tài nguyên và áp dụng policy, nhưng không tự động tạo isolation hoàn chỉnh. Quyền cluster-wide, node compromise, privileged pod hoặc quyền tạo workload có thể vượt qua kỳ vọng cô lập.

Kết hợp RBAC, Pod Security, network policy, admission control, node isolation và workload identity theo threat model.

## 5. Service account token và projected token

Pod có thể nhận service account token để gọi Kubernetes API hoặc dịch vụ hỗ trợ xác minh token.

### 5.1. Automount

Nếu workload không cần gọi Kubernetes API, cân nhắc tắt tự động mount service account token ở cấp service account hoặc pod. Giảm số workload có credential truy cập API.

Nếu ứng dụng cần token, cấp quyền và audience phù hợp thay vì dùng một token có khả năng truy cập rộng.

### 5.2. Bound, short-lived token

Projected service account token có thể được giới hạn thời gian và audience, đồng thời gắn với workload context. Điều này giảm rủi ro của token dài hạn dùng rộng.

- Dùng token lifetime phù hợp.
- Chọn audience cụ thể.
- Đảm bảo ứng dụng reload token khi được làm mới.
- Không copy token vào image hoặc persistent volume.
- Không ghi token vào log hoặc trace.
- Thu hồi hoặc vô hiệu hóa quyền khi workload không còn cần.

### 5.3. Legacy token

Một số môi trường có thể còn token service account dài hạn hoặc secret token kiểu cũ. Inventory chúng, đánh giá mức độ sử dụng và chuyển sang projected token khi tương thích. Không xóa token cũ trước khi xác định consumer và quy trình migration.

## 6. Đưa Secret vào container

Cách phân phối secret ảnh hưởng đến khả năng lộ qua process, filesystem, log và công cụ debug.

### 6.1. Environment variable

Environment variable thuận tiện nhưng có thể bị lộ qua:

- Process inspection tùy quyền và hệ điều hành.
- Diagnostic dump hoặc crash report.
- Debug endpoint và support tooling.
- Log do ứng dụng in toàn bộ environment.
- Child process kế thừa environment.
- CI/CD hoặc orchestrator metadata.

Nếu dùng environment variable, chỉ đưa các biến cần thiết, giới hạn quyền đọc process, không log environment và tránh truyền secret cho process con không cần.

### 6.2. Mounted file

Mount secret thành file có thể giúp ứng dụng đọc theo cơ chế file permission và hỗ trợ cập nhật theo cách của nền tảng. Tuy nhiên, file vẫn có thể bị đọc bởi process có quyền phù hợp hoặc bị copy vào log, temporary file hay backup.

- Mount read-only khi có thể.
- Giới hạn path và file permission.
- Chỉ mount vào container cần dùng.
- Không mount toàn bộ Secret vào mọi container trong pod.
- Tránh mount vào web root hoặc thư mục có thể tải công khai.
- Xác định ứng dụng có tự reload khi file thay đổi không.

### 6.3. Init container và sidecar

Init container có thể lấy hoặc biến đổi secret trước khi ứng dụng chạy; sidecar có thể refresh credential. Cần kiểm tra quyền service account, shared volume, log, image và khả năng đọc secret của từng container.

Không giả định container trong cùng pod có mức trust giống nhau. Pod-level shared network và volume có thể tạo đường truy cập chéo.

### 6.4. Không bake secret vào image

Không đưa secret vào Dockerfile `ARG`, `ENV`, build context, source layer hoặc image filesystem. Xóa secret ở một layer sau đó không đảm bảo secret biến mất khỏi layer trước.

Dùng BuildKit secret mount hoặc cơ chế build secret của nền tảng phù hợp cho thao tác build cần credential, bảo đảm secret không được ghi vào output image hoặc log. Runtime secret nên được cấp khi workload chạy.

## 7. External secret manager

External secret manager cung cấp nơi lưu trữ, kiểm soát truy cập, rotation và audit tập trung. Ví dụ gồm dịch vụ quản lý secret của cloud provider hoặc hệ thống như HashiCorp Vault.

### 7.1. Mô hình tích hợp

- Ứng dụng gọi secret manager trực tiếp bằng workload identity.
- External Secrets Operator đồng bộ giá trị từ secret manager thành Kubernetes Secret.
- Secrets Store CSI Driver mount giá trị từ provider vào pod.
- Một agent/sidecar lấy và làm mới credential theo policy.

Mỗi mô hình có trade-off khác nhau về bản sao dữ liệu, quyền API, độ sẵn sàng, rotation và cách ứng dụng reload.

### 7.2. Ưu điểm và giới hạn

Secret manager có thể cung cấp access policy tập trung, audit, version, rotation và secret ngắn hạn. Tuy nhiên, nếu giá trị được đồng bộ thành Kubernetes Secret, nó vẫn tồn tại trong Kubernetes API/etcd và chịu các yêu cầu bảo vệ tương ứng.

CSI mount có thể giảm nhu cầu lưu bản sao dưới dạng Secret object, nhưng file mount và node/plugin vẫn là thành phần cần bảo vệ. Ứng dụng vẫn có thể làm lộ giá trị sau khi đọc.

### 7.3. Workload identity

Ưu tiên workload identity hoặc federation để workload xác thực với secret manager mà không cần bootstrap bằng static cloud key. Trust policy phải ràng buộc đúng cluster, namespace, service account, audience và môi trường.

Không cấp một identity có thể đọc mọi secret cho tất cả workload.

### 7.4. Availability và cache

Nếu secret manager tạm thời không khả dụng, ứng dụng có thể không khởi động hoặc không refresh được credential. Xác định rõ cache, retry, timeout và fail behavior. Không ghi credential vào cache không bảo vệ chỉ để duy trì availability.

## 8. Rotation, versioning và revocation

Secret cần vòng đời có thể quản lý. Một secret không có owner hoặc không có cách thu hồi sẽ trở thành rủi ro tồn tại lâu dài.

### 8.1. Rotation

Rotation thay giá trị credential bằng version mới và chuyển workload sang sử dụng. Quy trình cần phối hợp với hệ thống đích để tránh downtime.

Các bước thường gồm:

1. Tạo credential mới với quyền phù hợp.
2. Cập nhật secret manager hoặc nguồn phân phối.
3. Cho workload nhận và reload version mới.
4. Xác minh kết nối bằng credential mới.
5. Thu hồi credential cũ.
6. Kiểm tra log và consumer còn dùng version cũ.

### 8.2. Atomic rollout

Với workload nhiều replica, cần tránh trạng thái một phần dùng credential mới, phần khác dùng credential cũ khi hệ thống đích không hỗ trợ cả hai đồng thời. Dùng versioning, rollout strategy và readiness check để chuyển đổi an toàn.

### 8.3. Rotation tự động

Có thể tự động rotation database password, API token hoặc certificate nếu provider và ứng dụng hỗ trợ. Kiểm tra ứng dụng có đọc lại file/token hay chỉ đọc một lần khi khởi động.

### 8.4. Revocation

Khi secret bị lộ:

- Revoke credential ở hệ thống phát hành.
- Vô hiệu hóa session/token nếu hỗ trợ.
- Thay key và cập nhật consumer.
- Xóa bản sao trong nơi lưu trữ có thể kiểm soát.
- Kiểm tra log, image, backup và artifact.
- Xác minh credential cũ không còn dùng được.

Xóa Secret object khỏi Kubernetes không thu hồi credential ở database, cloud API hoặc dịch vụ bên ngoài. Thu hồi phải thực hiện tại hệ thống chấp nhận credential.

## 9. TLS certificate và cryptographic key

TLS certificate và private key thường được phân phối dưới dạng Secret hoặc qua CSI/secret manager.

### 9.1. Certificate và private key

Certificate công khai thường không cần giữ bí mật như private key, nhưng tính toàn vẹn và nguồn phát hành vẫn quan trọng. Private key phải được bảo vệ khỏi đọc trái phép và không được đưa vào image hoặc repository.

### 9.2. Certificate lifecycle

- Phát hành từ CA được tin cậy.
- Ràng buộc subject/SAN với workload và hostname.
- Đặt thời hạn hợp lý.
- Rotation trước expiry.
- Theo dõi renewal failure.
- Thu hồi hoặc thay trust khi key bị compromise.
- Xác minh mọi replica đã nhận certificate mới.

### 9.3. Encryption key khác với application credential

Encryption key có thể cần giữ khả năng giải mã dữ liệu cũ trong thời gian dài. Rotation có thể yêu cầu envelope encryption, key version và re-encryption. Không thay key một cách tùy tiện khiến dữ liệu không thể khôi phục.

### 9.4. HSM và KMS

Với signing/encryption key có giá trị cao, cân nhắc KMS hoặc HSM để giới hạn khả năng export key. Ứng dụng có thể gọi thao tác ký hoặc giải mã qua API mà không cần đọc private key thô. Quyền gọi KMS cũng cần least privilege và audit.

## 10. CI/CD và GitOps

Pipeline có thể cần credential để pull dependency, push image, deploy cluster hoặc truy cập secret manager. Đây là đường dễ làm lộ secret nếu quyền và log không được giới hạn.

### 10.1. Source control

- Không commit secret plaintext.
- Không đưa secret vào ví dụ, test fixture hoặc issue.
- Dùng secret scanning và pre-commit control.
- Nếu secret đã commit, revoke/rotate trước; xóa lịch sử không thay thế thu hồi.
- Bảo vệ repository, branch, deploy key và CI configuration.

### 10.2. CI/CD variable

- Dùng secret store tích hợp của nền tảng.
- Scope variable theo project, environment và job.
- Không expose secret cho pipeline từ fork hoặc untrusted pull request.
- Masking không đảm bảo mọi dạng biến đổi đều được che.
- Không bật shell tracing hoặc debug output khi xử lý secret.
- Dùng credential ngắn hạn và workload federation khi hỗ trợ.

### 10.3. GitOps và encrypted secret

Nếu dùng SOPS, Sealed Secrets hoặc cơ chế tương đương, kiểm tra key management, decryption boundary và quyền controller. File mã hóa trong Git vẫn cần bảo vệ key giải mã và quy trình review.

Không đưa plaintext vào rendered manifest, artifact hoặc diff của pipeline.

### 10.4. Build và deploy identity

Tách quyền build image, push registry và deploy workload. Runner không nên có quyền đọc mọi production secret. Dùng identity theo job và thời hạn ngắn, audit thao tác và bảo vệ runner khỏi job không tin cậy.

## 11. Container image, registry và backup

### 11.1. Image layer

Secret có thể bị giữ lại trong image layer, build cache, artifact hoặc metadata. Scan image và build context; kiểm tra lịch sử layer khi xử lý sự cố. Nếu secret đã từng nằm trong image, phát hành image mới và rotate credential.

### 11.2. Registry credential

Dùng imagePullSecret hoặc cơ chế identity của registry theo nền tảng. Chỉ cấp quyền pull cho namespace/workload cần thiết; không dùng credential có quyền push/admin chỉ để pull image.

### 11.3. Backup và snapshot

Backup etcd, persistent volume, secret manager export và cluster backup có thể chứa secret. Bảo vệ bằng encryption, access control, retention và audit. Kiểm tra ai có quyền restore hoặc tải backup; restore environment cần giữ nguyên kiểm soát secret.

### 11.4. Artifact và support bundle

Diagnostic bundle, helm render output, support archive và crash dump có thể chứa secret. Redact trước khi chia sẻ; giới hạn quyền truy cập và thời hạn lưu. Không gửi bundle đầy đủ qua kênh không được phê duyệt.

## 12. Multi-tenancy và phân tách môi trường

### 12.1. Namespace và tenant boundary

Tách Secret theo namespace và service. Dùng RBAC, network policy, admission policy và node isolation phù hợp. Namespace riêng không tự động bảo vệ nếu principal có quyền cluster-wide hoặc có thể tạo workload tùy ý.

### 12.2. Production và non-production

Không dùng chung credential production với development/test. Tạo secret riêng theo môi trường và hạn chế dữ liệu production trong môi trường thử nghiệm.

### 12.3. Shared service

Nếu nhiều workload dùng một secret chung, việc thu hồi hoặc điều tra sẽ khó xác định consumer. Tách credential theo workload hoặc tenant khi có thể; nếu bắt buộc dùng chung, ghi rõ owner và consumer inventory.

### 12.4. Tenant-controlled workload

Nếu tenant có thể triển khai pod hoặc job, coi tenant là một trust boundary riêng. Hạn chế khả năng mount secret của namespace khác, tạo privileged pod, dùng hostPath hoặc truy cập node credential.

## 13. Admission control và policy guardrails

Admission control giúp ngăn cấu hình nguy hiểm trước khi resource được lưu vào API server.

### 13.1. Policy cần xem xét

- Cấm secret plaintext trong manifest hoặc annotation theo policy.
- Hạn chế pod service account và automount token.
- Cấm privileged container, hostPath hoặc host namespace ngoài ngoại lệ.
- Hạn chế mount secret theo allowlist.
- Yêu cầu image từ registry được phê duyệt.
- Bắt buộc security context và read-only filesystem khi phù hợp.
- Kiểm soát namespace và label dùng cho workload identity.
- Cấm env/log/debug config có thể làm lộ credential.

### 13.2. Policy không thay thế RBAC

Admission policy đánh giá resource khi tạo/sửa; RBAC quyết định ai có thể gọi API. Cần kết hợp cả hai. Một policy tốt nhưng principal có quyền sửa hoặc tắt policy vẫn có thể bị vô hiệu hóa.

### 13.3. Exception

Ngoại lệ cần có owner, lý do, scope, thời hạn và review. Tránh label bypass có thể tự gán bởi người triển khai workload nếu không có admission control bảo vệ.

## 14. Logging, monitoring và audit

### 14.1. Không ghi secret value

Không log password, token, private key, certificate private material hoặc nội dung Secret. Masking theo tên field không đủ nếu ứng dụng log object toàn bộ hoặc secret được encode/biến đổi.

### 14.2. Sự kiện cần theo dõi

- Secret create/update/delete và access qua API.
- RBAC/RoleBinding thay đổi liên quan Secret.
- Pod mới mount secret nhạy cảm.
- Service account token issuance và access bất thường.
- Secret manager read/rotation/revoke.
- CI variable hoặc deploy identity thay đổi.
- Image có secret scan finding.
- etcd encryption config hoặc KMS key policy thay đổi.
- Backup/restore và export secret.
- Admission policy bị sửa hoặc bị disable.

### 14.3. Dấu hiệu cần cảnh báo

- Principal đọc nhiều Secret không thuộc workload của nó.
- Một service account bắt đầu list/watch secrets.
- Pod mới dùng hostPath hoặc privileged mode.
- Secret bị truy cập từ namespace/environment bất thường.
- Credential cũ tiếp tục được dùng sau rotation.
- Token xuất hiện trong log hoặc support bundle.
- Một pipeline từ fork/untrusted branch có quyền production.
- Secret manager có spike truy cập hoặc truy cập ngoài thời gian bình thường.

### 14.4. Audit log

Kubernetes audit policy cần ghi đủ actor, verb, resource, namespace và object reference để điều tra, nhưng tránh cấu hình ghi raw request/response body của Secret. Audit log cũng cần quyền truy cập, retention và integrity protection phù hợp.

## 15. Kiểm thử Secret có phạm vi

Kiểm thử cần xác định cluster, namespace, workload, secret manager, repository, pipeline và môi trường. Dùng credential thử nghiệm có quyền tối thiểu; không đọc hoặc trích xuất secret production ngoài phạm vi phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Storage | etcd encryption at rest | Secret được mã hóa theo baseline |
| Encoding | Kubernetes Secret data Base64 | Không coi Base64 là encryption |
| RBAC | Principal không cần quyền get/list/watch | Bị từ chối |
| Workload creation | User có thể tạo pod dùng Secret ngoài nhiệm vụ | Bị chặn theo policy |
| Service account | Workload không cần API token | Automount bị tắt |
| Token | Projected token audience/lifetime | Giới hạn theo workload |
| Delivery | Secret mount vào container | Chỉ container cần thiết nhận |
| Environment | Process/log/debug output | Không lộ credential |
| Image | Secret trong Dockerfile/layer/build cache | Không có secret trong artifact |
| External manager | Workload identity và secret access | Chỉ đọc secret được phép |
| Rotation | Đổi credential và reload ứng dụng | Chuyển đổi không gián đoạn ngoài dự kiến |
| Revocation | Credential cũ sau khi thu hồi | Không còn sử dụng được |
| CI/CD | Fork/untrusted job truy cập production secret | Bị ngăn |
| Backup | etcd/volume/secret backup | Encryption và access control phù hợp |
| Multi-tenancy | Workload tenant A đọc secret tenant B | Bị từ chối |
| Admission | Pod privileged/hostPath hoặc secret mount trái policy | Bị từ chối hoặc yêu cầu exception |
| Logging | Secret xuất hiện trong log/trace/support bundle | Được redacted hoặc không ghi |
| Incident response | Secret compromise | Có quy trình revoke, rotate và xác minh |

### 15.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm Secret type hoặc workload mới.
- Thay RBAC, service account hoặc namespace.
- Bật/tắt encryption at rest hoặc thay KMS key.
- Thay external secret manager, CSI driver hoặc operator.
- Thay cách inject secret vào container.
- Thay CI/CD, GitOps hoặc image build pipeline.
- Thay rotation, token lifetime hoặc workload identity.
- Thay backup, audit hoặc admission policy.

Mỗi phát hiện cần gắn với secret identifier (không ghi value), workload, namespace, principal, môi trường, policy, bằng chứng và kết quả xác minh lại.

## 16. Ví dụ: cấp database credential cho workload

Một ứng dụng chạy trong Kubernetes cần kết nối tới database. Ứng dụng chỉ cần quyền đọc và ghi vào schema nghiệp vụ của nó.

### 16.1. Thiết kế có rủi ro

- Database password được commit vào repository.
- Dockerfile đưa password vào image environment.
- Nhiều ứng dụng dùng chung một database admin account.
- Kubernetes service account có quyền list toàn bộ Secret.
- Secret được mount vào mọi container trong pod.
- Ứng dụng log connection string khi kết nối lỗi.
- Không có rotation hoặc quy trình thu hồi.

Nếu repository, image hoặc pod bị truy cập trái phép, credential có thể bị lấy và dùng ngoài workload ban đầu.

### 16.2. Thiết kế an toàn hơn

- Database tạo credential riêng cho workload, chỉ có quyền trên schema cần thiết.
- Credential được lưu trong secret manager.
- Workload dùng identity federation để xác thực với secret manager.
- CSI driver hoặc cơ chế phù hợp mount secret read-only vào container cần dùng.
- Service account không có quyền đọc Secret API nếu không cần.
- Container không cần credential không được mount.
- Ứng dụng đọc file, không log giá trị hoặc connection string đầy đủ.
- Rotation theo version; ứng dụng reload và kiểm tra kết nối trước khi revoke credential cũ.
- Audit secret access và cảnh báo truy cập bất thường.

### 16.3. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Source/CI | Không commit secret, scan repository và build context |
| Identity | Workload identity riêng, audience và trust condition rõ |
| Secret manager | Policy theo workload, version và audit |
| Kubernetes | RBAC tối thiểu, namespace và admission policy |
| Delivery | CSI/mount read-only, chỉ container cần dùng |
| Application | Không log, reload/rotation và connection handling |
| Database | Credential riêng, schema-level privilege và TLS |
| Operations | Rotation, revoke, monitoring và incident response |

## 17. Sai lầm thường gặp

- **Coi Base64 là mã hóa:** ai có dữ liệu đều có thể decode.
- **Cho rằng Kubernetes Secret tự được mã hóa trong etcd:** cần xác minh encryption at rest và key provider.
- **Cấp quyền list/watch Secret rộng:** có thể làm lộ nhiều credential cùng lúc.
- **Bỏ qua quyền tạo pod:** principal có thể gián tiếp sử dụng Secret trong namespace.
- **Dùng service account chung:** khó phân tách và thu hồi quyền.
- **Mount Secret vào mọi container:** mở rộng số process có thể đọc credential.
- **Đặt secret trong environment mà không đánh giá:** có thể lộ qua process, debug hoặc child process.
- **Bake secret vào image:** secret có thể tồn tại trong layer và cache.
- **Tin external secret manager giải quyết mọi thứ:** secret vẫn có thể được copy hoặc lộ sau khi workload nhận.
- **Không rotation:** credential bị lộ có thể tiếp tục dùng lâu dài.
- **Chỉ xóa Kubernetes Secret khi có sự cố:** credential ở hệ thống đích có thể vẫn còn hiệu lực.
- **Không tách production/non-production:** credential thử nghiệm có thể mở đường vào production.
- **Log connection string:** có thể chứa username/password hoặc token.
- **Không bảo vệ backup etcd:** backup có thể chứa toàn bộ Secret object.
- **Không kiểm soát pipeline:** CI runner có thể đọc nhiều secret hơn ứng dụng.
- **Coi namespace là isolation tuyệt đối:** cluster-level permission và node compromise có thể vượt ranh giới.

## 18. Checklist rà soát Secret

- [ ] Secret được phân loại theo mục đích, độ nhạy cảm, owner và môi trường.
- [ ] Có inventory consumer và nơi lưu trữ của từng secret.
- [ ] Không commit secret plaintext vào source, manifest hoặc tài liệu.
- [ ] Kubernetes Secret Base64 không bị coi là encryption.
- [ ] Encryption at rest cho etcd được cấu hình và kiểm tra.
- [ ] KMS/encryption key có owner, rotation và recovery plan.
- [ ] RBAC get/list/watch/create/update/patch/delete được giới hạn.
- [ ] Quyền tạo workload được xem xét như khả năng sử dụng Secret trong namespace.
- [ ] Service account riêng và automount token tắt khi không cần.
- [ ] Projected token có audience và lifetime phù hợp.
- [ ] Secret chỉ được mount vào container cần thiết và read-only khi có thể.
- [ ] Environment, filesystem, debug, crash dump và child process không làm lộ secret.
- [ ] Secret không nằm trong image layer, build cache hoặc artifact.
- [ ] External secret manager dùng workload identity và policy tối thiểu.
- [ ] CSI/External Secrets integration có kiểm soát bản sao, cache và rotation.
- [ ] Rotation được kiểm thử; ứng dụng có thể reload version mới.
- [ ] Revocation thực hiện tại hệ thống phát hành credential.
- [ ] TLS/private key và encryption key có lifecycle riêng.
- [ ] CI/CD, GitOps, registry và runner không có quyền quá rộng.
- [ ] Backup, etcd snapshot và support bundle được mã hóa, kiểm soát và retention.
- [ ] Namespace/tenant và production/non-production được phân tách.
- [ ] Admission policy ngăn cấu hình nguy hiểm và exception có owner.
- [ ] Log, trace và audit không ghi raw secret value.
- [ ] Có alert cho truy cập bất thường, RBAC drift và credential cũ.
- [ ] Có quy trình incident response, revoke, rotate và xác minh lại.

## Kết luận

Secret là credential và key có thể mở quyền truy cập tới ứng dụng, cluster và dịch vụ cloud. Trong container/Kubernetes, rủi ro trải dài từ source control, CI/CD, Kubernetes API và etcd tới node, volume, process, log và backup. Bảo vệ hiệu quả cần RBAC least privilege, workload identity, encryption at rest, phân phối có kiểm soát, rotation/revocation và audit. Kubernetes Secret chỉ là cơ chế lưu và cung cấp dữ liệu; Base64 không phải encryption, namespace không phải ranh giới tuyệt đối và external secret manager không loại bỏ trách nhiệm bảo vệ sau khi workload nhận giá trị. Khi mỗi secret có owner, consumer, scope và vòng đời rõ ràng, tổ chức có thể giảm rò rỉ credential và giới hạn tác động khi workload hoặc pipeline bị xâm nhập.

