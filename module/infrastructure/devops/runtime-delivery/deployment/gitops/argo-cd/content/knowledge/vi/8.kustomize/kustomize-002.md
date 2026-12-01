# Khai báo nguồn Kustomize trong Application

## Mục tiêu bài học

Sau bài này, bạn có thể khai báo một Application đọc cấu hình Kustomize từ Git, chọn đúng thư mục overlay, hiểu cơ chế nhận diện công cụ và kiểm tra manifest trước khi đồng bộ. Bạn cũng sẽ biết vai trò của `source.kustomize` và những lỗi thường gặp khi source, đường dẫn hoặc namespace không khớp.

Bài thuộc chương **Kustomize** của module `DEVOPS_ARGO_CD`. Ví dụ dùng một ConfigMap để tập trung vào cách Application chọn đầu vào và sinh desired state, chưa cần image hoặc workload đang chạy.

## 1. Application chọn điểm bắt đầu build Kustomize

Với nguồn Git, ba field chính phối hợp:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: apps/catalog/overlays/lab
```

Đọc theo thứ tự:

```text
Repository nào?
  → phiên bản Git nào?
    → thư mục Kustomize nào trong phiên bản đó?
      → build thành những manifest nào?
```

Argo CD lấy source tại revision đã resolve, dùng Kustomize build cấu hình rồi so sánh manifest với cluster. Source path là thư mục đầu vào; nó không trực tiếp mang ý nghĩa “namespace đích” hoặc “tên workload”. [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Domain example trong bài là minh họa. Khi thực hành, thay bằng repository thật chứa các file tương ứng và có quyền đọc phù hợp.

## 2. path trỏ tới thư mục có Kustomization

Một cấu trúc thường gặp:

```text
apps/catalog/
├── base/
│   ├── kustomization.yaml
│   └── configmap.yaml
└── overlays/
    ├── lab/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
```

Nếu muốn cấu hình lab, Application trỏ tới:

```yaml
path: apps/catalog/overlays/lab
```

Không trỏ tới file `apps/catalog/overlays/lab/kustomization.yaml`. Không mặc định trỏ tới `apps/catalog` rồi hy vọng Argo CD tự chọn overlay theo destination namespace.

Một overlay tham chiếu base thông qua Kustomization. Argo CD chỉ chọn điểm build; Kustomize tiếp tục đọc các resources/patches được cấu hình từ điểm đó. Khái niệm base và overlay giúp tái sử dụng cấu hình Kubernetes rồi áp dụng khác biệt môi trường. [Kubernetes và Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

Nếu trỏ thẳng vào base, bạn có thể render thiếu patch, suffix hoặc namespace của môi trường. Build thành công chưa chứng minh source path đã đúng ý định.

## 3. Argo CD nhận diện Kustomize như thế nào?

Khi không ép một công cụ cụ thể, Argo CD nhận diện source theo các file ở điểm được chọn. Kustomize được nhận diện qua `kustomization.yaml`, `kustomization.yml` hoặc `Kustomization`; thư mục có Chart.yaml có thể được nhận diện là Helm theo thứ tự được tài liệu mô tả. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

Có thể để Application tối thiểu dựa vào nhận diện tự động, hoặc khai báo rõ cấu hình Kustomize:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: apps/catalog/overlays/lab
  kustomize: {}
```

Khối rỗng diễn đạt công cụ mong muốn; nó không tự tạo một Kustomization còn thiếu hoặc sửa nội dung sai.

Không cấu hình đồng thời `directory`, `helm` và `kustomize` cho cùng một source để mong chúng chạy nối tiếp. Với tích hợp nhiều công cụ hoặc plugin, phải có thiết kế hỗ trợ cụ thể, không ghép các block tùy ý.

Cũng cần biết cài đặt Argo CD có thể vô hiệu hóa một số công cụ tích hợp. Nếu source đúng nhưng công cụ không được phép dùng, phải kiểm tra cấu hình nền tảng cùng người quản lý hệ thống.

## 4. Một Application đầy đủ vẫn cần project và destination

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-kustomize-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog/overlays/lab
    kustomize: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Các giả định của ví dụ:

- Argo CD đang hoạt động và quản lý cluster đích tương ứng.
- Repository thật đã có cấu trúc cần thiết, credential được chuẩn bị nếu nguồn riêng tư.
- AppProject `platform-lab` cho phép source, destination và loại tài nguyên cần dùng.
- Namespace `catalog-lab` đã được tạo bằng quy trình lab.
- Không có Application khác quản lý cùng định danh tài nguyên.

