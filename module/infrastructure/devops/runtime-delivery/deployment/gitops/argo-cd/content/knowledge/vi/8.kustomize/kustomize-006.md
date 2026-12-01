# Ghim phiên bản Kustomize và kiểm soát build options

Kết quả build Kustomize phụ thuộc vào cả mã nguồn lẫn công cụ thực thi. Một overlay không đổi trong Git vẫn có thể tạo manifest khác sau khi nâng cấp Argo CD, thay binary Kustomize hoặc đổi các cờ build dùng chung. Vì vậy, ghim Git revision chưa đủ để mô tả đầy đủ môi trường tạo trạng thái mong muốn.

Bài học thuộc chương **Kustomize** của module **DEVOPS_ARGO_CD**, tập trung vào việc chọn phiên bản Kustomize cho `Application`, cung cấp binary tương ứng trong Argo CD và quản lý build options theo phạm vi ảnh hưởng. Mục tiêu là tái tạo được manifest, nâng cấp có bằng chứng và chẩn đoán đúng lỗi công cụ thay vì sửa overlay theo phỏng đoán.

## 1. Các loại phiên bản không được nhầm lẫn

| Giá trị | Ví dụ | Nó quyết định điều gì? |
|---|---|---|
| Phiên bản Argo CD | Phiên bản image Argo CD đang cài | Hành vi của hệ thống GitOps và các công cụ được đóng gói mặc định |
| Phiên bản Kustomize | `v5.7.0` | Binary dùng để build overlay |
| Git revision | Commit hoặc tag của repository ứng dụng | Nội dung manifest, base, overlay và patch được đọc |
| `apiVersion` của Kustomization | `kustomize.config.k8s.io/v1beta1` | Dạng khai báo tài liệu Kustomization, không phải phiên bản binary |
| Kustomize nhúng trong kubectl | Phụ thuộc bản kubectl | Công cụ dùng khi chạy `kubectl kustomize` local |

Các số phiên bản Kustomize trong bài chỉ minh họa cơ chế triển khai song song; thay bằng những bản đã được đội nền tảng đánh giá cho môi trường của bạn.

