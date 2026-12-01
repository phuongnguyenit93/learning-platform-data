# Thiết kế plugin sidecar với discovery, init và generate

Config Management Plugin (CMP) cho phép Argo CD giao việc sinh manifest cho công cụ được cài trong sidecar của repo-server. Thiết kế tốt phải làm rõ khi nào plugin được chọn, chuẩn bị đầu vào ra sao và trả kết quả thế nào để Argo CD phân biệt được manifest hợp lệ với một lần render lỗi.

Bài này thiết kế một CMP nhỏ với marker discovery, bước init có kiểm soát và generate giữ stdout sạch. Ta đóng gói công cụ/scripts trong image được quản trị, đăng ký sidecar và thử bằng một Application chỉ tạo ConfigMap. Mục tiêu là hiểu hợp đồng plugin trước khi tích hợp renderer phức tạp hoặc credential nhạy cảm.

## 1. CMP nằm ở bước sinh manifest

```mermaid
flowchart LR
    G[Repository và revision đã chọn] --> R[repo-server lấy nguồn]
    R --> D[Discovery hoặc tên plugin]
    D --> C[CMP server trong sidecar]
    C --> I[init cho lần generate]
    I --> B[generate trả YAML hoặc JSON]
    B --> V[Argo CD đọc và so sánh manifest]
    V --> S[Sync theo policy và quyền]
    S --> K[Kubernetes API và workload]
```

CMP là renderer, không phải controller triển khai riêng. Plugin nên trả desired objects để Argo CD quản lý; không gọi kubectl apply, helm install hoặc tạo tài nguyên cluster trong init/generate. Nếu plugin tự deploy, người dùng không còn nhìn thấy đầy đủ side effects qua diff/sync của Argo CD.

Helm, Kustomize và Jsonnet đã có hỗ trợ native. Nếu nhu cầu chỉ là render Kustomize bình thường, dùng native thường giảm vận hành. Lab dùng Kustomize làm công cụ có sẵn để tập trung vào vòng đời CMP; một hệ thống thật chỉ nên thêm plugin khi có yêu cầu rõ ràng mà luồng native chưa đáp ứng.

