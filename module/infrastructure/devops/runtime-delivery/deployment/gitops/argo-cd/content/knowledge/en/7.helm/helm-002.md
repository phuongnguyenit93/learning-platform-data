# Phân chia vòng đời Application và việc quản lý Helm release

Khi chọn Helm làm nguồn triển khai trong Argo CD, Helm tạo manifests từ chart và các giá trị đầu vào. Argo CD dùng manifests đó để đối soát, đồng bộ và theo dõi tài nguyên Kubernetes. Vì vậy, một ứng dụng sử dụng chart Helm có thể hoạt động bình thường mà không xuất hiện trong `helm list`.

Ranh giới này quyết định công cụ cần dùng khi nâng cấp, xem lịch sử, rollback hoặc xóa ứng dụng. Bài học giúp bạn xác định đúng chủ thể điều khiển triển khai, phân biệt các loại revision và xây dựng quy trình chuyển giao tài nguyên từ Helm sang Argo CD.

Bài tập sử dụng một chart chỉ tạo ConfigMap để quan sát cơ chế. Các tên repository và môi trường là ví dụ; không áp dụng trực tiếp lên workload đang được đội khác quản lý.

## 1. Hiểu đúng chart, release và Application

**Chart** là gói template và cấu hình mặc định. Chart có thể được lưu trong Git, Helm repository hoặc OCI registry. Một chart có thể được dùng nhiều lần với tên và giá trị khác nhau.

