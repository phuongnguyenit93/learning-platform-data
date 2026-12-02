# Cài CLI tương thích và kiểm tra các thành phần hoạt động

Cài được lệnh `argocd` trên máy mới chứng minh binary client chạy được. Để kết luận môi trường Argo CD sẵn sàng cho bài thực hành, cần xác minh thêm kết nối API, tài khoản, thành phần trong cluster và một luồng đọc nguồn–đồng bộ có phạm vi rõ ràng.

Bài học thuộc chương **Cài đặt** của module `DEVOPS_ARGO_CD`. Bạn sẽ cài CLI theo phiên bản đã chọn, phân biệt context Kubernetes với context Argo CD và kiểm tra môi trường trước khi học Application, ApplicationSet, Helm/Kustomize và xử lý drift.

## 1. Chuẩn bị thông tin trước khi tải CLI

Ghi lại:

| Thông tin | Ví dụ trong bài |
|---|---|
| Phiên bản server dự kiến/đang chạy | `v3.6.3` |
| Hệ điều hành và CPU máy chạy CLI | Windows AMD64, Linux AMD64, macOS ARM64… |
| Namespace cài Argo CD | `argocd` |
| Kubernetes context của cluster quản lý | Context lab đã xác minh |
| Cách truy cập API | Endpoint TLS của lab hoặc port-forward |
| Cách đăng nhập | Tài khoản được cấp, SSO hoặc bootstrap admin cho lab mới |
| Thành phần dự kiến | Theo bộ cài thực tế: multi-tenant/Core, Redis bên trong/bên ngoài, SSO… |

`v3.6.3` là tag cụ thể dùng để tái hiện các ví dụ. Thay bằng phiên bản đã được đối chiếu cho môi trường của bạn. Để giảm khác biệt trong lab, có thể chọn CLI cùng tag server; đây là lựa chọn vận hành cho bài học, không phải tuyên bố mọi tổ hợp khác tag đều không hoạt động.

Nếu dùng bản Argo CD được nhà cung cấp đóng gói, đọc quy tắc CLI của bản phân phối đó. Không áp dụng máy móc một cam kết tương thích của nhà cung cấp này cho mọi bản upstream.

## 2. Chọn đúng binary và nguồn phát hành