Plugin chạy code trong một miền tin cậy của Argo CD. Người quản trị chịu trách nhiệm image, config, công cụ và quyền mà plugin nhận. Tài liệu chính thức mô tả tại [Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

## 2. Ba giai đoạn và hợp đồng đầu ra

| Giai đoạn | Câu hỏi | Đầu ra/exit code cần hiểu |
| --- | --- | --- |
| Discovery | Plugin có phù hợp nguồn này không? | Với find.command, cần exit 0 và stdout không rỗng để match |
| init | Điều kiện và dữ liệu chuẩn bị cho lần render đã đúng chưa? | Exit khác 0 làm thất bại generate; output không được xem là manifest |
| generate | Desired objects là gì? | Stdout chỉ có YAML/JSON Kubernetes objects; lỗi phải trả exit khác 0 |

Init không phải initContainer của Pod và không chỉ chạy một lần khi sidecar khởi động. Nó chạy gắn với mỗi lần manifest generation theo cơ chế CMP; có thể bị gọi lại do refresh, cache miss, revision hoặc tham số thay đổi.

Generate không phải hook PreSync. Nó có thể chạy khi người dùng chỉ xem diff/manifest, trước khi họ quyết định sync. Vì vậy cả init lẫn generate phải tránh side effects ngoài môi trường render và không dùng việc “đang chạy plugin” làm tín hiệu đã được phép phát hành.

## 3. Thiết kế discovery hẹp và có chủ ý

### 3.1. Marker riêng cho plugin

Chọn marker chỉ xuất hiện ở source path cần plugin, chẳng hạn `.cmp-lab`. Không dùng `*.yaml` để match gần như mọi ứng dụng, hoặc chỉ `Chart.yaml` khi cần phân biệt chart native với chart do một renderer đặc biệt xử lý.

Trong bài dùng:

```yaml
discover:
  fileName: .cmp-lab
```

Đây là glob của fileName trong source directory theo API plugin, không phải regex. Marker nói nguồn có ý định dùng renderer, chưa chứng minh nội dung được tin cậy. Người sửa repo có thể thêm marker, nên discovery không thay thế Git review/AppProject và quyền quản trị plugin.

### 3.2. Phân biệt fileName, find.glob và find.command

Chỉ chọn một cơ chế trong cấu hình chính. FileName dùng glob đơn giản; find.glob có thể phục vụ pattern thư mục lồng nhau theo khả năng công cụ; find.command cho logic tùy chỉnh nhưng phải giữ nhanh, không có side effect và có đầu ra match rõ ràng.

Nếu chuyển sang find.command, `test -f marker` thành công nhưng không in gì sẽ không đủ để match. Ngược lại, lệnh find không tìm thấy file có thể exit 0 với stdout rỗng. Cần kiểm tra cả hai điều kiện theo hợp đồng discovery của release.

Không khai báo nhiều trường rồi giả định chúng được nối AND. Tài liệu hiện nêu thứ tự ưu tiên khi có nhiều cơ chế; cách dễ review hơn là chỉ có đúng một. Với find.command, xác minh working directory và tập file thực tế được truyền trong bản cài; đừng giả định đường dẫn relative của mọi bước luôn giống nhau.

### 3.3. Chọn tên tường minh hoặc auto-discovery

Với `metadata.name: learning-renderer` và `spec.version: v1.0`, tên Application dùng là:

```yaml
plugin:
  name: learning-renderer-v1.0
```

Nếu bỏ name và dùng `plugin: {}`, Argo CD có thể chọn theo discovery. Tránh nhiều plugin cùng match một app rồi dựa vào thứ tự tình cờ. Lab chọn tên tường minh và vẫn có discovery để kiểm tra marker.

Không có discovery thì plugin không tự match, nhưng vẫn có thể được gọi bằng tên theo cơ chế hỗ trợ. Có discovery và chỉ rõ tên thì nguồn vẫn phải đáp ứng điều kiện plugin tương ứng. Một Application chỉ dùng một CMP cho một source xử lý; muốn kết hợp nhiều công cụ hãy thiết kế một pipeline renderer rõ ràng thay vì khai báo nhiều plugin cạnh tranh.

## 4. Init: chuẩn bị có thể gọi lại

Init nên xác nhận đầu vào, chuẩn bị workspace/cached dependency đúng phiên bản và dừng sớm khi điều kiện không hợp lệ. Nó không phải nơi tải phiên bản mới nhất của một binary hoặc cập nhật dependency không có lock mỗi lần người dùng bấm Refresh.

Các tính chất nên có:

- Gọi lại không làm cộng dồn dữ liệu hoặc đổi kết quả ngoài ý định.
- Chỉ ghi trong workspace của request hoặc thư mục tạm riêng.
- Không dựa vào file sót lại từ app/lần render trước.
- Mọi lỗi chuẩn bị làm generate thất bại, không tiếp tục bằng đầu vào cũ.
- Không in credential hoặc toàn bộ môi trường để debug.

Sidecar CMP không chia sẻ một checkout nguồn duy nhất theo mô hình plugin cũ. Điều đó không có nghĩa mọi cache/thư mục tự tạo đều được cô lập: nếu tự dùng `/tmp/output.yaml` hay một thư mục HOME chung cho nhiều request, tác giả vẫn có thể tạo race hoặc lẫn dữ liệu.

Trong lab, init chỉ kiểm tra marker/profile, cố định namespace của bản sao Kustomization theo destination được phép. Nó không tải dependency và không liên lạc cluster.

## 5. Generate: stdout là giao thức dữ liệu

### 5.1. Chỉ trả manifest

Không in banner “Generating...”, phiên bản tool hoặc JSON status cùng stdout manifest. Dùng stderr cho chẩn đoán ít thông tin; stderr vẫn có thể tới UI/log nên không được coi là nơi cất bí mật.

Tránh ghép YAML bằng cách nội suy trực tiếp dữ liệu tùy ý vào shell heredoc. Với dữ liệu phức tạp dùng serializer/tool phù hợp và validate input. Cờ command/args tường minh giảm nguy cơ shell injection hơn chuỗi command tự xây từ Application parameters.

### 5.2. Không nuốt lỗi thành output rỗng

Lệnh như `renderer | cat` có thể làm shell chỉ trả exit code của cat, che lỗi renderer. Nếu cần pipeline, dùng shell hỗ trợ pipefail và bật đúng tùy chọn; `/bin/sh` không được giả định luôn có tính năng của Bash.

Lab tránh pipeline: render vào file tạm riêng, kiểm tra exit và không rỗng rồi mới trả stdout. Đây là guard cho fixture không được phép có inventory rỗng, không phải parser thay thế mọi validation của manifest.

Nếu plugin trả rỗng nhưng exit 0, Argo CD có thể hiểu desired inventory rỗng; khi prune được áp dụng, tài nguyên có thể bị xóa theo policy. Chọn rõ trường hợp rỗng là hợp lệ hay lỗi trong hợp đồng renderer. Không thêm `|| true` để “đỡ đỏ UI”.

### 5.3. Render lặp phải ổn định

Không đưa timestamp hiện tại, random ID, kết quả mạng mutable hoặc trạng thái live cluster vào desired manifest trừ khi đó là đầu vào đã được quản trị rõ. Cùng source revision, input và tool version cần tạo kết quả có thể tái tạo; nếu không ứng dụng có thể liên tục OutOfSync.

Dependency tải trong init cần được pin/verify/cache có khóa phù hợp. Lab chỉ dùng file local để dễ kiểm chứng. Khi có secret injection, plaintext còn đi vào luồng manifest/cache; không tự cấp quyền giải mã chỉ vì plugin có thể chạy một binary tương ứng.

## 6. Plugin lab: config và scripts trong image

### 6.1. Phạm vi

| Thành phần | Giá trị minh họa |
| --- | --- |
| Argo CD lab namespace | `argocd-cmp-lab` |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `cmp-lab-control` |
| Plugin name/version | `learning-renderer` / `v1.0` |
| Sidecar container | `learning-cmp` |
| Application/project | `cmp-render-lab` |
| Destination namespace | `cmp-render-workload` |
| Config Git | `https://git.example.com/lab/cmp-render-config.git` |

Cần một Argo CD lab riêng đã được nền tảng cài theo release pin, có nguồn cấu hình repo-server và đường khôi phục độc lập. Không sửa sidecar của instance đang phục vụ app khác để thử lỗi renderer. Bài chỉ tạo ConfigMap vô hại ở namespace riêng, không cần quyền Kubernetes hay cloud credential cho plugin.

### 6.2. Cấu hình plugin đầy đủ

`plugin.yaml` được đưa vào container ở đường dẫn cố định của CMP:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: learning-renderer
spec:
  version: v1.0
  discover:
    fileName: .cmp-lab
  init:
    command:
      - /usr/local/bin/learning-init
  generate:
    command:
      - /usr/local/bin/learning-generate
  preserveFileMode: false
  provideGitCreds: false
```

File này có hình thức giống Kubernetes object nhưng là cấu hình CMP trong filesystem, không phải CRD để kubectl apply. Tạo ConfigMap chứa file hoặc bake vào image; không tạo một resource `ConfigManagementPlugin` trong workload namespace.

### 6.3. Script init được quản trị

`learning-init` trong image:

```sh
#!/bin/sh
set -eu

if [ ! -f .cmp-lab ] || [ ! -f kustomization.yaml ]; then
    printf '%s\n' 'cmp-init: required source files are missing' >&2
    exit 1
fi
if [ -L kustomization.yaml ]; then
    printf '%s\n' 'cmp-init: the lab requires a regular kustomization file' >&2
    exit 1
fi

profile="${ARGOCD_ENV_RENDER_PROFILE:-lab}"
case "$profile" in
    lab) ;;
    *)
        printf '%s\n' 'cmp-init: unsupported render profile' >&2
        exit 1
        ;;
