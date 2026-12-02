# Quản lý cấu hình cài đặt bằng Git theo phiên bản đã ghim

## Mục tiêu bài học

Sau bài này, bạn có thể tổ chức cấu hình cài Argo CD trong Git, ghim phiên bản nguồn cài đặt, tách tùy chỉnh khỏi upstream, kiểm tra manifest trước khi áp dụng và thiết kế quy trình nâng cấp có thể review, truy vết và khôi phục.

Bài thuộc chương **Cài đặt** của module `DEVOPS_ARGO_CD`. GitOps cần quản lý cả workload và chính cấu hình của lớp phân phối khi phù hợp. Trọng tâm ở đây là làm rõ bản cài Argo CD đang dùng nguồn nào, phiên bản nào và những tùy chỉnh nào đã được chấp thuận.

## 1. Vì sao cần ghim phiên bản thay vì chỉ lưu lệnh?

Một lệnh cài từ nhánh di động như `stable` có thể đọc nội dung khác ở lần chạy sau. Nếu Git chỉ chứa lệnh đó, bạn vẫn chưa mô tả đầy đủ bản cài đã được kiểm tra.

So sánh:

```text
Nguồn di động:
  .../argo-cd/stable/manifests/install.yaml

Nguồn chọn một release:
  .../argo-cd/v3.6.3/manifests/install.yaml

Nguồn xác định chặt hơn:
  .../argo-cd/<commit SHA đã xác minh>/manifests/install.yaml
```

`v3.6.3` trong bài là một release có thật dùng để minh họa cách ghim; không phải một tuyên bố rằng phiên bản này luôn là lựa chọn mới nhất hoặc phù hợp mọi cluster. Khi thực hành, chọn release đã được duyệt và kiểm tra tương thích. [Release minh họa v3.6.3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3).

Ghim phiên bản giúp trả lời:

- Cấu hình nào đã được review và áp dụng?
- Có thể render lại đúng đầu vào đó không?
- Thay đổi nâng cấp gồm những tài nguyên và tham số nào?
- Bản cài hiện tại có lệch khỏi cấu hình đã duyệt không?

Ghim không đồng nghĩa ngừng cập nhật. Nó biến cập nhật thành một thay đổi rõ ràng thay vì để nguồn ngoài đổi ngầm giữa các lần cài.

## 2. Có nhiều lớp phiên bản cần phân biệt

| Lớp | Ví dụ | Điều cần kiểm soát |
| --- | --- | --- |
| Repository cấu hình của đội | Commit chứa overlay và policy | Phiên bản tùy chỉnh đã duyệt |
| Nguồn manifest Argo CD | Release tag hoặc commit upstream | Bộ tài nguyên cài đặt |
| Helm chart nếu dùng | Chart version cụ thể | Template, defaults và schema values |
| Image thành phần | Tag/digest của server, controller, Redis hoặc sidecar | Binary thực sự chạy |
| Công cụ render/apply | kubectl, Kustomize hoặc Helm | Hành vi tạo và áp dụng manifest |
| Kubernetes | Phiên bản API của cluster quản lý | Tương thích với bộ cài |

