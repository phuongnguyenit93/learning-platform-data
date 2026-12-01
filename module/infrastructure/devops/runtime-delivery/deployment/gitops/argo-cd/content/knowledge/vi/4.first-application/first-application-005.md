# Thực hiện đồng bộ thủ công và theo dõi kết quả

Đồng bộ thủ công là yêu cầu Argo CD đưa tài nguyên của một Application về trạng thái đích sau khi người vận hành đã kiểm tra thay đổi. Một lần sync cần được gắn với **đúng Application, revision, cluster, namespace và phạm vi tài nguyên**, rồi theo dõi đến kết quả có bằng chứng.

Trong chương **Ứng dụng đầu tiên** của module `DEVOPS_ARGO_CD`, bài học này tập trung vào thao tác sync qua CLI/UI và cách đọc tiến trình. Mục tiêu là biết điều gì đã được triển khai, điều gì còn chờ và khi nào cần điều tra thay vì tiếp tục bấm Sync.

## 1. Refresh, diff và sync phục vụ ba công việc

| Công việc | Câu hỏi | Có yêu cầu thay đổi workload không? |
|---|---|---|
| Refresh | Dữ liệu quan sát và kết quả đối chiếu mới là gì? | Không phải một lệnh yêu cầu sync |
| Diff | Target và live khác nhau ở tài nguyên/trường nào? | Không phải một lần triển khai |
| Sync | Hãy thực hiện thao tác đưa tài nguyên về đích đã chọn | Có |

Trong môi trường auto-sync, dữ liệu mới sau refresh có thể dẫn đến hành động theo chính sách. Bài thực hành dùng **Manual** để tách rõ bước quan sát với bước triển khai.

Luồng làm việc:

```text
Chọn đích -> đọc desired manifests -> xem diff -> yêu cầu sync
                                                    |
                                                    v
                kiểm tra dịch vụ <- kiểm tra tài nguyên <- theo dõi operation
```

Một thông báo “request accepted” hoặc CLI chạy không lỗi ở bước gửi yêu cầu chưa đủ để kết luận dịch vụ đã hoạt động theo phiên bản mong muốn.

## 2. Điều kiện và ứng dụng lab

Dùng một Application một nguồn tên `first-web`, với cấu hình:

| Thuộc tính | Giá trị lab |
|---|---|
| Namespace của Application | `argocd` |
| Nguồn | Repo lab bạn kiểm soát |
| Revision theo dõi | `main` |
| Path | `apps/first-web` |
| Cluster đích | Cluster lab, ví dụ `https://kubernetes.default.svc` |
| Namespace workload | `gitops-demo` |
| Tài nguyên | Deployment và Service `first-web` |
| Baseline | Một replica Nginx sẵn sàng, Service chọn label `app: first-web` |
| Chính sách | Manual, chưa dùng HPA, hook hoặc sync option đặc biệt |

Ứng dụng đã được tạo và baseline hoạt động. Nếu đây là lần triển khai đầu tiên, quy trình tương tự nhưng diff ban đầu sẽ chủ yếu là các tài nguyên chưa tồn tại.

Tài khoản cần quyền sync trong Argo CD; AppProject cho phép nguồn/đích/tài nguyên; danh tính Argo CD tại cluster đích có quyền phù hợp. Đọc được UI không tự chứng minh có quyền triển khai.

