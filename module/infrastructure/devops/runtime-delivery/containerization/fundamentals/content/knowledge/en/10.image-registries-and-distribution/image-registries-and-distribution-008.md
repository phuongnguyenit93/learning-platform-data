# Registry và phân phối image có kiểm soát

## Phân quyền đọc hoặc ghi repository theo vai trò sử dụng

Registry lưu trữ image và cung cấp API để client push, pull hoặc tra cứu manifest và layer. Trong một tổ chức, không phải người dùng hay pipeline nào cũng cần quyền giống nhau: người triển khai production thường chỉ cần đọc image đã phát hành; pipeline build cần ghi vào repository của ứng dụng; nhóm vận hành registry có thể cần quản lý project, retention hoặc quyền thành viên. Phân quyền theo vai trò giúp giới hạn hành động ở đúng repository và đúng nhóm trách nhiệm.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Phân quyền repository là một phần của chuỗi cung ứng container: kiểm soát ai được đọc image, ai được phát hành artifact mới và ai được quản trị quyền truy cập giúp giảm nguy cơ lộ mã nguồn, ghi đè image hoặc đưa image không được phép vào môi trường chạy.

### 1. Xác thực và phân quyền là hai bước khác nhau

Khi client truy cập registry, cần phân biệt hai câu hỏi:

- **Authentication (xác thực):** client là ai? Registry hoặc hệ thống định danh kiểm tra thông tin đăng nhập, token, chứng thư hoặc danh tính workload.
- **Authorization (phân quyền):** danh tính đó được phép làm gì trên repository/project cụ thể? Hệ thống kiểm tra vai trò, policy và phạm vi hành động.

Đăng nhập thành công không có nghĩa người dùng được push vào mọi repository. Một token có thể hợp lệ nhưng chỉ được phép pull từ một số repository. Tương tự, quyền truy cập registry host không tự động cấp quyền đọc hoặc ghi mọi image.

Luồng khái quát:

```mermaid
flowchart TD
    C[Docker client / CI workload] --> A[Authentication]
    A -->|Danh tính hợp lệ| I[Identity và group membership]
    I --> Z[Authorization policy / RBAC]
    Z -->|Repository + action được phép| T[Token hoặc quyền truy cập]
    T --> R[Registry API]
    Z -->|Không đủ quyền| D[403 DENIED]
    A -->|Thông tin không hợp lệ| U[401 UNAUTHORIZED]
```

Thông báo `unauthorized` thường liên quan đến xác thực hoặc token không hợp lệ/thiếu scope; `denied` thường cho biết danh tính đã được nhận diện nhưng không có quyền thực hiện hành động. Cách registry biểu diễn lỗi có thể khác nhau, nên cần xem HTTP status, response body và log phía registry.

### 2. Các hành động phổ biến trên repository

Quyền nên được chia theo hành động thực tế thay vì gộp tất cả vào một quyền “registry access”.

| Hành động | Ý nghĩa | Ví dụ tình huống |
|---|---|---|
| Pull/read | Đọc manifest, tải config và các layer | Node triển khai production tải image đã phát hành |
| Push/write | Đẩy manifest/layer và tạo hoặc cập nhật tag | CI build phát hành image mới |
| Delete | Xóa tag, manifest hoặc artifact theo khả năng registry | Quản trị viên dọn image theo retention policy |
| List/catalog | Liệt kê project hoặc repository | Công cụ kiểm kê image trong phạm vi được cấp |
| Manage repository | Tạo repository, cấu hình policy hoặc metadata | Maintainer quản lý repository của nhóm |
| Manage members/roles | Cấp hoặc thu hồi quyền người dùng và robot account | Project administrator quản lý thành viên |

Không phải registry nào cũng cung cấp từng quyền thành một action riêng. Có nền tảng gộp delete với write hoặc chỉ cho phép xóa qua role quản trị. Cần kiểm tra mô hình quyền cụ thể của registry đang dùng.

