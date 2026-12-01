# Thay manifest trong Git rồi quan sát trạng thái OutOfSync

## Mục tiêu bài học

Sau bài này, bạn có thể tạo một thay đổi có ý nghĩa trong nguồn Git, quan sát Application chuyển từ `Synced` sang `OutOfSync`, đọc diff giữa desired/live và giải thích vì sao commit mới chưa đồng nghĩa tài nguyên trong cluster đã đổi.

Bài thuộc chương **Ứng dụng đầu tiên** của module `DEVOPS_ARGO_CD`. Bài thực hành tập trung vào bước **phát hiện khác biệt**. Để thấy rõ bước này, Application lab sử dụng manual sync và không có automation khác đồng bộ thay bạn trong lúc quan sát.

## 1. Kết quả cần tạo ra

Giả sử ứng dụng demo đang có một replica và nguồn Git cũng khai báo một replica. Bạn đổi Git thành hai replica, đưa thay đổi vào nhánh Application theo dõi, rồi chỉ cập nhật phép so sánh.

| Thời điểm | Desired từ Git | Live trong cluster | Sync status kỳ vọng |
| --- | --- | --- | --- |
| Trước thay đổi | Một replica | Một replica | `Synced` |
| Sau khi sửa local, chưa đưa lên nguồn được theo dõi | Vẫn là phiên bản remote cũ | Một replica | Có thể vẫn `Synced` |
| Sau khi Git có thay đổi và Argo CD đã so sánh | Hai replica | Một replica | `OutOfSync` |
| Sau một lần sync thành công, nếu thực hiện tiếp | Hai replica | Hai replica | Trở về `Synced` khi không còn khác biệt |