Sync windows có thể ảnh hưởng cả manual và automated sync, với cơ chế cho phép/ghi đè tùy cấu hình. Nếu thao tác bị chặn theo cửa sổ, đọc chính sách hiện hành thay vì tìm cách bỏ qua từ phía CLI. [Argo CD Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

## 3. Tạo một thay đổi nhỏ trong Git

Trong `apps/first-web/deployment.yaml`, chỉ đổi số replica từ `1` thành `2`:

```yaml
spec:
  replicas: 2
```

Giữ nguyên image, selector, Pod template và Service. Đây là thay đổi quy mô Deployment, không phải thay image hoặc tạo Pod template mới.

Từ repo lab, kiểm tra diff rồi commit/push đúng nhánh:

```bash
git branch --show-current
git diff -- apps/first-web/deployment.yaml
git add apps/first-web/deployment.yaml
git commit -m "Scale first web lab to two replicas"
git push origin main
git rev-parse HEAD
```

Ghi lại SHA của commit đã push. Trong các lệnh còn lại, **`COMMIT_SHA` là placeholder cần thay bằng SHA đầy đủ của commit này**.

Không có thay đổi đồng thời trong lab. Nếu nhóm khác tiếp tục push lên `main`, phải phân biệt đầu nhánh mới với commit đã được review cho lần triển khai của bạn.

## 4. Kiểm tra đúng Application và revision trước khi sync

### 4.1. Xác nhận hai context

```bash
argocd context
kubectl config current-context
argocd app get first-web --app-namespace argocd --refresh --show-operation
```

Context CLI Argo CD chọn server quản lý; kubeconfig context chọn cluster cho các lệnh kubectl của bạn. Chúng không phải một danh sách context dùng chung.

Đọc lại source, destination, policy, conditions và operation hiện có. Nếu đã có một operation đang chạy, xác định đó là thao tác nào trước khi gửi yêu cầu mới.

`app get` hỗ trợ refresh, hiển thị operation và các kiểu trình bày tài nguyên. Dùng nó để lấy thông tin mới và đúng phạm vi Application. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

### 4.2. Xem manifest và diff của commit đã chọn

```bash
argocd app manifests first-web --app-namespace argocd --revision COMMIT_SHA
argocd app diff first-web --app-namespace argocd --revision COMMIT_SHA
```

Mong đợi Deployment có `replicas: 2`, live đang có `1` và Service không có thay đổi ngoài ý định. Nếu thấy image, quyền, namespace hoặc thao tác xóa khác, phải giải thích được chúng trước khi triển khai.

`app diff --revision` đối chiếu live với revision được chỉ định. Có diff thường làm CLI trả exit code khác không; cần phân biệt “có khác biệt” với lỗi không tính được diff. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/)

Một phiếu quyết định nhỏ trước sync:

| Mục | Giá trị cần xác nhận |
|---|---|
| Application | `argocd/first-web` |
| Đích | Đúng cluster và `gitops-demo` |
| Revision triển khai | `COMMIT_SHA` đã review |
| Thay đổi dự kiến | Replica Deployment `1 → 2` |
| Xóa tài nguyên | Không có trong bài này |
| Phạm vi | Toàn Application lab, không dùng selector nhiều ứng dụng |
| Option đặc biệt | Không thêm force/replace/prune cho thay đổi này |

## 5. Sync thủ công bằng CLI

### 5.1. Gửi yêu cầu cho một Application và một revision

```bash
argocd app sync first-web --app-namespace argocd --revision COMMIT_SHA
```

`--revision` chọn revision cho lần sync. Các tùy chọn như `--async`, `--dry-run`, `--prune`, `--resource` có mục đích khác nhau; không ghép thêm chỉ vì một lần sync chưa hoàn tất nhanh như mong muốn. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/)

Với Application đang theo dõi `main`, lựa chọn revision cho một operation không có nghĩa cấu hình theo dõi đã được cố định vĩnh viễn ở SHA đó. Sau thao tác, vẫn cần kiểm tra `spec.source.targetRevision` và revision mà ứng dụng đang đối chiếu.

### 5.2. Hiểu chế độ chờ và bất đồng bộ

Lệnh sync thông thường theo dõi tiến trình. Khi muốn gửi yêu cầu và theo dõi riêng, có thể dùng:

```bash
argocd app sync first-web --app-namespace argocd --revision COMMIT_SHA --async
```

Chỉ chọn một trong hai cách cho cùng lần thực hiện. Với `--async`, CLI trả lại quyền điều khiển trước khi sync hoàn tất; bước theo dõi sau đó là bắt buộc để biết kết quả.

Nếu terminal mất kết nối hoặc bạn dừng tiến trình CLI, đừng suy ra operation phía server đã bị hủy. Mở lại phiên kết nối và đọc trạng thái Application trước khi quyết định làm tiếp.

### 5.3. Dry-run là một bước kiểm tra có giới hạn

