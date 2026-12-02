# Argo CD là gì và vai trò trong triển khai Kubernetes theo GitOps

## Mục tiêu bài học

Sau bài học này, bạn có thể giải thích vị trí của Argo CD trong luồng phân phối ứng dụng Kubernetes; phân biệt trạng thái mong muốn, trạng thái thực tế, đồng bộ và sức khỏe; đọc cấu hình `Application` đơn giản; nhận diện trách nhiệm của Git, CI, Argo CD và các controller Kubernetes.

Bài thuộc chương **Tổng quan** của module `DEVOPS_ARGO_CD`. Trọng tâm là mô hình vận hành để học tiếp Application, ApplicationSet, Helm/Kustomize, phân quyền, drift, rollback và xử lý sự cố.

## 1. Từ lệnh triển khai đến trạng thái được quản lý

Giả sử nhóm phát triển vận hành dịch vụ `catalog-api`. Pipeline xây dựng image mới rồi chạy lệnh triển khai lên cluster. Lệnh thành công cho biết thao tác vừa được chấp nhận, nhưng chưa trả lời những câu hỏi sau:

- Cluster hiện đang chạy cấu hình tương ứng với thay đổi nào đã được duyệt?
- Ai đã sửa số replica hoặc image trực tiếp sau lần triển khai?
- Khi cluster và cấu hình đã duyệt khác nhau, hệ thống có phát hiện và xử lý không?
- Làm thế nào tái tạo cùng cấu hình ở một cluster khác?

