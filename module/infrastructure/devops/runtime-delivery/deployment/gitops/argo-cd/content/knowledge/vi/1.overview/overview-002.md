# Trạng thái mong muốn, trạng thái thực tế và vòng lặp đối soát

Trong GitOps, một lần triển khai không kết thúc ở thông báo “đã chạy lệnh apply”. Hệ thống cần tiếp tục biết ứng dụng **phải có cấu hình nào**, **đang có cấu hình nào** và **có được phép sửa phần chênh lệch hay không**. Argo CD đưa ba câu hỏi này vào một vòng lặp điều khiển liên tục.

Bài học thuộc chương **Tổng quan** của module `DEVOPS_ARGO_CD`. Đây là nền tảng để học Application, ApplicationSet, triển khai Helm/Kustomize, phát hiện drift và xử lý thay đổi trong Kubernetes theo GitOps.

## 1. Mục tiêu và kiến thức cần có

Sau bài học, bạn có thể:

- Phân biệt trạng thái mong muốn với trạng thái thực tế và chỉ ra dữ liệu nào được đem so sánh.
- Giải thích vì sao phát hiện khác biệt chưa đồng nghĩa với tự động sửa khác biệt.
- Đọc độc lập trạng thái đồng bộ, sức khỏe tài nguyên và kết quả lần đồng bộ.
- Dự đoán điều gì xảy ra khi đổi Git, chỉnh tài nguyên trực tiếp hoặc xóa một tài nguyên.
- Tìm đúng lớp cần kiểm tra khi ứng dụng chưa hội tụ.

Bạn nên biết Git commit, Kubernetes Deployment, `spec`/`status` và cách dùng `kubectl get`. Phần thực hành giả định đã có Argo CD và một Application thử nghiệm; bài này không hướng dẫn cài đặt.

## 2. Trạng thái mong muốn là một tập tài nguyên cụ thể

**Trạng thái mong muốn** — desired state hay target state — mô tả cấu hình ứng dụng mà nhóm muốn hệ thống duy trì. **Trạng thái thực tế** — live state — là những tài nguyên đang tồn tại trong cluster. Argo CD dùng **sync status** để biểu diễn mức khớp giữa hai phía, còn **sync** là thao tác đưa ứng dụng về target state. [Argo CD Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/)

Giả sử Git chứa Deployment sau:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: nginx:1.28.0
          ports:
            - containerPort: 80