**Helm release** là một lần cài chart được Helm quản lý trong một cluster và namespace. Helm sử dụng release name cùng thông tin lưu trữ để theo dõi quá trình install, upgrade và rollback. Khái niệm chart và release được mô tả trong [Introduction to Helm](https://helm.sh/docs/intro/introduction/).

**Argo CD Application** là tài nguyên khai báo nguồn, đích và chính sách đồng bộ. Application có thể dùng Helm để render nhưng vẫn được Argo CD quản lý như các ứng dụng dùng Kustomize hoặc manifest thông thường.

| Đối tượng | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| Chart | `orders` phiên bản `1.4.2` | Gói template nào được sử dụng? |
| Helm release | `orders` trong namespace `orders-dev` | Helm đang quản lý lần cài đặt nào? |
| Application | `orders-dev` trong namespace `argocd` | Argo CD đối soát nguồn nào với đích nào? |
| Tài nguyên Kubernetes | Deployment `orders-api` | Đối tượng thực tế nào được cluster vận hành? |

Tên Application và release name dùng khi render có thể giống nhau, nhưng điều đó không làm hai loại đối tượng trở thành một. Một nhãn có chữ `Helm` trên Deployment cũng không đủ để kết luận Helm đang điều khiển việc nâng cấp Deployment đó.

## 2. So sánh hai đường triển khai

Đường Helm quản lý release:

~~~mermaid
flowchart LR
    A["Chart + values"] --> B["Helm install hoặc upgrade"]
    B --> C["Kubernetes resources"]
    B --> D["Helm release metadata và history"]
    E["Helm rollback / uninstall"] --> D
    E --> C
~~~

Đường Argo CD dùng chart làm nguồn:

~~~mermaid
flowchart LR
    A["Application: source + values + destination"] --> B["Repo-server dùng Helm để render"]
    B --> C["Desired manifests"]
    C --> D["Argo CD compare và sync"]
    D --> E["Kubernetes API"]
    E --> F["Live resources và health"]
    F --> D
    D --> G["Application status và history"]
~~~

Ở đường thứ hai, Argo CD sử dụng Helm như cơ chế template, rồi triển khai kết quả bằng cơ chế của Argo CD. Nó không thực hiện một `helm install` hay `helm upgrade` để duy trì Helm release tương ứng. Đây là lý do `helm list` và `helm history` không phải nơi xem lịch sử của một Application mới được Argo CD tạo từ chart. Xem [Argo CD FAQ về ứng dụng Helm](https://argo-cd.readthedocs.io/en/stable/faq/#after-deploying-my-helm-application-with-argo-cd-i-cannot-see-it-with-helm-ls-and-other-helm-commands).

Mô hình trên áp dụng cho tích hợp Helm chuẩn của Argo CD. Nếu một tổ chức chủ động xây plugin hoặc hook gọi Helm để quản lý release, đó là kiến trúc khác cần được mô tả riêng; không suy ra hành vi của tích hợp chuẩn từ kiến trúc tùy biến đó.

## 3. Phân chia trách nhiệm theo công việc

| Công việc | Helm quản lý release | Argo CD dùng Helm render |
| --- | --- | --- |
| Tạo manifests từ chart | Helm | Helm được repo-server sử dụng |
| Chọn desired state cần triển khai | Đầu vào của lệnh Helm và quy trình vận hành | Source, revision, values và tham số trong Application |
| Ghi thay đổi tài nguyên | Helm qua Kubernetes API | Argo CD qua Kubernetes API |
| Theo dõi release revision | Helm release storage | Application history của Argo CD |
| Đối soát drift liên tục | Cần cơ chế bổ sung ngoài một lần chạy Helm CLI | Controller Argo CD theo cấu hình |
| Rollback triển khai | Helm rollback từ release history | Quy trình GitOps hoặc rollback Application |
| Xóa tài nguyên | Helm uninstall theo release | Argo CD prune hoặc xóa Application có cơ chế tương ứng |

Kubernetes tiếp tục quản lý vòng đời các đối tượng bên trong cluster. Deployment controller tạo ReplicaSet và Pod; scheduler bố trí Pod; kubelet chạy container. Argo CD không thay thế các controller đó. Nó tác động lên cấu hình mong muốn của tài nguyên thuộc phạm vi quản lý.

Ví dụ Deployment đã được sync nhưng Pod không khởi động: cần xem cả trạng thái Application và lỗi workload. Việc render chart thành công chỉ cho biết một bước đã hoàn tất; nó chưa chứng minh image tồn tại, PVC được gắn hay ứng dụng đáp ứng yêu cầu.

## 4. Đọc một Application dùng chart trong Git

Giả sử Git repository chứa:

~~~text
runtime-config/
├── charts/
│   └── orders/
│       ├── Chart.yaml
│       ├── values.yaml
│       ├── values-dev.yaml
│       └── templates/
└── applications/
    └── orders-dev.yaml
~~~

Application có thể khai báo:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: charts/orders
    helm:
      releaseName: orders
      valueFiles:
        - values-dev.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Ý nghĩa các tên và đường dẫn:

- `metadata.name: orders-dev` là tên Application.
- `helm.releaseName: orders` là tên truyền vào quá trình render chart.
- `destination.namespace` là namespace đích; `metadata.namespace: argocd` là nơi đặt Application.
- `targetRevision: main` chọn Git revision vì nguồn này là Git; nó không chọn phiên bản Helm release.
- `path` chọn thư mục chart trong repository; file values trong ví dụ nằm trong thư mục đó.

Không có phần `automated` trong ví dụ nên Application không được bật auto-sync bằng manifest này. Các namespace, project, kết nối repository và quyền triển khai cần được chuẩn bị riêng.

Nếu nguồn là Helm repository với trường `chart`, `targetRevision` mang ý nghĩa phiên bản chart hoặc biểu thức phiên bản được hỗ trợ. Vì vậy, phải đọc cả loại nguồn trước khi giải thích revision. Cấu trúc trường source được mô tả tại [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Application cũng cần được quản lý bền vững. Nếu nó được tạo từ ApplicationSet hoặc một Application cha, thay đổi trực tiếp bằng CLI có thể bị chủ thể đó ghi lại. Khi chỉnh chart version hay values, cần tìm đúng nguồn đang tạo Application.

## 5. Release name dùng cho render không tạo Helm release

Chart thường sử dụng các đối tượng template như `.Release.Name` và `.Release.Namespace` để đặt tên hoặc nhãn. Helm định nghĩa thêm `.Release.Revision`, `.Release.IsInstall` và `.Release.IsUpgrade` cho ngữ cảnh release. Xem [Helm Built-in Objects](https://helm.sh/docs/chart_template_guide/builtin_objects/).

Trong Argo CD, đặt `releaseName` chủ yếu điều khiển đầu vào render. Nó không tạo một lịch sử release có thể truy vấn bằng:

~~~powershell
helm history orders -n orders-dev
~~~

Nếu Application được Argo CD tạo mới và chưa có Helm release độc lập cùng tên, lệnh này có thể báo không tìm thấy release. Khi đó, kiểm tra bằng:

~~~powershell
argocd app get orders-dev
argocd app history orders-dev
argocd app manifests orders-dev
~~~

Không tạo thêm Helm release chỉ để làm cho `helm list` xuất hiện một dòng. Làm như vậy đưa một quy trình ghi cấu hình thứ hai vào cùng tập tài nguyên.

Đổi `releaseName` sau khi đã triển khai có thể đổi tên tài nguyên, selector, tên Secret hoặc tham chiếu giữa các đối tượng, tùy chart. Đây có thể là thay đổi cấu trúc triển khai, cần đọc diff trước khi sync.

Ngoài ra, Application name và release name khác nhau có thể ảnh hưởng nhãn `app.kubernetes.io/instance` nếu Argo CD đang dùng chế độ tracking ghi nhãn đó. Không áp dụng cảnh báo nhãn một cách máy móc cho mọi cài đặt: Argo CD hỗ trợ tracking bằng annotation, annotation kết hợp label và label. Kiểm tra cấu hình tracking hiện tại, rồi đối chiếu các selector thực tế. Xem [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 6. Đừng dùng một con số cho nhiều loại revision

Một lần triển khai có thể có tất cả các giá trị sau:

| Giá trị | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Git commit của cấu hình | `8c2f...` | Phiên bản nội dung Git được đọc |
| Chart version | `1.4.2` | Phiên bản package ghi trong `Chart.yaml` |
| Chart `appVersion` | `2.8.0` | Metadata về ứng dụng mà chart mô tả |
| Image tag/digest | `orders-api:2.8.1` | Nội dung container được workload chọn |
| Argo CD history ID | `7` | Một mục trong lịch sử triển khai Application |
| Helm release revision | `3` | Một revision trong lịch sử release do Helm quản lý |
| Kubernetes rollout revision | `5` | Revision rollout của một Deployment |

Các giá trị không có quy tắc phải tăng cùng nhau. Đổi values có thể tạo một lần triển khai mới mà không đổi chart version. Một Git commit có thể thay nhiều Application. Một chart có thể tham chiếu image khác với `appVersion` nếu values cho phép override.

Trong Helm, history thể hiện các revision của release với trạng thái và thông tin chart liên quan. Đó là dữ liệu mà `helm history` truy vấn, không phải Application history. Xem [helm history](https://helm.sh/docs/helm/helm_history/).

Khi ghi nhận một sự cố, tránh câu “rollback về revision 3” nếu chưa chỉ rõ loại revision. Cần ghi đầy đủ Application hoặc release, namespace, nguồn cấu hình và nội dung muốn quay lại.

Với nguồn chart trong Git, không chỉ nhìn `Chart.yaml.version` để xác định nội dung đã triển khai. Nếu cùng giá trị version nhưng template hoặc values thay đổi giữa hai commit, manifests vẫn có thể thay đổi. Chính sách phát hành chart và quy tắc review cần làm rõ điều này.

## 7. Vòng đời sync của Argo CD

Đối với Application dùng chart, quá trình vận hành thường gồm:

1. Đọc nguồn và revision được Application khai báo.
2. Chuẩn bị chart, dependencies và values.
3. Render desired manifests.
4. So sánh với live resources và tính trạng thái sync.
5. Thực hiện sync khi có yêu cầu hoặc chính sách tự động phù hợp.
6. Theo dõi operation, hook và health của tài nguyên.

Cần phân biệt ba trục:

- **Sync status** cho biết live state có phù hợp desired state theo phép so sánh hay không.
- **Operation status** cho biết một thao tác sync đang chạy, thành công hay thất bại.
- **Health** cho biết tài nguyên được đánh giá ra sao theo logic health.

Một operation thành công có thể để ứng dụng ở trạng thái chưa Healthy. Application Synced cũng có thể gặp lỗi Pod do phụ thuộc ngoài. Khi xử lý sự cố, không dùng một nhãn trạng thái để thay thế cả ba câu hỏi.

Nếu bật auto-sync, `selfHeal` và `prune` điều khiển các hành vi khác nhau. `selfHeal` liên quan việc xử lý thay đổi trực tiếp trên cluster; `prune` liên quan xóa tài nguyên đang được quản lý nhưng không còn trong desired state. Cấu hình chi tiết cần theo [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Đổi trực tiếp Deployment bằng Helm, kubectl hoặc một pipeline khác có thể trở thành drift đối với Argo CD. Ngay cả khi `selfHeal` đang tắt, một lần sync về sau hoặc thay đổi nguồn vẫn có thể ghi lại cấu hình. “Tạm thời chưa bị đổi lại” không có nghĩa quyền quản lý đã được chuyển giao.

## 8. Nâng cấp và rollback bằng đúng cơ chế

Khi Argo CD quản lý ứng dụng, nâng cấp thường bắt đầu bằng thay đổi nguồn: chart version, Git revision, values hoặc image reference. Đội vận hành review desired manifests và diff trước khi cho phép triển khai theo chính sách.

Ví dụ chart repository đang dùng `1.4.2`, muốn nâng lên `1.5.0`:

1. Đọc thay đổi chart và yêu cầu tương thích.
2. Cập nhật reference cùng values cần thiết trong nguồn quản lý Application.
3. Kiểm tra tài nguyên đổi tên, trường bất biến, CRD và migration.
4. Sync trong môi trường thử nghiệm rồi kiểm tra health và hành vi ứng dụng.
5. Thực hiện promotion theo quy trình đã thống nhất.

Đó là nâng cấp ứng dụng bằng Argo CD, dù gói đầu vào là chart Helm.

Có hai hướng quay lại cấu hình trước:

**Thay đổi nguồn về trạng thái đã biết.** Ví dụ tạo commit hoàn tác chart version và values về bộ đầu vào đã kiểm chứng. Cách này giữ ý định vận hành trong nguồn cấu hình và cho phép Argo CD tiếp tục đối soát bình thường.

**Rollback từ Application history.** Argo CD có lệnh chọn history ID:

~~~powershell
argocd app history orders-dev
argocd app rollback orders-dev 7
~~~

Số `7` chỉ là ví dụ; phải đọc history thật và kiểm tra nội dung mục đó trước khi thực hiện. Lệnh thay đổi cluster, không tự sửa Git. Xem [argocd app rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/).

Argo CD không cho thực hiện rollback Application khi automated sync đang bật. Nếu quy trình sự cố sử dụng history rollback, cần xử lý chính sách tự động tại đúng nguồn quản lý và sau đó đưa nguồn cấu hình về trạng thái nhất quán; xem [giới hạn của automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics).

Không dùng `helm rollback` để rollback một Application chỉ được Argo CD render từ chart. Cũng không coi `kubectl rollout undo` cho riêng Deployment là rollback toàn bộ cấu hình ứng dụng: Service, ConfigMap và những tài nguyên khác có thể không quay lại cùng phiên bản.

Quay lại manifests cũ không tự phục hồi dữ liệu, schema cơ sở dữ liệu hay trạng thái dịch vụ bên ngoài. Migration cần kế hoạch tương thích và khôi phục riêng.

## 9. Hook không giữ nguyên mọi ngữ nghĩa của Helm release

Helm có các thời điểm hook gắn với install, upgrade, rollback và delete của release. Argo CD có các phase như PreSync, Sync, PostSync và các phase khác tùy phiên bản. Hai mô hình có điểm tương đồng nhưng không đồng nhất. Tham khảo [Helm Chart Hooks](https://helm.sh/docs/topics/charts_hooks/) và [Argo CD Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Ví dụ các hook `pre-install` và `pre-upgrade` được Argo CD ánh xạ về PreSync. Do hoạt động của Argo CD là sync, không dựa vào việc tên hook chứa “install” để kết luận nó chỉ chạy đúng một lần. Hook phải chịu được khả năng chạy lại và cần được thử trong vòng đời Argo CD. Bảng tương thích nằm tại [Argo CD Helm hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

Các câu hỏi cần trả lời khi nhận một chart:

- Hook nào sẽ thực sự chạy trên phiên bản Argo CD đang dùng?
- Hook có thay đổi dữ liệu hoặc gọi hệ thống ngoài không?
- Chạy lại sau lỗi có tạo kết quả trùng hoặc gây hỏng trạng thái không?
- Hook thất bại làm dừng bước nào, và thông tin điều tra được giữ ở đâu?
- Ai quản lý việc dọn Job và các tài nguyên hook tạo thêm?

Chọn selective sync cho một vài tài nguyên không tương đương chạy đầy đủ quy trình hook của Application; hooks không chạy trong selective sync. Đừng dựa vào thao tác đó nếu một migration bắt buộc phải chạy trước workload.

Nếu chart phối hợp annotation hook của Helm với hook riêng của Argo CD, cần xem quy tắc ưu tiên trong tài liệu; không giả định cả hai tập hook luôn được thực thi. Tương tự, không coi việc hỗ trợ một annotation xóa hook là bảo đảm thời điểm dọn dẹp giống Helm trong mọi trường hợp.

## 10. Xóa Application, prune và Helm uninstall là ba việc khác nhau

**Prune** trong một sync xử lý tài nguyên thuộc quản lý Argo CD nhưng không còn trong desired state, theo lựa chọn và chính sách liên quan. Nó không phải lệnh xóa Helm release.

**Xóa Application** có thể kèm hoặc không kèm xóa tài nguyên. Cơ chế finalizer `resources-finalizer.argocd.argoproj.io` cho phép controller thực hiện xóa tài nguyên của Application. Khi xóa không cascade, tài nguyên có thể được giữ lại và tiếp tục chạy nhưng đã mất đối tượng Application quản lý chúng. Xem [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

**Helm uninstall** dùng dữ liệu release Helm để xóa tài nguyên liên quan. Nếu Helm chưa từng tạo release cho ứng dụng đó, lệnh không trở thành công cụ gỡ Application. Nếu release cũ vẫn tồn tại, lệnh có thể tác động tài nguyên mà bạn đang chuyển sang Argo CD quản lý. Xem [helm uninstall](https://helm.sh/docs/helm/helm_uninstall/).

Trước khi xóa, xác định:

1. Đối tượng nào đang là nguồn ý định quản lý: Git, ApplicationSet, Application cha hay quy trình Helm?
2. Có cần giữ workload hoặc dữ liệu sau khi bỏ quản lý không?
3. Có resource cần bảo vệ khỏi prune hoặc khỏi xóa Application không?
4. Có controller khác tái tạo Application hoặc tài nguyên vừa xóa không?
5. Ai chịu trách nhiệm những tài nguyên còn lại?

Các tùy chọn giữ tài nguyên trong Argo CD phải được đánh giá riêng cho prune và xóa Application. Chẳng hạn `Prune=false` và `Delete=false` phục vụ hai ngữ cảnh khác nhau; không thay thế việc hiểu chính sách bằng một annotation “keep” chung chung. Xem [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Với PVC, CRD, namespace hoặc tài nguyên dùng chung, cần xác minh cả tác động lên dữ liệu và các đối tượng phụ thuộc. Xóa thành công ở công cụ triển khai không đồng nghĩa toàn bộ tài nguyên ngoài cluster đã được thu hồi đúng cách.

## 11. Tránh hai quy trình cùng ghi một tập cấu hình

Tình huống dễ gây nhầm:

~~~text
Git/Argo CD mong muốn: replicaCount = 2
Pipeline Helm chạy upgrade: replicaCount = 4
Argo CD sync lại: replicaCount = 2
~~~

Kết quả có thể bị diễn giải là Helm “không giữ được cấu hình” hoặc Argo CD “tự rollback”. Thực tế có hai nguồn ý định khác nhau đang tác động cùng tài nguyên.

Nguyên tắc vận hành là xác định một đầu mối chịu trách nhiệm về cấu hình triển khai của tập tài nguyên. Helm có thể là công cụ đóng gói và render trong quy trình Argo CD; pipeline CI có thể kiểm tra chart và xuất artifact. Những công việc đó không tạo xung đột nếu không tự chạy một luồng deploy thứ hai lên cùng đối tượng.

Điều này vẫn cho phép phân công theo trường với controller Kubernetes hoặc operator khi có thiết kế rõ ràng. Ví dụ HPA điều khiển số replica cần được phối hợp với values và cấu hình diff/sync của Argo CD. Phân công có chủ đích khác với hai pipeline độc lập ghi đè toàn bộ Deployment.

`FailOnSharedResource=true` có thể giúp phát hiện tài nguyên đã được Application Argo CD khác quản lý. Nó không phải khóa toàn cục ngăn Helm CLI hoặc mọi hệ thống ngoài ghi tài nguyên. Giới hạn tùy chọn được mô tả trong [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

## 12. Chuyển từ Helm release sang Application có kiểm soát

Tiếp nhận một workload đã cài bằng Helm là một thay đổi quyền điều khiển. Việc chỉ tạo Application cùng tên chart chưa hoàn tất chuyển giao.

Một quy trình đề xuất:

**Bước 1 — Kiểm kê hiện trạng.** Xác nhận cluster, namespace, release name, chart version, các values hiệu lực và tài nguyên thực tế. Có thể xem bằng các lệnh đọc:

~~~powershell
helm list -n orders-dev
helm history orders -n orders-dev
helm get values orders -n orders-dev --all
helm get manifest orders -n orders-dev
helm get hooks orders -n orders-dev
~~~

Các đầu ra values và manifest có thể chứa dữ liệu nhạy cảm. Xử lý theo quyền và nơi lưu phù hợp; không sao chép nguyên trạng vào Git hoặc báo cáo công khai.

**Bước 2 — Xác định nguồn bền vững.** Chuẩn bị chart/revision, values và Application trong nguồn quản lý dự kiến. Không bỏ sót cấu hình từng được truyền bằng `--set` hoặc file riêng trong pipeline cũ.

**Bước 3 — Giữ nguyên danh tính trước.** Trong lần tiếp nhận ban đầu, cố gắng giữ release name dùng khi render, namespace và tên tài nguyên. Đổi tên chart hoặc đổi fullname cùng lúc có thể khiến Argo CD nhìn thấy một tập đối tượng mới.

**Bước 4 — Dừng luồng ghi cũ theo kế hoạch.** Ngăn pipeline hoặc lịch vận hành cũ tiếp tục chạy upgrade, rollback, test có tác động hoặc uninstall trong lúc chuyển giao. Ghi rõ ai được thực hiện thao tác khẩn cấp.

**Bước 5 — So sánh trước khi sync.** Tạo Application chưa bật auto-sync và kiểm tra desired manifests, diff, tracking, hooks và trường bất biến. Chênh lệch cần có giải thích; không mặc định mọi thay đổi chỉ là metadata.

**Bước 6 — Tiếp nhận từng phạm vi đã xác minh.** Thực hiện sync theo kế hoạch, theo dõi các operation và tài nguyên. Chỉ bật chính sách tự động sau khi nguồn cấu hình và hành vi sync đã được chấp nhận.

**Bước 7 — Chốt trạng thái Helm cũ.** Argo CD không tự cập nhật hay dọn release metadata cũ. Helm mặc định lưu thông tin release trong Secret của namespace release, nhưng có backend khác; xem [Helm storage backends](https://helm.sh/docs/topics/advanced/#storage-backends). Việc giữ, lưu trữ hay loại bỏ metadata cần kế hoạch riêng và phải ngăn các lệnh Helm cũ gây tác động ngoài ý muốn.

Không chạy `helm uninstall` như một bước “dọn lịch sử” mặc định sau khi Argo CD nhận tài nguyên. Metadata Helm có thể vẫn tham chiếu đúng các đối tượng đang hoạt động. Cũng không xóa hàng loạt release Secret để làm bằng chứng đã chuyển giao: hành động đó không tự kiểm tra diff, tài nguyên hay nguồn quản lý mới.

Kết thúc chuyển giao khi Argo CD quản lý đúng phạm vi, luồng ghi cũ đã được vô hiệu hóa theo quy trình và đội vận hành biết chính xác công cụ nào dùng cho lần thay đổi tiếp theo.

## 13. Bài thực hành: chart có chữ Helm nhưng không có release Helm

Tạo chart trong repository thử nghiệm:

~~~text
labs/lifecycle/
├── Chart.yaml
├── values.yaml
└── templates/
    └── settings.yaml
~~~

`Chart.yaml`:

~~~yaml
apiVersion: v2
name: lifecycle
description: Chart quan sat ranh gioi Helm va Argo CD
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

`values.yaml`:

~~~yaml
message: hello-from-chart
~~~

`templates/settings.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-settings
  labels:
    app.kubernetes.io/name: lifecycle
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
    app.kubernetes.io/managed-by: {{ .Release.Service | quote }}
data:
  message: {{ .Values.message | quote }}
  renderReleaseName: {{ .Release.Name | quote }}
~~~

Kiểm tra chart cục bộ:

~~~powershell
helm lint ./labs/lifecycle
helm template lifecycle-demo ./labs/lifecycle --namespace helm-lifecycle-lab
~~~

`helm template` cục bộ tạo đầu ra render, không thực hiện install hay tạo release history. Kết quả render cục bộ cũng chưa xác nhận mọi API và điều kiện cluster; xem [helm template](https://helm.sh/docs/helm/helm_template/).

Chuẩn bị namespace `helm-lifecycle-lab` và AppProject `labs` cho phép nguồn, đích cùng kind ConfigMap. Sau khi commit chart, khai báo:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-demo
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: labs/lifecycle
    helm:
      releaseName: lifecycle-demo
      valuesObject:
        message: managed-by-argocd
  destination:
    server: https://kubernetes.default.svc
    namespace: helm-lifecycle-lab
~~~

Application được ví dụ quản lý độc lập; thay URL bằng repository chứa chart của bạn. Chưa bật auto-sync. Trước khi tiếp tục, xác nhận không có Helm release hoặc Application khác quản lý ConfigMap cùng tên trong namespace này.

Các bước quan sát:

1. Tạo Application, kiểm tra desired manifests và diff.
2. Thực hiện sync trong môi trường thử nghiệm.
3. Xem ConfigMap `lifecycle-demo-settings` và Application history.
4. Chạy `helm list` trong đúng namespace.
5. Sửa `message` trong nguồn quản lý Application, xem diff rồi sync lần nữa.
6. So sánh Application history với thông tin Helm release.

Các lệnh đọc:

~~~powershell
argocd app get lifecycle-demo
argocd app manifests lifecycle-demo
argocd app history lifecycle-demo
kubectl -n helm-lifecycle-lab get configmap lifecycle-demo-settings -o yaml
helm list -n helm-lifecycle-lab
~~~

Điều cần giải thích là ConfigMap có thể mang nhãn `app.kubernetes.io/managed-by: Helm` vì chart dùng `.Release.Service`, trong khi Application và operation của Argo CD là nơi theo dõi việc triển khai. Nhãn template không tạo release metadata.

Nếu `helm list` có một release, xác minh release đó được tạo bởi hoạt động nào. Có thể môi trường đã tồn tại một release từ trước; không dùng một dòng output để suy ra Argo CD vừa tạo nó.

Khi dọn bài thực hành, xác định bạn muốn giữ ConfigMap hay xóa nó cùng Application. Dùng cơ chế xóa Argo CD đã được chọn cho bài, rồi kiểm tra tài nguyên còn lại; không dùng Helm uninstall chỉ vì chart có nhãn Helm.

## 14. Chẩn đoán các nhầm lẫn thường gặp

| Quan sát | Cách hiểu cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| Application chạy nhưng `helm list` không có dòng tương ứng | Ứng dụng được Argo CD render từ chart | Xem Application, history, manifests và workload |
| `helm history` vẫn ở bản cũ sau nhiều lần Argo CD sync | Release metadata cũ không được Argo CD cập nhật | Điều tra trạng thái chuyển giao và ngăn thao tác Helm cũ |
| Helm upgrade bị Argo CD ghi lại | Có hai luồng điều khiển cùng cấu hình | Xác định nguồn có thẩm quyền và sửa nguồn đó |
| Đổi releaseName làm xuất hiện tài nguyên mới | Chart sinh tên từ release name | Đọc diff, giữ danh tính hoặc có kế hoạch chuyển đổi |
| Rollback ID không khớp mong đợi | Nhầm Helm revision, Git commit hoặc Argo history ID | Tra đúng hệ thống lịch sử và nội dung tương ứng |
| Hook chạy khi sync lại | Hook được ánh xạ sang phase Argo CD | Kiểm tra tính lặp lại, phase và chính sách cleanup |
| Sync thành công nhưng Pod lỗi | Apply và hoạt động workload là hai bước khác nhau | Xem health, events, logs, image và phụ thuộc |
| Xóa Application nhưng tài nguyên còn chạy | Có thể đã chọn non-cascade hoặc có chính sách giữ | Kiểm tra finalizer và quyết định vòng đời ban đầu |
| Tài nguyên biến mất sau lệnh Helm cũ | Release còn tham chiếu tài nguyên đó | Dừng luồng cũ, đánh giá ảnh hưởng và khôi phục từ nguồn đúng |

Hồ sơ bàn giao nên ghi rõ các thông tin sau:

~~~text
Application name/namespace:
Destination cluster/namespace:
Chart source and pinned revision:
Values and parameter source:
Render releaseName:
Argo CD tracking mode:
Automatic sync policy:
Deployment history used:
Previous Helm release, if any:
Owner of deployment changes:
Rollback procedure:
Deletion and data-retention procedure:
~~~

Bạn hoàn thành bài học khi có thể chọn đúng nơi xem lịch sử, chỉ rõ nguồn cần sửa cho một lần nâng cấp, giải thích tác động của rollback và xác nhận không còn quy trình Helm độc lập tiếp tục điều khiển cùng tập cấu hình.
