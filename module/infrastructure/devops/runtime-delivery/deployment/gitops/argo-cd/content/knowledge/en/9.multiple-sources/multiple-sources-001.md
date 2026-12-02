# Khi nào một Application cần nhiều nguồn cấu hình

Một `Application` nên dùng nhiều nguồn khi các đầu vào cần nằm ở những nơi độc lập nhưng cùng tạo nên một đơn vị triển khai. Trường hợp điển hình là lấy Helm chart đã phát hành từ bên cung cấp, đồng thời lấy values của tổ chức từ Git. Quyết định này cần dựa vào ranh giới vận hành của ứng dụng, thay vì chỉ dựa vào việc có nhiều repository.

Bài học thuộc chương **Nhiều nguồn** của module **DEVOPS_ARGO_CD**, giúp bạn chọn giữa một nguồn, nhiều nguồn trong một Application và nhiều Application được quản lý cùng nhau. Bạn sẽ nhận diện tình huống phù hợp, hiểu mô hình kết hợp manifest và đánh giá tác động tới đồng bộ, quyền truy cập, phát hành và phục hồi.

## 1. Một nguồn và nhiều nguồn giải quyết hai bài toán gì?

Với một nguồn, Application trỏ tới một vị trí cung cấp cấu hình ứng dụng:

```yaml
spec:
  source:
    repoURL: https://git.example.com/team/payments-delivery.git
    targetRevision: main
    path: overlays/staging
```

Nơi đó có thể là thư mục manifest, Kustomize overlay hoặc chart trong Git. Một nguồn cũng có thể là Helm repository với tên chart và phiên bản.

Với nhiều nguồn, Application khai báo danh sách `spec.sources`. Các nguồn đóng góp manifest hoặc cung cấp dữ liệu đầu vào được tham chiếu, rồi Argo CD đối soát tập tài nguyên kết hợp của cùng một ứng dụng. Khi dùng `sources`, field `source` dạng số ít bị bỏ qua; không giữ cả hai rồi kỳ vọng Argo CD kết hợp chúng. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Một Application nhiều nguồn vẫn có một project, một cấu hình destination và một chính sách sync ở cấp Application. Các entry trong `sources` không trở thành các ứng dụng con có vòng đời độc lập. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. Câu hỏi đầu tiên: đây có phải một đơn vị triển khai?

Trước khi chọn cú pháp, trả lời những câu hỏi vận hành sau:

| Câu hỏi | Dấu hiệu phù hợp với cùng một Application | Dấu hiệu nên tách Application |
|---|---|---|
| Ai chịu trách nhiệm sự cố? | Một đội hoặc một cơ chế phối hợp rõ ràng | Đội riêng, quyền và trách nhiệm độc lập |
| Phát hành khi nào? | Các phần cùng phục vụ một lần phát hành | Mỗi phần có lịch phát hành riêng |
| Sync và xét duyệt ra sao? | Có thể review và triển khai như một tập thay đổi | Cần cửa sổ hoặc chính sách sync khác nhau |
| Xóa và prune theo vòng đời nào? | Có thể quản lý như tài nguyên của cùng ứng dụng | Một phần cần tồn tại sau khi ứng dụng bị xóa |
| Phục hồi cần phối hợp gì? | Có thể xác định một bộ phiên bản tương thích | Cần quay lui hoặc xử lý sự cố độc lập |
| Đích triển khai là gì? | Cùng cluster và ranh giới ứng dụng phù hợp | Nhiều cluster hoặc nhiều môi trường độc lập |

Không phải mọi câu trả lời đều cần giống hệt nhau, nhưng khác biệt phải được giải thích. Chẳng hạn, một database dùng chung cho nhiều dịch vụ thường có vòng đời và chính sách dữ liệu riêng; việc nó phục vụ `payments` chưa đủ để đưa toàn bộ database vào Application của `payments`.

Một cách kiểm tra nhanh: nếu muốn tạm ngừng sync một phần nhưng vẫn tiếp tục phát hành phần còn lại như quy trình thường xuyên, ranh giới Application có thể đang quá rộng.

