# Khai báo chart từ Helm repository hoặc từ Git

Trong Argo CD, cùng một Helm chart có thể được lấy từ một kho phát hành chart hoặc từ thư mục mã nguồn trong Git. Chọn đúng loại nguồn giúp Argo CD tìm đúng chart, hiểu đúng phiên bản cần triển khai và tái tạo được trạng thái mong muốn khi đối soát với Kubernetes.

Bài học thuộc chương **Helm** của module **DEVOPS_ARGO_CD**, tập trung vào khai báo nguồn cho `Application`. Sau bài học, bạn có thể phân biệt `chart` với `path`, chọn đúng ý nghĩa của `targetRevision`, cấu hình values phù hợp và xác định lỗi xảy ra ở bước lấy nguồn, render hay đồng bộ.

## 1. Vị trí của Helm trong luồng GitOps

Argo CD dùng Helm để chuyển chart và values thành manifest Kubernetes qua cơ chế `helm template`; vòng đời đồng bộ ứng dụng do Argo CD quản lý. Vì vậy, triển khai chart qua Argo CD không đồng nghĩa với việc Argo CD chạy một chuỗi `helm install` rồi `helm upgrade` như người vận hành Helm trực tiếp. [Tài liệu Helm trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

```mermaid
flowchart LR
    A[Application được quản lý trong Git] --> B{Nguồn chart}
    B --> C[Helm repository: chart và phiên bản]
    B --> D[Git: revision và thư mục chart]
    C --> E[Chart cộng values]
    D --> E
    E --> F[Render manifest Kubernetes]
    F --> G[Argo CD so sánh với cluster]
    G --> H[Sync theo chính sách]
```

Một tổ chức vẫn có thể lấy Git làm nơi xét duyệt trạng thái mong muốn khi chart nằm ngoài Git: manifest `Application` trong Git ghi rõ repository, tên chart, phiên bản và values. Pull request thay đổi những khai báo này trở thành đơn vị xét duyệt triển khai. Cần bảo đảm các artifact được tham chiếu còn truy xuất được và không bị thay nội dung ngoài quy trình.

Ví dụ, nhóm ứng dụng đề xuất tăng chart từ `1.4.2` lên `1.5.0`; nhóm nền tảng xem diff tài nguyên do phiên bản mới tạo ra; sau khi merge và cập nhật `Application`, Argo CD mới có trạng thái mong muốn mới để đối soát.

## 2. Hai kiểu nguồn và các field quyết định

| Nội dung | Chart từ Helm repository HTTP(S) | Chart nằm trong Git |
|---|---|---|
| `repoURL` | URL gốc của Helm repository | URL clone Git repository |
| Field chọn chart | `chart: payments-api` | `path: charts/payments-api` |
| `targetRevision` | Phiên bản chart, ví dụ `1.4.2` | Branch, tag hoặc commit SHA |
| Dữ liệu được lấy | Chart đã đóng gói | Thư mục chart tại Git revision đã chọn |
| `chart` | Có | Không khai báo |
| `path` | Không dùng để chọn chart | Trỏ tới thư mục chứa `Chart.yaml` |
| Điểm thường nhầm | Dùng image tag làm chart version | Dùng chart version làm Git revision |

Sự khác nhau giữa `chart`, `path` và `targetRevision` là quy ước của nguồn trong `Application`. Đặc biệt, chart được lưu trong Git vẫn dùng `path`, dù file `Chart.yaml` có field `name`. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Có ba loại phiên bản cần tách biệt:

- **Git revision:** xác định ảnh chụp mã nguồn repository.
- **Chart version:** trường `version` trong `Chart.yaml`, dùng để định danh bản phát hành chart đóng gói.
- **Ứng dụng hoặc container image:** `appVersion` là metadata của chart; image tag hay digest thực tế do template và values quyết định.

Ba giá trị có thể khác nhau. Chart `1.4.2` hoàn toàn có thể triển khai image `2026.11.0`; Git tag chứa chart đó có thể mang tên `delivery-2026.11.0`. Không có cơ chế tự động buộc các giá trị này phải giống nhau. [Cấu trúc và metadata Helm chart](https://helm.sh/docs/topics/charts/).

## 3. Điều kiện cho các ví dụ

Các URL thuộc `example.com`, chart `payments-api` và phiên bản trong bài là dữ liệu minh họa. Khi thực hành, thay chúng bằng nguồn có thật của bạn. Giả sử chart hỗ trợ `replicaCount`, `image.repository` và `image.tag`; với chart khác, phải kiểm tra schema và values của chính chart đó.

Môi trường cần có:

1. Argo CD đã cài đặt, CLI đã đăng nhập và `kubectl` đang dùng đúng cluster.
2. Namespace quản lý Argo CD là `argocd`.
3. Project cho phép repository và đích triển khai tương ứng.
4. Argo CD có quyền truy cập nguồn và quyền tạo tài nguyên trong namespace đích.

Hai `Application` dưới đây dùng hai namespace khác nhau để có thể so sánh độc lập. Nếu chart tự khai báo tài nguyên ở cấp cluster, namespace khác nhau vẫn chưa đủ để tránh xung đột; khi đó chỉ thực hành một phương án tại một thời điểm hoặc sửa thiết kế bài lab.

## 4. Khai báo chart từ Helm repository HTTP(S)

Helm repository truyền thống cung cấp `index.yaml` mô tả các chart và phiên bản, cùng URL tới các gói chart. Gói có thể được lưu ở vị trí khác với file index. Do đó, `repoURL` phải là URL repository mà Helm có thể sử dụng, thay vì URL trang giới thiệu chart hay đường dẫn clone Git. [Helm Chart Repository Guide](https://helm.sh/docs/topics/chart_repository/).

Ví dụ manifest `Application`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-repo
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://charts.example.com/platform
    chart: payments-api
    targetRevision: "1.4.2"
    helm:
      valuesObject:
        replicaCount: 2
        image:
          repository: registry.example.com/team/payments-api
          tag: "2026.11.0"
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-dev-repo
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Ở đây, yêu cầu nghiệp vụ của cấu hình là: lấy **bản phát hành chart `payments-api` phiên bản `1.4.2`**, render với hai replica và image đã chọn, rồi quản lý tài nguyên trong namespace `payments-dev-repo`.

Các quyết định trong ví dụ:

- `chart` chỉ là tên chart; không viết `platform/payments-api`. `platform` thường là alias cục bộ khi dùng Helm CLI, không phải một phần bắt buộc của tên chart trong Argo CD.
- `targetRevision` ghim một bản phát hành chart cụ thể, giúp việc xét duyệt nâng cấp rõ ràng.
- `valuesObject` giữ overrides ngay trong khai báo `Application`, thuận tiện cho cấu hình nhỏ.
- Không có `automated`, nên ví dụ thực hiện sync thủ công.
- `CreateNamespace=true` yêu cầu Argo CD tạo namespace đích khi cần; nó không cấp thêm quyền Kubernetes cho Argo CD.

Có thể đăng ký một Helm repository bằng CLI:

```bash
argocd repo add https://charts.example.com/platform --type helm --name platform
argocd repo list
```

Lệnh `helm repo add` trên laptop chỉ thiết lập Helm của laptop; nó không cấu hình repository hay credential cho Argo CD trong cluster. Với nguồn riêng tư, dùng phương thức credential được tổ chức quản lý và đúng loại repository `helm`. Không đưa mật khẩu hoặc token vào `repoURL` của `Application`. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

### Giới hạn phạm vi: repository HTTP(S) và OCI

Chart cũng có thể được phân phối qua OCI registry. OCI cần cách cấu hình tương ứng của Argo CD; không giả định một registry có `index.yaml` như Helm repository HTTP(S). Bài này dùng repository HTTP(S) để làm rõ hai nhánh `chart` và `path`; khi chuyển sang OCI, kiểm tra cấu hình repository và cú pháp của phiên bản Argo CD đang chạy. [Helm trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 5. Khai báo chart từ Git

Giả sử repository có cấu trúc:

```text
delivery-config/
├── applications/
│   ├── payments-repo.yaml
│   └── payments-git.yaml
└── charts/
    └── payments-api/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-dev.yaml
        └── templates/
            ├── deployment.yaml
            └── service.yaml
```

Nội dung minh họa của `Chart.yaml`:

```yaml
apiVersion: v2
name: payments-api
version: 1.4.2
appVersion: "2026.11.0"
```

Nội dung minh họa của `values-dev.yaml`:

```yaml
replicaCount: 2
image:
  repository: registry.example.com/team/payments-api
  tag: "2026.11.0"
```

Manifest `Application` lấy chart tại Git tag đã phát hành:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-git
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: refs/tags/delivery-2026.11.0
    path: charts/payments-api
    helm:
      valueFiles:
        - values-dev.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-dev-git
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Trong ví dụ này:

1. Argo CD giải quyết Git revision `refs/tags/delivery-2026.11.0`.
2. Nó tìm chart trong `charts/payments-api` của revision đó.
3. Nó lấy values mặc định và file override `values-dev.yaml` để render.
4. Manifest đã render được so sánh với tài nguyên tại đích đã khai báo.

Không thêm `chart: payments-api` vào nguồn Git. `path` là đường dẫn từ gốc repository tới thư mục chart, không phải tới `templates/`, không phải file `Chart.yaml` và không phải URL trên giao diện Git. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Branch, tag hay commit SHA?

| Cách chọn Git revision | Ví dụ | Ý nghĩa vận hành |
|---|---|---|
| Branch | `main` | Các commit mới trên branch có thể trở thành trạng thái mong muốn mới khi Argo CD refresh |
| Tag | `refs/tags/delivery-2026.11.0` | Diễn đạt một mốc phát hành; cần chính sách không di chuyển tag |
| Commit SHA đầy đủ | SHA của commit đã xét duyệt | Chỉ định chính xác một commit, thuận tiện cho truy vết |

Ở môi trường phát triển, theo dõi branch có thể phù hợp với tốc độ thay đổi. Với đợt phát hành cần kiểm soát, tag được bảo vệ hoặc commit SHA giúp việc xét duyệt cụ thể hơn. Khi đã ghim Git revision, sửa `version` trong `Chart.yaml` ở một commit khác chưa làm `Application` chuyển sang commit đó. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

## 6. Values phải thuộc đúng nguồn

Với chart trong Git, `values-dev.yaml` ở ví dụ được hiểu tương đối với thư mục chart `charts/payments-api`. Vì thế không lặp lại thành `charts/payments-api/values-dev.yaml` trong `valueFiles` của ví dụ đó.

Với chart lấy từ Helm repository, không thể giả định Argo CD sẽ tìm `values-dev.yaml` trong một Git repository bất kỳ chỉ vì file `Application` được lưu ở đó. Các lựa chọn thường gặp là:

- Dùng `valuesObject` trong `Application`, như ví dụ nguồn Helm repository.
- Dùng file values có sẵn trong nội dung chart được lấy về.
- Khai báo nhiều nguồn bằng `spec.sources` để kết hợp chart với file values trong Git, khi phiên bản Argo CD hỗ trợ cách này.

Lựa chọn thứ ba là một mô hình riêng: cần khai báo nguồn Git dùng làm nguồn values và tham chiếu nó đúng cú pháp. Không thêm `path` vào một nguồn Helm repository để diễn đạt nơi chứa values trong Git. [Values Files của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

Để cấu hình dễ xét duyệt, nên chọn một nơi chính cho các override của mỗi môi trường. Nếu cùng một giá trị được đặt ở nhiều nơi, người đọc phải lần theo quy tắc ưu tiên mới biết kết quả render thực tế. Bài học này chỉ dùng một cơ chế override trong mỗi ví dụ để giữ đường đi của dữ liệu rõ ràng.

## 7. Kết nối được nguồn chưa có nghĩa là được phép triển khai

Có thể tách việc kiểm tra thành bốn lớp:

| Lớp | Câu hỏi cần trả lời | Dấu hiệu khi sai |
|---|---|---|
| Mạng và xác thực nguồn | Thành phần Argo CD lấy nguồn có truy cập được repository không? | Timeout, lỗi TLS, lỗi SSH host key, `401` hoặc `403` |
| Nội dung nguồn | Revision, chart, phiên bản và đường dẫn có tồn tại không? | Không tìm thấy chart version, Git revision hoặc thư mục |
| AppProject | Nguồn, cluster, namespace và loại tài nguyên có được cho phép không? | Application bị từ chối bởi chính sách project |
| Kubernetes | Argo CD có quyền tạo/cập nhật tài nguyên tại đích không? | Sync báo `Forbidden` hoặc admission từ chối |

`AppProject` là ranh giới chính sách của Argo CD, gồm những nguồn và đích ứng dụng được dùng. Việc credential hợp lệ không làm một nguồn tự động được project cho phép. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Nếu dùng project riêng cho đội ứng dụng, cho phép rõ URL Helm repository hoặc Git repository cần thiết. Không mở toàn bộ nguồn chỉ để vượt qua một lỗi cấu hình chưa được xác định.

Với kho nội bộ, cần cấu hình chứng chỉ CA hoặc SSH known hosts phù hợp trong Argo CD. Kiểm tra thành công từ máy cá nhân chỉ chứng minh máy đó truy cập được nguồn; repo-server có mạng, danh tính và trust store riêng. [Cấu hình repository riêng tư](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 8. Kiểm tra trước khi sync

### 8.1. Kiểm tra render cục bộ

Các lệnh sau là hướng dẫn thực hành sau khi thay URL và chuẩn bị chart thật. Chúng không phải yêu cầu chạy `helm install` vào namespace đang được Argo CD quản lý.

Đối với nguồn Helm repository:

```bash
helm template payments-repo payments-api --repo https://charts.example.com/platform --version 1.4.2 --namespace payments-dev-repo --set replicaCount=2 --set-string image.repository=registry.example.com/team/payments-api --set-string image.tag=2026.11.0
```

Đối với nguồn Git, chạy từ gốc checkout của repository sau khi checkout đúng tag trong `Application`:

```bash
git checkout refs/tags/delivery-2026.11.0
helm lint ./charts/payments-api
helm template payments-git ./charts/payments-api --namespace payments-dev-git --values ./charts/payments-api/values-dev.yaml
```

`helm template` giúp quan sát manifest được tạo, nhưng render cục bộ không thay thế kiểm tra từ phía Argo CD: phiên bản Helm, khả năng truy cập dependency và thông tin Kubernetes dùng khi render có thể khác nhau. Render thành công cũng chưa chứng minh manifest sẽ được API server chấp nhận. [Lệnh helm template](https://helm.sh/docs/helm/helm_template/).

Nếu chart Git có dependencies, quản lý `Chart.lock` và khả năng tải dependency trong quy trình phát hành. Chạy `helm dependency build` tại thư mục chart có thể tái dựng dependency theo lock file; nếu không có lock file, lệnh này có hành vi tương tự cập nhật dependency, nên không được xem là đã ghim đầy đủ. Một Git commit cố định vẫn có thể phụ thuộc vào artifact ngoài Git. [helm dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

### 8.2. Kiểm tra từ Argo CD

Sau khi lưu manifest ví dụ thành file phù hợp và cập nhật nguồn thật:

```bash
kubectl apply -f payments-repo.yaml
argocd app get payments-repo --refresh
argocd app manifests payments-repo
argocd app diff payments-repo
```

`argocd app manifests` cho phép xem manifest mà Argo CD lấy hoặc tạo từ nguồn ứng dụng. Kiểm tra các trường ảnh hưởng trực tiếp đến vận hành: image, replicas, namespace, loại Service, quyền và tài nguyên lưu trữ. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

`argocd app diff` giúp quan sát thay đổi giữa trạng thái mong muốn và cluster. Trong script CI, lưu ý lệnh diff có thể trả mã khác `0` khi phát hiện khác biệt; cần phân biệt “có thay đổi cần triển khai” với lỗi không lấy hoặc không render được nguồn. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Sau khi đã xem diff và chấp nhận thay đổi, sync thủ công trong UI hoặc dùng:

```bash
argocd app sync payments-repo
argocd app wait payments-repo --sync --health --timeout 180
```

Thực hiện tương tự với `payments-git` nếu chọn phương án Git. Tránh tạo cả hai ứng dụng vào cùng một đích khi chưa phân tích tên và phạm vi tài nguyên mà chart tạo ra.

## 9. Nâng cấp và quay về phiên bản đã biết

Đề xuất quy trình thực hành sau cho một thay đổi nguồn chart:

1. Tạo pull request sửa `Application` trong Git: chart version với nguồn Helm repository, hoặc Git revision với nguồn Git.
2. Render thử đúng cấu hình và xem thay đổi tài nguyên.
3. Sau khi merge, cập nhật `Application` qua cơ chế quản lý GitOps của hệ thống.
4. Xác nhận Argo CD đã nhận cấu hình mới, rồi sync theo chính sách môi trường.
5. Kiểm tra sức khỏe workload và các tiêu chí nghiệp vụ của ứng dụng.

Ví dụ nguồn repository nâng cấp bằng thay đổi sau:

```diff
-    targetRevision: "1.4.2"
+    targetRevision: "1.5.0"
```

Nguồn Git có thể nâng cấp bằng thay đổi khác:

```diff
-    targetRevision: refs/tags/delivery-2026.11.0
+    targetRevision: refs/tags/delivery-2026.11.1
```

Khi cần quay về trạng thái mong muốn cũ, tạo thay đổi Git đưa tham chiếu và values liên quan về bản đã biết, rồi đi qua quy trình triển khai. Đây là đề xuất tổ chức thay đổi để lịch sử Git giải thích được cluster đang hướng tới phiên bản nào.

Việc quay lại chart cũ cần được đánh giá cùng dữ liệu, migration và thay đổi API. Manifest của phiên bản cũ không tự đảo ngược dữ liệu đã bị phiên bản mới chuyển đổi. Với thay đổi storage hoặc database, tiêu chí phục hồi phải được chuẩn bị trong kế hoạch phát hành.

## 10. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân nên kiểm tra trước | Hành động cụ thể |
|---|---|---|
| Không tìm thấy chart `payments-api` | Sai `repoURL`, tên chart hoặc index chưa có chart | Kiểm tra repository thật và các phiên bản đã phát hành |
| Không tìm thấy phiên bản `1.4.2` | Dùng appVersion/image tag thay cho chart version | Đối chiếu metadata chart trong repository |
| Không tìm thấy Git revision | Tag chưa được push, branch sai tên hoặc credential không đọc được ref | Kiểm tra ref tại Git remote bằng cùng phạm vi quyền |
| Không tìm thấy chart ở nguồn Git | `path` sai hoặc revision đó chưa có thư mục chart | Mở cây mã nguồn của đúng revision và tìm `Chart.yaml` |
| Values file không tồn tại | Tính đường dẫn từ sai thư mục hoặc file nằm ở nguồn khác | Tính lại từ thư mục chart; nếu ở Git khác, khai báo mô hình nhiều nguồn |
| Render lỗi thiếu dependency | Dependency chưa được đóng gói/tải hoặc nguồn dependency không truy cập được | Kiểm tra lock file, repository dependency và quyền từ repo-server |
| Kết nối repository thành công nhưng Application bị từ chối | Chính sách AppProject chưa cho phép source hoặc destination | Đọc điều kiện lỗi của Application và sửa policy theo phạm vi cần thiết |
| Manifest render được nhưng sync thất bại | Kubernetes RBAC, admission, quota hoặc API không tương thích | Đọc lỗi sync trên từng tài nguyên, không sửa `repoURL` theo phỏng đoán |
| Merge vào `main` nhưng ứng dụng không đổi | Application đang ghim tag/SHA hoặc chưa nhận cấu hình mới | Kiểm tra `spec.source.targetRevision` hiện tại và revision đã giải quyết |

Khi chẩn đoán, xác định ranh giới lỗi trước: **lấy nguồn → xác định chart → render → so sánh → sync → sức khỏe workload**. Một lỗi workload như image không kéo được thường nằm sau giai đoạn render; đổi loại repository sẽ không giải quyết đúng nguyên nhân.

## 11. Bài thực hành kiểm chứng hiểu biết

Dùng một chart thử nghiệm và namespace riêng, thực hiện hai lượt với cùng cấu hình nghiệp vụ:

1. Lượt repository: phát hành chart có phiên bản cụ thể và khai báo bằng `repoURL`, `chart`, `targetRevision`.
2. Lượt Git: đưa chart vào Git, tạo tag, rồi khai báo bằng `repoURL`, `path`, `targetRevision`.
3. Trước mỗi lần sync, lưu lại manifest do Argo CD render và giải thích image, replicas, namespace đã được quyết định từ đâu.
4. Thử khai báo một chart version không tồn tại và một Git tag không tồn tại. So sánh giai đoạn thất bại với trường hợp render được nhưng workload không chạy.
5. Đổi cấu hình sang phiên bản tiếp theo qua pull request; sau đó đưa cấu hình trở lại tham chiếu cũ và kiểm tra kết quả.

Kết quả cần giải thích được bằng cấu hình nguồn: vì sao nguồn Helm repository không dùng `path`, vì sao nguồn Git không dùng `chart`, và vì sao một Git commit mới chưa tác động tới ứng dụng đang ghim tag cũ. Nếu bạn truy được từng giá trị từ `Application` tới manifest rồi tới cluster, bạn đã nắm được nền tảng khai báo Helm theo GitOps với Argo CD.