```

Ý định ở đây bao gồm: có một Deployment tên `catalog-api`, số replica khai báo là `2`, Pod template dùng image chỉ định và label/selector tương ứng. Đó là một mô tả đích. Git không cần ghi một chuỗi thao tác như “tạo Pod A, đợi 10 giây, rồi tạo Pod B”.

Đối với Helm/Kustomize, nội dung đem so sánh là manifest sau khi dựng từ nguồn và cấu hình Application. Vì vậy, câu “Git không đổi” chưa đủ để xác định đầu ra: cần xem đúng revision, path, values hoặc tham số đang sử dụng. Repository server chịu trách nhiệm sinh manifest từ những đầu vào này. [Argo CD Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

Một cách ghi nhớ đầu vào của desired state:

```text
Desired manifests = Render(nguồn, revision, đường dẫn, cấu hình dựng)
```

Ví dụ, hai Application cùng trỏ đến một repo và một commit nhưng dùng `overlays/dev` và `overlays/prod` có thể tạo ra số replica khác nhau. Khi phân tích sự cố, phải xác định Application đang chọn đầu vào nào trước khi kết luận Git và cluster bất nhất.

## 3. Trạng thái thực tế không giống nguyên văn YAML trong Git

Kubernetes trả về đối tượng có nhiều dữ liệu phục vụ vận hành: UID, thời điểm tạo, `resourceVersion`, trường do API mặc định hóa, `managedFields` và `status`. Vì thế, đối chiếu bằng cách so sánh nguyên văn hai file YAML sẽ tạo ra nhiều khác biệt không phản ánh một thay đổi triển khai cần xử lý.

Hãy phân biệt hai giá trị của cùng một Deployment:

| Dữ liệu | Ý nghĩa trong ví dụ |
|---|---|
| `spec.replicas: 2` | Số replica mà cấu hình Deployment yêu cầu |
| `status.readyReplicas: 1` | Số replica sẵn sàng mà controller quan sát được |

Nếu hai phía đều khai báo `spec.replicas: 2` nhưng mới có một replica sẵn sàng, cấu hình có thể đã khớp trong khi quá trình rollout vẫn chưa hoàn tất. Đừng sửa Git từ `2` thành `1` chỉ để làm hai con số trông giống nhau.

Khác biệt còn có thể xuất hiện do manifest có trường không hợp lệ bị API loại bỏ, webhook/controller sửa đối tượng, hoặc Helm tạo giá trị ngẫu nhiên mỗi lần render. Cần đọc diff đến cấp trường trước khi coi mọi `OutOfSync` là thay đổi trái phép. [Argo CD Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

## 4. Vòng lặp đối soát hoạt động như thế nào?

**Đối soát** — reconciliation — là quá trình quan sát hai phía, tính phần chênh lệch, đánh giá chính sách, có thể thực hiện hành động sửa rồi quan sát lại. Trong Argo CD, application controller theo dõi ứng dụng, so sánh live state với target state và phát hiện `OutOfSync`; hành động sửa phụ thuộc cấu hình và yêu cầu vận hành. [Argo CD Application Controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/#application-controller)

```mermaid
flowchart TD
    G[Git: revision và cấu hình ứng dụng] --> R[Render desired manifests]
    K[Kubernetes API: live resources] --> C[So sánh và tính diff]
    R --> C
    C --> D{Có khác biệt cần xử lý?}
    D -- Không --> S[Cập nhật trạng thái quan sát]
    D -- Có --> P{Được phép sync?}
    P -- Chưa --> O[Giữ OutOfSync và chờ quyết định]
    P -- Có --> A[Thực hiện sync]
    A --> K
    S --> W[Chờ thay đổi hoặc lượt kiểm tra tiếp]
    O --> W
    W --> R
```

Sơ đồ biểu diễn nguyên lý, không mô tả toàn bộ chi tiết hàng đợi, cache và tiến trình nội bộ. Trong vận hành, webhook từ Git, thay đổi tài nguyên và cơ chế kiểm tra theo cấu hình có thể làm xuất hiện lượt xử lý mới. Hãy dự kiến có độ trễ từ khi thay đổi phát sinh đến khi giao diện phản ánh kết quả; không dùng một ảnh chụp trạng thái duy nhất để suy ra controller đã dừng hoạt động.

### Refresh và sync trả lời hai câu hỏi khác nhau

- **Refresh:** “Với dữ liệu vừa quan sát, hai phía khác nhau ở đâu?”
- **Sync:** “Hãy thực hiện thao tác để đưa ứng dụng về cấu hình đích.”

Lệnh refresh không phải lệnh yêu cầu triển khai. Tuy nhiên, khi auto-sync đang bật, kết quả đối chiếu mới có thể khiến controller tự khởi động sync theo chính sách. Vì vậy, refresh cũng không phải cơ chế giữ nguyên cluster trong một môi trường đã cho phép tự động đồng bộ.

Có thể yêu cầu quan sát lại bằng:

```bash
argocd app get catalog-dev --refresh
```

Khi cần làm mới cả cache target manifests:

```bash
argocd app get catalog-dev --hard-refresh
```

`--hard-refresh` có phạm vi làm mới rộng hơn, không phải một cách “sync mạnh hơn”. Không nên dùng liên tục để thay thế việc tìm nguyên nhân đầu vào hoặc kết nối sai. [Lệnh argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 5. Có hai tầng điều khiển cần phân biệt

Argo CD không thay thế controller của Kubernetes. Hai tầng phối hợp như sau:

```text
Git mong muốn Deployment.spec.replicas = 2
               |
               | Argo CD đồng bộ cấu hình tài nguyên
               v