## 3. Tình huống phù hợp nhất: chart bên ngoài, values trong Git

Giả sử tổ chức sử dụng chart `payments-api` được nhóm nền tảng phát hành. Chart nằm trong Helm repository, còn cấu hình staging nằm trong Git do đội ứng dụng review.

```text
Helm repository
└── payments-api, version 1.4.2

Git repository environment-values
└── environments/
    └── staging/
        └── payments.yaml
```

Hai nguồn tách nhau vì có hai vòng đời nội dung:

- Nhóm cung cấp chart quản lý template và các phiên bản chart.
- Nhóm ứng dụng quản lý các giá trị cấu hình phù hợp môi trường.

Tại thời điểm triển khai, chúng vẫn cần kết hợp để tạo manifest của một ứng dụng cụ thể. Đây là trường hợp nhiều nguồn giúp giữ được ranh giới nội dung mà không phải sao chép toàn bộ chart vào repository values.

```mermaid
flowchart LR
    A[Helm repository: chart đã phát hành] --> C[Render Helm]
    B[Git: values của staging] --> C
    C --> D[Manifest payments-staging]
    D --> E[Một Application]
    E --> F[Đối soát với cluster]
```

### Ví dụ Application tối thiểu

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  sources:
    - repoURL: https://charts.example.com/platform
      chart: payments-api
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $values/environments/staging/payments.yaml
    - repoURL: https://git.example.com/team/environment-values.git
      targetRevision: refs/tags/config-2026.11.0
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

URL, chart và phiên bản trong bài là dữ liệu minh họa. Để thực hành, thay bằng nguồn thật, kiểm tra phiên bản Argo CD cùng CRD hỗ trợ cấu hình và bảo đảm project, credential, namespace phù hợp.

File `payments.yaml` có thể chứa:

```yaml
replicaCount: 2
image:
  tag: "2026.11.0"
```

Giả sử chart hỗ trợ các key trên. Với chart khác, cấu trúc values phải theo hợp đồng của chính chart đó.

### Hai nguồn có vai trò khác nhau

Nguồn thứ nhất là nguồn tạo tài nguyên. Nguồn Git thứ hai khai báo `ref: values`, nên `$values` tham chiếu gốc repository đó. Nó không có `path`, vì mục tiêu là cung cấp file values, không tạo thêm một tập manifest từ Git.