Argo CD phát hành CLI cho nhiều hệ điều hành/kiến trúc. Hướng dẫn cài đặt chính thức có ví dụ tải một tag cụ thể, thay vì chỉ tải tham chiếu di động. [Argo CD CLI Installation](https://argo-cd.readthedocs.io/en/stable/cli_installation/)

| Máy chạy CLI | Asset cần tìm trong release |
|---|---|
| Windows x86-64 | `argocd-windows-amd64.exe` |
| Linux/WSL x86-64 | `argocd-linux-amd64` |
| Linux ARM64 | `argocd-linux-arm64` nếu release đã chọn cung cấp |
| macOS Intel | `argocd-darwin-amd64` |
| macOS Apple Silicon | `argocd-darwin-arm64` |

Kiến trúc ở đây là của máy chạy CLI, không phải kiến trúc node Kubernetes. Khi chạy trong WSL, chọn binary Linux cho môi trường WSL; không suy ra phải dùng file Windows chỉ vì máy vật lý chạy Windows.

Tải từ trang release/tag của dự án hoặc kênh phân phối đã được tổ chức kiểm soát. Ghi lại URL, tag và asset để điều tra khi phiên bản thực tế khác dự kiến.

## 3. Cài CLI trên Windows bằng PowerShell

Ví dụ dưới đây dùng thư mục riêng theo phiên bản trong tài khoản người dùng. Nó không cần ghi vào thư mục hệ thống.

### Bước 1 — Tải binary và checksum cùng release

```powershell
$argoVersion = 'v3.6.3'
$argoAsset = 'argocd-windows-amd64.exe'
$argoBinDir = Join-Path $env:LOCALAPPDATA "Programs\ArgoCD\$argoVersion"
New-Item -ItemType Directory -Path $argoBinDir -Force | Out-Null
$argoDownload = Join-Path $argoBinDir $argoAsset
$argoChecksumFile = Join-Path $argoBinDir 'cli_checksums.txt'
$argoReleaseBase = "https://github.com/argoproj/argo-cd/releases/download/$argoVersion"
Invoke-WebRequest -Uri "$argoReleaseBase/$argoAsset" -OutFile $argoDownload
Invoke-WebRequest -Uri "$argoReleaseBase/cli_checksums.txt" -OutFile $argoChecksumFile
```

### Bước 2 — Đối chiếu checksum trước khi chạy

```powershell
Get-FileHash -LiteralPath $argoDownload -Algorithm SHA256
Select-String -LiteralPath $argoChecksumFile -SimpleMatch $argoAsset
```

So sánh hash tính được với dòng đúng asset. Nếu không khớp, dừng dùng file đó và kiểm tra lại nguồn/tag/tệp tải; không coi việc tải xong hoặc file có đuôi `.exe` là đủ xác minh.

Release assets có checksum và CLI attestation. Checksum giúp đối chiếu nội dung tệp; khi cần kiểm chứng nguồn build, dùng hướng dẫn provenance/SLSA của dự án theo đúng tag. [Verification of Argo CD Artifacts](https://argo-cd.readthedocs.io/en/stable/operator-manual/signed-release-assets/)

### Bước 3 — Tạo tên lệnh và chạy kiểm tra cục bộ

Sau khi xác minh đạt:

```powershell
$argoExecutable = Join-Path $argoBinDir 'argocd.exe'
Copy-Item -LiteralPath $argoDownload -Destination $argoExecutable
& $argoExecutable version --client
$env:Path = "$argoBinDir;$env:Path"
Get-Command argocd -All
argocd version --client
```

Thay đổi `Path` trên chỉ áp dụng cho PowerShell hiện tại. Để dùng ở terminal mới, thêm chính thư mục `$argoBinDir` vào **User Path** qua phần Environment Variables của Windows, mở terminal mới rồi kiểm tra lại.

`Get-Command argocd -All` giúp phát hiện nhiều bản CLI trên PATH. Nếu bạn vừa tải bản mới nhưng `argocd version --client` vẫn in bản cũ, kiểm tra đường dẫn được chọn trước khi tải lại hoặc kết luận server lỗi.

## 4. Cài CLI trên Linux/WSL hoặc macOS

### Bước 1 — Chọn tag và asset

Ví dụ Bash cho Linux AMD64:

```bash
argo_version=v3.6.3
argo_asset=argocd-linux-amd64
curl --fail --location --output "$argo_asset" "https://github.com/argoproj/argo-cd/releases/download/$argo_version/$argo_asset"
curl --fail --location --output cli_checksums.txt "https://github.com/argoproj/argo-cd/releases/download/$argo_version/cli_checksums.txt"
sha256sum "$argo_asset"
```

Đối chiếu hash với dòng asset tương ứng trong `cli_checksums.txt`. Trên macOS, chọn asset Darwin phù hợp và dùng `shasum -a 256 "$argo_asset"` để tính hash. Nếu cần xác minh provenance, dùng cùng CLI attestation của release.

### Bước 2 — Cài file đã xác minh vào PATH

Sau khi hash/provenance cần thiết đã đạt:

```bash
sudo install -m 755 "$argo_asset" /usr/local/bin/argocd
command -v argocd
argocd version --client
```

Lệnh install này cập nhật file `/usr/local/bin/argocd` nếu đã có. Trong môi trường cần giữ nhiều phiên bản, đặt chúng vào thư mục riêng và chọn PATH rõ ràng như cách làm trên Windows.

Package manager có thể thuận tiện nhưng phiên bản được cung cấp có thể khác server đã chọn. Dù cài bằng cách nào, luôn đọc kết quả `argocd version --client` và đường dẫn binary thực sự được gọi.

## 5. Kiểm tra cluster trước khi đăng nhập Argo CD

### 5.1. Xác nhận đúng Kubernetes context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl version -o yaml
kubectl -n argocd get deployments,statefulsets
kubectl -n argocd get pods -o wide
kubectl -n argocd get services
```

Namespace và tên tài nguyên có thể khác theo Helm release hoặc bản phân phối. Khi không thấy tài nguyên, xác minh context/namespace và bộ cài trước khi kết luận cài đặt thất bại.

### 5.2. Kiểm tra các CRD dự kiến

Với bản cài có Application, ApplicationSet và AppProject:

```bash
kubectl get crd applications.argoproj.io applicationsets.argoproj.io appprojects.argoproj.io
kubectl wait --for=condition=Established --timeout=60s crd/applications.argoproj.io
kubectl wait --for=condition=Established --timeout=60s crd/applicationsets.argoproj.io
kubectl wait --for=condition=Established --timeout=60s crd/appprojects.argoproj.io
```

CRD là tài nguyên cấp cluster. Nếu tài khoản không được đọc chúng, cần người có quyền phù hợp xác minh; không suy từ lỗi `Forbidden` rằng CRD chắc chắn thiếu.

### 5.3. Chờ Ready theo thành phần

Trước tiên xem Pod tồn tại và label thực tế. Với label chuẩn:

```bash
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-server
kubectl -n argocd wait --for=condition=Ready pod -l app.kubernetes.io/name=argocd-server --timeout=180s
kubectl -n argocd wait --for=condition=Ready pod -l app.kubernetes.io/name=argocd-repo-server --timeout=180s
kubectl -n argocd wait --for=condition=Ready pod -l app.kubernetes.io/name=argocd-application-controller --timeout=180s
```

Lặp lại với thành phần còn lại đúng topology của bạn. Nếu selector không chọn được Pod nào, phải sửa selector/tên thành phần; “không có tài nguyên để chờ” không phải kết quả đạt.

`kubectl wait` chờ điều kiện được chỉ định và trả kết quả theo timeout; nó không tự sửa tài nguyên. Pod ở phase `Running` cũng chưa đủ để kết luận container đã Ready hoặc toàn bộ đường xử lý hoạt động. [kubectl wait](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_wait/)

## 6. Đăng nhập qua endpoint hoặc port-forward

### 6.1. Truy cập endpoint TLS đã được cấu hình

Với hostname thật của môi trường:

```bash
argocd login argocd.lab.example --username learner --name lab
```

Nhập mật khẩu tại prompt. `argocd.lab.example` và `learner` là ví dụ, thay bằng endpoint/tài khoản đã được cấp. Khi dùng SSO:

```bash
argocd login argocd.lab.example --sso --name lab
```

CLI cần đến được API server; cách đăng nhập username/password và SSO là các luồng được hỗ trợ riêng. [argocd login](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)

### 6.2. Port-forward cho lab chưa có endpoint ngoài

Trong terminal giữ kết nối:

```bash
kubectl -n argocd port-forward svc/argocd-server 8080:443
```

Trong terminal khác, đăng nhập đến `localhost:8080`. Với lab dùng certificate tự ký của bản cài mới và đường loopback đã được kiểm soát:

```bash
argocd login localhost:8080 --username admin --name lab-local --insecure
```

`--insecure` bỏ kiểm tra certificate/hostname của kết nối CLI. Chỉ dùng cho tình huống lab nêu trên; với endpoint vận hành, cấu hình certificate và CA được tin cậy để xác minh server. Nó khác `--plaintext`, vốn tắt TLS.

Port-forward là đường từ máy bạn đến API, không chứng minh repo-server kết nối được Git hay controller kết nối được các cluster đích. Dừng terminal port-forward sẽ ngắt đường truy cập này.

### 6.3. Bootstrap admin cho bản cài lab mới

Nếu bản cài còn dùng cơ chế mật khẩu admin ban đầu và bạn có quyền đọc Secret tương ứng:

```bash
argocd admin initial-password -n argocd
```

Đây là thao tác in thông tin nhạy cảm: dùng tại terminal riêng, không ghi kết quả vào repo hoặc báo cáo. Sau khi đăng nhập, đổi mật khẩu bằng `argocd account update-password`, rồi xử lý initial admin Secret theo hướng dẫn bootstrap của môi trường. Với tài khoản/SSO do tổ chức cấp, dùng quy trình đăng nhập đã được cấp thay vì tìm lại mật khẩu bootstrap. [Argo CD Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/)

## 7. Kiểm tra danh tính, context và phiên bản client/server

```bash
argocd context
argocd account get-user-info
argocd version
argocd app list
```

`argocd context` liệt kê/chuyển context CLI Argo CD; nó không phải danh sách context trong kubeconfig. [argocd context](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/)

`argocd account get-user-info` giúp xem danh tính đang đăng nhập. Danh sách ứng dụng rỗng có thể hoàn toàn bình thường ở hệ thống mới, hoặc phản ánh phạm vi quyền của người dùng; không tự coi đó là lỗi controller. [argocd account get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/)

Phân biệt hai kết quả version:

| Lệnh | Bằng chứng cung cấp |
|---|---|
| `argocd version --client` | Binary local chạy được, in phiên bản client |
| `argocd version` | Có thể lấy thông tin client/server qua cách kết nối hiện hành |

Lệnh client-only không kết nối server. Khi kiểm tra môi trường, phải ghi rõ dòng nào thuộc client, dòng nào thuộc server. [argocd version](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_version/)

Nếu server/CLI khác phiên bản dự kiến, kiểm tra context, PATH, gói cài và các override. Đừng áp dụng quy tắc version-skew của `kubectl` để tự suy tương thích của Argo CD CLI.

## 8. Mỗi thành phần cần bằng chứng gì?

| Thành phần | Kiểm tra nền tảng | Bằng chứng chức năng cần thêm |
|---|---|---|
| `argocd-server` | Pod/Service/endpoint, readiness, log | CLI đăng nhập và đọc dữ liệu được phép |
| `argocd-repo-server` | Pod Ready, không lỗi render/kết nối trong log | Application lấy nguồn và tạo desired manifests đúng |
| Application controller | Pod Ready, không lỗi watch/cluster liên tục | Có đối chiếu mới và thực hiện sync lab |
| Redis hoặc Redis HA bên ngoài | Topology/endpoint, readiness theo cách triển khai | Client đọc/ghi cache không lỗi, dữ liệu ứng dụng được trả ổn định |
| ApplicationSet controller | Nếu bộ cài/tính năng có dùng: Pod Ready, log | Một ApplicationSet lab được xử lý và sinh Application đúng |
| Dex hoặc SSO provider | Nếu được cấu hình: endpoint và log phù hợp | Luồng SSO hoàn tất, danh tính/quyền đúng |
| Notifications controller | Nếu có sử dụng: Pod/config/log | Một thông báo thử theo cấu hình được cho phép |

API server, repo-server và application controller có trách nhiệm khác nhau: đăng nhập được API không kiểm chứng thay cho dựng manifest và đối chiếu cluster. [Argo CD Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

Bộ cài Core không có đầy đủ API/UI như multi-tenant. Redis bên ngoài không tạo Pod Redis trong namespace Argo CD. Vì vậy, danh sách “thành phần bắt buộc phải thấy” phải dựa vào topology đã chọn, không dựa vào ảnh chụp của một hướng dẫn khác.

Nếu đã có repo/cluster được khai báo và tài khoản được phép đọc:

```bash
argocd repo list
argocd cluster list
```

Danh sách trống chưa phải bằng chứng hỏng nếu chưa cấu hình nguồn/cluster tương ứng. Trạng thái kết nối được hiển thị cũng cần đọc trong ngữ cảnh thời điểm quan sát; `repo list --refresh hard` có thể yêu cầu làm mới kiểm tra kết nối repo. [argocd repo list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_list/)

## 9. Phép thử chức năng nhỏ: đọc Git và sync một ConfigMap

Phép thử này dành cho lab được phép tạo tài nguyên. Nó kiểm tra một đường xử lý cụ thể; không chứng minh mọi ứng dụng, mọi plugin hoặc mọi cluster đích đều hoạt động.

### 9.1. Điều kiện

- Namespace đích `argocd-lab` đã tồn tại trong cluster lab.
- Có repo lab mà Argo CD đọc được, và project cho phép nguồn/đích/tài nguyên cần dùng.
- Tên Application `cli-check` chưa được dùng cho ứng dụng khác.
- Tài khoản được phép tạo/sync Application; Argo CD có quyền tạo ConfigMap ở namespace đích.

Trong repo lab, tạo `apps/cli-check/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cli-check
data:
  MESSAGE: "CLI and reconciliation check"
```

Commit/push và ghi SHA chứa file. Tạo Application trỏ đúng nguồn. Trong lệnh sau, thay `REPO_URL` và `COMMIT_SHA` bằng giá trị thực; tên project cũng phải đúng môi trường:

```bash
argocd app create cli-check --repo REPO_URL --revision COMMIT_SHA --path apps/cli-check --dest-server https://kubernetes.default.svc --dest-namespace argocd-lab --project default
```

Đây là thao tác tạo Application; không dùng tên đang thuộc ứng dụng khác hoặc thêm tùy chọn ghi đè chỉ để làm lệnh thành công. CLI hỗ trợ xác định repo, revision, path và destination khi tạo ứng dụng. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

### 9.2. Quan sát trước và sau sync

```bash
argocd app get cli-check --refresh --show-operation
argocd app diff cli-check
argocd app sync cli-check
argocd app get cli-check --refresh --show-operation
kubectl -n argocd-lab get configmap cli-check -o yaml
```

Ở bước cuối, kubectl phải trỏ đến đúng cluster đích của Application. Xác nhận revision được quan sát, desired/live khớp và dữ liệu `MESSAGE` đúng.

Từ phép thử, bạn có bằng chứng CLI/API nhận thao tác, nguồn được đọc, manifest được đối chiếu và controller áp dụng tài nguyên vào cluster lab. ConfigMap không có rollout container, nên phép thử này chưa kiểm chứng readiness, image pull, Service hoặc nghiệp vụ ứng dụng.

Giữ fixture làm tài nguyên lab hoặc dọn theo chính sách khóa học. Trước khi xóa Application/tài nguyên, hiểu cấu hình cascade/finalizer và giới hạn đúng phạm vi fixture.

## 10. Điều tra khi một bước không đạt

| Triệu chứng | Kiểm tra trước | Chưa nên làm |
|---|---|---|
| Không tìm thấy lệnh `argocd` | PATH, tên file và terminal mới | Cài lại server |
| Binary không chạy/exec format error | OS, kiến trúc, checksum | Đổi cấu hình cluster |
| Client vẫn in version cũ | Binary được PATH chọn | Nâng cấp server theo suy đoán |
| Kết nối CLI timeout/refused | Endpoint, port-forward, Service và mạng | Reset mật khẩu ngay |
| Certificate không được tin cậy | Hostname, CA và chain TLS | Thêm `--insecure` cho mọi endpoint |
| UI được nhưng CLI qua proxy lỗi | HTTP/2/gRPC và cấu hình proxy | Kết luận tài khoản bị khóa |
| Login được nhưng thao tác bị từ chối | Danh tính, Argo CD RBAC và AppProject | Cấp cluster-admin cho mọi bên |
| Pod Pending/ImagePullBackOff/CrashLoopBackOff | Events, describe, image, tài nguyên và log | Sync ứng dụng liên tục |
| Application render lỗi | Repo, revision, path, Helm/Kustomize và repo-server | Restart tất cả thành phần |
| Sync bị Kubernetes từ chối | Quyền cluster, schema, admission, quota | Coi CLI không tương thích khi chưa có bằng chứng |

Với proxy không hỗ trợ HTTP/2 như đường CLI cần dùng, `--grpc-web` là tùy chọn kết nối được hỗ trợ. Chỉ thêm sau khi xác định vấn đề giao thức/đường proxy; nó không bỏ qua RBAC hoặc sửa template. [Các tùy chọn CLI](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)

Khi Pod không Ready, chọn đúng Pod từ `kubectl get pods`, rồi đọc:

```bash
kubectl -n argocd describe pod POD_NAME
kubectl -n argocd logs POD_NAME --all-containers=true --tail=100
kubectl -n argocd get events --sort-by=.metadata.creationTimestamp
```

`POD_NAME` là placeholder. Nếu container restart, xem thêm log lần trước của đúng container khi cần. Trước khi chia sẻ log, loại token, mật khẩu và dữ liệu Secret.

## 11. Ghi kết quả để tiếp tục bài thực hành

Một bản ghi ngắn nên có:

| Mục | Nội dung cần lưu |
|---|---|
| Client | Tag, OS/architecture, đường binary và kết quả xác minh artifact |
| Kết nối | Tên context Argo CD, endpoint, cách TLS/SSO; không lưu token |
| Server | Phiên bản đọc được, namespace và Kubernetes context quản lý |
| Thành phần | Danh sách dự kiến, Ready/restart và lỗi còn tồn tại |
| Chức năng | Repo/revision fixture, kết quả diff/sync và live ConfigMap |
| Giới hạn | Cluster/tích hợp/tính năng nào chưa được thử |

Bạn hoàn thành bài khi phân biệt được ba mức: **client chạy**, **API truy cập được** và **luồng đối soát/đồng bộ được kiểm chứng**. Bằng chứng theo từng mức giúp các bài Application và xử lý sự cố sau đó bắt đầu từ một môi trường đã hiểu rõ.