### 3. Nguyên tắc phân quyền theo vai trò (RBAC)

Role-Based Access Control (RBAC) gán các quyền cho vai trò, sau đó gán người dùng hoặc workload vào vai trò phù hợp. Thay vì cấp từng quyền riêng lẻ cho mỗi người, tổ chức định nghĩa các vai trò tiêu chuẩn và áp dụng ở phạm vi project, namespace hoặc repository.

Một ma trận vai trò tham khảo:

| Vai trò | Pull | Push | Delete | Quản lý thành viên/policy |
|---|---:|---:|---:|---:|
| Consumer / Runtime | Có | Không | Không | Không |
| Developer | Có | Có, trong repository được giao | Không mặc định | Không |
| CI Publisher | Có thể cần | Có, chỉ repository đích | Không | Không |
| Maintainer | Có | Có | Theo policy | Có thể quản lý cấu hình repository |
| Registry/Project Admin | Có | Có | Có | Có |

Đây là mô hình thiết kế tham khảo, không phải tên role chuẩn chung của mọi registry. Ví dụ, một nền tảng có thể đặt tên `Reader`, `Developer`, `Maintainer`, `Project Admin`; nền tảng khác dùng IAM policy hoặc quyền package. Hãy ánh xạ nhu cầu công việc vào khả năng thật của sản phẩm.

### 4. Phân quyền ở cấp nào?

Registry có thể tổ chức quyền theo nhiều cấp:

- **Registry instance:** quyền quản trị toàn bộ registry, cấu hình storage, authentication provider hoặc replication.
- **Project/namespace:** nhóm repository cùng chủ sở hữu, môi trường hoặc đơn vị phát triển.
- **Repository:** một image cụ thể hoặc một đường dẫn repository.
- **Artifact/tag:** một số nền tảng hỗ trợ policy chi tiết theo artifact, tag pattern hoặc immutable tag.

Nên cấp quyền ở phạm vi hẹp nhất đáp ứng công việc. Nếu developer chỉ duy trì `payments/api`, không nên mặc định cấp quyền ghi toàn bộ `platform/*`. Nếu node production chỉ cần tải `orders-api`, credential pull nên giới hạn vào repository đó hoặc một nhóm repository cần thiết.

Một registry có thể chỉ hỗ trợ RBAC ở cấp project, không phải repository. Trong trường hợp đó, tổ chức có thể chia project theo ranh giới tin cậy hoặc dùng policy bổ sung nếu nền tảng hỗ trợ. Không nên giả định mọi registry đều có quyền granular giống nhau.

### 5. Quyền pull: ai được phép đọc image?

Pull cho phép client đọc manifest và tải các layer của image. Quyền này thường cần cho:

- Developer tải image để chạy thử hoặc debug.
- CI job tải base image và dependency image.
- Kubernetes node hoặc container runtime tải image khi tạo Pod.
- Máy chủ production pull image đã được phát hành.
- Scanner tải image để phân tích lỗ hổng.

Quyền đọc cũng có rủi ro: người có pull access có thể tải các layer và kiểm tra nội dung image. Nếu image vô tình chứa source code, file cấu hình, certificate hoặc secret, người đọc có thể trích xuất chúng. Vì vậy, repository private không thay thế việc kiểm soát nội dung image và loại bỏ secret khỏi build context/layer.

Ví dụ, một runtime account chỉ cần pull:

```text
registry.example.com/payments/orders-api
    actions: pull
```

Credential của runtime không nên có quyền push hoặc delete. Nếu credential bị lộ từ node hoặc manifest triển khai, kẻ tấn công vẫn bị giới hạn trong khả năng đọc repository đã cấp, thay vì có thể thay thế image được triển khai.

### 6. Quyền push: ai được phép phát hành image?