Argo CD đóng gói các công cụ render trong image và repo-server chịu trách nhiệm tạo manifest. Kustomize cài trên laptop không quyết định bản Kustomize trong repo-server. [Custom Tooling của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

Có thể mô tả bộ đầu vào cần ghi nhận như sau:

```text
Manifest mong muốn = build(
  Git revision,
  overlay và dependency,
  override của Application,
  binary Kustomize,
  build options,
  môi trường và công cụ phụ trợ liên quan
)
```

Nếu một thành phần trong bộ này thay đổi, cần kiểm tra lại kết quả thay vì chỉ nhìn lịch sử commit của overlay.

## 2. Chọn phiên bản mặc định hay phiên bản đăng ký riêng

Nếu `Application` không chọn version riêng, hệ thống sử dụng công cụ mặc định theo cấu hình và image Argo CD. Cách này đơn giản, nhưng các ứng dụng phụ thuộc vào vòng đời nâng cấp nền tảng.

Argo CD hỗ trợ đăng ký nhiều phiên bản Kustomize và cho ứng dụng chọn một phiên bản. Quy trình có ba bước tách biệt:

1. **Cung cấp binary:** file thực thi phải tồn tại trong môi trường repo-server.
2. **Đăng ký:** cấu hình ánh xạ tên version tới đường dẫn binary trong `argocd-cm`.
3. **Chọn:** `Application.spec.source.kustomize.version` tham chiếu đúng tên version đó.

Chỉ thêm `version` vào Application không làm Argo CD tự tải hoặc tự cài binary. [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

```mermaid
flowchart LR
    A[Application chọn version] --> B[argocd-cm đăng ký tên và đường dẫn]
    B --> C[Binary đã có trong repo-server]
    C --> D[Build với bộ options tương ứng]
    D --> E[Manifest mong muốn]
    E --> F[So sánh và sync với cluster]
```

Nếu ứng dụng chọn version chưa được đăng ký, cần xử lý cấu hình công cụ. Không coi đây là yêu cầu Argo CD âm thầm dùng một bản gần giống. Mã nguồn Argo CD xác định lỗi version chưa đăng ký khi không tìm thấy ánh xạ phù hợp. [Cơ chế chọn binary trong Argo CD](https://github.com/argoproj/argo-cd/blob/stable/util/settings/settings.go).

## 3. Cung cấp binary trong repo-server

Có hai cách triển khai phổ biến:

| Cách cung cấp | Lợi ích | Điều cần quản lý |
|---|---|---|
| Image repo-server tùy chỉnh | Toolchain được đóng gói cùng image, dễ tái tạo bằng artifact | Quy trình build image, bản Argo CD nền và phát hành image mới |
| Init container và volume dùng chung | Có thể đưa binary vào đường dẫn riêng mà không thay toàn bộ image | Artifact nguồn, mount, quyền thực thi và sự sẵn sàng khi Pod khởi động |

Đây là những mô hình được Argo CD mô tả cho việc bổ sung công cụ. Chọn mô hình phù hợp với cơ chế cài đặt và quản lý nền tảng của tổ chức. [Adding Tools Via Volume Mounts và BYOI](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

Ví dụ mục tiêu sau khi triển khai:

```text
/custom-tools/kustomize_5_6_0
/custom-tools/kustomize_5_7_0
```

Các đường dẫn trên nằm **bên trong container repo-server**, không phải đường dẫn trên laptop hay node Kubernetes. Trước khi đăng ký, cần kiểm tra:

- Binary đúng hệ điều hành và kiến trúc của container.
- File có quyền thực thi đối với user chạy repo-server.
- Phiên bản thực tế khớp artifact đã phê duyệt.
- Nội dung binary có thể được xác minh bằng checksum hoặc cơ chế kiểm chứng artifact của tổ chức.
- Mọi replica repo-server đều có cùng đường dẫn và cùng nội dung công cụ.

Không ghi đè nội dung `kustomize_5_6_0` bằng một binary mới nhưng giữ nguyên tên. Khi đó Application trông như vẫn ghim version cũ, trong khi công cụ thực tế đã khác.

Với init container, nên sử dụng artifact cố định và nguồn lưu trữ có thể truy xuất ổn định. Tải tên `latest` trong mỗi lần Pod khởi động làm việc khởi động lại nền tảng có thể thay đổi toolchain mà không có thay đổi Application.

## 4. Đăng ký version bằng argocd-cm

Phần cấu hình liên quan có dạng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-cm
    app.kubernetes.io/part-of: argocd
data:
  kustomize.path.v5.6.0: /custom-tools/kustomize_5_6_0
  kustomize.path.v5.7.0: /custom-tools/kustomize_5_7_0
```

Đây là đoạn minh họa các key cần quản lý, không phải toàn bộ cấu hình `argocd-cm` của một hệ thống đang hoạt động. Tích hợp các key vào nguồn cấu hình nền tảng hiện có để giữ các thiết lập khác và tránh bị một controller cài đặt ghi đè.

Chuỗi version trong key đăng ký và Application phải khớp. Quy ước đặt tên nên nhất quán, chẳng hạn cùng dùng tiền tố `v`.

`kustomize.path.<version>` là dạng cấu hình hiện hành cho đường dẫn. Một số tài liệu hoặc cấu hình cũ có `kustomize.version.<version>`; kiểm tra tài liệu phiên bản đang vận hành và tránh tạo hai đăng ký trùng cùng một version. [Ví dụ cấu hình argocd-cm](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

### Xác minh file thật, không chỉ ConfigMap

Trong môi trường lab có quyền đọc và exec phù hợp:

```bash
kubectl get configmap argocd-cm -n argocd -o yaml
kubectl get pods -n argocd -l app.kubernetes.io/name=argocd-repo-server
kubectl exec -n argocd POD_NAME -c argocd-repo-server -- /custom-tools/kustomize_5_7_0 version
```

Thay `POD_NAME` bằng Pod thực tế và kiểm tra từng replica liên quan. Các lệnh này phân biệt ba bằng chứng: đăng ký đã có, Pod đã chạy và binary tại đường dẫn đó thực sự thực thi được.

Nếu chỉ chạy `kustomize version` mà không dùng đường dẫn đã đăng ký, có thể bạn đang kiểm tra binary mặc định trên `PATH`, không phải bản Application sẽ chọn.

## 5. Ghim version trong Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: refs/tags/payments-config-2026.11.0
    path: apps/payments/overlays/staging
    kustomize:
      version: v5.7.0
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

URL, ứng dụng và Git tag là dữ liệu minh họa. Giả sử tag có thật, thư mục overlay có `kustomization.yaml` hợp lệ và version đã được cung cấp, đăng ký theo các phần trước.

Hai tham chiếu trong ví dụ có mục đích khác nhau:

- `targetRevision` chọn nội dung cấu hình ứng dụng trong Git.
- `kustomize.version` chọn công cụ build nội dung đó.

Muốn đổi công cụ mà giữ nguyên đầu vào ứng dụng để so sánh, chỉ đổi `kustomize.version` trong bản thử nghiệm. Muốn đổi cấu hình ứng dụng, thay Git revision theo quy trình review. Tách hai biến thay đổi giúp nguyên nhân khác biệt dễ xác định hơn.

CLI cũng có thể chỉnh version của một ứng dụng lab:

```bash
argocd app set payments-staging --kustomize-version v5.7.0
```

Với Application được Git hoặc ApplicationSet quản lý, cập nhật manifest hoặc template sở hữu cấu hình để thay đổi tồn tại lâu dài. Lệnh CLI không thay thế lịch sử xét duyệt trong Git. [Chọn version cho Application](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

## 6. Build options là một lớp cấu hình riêng

Argo CD cung cấp hai nhóm key trong `argocd-cm`:

```yaml
data:
  kustomize.buildOptions: --load-restrictor LoadRestrictionsRootOnly
  kustomize.buildOptions.v5.7.0: --load-restrictor LoadRestrictionsRootOnly
```

`kustomize.buildOptions` cấu hình build cho công cụ mặc định; `kustomize.buildOptions.<version>` khai báo options theo version đã đăng ký. Đây là cấu hình nền tảng, không phải field tùy ý đặt trong `kustomization.yaml` hoặc `Application.spec.source.kustomize.buildOptions`. [Kustomize build Options/Parameters](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomize-build-optionsparameters).

Khi chuẩn hóa, quản lý chuỗi cờ cần thiết của mỗi version một cách đầy đủ. Không mặc định rằng chuỗi version-specific được nối với chuỗi mặc định. Kiểm tra hành vi của đúng bản Argo CD đang chạy và bằng chứng lệnh build thực tế.

Ví dụ, nếu một ứng dụng cần Helm inflation, đừng chỉ thêm `--enable-helm` rồi suy ra những cờ giới hạn tải file khác chắc chắn còn được áp dụng. Ghi rõ bộ options mong muốn và kiểm tra kết quả.

### Chuỗi cờ không phải shell script

Build options được Argo CD chuyển thành tham số cho công cụ; không nên dùng nó như một chuỗi lệnh shell có pipe, đổi thư mục hoặc redirect. Chọn đúng flag do binary hỗ trợ và tránh những giá trị phụ thuộc cách shell trên laptop xử lý dấu nháy. [Mã nguồn gọi Kustomize build](https://github.com/argoproj/argo-cd/blob/stable/util/kustomize/kustomize.go).

Không phải mọi cờ hợp lệ trên CLI đều phù hợp với repo-server. Chẳng hạn, một cờ xuất kết quả ra file có thể làm thay đổi luồng manifest mà Argo CD cần đọc. Cấu hình nền tảng phải phục vụ việc tạo đúng manifest cho Argo CD, không chỉ đạt mã thoát thành công khi thử tay.

## 7. Hiểu đúng load restrictor

Hai giá trị thường được nhắc tới:

| Giá trị | Ý nghĩa cần hiểu |
|---|---|
| `LoadRestrictionsRootOnly` | Giữ giới hạn tải file theo root của Kustomization |
| `LoadRestrictionsNone` | Cho phép Kustomization tải file ngoài root đó trong phạm vi môi trường cho phép |

Nới load restrictor tác động tới khả năng tái sử dụng và ranh giới đọc file của build. Nó không cấp quyền Kubernetes cho ứng dụng và không thay thế các kiểm soát đường dẫn riêng của Argo CD. [Kustomize load restrictor](https://github.com/kubernetes-sigs/kustomize/blob/master/kustomize/commands/build/flagloadrestrictor.go).

Đặc biệt, root của một Kustomization không đồng nhất với gốc toàn bộ Git repository. Một file vẫn nằm trong Git có thể nằm ngoài root của Kustomization đang tham chiếu nó.

Ví dụ:

```text
apps/payments/
├── shared/
│   └── app.properties
└── overlays/
    └── staging/
        └── kustomization.yaml
```

Overlay trực tiếp dùng file bên ngoài thư mục của nó:

```yaml
configMapGenerator:
  - name: payments-config
    files:
      - ../../shared/app.properties
```

Nếu bị từ chối vì giới hạn tải file, trước tiên xem có thể tổ chức lại nguồn hay không. Một cách là tạo `apps/payments/shared/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
configMapGenerator:
  - name: payments-config
    files:
      - app.properties
```

Sau đó để overlay tham chiếu Kustomization dùng chung:

```yaml
resources:
  - ../../shared
```

Cách này đặt việc đọc file cạnh chính file đó. Việc tham chiếu một base/Kustomization qua `resources` là cơ chế khác với việc generator tùy ý đọc file ngoài root. Không kết luận rằng dùng `../../base` trong một cấu trúc base/overlay thông thường luôn đòi `LoadRestrictionsNone`.

Nếu vẫn cần nới giới hạn, ghi rõ lý do, các ứng dụng chịu ảnh hưởng và cách kiểm tra. Không đổi cờ dùng chung toàn hệ thống chỉ để xử lý một đường dẫn chưa được phân tích.

## 8. Bật Helm hoặc plugin phải kèm kiểm soát toolchain

### Helm inflation

Kustomize có thể render Helm chart khi được bật khả năng tương ứng. Một cấu hình minh họa theo version:

```yaml
data:
  kustomize.path.v5.7.0: /custom-tools/kustomize_5_7_0
  kustomize.buildOptions.v5.7.0: --load-restrictor LoadRestrictionsRootOnly --enable-helm
```

Ngoài Kustomize, cần bảo đảm Helm binary và các dependency mà build sử dụng đã có, phiên bản phù hợp và truy cập được nguồn chart. Ghim Kustomize không tự ghim Helm, chart hoặc dữ liệu tải từ mạng. Argo CD cũng mô tả việc bật `--enable-helm` qua build options hoặc dùng plugin quản lý cấu hình. [Kustomizing Helm charts](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomizing-helm-charts).

Đây là ví dụ cơ chế, không phải yêu cầu bật Helm cho mọi ứng dụng Kustomize. Cấu hình theo version vẫn có thể ảnh hưởng mọi ứng dụng chọn version đó; “theo version” chưa đồng nghĩa với “chỉ một Application”.

### Plugin và chương trình phụ trợ

Các cờ cho plugin hoặc thực thi công cụ ngoài có thể mở rộng hành vi của build. Trước khi bật, xác định mã nào được chạy, ai được thay đổi mã đó, công cụ phụ trợ ở đâu và repo-server cung cấp những tài nguyên gì cho quá trình đó.

Quyền sync một Deployment và quyền thay đổi môi trường render là hai phạm vi khác nhau. Nên để đội nền tảng quản lý toolchain và các cờ dùng chung qua quy trình riêng, trong khi đội ứng dụng sử dụng tập khả năng đã được công bố.

## 9. Quy trình nâng cấp không đổi nhiều biến cùng lúc

Một quy trình đề xuất khi chuyển từ bản đang dùng sang bản mới:

1. Ghi nhận Git revision, overlay, override, version cũ, options và các dependency.
2. Cung cấp binary mới song song, giữ binary và đăng ký cũ để phục hồi.
3. Đăng ký version mới và bộ options cần thiết mà chưa chuyển hàng loạt Application.
4. Chạy cùng một bộ đầu vào bằng hai công cụ để so sánh.
5. Dùng ứng dụng lab hoặc một đợt chuyển có phạm vi hẹp để kiểm tra qua Argo CD.
6. Review thay đổi ngữ nghĩa, sau đó chuyển các ứng dụng theo từng nhóm.
7. Chỉ dọn version cũ sau khi kiểm kê không còn bên sử dụng và hết thời hạn phục hồi đã thống nhất.

### So sánh đầu ra của hai binary

Giả sử bạn đã chuẩn bị đúng hai công cụ trong môi trường CI hoặc máy kiểm tra:

```bash
./tools/kustomize_5_6_0 build apps/payments/overlays/staging --load-restrictor LoadRestrictionsRootOnly > render-old.yaml
./tools/kustomize_5_7_0 build apps/payments/overlays/staging --load-restrictor LoadRestrictionsRootOnly > render-new.yaml
git diff --no-index -- render-old.yaml render-new.yaml
```

Đây là lệnh minh họa, yêu cầu các file công cụ và overlay có thật. Dùng cùng checkout của một commit và cùng các đầu vào khác. Nếu chỉ thay binary để đo ảnh hưởng phiên bản, không đồng thời cập nhật image ứng dụng hoặc remote base.

Khác thứ tự trình bày YAML cần được phân biệt với khác ngữ nghĩa. Các thay đổi nên xem kỹ gồm:

- Định danh tài nguyên: group, kind, namespace, name.
- Selector và label của Pod template.
- Image, replicas, env và tham chiếu ConfigMap/Secret.
- Tên tài nguyên generator có hash và các name reference liên quan.
- Số lượng tài nguyên được tạo, tài nguyên biến mất hoặc phát sinh thêm.
- Kết quả patch, transformer và các cảnh báo về field cũ.

Build thành công không tự bảo đảm một Deployment có selector hợp lệ, image tồn tại hay API server chấp nhận mọi tài nguyên.

### Chốt bộ options cho bản mới

Nếu cần đổi cả version lẫn options, tách thành hai bước so sánh khi có thể: trước tiên đo thay đổi do version với options tương đương, sau đó đo thay đổi do options. Khi một flag không còn được hỗ trợ, ghi rõ thay đổi tương thích và lý do lựa chọn thay thế.

## 10. Xác minh qua Argo CD và vòng đời cấu hình

Sau khi cập nhật nguồn cấu hình nền tảng và Application lab:

```bash
argocd app get payments-staging --hard-refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Hard refresh giúp làm mới việc lấy nguồn và tạo manifest, tránh chỉ đánh giá một kết quả cache cũ. Khi chẩn đoán lỗi, xem cả điều kiện của Application và thông tin manifest generation trong log repo-server phù hợp.

Thay `argocd-cm` không đồng nghĩa mọi tiến trình đã đọc cấu hình mới hoặc các Pod đã có binary mới. Tài liệu Argo CD lưu ý có thể cần restart để thay đổi build options có hiệu lực. Nếu đổi image hoặc volume chứa công cụ, thực hiện rollout theo cơ chế cài đặt của hệ thống rồi kiểm tra từng replica trước khi kết luận. [Build options và áp dụng cấu hình](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomize-build-optionsparameters).

Nếu cùng một ứng dụng lúc build được lúc lỗi không tìm file, kiểm tra tính đồng nhất giữa các repo-server replica. Việc một Pod có binary không chứng minh toàn bộ dịch vụ có binary đó.

Với các ứng dụng đang auto-sync, một thay đổi công cụ hoặc options có thể tạo manifest mới khi refresh dù Git ứng dụng không đổi. Kế hoạch nâng cấp nền tảng cần xác định thời điểm kiểm tra diff và cách phối hợp chính sách sync hiện hành.

## 11. Chẩn đoán theo lớp lỗi

| Triệu chứng | Lớp cần kiểm tra | Hành động cụ thể |
|---|---|---|
| Version chưa đăng ký | Tên version và `argocd-cm` | So khớp chính xác version trong Application với key đăng ký |
| Binary không tồn tại | Image, init container và mount | Kiểm tra đường dẫn bên trong từng repo-server Pod |
| `permission denied` hoặc lỗi thực thi | Quyền file, kiến trúc, môi trường runtime | Chạy `version` bằng đúng đường dẫn và user của container |
| `unknown flag` | Cặp version và options | Đọc help của chính binary, cập nhật bộ cờ tương ứng |
| Field Kustomization không được nhận | Phiên bản công cụ hoặc cú pháp đầu vào | Xác minh binary thực tế trước khi sửa file nguồn |
| Lỗi tải file ngoài root | Đường dẫn và load restrictor | Đánh giá tổ chức base/generator trước khi nới cờ |
| Helm inflation báo thiếu công cụ | Toolchain phụ trợ | Kiểm tra Helm binary, chart source và môi trường build |
| Local khác Argo CD | Binary, options, overrides hoặc dependency | So toàn bộ đầu vào thay vì chỉ Git revision |
| Đổi ConfigMap nhưng kết quả cũ | Vòng đời cấu hình hoặc cache | Xác nhận tiến trình nhận cấu hình, rollout khi cần và hard refresh |
| Chỉ một số lần build lỗi | Các replica không đồng nhất | Kiểm tra image, mount và checksum trên toàn bộ replica |
| Build được nhưng sync bị từ chối | Manifest hoặc chính sách Kubernetes | Đọc lỗi tài nguyên đích; không tiếp tục đổi version thiếu bằng chứng |

Khi đọc log, phân biệt lỗi lấy nguồn, lỗi công cụ không chạy được, lỗi build và lỗi apply. Chúng có thể xuất hiện trong cùng một trải nghiệm UI nhưng cần cách xử lý khác nhau.

## 12. Phục hồi và giữ khả năng tái tạo

Nếu version mới tạo lỗi, một kế hoạch phục hồi cần có đủ ba phần:

1. Binary cũ còn tồn tại và đăng ký vẫn hợp lệ.
2. Application hoặc template được đưa về version cũ trong Git.
3. Build options và các dependency liên quan được đưa về bộ đầu vào đã biết.

Sau đó refresh, xem manifest và diff trước khi sync theo runbook. Chỉ đổi version về cũ không tự đảo ngược mọi tác động đã xảy ra trong cluster; thay đổi tài nguyên hoặc dữ liệu từ lần triển khai trước cần được đánh giá riêng.

Để một tên version có ý nghĩa lâu dài, lưu lại nguồn artifact, checksum, image repo-server chứa nó, bộ options, danh sách ứng dụng dùng và bằng chứng build quan trọng. Khi nâng cấp Argo CD, kiểm tra lại đăng ký custom tool, mount, cấu hình và khả năng tương thích thay vì giả định chúng tồn tại nguyên vẹn.

## 13. Bài thực hành

Trong môi trường lab, thực hiện một đợt chuyển version có phạm vi hẹp:

1. Kiểm kê bản Kustomize mặc định và bản nhúng trong kubectl local; giải thích vì sao chúng có thể khác nhau.
2. Chuẩn bị hai binary theo quy trình artifact của đội và đăng ký hai đường dẫn riêng.
3. Tạo Application ghim một Git tag và chọn version thứ nhất.
4. Build cùng overlay bằng hai binary với cùng bộ options; phân loại diff định danh, nội dung và trình bày.
5. Chuyển Application lab sang version thứ hai, hard refresh và đối chiếu manifest do Argo CD tạo.
6. Thử một tên version chưa đăng ký để quan sát lỗi, sau đó khôi phục bằng cấu hình hợp lệ.
7. Ghi lại các bước đưa ứng dụng về bản cũ, gồm cả binary, version selector và build options.

Bạn hoàn thành bài thực hành khi có thể chứng minh Application đang dùng đúng binary và đúng bộ cờ, đồng thời giải thích mọi thay đổi manifest phát sinh từ việc nâng cấp. Ghim phiên bản có giá trị khi tên trong YAML được nối với một toolchain có thật, kiểm chứng được và được quản lý xuyên suốt vòng đời GitOps.