esac

if [ "${ARGOCD_APP_NAMESPACE:-}" != 'cmp-render-workload' ]; then
    printf '%s\n' 'cmp-init: unexpected destination namespace' >&2
    exit 1
fi

command -v kustomize >/dev/null 2>&1
kustomize edit set namespace "$ARGOCD_APP_NAMESPACE"
printf '%s\n' 'cmp-init: source checks completed' >&2
```

Script nằm trong image nền tảng, không chạy một script do repo ứng dụng tự cung cấp. Namespace cố định là giới hạn riêng của fixture; production cần hợp đồng tổng quát được review, không hardcode lab rồi mở tùy ý khi dùng app khác.

`ARGOCD_APP_NAMESPACE` trong build environment là namespace đích ứng dụng, không phải namespace chứa resource Application. `RENDER_PROFILE` do Application truyền được đọc dưới tên `ARGOCD_ENV_RENDER_PROFILE`. Xem [Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/build-environment/) và quy tắc env của CMP.

Lệnh edit tác động bản sao workspace dùng để render, không commit trở lại Git. Gọi lại set namespace cùng giá trị không phải append một namespace mới mỗi lần. Đây là lý do phải hiểu init là chuẩn bị đầu vào hiệu lực, không chỉ chạy kiểm tra thuần đọc.

### 6.4. Script generate giữ exit code đúng

`learning-generate` trong image:

```sh
#!/bin/sh
set -eu

manifest_file="$(mktemp "${TMPDIR:-/tmp}/learning-cmp.XXXXXX")"
trap 'rm -f "$manifest_file"' EXIT
trap 'exit 1' HUP INT TERM

kustomize build . > "$manifest_file"
if [ ! -s "$manifest_file" ]; then
    printf '%s\n' 'cmp-generate: empty output is not valid for this lab' >&2
    exit 1
fi

cat "$manifest_file"
```

Kustomize lỗi thì set -e dừng script trước cat, không che lỗi bằng pipeline. File tạm có tên riêng từng request và được dọn khi kết thúc thông thường. Force kill/crash có thể để lại file trong volume tạm cho tới khi được dọn theo lifecycle Pod; không coi trap là cơ chế xóa bí mật tuyệt đối.

Guard không rỗng áp vào lab luôn phải sinh một ConfigMap. Nếu phát triển renderer khác cho phép rỗng, phải định nghĩa kiểm soát prune và bằng chứng rõ ràng, không tự bỏ guard để làm một lỗi tạm thời pass.

### 6.5. Đóng gói image có thể tái tạo

Runtime cần `/bin/sh`, kustomize đúng phiên bản đã duyệt, mktemp, cat và rm. Có thể build từ base tối thiểu đã được nền tảng chuẩn bị và tool binary đã xác minh, ví dụ cấu trúc:

```text
cmp-image/
├── Dockerfile
├── learning-init
├── learning-generate
└── vendor/
    └── kustomize
```

Dockerfile minh họa, thay base digest thật trước build:

```dockerfile
FROM registry.example.com/platform/cmp-runtime-base@sha256:DIGEST_BASE_THUC_TE
USER 0
RUN mkdir -p /home/argocd/cmp-server/config /home/argocd/cmp-server/plugins \
    && chown -R 999:999 /home/argocd
COPY --chmod=0555 vendor/kustomize /usr/local/bin/kustomize
COPY --chmod=0555 learning-init /usr/local/bin/learning-init
COPY --chmod=0555 learning-generate /usr/local/bin/learning-generate
ENV HOME=/home/argocd
ENV TMPDIR=/tmp
USER 999:999
```

Base phải thực sự cung cấp shell/core utilities phù hợp và tương thích binary kustomize/CMP server sẽ dùng. Lưu scripts dạng LF, có shebang đúng; CRLF có thể gây lỗi interpreter trong Linux. Vendor binary là artifact đã được kiểm tra nguồn/checksum/chữ ký theo quy trình build, không phải tải latest khi Pod khởi động.

Build/test/publish image thuộc pipeline nền tảng; ghi digest và version tool. Bài không yêu cầu một người học tự push registry dùng chung. Cấu hình plugin sẽ mount qua ConfigMap ở phần tiếp theo, nên Dockerfile này không chứa plugin.yaml.

## 7. Đăng ký sidecar và các volume đúng trách nhiệm

### 7.1. ConfigMap chứa file plugin

`platform/cmp-config.yaml` của riêng instance lab:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: learning-cmp-config
  namespace: argocd-cmp-lab
data:
  plugin.yaml: |
    apiVersion: argoproj.io/v1alpha1
    kind: ConfigManagementPlugin
    metadata:
      name: learning-renderer
    spec:
      version: v1.0
      discover:
        fileName: .cmp-lab
      init:
        command:
          - /usr/local/bin/learning-init
      generate:
        command:
          - /usr/local/bin/learning-generate
      preserveFileMode: false
      provideGitCreds: false
```