Push cho phép client tải layer lên registry và tạo/cập nhật manifest hoặc tag theo policy. Quyền này thường cần cho pipeline CI/CD, bot phát hành hoặc developer được giao trách nhiệm publish.

Push access có mức ảnh hưởng cao hơn pull vì người ghi có thể phát hành nội dung mới. Nếu tag như `stable` hoặc `production` có thể bị di chuyển, người có quyền push có thể thay đổi artifact mà downstream consumer tải bằng tag đó. Một image độc hại hoặc build sai có thể đi vào môi trường triển khai.

Nên áp dụng:

- Chỉ pipeline hoặc nhóm phát hành được push vào repository production.
- Tách quyền push khỏi quyền delete nếu registry hỗ trợ.
- Dùng protected/immutable tags cho release đã công bố khi nền tảng hỗ trợ.
- Ghi nhận digest sau push và triển khai theo digest trong môi trường cần tính bất biến.
- Yêu cầu scan, test, signature hoặc approval trước khi cập nhật tag phát hành.
- Không dùng credential quản trị toàn registry trong pipeline build thông thường.

Ví dụ scope của một publisher:

```text
repository: payments/orders-api
actions: pull, push
```

Một số registry yêu cầu quyền `pull` kèm `push` vì client cần kiểm tra blob đã tồn tại hoặc đọc manifest trong quá trình push. Đây không có nghĩa pipeline cần quyền ghi mọi repository khác.

### 7. Delete và quản trị repository nên là quyền riêng

Xóa image hoặc tag có thể làm gián đoạn deploy/rollback, phá vỡ quy trình điều tra hoặc làm mất artifact được tham chiếu trong manifest triển khai cũ. Không nên gộp delete với quyền push nếu nền tảng cho phép tách riêng.

Quyền delete thường chỉ cấp cho maintainer hoặc automation dọn dẹp được kiểm soát. Trước khi xóa, cần có retention policy, xác định tag/digest còn được triển khai hay không, và bảo đảm có bản lưu hoặc quy trình khôi phục phù hợp.

Các thao tác quản trị khác như tạo repository, thay đổi visibility, cấu hình replication, scan policy, retention, immutable tags hoặc cấp thành viên nên giới hạn ở project/registry admin. Developer cần publish image không nhất thiết cần quản lý thành viên hay policy.

### 8. Cơ chế token scope trong OCI/Docker Registry

Một số registry triển khai mô hình Bearer token theo Docker Registry authentication flow. Client gửi yêu cầu tới registry; registry có thể trả `401` cùng `WWW-Authenticate` chỉ định token service và scope cần thiết. Client lấy token từ authorization service bằng thông tin đăng nhập, sau đó gửi lại yêu cầu với bearer token.

Scope thường mô tả resource và action. Ví dụ:

```text
repository:payments/orders-api:pull
repository:payments/orders-api:pull,push
```

Scope đầu cho phép đọc repository `payments/orders-api`; scope thứ hai cho phép pull và push repository đó. Registry có thể dùng cú pháp, token service và policy khác nhau; đây là ví dụ theo mô hình Docker Registry token authentication.

Quy trình đơn giản:

1. Client yêu cầu manifest hoặc layer từ registry.
2. Registry trả challenge cho biết realm, service và scope cần thiết.
3. Client xác thực với token service bằng credential đã cấu hình.
4. Token service kiểm tra danh tính và authorization policy.
5. Token được cấp với tập scope được cho phép.
6. Client gọi registry API bằng bearer token.

Nếu người dùng yêu cầu `push` nhưng policy chỉ cấp `pull`, thao tác push sẽ bị từ chối. Token có thể có thời hạn ngắn; client cần lấy token mới khi hết hạn. Credential đăng nhập và bearer token là hai đối tượng khác nhau: credential dùng để lấy token, còn token giới hạn các action trong một khoảng thời gian.

### 9. Docker login không đồng nghĩa quyền quản trị registry

`docker login` lưu hoặc sử dụng thông tin xác thực để client làm việc với registry:

```bash
docker login registry.example.com
```

Sau khi login, client có thể thử pull hoặc push. Registry vẫn kiểm tra quyền trên repository và action. Người dùng đăng nhập thành công nhưng không có quyền push có thể pull được image nhưng push sẽ bị từ chối.

Với CI, dùng token hoặc robot account có scope giới hạn và truyền secret qua secret store của CI:

```bash
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin

docker pull registry.example.com/payments/orders-api:2.4.0
```

Tránh ghi token trực tiếp vào script, Dockerfile, command history hoặc log. Sau job, xóa credential khỏi runner dùng chung nếu cơ chế runner không tự cô lập hoặc dọn trạng thái đăng nhập.

### 10. Ví dụ phân quyền theo project trong Harbor

Harbor hỗ trợ project và role-based permissions. Tên role, khả năng cụ thể và một số quyền chi tiết có thể khác theo phiên bản/cấu hình, nhưng mô hình thường gặp gồm:

| Role Harbor (tham khảo) | Mục đích sử dụng | Quyền điển hình |
|---|---|---|
| Guest | Người cần tải image của project | Pull/read |
| Developer | Người phát triển/publish image | Pull và push |
| Maintainer | Người duy trì repository/project | Pull, push và một số thao tác quản lý/xóa theo phiên bản |
| Project Admin | Quản trị project | Quản lý thành viên, role và cấu hình project |

Ví dụ cách tổ chức:

- Project `payments`: developer team có quyền push/pull; nhóm runtime production chỉ có pull.
- Project `platform-base`: nhóm platform có quyền push; các team ứng dụng chỉ có pull để dùng base image đã duyệt.
- Project `sandbox`: developer có quyền rộng hơn để thử nghiệm, nhưng không được ghi vào project release production.

Không cấp quyền `Project Admin` cho pipeline chỉ cần push. Tạo robot account hoặc credential riêng cho CI với quyền project tối thiểu. Trước khi áp dụng, kiểm tra role matrix của phiên bản Harbor đang chạy và xác minh quyền bằng một tài khoản thử nghiệm.

### 11. Ví dụ GitHub Container Registry (GHCR)

GHCR tích hợp với mô hình package permissions của GitHub. Quyền đọc/ghi package có thể được kế thừa từ repository liên kết hoặc được quản lý độc lập theo cấu hình package. Token và workflow cần đúng quyền package.

Trong GitHub Actions, workflow thường khai báo quyền ở mức tối thiểu:

```yaml
permissions:
  contents: read
  packages: write

steps:
  - name: Log in to GHCR
    uses: docker/login-action@v3
    with:
      registry: ghcr.io
      username: ${{ github.actor }}
      password: ${{ secrets.GITHUB_TOKEN }}

  - name: Build and push
    uses: docker/build-push-action@v6
    with:
      context: .
      push: true
      tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
```

`packages: write` cho phép workflow ghi package theo quyền và liên kết package đã cấu hình; `contents: read` cho phép checkout source khi workflow cần. Workflow chỉ cần pull package thường có thể dùng `packages: read`. Với package private thuộc repository khác hoặc package có quyền độc lập, cần cấp quyền truy cập package cho repository/workflow phù hợp; chỉ khai báo scope token không tự vượt qua package ACL.

Không dùng PAT cá nhân có quyền rộng nếu `GITHUB_TOKEN` hoặc bot identity giới hạn hơn đáp ứng nhu cầu. Kiểm tra quyền package, visibility và liên kết repository theo cấu hình GHCR hiện tại.

### 12. Ví dụ Amazon ECR và IAM

Amazon ECR dùng IAM để kiểm soát các API registry. Một workload chỉ pull thường cần các hành động đọc như lấy authorization token và tải manifest/layer. Pipeline push cần thêm các hành động upload layer và tạo image manifest.

Các action IAM thường gặp:

| Mục đích | Action ví dụ |
|---|---|
| Lấy token xác thực | `ecr:GetAuthorizationToken` |
| Kiểm tra layer hoặc đọc image | `ecr:BatchCheckLayerAvailability`, `ecr:BatchGetImage`, `ecr:GetDownloadUrlForLayer` |
| Bắt đầu và tải layer | `ecr:InitiateLayerUpload`, `ecr:UploadLayerPart`, `ecr:CompleteLayerUpload` |
| Ghi manifest/tag | `ecr:PutImage` |
| Xóa image | `ecr:BatchDeleteImage` |

Policy nên giới hạn resource repository ARN cho các action hỗ trợ resource-level permission. `ecr:GetAuthorizationToken` thường cần resource `*`, trong khi nhiều action repository có thể giới hạn vào ARN của repository cụ thể. Cần đối chiếu IAM Service Authorization Reference của ECR để xác định action/resource/condition chính xác theo region và loại thao tác.

Một role cho node/runtime chỉ pull không nên có `PutImage` hoặc `BatchDeleteImage`. Một role CI publisher chỉ nên có quyền upload/publish vào repository của ứng dụng. Tách role theo môi trường hoặc repository giúp giảm phạm vi tác động khi credential bị lộ.

### 13. Robot account và workload identity

Robot account hoặc service account là danh tính kỹ thuật dùng bởi pipeline, node hoặc automation thay cho tài khoản cá nhân. Credential kỹ thuật nên có các đặc điểm:

- Được tạo cho một mục đích rõ ràng, ví dụ `ci-orders-publisher` hoặc `prod-cluster-puller`.
- Có quyền trên đúng project/repository cần thiết.
- Có thời hạn hoặc cơ chế rotation phù hợp.
- Không dùng chung giữa development, staging và production nếu các môi trường có ranh giới tin cậy khác nhau.
- Có thể thu hồi độc lập khi pipeline, cluster hoặc nhân sự thay đổi.
- Có log/audit để truy vết hoạt động push, pull, delete và thay đổi quyền.

Nếu nền tảng hỗ trợ workload identity hoặc federated identity, ưu tiên cấp token ngắn hạn từ danh tính workload thay vì lưu một password lâu dài. Ví dụ, cloud runner có thể nhận role thông qua OIDC federation; Kubernetes workload có thể dùng cơ chế identity của cloud provider để truy cập registry mà không phải nhúng credential tĩnh vào image.

Không nên đặt credential registry trong Dockerfile bằng `ARG` hoặc `ENV`. Nếu secret bị ghi vào layer hoặc image metadata, việc xóa biến ở bước sau không bảo đảm loại bỏ credential khỏi các layer cũ.

### 14. Phân quyền cho Kubernetes node và workload

Khi Kubernetes cần tải image private, node/container runtime phải có credential hoặc workload identity được registry chấp nhận. Một số cách triển khai thường gặp:

- `imagePullSecrets` tham chiếu tới Secret kiểu `kubernetes.io/dockerconfigjson` trong cùng namespace của Pod.
- Node identity hoặc cloud IAM role cho phép pull từ registry tích hợp.
- Credential provider plugin của kubelet lấy credential theo registry và workload policy.

Ví dụ khai báo `imagePullSecrets`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  imagePullSecrets:
    - name: registry-pull-credentials
  containers:
    - name: api
      image: registry.example.com/payments/orders-api:2.4.0