CLI có `--dry-run` để xem trước thao tác apply mà không thay đổi cluster theo ý nghĩa của chế độ đó. Kết quả preview không chứng minh Pod sẽ schedule, kéo được image hoặc vượt readiness; những điều này cần quan sát sau triển khai thật.

Với lab chỉ đổi replica, review desired manifest/diff và kiểm tra phạm vi đã cung cấp bằng chứng chính để quyết định. Không cần thử mọi tùy chọn nâng cao trong cùng một lần sync đầu tiên.

## 6. Sync thủ công bằng UI

Nếu chọn UI, thực hiện cùng một quyết định về Application/revision/phạm vi:

1. Mở đúng Application `first-web` trong namespace quản lý `argocd`.
2. Chọn Refresh khi cần, đọc source/destination và Diff.
3. Chọn **Sync** để mở phần cấu hình operation.
4. Kiểm tra revision; với bài này dùng SHA đã review nếu giao diện cho chọn revision của lần sync.
5. Giữ phạm vi tài nguyên theo Application lab, xác nhận Deployment/Service đúng đích.
6. Không bật prune/force/replace cho thay đổi tăng replica này.
7. Chọn **Synchronize**, theo dõi operation và message từng tài nguyên.

Nếu giao diện chọn đầu nhánh thay vì SHA, đọc lại revision đã resolve ngay trước khi thực hiện. Không dùng một diff của commit cũ để phê duyệt một operation đang nhắm commit mới hơn.

Tên nút/trình bày có thể thay đổi theo phiên bản. Điều cần giữ là cùng năm dữ kiện: Application, revision, destination, resource scope và sync options.

## 7. Theo dõi operation, không chỉ màu của thẻ ứng dụng

### 7.1. Ba tín hiệu cần đọc độc lập

| Tín hiệu | Điều đang được mô tả |
|---|---|
| Operation phase/message | Tiến trình và kết quả của lần thực hiện cụ thể |
| Sync status | Cấu hình live có khớp đích đang so sánh không? |
| Health | Tài nguyên có đạt điều kiện sức khỏe được đánh giá không? |

Một operation có thể đang `Running` trong lúc tài nguyên đã khớp cấu hình nhưng chưa đạt health. Một operation cũ `Succeeded` cũng không bảo đảm live hiện tại vẫn khớp nếu sau đó Git/cluster thay đổi.