Deployment trong Kubernetes có spec.replicas = 2
               |
               | Deployment/ReplicaSet controller điều khiển workload
               v
Các Pod được tạo và duy trì theo cấu hình
```

Kubernetes controller liên tục tìm cách đưa trạng thái hiện tại về trạng thái mong muốn của các tài nguyên mà nó quản lý. Argo CD bổ sung vòng đối chiếu từ nguồn triển khai đến cấu hình tài nguyên trong cluster. [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/)

Hai tình huống cho thấy sự khác nhau:

1. **Xóa một Pod thuộc Deployment:** cấu hình Deployment vẫn yêu cầu hai replica. ReplicaSet controller có thể tạo Pod thay thế; điều này không chứng minh Argo CD đã thực hiện sync.
2. **Đổi trực tiếp `Deployment.spec.replicas` từ 2 lên 5:** cấu hình live khác desired manifest. Argo CD có thể phát hiện drift và, nếu chính sách phù hợp, đưa trường này về `2`.

Deployment quản lý ReplicaSet và các Pod để thực hiện rollout, duy trì số lượng replica và thay thế Pod khi cần. Khi điều tra một Pod mới xuất hiện, cần nhìn quan hệ sở hữu và sự kiện của Kubernetes, thay vì mặc định mọi thay đổi đều do Argo CD tạo ra. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

## 6. Phát hiện drift và quyết định sửa drift

**Drift** là sự lệch của live state so với trạng thái mong muốn trong phạm vi được quản lý và so sánh. Có thể xuất hiện vì thao tác thủ công, một controller khác, một quy trình triển khai thứ hai hoặc một tài nguyên bị xóa. Đổi Git cũng tạo ra chênh lệch tạm thời, nhưng đó có thể là thay đổi đã được phê duyệt đang chờ triển khai.

Xét trường hợp đơn giản: một Application một nguồn, không có HPA, không bỏ qua trường `replicas`, lần sync trước đã thành công và không có thao tác khác chạy đồng thời.

| Chính sách | Khi Git thay đổi cấu hình | Khi chỉ sửa `replicas` trực tiếp trong cluster |
|---|---|---|
| Đồng bộ thủ công | Có thể phát hiện `OutOfSync`; cần yêu cầu sync | Có thể phát hiện `OutOfSync`; cần quyết định xử lý |
| Auto-sync, không self-heal | Có thể tự triển khai revision/cấu hình mới | Không mặc định khởi động lại sync chỉ vì thay đổi live |
| Auto-sync và self-heal | Có thể tự triển khai revision/cấu hình mới | Có thể tự đồng bộ để khôi phục cấu hình Git |

Auto-sync không mặc định bật tự xóa tài nguyên hay tự sửa mọi thay đổi live. `prune: true` cho phép tự xóa tài nguyên được quản lý đã không còn trong desired manifests; `selfHeal: true` cho phép tự sửa lệch live. Với Application nhiều nguồn, thay đổi nguồn khác vẫn có thể kích hoạt sync dù self-heal tắt. [Argo CD Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Ba chính sách cần được hiểu riêng:

```yaml
spec:
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
      allowEmpty: false
