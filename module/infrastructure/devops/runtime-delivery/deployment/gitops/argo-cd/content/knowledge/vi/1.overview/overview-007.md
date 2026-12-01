# Phân biệt Argo CD, Argo Workflows, Argo Rollouts và Image Updater

## Mục tiêu bài học

Sau bài này, bạn có thể giao đúng trách nhiệm cho từng công cụ trong một luồng phân phối Kubernetes; nhận diện các tài nguyên như `Application`, `Workflow`, `Rollout` và `ImageUpdater`; giải thích cách chúng phối hợp từ build image đến triển khai và đánh giá bản phát hành.

Bài thuộc chương **Tổng quan** của module `DEVOPS_ARGO_CD`. Trọng tâm của module là Argo CD và GitOps; các công cụ còn lại được đặt cạnh Argo CD để làm rõ ranh giới công việc, tránh kỳ vọng sai khi thiết kế Application, tự động cập nhật image hoặc xử lý sự cố rollout.

## 1. Bốn công cụ trả lời bốn câu hỏi

| Công cụ | Câu hỏi chính | Trách nhiệm tiêu biểu |
| --- | --- | --- |
| **Argo CD** | Cluster đã khớp cấu hình triển khai mong muốn chưa? | Đọc nguồn cấu hình, render manifest, so sánh và sync |
| **Argo Workflows** | Các bước công việc cần chạy theo thứ tự và phụ thuộc nào? | Điều phối tác vụ trên Kubernetes theo steps hoặc DAG |
| **Argo Rollouts** | Chuyển từ phiên bản đang ổn định sang phiên bản mới theo chiến lược nào? | Canary, blue/green, pause, analysis và điều khiển tiến trình rollout |
| **Argo CD Image Updater** | Image nào thỏa chính sách cập nhật và phải ghi lựa chọn đó vào đâu? | Theo dõi image và cập nhật đầu vào triển khai của Application |

Bốn động từ dễ nhớ là **đối soát — thực thi — chuyển phiên bản — cập nhật tham chiếu image**. Chúng mô tả vai trò chủ đạo; một công cụ có thể gọi công cụ khác khi được cấu hình, nhưng điều đó không làm các vai trò tự động nhập thành một.

Ví dụ, đội phát triển muốn phát hành `catalog-api:1.4.2`. Các câu hỏi cần giải quyết gồm: ai chạy kiểm thử và build; ai ghi nhận image được chọn; ai đưa manifest tới cluster; ai quyết định mở dần traffic cho phiên bản mới. Có thể dùng các công cụ khác nhau cho từng bước và không bắt buộc phải cài đủ cả bốn.

## 2. Argo CD: quản lý trạng thái triển khai theo GitOps