Health phụ thuộc loại tài nguyên và health check. Với Deployment, trạng thái rollout/generation/replica được sử dụng để đánh giá; nó không thay thế kiểm thử nghiệp vụ của ứng dụng. [Argo CD Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

### 7.2. Các giai đoạn kết quả thường gặp

| Quan sát operation | Cách phản ứng |
|---|---|
| Đang chạy/chờ tài nguyên | Đọc message và trạng thái đối tượng đang được chờ |
| Thành công | Đối chiếu revision, sync/health và phép thử dịch vụ |
| Thất bại/lỗi | Đọc kết quả từng tài nguyên, giữ bằng chứng trước khi retry |
| Đang được chấm dứt | Theo dõi đến trạng thái cuối, xác định phần nào đã áp dụng |

Một lần sync không phải giao dịch nguyên tử bao trùm toàn bộ Kubernetes resources. Nếu ConfigMap đã cập nhật còn Deployment bị từ chối, cluster có thể đang ở trạng thái đã thay đổi một phần. Kết luận “thất bại nên chưa có gì đổi” sẽ dẫn đến quyết định sai.

### 7.3. Nhận biết hook và thứ tự sync nếu ứng dụng có dùng

Ứng dụng có thể có PreSync/Sync/PostSync hooks và waves. Một hook thất bại hoặc một tài nguyên chưa khỏe có thể làm operation không hoàn tất. Với Job hook, công việc chạy trong Job; cần đọc Job/Pod tương ứng để biết lý do chờ. [Argo CD Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

Lab hiện tại không có hook để tập trung vào thao tác cơ bản. Khi chuyển sang ứng dụng thật, đọc hooks/sync options đang có trước khi suy rằng sync chỉ cập nhật hai manifest nhìn thấy đầu tiên.

## 8. Theo dõi bằng CLI và Kubernetes

### 8.1. Lấy trạng thái và chờ hữu hạn

```bash
argocd app get first-web --app-namespace argocd --refresh --show-operation
argocd app get first-web --app-namespace argocd --output tree=detailed
argocd app wait first-web --app-namespace argocd --operation --sync --health --timeout 180
```

`--operation`, `--sync` và `--health` chọn các điều kiện chờ liên quan. Khi timeout hoặc lỗi, đọc phase/message để xác định lý do; không đồng nhất “hết thời gian chờ của client” với “mọi tài nguyên đã được hoàn tác”. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### 8.2. Kiểm tra live Deployment

```bash
kubectl -n gitops-demo get deployment first-web -o yaml
kubectl -n gitops-demo get pods -l app=first-web
kubectl -n gitops-demo describe deployment first-web
kubectl -n gitops-demo get events --sort-by=.metadata.creationTimestamp
```

Với thay đổi `1 → 2`, xác nhận:

- Live `spec.replicas` là `2`.
- Số replica khả dụng đạt mục tiêu sau khi hệ thống ổn định.
- Các Pod phù hợp Ready và không có lỗi mới chưa được giải thích.
- Image và Pod template vẫn đúng cấu hình đã review.

Thay riêng số replica không đòi hỏi tạo Pod template mới. Trong lab, có thêm Pod để đạt quy mô mới không có nghĩa bạn vừa triển khai image khác.

### 8.3. Kiểm tra dịch vụ vẫn phục vụ

```bash
kubectl -n gitops-demo get endpointslices -l kubernetes.io/service-name=first-web
kubectl -n gitops-demo port-forward service/first-web 8081:80
```

Trong terminal khác, mở `http://localhost:8081/` hoặc dùng HTTP client để xác nhận phản hồi của ứng dụng lab. Dừng port-forward khi xong. Đây là kiểm tra đường thử qua Service, chưa kiểm chứng Ingress/DNS công khai hoặc tải production.

## 9. Xác định chính xác revision đã được triển khai

Đọc lịch sử và trạng thái chi tiết:

```bash
argocd app history first-web --app-namespace argocd
argocd app get first-web --app-namespace argocd -o yaml
```

`app history` hiển thị lịch sử deployment của Application. Dùng lịch sử cùng operation hiện tại để nối revision với thời điểm thực hiện. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/)

Với Application một nguồn, những trường sau trả lời các câu hỏi khác nhau:

| Trường | Cần dùng để hiểu |
|---|---|
| `spec.source.targetRevision` | Cấu hình đang theo dõi nhánh/tag/SHA nào? |
| `status.sync.revision` | Revision gắn với kết quả đối chiếu target/live hiện tại |
| `status.operationState.syncResult.revision` | Revision của kết quả sync operation đang được ghi nhận |
| Operation time/message | Lần thực hiện nào và kết thúc/chờ vì lý do gì? |

Ví dụ: bạn sync commit A đã phê duyệt, sau đó `main` chuyển sang B. Operation với A có thể thành công, nhưng ứng dụng lại `OutOfSync` khi so sánh B. Điều này chưa chứng minh A triển khai thất bại; nó cho thấy đích theo dõi đã tiếp tục chuyển động.

Trong lab không có thay đổi đồng thời, mong đợi revision operation khớp `COMMIT_SHA` và không còn diff ngoài ý định. Nếu muốn cố định đích lâu dài, đó là thay đổi cấu hình nguồn/Application riêng, không chỉ lựa chọn một revision cho một lần sync.

## 10. Khi sync chưa đạt: điều tra trước khi thử lại

| Hiện tượng | Bằng chứng cần xem | Hướng xử lý |
|---|---|---|
| Chưa render được manifest | Conditions và repo-server message | Sửa nguồn, revision, path, values/template hoặc kết nối |
| Bị chặn trước thao tác | Argo CD RBAC, AppProject, sync window | Xác minh đúng quyền và chính sách |
| Kubernetes từ chối tài nguyên | Resource result, API error, events | Sửa schema, quyền, admission/quota tương ứng |
| Live đã có replica mới nhưng chưa Ready | Pod conditions/events/log | Điều tra scheduling, image, probe hoặc dependency |
| CLI mất kết nối/timeout | Operation phía Argo CD và live resources | Khôi phục quan sát trước khi gửi sync mới |
| Operation thành công nhưng vẫn OutOfSync | Revision hiện tại, diff và phần cần prune | Xác định đích mới hoặc khác biệt còn lại |
| Có thay đổi một phần | Kết quả từng tài nguyên và live state | Lập bước sửa/hoàn tác theo trạng thái thực tế |

Sau khi sửa nguyên nhân, tính lại diff của đúng revision và quyết định retry trong phạm vi cần thiết. Không dùng force/replace hoặc cấp quyền rộng chỉ để làm lỗi biến mất khi chưa hiểu hậu quả.

### Chấm dứt operation khác hoàn tác

Argo CD có lệnh `argocd app terminate-op` để yêu cầu kết thúc operation đang chạy. Nó không phải một lệnh tự động đưa các tài nguyên đã thay đổi về trạng thái trước đó. [argocd app terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/)

Chỉ sử dụng khi đã xác định cần dừng thao tác và có quyền phù hợp, rồi quan sát trạng thái cuối và từng tài nguyên. Bài lab bình thường không cần terminate operation.

## 11. Hiểu giới hạn của các lựa chọn nâng cao

### Prune

Prune cho phép xóa tài nguyên được quản lý đã không còn trong đích. Nếu một tài nguyên cần prune nhưng được giữ lại bởi chính sách/option, Application có thể tiếp tục `OutOfSync`. Không bật prune để “làm xanh” khi chưa review danh sách xóa và dữ liệu liên quan. [Argo CD Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

### Selective sync

Chọn một số tài nguyên thay vì cả Application có thể hữu ích trong tình huống cụ thể, nhưng thay đổi cách hiểu kết quả. Tài liệu selective sync nêu rằng hooks không chạy và lần selective sync không được ghi vào deployment history theo cơ chế đó. Không coi nó tương đương một lần sync đầy đủ đã kiểm chứng. [Argo CD Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

### Force, replace, local và retry

Đây là các lựa chọn có mục đích riêng. Force/replace có thể thay đổi cách tài nguyên được cập nhật; local dùng đầu vào trên máy thay cho luồng nguồn Git thông thường; retry cần ngân sách và nguyên nhân rõ ràng. Trước khi dùng, đọc help/tài liệu đúng phiên bản và đánh giá tài nguyên bị ảnh hưởng.

Đối với bài tăng replica, một lần sync bình thường đến commit đã review là đủ để thực hành quy trình. Sự thành công cần được chứng minh bằng kết quả quan sát, không bằng số tùy chọn thêm vào lệnh.

## 12. Ghi nhận và tự kiểm tra

Hoàn thành bản ghi:

| Dữ kiện | Giá trị quan sát |
|---|---|
| Người/thời điểm yêu cầu | Điền theo lần thực hiện |
| Application và đích | `argocd/first-web`, cluster lab, `gitops-demo` |
| Revision đã review | SHA của commit thay replica |
| Phạm vi/options | Toàn Application lab, không prune/force/replace |
| Operation | Phase, message và revision kết quả |
| Sync/health | Trạng thái sau đối chiếu mới |
| Deployment | Live spec và replica khả dụng |
| Dịch vụ | Kết quả HTTP và giới hạn của phép thử |
| Vấn đề còn lại | Lỗi/khác biệt cần xử lý nếu có |

Nếu cần trả replica về `1`, sửa qua Git và lặp lại cùng quy trình review–sync–quan sát. Đừng chỉ scale trực tiếp rồi cho rằng nguồn trạng thái mong muốn đã đổi.

Bạn nên giải thích được: vì sao manual vẫn cần refresh, vì sao chọn SHA cho operation chưa cố định nhánh theo dõi, vì sao `Synced` có thể đi cùng `Progressing`, và vì sao client timeout chưa nói đầy đủ trạng thái phía cluster. Những phân biệt này giúp một lần sync thủ công trở thành một thay đổi có thể kiểm chứng và truy vết.