`OutOfSync` cho biết tài nguyên không khớp trạng thái đích theo phép so sánh của Argo CD. Nó không tự có nghĩa ứng dụng đã hỏng. Sync status và health là những tín hiệu riêng. [Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

```mermaid
flowchart LR
    A[Git và cluster cùng một replica] --> B[Sửa Git thành hai replica]
    B --> C[Commit và đưa vào revision được theo dõi]
    C --> D[Argo CD refresh và render]
    D --> E[Desired hai, live một]
    E --> F[OutOfSync và diff]
    F --> G[Quan sát trước khi yêu cầu sync]
```

## 2. Chuẩn bị lab có thể kiểm soát

Ví dụ dùng các tên sau:

```text
Application: demo-gitops
Namespace chứa Application: argocd
Cluster/context lab: kind-argocd-lab
Namespace workload: demo-app
Deployment: demo-web
Git branch theo dõi: main
Source path: manifests/demo
File cần sửa: manifests/demo/deployment.yaml
```

Các tên dùng để minh họa một repository lab của bạn. Nếu đang dùng guestbook hoặc ứng dụng khác, thay đồng bộ Application, namespace, tên Deployment, nhánh và file theo cấu hình thực tế.

Điều kiện đầu vào:

- Argo CD và đường UI/CLI đang hoạt động.
- Application đã tồn tại, đã triển khai và đang khớp nguồn ban đầu.
- Bạn có quyền tạo thay đổi trong repository lab hoặc fork mà Application thực sự đọc.
- Source chứa manifest Deployment có field `spec.replicas` rõ ràng.
- Không có HPA hoặc controller khác đang sở hữu field replicas của Deployment này.
- Không có ignore rule làm phép so sánh bỏ qua replicas.
- Automated sync chưa bật và không có hệ thống khác tự yêu cầu sync trong lúc làm bài.

Nếu Application vẫn trỏ tới repository mẫu mà bạn không có quyền sửa, tạo nguồn lab có quyền ghi và cấu hình Application dùng nguồn đó trước. Thay đổi trong một fork khác không ảnh hưởng Application vẫn theo repository gốc.

## 3. Xác minh nguồn và sync policy trước khi sửa

Đọc thông tin Application:

```bash
argocd app get demo-gitops
kubectl --context kind-argocd-lab -n argocd get application demo-gitops -o yaml
```

Đối chiếu source mong muốn, chẳng hạn:

```yaml
spec:
  source:
    repoURL: https://git.example.com/learning/demo-deploy.git
    targetRevision: main
    path: manifests/demo
  destination:
    server: https://kubernetes.default.svc
    namespace: demo-app
  syncPolicy: {}
```

Đây là trích đoạn minh họa. URL cần là repository thật của lab. `syncPolicy: {}` không bật automated sync.

Nếu Application đang dùng auto-sync, Git thay đổi có thể được đồng bộ rất nhanh, khiến cửa sổ `OutOfSync` quá ngắn để quan sát. Chỉ tắt `selfHeal` không đủ cho mục tiêu này: auto-sync vẫn có thể triển khai thay đổi từ Git. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Thiết lập manual sync ở đúng nguồn quản lý Application. Nếu Application được ApplicationSet sinh, sửa trực tiếp policy ở Application con có thể bị ghi lại theo template. Cần điều phối ở lớp sở hữu cấu hình, không liên tục chỉnh lại trên UI.

Kiểm tra chưa có sync operation khác đang chạy. Bài học giả định bạn quan sát một thay đổi độc lập để giải thích được nguyên nhân.

## 4. Ghi nhận trạng thái ban đầu

Cập nhật thông tin và đọc live Deployment:

```bash
argocd app get demo-gitops --refresh
kubectl --context kind-argocd-lab -n demo-app get deployment demo-web
kubectl --context kind-argocd-lab -n demo-app get deployment demo-web -o jsonpath='{.spec.replicas}'
```

Kết quả `spec.replicas` kỳ vọng là `1` cho ví dụ này. `get deployment` còn thể hiện tình trạng Ready/Available; hãy ghi nhận cả cấu hình và tình trạng phục vụ.

Xem diff ban đầu:

```bash
argocd app diff demo-gitops
```

Nếu đã có khác biệt không liên quan, hãy xác định và xử lý trước hoặc chọn một Application lab sạch hơn. Nếu không có trạng thái nền rõ ràng, bạn khó chứng minh khác biệt sau đó do chính commit của bài học tạo ra.

Một bản ghi ban đầu có thể là:

```text
Revision đã quan sát: commit A
Sync: Synced
Health: Healthy theo kiểm tra hiện tại
Deployment.spec.replicas: 1
Thay đổi đang chờ: không có
```

Đây là ví dụ kết quả cần thu thập, không phải output bảo đảm cho mọi hệ thống.

## 5. Đổi đúng một field trong manifest local

Trong clone repository lab, kiểm tra nhánh và trạng thái:

```bash
git status --short
git branch --show-current
git log -1 --oneline
```

Làm việc trên nhánh phù hợp với quy trình của repository. Giữ các thay đổi ngoài bài tách khỏi commit này.

Mở file `manifests/demo/deployment.yaml` và chỉ đổi `spec.replicas` từ `1` sang `2`. Không thay toàn bộ Deployment bằng một trích đoạn thiếu selector hoặc Pod template.

Diff mong muốn:

```diff
 spec:
-  replicas: 1
+  replicas: 2
```

Kiểm tra file và các lỗi định dạng dễ thấy:

```bash
git diff -- manifests/demo/deployment.yaml
git diff --check
```

Mục đích của thay đổi replicas là tạo khác biệt rõ ràng, dễ đọc và không yêu cầu một image mới. Đừng dùng việc sửa comment hoặc đổi khoảng trắng để kỳ vọng `OutOfSync`: nếu kết quả manifest không đổi, trạng thái đích vẫn có thể giữ nguyên.

Nếu source dùng Helm hoặc Kustomize, phải sửa đầu vào có hiệu lực ở kết quả render. Chẳng hạn, base đổi replicas thành hai nhưng overlay vẫn đặt một thì desired cuối cùng chưa chắc thay đổi.

## 6. Đưa thay đổi vào đúng revision được Application theo dõi

Với repository lab cho phép làm trực tiếp trên nhánh `main`, có thể thực hiện:

```bash
git add manifests/demo/deployment.yaml
git commit -m "Scale demo-web to two replicas for OutOfSync lab"
git push origin main
```

Các lệnh này giả định bạn thực sự đang commit trên `main` và remote `origin` là nguồn lab phù hợp. Nếu repository dùng pull request, tạo thay đổi trên nhánh làm việc, hoàn tất review rồi merge vào nhánh được Application theo dõi.

Điểm cần kiểm tra là **commit đã nằm trong revision nguồn của Application**. Chỉ tạo commit local chưa đủ; push nhánh feature cũng chưa đủ nếu Application vẫn đọc `main`.

Có thể ghi lại commit và đối chiếu remote:

```bash
git rev-parse HEAD
git ls-remote origin refs/heads/main
```

Nếu quy trình PR tạo merge commit khác, revision trên remote có thể khác SHA commit làm việc. Hãy đối chiếu nội dung và quan hệ commit theo kết quả merge thực tế.

Nếu Application pin commit A, push commit B vào main không tự thay `targetRevision` từ A sang B. Khi đó cần cập nhật revision theo quy trình hoặc dùng một Application lab theo nhánh để thực hiện bài này. [Chiến lược theo dõi revision](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

## 7. Để Argo CD phát hiện thay đổi rồi refresh khi cần

Argo CD có thể phát hiện thay đổi nguồn qua cơ chế kiểm tra định kỳ hoặc webhook tùy cấu hình. Không cần giả định thay đổi sẽ xuất hiện tức thì sau `git push`.

Tài liệu mô tả chu kỳ polling cùng jitter có thể được cấu hình; vì vậy không nên dùng một số giây cố định làm cam kết cho mọi hệ thống. [FAQ về kiểm tra thay đổi Git](https://argo-cd.readthedocs.io/en/stable/faq/).

Để chủ động quan sát trong lab:

```bash
argocd app get demo-gitops --refresh
```

`--refresh` yêu cầu cập nhật dữ liệu Application. Nếu cần kiểm tra lại cả target manifests cache trong quá trình chẩn đoán, có:

```bash
argocd app get demo-gitops --hard-refresh
```

Không cần hard refresh lặp liên tục cho một thay đổi Git thông thường. Hãy dùng nó khi có lý do cụ thể, chẳng hạn cần kiểm tra lại kết quả render đã cache sau khi điều tra đầu vào. [Lệnh app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Refresh và sync có ý nghĩa khác nhau. Refresh giúp biết khác biệt; sync yêu cầu đưa live state về desired. Với bài lab đang manual sync, refresh không phải thao tác tăng replica trong cluster.

Webhook giúp thông báo thay đổi để Argo CD cập nhật sớm hơn theo cấu hình. Nó không tự thay thế sync policy hoặc quyết định cho phép triển khai. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/).

## 8. Quan sát OutOfSync trên UI và CLI

### Trên UI

1. Mở Application `demo-gitops`.
2. Xem revision nguồn hiện được nhận diện.
3. Dùng thao tác Refresh nếu cần.
4. Quan sát Sync status.
5. Chọn Deployment `demo-web` và mở phần diff phù hợp phiên bản UI.
6. Giữ nguyên trạng thái để đọc bằng chứng trước khi yêu cầu Sync.

Kỳ vọng của ví dụ:

```text
Target/desired replicas: 2
Live replicas:           1
Sync status:            OutOfSync
```

### Trên CLI

```bash
argocd app get demo-gitops
argocd app diff demo-gitops
argocd app manifests demo-gitops
```

Đọc tên tài nguyên và nhãn live/target của công cụ diff, thay vì chỉ dựa vào màu hoặc dấu cộng/trừ. Hướng hiển thị có thể phụ thuộc công cụ; ý nghĩa cần xác định là Git đang yêu cầu hai trong khi cluster còn một.

Lệnh diff có thể trả exit code khác 0 vì tìm thấy khác biệt. Đây không tự đồng nghĩa lỗi kết nối hay render; cần đọc output và quy ước của lệnh. [Lệnh app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Kiểm tra live vẫn còn một:

```bash
kubectl --context kind-argocd-lab -n demo-app get deployment demo-web -o jsonpath='{.spec.replicas}'
```

Nếu Argo CD quản lý cluster khác với cluster đang cài nó, thay context ở lệnh `kubectl` bằng context của đích. Lấy số replica ở nhầm cluster sẽ làm bằng chứng không còn liên hệ với Application đang đọc.

## 9. Vì sao ứng dụng vẫn có thể Healthy?

Nếu Pod đang chạy với một replica vẫn đáp ứng kiểm tra sức khỏe, Application có thể tiếp tục `Healthy` dù `OutOfSync`. Bản cũ chưa ngừng phục vụ chỉ vì Git vừa thay đổi yêu cầu cấu hình.

| Tín hiệu | Câu hỏi được trả lời |
| --- | --- |
| Sync status | Live có khớp manifest đích đang được so sánh không? |
| Health status | Tài nguyên hiện có đạt trạng thái sức khỏe theo đánh giá không? |
| Sync operation | Một thao tác đồng bộ cụ thể đã thực hiện và kết thúc thế nào? |

Không suy ra “có commit mới là ứng dụng đã được triển khai”. Bài học cố ý giữ khoảng cách giữa ba sự kiện:

```text
Commit xuất hiện ở nguồn được theo dõi
                    ↓
Argo CD nhận và so sánh được trạng thái mới
                    ↓
Một thao tác sync thực sự thay đổi live state
```

Cũng không suy ra mọi trạng thái lỗi đều nên sửa bằng Sync. Nếu repo-server không render được manifest, cần giải quyết lỗi nguồn/render trước; đó không phải cùng tình huống với một diff replicas hợp lệ.

## 10. Nếu không thấy OutOfSync, điều tra theo thứ tự

| Câu hỏi | Ví dụ nguyên nhân |
| --- | --- |
| Đúng instance và Application chưa? | UI hoặc CLI đang trỏ một môi trường khác |
| Đúng repository remote chưa? | Sửa fork nhưng Application đọc repo gốc |
| Đúng revision chưa? | Commit chỉ ở feature branch hoặc Application pin commit cũ |
| Thay đổi đã lên remote chưa? | Chỉ save file hoặc commit local |
| Đúng path và file đầu vào chưa? | Sửa tài liệu hoặc manifest ngoài tập được đọc |
| Kết quả render có đổi không? | Helm values/overlay/override vẫn đặt replicas về một |
| Field có được so sánh không? | Ignore rule hoặc quyền sở hữu với controller khác |
| Argo CD đã nhận revision mới chưa? | Chưa refresh, nguồn lỗi hoặc controller đang chậm |
| Có auto-sync hoặc tác nhân khác không? | Live đã được cập nhật thành hai trước khi quan sát |

### Trường hợp Application tự về Synced rất nhanh

Xem sync policy và lịch sử operation. Nếu live đã là hai, auto-sync hoặc một tác nhân khác có thể đã triển khai thay đổi. Kết quả đó không phủ nhận cơ chế phát hiện diff; chỉ là bạn chưa giữ được cửa sổ quan sát như thiết kế bài lab.

Chuẩn bị lại manual sync ở đúng nguồn quản lý rồi chọn một thay đổi tiếp theo có kiểm soát. Đừng làm workload lỗi chỉ để giữ một trạng thái bất thường trên màn hình.

### Trường hợp báo lỗi so sánh hoặc sinh manifest

Đọc condition/lỗi cụ thể. Ví dụ YAML sai thụt đầu dòng hoặc patch không hợp lệ làm hệ thống không tạo được desired state như dự định. Sửa lỗi cấu hình, đưa thay đổi hợp lệ vào nguồn và kiểm tra lại.

Không dùng `ignoreDifferences` rộng chỉ để làm trạng thái trở về Synced; mục tiêu bài học là hiểu khác biệt thực, không che nó.

## 11. Chứng minh khác biệt do Git thay đổi

Một bằng chứng bài thực hành tốt gồm bốn phần:

1. Commit hoặc revision nguồn chứa thay đổi replicas một thành hai.
2. Manifest mong muốn sau render thực sự có replicas bằng hai.
3. Live Deployment của đúng cluster/namespace vẫn có replicas bằng một.
4. Argo CD báo OutOfSync và diff chỉ rõ field liên quan.

Có thể ghi theo mẫu:

```text
Application: demo-gitops
Source/revision: ghi nguồn và commit thực tế
Tài nguyên: apps/Deployment demo-app/demo-web
Desired spec.replicas: 2
Live spec.replicas: 1
Sync status sau refresh: OutOfSync
Sync operation mới đã chạy: chưa
Health: ghi giá trị quan sát thực tế
```

Ảnh chụp UI có ích nếu thể hiện đúng tài nguyên và revision. Không cần thu credential, token hoặc toàn bộ Secret để chứng minh một diff replicas.

Bài này tạo khác biệt bằng cách thay **desired state trong Git**. Một bài khác có thể tạo drift bằng cách sửa trực tiếp **live state trong cluster**. Cả hai đều có thể dẫn tới OutOfSync, nhưng nguyên nhân và cách quyết định thay đổi hợp lệ khác nhau.

## 12. Kết thúc lab theo trạng thái mong muốn đã chọn

Sau khi ghi nhận đủ bằng chứng, bạn có thể hoàn tất theo một trong hai ý định:

### Giữ cấu hình hai replica

Nếu quyết định hợp lệ của lab là chạy hai replica, thực hiện sync theo quy trình rồi kiểm tra lại:

```bash
argocd app sync demo-gitops
argocd app get demo-gitops
kubectl --context kind-argocd-lab -n demo-app rollout status deployment/demo-web --timeout=120s
```

Khi thao tác hoàn tất và không có khác biệt khác, sync status có thể về Synced; health có thể cần thời gian phản ánh tài nguyên sẵn sàng. Nếu Pod thứ hai Pending do thiếu tài nguyên, đó là vấn đề rollout/capacity cần điều tra tiếp.

### Quay về cấu hình một replica

Nếu thay đổi chỉ phục vụ quan sát, tạo commit hoàn tác hoặc cập nhật lại replicas trong Git theo quy trình. Đưa commit vào nguồn được theo dõi rồi refresh. Khi desired trở lại một và live vẫn một, Application có thể về Synced mà không cần một lần triển khai thay đổi replicas.

Giữ lịch sử rõ ràng bằng thay đổi mới trong Git; không cần xóa namespace hoặc làm mất lịch sử nhánh để kết thúc bài. Nếu trước đó đã sync thành hai, cần sync cấu hình hoàn tác để live quay về một.

Chọn một ý định cuối và xác nhận trạng thái thực tế, thay vì để một OutOfSync không được giải thích trong môi trường dùng chung.

## 13. Câu hỏi tự kiểm tra

1. Sửa một comment rồi push có bắt buộc tạo OutOfSync không?
2. Vì sao tắt self-heal nhưng vẫn giữ auto-sync có thể không giữ được trạng thái quan sát?
3. Nếu `targetRevision` pin commit A, commit B trên main có trở thành desired ngay không?
4. Refresh có làm Deployment tăng replica trong bài manual sync không?
5. Vì sao OutOfSync và Healthy có thể xuất hiện cùng nhau?
6. Khi live vẫn một và Git được hoàn tác về một, có bắt buộc phải sync mới về Synced không?

Gợi ý: phép so sánh dựa trên manifest có ý nghĩa; auto-sync có thể xử lý thay đổi Git; pin commit phải được cập nhật; refresh và sync khác nhiệm vụ; sức khỏe phản ánh trạng thái tài nguyên hiện có; nếu desired/live đã khớp và phép so sánh cập nhật thì không cần tạo một thay đổi live vô ích.

Hoàn thành bài khi bạn chứng minh được chuỗi **thay đổi Git hợp lệ → revision mới được nhận → manifest đích đổi → live chưa đổi → OutOfSync có diff giải thích được**. Đây là nền tảng để tự tin phân biệt phát hiện thay đổi với thực hiện triển khai trong Argo CD.