```

Đây là đoạn cấu hình minh họa để ghép vào một Application, không phải manifest hoàn chỉnh. Trong ví dụ: cho phép tự sync và tự sửa lệch, chưa cho phép tự prune, giữ cơ chế bảo vệ trường hợp desired manifests rỗng. Không thể suy ra “xóa file trong Git thì chắc chắn tài nguyên bị xóa” chỉ từ việc thấy auto-sync bật.

Vòng lặp đối soát cũng không có nghĩa là “sync lỗi thì thử mãi không giới hạn”. Khi sửa lỗi triển khai, phải xem kết quả operation và cấu hình retry, không chỉ đợi thêm thời gian.

## 7. Sync status, health và operation status là ba tín hiệu độc lập

Đọc trạng thái theo ba câu hỏi:

| Tín hiệu | Câu hỏi cần trả lời | Ví dụ diễn giải |
|---|---|---|
| Sync status | Cấu hình live đã khớp đích chưa? | `Synced`, `OutOfSync`; có thể `Unknown` khi chưa xác định được |
| Health | Tài nguyên có đạt điều kiện sức khỏe được đánh giá không? | `Healthy`, `Progressing`, `Degraded`, `Missing` |
| Operation status | Lần sync cụ thể đang chạy hay kết thúc thế nào? | Đang thực hiện, thành công hoặc thất bại |

Sức khỏe dựa trên loại tài nguyên và cách kiểm tra được hỗ trợ/cấu hình. Ví dụ, đánh giá Deployment sử dụng thông tin controller đã quan sát generation hiện tại và các replica đã cập nhật. Đây là tín hiệu vận hành hữu ích nhưng không thay thế kiểm thử chức năng, truy vấn thật hoặc SLO của ứng dụng. [Argo CD Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Những tổ hợp thường gặp:

| Tổ hợp quan sát | Cách hiểu trong một tình huống cụ thể | Bước kiểm tra tiếp |
|---|---|---|
| `Synced` + `Progressing` | Manifest đã áp dụng; rollout chưa đạt điều kiện sức khỏe | Xem rollout, Pod, sự kiện và tài nguyên thiếu |
| `Synced` + `Degraded` | Cấu hình khớp Git nhưng workload gặp lỗi | Kiểm tra image, probe, cấu hình ứng dụng, dependency |
| `OutOfSync` + `Healthy` | Workload hiện tại vẫn khỏe; có cấu hình chưa khớp | Đọc diff và xác định đây là thay đổi mới hay drift |
| Không xác định sync kèm lỗi so sánh | Chưa tính được trạng thái đích hoặc live đầy đủ | Kiểm tra thông báo lỗi nguồn, render hoặc truy cập API |

Ví dụ: Git yêu cầu một image không tồn tại. Argo CD có thể đã áp dụng đúng tên image đó vào Deployment, nên cấu hình khớp đích. Pod vẫn không kéo được image. Sync lại cùng cấu hình không tạo ra image còn thiếu; cần sửa nguồn cấu hình hoặc nguyên nhân registry.

## 8. Hội tụ và những điều kiện khiến hệ thống không hội tụ

**Hội tụ** nghĩa là qua các lượt xử lý, live state tiến về cấu hình đích và giữ được quan hệ đó khi đầu vào ổn định. Khái niệm này không hứa rằng mọi yêu cầu đều thực hiện được.

Với `catalog-api`, có thể hình dung:

```text
t0: Git yêu cầu 2 replica; cluster có spec.replicas = 2
t1: người vận hành đổi live thành 5
t2: Argo CD quan sát thấy diff 2 ↔ 5
t3: chính sách cho phép sync; Argo CD áp dụng lại 2
t4: Kubernetes điều chỉnh số Pod theo cấu hình mới
t5: quan sát lại sync status và health
```

Thứ tự trên dùng để phân tích nguyên nhân, không phải cam kết độ trễ. Nhiều vấn đề có thể chặn một bước:

- Không đọc được repo hoặc revision: chưa có đầu vào đích đáng tin cậy để so sánh.
- Helm/Kustomize render lỗi: không sinh được tập manifest cần triển khai.
- Thiếu quyền hoặc admission từ chối: không áp dụng được thay đổi.
- Hết quota hoặc node không đủ tài nguyên: manifest có thể đã được chấp nhận nhưng workload chưa sẵn sàng.
- Một bộ điều khiển khác liên tục ghi ngược cùng trường: giá trị dao động giữa hai ý định.
- Nguồn cấu hình đổi liên tục: trạng thái đích tiếp tục di chuyển trước khi hệ thống ổn định.

Ví dụ, nhóm A luôn đặt `replicas: 2` trong Git trong khi một công cụ tự động khác luôn đặt `replicas: 5`. Tăng tần suất sync chỉ làm hai bên ghi đè nhau nhanh hơn. Cần quyết định bên nào sở hữu trường đó.

## 9. HPA, webhook và phạm vi được so sánh

Nếu HPA được giao quyền thay đổi replica, một giá trị live khác Git có thể là chủ ý kiến trúc. Hãy xác định ai sở hữu trường trước, rồi mới lựa chọn cách thể hiện desired state và quy tắc diff.

Argo CD hỗ trợ bỏ qua chênh lệch theo đường dẫn JSON hoặc tiêu chí khác. Đoạn cấu hình dưới đây thu hẹp vào một Deployment:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: catalog-api
      namespace: catalog-dev
      jsonPointers:
        - /spec/replicas
```