Argo CD là công cụ continuous delivery theo khai báo cho Kubernetes. Một `Application` xác định nguồn cấu hình, revision, đích triển khai và chính sách. Argo CD so sánh manifest mong muốn với tài nguyên live, báo khác biệt và hỗ trợ đồng bộ thủ công hoặc tự động. [Tổng quan Argo CD](https://argo-cd.readthedocs.io/en/stable/).

Ví dụ minh họa Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-prod
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-prod
  syncPolicy: {}
```

Đây là cấu hình mẫu: repository cần thay bằng nguồn thật; Argo CD, CRD, quyền truy cập và namespace đích phải được chuẩn bị. Application này chưa bật automated sync.

Nếu thư mục nguồn sinh ra Deployment thì Argo CD quản lý Deployment đó. Nếu thư mục sinh ra `Rollout`, Argo CD có thể phân phối `Rollout`; controller Argo Rollouts sẽ xử lý chiến lược của nó. Application là đơn vị nối nguồn với đích, không phải tên gọi khác của Pod hay pipeline build.

Argo CD cần được biết cấu hình mong muốn. Source code mới hoặc image mới xuất hiện trong registry không tự có nghĩa Application phải đổi phiên bản. Ví dụ, Git vẫn yêu cầu image `1.4.1` thì một Application theo nguồn đó vẫn có thể `Synced` dù registry đã có `1.4.2`.

Sync status cũng cần được đọc cùng health status: cấu hình khớp chưa chứng minh mọi hành vi nghiệp vụ đều đúng. [Các khái niệm sync và health](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

## 3. Argo Workflows: chạy chuỗi công việc trên Kubernetes

Argo Workflows là workflow engine cho tác vụ chạy trên Kubernetes. Workflow có thể được mô tả bằng các bước tuần tự hoặc DAG, trong đó các node biểu diễn công việc và quan hệ phụ thuộc. Nó được dùng cho pipeline dữ liệu, xử lý song song, máy học và cả tác vụ CI. [Giới thiệu Argo Workflows](https://argo-workflows.readthedocs.io/en/latest/).

Ví dụ về đồ thị công việc của một pipeline CI:

```mermaid
flowchart LR
    C[Lấy mã nguồn] --> T[Chạy unit test]
    C --> S[Kiểm tra mã và dependency]
    T --> B[Build image]
    S --> B
    B --> P[Push image lên registry]
    P --> U[Tạo thay đổi cấu hình triển khai]
```

Workflows điều phối ai chạy trước, ai có thể chạy song song và điều kiện để bước sau được chạy. Nội dung cụ thể của từng bước vẫn phải được định nghĩa: image công cụ, command, input/output, tài khoản, quyền và nơi lưu artifact nếu cần.

Những tên tài nguyên thường gặp:

| Tài nguyên | Ý nghĩa |
| --- | --- |
| `Workflow` | Một lần thực thi workflow với trạng thái của lần chạy |
| `WorkflowTemplate` | Định nghĩa có thể tái sử dụng |
| `CronWorkflow` | Khai báo workflow cần chạy theo lịch |

Có thể hình dung một lần chạy như sau:

```text
Workflow/catalog-ci-abc123
  ├─ tests: Succeeded
  ├─ scan: Succeeded
  ├─ build: Succeeded
  └─ publish: Succeeded
```

Đó là kết quả của một đợt thực thi. Nếu vài giờ sau ai đó sửa image Deployment trực tiếp trên cluster, workflow đã kết thúc không tự trở thành vòng đối soát GitOps để sửa drift.

Workflows có thể chạy lệnh gọi API hoặc thao tác tài nguyên nếu bạn viết bước làm việc đó và cấp quyền. Trong thiết kế GitOps, một cách phối hợp là để workflow xuất bản image và tạo thay đổi Git; Argo CD đảm nhiệm việc đưa cấu hình đã chọn vào cluster. Nếu nhóm đã có hệ thống CI phù hợp, có thể giữ hệ thống đó và chỉ thêm Argo CD.

## 4. Argo Rollouts: kiểm soát cách phiên bản mới đi vào phục vụ

Argo Rollouts là controller và tập CRD bổ sung khả năng progressive delivery như canary, blue/green, phân tích kết quả và điều khiển quá trình chuyển phiên bản. Nó quản lý ReplicaSet từ `Rollout`, với Pod template và chiến lược rollout được khai báo. Có thể tích hợp ingress hoặc service mesh để điều khiển traffic. [Giới thiệu Argo Rollouts](https://argo-rollouts.readthedocs.io/en/stable/).

Phân biệt hai việc:

- Argo CD quyết định tài nguyên live có phù hợp với manifest được chọn hay chưa và thực hiện sync.
- Argo Rollouts thực thi chiến lược chuyển phiên bản của workload sau khi `Rollout` được tạo hoặc cập nhật.

Một trích đoạn chiến lược canary có thể như sau:

```yaml
# Trích riêng spec.strategy của một Rollout
strategy:
  canary:
    steps:
      - setWeight: 20
      - pause:
          duration: 1m
      - setWeight: 50
      - pause: {}
      - setWeight: 100
```

Các bước mô tả ý định tăng dần trọng số, chờ một phút, sau đó dừng ở một điểm cần được tiếp tục theo quy trình. Đây là trích đoạn, chưa phải manifest Rollout đầy đủ.

Nếu không tích hợp traffic management, trọng số được xấp xỉ thông qua số replica của các phiên bản. Không nên diễn giải `setWeight: 20` thành bảo đảm chính xác 20% mọi request trong mọi cấu hình. Khả năng điều tiết cụ thể phụ thuộc cách định tuyến và số replica. [Chiến lược Canary](https://argo-rollouts.readthedocs.io/en/stable/features/canary/).

### Analysis đánh giá điều gì?

`AnalysisTemplate` định nghĩa cách đo, tần suất và điều kiện đánh giá; `AnalysisRun` đại diện một lần phân tích. Rollouts có thể dùng kết quả để thúc đẩy hoặc dừng tiến trình theo cấu hình. [Cơ chế Analysis](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/).

Ví dụ về ý định đánh giá, chưa phải cấu hình áp dụng trực tiếp:

```text
Sau khi mở traffic canary:
  đo tỷ lệ lỗi của phiên bản mới
  chờ đủ dữ liệu theo cửa sổ quan sát
  so sánh với ngưỡng và số lần thất bại cho phép
  tiếp tục, dừng hoặc abort theo kết quả và chính sách
```

Các ngưỡng phải gắn với ứng dụng thật. Chỉ thêm controller không tự tạo metrics đúng hay quyết định được bản phát hành nào an toàn.

Argo Rollouts có thể hoạt động độc lập với Argo CD. Trong hệ thống nhiều cluster, controller Rollouts phải hiện diện tại những cluster chạy workload Rollout. [Phạm vi của Argo Rollouts](https://argo-rollouts.readthedocs.io/en/stable/best-practices/).

## 5. Image Updater: tự động chọn và ghi nhận phiên bản image

Argo CD Image Updater theo dõi các image được cấu hình và cập nhật đầu vào image của những ứng dụng do Argo CD quản lý. Nó chọn phiên bản theo chính sách; việc chọn image mới và việc thực sự sync vào cluster là các bước cần được phân biệt. [Tổng quan Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/).

Ví dụ về chính sách ở mức ý tưởng:

```text
Ứng dụng được chọn: catalog-dev
Image được theo dõi: registry.example.com/catalog-api
Dòng phiên bản cho phép: bản vá trong 1.4.x
Phương thức ghi nhận: Git write-back
Đích ghi: nguồn cấu hình mà Application thực sự đọc
```

Giả sử registry có `1.4.1`, `1.4.2` và `2.0.0`. Chính sách chỉ cho phép dòng `1.4.x` có thể chọn `1.4.2` thay vì `2.0.0`. “Mới nhất” có ý nghĩa theo chiến lược và ràng buộc đã chọn, không mặc định là tag có giá trị số lớn nhất hoặc image vừa push sau cùng.

Các chiến lược có thể xét semantic version, thời điểm build, digest hoặc cách sắp xếp tag. Với tag thay đổi nội dung như `latest`, cần hiểu chiến lược theo digest thay vì giả định tag bất biến. [Update Strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/).

### Hai hướng write-back cần phân biệt

| Hướng ghi nhận | Nơi thay đổi được lưu | Hệ quả cần hiểu |
| --- | --- | --- |
| `git` write-back | Commit vào repository cấu hình theo thiết lập | Có thay đổi được lưu trong Git để Argo CD đọc |
| `argocd` write-back | Tham số nguồn của Application trong cluster | Không tự trở thành commit; có thể bị cấu hình khai báo khác ghi đè |

Với hướng `argocd`, việc xóa rồi tạo lại Application hoặc đồng bộ lại Application từ Git có thể làm mất các cập nhật không được lưu trong nguồn đó. Hướng `git` phù hợp với yêu cầu lưu lựa chọn image trong lịch sử cấu hình; cần xác định đúng repository, nhánh và đích ghi. [Các phương thức write-back](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

Tài liệu hiện hành dùng custom resource `ImageUpdater` để chọn Application và cấu hình cập nhật. Khi đọc ví dụ cũ dựa trên annotation, cần đối chiếu với phiên bản và schema đang triển khai. [Cấu hình Application cho Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/).

Image Updater không build hoặc kiểm thử image. Image được phát hiện trong registry cũng chưa mặc nhiên được phép lên production: nhóm cần xác định ràng buộc chọn phiên bản và điểm duyệt thay đổi.

## 6. So sánh theo đầu vào, đầu ra và vòng đời

| Tiêu chí | Argo CD | Argo Workflows | Argo Rollouts | Image Updater |
| --- | --- | --- | --- | --- |
| Đầu vào chính | Nguồn manifest, revision, đích và policy | Định nghĩa công việc, tham số, artifact | Pod template, chiến lược rollout và tín hiệu phân tích | Application/image được chọn, registry, policy và write-back |
| Đầu ra tiêu biểu | Tài nguyên được sync và trạng thái Application | Lần chạy, kết quả bước, artifact | Tiến trình chuyển phiên bản và trạng thái Rollout | Tham chiếu image hoặc tham số được cập nhật |
| Tài nguyên nhận diện | `Application`, `ApplicationSet` | `Workflow`, `WorkflowTemplate`, `CronWorkflow` | `Rollout`, `AnalysisTemplate`, `AnalysisRun` | `ImageUpdater` theo tài liệu hiện hành |
| Nhịp hoạt động | Đối soát trạng thái triển khai liên tục | Mỗi lần thực thi có tiến trình và kết quả | Đối soát workload, điều khiển đợt rollout | Kiểm tra image và ghi nhận cập nhật theo cấu hình |
| Có tự build image không? | Cần công cụ build riêng | Có thể điều phối bước build do bạn định nghĩa | Cần công cụ build riêng | Cần image được xuất bản sẵn |
| Có cần Argo CD không? | Chính nó là lớp CD | Có thể hoạt động độc lập | Có thể hoạt động độc lập | Thiết kế để cập nhật ứng dụng do Argo CD quản lý |

Cùng dùng YAML và cùng chạy trên Kubernetes không có nghĩa chúng dùng chung một controller hoặc chung mọi quyền. Khi cài đặt, cần phân biệt các API/CRD, service account và cấu hình của từng thành phần.

## 7. Cách phối hợp trong một luồng phân phối

Có hai cách thường gặp để tạo thay đổi image trong Git:

1. CI tạo thay đổi cấu hình ngay sau khi build và kiểm tra thành công.
2. Image Updater theo dõi registry, chọn image hợp lệ rồi ghi thay đổi theo policy.

Nhóm cần xác định rõ bên sở hữu mỗi field. Nếu CI và Image Updater cùng sửa cùng một giá trị theo hai chính sách khác nhau, kết quả có thể xung đột hoặc liên tục đổi qua lại.

```mermaid
flowchart LR
    SRC[Git mã nguồn] --> CI[CI: Workflows hoặc hệ thống khác]
    CI --> REG[Registry có image mới]
    CI -->|Phương án CI cập nhật| GIT[Git cấu hình triển khai]
    REG --> IU[Image Updater]
    IU -->|Phương án Git write-back| GIT
    GIT --> CD[Argo CD Application]
    CD --> RO[Tài nguyên Rollout trong cluster]
    RO --> RC[Controller Argo Rollouts]
    RC --> POD[ReplicaSet và Pod]
    RC --> ROUTE[Điều khiển traffic khi có tích hợp]
    METRIC[Metrics và hệ thống phân tích] --> RC
```

Hai mũi tên cập nhật Git biểu diễn lựa chọn thiết kế, không yêu cầu phải bật cả hai. Với workload dùng Deployment thông thường, phần sau Argo CD được xử lý bằng controller Deployment của Kubernetes; không cần thêm Rollouts chỉ để có GitOps.

Nếu Image Updater ghi vào nhánh chưa được Application theo dõi, thay đổi chưa trở thành trạng thái đích của Application đó. Nếu Application dùng manual sync, commit image mới có thể tạo `OutOfSync` và chờ sync. Những điểm này cần được tính vào quy trình phát hành.

## 8. Ví dụ phát hành `catalog-api:1.4.2`

Giả sử production đang chạy ổn định `1.4.1`, Application lấy cấu hình từ Git, còn workload được khai báo bằng `Rollout`.

1. Nhà phát triển merge mã nguồn mới.
2. Workflows hoặc CI hiện có chạy kiểm thử, build và xuất bản `1.4.2`.
3. CI hoặc Image Updater tạo thay đổi lựa chọn image theo trách nhiệm đã thống nhất.
4. Thay đổi cấu hình được duyệt theo quy trình của môi trường rồi đi vào revision Argo CD theo dõi.
5. Argo CD render manifest, thấy Pod template của Rollout thay đổi và thực hiện sync theo policy.
6. Argo Rollouts tạo ReplicaSet mới, đi qua các bước canary và sử dụng phân tích nếu được khai báo.
7. Nhóm quan sát cả trạng thái Argo CD, Rollout và tín hiệu dịch vụ để quyết định kết quả phát hành.

Những mốc sau là các kết quả khác nhau:

```text
Workflow succeeded     → Các bước được định nghĩa của lần chạy đã thành công
Image update recorded  → Lựa chọn image đã được ghi ở nơi cấu hình
Application synced     → Tài nguyên được so sánh đã khớp trạng thái đích
Rollout completed      → Tiến trình rollout đã hoàn tất theo chiến lược
Dịch vụ đạt mục tiêu   → Các tín hiệu nghiệp vụ/vận hành đáp ứng yêu cầu
```

Một mốc không chứng minh toàn bộ các mốc sau. Ví dụ, pipeline thành công không chứng minh rollout đã hoàn tất; Application `Synced` không có nghĩa canary đã được promote hoặc hệ thống không có lỗi nghiệp vụ.

## 9. Rollback có nghĩa khác nhau ở từng tầng

| Tình huống | Hành động cần suy nghĩ | Công cụ liên quan |
| --- | --- | --- |
| Pipeline build hoặc test thất bại | Điều tra bước lỗi, sửa hoặc chạy lại theo thiết kế | Workflows/CI |
| Git đang chọn sai image | Hoàn tác hoặc cập nhật cấu hình được quản lý | Git và Argo CD |
| Canary cho thấy tín hiệu xấu | Dừng/abort tiến trình và bảo vệ phiên bản ổn định theo policy | Rollouts |
| Image Updater liên tục chọn lại bản lỗi | Điều chỉnh ràng buộc hoặc cơ chế chọn image | Image Updater và quy trình cấu hình |

Rollback cấu hình Git và abort một rollout không phải cùng thao tác. Rollouts không tự ghi lại lựa chọn image trong Git; nó điều khiển trạng thái rollout trong cluster. Cần cập nhật nguồn mong muốn theo quyết định khôi phục để hệ thống lưu đúng ý định phát hành. [FAQ về tích hợp Argo Rollouts và Argo CD](https://argo-rollouts.readthedocs.io/en/stable/FAQ/).

Argo CD cũng có thao tác rollback theo lịch sử ứng dụng, với giới hạn khi automated sync đang bật. Khi dùng trong sự cố, phải phối hợp chính sách sync và nguồn cấu hình. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Khôi phục image hoặc traffic không tự đảo ngược dữ liệu đã ghi hay database migration. Nếu phiên bản cũ không tương thích với schema mới, vấn đề cần được giải quyết ở thiết kế ứng dụng và quy trình dữ liệu.

## 10. Chọn công cụ theo nhu cầu thực tế

| Nhu cầu | Điểm bắt đầu phù hợp |
| --- | --- |
| Review cấu hình trong Git, hiển thị drift và triển khai vào cluster | Argo CD |
| Chạy nhiều tác vụ container có phụ thuộc hoặc xử lý song song | Argo Workflows |
| Phát hành từng phần với pause và đánh giá tín hiệu trước khi mở rộng | Argo Rollouts |
| Tự chọn image đủ điều kiện và cập nhật đầu vào Application | Image Updater |
| Đã có CI ổn định, chỉ cần GitOps CD | Có thể thêm Argo CD và giữ CI hiện có |
| Chỉ cần rolling update cơ bản của Deployment | Có thể dùng Argo CD cùng Deployment, rồi đánh giá nhu cầu Rollouts sau |

Bắt đầu từ trách nhiệm còn thiếu. Cài thêm công cụ đồng nghĩa thêm controller, quyền, cấu hình và tín hiệu cần vận hành. Một hệ thống nhỏ vẫn có thể dùng GitOps đầy đủ mà không cần một workflow engine hoặc progressive delivery cho mọi workload.

## 11. Xác định tầng cần điều tra khi có sự cố

| Triệu chứng | Câu hỏi nên đặt trước |
| --- | --- |
| Không có image mới trong registry | Workflow/CI đã chạy và publish thành công chưa? |
| Registry có image nhưng cấu hình vẫn cũ | CI hoặc Image Updater có trách nhiệm cập nhật không, image có qua bộ lọc không? |
| Git đã đổi nhưng Application không có thay đổi mong muốn | Có đúng repository, revision, path và tham số không? |
| Manifest đã đổi nhưng chưa được áp dụng | Sync policy, điều kiện cho phép sync và kết quả operation là gì? |
| Application đã sync nhưng canary đứng ở một bước | Rollout có pause, analysis chưa đạt hoặc lỗi điều khiển nào không? |
| Lệnh abort giữ traffic ổn định nhưng Git vẫn ghi image lỗi | Quyết định khôi phục đã được ghi vào nguồn quản lý chưa? |

Ngoài trạng thái công cụ, cần kiểm tra sự kiện và logs Kubernetes. Pod không tải được image hoặc không sẵn sàng có thể làm rollout dừng, dù bản thân bước cập nhật Git đã thành công.

## 12. Bài tập phân vai

Với mỗi yêu cầu sau, hãy chọn thành phần chịu trách nhiệm chính:

1. Thực hiện ba bài kiểm thử song song rồi build nếu tất cả thành công.
2. Phát hiện Deployment live có image khác manifest được chấp thuận.
3. Chọn bản vá mới trong dòng `1.4.x` và lưu lựa chọn vào Git.
4. Mở dần traffic cho phiên bản mới, dừng khi phân tích thất bại.
5. Đưa manifest Rollout đã thay đổi từ Git vào cluster.
6. Quyết định một phiên bản có được phép vào production sau review hay không.

Gợi ý: Workflows xử lý đồ thị công việc; Argo CD phát hiện khác biệt và phân phối manifest; Image Updater thực hiện chọn và ghi nhận image; Rollouts điều khiển tiến trình phát hành. Quyền chấp thuận production thuộc quy trình và chính sách của nhóm, được thực thi qua các điểm kiểm soát thích hợp.

Khi thiết kế một luồng triển khai, hãy ghi rõ **ai chạy công việc, ai chọn image, ai quản lý trạng thái khai báo và ai điều khiển chuyển phiên bản**. Sự phân vai này giúp dùng Argo CD đúng mục đích và phối hợp các công cụ còn lại khi nhu cầu xuất hiện.