ConfigMap là Kubernetes object được quản trị; nội dung plugin.yaml là cấu hình cho tiến trình CMP. Không trộn hai cấp và đem file plugin.yaml apply trực tiếp như CRD.

### 7.2. Patch Deployment của repo-server lab

Fragment strategic merge patch dưới phải được hợp nhất vào nguồn cấu hình repo-server lab theo release đang dùng. Nó thêm sidecar, không thay container chính:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: argocd-repo-server
  namespace: argocd-cmp-lab
spec:
  template:
    spec:
      securityContext:
        fsGroup: 999
      containers:
        - name: learning-cmp
          image: registry.example.com/platform/learning-cmp@sha256:DIGEST_IMAGE_CMP_THUC_TE
          command:
            - /var/run/argocd/argocd-cmp-server
          env:
            - name: ARGOCD_EXEC_TIMEOUT
              value: 30s
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            runAsGroup: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: var-files
              mountPath: /var/run/argocd
              readOnly: true
            - name: plugins
              mountPath: /home/argocd/cmp-server/plugins
            - name: learning-cmp-config
              mountPath: /home/argocd/cmp-server/config/plugin.yaml
              subPath: plugin.yaml
              readOnly: true
            - name: learning-cmp-tmp
              mountPath: /tmp
      volumes:
        - name: learning-cmp-config
          configMap:
            name: learning-cmp-config
        - name: learning-cmp-tmp
          emptyDir:
            sizeLimit: 256Mi
```

Thay image bằng digest đã build/kiểm tra; không apply placeholder. Tài nguyên requests/limits là điểm bắt đầu cho fixture nhỏ, không phải kích thước đủ cho mọi repository.

Patch dựa trên base đã có `var-files`, `plugins` và initContainer cung cấp binary CMP phù hợp release Argo CD. Kiểm tra base pin/live Deployment trước khi dùng. Nếu tên volume hoặc cách cấp binary khác, điều chỉnh trong nguồn nền tảng; không tạo một binary CMP độc lập phiên bản bất kỳ để ghép với repo-server.

`fsGroup` ở Pod template tác động quyền volume của cả Pod; ở lab các component phải tương thích UID/GID này. Không ghi đè securityContext có sẵn của instance dùng chung. Khi gặp permission denied, kiểm tra ownership/mounts cụ thể, không chạy root hoặc chmod 777 toàn filesystem.

### 7.3. Vì sao cần các volume này?

| Volume/path | Vai trò | Điều không nên làm |
| --- | --- | --- |
| var-files tại `/var/run/argocd` | Binary argocd-cmp-server được base chuẩn bị | Tải binary mutable qua mạng lúc start |
| plugins tại `/home/argocd/cmp-server/plugins` | Socket để repo-server trao đổi với CMP | Thay bằng public Service/NodePort cho socket nội bộ |
| ConfigMap plugin.yaml | Hợp đồng name/version/discovery/init/generate | Để app thường tùy ý sửa command của plugin |
| learning-cmp-tmp tại `/tmp` | Workspace/file tạm của sidecar | Mount cùng tmp volume với repo-server container |

Dùng tmp tách biệt theo hướng dẫn CMP để giảm rủi ro truy cập đường dẫn ngoài ý định. Nó không biến sidecar cùng Pod thành một sandbox chống mọi hành vi độc hại; network namespace, những volume được share và quyền quản trị Pod vẫn là miền tin cậy chung.

Lab không mount kubeconfig, ServiceAccount token, Git credential hay key giải mã vào sidecar. Nếu pipeline cần secret trong tương lai, phải đánh giá lại quyền, log/cache, egress và isolation, không thêm Secret mount theo thói quen.

### 7.4. Đưa cấu hình vào nguồn sở hữu

Review render của overlay nền tảng: vẫn có container repo-server, initContainer/base volumes, sidecar mới đúng name/image/UID/path và không tạo workload ngoài ý định. Người quản trị instance lab apply qua nguồn đang sở hữu Deployment/ConfigMap.

Với lab seed thủ công do một người quản trị sở hữu, có thể lưu patch trên thành `platform/learning-cmp-sidecar.patch.yaml` và dùng:

```powershell
kubectl --context gitops-lab -n argocd-cmp-lab apply --dry-run=server -f platform/cmp-config.yaml
kubectl --context gitops-lab -n argocd-cmp-lab apply -f platform/cmp-config.yaml
kubectl --context gitops-lab -n argocd-cmp-lab patch deployment argocd-repo-server --type strategic --patch-file platform/learning-cmp-sidecar.patch.yaml
kubectl --context gitops-lab -n argocd-cmp-lab rollout status deployment/argocd-repo-server --timeout=180s
```

Chỉ dùng seed này nếu không có controller khác đối soát ngược cấu hình. Strategic merge theo tên container/volume khác với thay cả mảng bằng một patch JSON không phù hợp; kiểm tra diff trước thao tác và đọc lại kết quả.

Sửa plugin.yaml trong ConfigMap cần khởi động lại Pod repo-server để CMP đọc cấu hình mới theo cơ chế được tài liệu mô tả; subPath mount không phải hot-reload config. Nếu plugin.yaml được bake trong image, tạo image/digest mới và rollout có chủ ý. Không giữ latest rồi đoán replica nào đã lấy script mới.

## 8. Source fixture và Application

### 8.1. Repository lab

```text
cmp-render-config/
└── apps/cmp-demo/
    ├── .cmp-lab
    ├── kustomization.yaml
    └── configmap.yaml
```

`.cmp-lab` là file marker thường, nội dung có thể là:

```text
learning-renderer-v1
```

`apps/cmp-demo/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`apps/cmp-demo/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cmp-render-result
  labels:
    learning.example.com/renderer: cmp-lab
data:
  message: hello-from-cmp
  revisionMarker: fixture-v1
```