Bỏ qua diff ở đây chỉ thay đổi cách đánh giá chênh lệch; mặc định không tự làm trường đó biến mất khỏi thao tác apply. Nếu cần tôn trọng quy tắc này trong sync, tìm hiểu `RespectIgnoreDifferences=true`; tùy chọn chỉ có hiệu lực khi đã có live resource, còn tạo mới vẫn áp dụng desired state. [Argo CD Sync Options: Respect ignore differences](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs)

Đừng thêm quy tắc bỏ qua quá rộng để làm giao diện chuyển xanh. Với mỗi ngoại lệ, ghi rõ trường nào được bỏ qua, controller nào quản lý và cách phát hiện lỗi ở phần đã giao quyền. Nếu bỏ qua toàn bộ một cấu trúc quan trọng, trạng thái `Synced` sẽ không còn trả lời được câu hỏi mà nhóm tưởng nó đang trả lời.

## 10. Thực hành quan sát một vòng drift

### Chuẩn bị

Dùng một cluster thử nghiệm và Application `catalog-dev` quản lý Deployment `catalog-api` ở namespace `catalog-dev`. Repo của Application chứa manifest trong mục 2, đã sync thành công, không có HPA hoặc quy tắc bỏ qua `replicas`.

Trong lượt đầu, Application dùng đồng bộ thủ công. Nếu Application được ApplicationSet hay một Application khác quản lý, thay đổi chính sách tại nguồn sở hữu tương ứng để tránh bị ghi đè. Kiểm tra Kubernetes context trước khi chạy các lệnh có thay đổi tài nguyên.

### Bước 1 — Chụp trạng thái ban đầu

```bash
argocd app get catalog-dev --refresh
argocd app diff catalog-dev
kubectl -n catalog-dev get deployment catalog-api
```

Xác nhận revision mà Application đang theo dõi và số replica live. Nếu ban đầu chưa `Synced`, hãy giải quyết diff có sẵn trước để không trộn nhiều nguyên nhân vào cùng thí nghiệm.

### Bước 2 — Tạo lệch bằng thao tác ngoài Git

Lệnh sau thay đổi cluster thử nghiệm:

```bash
kubectl -n catalog-dev scale deployment catalog-api --replicas=3
argocd app get catalog-dev --refresh
argocd app diff catalog-dev
```

Git vẫn yêu cầu `2`, còn live Deployment yêu cầu `3`. Hãy tìm diff ở `spec.replicas`. Do đang đồng bộ thủ công, mong đợi Argo CD báo khác biệt thay vì tự khôi phục ngay.

### Bước 3 — Yêu cầu sync và quan sát lại

```bash
argocd app sync catalog-dev
kubectl -n catalog-dev rollout status deployment/catalog-api --timeout=120s
argocd app get catalog-dev --refresh
```

Quan sát `spec.replicas` về `2`, sau đó kiểm tra sức khỏe rollout. Nếu rollout quá thời gian chờ, giữ lại thông báo lỗi và điều tra Kubernetes; không coi đó là bằng chứng chắc chắn desired/live vẫn khác nhau.

### Bước 4 — So sánh với self-heal

Tại nguồn quản lý Application, bật auto-sync và `selfHeal: true`, giữ `prune: false` cho thí nghiệm này. Đảm bảo thay đổi chính sách đã có hiệu lực rồi thực hiện lại lệnh scale ở bước 2.