```

Secret cần tồn tại trong cùng namespace của Pod và chứa cấu hình xác thực đúng registry. Credential chỉ nên có quyền pull. Không cấp quyền push cho node chỉ vì node cần tải image.

`imagePullSecrets` phục vụ xác thực khi tải image; nó không tự cấp quyền push cho container process đang chạy. Nếu ứng dụng trong Pod cần push image, hãy cấp một workload identity riêng qua secret manager hoặc cơ chế identity của nền tảng và giới hạn scope vào repository đích.

### 15. Quyền registry và quyền truy cập Docker daemon khác nhau

Quyền pull/push repository không đồng nghĩa quyền quản trị container host. Docker daemon API thường có quyền rất cao trên host; người có quyền truy cập socket Docker có thể tạo container với mount hoặc quyền đặc biệt, từ đó tác động sâu tới host. Vì vậy:

- Không mount `/var/run/docker.sock` vào container chỉ để thuận tiện nếu không có thiết kế bảo mật rõ ràng.
- Không cấp quyền Docker daemon cho người chỉ cần pull image.
- Tách quyền registry khỏi quyền điều khiển runtime host.
- Bảo vệ endpoint daemon bằng cơ chế xác thực, TLS/SSH và authorization phù hợp.
- Dùng runner riêng hoặc workload identity để pipeline truy cập registry mà không cần quyền quản trị host ngoài nhu cầu.

Registry RBAC kiểm soát artifact trong registry; OS permission, Docker daemon access, Kubernetes RBAC và cloud IAM là các lớp quyền khác nhau. Cần thiết kế từng lớp theo trách nhiệm thực tế.

### 16. Quy trình cấp quyền theo vai trò

Một quy trình cấp quyền có kiểm soát có thể thực hiện như sau:

1. **Xác định danh tính:** người dùng, nhóm, robot account, CI runner, cluster node hoặc workload identity.
2. **Xác định repository:** registry host, project/namespace và repository chính xác.
3. **Xác định action:** pull, push, delete, list hoặc quản trị project.
4. **Chọn role tối thiểu:** ánh xạ công việc vào role của registry; tránh cấp admin nếu chỉ cần read/write.
5. **Gán ở phạm vi nhỏ:** cấp theo repository/project cần thiết, không mở toàn registry nếu không có lý do.
6. **Kiểm thử quyền:** thử pull/push bằng danh tính tương ứng và xác nhận hành động ngoài phạm vi bị từ chối.
7. **Ghi nhận và audit:** lưu người phê duyệt, mục đích, repository, role và thời hạn.
8. **Rà soát định kỳ:** thu hồi credential không dùng, chuyển người phụ trách và giảm quyền khi vai trò thay đổi.

Ví dụ ma trận nhu cầu:

| Danh tính | Repository | Quyền nên cấp | Không nên cấp mặc định |
|---|---|---|---|
| Developer của `orders-api` | `payments/orders-api` | Pull, push | Delete, project admin |
| CI build `orders-api` | `payments/orders-api` | Pull base image, push output | Ghi mọi repository trong registry |
| Production cluster | `payments/orders-api` | Pull | Push, delete |
| Security scanner | Repository được quét | Pull/read | Push, delete |
| Registry project admin | Project được giao | Quản lý thành viên/policy theo trách nhiệm | Admin toàn registry nếu không cần |

### 17. Kiểm thử quyền và chẩn đoán lỗi

Sau khi cấp quyền, kiểm tra bằng đúng danh tính sẽ dùng trong production:

```bash
# Xác thực với registry
docker login registry.example.com

# Thử pull repository được phép
docker pull registry.example.com/payments/orders-api:2.4.0

# Thử push trong repository được cấp quyền
docker tag orders-api:test \
  registry.example.com/payments/orders-api:permission-test