Argo CD là công cụ **continuous delivery theo GitOps cho Kubernetes**, hoạt động dựa trên cấu hình khai báo. Nó theo dõi nguồn cấu hình, so sánh tài nguyên thực tế và cung cấp cơ chế đưa ứng dụng về trạng thái mong muốn. Git lưu ý định đã được kiểm soát phiên bản; Argo CD nối ý định đó với Kubernetes. [Tài liệu tổng quan Argo CD](https://argo-cd.readthedocs.io/en/stable/).

Điểm thay đổi trong cách làm việc là: một bản phát hành trở thành thay đổi cấu hình có thể review và truy vết. Ví dụ, pull request đổi image của `catalog-api` từ bản `1.4.1` sang `1.4.2`; sau khi được merge, Argo CD dùng cấu hình mới làm đích đối soát cho môi trường tương ứng.

## 2. GitOps và ý nghĩa của nguồn trạng thái mong muốn

OpenGitOps mô tả bốn nguyên tắc: trạng thái được khai báo; được lưu với lịch sử phiên bản và tính bất biến; agent tự lấy khai báo; trạng thái thực tế được quan sát và đối soát liên tục. [Các nguyên tắc OpenGitOps](https://opengitops.dev/).

| Nguyên tắc | Áp dụng vào ví dụ `catalog-api` |
| --- | --- |
| Khai báo | Manifest mô tả Deployment, Service, image và số replica cần có |
| Phiên bản và bất biến | Mỗi commit xác định một phiên bản cấu hình để kiểm tra lại |
| Agent tự lấy | Argo CD đọc nguồn cấu hình đã đăng ký |
| Đối soát liên tục | Hệ thống liên tục so sánh tài nguyên với cấu hình đích |

Trong phạm vi bài này, Git là nơi lưu cấu hình triển khai được chấp thuận. Source code ứng dụng và cấu hình triển khai có thể cùng hoặc khác repository. Image được lưu ở container registry; Git thường chỉ lưu tham chiếu tới image. Secret cần cách quản lý riêng, chẳng hạn lưu tham chiếu đến hệ thống bí mật hoặc dữ liệu đã mã hóa phù hợp; không đưa thông tin xác thực dạng rõ vào repository.

Một commit chỉ giúp tái tạo cấu hình nếu các đầu vào còn lại cũng xác định được. Ví dụ, manifest dùng tag `latest` có thể trỏ tới nội dung image khác vào ngày mai dù Git không đổi. Trong thực tế nên chọn digest hoặc chính sách tag bất biến, đồng thời kiểm soát phiên bản chart và các đầu vào render.

Câu “Git là nguồn sự thật” là quy ước vận hành cho trạng thái mong muốn. Kubernetes vẫn giữ trạng thái thực tế và các trường do controller tạo ra. Git không cần chứa Pod được Deployment sinh ra hay toàn bộ trường `status` của tài nguyên.

## 3. Argo CD đứng ở đâu trong chuỗi phân phối?

```mermaid
flowchart LR
    DEV[Nhà phát triển] --> SRC[Git mã nguồn]
    SRC --> CI[CI: kiểm thử và build]
    CI --> REG[Container registry]
    CI --> PR[PR cập nhật cấu hình triển khai]
    PR --> CFG[Git cấu hình đã duyệt]
    CFG -->|Đọc revision và render| ARGO[Argo CD]
    ARGO -->|Đối soát và đồng bộ| API[Kubernetes API]
    API --> CTRL[Controller Kubernetes]
    CTRL --> POD[Pod ứng dụng]
    REG -->|Kubelet tải image| POD
    API -->|Trạng thái thực tế| ARGO
```

Sơ đồ biểu diễn luồng logic. Argo CD có thể chạy trong cluster đích hoặc một cluster quản lý và kết nối tới nhiều cluster đã đăng ký. Mô hình pull ở đây nói đến việc agent lấy cấu hình từ nguồn; không có nghĩa mọi thành phần bắt buộc cùng nằm trong cluster ứng dụng.

| Thành phần | Trách nhiệm chính trong ví dụ |
| --- | --- |
| Git mã nguồn | Lưu mã ứng dụng và lịch sử thay đổi |
| CI | Kiểm thử, build, quét và xuất bản image; có thể tạo PR cập nhật cấu hình |
| Git cấu hình | Lưu phiên bản image và cấu hình được chọn cho từng môi trường |
| Argo CD | Render cấu hình, so sánh, hiển thị khác biệt và điều phối đồng bộ |
| Kubernetes | Tiếp nhận tài nguyên; các controller và kubelet thực hiện vận hành workload |
| Hệ thống quan sát | Đo latency, tỷ lệ lỗi, hành vi nghiệp vụ và các tín hiệu vận hành |

Với auto-sync, CI có thể kết thúc phần triển khai bằng việc cập nhật Git, không cần trực tiếp gọi API Argo CD để yêu cầu triển khai. Quyền tạo PR và merge vào repository cấu hình vẫn phải được quản lý. [Tích hợp với đồng bộ tự động](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Argo CD không tự build image khi source code thay đổi. Một pipeline build thành công cũng chưa làm cluster đổi phiên bản nếu cấu hình mà Application theo dõi vẫn tham chiếu image cũ.

## 4. Mô hình đối soát: desired, live, diff và sync

Hãy xét cấu hình mong muốn sau:

```yaml
# Trích đoạn Deployment trong Git
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: catalog-api
          image: registry.example.com/catalog-api:1.4.2
```

Giả sử cluster đang có Deployment với `replicas: 2` và image `1.4.1`. Có hai khác biệt cần xử lý: số replica và phiên bản image.

| Khái niệm | Ý nghĩa |
| --- | --- |
| Desired/target state | Trạng thái đích được tạo từ nguồn cấu hình của Application |
| Live state | Tài nguyên hiện đang tồn tại trong Kubernetes |
| Diff | Khác biệt mà quá trình so sánh phát hiện |
| Refresh | Cập nhật phép so sánh để biết trạng thái hiện tại |
| Sync | Thao tác đưa tài nguyên về trạng thái đích |
| Reconciliation | Vòng lặp quan sát, so sánh và xử lý theo chính sách |

Đây là các khái niệm nền tảng trong [Core Concepts của Argo CD](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

Vòng lặp có thể được hình dung như sau:

1. Xác định revision nguồn mà Application đang theo dõi.
2. Tạo manifest mong muốn, trực tiếp từ YAML hoặc qua công cụ render.
3. Đọc tài nguyên thực tế từ cluster.
4. So sánh và cập nhật trạng thái.
5. Nếu có yêu cầu hoặc chính sách cho phép, thực hiện sync.
6. Quan sát lại kết quả và tiếp tục đối soát.

Một thao tác refresh chỉ giúp biết khác biệt mới nhất; nó không đồng nghĩa đã triển khai. Sync có thể được người vận hành kích hoạt hoặc tự động hóa. Đồng bộ còn có thể thất bại vì thiếu quyền, manifest không hợp lệ hoặc API Kubernetes không truy cập được.

Ví dụ về drift: một người chạy lệnh scale Deployment trực tiếp từ ba lên năm replica. Nếu Git vẫn yêu cầu ba và trường này thuộc phạm vi so sánh, Argo CD có thể phát hiện chênh lệch. Việc có tự sửa lại hay không phụ thuộc chính sách. Với HPA, nhóm phải xác định rõ bên nào sở hữu `replicas` và cấu hình so sánh thích hợp, tránh hai controller liên tục ghi đè nhau.

## 5. Đọc đúng Sync status và Health status

Argo CD cung cấp thông tin về mức độ khớp cấu hình và sức khỏe tài nguyên. Hai tín hiệu trả lời hai câu hỏi riêng:

- **Sync status:** tài nguyên được so sánh có khớp với trạng thái đích không?
- **Health status:** tài nguyên đã đạt trạng thái sẵn sàng theo đánh giá sức khỏe chưa?

| Tình huống | Cách hiểu |
| --- | --- |
| `Synced` và `Healthy` | Cấu hình khớp và các kiểm tra sức khỏe đang đạt |
| `Synced` nhưng `Progressing` | Cấu hình đã áp dụng nhưng workload có thể còn đang rollout |
| `Synced` nhưng `Degraded` | Khai báo có thể đã áp dụng đúng, song tài nguyên đang gặp vấn đề |
| `OutOfSync` nhưng `Healthy` | Bản hiện tại có thể vẫn chạy ổn trong khi khác cấu hình đích |

Các nhãn và cách đánh giá cụ thể phụ thuộc loại tài nguyên và cấu hình health check. [Khái niệm trạng thái trong Argo CD](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

Ví dụ, Git đã đổi image sang `1.4.2` nhưng chưa sync: ứng dụng cũ `1.4.1` vẫn trả request bình thường, trong khi cấu hình bị đánh dấu lệch. Ngược lại, manifest đã được áp dụng nhưng Pod không thể tải image: việc khai báo đúng image chưa bảo đảm tiến trình khởi động thành công.

Ngay cả `Healthy` cũng không chứng minh mọi nghiệp vụ đều đúng. Một Deployment có thể sẵn sàng nhưng API tính sai giá. Cần kiểm thử sau triển khai, metrics, logs, traces và các kiểm tra gắn với mục tiêu dịch vụ.

## 6. Application: đơn vị khai báo triển khai

`Application` là custom resource của Argo CD, mô tả một nhóm tài nguyên Kubernetes từ nguồn cấu hình tới môi trường đích. Các trường cần đọc trước tiên là project, source, revision, path, destination và sync policy. [Tham chiếu Application](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ minh họa sau giả định Argo CD đã được cài trong namespace `argocd`, repository ví dụ đã được thay bằng repository thật và namespace đích `catalog-dev` đã tồn tại:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-dev
  syncPolicy: {}
```

Cách đọc cấu hình:

- `metadata.namespace` là nơi đặt đối tượng Application, khác với namespace workload.
- `source` yêu cầu đọc thư mục `environments/dev` tại nhánh `main` của repository.
- `destination.server` ở ví dụ chỉ Kubernetes API của cluster nơi Argo CD đang chạy.
- `destination.namespace` chọn namespace đích cho tài nguyên có namespace khi manifest không chỉ định namespace riêng.
- `syncPolicy: {}` chưa bật automated sync. Người vận hành kiểm tra diff và yêu cầu sync theo quy trình.

`default` giúp ví dụ ngắn gọn; trong hệ thống nhiều nhóm nên tạo project với giới hạn nguồn và đích rõ ràng. Các quyền trên cluster, kết nối Git và sự tồn tại của thư mục nguồn là điều kiện bên ngoài manifest này.

Theo dõi `main` nghĩa là trạng thái đích có thể thay đổi khi nhánh có commit mới. Pin tới commit giúp xác định một revision cụ thể; muốn chuyển bản phát hành tiếp theo phải cập nhật revision hoặc đầu vào cấu hình tương ứng. `targetRevision` mô tả phiên bản của nguồn cấu hình, không tự đồng nghĩa với tag image của ứng dụng.

Một Application có thể gồm Deployment, Service, ConfigMap và các tài nguyên liên quan. Nó không bắt buộc tương ứng với một Pod, cũng không nhất thiết đại diện cho toàn bộ sản phẩm.

## 7. Các thành phần chính cần biết

| Thành phần | Vai trò |
| --- | --- |
| API server | Phục vụ UI/CLI/API, xác thực, phân quyền và tiếp nhận yêu cầu vận hành |
| Repository server | Truy cập và cache nguồn; tạo manifest từ revision, path và tham số |
| Application controller | Theo dõi Application, so sánh với cluster và thực hiện điều phối đồng bộ |

Đây là phân chia trách nhiệm ở mức tổng quan theo [kiến trúc Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Khi gặp sự cố, phân chia này giúp đặt câu hỏi đúng. Không tạo được manifest thì kiểm tra source và bước render. Tạo manifest được nhưng không ghi lên cluster thì kiểm tra kết nối và quyền. Ghi thành công nhưng workload không sẵn sàng thì tiếp tục điều tra tài nguyên Kubernetes và ứng dụng.

UI là cửa sổ quan sát và thao tác. Vòng đối soát do controller đảm nhiệm; đóng trình duyệt không dừng quản lý Application.

## 8. ApplicationSet, Helm/Kustomize và AppProject bổ sung điều gì?

### ApplicationSet: quản lý nhiều Application từ khuôn mẫu

Khi có nhiều môi trường hoặc cluster, sao chép thủ công hàng chục Application dễ tạo sai khác. `ApplicationSet` kết hợp generator và template để tạo, cập nhật tập Application. Application controller tiếp tục quản lý workload của từng Application. [Giới thiệu ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

Ví dụ, một khuôn mẫu có thể tạo `catalog-dev`, `catalog-staging` và `catalog-prod` từ danh sách môi trường. Cần thay đổi cấu hình ở nguồn quản lý thích hợp; chỉnh trực tiếp một Application được sinh có thể bị controller ApplicationSet ghi lại.

### Helm và Kustomize: tạo manifest mong muốn

Helm và Kustomize giúp tổ chức hoặc biến đổi cấu hình. Sau bước tạo manifest, Argo CD mới có đầu vào để đối soát. Với tích hợp Helm, Argo CD sử dụng Helm để render chart, còn vòng đời triển khai do Argo CD quản lý. Không nên mặc định rằng mọi thao tác sẽ hiện như một Helm release được cài bằng `helm install`. [Tích hợp Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Chẳng hạn, `values-dev.yaml` và `values-prod.yaml` có thể chọn tài nguyên khác nhau; Kustomize có thể dùng base chung và overlay theo môi trường. Nhóm cần review kết quả manifest, vì cấu hình đầu vào ngắn gọn vẫn có thể sinh nhiều tài nguyên quan trọng.

### AppProject: giới hạn phạm vi triển khai

`AppProject` nhóm các Application và có thể giới hạn repository nguồn, cluster/namespace đích, loại tài nguyên và quyền thao tác ứng dụng. [Tài liệu Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Ví dụ, nhóm phụ trách catalog chỉ cần triển khai vào namespace của mình từ repository được tin cậy. Chính sách trên Git, quyền trong Argo CD và Kubernetes RBAC phải phối hợp; quyền merge cấu hình triển khai có thể tác động tới tài nguyên mà Argo CD được phép tạo.

## 9. Tự động hóa phải đi cùng chính sách rõ ràng

Ba lựa chọn thường gặp cần được hiểu riêng:

| Lựa chọn | Ý nghĩa |
| --- | --- |
| Automated sync | Cho phép tự đồng bộ khi có thay đổi thuộc điều kiện chính sách |
| `selfHeal` | Cho phép tự sửa chênh lệch do thay đổi live state |
| `prune` | Cho phép xóa tài nguyên do Application quản lý khi không còn trong trạng thái đích |

Bật auto-sync không mặc định bật cả self-heal và prune. Đặc biệt, xóa YAML khỏi Git không đồng nghĩa tài nguyên sẽ tự bị xóa nếu chưa có chính sách prune thích hợp. Cần xem diff và tác động của thay đổi. [Chính sách automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Trong môi trường học tập, có thể bắt đầu với manual sync để thấy rõ quan hệ giữa commit, diff và thay đổi thực tế. Khi bật tự động, cần thống nhất cách duyệt PR, quản lý các field do controller khác sở hữu và quy trình can thiệp khẩn cấp.

Nếu vừa sửa nóng trên cluster vừa để cơ chế tự sửa hoạt động, cấu hình sửa nóng có thể nhanh chóng bị thay lại. Cách xử lý bền vững là đưa thay đổi hợp lệ về nguồn cấu hình được quản lý và xác định rõ thời điểm khôi phục tự động hóa.

## 10. Một bản phát hành và một lần khôi phục nhìn từ GitOps

Với `catalog-api`, nhóm có thể thực hiện luồng sau:

1. CI kiểm thử, build và xuất bản image `1.4.2`.
2. Một PR cập nhật cấu hình môi trường dev để tham chiếu image mới.
3. Người review kiểm tra thay đổi; PR được merge.
4. Argo CD đọc revision mới, tạo manifest và phát hiện khác biệt.
5. Application được sync thủ công hoặc tự động theo chính sách.
6. Nhóm kiểm tra rollout, health và tín hiệu dịch vụ trước khi quảng bá cùng image sang môi trường tiếp theo.

Nếu bản `1.4.2` gây lỗi, nhóm có thể tạo commit hoàn tác cấu hình về phiên bản phù hợp rồi đồng bộ lại. Đây là cách giữ quyết định khôi phục trong lịch sử Git. Hoàn tác cấu hình cần được đánh giá cùng khả năng tương thích dữ liệu; thay image cũ không tự đảo ngược database migration hoặc dữ liệu người dùng đã thay đổi.

Argo CD có thao tác rollback theo lịch sử triển khai, nhưng tài liệu quy định không thực hiện rollback khi automated sync đang bật. Nếu cần dùng cơ chế này trong sự cố, phải điều phối chính sách và cập nhật lại nguồn mong muốn để lần đối soát sau không đưa hệ thống về bản lỗi. [Giới hạn rollback khi auto-sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Nâng cấp ứng dụng được quản lý và nâng cấp chính Argo CD là hai công việc riêng. Bài này mô tả luồng ứng dụng; nâng cấp bộ điều khiển cần kiểm tra tương thích, cấu hình và hướng dẫn phiên bản tương ứng.

## 11. Khi nào mô hình này có ích?

Argo CD đặc biệt hữu ích khi nhóm cần biết môi trường nào đang chạy revision cấu hình nào, cần review thay đổi triển khai, phát hiện cấu hình trôi dạt hoặc chuẩn hóa cách phân phối trên nhiều cluster.

Đổi lại, nhóm cần đầu tư vào cấu trúc repository, quyền truy cập, tính xác định của manifest và khả năng quan sát. Một thay đổi Git được merge nhầm có thể được tự động triển khai rất nhanh; automation làm cho quy trình duyệt và giới hạn phạm vi càng có giá trị.

Các giới hạn cần ghi nhớ:

- Tài nguyên nằm ngoài phạm vi quản lý và so sánh của Application không tự trở thành tài nguyên được Argo CD kiểm soát.
- Git lưu cấu hình không thay thế sao lưu dữ liệu ứng dụng.
- Sync thành công không thay thế kiểm thử nghiệp vụ và giám sát.
- Triển khai canary hoặc blue/green cần thiết kế rollout, đo lường và có thể phối hợp công cụ chuyên biệt.

## 12. Bài tập tư duy

Giả sử Git khai báo ba replica với image `1.4.2`, cluster đang có năm replica với image `1.4.1`, Application chưa bật auto-sync.

1. Chỉ refresh Application có làm image thay đổi không?
2. Cluster vẫn phục vụ request tốt có chứng minh Application đã Synced không?
3. Nếu sync thành công nhưng Pod không tải được image, cần kiểm tra tầng nào tiếp theo?
4. Nếu cần giữ năm replica lâu dài, nên ghi nhận quyết định ở đâu?
5. Khi nào cấu hình HPA làm câu trả lời về số replica cần thêm điều kiện?

Gợi ý: refresh cập nhật phép so sánh; health và sync phản ánh hai khía cạnh; lỗi tải image cần kiểm tra sự kiện Pod, tham chiếu image và quyền truy cập registry; thay đổi mong muốn cần được ghi vào nguồn quản lý thích hợp; với HPA phải xác định rõ quyền sở hữu field và chính sách so sánh.

Sau bài này, bạn cần giải thích được luồng **thay đổi được duyệt trong Git → tạo manifest → so sánh với cluster → sync theo chính sách → quan sát kết quả**. Đây là nền tảng để đọc đúng trạng thái Argo CD và thiết kế các bài thực hành vận hành tiếp theo.