Fixture không chứa Secret, network dependency, plugin script hoặc quyền cluster. Init sẽ thêm namespace hiệu lực vào Kustomization trong workspace render; Git vẫn giữ nguồn đã review ở trên.

### 8.2. Project chỉ cho ConfigMap vào namespace riêng

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: cmp-render-lab
  namespace: argocd-cmp-lab
spec:
  sourceRepos:
    - https://git.example.com/lab/cmp-render-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: cmp-render-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Đây là quyền deploy đầu ra của app. Nó không cấp hoặc sandbox quyền hệ điều hành của plugin trong repo-server; quyền sửa sidecar/config/image vẫn thuộc nền tảng.

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: cmp-render-lab
  namespace: argocd-cmp-lab
spec:
  project: cmp-render-lab
  source:
    repoURL: https://git.example.com/lab/cmp-render-config.git
    targetRevision: main
    path: apps/cmp-demo
    plugin:
      name: learning-renderer-v1.0
      env:
        - name: RENDER_PROFILE
          value: lab
  destination:
    server: https://kubernetes.default.svc
    namespace: cmp-render-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay Git URL ở cả hai file, bảo đảm Argo CD lab đọc được qua credential/trust của nền tảng. Không khai báo thêm source.helm hoặc source.kustomize cạnh source.plugin để yêu cầu hai renderer tự nối nhau.

Main được chọn để quan sát commit mới trong lab; ghi resolved revision khi kiểm chứng. Ở hệ thống pin SHA, cập nhật pin qua nguồn sở hữu tương ứng. Namespace control ở đây là argocd-cmp-lab, còn `ARGOCD_APP_NAMESPACE` kỳ vọng cmp-render-workload do destination.

### 8.3. Seed namespace và app

Xác nhận tên/namespace chưa thuộc app khác. Nếu đã có object, kiểm tra ownership, không xóa để thử lại:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace cmp-render-workload
```

Review/commit/push source fixture, kiểm tra sidecar đã sẵn sàng, rồi seed Project/Application theo nguồn sở hữu:

```powershell
kubectl --context gitops-lab -n argocd-cmp-lab apply -f control/project.yaml
kubectl --context gitops-lab -n argocd-cmp-lab apply -f control/application.yaml
argocd app get cmp-render-lab --refresh --argocd-context cmp-lab-control
argocd app manifests cmp-render-lab --argocd-context cmp-lab-control
argocd app diff cmp-render-lab --argocd-context cmp-lab-control
```

Kỳ vọng plugin name/version đúng, output chỉ có ConfigMap cmp-render-result tại cmp-render-workload, marker fixture-v1 và dữ liệu dự kiến. Không có Secret nên có thể xem manifest fixture; với plugin xử lý secret thật, cần kênh xem/output được giới hạn.

Manual sync và không cấu hình automated prune giúp quan sát từng bước lab. Điều đó không làm output rỗng của plugin trở nên an toàn trong mọi môi trường; tác giả vẫn phải giữ exit code/guard đúng.

## 9. Xác nhận registration, render và sync riêng

### 9.1. Sidecar đã chạy không đồng nghĩa plugin match

```powershell
kubectl --context gitops-lab -n argocd-cmp-lab get pods -l app.kubernetes.io/name=argocd-repo-server
kubectl --context gitops-lab -n argocd-cmp-lab logs deployment/argocd-repo-server -c learning-cmp --since=5m
```

Kiểm tra container/socket/config được nạp đúng trong log theo bản cài. Với nhiều replica, kiểm tra các Pod liên quan, không chỉ một replica tình cờ có config mới. Không dump toàn bộ env/repository vào log để tìm một typo tên plugin.

Các lớp cần xác nhận theo thứ tự:

1. Pod/container chạy được image và binary CMP đúng path.
2. File plugin.yaml tồn tại ở path cố định và được parse.
3. Repo-server kết nối socket, tên/version plugin được nhận diện.
4. Discovery của source fixture match marker.
5. Init pass và generate trả đúng manifest.
6. Argo CD so sánh/sync đầu ra vào namespace/kind được cho phép.

### 9.2. Sync khi diff đúng

```powershell
argocd app sync cmp-render-lab --argocd-context cmp-lab-control
argocd app wait cmp-render-lab --sync --health --timeout 180 --argocd-context cmp-lab-control
kubectl --context gitops-lab -n cmp-render-workload get configmap cmp-render-result -o jsonpath='{.data.message}'
kubectl --context gitops-lab -n cmp-render-workload get configmap cmp-render-result -o jsonpath='{.data.revisionMarker}'
```

Chỉ đọc các trường không nhạy cảm của fixture. Ghi source revision, image digest sidecar và plugin config/version đã dùng. App Healthy của ConfigMap không chứng minh một renderer production có thể xử lý mọi input khác.

### 9.3. Init/generate có thể chạy lại mà không có sync mới

Tạo một commit fixture chỉ đổi revisionMarker thành fixture-v2, merge theo quy trình lab rồi refresh. Đối chiếu resolved revision và output mới trước manual sync; init phải được gọi lại cho lần generate khi Argo CD cần sinh manifest.

Có cache giữa các lần quan sát, nên không dùng số lần bấm Refresh làm số lần chắc chắn script đã chạy. Để kiểm chứng một render mới, dùng commit/input mới và log theo thời điểm; khi thật sự cần bỏ cache trong lab, dùng hard refresh của đúng app:

```powershell
argocd app get cmp-render-lab --hard-refresh --argocd-context cmp-lab-control
```

Hard refresh không cài lại plugin, không đổi ConfigMap và không restart sidecar. Ngược lại restart Pod không đảm bảo manifest cache lỗi cũ đã biến mất. Chọn thao tác theo lớp đang thay, không gọi cả hai theo phản xạ trên mọi app.

## 10. Thử lỗi theo từng giai đoạn

Các thử nghiệm sau chỉ làm ở source/Application lab, có baseline để trở lại. Tạo thay đổi riêng, ghi revision/input và kiểm tra đúng loại lỗi; không thử bằng sửa plugin dùng chung hoặc resource production.

| Thử nghiệm | Giai đoạn mong đợi từ chối | Bằng chứng cần thấy |
| --- | --- | --- |
| Bỏ marker .cmp-lab | Discovery | Plugin được chỉ tên không match nguồn theo rule đã cấu hình |
| Đặt RENDER_PROFILE thành giá trị ngoài lab | init | Thông báo unsupported profile và manifest generation thất bại |
| Destination khác hợp đồng script | init hoặc lớp Project | Phân biệt đúng lớp từ chối, không gộp mọi lỗi thành init pass |
| Làm configmap.yaml sai YAML | generate/Kustomize | Exit khác 0, không trả một file thành công từ lần trước |
| Kustomization không còn resource | generate guard | Output rỗng bị coi là lỗi của fixture |
| Chèn banner stdout vào generate trong image thử riêng | Parser manifest | Thể hiện vì sao stdout phải chỉ có objects |
| Plugin cố tình chạy lâu trên phiên bản thử riêng | Timeout | Request thất bại có giới hạn, không có side effect cluster |

Không cần chạy mọi thử nghiệm gây lỗi trên sidecar đang dùng ngay trong cùng một phiên. Những thay đổi code như banner/sleep nên chạy trong sandbox test hoặc plugin version/container thử riêng, không sửa bản v1.0 dùng bởi app khác để làm minh họa.

Với test profile không hợp lệ, cập nhật Application lab qua nguồn sở hữu thành:

```yaml
plugin:
  name: learning-renderer-v1.0
  env:
    - name: RENDER_PROFILE
      value: invalid-profile