Nếu dùng Helm, `version` của chart và `appVersion` trong metadata là các khái niệm khác nhau. Chart version xác định gói chart; image override còn có thể làm binary thực chạy khác với giá trị appVersion mô tả. [Định dạng chart của Helm](https://helm.sh/docs/topics/charts/).

Với Application đọc Git, `targetRevision` là revision của nguồn cấu hình, không tự là image tag. Theo dõi nhánh và pin commit là hai chiến lược khác nhau. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Một mô hình ghi nhận hữu ích:

```text
Commit cấu hình C
  → upstream release R
  → overlay môi trường E
  → manifest được render M
  → image và tài nguyên thực tế trong cluster
```

Để tái tạo chặt chẽ, các dependency ngoài và công cụ cũng cần được quản lý. Chỉ ghim một URL nhưng plugin vẫn tải “bản mới nhất” của dependency thì kết quả chưa hoàn toàn xác định.

## 3. Chọn một cách quản lý bản cài

Argo CD hỗ trợ cài bằng manifests, kết hợp Kustomize và dùng chart Helm được cộng đồng duy trì. [Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

| Cách tổ chức | Điểm mạnh | Điều phải duy trì |
| --- | --- | --- |
| Remote manifest tại release/commit cố định + Kustomize | Giữ rõ upstream và tùy chỉnh, thuận tiện review patch | Quyền truy cập nguồn và phiên bản tham chiếu |
| Vendor manifest đã xác minh vào Git | Có bản nguồn lưu trong repository của đội | Quy trình cập nhật, kiểm tra nguồn và thay đổi upstream |
| Chart Helm version cố định + values trong Git | Tách gói cài và giá trị môi trường | Chart version, dependency, values và image override |

Chọn một bên sở hữu cùng tài nguyên. Nếu vừa `helm upgrade`, vừa `kubectl apply` bộ manifest khác, vừa để một Application sync các đối tượng đó thì quyền sở hữu và kết quả đối soát có thể xung đột.

Không cần đổi phương thức cài chỉ để có pinning. Điều quan trọng là nguồn, phiên bản và tùy chỉnh được ghi rõ và đi qua cùng quy trình review.

## 4. Ví dụ repository dùng Kustomize

Giả sử repository quản lý có cấu trúc:

```text
platform-bootstrap/
├── argocd/
│   ├── base/
│   │   └── kustomization.yaml
│   └── overlays/
│       └── lab/
│           ├── kustomization.yaml
│           └── argocd-cm.patch.yaml
└── bootstrap/
    └── argocd-self.yaml
```

Đây là cấu trúc minh họa trong repository cấu hình của người học. Tài nguyên bootstrap được tách khỏi đường dẫn cài đặt để làm rõ bước tạo Application ban đầu.

### 4.1. Base ghim bộ manifest upstream

File `argocd/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/manifests/install.yaml
```

Nguồn trong ví dụ là bộ cài tiêu chuẩn non-HA tại một release cụ thể. Nếu cần HA, chọn đúng bundle và topology phù hợp, rồi review thay đổi đó như một quyết định riêng.

Kustomize hỗ trợ kết hợp resources với patches để tạo cấu hình cuối cùng. [Quản lý tài nguyên bằng Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

Git tag thường được dùng làm mốc release nhưng về mặt quản trị Git vẫn có thể bị di chuyển nếu phía nguồn cho phép. Khi cần danh tính nguồn chặt hơn, dùng commit SHA đã xác minh hoặc vendor nội dung đã kiểm tra kèm thông tin nguồn. Cũng cần bảo đảm artifact/image thực tế tuân theo chính sách bất biến phù hợp.

### 4.2. Overlay giữ tùy chỉnh của môi trường

File `argocd/overlays/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - ../../base
patches:
  - path: argocd-cm.patch.yaml
```

File `argocd/overlays/lab/argocd-cm.patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.lab.example.test
```

Giá trị URL là ví dụ, cần thay bằng endpoint thực sự được cấu hình nếu sử dụng. Mục đích của patch là minh họa việc giữ cấu hình riêng của môi trường ngoài bộ upstream. Các thiết lập thực tế như SSO, RBAC, tài nguyên và ingress phải được chọn theo nhu cầu.

Không chỉnh thủ công nội dung remote upstream rồi quên ghi sự khác biệt. Khi nâng cấp, bạn cần biết phần nào do dự án cung cấp và phần nào là quyết định của đội.

Nếu đổi namespace cài đặt khỏi `argocd`, phải kiểm tra cả các tham chiếu ServiceAccount trong RBAC và những trường liên quan; chỉ đổi cờ `-n` của một lệnh không bảo đảm mọi tham chiếu đã đúng. [Cài ở namespace tùy chỉnh](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

## 5. Render và review trước khi ghi vào cluster

Từ gốc repository cấu hình, kiểm tra thay đổi Git và render:

```bash
git status --short
git diff
kubectl kustomize argocd/overlays/lab
```

Kết quả render là thứ cần được đánh giá, không chỉ vài dòng overlay. Review nên tập trung vào:

- Loại tài nguyên, tên, namespace và các CRD.
- Image và tham số của từng thành phần.
- RBAC, ServiceAccount và phạm vi quyền.
- Số replica, cấu hình Redis, topology nếu có thay đổi.
- ConfigMap, ingress, TLS và các tham chiếu Secret.
- Những tài nguyên xuất hiện, biến mất hoặc đổi danh tính.

Có thể xem khác biệt với cluster lab bằng:

```bash
kubectl --context kind-argocd-lab -n argocd diff --server-side -k argocd/overlays/lab
```

Lệnh diff cần quyền truy cập phù hợp và API cluster hoạt động. Trong automation, phải xử lý đúng exit code biểu thị có khác biệt với exit code lỗi thực thi; không đánh đồng mọi mã khác 0 với cùng một tình trạng.

Render thành công chưa chứng minh API sẽ chấp nhận mọi tài nguyên hoặc Pod sẽ sẵn sàng. Nó xác minh một chặng của luồng cài đặt. Cần kiểm tra thêm quyền, admission policy và hành vi sau apply.

## 6. Áp dụng cấu hình đã được duyệt

Giả định namespace và cluster lab đã được chuẩn bị, một luồng cài manifest hiện hành có thể dùng server-side apply:

```bash
kubectl --context kind-argocd-lab -n argocd apply --server-side --force-conflicts -k argocd/overlays/lab
```

Tài liệu Argo CD hiện hành yêu cầu server-side apply cho bộ manifest vì một số CRD vượt giới hạn liên quan tới client-side apply, và đưa ví dụ kèm `--force-conflicts`. Cờ force ảnh hưởng quyền sở hữu field khi có xung đột, nên cần hiểu công cụ nào đang quản lý các tài nguyên trước khi dùng với bản cài có sẵn. [Hướng dẫn nâng cấp và apply](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/).

Không dùng kết quả apply thành công làm tiêu chí duy nhất. Kiểm tra workload theo tên thực tế của bản cài:

```bash
kubectl --context kind-argocd-lab -n argocd get pods
kubectl --context kind-argocd-lab -n argocd get deployments,statefulsets
kubectl --context kind-argocd-lab -n argocd rollout status deployment/argocd-server --timeout=180s
kubectl --context kind-argocd-lab -n argocd get events --sort-by=.lastTimestamp
```

Tiếp tục xác nhận API/UI truy cập được, đăng nhập đúng, repo-server tạo manifest được và một Application thử nghiệm có thể đi qua luồng quan sát/sync phù hợp. Đây là bằng chứng bản cài hoạt động, ngoài việc cấu hình đã tồn tại trong Git.

Một lần `kubectl apply` thủ công từ Git vẫn có thể được kiểm soát phiên bản. Muốn có vòng đối soát tự động liên tục cho bản cài, cần thêm một thành phần quản lý như Application tự quản hoặc một hệ thống quản lý khác.

## 7. Hai lớp pinning khi Argo CD quản lý chính nó

Argo CD có thể dùng một Application để quản lý các tài nguyên cài đặt của chính instance. Tài liệu mô tả mô hình này và yêu cầu `ServerSideApply=true` trong cấu hình sync tương ứng. [Manage Argo CD Using Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Ví dụ Application trỏ tới repository cấu hình:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: argocd-installation
  namespace: argocd
spec:
  project: platform-admin
  source:
    repoURL: https://git.example.com/platform/platform-bootstrap.git
    targetRevision: main
    path: argocd/overlays/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

Ví dụ giả định project `platform-admin` đã được chuẩn bị với quyền và giới hạn thích hợp cho việc quản lý bản cài. URL là địa chỉ mẫu. Application này chưa bật automated sync hoặc prune, giúp người học kiểm tra luồng trước khi chọn mức tự động hóa.

Có hai lớp cần đọc riêng:

```text
Application.targetRevision = main của repository cấu hình
base.resources            = release upstream đã ghim
```

Nhánh `main` có thể thay đổi khi PR được merge, nhưng binary upstream không tự đổi nếu PR không thay pin hoặc image. Nếu quy trình yêu cầu khóa cả phiên bản cấu hình môi trường, pin Application vào commit SHA và cập nhật revision đó khi quảng bá bản mới.

Không nhầm hai yêu cầu: ghim phiên bản phần mềm upstream và ghim revision của repository chứa tùy chỉnh. Cả hai có thể cùng được dùng, tùy mô hình release đã chọn.

### Bootstrap vẫn cần một điểm bắt đầu

Argo CD chưa tồn tại thì chưa thể tự sync lần cài đầu. Cần một đường bootstrap, chẳng hạn áp dụng cấu hình đã duyệt bằng `kubectl`, sau đó tạo Application quản lý bản cài và chuyển quyền sở hữu có kiểm soát.

Nếu thay đổi cấu hình làm chính Argo CD không hoạt động, cần có đường truy cập Kubernetes và quy trình khôi phục không phụ thuộc hoàn toàn vào UI đang lỗi. Tự quản không loại bỏ trách nhiệm bootstrap, backup và khôi phục.

Đối với Application quản lý chính lớp CD, phải thiết kế kỹ việc bật prune và vòng đời xóa. Xóa một tài nguyên quản lý có thể tác động tới chính công cụ đang thực hiện đối soát.

## 8. Khi dùng Helm: ghim chart và lưu values

Với luồng Helm, nguyên tắc tương tự là giữ chart version cụ thể và values trong Git. Một bản ghi lựa chọn có thể gồm:

```text
Chart: argo/argo-cd
Chart version: phiên bản cụ thể đã duyệt
Values: argocd/values/lab.yaml tại commit cấu hình
Image override: ghi rõ nếu có
Helm/tool version: phiên bản đã dùng để kiểm tra
```

Đây là mẫu thông tin, không phải lệnh có thể chạy nguyên văn. Khi thực hành cần thay các giá trị lựa chọn bằng phiên bản thật và kiểm tra chart metadata/schema của phiên bản đó.

Ví dụ nâng chart từ phiên bản A sang B có thể đồng thời thay template, defaults, CRD và cách diễn giải values. Chỉ giữ nguyên một file values không có nghĩa manifest cuối cùng giữ nguyên.

Nếu Application dùng chart từ Helm repository thì `targetRevision` chọn phiên bản chart; nếu Application đọc chart nằm trong Git thì nó chọn Git revision. Phải xác định đúng loại source trước khi đọc giá trị version. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Không nên chỉ sửa image tag để mô phỏng nâng toàn bộ Argo CD rồi bỏ qua thay đổi manifest của release. Tài liệu nâng cấp khuyến nghị áp dụng đầy đủ bộ manifest sau khi đọc các ghi chú tương ứng. [Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/).

## 9. Quy trình nâng cấp đi qua Git

```mermaid
flowchart LR
    V[Chọn release hoặc chart mới] --> N[Đọc release notes và hướng dẫn nâng cấp]
    N --> PR[PR đổi pin và tùy chỉnh cần thiết]
    PR --> R[Render và review diff]
    R --> LAB[Kiểm tra trên lab hoặc staging]
    LAB --> MERGE[Merge theo chính sách]
    MERGE --> APPLY[Sync hoặc apply tới môi trường]
    APPLY --> OBS[Kiểm tra chức năng và quan sát]
```

Một PR nâng cấp nên cho người review biết:

- Pin nào thay đổi và lý do chọn bản đó.
- Có đi qua những mốc minor/major nào cần đọc hướng dẫn không.
- Những thay đổi CRD, RBAC, image và cấu hình đáng chú ý.
- Patch hoặc values nào phải sửa do upstream thay đổi.
- Đã kiểm tra chức năng gì và giới hạn nào còn lại.
- Cách khôi phục đã được đánh giá theo thay đổi cụ thể.

Với quy trình nhiều môi trường, có thể quảng bá cùng một thay đổi pin sau khi lab/staging đã đạt yêu cầu. Không cần sao chép một bộ manifest khác không rõ nguồn để cài production.

Tài liệu Argo CD yêu cầu đọc các thay đổi phá vỡ tương thích khi nâng qua các phiên bản liên quan. Đổi một dòng version là thao tác kỹ thuật ngắn, nhưng phạm vi thay đổi thực tế phụ thuộc nội dung release. [Hướng dẫn nâng cấp](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/).

## 10. Hoàn tác commit không bảo đảm downgrade an toàn

Git giúp tìm lại cấu hình cũ và tạo một thay đổi hoàn tác có lịch sử rõ ràng. Tuy nhiên, quay về pin cũ còn phải xét tương thích CRD, cấu hình đã được chuyển đổi, hành vi dữ liệu và đường hạ phiên bản được hỗ trợ.

| Việc có thể lấy từ Git | Việc vẫn phải đánh giá |
| --- | --- |
| Commit cấu hình cũ | Binary cũ có đọc được trạng thái hiện tại không? |
| Overlay/values cũ | Có field hoặc default đã thay đổi ý nghĩa không? |
| Pin manifest cũ | CRD/API và dữ liệu đã chuyển đổi có tương thích không? |
| Lịch sử người duyệt | Có đủ quyền và đường truy cập để thực hiện khôi phục không? |

Khi sự cố làm Argo CD ngừng phục vụ, chỉ merge một revert chưa chắc đủ để hệ thống tự áp dụng được; thành phần đối soát phải còn hoạt động. Cần có kế hoạch thực hiện qua đường bootstrap/khôi phục thích hợp.

Backup cấu hình quản lý và dữ liệu cần thiết là phần bổ sung cho Git pinning. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

## 11. Quản lý drift của chính bản cài

Nếu một người scale hoặc sửa ConfigMap trực tiếp, cluster có thể lệch khỏi overlay trong Git. Khi bản cài do Application quản lý, diff và chính sách sync có thể phát hiện hoặc đưa thay đổi về trạng thái đã khai báo.

Khi phải can thiệp khẩn cấp, cần ghi rõ field đã sửa và chuyển quyết định hợp lệ về nguồn quản lý trước khi khôi phục tự động hóa theo quy trình. Một thay đổi chỉ tồn tại trong live object có thể mất sau lần sync hoặc dựng lại cluster.

Không xuất toàn bộ live YAML rồi commit nguyên trạng làm cấu hình chuẩn. Cần tách các field do Kubernetes quản lý và thông tin nhạy cảm, đồng thời xác định chính xác phần mà nguồn Git sẽ sở hữu.

Secret không trở nên an toàn chỉ vì dùng trường `data` đã base64. Với credential, khóa riêng hoặc token, dùng cơ chế quản lý bí mật phù hợp và chỉ lưu tham chiếu hoặc dữ liệu được bảo vệ theo thiết kế.

## 12. Tiêu chí một cấu hình cài đặt có thể tái tạo

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Biết bản upstream nào? | Release/commit hoặc artifact cụ thể |
| Biết tùy chỉnh nào? | Overlay/values trong commit được duyệt |
| Biết render bằng gì? | Công cụ và đầu vào liên quan đã ghi nhận |
| Có dependency di động không? | Đã kiểm tra remote references, chart dependency và plugin |
| Biết áp dụng vào đâu? | Context/cluster, namespace và phương thức apply rõ ràng |
| Có chức năng hoạt động không? | Kiểm tra API, auth, render và luồng Application thích hợp |
| Có thể truy vết nâng cấp không? | PR, diff và kết quả kiểm tra |
| Có đường khôi phục không? | Quy trình tương thích và dữ liệu/credential cần thiết |

Pinning là một phần của chuỗi bằng chứng. Nó phát huy giá trị khi nguồn được review, kết quả được kiểm tra và cấu hình thực tế có thể đối chiếu lại với commit.

## 13. Bài tập phân tích

Một repository chứa `kustomization.yaml` đọc `stable/manifests/install.yaml`, nhưng đội nói “đã pin vì repository của đội có commit”. Sau đó người vận hành sửa image trực tiếp trên cluster và không cập nhật Git.

Hãy trả lời:

1. Những đầu vào nào vẫn có thể đổi mà commit của đội không đổi?
2. Thay `stable` bằng một release cụ thể cải thiện khả năng truy vết thế nào?
3. Khi nào cần dùng commit SHA hoặc lưu bản nguồn đã xác minh?
4. Vì sao chỉ sửa image chưa đại diện đầy đủ cho nâng cấp Argo CD?
5. Nếu Argo CD tự quản và self-heal có hiệu lực, thay đổi live có thể bị xử lý ra sao?

Gợi ý: nguồn upstream và các dependency có thể di động; release/commit giúp chọn rõ bộ nguồn; danh tính chặt hơn cần chính sách bất biến phù hợp; release còn gồm CRD/RBAC/params; vòng đối soát có thể đưa field live về cấu hình được quản lý.

Hãy quản lý bản cài theo chuỗi **pin nguồn → lưu tùy chỉnh → render → review → áp dụng → kiểm chứng**. Chuỗi này làm việc cài và nâng cấp Argo CD trở thành thay đổi có thể giải thích, lặp lại và truy vết trong Git.