docker push registry.example.com/payments/orders-api:permission-test
```

Không thử push vào repository production đang dùng chỉ để xác minh quyền. Hãy dùng repository thử nghiệm hoặc tag kiểm thử đã thống nhất, rồi xóa theo quy trình được phê duyệt nếu có quyền.

Các tình huống thường gặp:

| Lỗi | Nguyên nhân có thể có | Hướng xử lý |
|---|---|---|
| `unauthorized: authentication required` | Chưa login, credential sai/hết hạn hoặc token service không cấp token | Kiểm tra registry host, login, thời hạn credential và token realm |
| `denied: requested access to the resource is denied` | Danh tính không có action/scope cần thiết | Kiểm tra role, project membership và repository scope |
| Pull được nhưng push bị từ chối | Chỉ có quyền read/pull | Cấp write/push đúng repository cho publisher nếu được phê duyệt |
| Push được nhưng không xóa được tag | Delete là quyền riêng hoặc bị policy khóa | Dùng quy trình quản trị/retention; không mở rộng quyền tùy tiện |
| CI hoạt động nhưng cluster pull thất bại | CI và cluster dùng hai danh tính khác nhau | Kiểm tra pull credential/identity của node hoặc workload |
| `imagePullBackOff` | Kubernetes không pull được image vì auth, path, tag, network hoặc registry | Xem Pod events, image reference, secret và quyền pull |
| Token có quyền nhưng repository không tồn tại | Sai namespace/repository hoặc repository chưa được tạo | Xác minh path và project; phân biệt lỗi quyền với lỗi tên |
| Tài khoản cá nhân mất quyền làm pipeline hỏng | Pipeline phụ thuộc credential cá nhân | Chuyển sang robot/service account hoặc workload identity |

### 18. Audit, rotation và thu hồi quyền

Phân quyền chỉ có hiệu lực lâu dài khi tổ chức theo dõi và rà soát. Nên ghi nhận các sự kiện:

- Ai đã pull/push image, vào repository nào và thời điểm nào.
- Tag hoặc digest nào được tạo, di chuyển hoặc xóa.
- Ai đã thay đổi role, project membership hoặc policy.
- Credential nào được tạo, xoay vòng, thu hồi hoặc hết hạn.
- Pipeline/run nào đã publish artifact và liên kết với source revision tương ứng.

Credential cần rotation theo chính sách tổ chức và phải được thu hồi khi không còn sử dụng. Nếu nghi ngờ token bị lộ, thu hồi hoặc vô hiệu hóa token, xác định các image/tag đã bị ghi, kiểm tra audit log và digest, sau đó phát hành lại artifact đáng tin cậy nếu cần.

Kết hợp quyền repository với immutable tag, digest pinning, image scanning, signature verification và provenance giúp kiểm soát cả người có thể ghi image lẫn artifact nào được phép triển khai. Quyền push không nên là bước duy nhất quyết định image có được đưa vào production hay không.

### 19. Nguyên tắc thiết kế phân quyền repository

- Phân biệt authentication với authorization; login thành công không đồng nghĩa có quyền trên mọi repository.
- Cấp pull cho consumer/runtime và scanner; chỉ cấp push cho developer/publisher có trách nhiệm.
- Tách delete và quản trị project khỏi quyền push nếu registry hỗ trợ.
- Dùng RBAC theo project/repository và nguyên tắc least privilege.
- Tạo robot account hoặc workload identity riêng cho CI, node và từng môi trường.
- Ưu tiên token ngắn hạn, scope hẹp và credential có thể thu hồi độc lập.
- Không đưa credential vào Dockerfile, image layer, label hoặc log.
- Kiểm thử cả hành động được phép lẫn hành động phải bị từ chối.
- Bảo vệ registry ACL, Docker daemon, Kubernetes RBAC và cloud IAM như các lớp quyền độc lập.
- Kết hợp audit, rotation, immutable tag, digest, scan, signature và provenance trong quy trình phát hành.

Phân quyền repository theo vai trò giúp mỗi người dùng và workload chỉ đọc hoặc ghi những image cần thiết cho nhiệm vụ của mình. Khi tách rõ pull, push, delete và quản trị; cấp quyền ở phạm vi nhỏ; dùng danh tính kỹ thuật riêng; và kiểm tra hoạt động bằng audit log, tổ chức có thể giảm nguy cơ lộ artifact hoặc phát hành image trái phép, đồng thời duy trì quy trình phân phối container có thể truy vết và kiểm soát.