```

Refresh đúng app/revision và quan sát lỗi init. ConfigMap live đã triển khai trước đó không nên bị plugin tự sửa/xóa, vì script không gọi API cluster; lỗi render cũng không phải một kết quả manifest rỗng thành công. Khôi phục profile lab qua nguồn sở hữu rồi xác nhận render mới trở lại.

Khi test output rỗng, chỉ thay source fixture có kiểm soát. Guard của learning-generate phải trả lỗi; không bật prune để “xem có xóa thật không”. Mục tiêu là chứng minh fail rõ ràng trước sync, không cần tạo một sự cố mất tài nguyên.

Trong CI của image, test scripts bằng image đã đóng gói và workspace bản sao có quyền ghi phù hợp UID 999. Chạy init rồi generate với env giống hợp đồng và xác nhận output parse được, inventory đúng một ConfigMap, namespace/message đúng, lỗi có exit khác 0 và stdout không lẫn log. Không thử trực tiếp trên checkout có thay đổi người khác vì init sửa Kustomization trong workspace.

Test local không có CMP socket/discovery/cache/luồng request Argo CD, nên vẫn cần canary trên instance lab để kiểm tra integration. Ngược lại app lab pass chưa thay thế kiểm tra lỗi/đầu vào của script trước khi phát hành image.

## 11. Environment và parameters là đầu vào không tin cậy mặc định

### 11.1. Ba nhóm env khác nhau

| Nhóm | Ví dụ | Nguồn/quyền kiểm soát |
| --- | --- | --- |
| Env của sidecar | TMPDIR, PATH, ARGOCD_EXEC_TIMEOUT | Người quản trị Deployment/image |
| Build env | ARGOCD_APP_REVISION, ARGOCD_APP_NAMESPACE | Thông tin request/build do Argo CD cấp |
| Env từ Application | RENDER_PROFILE thành ARGOCD_ENV_RENDER_PROFILE | Người được phép sửa Application/source |

Prefix ARGOCD_ENV_ giúp không ghi trực tiếp đè env hệ thống, nhưng không tự làm giá trị an toàn khi script sử dụng nó. Nếu code lấy giá trị rồi đưa vào `eval`, một command string hoặc đường dẫn không kiểm tra, prefix không ngăn injection hay path traversal.

Lab dùng allowlist profile và so namespace cố định, truyền đối số đã quote. Không dùng `sh -c "$ARGOCD_ENV_COMMAND"`, không nối string từ input thành lệnh tải/chạy code hoặc file path ra ngoài workspace. Với renderer tổng quát, parse kiểu dữ liệu rõ, validate path/enum/range và truyền argv thay vì command tự xây.

Không dùng Application env để chứa password/token, vì spec và các công cụ quan sát có thể cho nhiều người đọc hơn ý định. Credential cần được cấp theo cơ chế nền tảng, scope tối thiểu và không bị in qua stdout/stderr/debug.

### 11.2. Parameter announcements không tự cấp default cho runtime

Nếu thêm UI parameters, ví dụ một profile string, tác giả phải định nghĩa cùng default trong code. Những default hiển thị bởi announcements không tự được gửi như giá trị runtime nếu người dùng chưa đặt parameter.

Các parameters đặt trong Application có thể được truyền dưới dạng JSON trong ARGOCD_APP_PARAMETERS và các biến PARAM_ tương ứng. Dùng parser JSON đúng nghĩa, không tách JSON bằng grep/cut rồi nội suy vào shell. Kiểm tra collision/kiểu dữ liệu theo quy ước công cụ và chỉ dùng key được hỗ trợ.

Lab chỉ dùng env RENDER_PROFILE để giữ một đường input rõ ràng. Nếu sau này thêm parameter profile, chọn thứ tự ưu tiên cụ thể giữa env/parameter/default; không để hai nguồn cùng điều khiển rồi dựa vào thứ tự ngẫu nhiên.

## 12. Timeout, concurrency và kích thước nguồn

### 12.1. Timeout có nhiều lớp

Một lần render có thể chịu deadline từ server/controller tới repo-server và timeout command của CMP sidecar. Tăng một timeout không tự tăng các lớp còn lại. Tài liệu hiện có ARGOCD_EXEC_TIMEOUT cho command và ARGOCD_EXEC_FATAL_TIMEOUT cho việc cưỡng chế dừng sau thời gian thoát mềm.

Lab đặt exec timeout 30s để giới hạn một render ConfigMap nhỏ; nó không phải giá trị khuyến nghị cho mọi plugin. Các dependency/network calls bên trong cũng cần deadline/retry bounded, không vòng lặp vô hạn cho tới khi user sync timeout.

Nếu timeout xảy ra, kiểm tra phase nào chậm, revision/input, tài nguyên và network dependency. Không tăng mọi deadline lên hàng giờ để che deadlock hoặc tải dependency mutable. Tác vụ bị hủy cần dừng process con và dọn tạm theo khả năng; không để một downloader tiếp tục dùng resource vô hạn sau request lỗi.

### 12.2. Nhiều app và nhiều request

Cùng sidecar có thể phục vụ nhiều request/app. Không ghi output vào tên file global cố định hoặc cache theo mỗi app name mà bỏ qua repo/revision/input. Không coi lockRepo của plugin cũ là cơ chế bảo vệ cache tự viết trong sidecar mới.

Nếu cần cache dependency, khóa phải phản ánh đúng version/checksum/platform/toolchain liên quan, write nguyên tử, có giới hạn dung lượng và không chứa credential ngoài ý định. Cache không được làm request lỗi trả lại manifest thành công cũ của app khác.

Init/generate trong bài chỉ dùng workspace bản sao và file tạm mktemp, không dùng cache xuyên app. Đây là thiết kế đơn giản để dễ suy luận, không phải khẳng định sidecar tự cô lập mọi thư mục do tác giả tạo.

### 12.3. Tập file truyền tới plugin

Repo-server có khả năng loại một số file khỏi tar stream hoặc chỉ truyền phần nguồn theo cấu hình manifest-generate-paths ở bản hỗ trợ. Tối ưu này có thể làm marker, values hoặc file ngoài source path không còn có mặt.

Khi thiếu file, đối chiếu exclusion/path configuration với bản cài trước khi tắt mọi giới hạn. Tài liệu hiện có thay đổi glob `**` ở các bản mới; không chép pattern của release khác mà chưa kiểm tra. Loại `.git` khi plugin không cần và tránh thiết kế generate phụ thuộc một thư mục nằm ngoài tập file được hợp đồng cho phép.

Lab marker và mọi resource đều ở cùng apps/cmp-demo. Nếu exclusion vô tình bỏ .cmp-lab/configmap.yaml, cần sửa phạm vi hợp lý trong cấu hình nền tảng; không biến discovery thành match mọi repo để che file bị thiếu.

## 13. Ranh giới tin cậy và quyền tối thiểu

CMP được cài bởi nền tảng và code của nó chạy trên nguồn Git do người khác có thể sửa. Đánh giá cả hai phía: tool có thể thực thi extension/script nào từ repo, truy cập file/URL gì và được mount credential nào.

Các quyết định của lab có chủ ý:

- Scripts được bake trong image, không gọi script tùy ý từ repo.
- PreserveFileMode false; không giả định một file không có executable bit là không thể bị chạy qua shell nếu code chủ động gọi nó.
- ProvideGitCreds false; fixture không cần clone nguồn bổ sung.
- Không có kubeconfig, token cloud, key giải mã hoặc API apply trong plugin.
- Non-root, filesystem chỉ đọc ngoài mounts cần thiết, resource limits và tmp tách repo-server.
- Repository/app/project chỉ phục vụ namespace/kind lab, đường sửa sidecar/config thuộc quản trị nền tảng.

Nếu bật provideGitCreds, plugin có thêm khả năng dùng credential do repo-server cung cấp theo cơ chế đó; phải kiểm tra nguồn và bảo vệ khi sử dụng. Đây không phải cờ “mọi repository được phép”. Remote dependencies/egress/trust vẫn cần policy riêng.

Nếu thêm giải mã secret trong generate, Argo CD nhận manifest chứa giá trị để apply và cache. Đánh giá plaintext ở stdout, repo-server/cache, UI/log/artifact/backup theo thiết kế, không gọi đó là không có secret chỉ vì Git lưu ciphertext. Không dùng plugin lab này làm cớ đưa private key production vào sidecar dùng chung.

Mạng của các container trong cùng Pod là chung. Một NetworkPolicy chọn Pod repo-server không tách egress theo từng container CMP bằng selector chuẩn. Nếu các nhóm có trust khác nhau hoặc plugin cần credential mạnh, cân nhắc instance/renderer riêng và cơ chế cô lập tương ứng, không chỉ thêm một sidecar có tên khác.

Xem [Argo CD security considerations](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/) về nguồn repository và công cụ render. Một AppProject giới hạn kind không phải sandbox của code chạy trong plugin trước bước apply.

## 14. Cập nhật, version và rollback plugin

Coi release plugin là tổ hợp image digest, tool version, plugin.yaml, scripts và cấu hình sidecar. Spec.version là một phần identity để Application chọn renderer; nó không tự build, publish hay bảo đảm tính tương thích.

Khi đổi hành vi, có thể tạo learning-renderer-v1.1 và cho một app canary dùng bản đó. Nếu cần chạy hai phiên bản đồng thời, đăng ký sidecar/config với tên/version/socket không xung đột theo cơ chế hỗ trợ, đồng thời bảo đảm discovery không match nhầm. Không đổi output cho mọi app bằng cách thay script dưới cùng mutable tag mà không có kế hoạch.

Một luồng phát hành hợp lý:

1. Build/test image và config với fixtures đúng/sai, ghi digest/tool versions.
2. Render patch nền tảng và kiểm tra permissions/volumes/resources.
3. Rollout instance lab/canary, kiểm tra registration, discovery, init/generate, diff và sync app nhỏ.
4. Xác nhận cùng source/input cho output mong muốn, rồi chuyển app theo phạm vi đã chọn.
5. Giữ image/config cũ và kế hoạch trả lại plugin selection nếu cần.

Rollback phải khôi phục tổ hợp image/config/selection tương thích. Chỉ `rollout undo` Deployment có thể không trả ConfigMap đã đổi về nội dung cũ; chỉ revert Git cũng chưa chắc đã thay tiến trình đang giữ config. Nguồn quản trị cần ghi trạng thái được chấp nhận và rollout/refresh đúng lớp.

Nếu plugin mới render sai, ngăn sync/prune theo quyền và nguồn sở hữu app trong phạm vi liên quan, xác định desired output đã bị áp tới đâu rồi xử lý. Không trả một output rỗng thành công làm đường rollback và không gọi API cluster từ plugin để tự sửa side effects.

## 15. Chẩn đoán theo lifecycle

| Dấu hiệu | Lớp kiểm tra | Hướng xử lý |
| --- | --- | --- |
| No matches for kind ConfigManagementPlugin | Cách cài config | Đặt plugin.yaml trong sidecar/ConfigMap, không apply như CRD |
| Container không start | Image, interpreter/CRLF, binary CMP và mounts | Dùng image/tool hợp kiến trúc, đúng entrypoint; không đổi root tùy tiện |
| Permission denied tạo socket/tmp | UID/GID, fsGroup, volume permissions | Sửa đúng mount/ownership lab, không chmod 777 |
| Plugin không được nhận diện | Name/version, socket và config path | Đối chiếu learning-renderer-v1.0 với config được tiến trình nạp |
| Chỉ app này không match | Marker/source path/exclusions/discovery | Xác minh tập file thực; không mở glob toàn repo |
| Find command exit 0 nhưng không match | Stdout discovery | Cần output match không rỗng, không chỉ test thành công |
| Init lỗi profile/namespace | Env prefix và build env | Đọc ARGOCD_ENV_RENDER_PROFILE; phân biệt namespace đích với namespace Application |
| Generate báo YAML parser error | Stdout/log hoặc renderer output | Giữ stdout chỉ manifest; chẩn đoán qua stderr không nhạy cảm |
| Generate trả success khi renderer lỗi | Pipeline/exit code bị che | Truyền lỗi đúng; không dùng `|| true` hoặc pipeline thiếu xử lý |
| Sửa ConfigMap nhưng hành vi cũ | Config nạp lúc startup và mount/cache | Rollout đúng Pod; dùng render mới để xác nhận, không chỉ nhìn file nguồn |
| Pod restart nhưng vẫn thấy lỗi render cũ | Manifest cache | Hard refresh app lab khi cần, restart không thay thế cache invalidation |
| Local pass, Argo CD fail | Env, source files, UID, timeout/tool version khác | Tái tạo hợp đồng runtime có phạm vi, không dump toàn bộ credential |
| App liên tục OutOfSync | Random/time/dependency mutable hoặc renderer đổi | Cố định đầu vào và kiểm tra khả năng tái tạo |
| Render chậm/lẫn output | Shared tmp/cache hoặc thiếu resource | Tách dữ liệu theo request, bounded cache và giới hạn tài nguyên |

Khi debug, ghi app/revision/plugin/image digest/phase và một thông báo lỗi vừa đủ. Nếu cần bản sao workspace, chỉ thực hiện trên fixture hoặc dữ liệu được phép, giới hạn vòng đời/ACL và dọn qua runbook. Không copy cả checkout/env có credential vào thư mục debug dùng chung.

## 16. Tiêu chí hoàn thành và dọn lab

Bạn đạt mục tiêu khi giải thích được điều kiện chọn plugin, init chạy khi nào, generate trả gì và cách lỗi đi tới Argo CD. Phải phân biệt ConfigManagementPlugin config với CRD, sidecar init process với initContainer và render với sync/hook.

Với lab, cần evidence sidecar/config được nhận diện đúng version, marker match, profile hợp lệ render đúng một ConfigMap tại namespace đích, sync/readback dữ liệu fixture và lỗi ở từng phase không bị che thành thành công. Ghi rõ những test chỉ làm trong sandbox và những test đã quan sát qua Argo CD.

Khi dọn, xác nhận app khác không dùng plugin/sidecar/config này. Xử lý Application/ConfigMap workload theo ownership/finalizer/cascade, sau đó mới gỡ plugin selection và sidecar/config riêng qua nguồn nền tảng. Không gỡ shared volumes/initContainer mà renderer khác còn cần.

Nếu giữ plugin lab để học tiếp, giữ image digest/config baseline và thông tin ownership. Không xóa repo-server/CRD hay restart cả control plane dùng chung chỉ để kết thúc một bài. Các credential hoặc registry artifacts riêng của lab được thu hồi/dọn theo retention của nền tảng, không ảnh hưởng release khác.