Đường dẫn `$values/environments/staging/payments.yaml` tính từ gốc repository được tham chiếu. `$values` là cơ chế tham chiếu nguồn của Argo CD và phải xuất hiện ở đầu đường dẫn, không phải biến môi trường cần shell tự thay. [Helm values từ Git repository khác](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

## 4. Tình huống phù hợp khác: tài nguyên bổ sung của cùng ứng dụng

Một ứng dụng có thể cần cả tài nguyên chính và một số tài nguyên bổ sung do repository khác sở hữu, chẳng hạn ConfigMap dành riêng cho ứng dụng hoặc NetworkPolicy theo quy ước của đội nền tảng.

Ví dụ cấu hình nguồn rút gọn:

```yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/payments-workloads.git
      targetRevision: refs/tags/release-2026.11.0
      path: manifests/staging
    - repoURL: https://git.example.com/platform/application-settings.git
      targetRevision: refs/tags/settings-2026.11.0
      path: payments/staging
```

Ở mô hình này, cả hai nguồn đều tạo tài nguyên. Nguồn thứ hai khác với repository chỉ chứa values ở phần trước.

Tình huống này hợp lý khi:

1. Tài nguyên bổ sung phục vụ riêng ứng dụng đó.
2. Tên, namespace và tham chiếu giữa các tài nguyên được quy định rõ.
3. Tài nguyên được xét duyệt cùng đợt triển khai hoặc theo một hợp đồng tương thích đã thống nhất.
4. Nhóm vận hành chấp nhận cùng chính sách sync và xử lý sự cố ở cấp Application.

Nếu ConfigMap hoặc chính sách nền tảng dùng chung cho nhiều ứng dụng, cần xác định một chủ sở hữu riêng. Để nhiều Application cùng quản lý một tài nguyên dùng chung dễ dẫn tới việc các bộ điều khiển cố đưa cùng một đối tượng về những trạng thái khác nhau.

## 5. Nhiều nguồn không phải một bước patch xuyên repository tự động

Với các nguồn tạo tài nguyên, Argo CD tạo manifest từ từng nguồn theo công cụ tương ứng rồi kết hợp đầu ra. Danh sách `sources` không mặc nhiên đưa manifest nguồn thứ nhất vào cây build Kustomize của nguồn thứ hai.

Ví dụ, một repository thứ hai chỉ có patch nhắm Deployment từ nguồn thứ nhất chưa đủ để patch đó có target trong quá trình build riêng của nó. Nếu mục tiêu là composition theo Kustomize, overlay cần khai báo base/resource hợp lệ trong chính mô hình build đó.

Phân biệt ba cơ chế:

| Cơ chế | Nó kết hợp thứ gì? |
|---|---|
| Kustomize base và overlay | Tài nguyên và thay đổi trong một đồ thị build Kustomize |
| Helm chart và values | Template với dữ liệu đầu vào của quá trình render Helm |
| Application nhiều nguồn | Đầu vào được khai báo để tạo tập tài nguyên kết hợp ở cấp Application |

Chọn cơ chế theo nhu cầu biến đổi, không theo số lượng repository hiện có. Nếu tất cả cấu hình đã được tổ chức tốt trong một overlay và một nguồn, thêm `sources` chỉ để giữ patch ở một vị trí khác có thể làm đường đi của dữ liệu khó hiểu hơn.

## 6. Những trường hợp nên giữ một nguồn

Một nguồn thường đủ khi:

- Manifest ứng dụng và cấu hình môi trường đã nằm trong một repository có cấu trúc rõ ràng.
- Chart trong Git đi cùng values và có cùng quy trình review.
- Một Kustomize overlay đã tham chiếu đầy đủ các base cần thiết.
- Chỉ cần một vài Helm override nhỏ, có thể quản lý rõ trong `valuesObject` của Application.

Ví dụ, nếu chart công khai chỉ cần hai override nhỏ và tổ chức chưa có repository values riêng, `valuesObject` có thể đáp ứng nhu cầu mà không phát sinh nguồn mới. Ngược lại, khi cấu hình môi trường có nhiều file được quản lý độc lập, values trong Git riêng có thể hợp lý hơn.

Không có quy tắc rằng cấu hình tách repository luôn tốt hơn. Mỗi nguồn mới thêm vào việc quản lý quyền đọc, khả năng truy xuất, revision, độ tương thích và bằng chứng của lần triển khai.

## 7. Khi cần nhiều Application thay vì nhiều sources

### Nhiều dịch vụ độc lập

Nếu muốn gom `payments`, `catalog`, `search` và `monitoring` vào một nơi để dễ nhìn, đây là nhu cầu tổ chức nhiều Application. Nó không chứng minh các dịch vụ phải chia sẻ cùng một Application nhiều nguồn.

Các dịch vụ có thể cần project, quyền, cửa sổ triển khai và lịch phục hồi khác nhau. Tách Application giữ các ranh giới đó rõ ràng hơn.

### Nhiều môi trường hoặc cluster

Một Application có một destination cluster. Muốn triển khai cùng ứng dụng tới dev, staging và production hoặc nhiều cluster thường cần nhiều Application; ApplicationSet có thể tạo và duy trì các Application theo tập đầu vào.

ApplicationSet tạo/cập nhật các đối tượng Application, còn Argo CD triển khai tài nguyên của từng Application. Nó giải quyết việc sinh nhiều đơn vị triển khai, không phải ghép nhiều nguồn thành một đơn vị. [ApplicationSet tương tác với Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

### Quản lý một tập Application

App-of-apps là mô hình một Application quản lý manifest của các Application khác. Nó có thể phù hợp với việc bootstrap hoặc tổ chức ứng dụng theo hệ thống, nhưng cần thiết kế quyền và vòng đời các Application con. [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

| Bài toán | Công cụ nên cân nhắc |
|---|---|
| Chart bên ngoài + values Git cho một môi trường | Một Application với nhiều nguồn |
| Tài nguyên bổ sung thuộc cùng ứng dụng | Nhiều nguồn nếu cùng ranh giới vận hành |
| Tạo cùng kiểu Application cho nhiều cluster | ApplicationSet |
| Tổ chức hoặc bootstrap nhiều Application | ApplicationSet hoặc app-of-apps theo thiết kế hệ thống |
| Patch một base bằng Kustomize | Base/overlay trong đồ thị build phù hợp |
| Một repository đã chứa đủ cấu hình | Application một nguồn |

Hai mô hình có thể kết hợp: ApplicationSet tạo nhiều Application, mỗi Application dùng chart và values từ hai nguồn. Không cần chọn một mô hình duy nhất cho tất cả các lớp của hệ thống.

## 8. Cùng một Application nghĩa là cùng một phạm vi đối soát

Khi gộp nhiều nguồn, cần chấp nhận hệ quả sau:

### Trạng thái ứng dụng được đánh giá trên tập tài nguyên kết hợp

Một Deployment từ nguồn A và ConfigMap từ nguồn B không có hai chính sách sync độc lập chỉ vì nằm trong hai repository. Khi một nguồn không lấy hoặc không render được, cần xem đó là lỗi tạo trạng thái mong muốn của Application, không tự giả định nguồn còn lại tiếp tục được phát hành như một ứng dụng riêng.

### Danh sách nguồn không phải thứ tự triển khai

Đặt nguồn ConfigMap trước nguồn Deployment không phải là khai báo “deploy xong nguồn đầu rồi mới nguồn sau”. Nhu cầu thứ tự phải được thể hiện ở cấp tài nguyên bằng cơ chế phù hợp như phase, wave và điều kiện sẵn sàng. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### Không có giao dịch Git xuyên repository

Một commit vào repository values và một bản phát hành chart không được merge nguyên tử như một commit duy nhất. Trong khoảng thời gian chuyển đổi, tổ hợp cũ/mới có thể xuất hiện nếu các nguồn đang theo dõi branch hoặc phạm vi phiên bản thay đổi.

### Không có đảm bảo giao dịch toàn bộ cluster

Sync là quá trình áp dụng tài nguyên với các điều kiện và thứ tự triển khai; không nên giả định lỗi ở tài nguyên cuối sẽ tự hoàn tác mọi tác động của tài nguyên trước. Nếu thay đổi có migration hoặc dữ liệu bên ngoài, kế hoạch phục hồi phải xử lý riêng các tác dụng phụ đó.

## 9. Trùng định danh tài nguyên là quyết định cần nhìn thấy

Nếu hai nguồn tạo cùng một tài nguyên theo bộ định danh `group`, `kind`, `namespace`, `name`, Argo CD ưu tiên tài nguyên từ nguồn đứng sau và phát cảnh báo `RepeatedResourceWarning`. Cảnh báo này không tự ngăn sync. [Quy tắc tài nguyên lặp giữa các nguồn](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Ví dụ:

| Nguồn | Đầu ra |
|---|---|
| Chart nguồn thứ nhất | ConfigMap `payments-config` trong `payments-staging` |
| Git nguồn thứ hai | Cũng ConfigMap `payments-config` trong `payments-staging` |

Điều này không phải phép merge theo từng field giống một strategic merge patch. Không suy ra rằng ConfigMap thứ hai chỉ cần liệt kê một key mới, rồi tự thừa hưởng mọi key từ ConfigMap thứ nhất trong desired manifest.

Có thể có trường hợp cố ý dùng quy tắc ưu tiên để thay một tài nguyên từ chart, nhưng cần chỉ rõ:

- Tài nguyên nào bị thay và vì sao chart values chưa đáp ứng được.
- Nguồn nào sở hữu bản khai báo cuối cùng.
- Cách phát hiện chart nâng cấp làm thay đổi hợp đồng tài nguyên.
- Kết quả manifest đầy đủ sau khi kết hợp.

Nếu trùng tài nguyên không có chủ đích, sửa tên hoặc thiết kế nguồn. Không xem việc ứng dụng vẫn sync là bằng chứng cấu hình đã đúng.

## 10. Quản lý bộ phiên bản thay vì chỉ một revision

Với ví dụ chart và values, trạng thái triển khai cần được mô tả bằng ít nhất hai tham chiếu:

```text
Chart payments-api: 1.4.2
Values Git: config-2026.11.0
```

Một tổ hợp tương thích đã được thử nghiệm có thể là:

| Đợt phát hành | Chart | Values Git | Kết quả đánh giá |
|---|---|---|---|
| A | `1.4.2` | `config-2026.11.0` | Bộ tham chiếu nền đã kiểm chứng |
| B | `1.5.0` | `config-2026.11.0` | Cần kiểm tra tương thích schema values |
| C | `1.5.0` | `config-2026.11.1` | Bộ tham chiếu ứng viên sau cập nhật values |

Đây là dữ liệu giả định phục vụ thiết kế quy trình. Không mặc định rằng chart mới luôn đọc được values cũ.

Ghim chart version nhưng để values theo `main` vẫn cho phép cấu hình thay đổi khi `main` có commit mới. Tương tự, chỉ ghim values mà để chart theo một phạm vi tự mở rộng chưa tạo được một bộ artifact cố định.

Với production, đề xuất giữ các tham chiếu phát hành đã được review trong manifest Application và bảo vệ tag theo chính sách Git. Khả năng tái tạo còn phụ thuộc artifact được giữ lại và không bị thay nội dung ngoài quy trình.

Nếu auto-sync được bật, thay đổi ở một nguồn được theo dõi có thể làm Application đồng bộ tập tài nguyên chung. Vì thế, cần xét quy trình thay đổi của tất cả nguồn, không chỉ repository do đội ứng dụng trực tiếp quản lý. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 11. Quyền truy cập và quyền thay đổi

Một Application nhiều nguồn cần truy cập được từng nguồn liên quan. Nếu chart công khai nhưng values riêng tư, credential cho Git values vẫn phải được cấu hình trong Argo CD.

Project phải cho phép các repository được dùng và destination cần thiết. Kết nối repository thành công chưa có nghĩa project cho phép Application sử dụng nó. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Ngoài quyền đọc nguồn, cần xác định ai có thể thay đổi trạng thái mong muốn:

| Chủ thể | Có thể tác động qua đâu? |
|---|---|
| Nhóm phát hành chart | Template và giá trị mặc định của chart |
| Nhóm quản lý values | Image, replicas và cấu hình môi trường mà chart hỗ trợ |
| Nhóm quản lý Application | Chọn nguồn, revision, destination và sync policy |
| Nhóm quản lý tài nguyên bổ sung | Manifest ngoài chart được đưa vào cùng ứng dụng |

Tách repository có thể giúp tổ chức quyền viết theo trách nhiệm. Tuy nhiên, nếu tất cả đầu ra được triển khai trong cùng một Application có quyền rộng, thay đổi nguồn phụ vẫn có tác động tới ranh giới triển khai đó. Cần review nguồn mới như một thay đổi kiến trúc vận hành, không chỉ một URL bổ sung.

## 12. Quy trình quyết định và chuyển đổi có kiểm chứng

Một quy trình đề xuất trước khi thêm nguồn mới:

1. Mô tả đầu vào đang thiếu và lý do không giữ trong nguồn hiện tại.
2. Xác định nguồn mới chỉ cung cấp dữ liệu hay còn tạo tài nguyên.
3. Kiểm tra đây có phải cùng đơn vị triển khai, cùng chủ sở hữu và vòng đời phù hợp.
4. Chọn bộ revision tương thích và cấu hình quyền truy cập.
5. So sánh manifest tổng hợp, nhận diện tài nguyên lặp và thay đổi định danh.
6. Xem xét sync, prune, lỗi nguồn và phương án phục hồi trước khi áp dụng rộng.

Khi chuyển Application đang chạy từ `source` sang `sources`, đưa cấu hình nguồn hiện tại sang một entry tương đương trước, sau đó thêm nguồn mới có chủ đích. Không để lại hai field rồi dựa vào việc đọc nhầm field cũ trong lúc chẩn đoán.

Trong lab, có thể tạo bằng một manifest hoàn chỉnh:

```bash
argocd app create payments-staging --file application.yaml
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

File cần chứa đủ khai báo `sources`; các flag tạo ứng dụng nguồn đơn như chỉ `--repo` và `--path` không diễn đạt đầy đủ mô hình này. [Tạo Application nhiều nguồn bằng CLI](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#creating-with-the-cli).

Các bằng chứng nên thu được là danh sách nguồn và revision hiện hành, manifest kết hợp, tài nguyên bị thêm/xóa/thay đổi và các cảnh báo. Khi nguồn mới không render được, xử lý lỗi đúng nguồn trước khi tiến hành sync.

### Prune và phục hồi

Xóa một entry tạo tài nguyên khỏi `sources` có thể làm những tài nguyên đó biến mất khỏi desired state. Nếu bật prune, điều này có thể dẫn tới xóa tài nguyên live theo chính sách ứng dụng. Nguồn chỉ cung cấp values lại ảnh hưởng đầu ra gián tiếp qua quá trình render, nên thay đổi của nó cần được nhìn qua manifest chart.

Khi phục hồi, ghi nhận và khôi phục bộ revision tương thích của các nguồn liên quan. Việc đưa chart về cũ nhưng giữ values mới có thể tạo ra một tổ hợp chưa từng được kiểm chứng. Không đồng nhất thao tác khôi phục cấu hình với việc hoàn tác dữ liệu nghiệp vụ đã bị thay đổi.

## 13. Dấu hiệu thiết kế đang phức tạp hơn nhu cầu

Xem lại ranh giới Application khi:

- Danh sách nguồn tăng vì mỗi dịch vụ độc lập có một repository.
- Người trực sự cố không biết nguồn nào sở hữu một tài nguyên.
- Cần thay đổi sync policy cho từng nguồn một cách thường xuyên.
- Phải ghi đè nhiều tài nguyên lặp để ghép kết quả.
- Một nguồn lỗi làm chặn những đợt phát hành không liên quan.
- Cần phối hợp quá nhiều phiên bản và quyền ghi cho một thay đổi nhỏ.

Tài liệu Argo CD cũng khuyên xem lại thiết kế khi dùng nhiều hơn khoảng hai đến ba nguồn. Đây là tín hiệu để phân tích độ kết dính của ứng dụng, không phải một giới hạn cứng mà chỉ cần nằm dưới là thiết kế sẽ đúng. [Khuyến nghị về phạm vi nhiều nguồn](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

## 14. Bài thực hành ra quyết định

Với mỗi tình huống, chọn cấu trúc và giải thích bằng vòng đời triển khai:

1. Một chart của nhà cung cấp và values riêng cho staging: cân nhắc một Application nhiều nguồn.
2. Cùng chart cần triển khai tới mười cluster: cân nhắc ApplicationSet tạo nhiều Application; mỗi ứng dụng có thể vẫn dùng hai nguồn.
3. Deployment, Service và values đã cùng nằm trong Git được một đội review: đánh giá giữ một nguồn.
4. Một database dùng chung và ba dịch vụ có lịch phát hành riêng: phân tích các Application độc lập và chủ sở hữu dữ liệu.
5. Một patch Kustomize cần sửa Deployment từ một base: chọn composition Kustomize hợp lệ, không giả định nguồn patch độc lập tự sửa nguồn trước.

Với phương án nhiều nguồn được chọn, ghi rõ vai trò từng nguồn, bộ revision, chủ sở hữu, tài nguyên tạo ra, tác động của lỗi nguồn và cách phục hồi. Một Application cần nhiều nguồn khi sự kết hợp làm rõ đầu vào của cùng đơn vị triển khai và vẫn giữ được khả năng giải thích trạng thái mong muốn từ Git tới cluster.