Lần này, quan sát số replica có thể trở về `2` mà không chạy `argocd app sync`. Nếu diff biến mất quá nhanh, xem lịch sử hoạt động của Application và sự kiện tài nguyên để nối lại chuỗi nguyên nhân. Kết thúc bằng việc trả chính sách Application về cấu hình thử nghiệm đã thống nhất và xác nhận trạng thái ổn định.

Bảng ghi chép đề xuất:

| Mốc | Desired replicas | Live spec replicas | Sync status | Health | Ai thực hiện thay đổi? |
|---|---:|---:|---|---|---|
| Trước scale | 2 | 2 | Ghi quan sát | Ghi quan sát | Lần sync trước |
| Sau scale | 2 | 3 | Ghi quan sát | Ghi quan sát | `kubectl scale` |
| Sau sync/self-heal | 2 | 2 | Ghi quan sát | Ghi quan sát | Argo CD, rồi Kubernetes controller |

## 11. Khi vận hành: xác định đúng câu hỏi trước khi hành động

Nếu xuất hiện `OutOfSync`, đi theo một chuỗi ngắn:

1. **Xác định đích:** đúng Application, cluster, namespace, source, revision và tham số chưa?
2. **Đọc diff:** tài nguyên nào, trường nào, là thêm/sửa/xóa hay lỗi so sánh?
3. **Xác định chủ ý:** Git vừa đổi có phê duyệt, có thao tác khẩn cấp hay controller hợp lệ đang quản lý trường đó không?
4. **Đọc chính sách:** sync thủ công hay tự động; self-heal/prune và các hạn chế hiện hành thế nào?
5. **Kiểm tra kết quả:** operation, sync status, health và tín hiệu ứng dụng sau thay đổi.

Trong sự cố, chỉnh nóng bằng `kubectl` có thể cần thiết nhưng phải biết vòng điều khiển nào sẽ ghi đè thay đổi. Một bản sửa muốn được duy trì lâu dài cần được phản ánh vào nguồn cấu hình được quản lý, hoặc có quyết định rõ về việc chuyển quyền sở hữu trường/tài nguyên.

Rollback cũng phải được hiểu theo đích đang có hiệu lực: nếu chỉ đưa live về cấu hình cũ nhưng Git vẫn yêu cầu cấu hình mới, vòng đối soát tiếp theo có thể lại đưa hệ thống về đích mới. Với một thay đổi đã được xác định cần hoàn tác lâu dài, hãy cân nhắc commit hoàn tác đúng thay đổi cấu hình rồi theo dõi đầy đủ kết quả triển khai. Hoàn tác manifest không tự hoàn tác dữ liệu hoặc bảo đảm tương thích schema.

## 12. Tự kiểm tra cách hiểu

Hãy tự giải thích bằng chuỗi “desired → live → diff → chính sách → hành động → quan sát” cho các tình huống:

- Git đổi image nhưng auto-sync tắt: điều gì thay đổi trong trạng thái quan sát, điều gì cần quyết định thủ công?
- Git và live cùng có image sai: vì sao `Synced` không chứng minh dịch vụ đang phục vụ tốt?
- Một Pod bị xóa rồi xuất hiện Pod mới: bằng chứng nào cho biết Kubernetes controller hay Argo CD đã hành động?
- Tài nguyên bị xóa khỏi Git trong khi prune tắt: vì sao sync phần còn lại chưa chắc loại bỏ tài nguyên cũ?
- HPA thay replica còn Argo CD liên tục khôi phục: nhóm cần thống nhất quyền sở hữu nào?

Điểm cần nắm là quan hệ giữa trạng thái và quyền hành động. Argo CD quan sát sự chênh lệch theo phạm vi được cấu hình; chính sách quyết định cách sửa; Kubernetes tiếp tục điều khiển workload; sức khỏe và kết quả nghiệp vụ cần được xác minh sau khi cấu hình đã hội tụ.