`metadata.namespace: argocd` là nơi chứa đối tượng Application, khác namespace đích của ConfigMap. `destination.server` ở ví dụ là cluster cục bộ tương ứng với cài đặt; không sao chép địa chỉ này nếu mục tiêu thực tế là cluster khác. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ chưa bật automated sync. Bạn có thể quan sát desired và diff trước khi yêu cầu đồng bộ theo quy trình thực hành.

## 5. Chuẩn bị base tối thiểu trong Git

Trong repository thực hành, tạo file `apps/catalog/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  environment: base
  logLevel: info
```

File `apps/catalog/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

ConfigMap là tài nguyên Kubernetes. Kustomization là cấu hình build mà Kustomize đọc để tạo manifest; trong luồng này, bạn không apply nó như một workload cần có controller riêng trên cluster.

Base chưa hardcode namespace. Overlay sẽ bổ sung khác biệt môi trường. Cách tổ chức này giúp bạn nhìn rõ kết quả nào đến từ tài nguyên gốc và kết quả nào đến từ phép biến đổi.

Không có Secret thật trong bài lab. Với ứng dụng thực tế, lựa chọn cơ chế quản lý bí mật phù hợp thay vì đưa credential rõ vào ConfigMap.

## 6. Chuẩn bị overlay lab làm điểm build

File `apps/catalog/overlays/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: catalog-lab
nameSuffix: -lab
patches:
  - target:
      kind: ConfigMap
      name: catalog-settings
    patch: |-
      - op: replace
        path: /data/environment
        value: lab
```

Overlay này làm ba việc có thể quan sát:

1. Lấy tài nguyên từ base.
2. Đặt namespace và hậu tố tên cho đầu ra.
3. Thay data.environment thành `lab` bằng patch nhắm vào ConfigMap tương ứng.

Đường dẫn `../../base` được tính từ vị trí Kustomization của overlay, không phải từ root laptop hay từ namespace của Application. Giữ cấu trúc trong repository và kiểm tra mọi đường dẫn được commit tại revision Application dùng.

Trong ví dụ đơn giản, đầu ra mong muốn là ConfigMap `catalog-settings-lab` ở namespace `catalog-lab`, với environment `lab` và logLevel `info`.

Một lỗi đường dẫn hoặc target patch sai có thể khiến build thất bại. Đừng bật bỏ qua lỗi hoặc chuyển sang Directory chỉ để làm mất thông báo mà không hiểu cấu hình đang định build gì.

## 7. Build local đúng overlay trước khi khai báo vào Argo CD

Từ root repository:

```bash
kubectl kustomize apps/catalog/overlays/lab
```

Nếu dùng Kustomize CLI độc lập phù hợp với môi trường:

```bash
kustomize build apps/catalog/overlays/lab
```

Đây là hai cách sinh manifest, không phải yêu cầu chạy cả hai trong mọi tình huống. Công cụ tích hợp trong kubectl có thể khác phiên bản với CLI độc lập hoặc repo-server, nên ghi nhận công cụ khi cần tái hiện.

Phần tài nguyên dự kiến:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings-lab
  namespace: catalog-lab
data:
  environment: lab
  logLevel: info
```

Thứ tự key/định dạng có thể khác mà ý nghĩa vẫn tương đương. Kiểm tra kind, name, namespace và dữ liệu; không chỉ kiểm tra lệnh trả về thành công.

Bước này chưa tạo ConfigMap trên cluster. Nó giúp xác nhận overlay và nội dung checkout local tạo desired nào trước khi đối chiếu với Argo CD.

## 8. targetRevision phải chứa đúng thư mục và các file phụ thuộc

Với Git source:

```yaml
targetRevision: main
```

Application theo reference của repository, không theo working tree chưa commit trên máy bạn. Nếu vừa thêm overlay local mà chưa đưa vào revision remote được dùng, Argo CD chưa thể đọc các file đó.

Các lựa chọn thường gặp là branch, tag hoặc commit. Nếu theo branch, nguồn có thể tiến tới commit mới; nếu cần giữ đầu vào cụ thể, chọn commit thật đã kiểm tra theo quy trình của đội. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Khi build local đúng nhưng Argo CD không thấy path, hãy xác minh:

- Đúng repository URL không?
- Đúng branch/tag/commit không?
- Path có tồn tại tại revision đó, kể cả chữ hoa/thường không?
- Base, patch và file dữ liệu có nằm trong source đã commit không?
- Có đầu vào chỉ tồn tại trên máy cá nhân hoặc ngoài phạm vi được phép đọc không?

Không điền SHA ngẫu nhiên làm cấu hình thực hành. Revision phải resolve được trong nguồn thật và chứa cấu hình mong muốn.

## 9. source.kustomize bổ sung đầu vào ở cấp Application

Một số cấu hình có thể khai báo trong `source.kustomize`, chẳng hạn:

| Nhóm | Tác động cần hiểu |
| --- | --- |
| namePrefix/nameSuffix | Thay cách tạo tên tài nguyên |
| images/replicas | Ghi đè những đầu vào workload được hỗ trợ |
| commonAnnotations/commonLabels | Bổ sung metadata; label có thể liên quan selector theo tùy chọn |
| patches/components | Bổ sung phép biến đổi hoặc phần cấu hình dùng chung |
| namespace | Yêu cầu Kustomize xử lý namespace |
| version | Chọn Kustomize đã được cấu hình sẵn trong hệ thống |

Danh sách và hành vi cụ thể cần đối chiếu phiên bản Argo CD. Không coi block này là một bản sao chấp nhận mọi field của kustomization.yaml hoặc mọi flag CLI. [Kustomize options](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Ví dụ, thay block rỗng bằng:

```yaml
kustomize:
  commonAnnotations:
    example.com/team: platform
```

Đầu ra có thể thêm annotation bên cạnh biến đổi đã có trong overlay. Nếu thêm namePrefix hoặc nameSuffix, phải review định danh mới và tương tác với giá trị đã khai báo trong Kustomization.

Quyết định đặt cấu hình ở overlay hay Application cần nhất quán. Nếu một giá trị được quản lý ở nhiều nơi, người review phải biết nơi nào quyết định kết quả. Đọc manifest cuối cùng khi điều tra, không chỉ một file nguồn.

## 10. Namespace trong Kustomize và destination cần khớp ý định

Có ba vị trí thường nhìn thấy:

```text
Application metadata.namespace
Overlay hoặc source.kustomize.namespace
Application destination.namespace
```

Namespace chứa Application là lớp quản lý. Namespace trong Kustomize tham gia build đầu ra. Destination namespace chỉ bổ sung cho tài nguyên có namespace khi manifest còn thiếu trường đó.

Argo CD hướng dẫn dùng `source.kustomize.namespace` khi muốn Kustomize xử lý namespace; nếu đặt cả nó và destination namespace, giá trị do Kustomize tạo ra được ưu tiên trong manifest. [Setting manifests namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#setting-the-manifests-namespace).

Trong bài, overlay và destination cùng là `catalog-lab` nên ý định rõ. Nếu overlay tạo namespace khác destination, đừng hy vọng destination tự sửa mọi trường đã có. Kiểm tra manifest, reference liên quan và phạm vi quyền thực tế.

Namespace đích cũng cần tồn tại hoặc được tạo bằng quy trình phù hợp, chẳng hạn sync option CreateNamespace trong những trường hợp được hỗ trợ. Kustomize build ra chuỗi namespace không tự tạo đối tượng Namespace trên cluster.

## 11. Đưa Application vào hệ thống và đọc đầu ra Argo CD

Sau khi các file đã có trong Git revision được chọn, đưa Application minh họa vào nguồn quản lý Argo CD theo quy trình của lab. Hoàn tất credential/project trước khi kết luận một lỗi là do Kustomize.

Các lệnh quan sát:

```bash
argocd app get catalog-kustomize-lab --refresh
argocd app manifests catalog-kustomize-lab
argocd app diff catalog-kustomize-lab
```

Kiểm tra:

- Công cụ/source có đúng Kustomize và overlay lab không?
- Revision thực tế có chứa thay đổi vừa chuẩn bị không?
- Manifest có ConfigMap `catalog-settings-lab` ở `catalog-lab` không?
- environment có là `lab`, logLevel có là `info` không?
- Có thêm/bớt tài nguyên nào ngoài dự định không?

Lệnh manifests cho phép xem đầu ra của Application; diff đối chiếu target với live theo cơ chế Argo CD. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/), [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Ở lần đầu, ConfigMap chưa có có thể được trình bày như tài nguyên cần tạo. Diff không phải lệnh sync; còn việc đưa desired vào cluster tuân theo thao tác/policy và quyền đã cấu hình.

## 12. Đồng bộ và xác nhận đúng đích

Khi manifest và diff đã được chấp thuận trong bài lab, thực hiện sync theo quy trình đang dùng. Đọc operation và tài nguyên thực tế tại cluster đích.

Ví dụ, thay `lab-cluster` bằng kubeconfig context thật:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-settings-lab -o yaml
```

ConfigMap có data đúng xác nhận tài nguyên của bài được đưa tới đích. Bài không có workload sử dụng ConfigMap nên chưa chứng minh một ứng dụng nghiệp vụ đã chạy hoặc nhận cấu hình.

Sau đó có thể thay environment trong patch lab, review thay đổi ở Git và quan sát desired mới trước sync. Nếu manual sync chưa chạy, desired có thể khác live trong khi ConfigMap cũ vẫn còn trên cluster.

Đừng dùng thêm `kubectl apply -k` lên cùng tài nguyên để xử lý song song một Application đang quản lý. Thao tác trực tiếp có thể tạo drift và làm việc truy vết khó hơn. Sửa nguồn sở hữu rồi quan sát luồng đối soát phù hợp.

## 13. Môi trường build của repo-server khác laptop

Để đối chiếu kết quả, cần biết phiên bản Kustomize và các build options thực tế. `source.kustomize.version` chọn một phiên bản đã được quản trị viên đăng ký; nó không tự tải và cài bất kỳ binary nào bạn ghi tên.

Một số build options được quản lý ở argocd-cm thay vì khai báo trực tiếp theo mọi flag trong Application. Thay đổi cấu hình chung có thể ảnh hưởng nhiều Application, nên không dùng như cách sửa vội một overlay chưa rõ lỗi.

Với remote base riêng tư, còn có giới hạn xác thực: tài liệu Argo CD nêu remote base kế thừa credential của repo ứng dụng và phải phù hợp cùng credential, không tự lấy mọi credential của các repo khác đã đăng ký. [Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

Một Git commit chính cố định cũng không tự giữ bất biến remote base theo nhánh di động hoặc dữ liệu bên ngoài. Khi cần tái tạo, xác định đầy đủ source và revision của các đầu vào liên quan.

## 14. Cấu trúc source nên diễn đạt phạm vi quản lý

Một Application thường chọn một overlay cho một đích rõ ràng. Các overlay lab/prod có thể dùng chung base nhưng có Application, policy và quyền riêng theo thiết kế.

Ví dụ mapping:

| Application | path | Destination |
| --- | --- | --- |
| catalog-lab | apps/catalog/overlays/lab | Namespace/cluster lab |
| catalog-prod | apps/catalog/overlays/prod | Namespace/cluster production |

Đổi path không chỉ thay nhãn môi trường. Nó có thể thay toàn bộ tập tài nguyên desired. Nếu đổi từ overlay sang base hoặc sang ứng dụng khác, phải xem cả tài nguyên bị loại và chính sách prune.

Cũng kiểm tra chart/base dùng chung có tài nguyên cấp cluster hoặc tên cố định không. Hai namespace khác nhau chưa chứng minh toàn bộ tập tài nguyên được cô lập.

Với ApplicationSet hoặc Application được quản lý từ Git, sửa tại template/dữ liệu hoặc nguồn sở hữu tương ứng. Đổi trực tiếp Application con có thể bị controller cha ghi lại.

## 15. Chẩn đoán lỗi theo lớp đang thất bại

| Dấu hiệu | Kiểm tra ưu tiên |
| --- | --- |
| Path không tồn tại | repoURL, revision và đường dẫn từ Git root |
| Không thấy Kustomization | Tên file, thư mục source và tool detection |
| Đang dùng Directory/Helm | Tool block bị ép, file đặc trưng và cấu hình nền tảng |
| Base hoặc patch không đọc được | Đường dẫn tương đối, nội dung commit và giới hạn đọc |
| Patch không nhắm được resource | Kind/name/điều kiện target và resource thực tế |
| Local đúng nhưng Argo CD khác | Revision, override Application, version và build options |
| Không truy cập remote base | Mạng, URL và credential phù hợp cơ chế kế thừa |
| Render đúng nhưng sync bị từ chối | Project, quyền Kubernetes, namespace và schema/API |

Build thành công, trạng thái Synced và trạng thái Healthy trả lời những câu hỏi khác nhau. Một nguồn đúng không tự bảo đảm workload có chức năng đúng; ngược lại một workload cũ vẫn chạy không chứng minh source mới đã build được.

Refresh giúp cập nhật quan sát, hard refresh liên quan cache manifest. Chúng không tạo file chưa commit, sửa một target patch sai hoặc cấp quyền còn thiếu.

## 16. Tự kiểm tra

Một repository có base và overlay prod. Application trỏ vào base, destination namespace là prod. Người vận hành thêm một patch vào overlay trên laptop nhưng chưa đưa thay đổi lên Git, rồi thấy Argo CD không đổi manifest.

Hãy giải thích:

1. Vì sao destination namespace không làm Argo CD tự chọn overlay prod?
2. path phải trỏ tới đâu để build overlay?
3. Vì sao file chỉ có trên laptop chưa ảnh hưởng desired của Argo CD?
4. Cần so những đầu vào nào khi local build khác repo-server?
5. Trước khi đổi source path, phải xem những tài nguyên thêm/bớt nào?

Hoàn thành bài khi bạn khai báo được **repository, revision và thư mục Kustomization đúng**, sau đó chứng minh bằng manifest rằng Application đang build chính xác cấu hình môi trường cần triển khai.