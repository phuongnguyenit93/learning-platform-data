# Điều chỉnh polling, requeue và webhook của từng nguồn generator

ApplicationSet cần nhận biết khi nguồn generator thay đổi để sinh hoặc cập nhật đúng tập Application. Cơ chế phát hiện không giống nhau giữa Git, pull request, SCM discovery, cluster registry và dịch vụ plugin.

Điều chỉnh một interval có thể giảm thời gian chờ, nhưng cũng làm tăng lượng request và công việc reconcile. Nếu nút thắt nằm ở cache, hàng đợi hoặc bước sync workload, polling nhanh hơn chưa chắc giúp ứng dụng cập nhật nhanh hơn.

Bài thuộc chương **Vận hành ApplicationSet** của module **DEVOPS_ARGO_CD**, hướng dẫn đọc các nguồn kích hoạt, đặt requeue theo từng generator, cấu hình đường webhook phù hợp và đo kết quả từ nguồn tới Application thay vì chỉ nhìn trạng thái workload.

## 1. Phân biệt phát hiện nguồn, sinh Application và sync workload

Một thay đổi thường đi qua nhiều bước:

```mermaid
flowchart LR
    A[Nguồn generator thay đổi] --> B[Event hoặc polling phát hiện]
    B --> C[ApplicationSet vào hàng đợi]
    C --> D[Đọc nguồn và render tham số]
    D --> E[Tạo hoặc cập nhật Application]
    E --> F[Argo CD đối soát nguồn workload]
    F --> G[Sync theo policy]
    G --> H[Workload đạt trạng thái mong muốn]
```

`requeueAfterSeconds` liên quan lịch xử lý lại của generator/ApplicationSet. Nó không tự là khoảng thời gian đảm bảo workload Healthy.

### Có ba câu hỏi đo lường khác nhau

| Câu hỏi | Bằng chứng nên đọc |
|---|---|
| Nguồn mới đã được generator đọc chưa? | Revision/response nguồn, log và condition của ApplicationSet |
| Application đã được tạo/cập nhật đúng chưa? | Spec/metadata và tập danh tính Application |
| Workload đã được sync và hoạt động chưa? | Revision/operation của Application và resource live |

Nếu lab đang dùng manual sync, ApplicationSet có thể đã cập nhật Application trong khi workload vẫn giữ trạng thái cũ. Đây không tự là lỗi polling.

### Revision được theo dõi quyết định thay đổi nào có liên quan

Một Git generator pin commit không tự nhận commit mới của main. Một PR generator có filter label không coi mọi PR mới là thành viên. Một cluster selector chỉ quan tâm tập registry phù hợp với điều kiện.

Xác minh scope/ref/filter trước khi giảm interval để xử lý một thay đổi vốn không thuộc nguồn đang được theo dõi.

## 2. Polling, requeue và event là các khái niệm khác nhau

**Polling** là kiểm tra lại một nguồn để tìm thay đổi. **Requeue** là đưa ApplicationSet vào lịch xử lý lại. **Event** từ Kubernetes hoặc webhook có thể đưa đối tượng vào hàng đợi sớm hơn lịch định kỳ.

Một reconcile có thể được kích hoạt vì nhiều nguyên nhân, không chỉ vì timer của một generator.

### Interval không phải một luồng cron độc lập cho từng nguồn

ApplicationSet reconcile xử lý cấu hình generator để tính tập Application mong muốn. Khi nhiều nguồn nằm trong cùng cấu trúc, lịch nhanh của một nguồn có thể làm cả vòng tính lại chạy thường xuyên hơn người viết dự kiến.

Không đọc `git: 60` và `plugin: 600` như hai scheduler độc lập chắc chắn chỉ gọi riêng từng dịch vụ vào đúng thời điểm ấy.

### Không đặt requeue ở một vị trí tùy ý

Ví dụ Git:

```yaml
generators:
  - git:
      repoURL: https://git.example.com/platform/catalog.git
      revision: main
      requeueAfterSeconds: 180
      files:
        - path: registrations/dev/catalog.json
```

Field thuộc cấu hình loại generator tương ứng. Không thêm nó ở `spec.template`, `spec.template.spec.syncPolicy` hoặc mọi generator không hỗ trợ rồi chờ có cùng hiệu lực.

### Lịch khi có lỗi có thể khác lịch thành công

Controller có đường xử lý validation/generation error và retry riêng. Một interval 60 giây trong YAML không chứng minh mọi lỗi được thử lại đúng mỗi 60 giây.

Đọc condition, error và lịch thực trong log theo phiên bản đang chạy. Không tăng tốc retry hàng loạt khi nguồn đang rate limit hoặc credential đã hết hiệu lực.

## 3. Bảng định hướng theo từng nguồn generator

Những mặc định dưới đây phản ánh tài liệu/mã hiện hành để nhận diện, không thay việc kiểm kê bản cài:

| Generator | Cơ chế chính cần nghĩ tới | Mốc mặc định thường gặp và điều chỉnh |
|---|---|---|
| List | Thay ApplicationSet/source đang quản lý manifest | Không có polling nguồn ngoài riêng cho List inline |
| Cluster | Event từ cluster Secret/registry được theo dõi | Không đặt lịch Git/PR cho nguồn này |
| Git directory/file | Requeue định kỳ, repo-server/cache, webhook hỗ trợ | Thường 3 phút; có requeueAfterSeconds |
| Pull Request | API provider, requeue và PR/MR webhook hỗ trợ | Thường 30 phút; có requeueAfterSeconds |
| SCM Provider | Quét repository/branch qua API provider | Thường 30 phút; kiểm tra field/version hỗ trợ |
| Cluster Decision Resource | Đọc resource quyết định theo requeue | Thường 3 phút; có requeueAfterSeconds |
| Plugin | Gọi dịch vụ HTTP theo requeue | Thường 30 phút; có requeueAfterSeconds |
| Matrix/Merge | Tổng hợp lịch các generator con | Cần xem lịch nhỏ nhất có hiệu lực và toàn bộ chi phí tính lại |

### List inline không tự tìm dữ liệu mới trong Git

Nếu ApplicationSet dùng List và manifest đó nằm trong Git, cần cơ chế GitOps quản trị cập nhật CR ApplicationSet. List đọc elements đang có trong CR, không tự có một vòng Git fetch vì file được lưu ở repository.

Mã List không yêu cầu requeue định kỳ riêng. [List generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/list.go).

### Cluster generator có đường event riêng

Mã Cluster generator sử dụng sự kiện cluster Secret để đưa những ApplicationSet liên quan vào xử lý lại, thay vì polling Git. [Cluster generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/cluster.go).

Nếu label registry đổi mà kết quả không đổi, kiểm tra Secret/selector và phạm vi controller trước khi thêm một field timer không thuộc schema.

### Không có một mặc định toàn cục thay mọi loại nguồn

Cấu hình default requeue của controller được những generator tương ứng sử dụng. PR/SCM/Plugin có thể có mặc định riêng trong mã; không suy thay một key toàn cục sẽ đổi tất cả chúng cùng một cách.

Ưu tiên biểu đạt interval tại nguồn cần thay khi có field hỗ trợ và nhu cầu thực sự chỉ thuộc nguồn đó.

## 4. Git generator: interval, ref và revision cache

Ví dụ chọn 180 giây:

```yaml
git:
  repoURL: https://git.example.com/platform/catalog.git
  revision: main
  files:
    - path: registrations/dev/catalog.json
  requeueAfterSeconds: 180
```

Git generator lấy danh sách/file qua repo-server. Revision cache có thể khiến lần kiểm tra chưa nhìn thấy commit mới ngay dù vòng reconcile đã chạy. [Git Generator — Git Polling Interval](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-polling-interval).

### Giảm interval trước khi đo cache có thể chỉ tăng công việc

Nếu ApplicationSet kiểm tra mỗi 30 giây nhưng lần đọc vẫn giải quyết nhánh qua cache còn hiệu lực, tăng số vòng kiểm tra không tự đảm bảo đọc SHA mới mỗi vòng.

Xác định controller đã chạy chưa, nguồn đã trả revision nào và cache nào liên quan. Đừng đổi mọi timeout/cache toàn hệ thống chỉ vì một app chưa được tạo.

### Generator revision khác workload revision

Một file dữ liệu ở catalog/main có thể tham chiếu workload tại SHA cụ thể. Phát hiện file mới và Argo CD đọc revision workload là hai bước khác nhau.

Khi điều tra, ghi cả revision catalog và targetRevision cuối trong Application. Chỉ thấy workload chưa đổi không cho biết generator đang chậm hay người dùng chưa sync.

### Khoảng mặc định toàn cục cần xét phạm vi

Bản cài có thể khai báo trong nguồn `argocd-cmd-params-cm`:

```yaml
data:
  applicationsetcontroller.requeue.after: "3m"
```

Đây là ví dụ key cấu hình controller; `"3m"` là duration, khác field requeueAfterSeconds nhận số giây. Kiểm tra cách Helm/operator/manifests đưa cấu hình vào process và quy trình nạp lại tương ứng. [argocd-cmd-params-cm example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/).

Không chỉ xác nhận ConfigMap đã đổi rồi kết luận controller đang dùng giá trị mới.

## 5. Pull Request và SCM Provider: nghĩ theo ngân sách API

PR generator truy vấn PR/MR của repository và trả bộ tham số theo filter. SCM Provider có thể quét nhiều repository và branch nên số request mỗi vòng không bằng số ApplicationSet.

Ví dụ một phần cấu hình PR GitHub:

```yaml
pullRequest:
  github:
    owner: example-org
    repo: preview-lab
    labels:
      - preview
    tokenRef:
      secretName: preview-provider-token
      key: token
  requeueAfterSeconds: 600
```

Secret thật được cung cấp qua cơ chế quản trị credential; không lưu token trong manifest này.

### PR dùng webhook cho đúng sự kiện membership và revision

Webhook cần bao phủ những sự kiện liên quan như mở/đóng PR, đổi label hoặc cập nhật nội dung theo provider và phiên bản. Chỉ nhận push event có thể chưa phản ánh việc một PR được gắn/bỏ label preview.

Tài liệu PR mô tả polling mặc định và các sự kiện webhook GitHub/GitLab được hỗ trợ. [Pull Request Generator — Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/#webhook-configuration).

### SCM discovery không mặc nhiên dùng mọi webhook của PR

Không coi webhook PR đã chạy là bằng chứng việc tạo repository mới hoặc thêm branch trong SCM Provider sẽ được phát hiện ngay. Xác minh khả năng sự kiện cụ thể của nguồn/provider và giữ polling phù hợp cho các thay đổi chưa có đường event.

Mã SCM Provider hiện hành có requeueAfterSeconds và default 30 phút. [SCM Provider generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/scm_provider.go).

### Tần suất thấp hơn không sửa credential hoặc filter sai

Một token thiếu quyền đọc repository, lỗi TLS hay filter không khớp cần được sửa tại lớp tương ứng. Giảm interval không tạo thêm quyền hoặc làm label khác nhau trở thành cùng một giá trị.

Khi provider rate limit, ghi credential scope, endpoint, response/rate-limit và lượng request thực; không tự trả danh sách rỗng thành công để che lỗi nguồn.

## 6. Decision Resource và Plugin: requeue không thay chất lượng nguồn

Ví dụ Decision Resource:

```yaml
clusterDecisionResource:
  configMapRef: placement-decision-contract
  name: workload-lab-decision
  requeueAfterSeconds: 180
```

Generator kiểm tra resource quyết định đã được tích hợp đúng; interval không khiến controller placement bên ngoài cập nhật status nhanh hơn. [Cluster Decision Resource Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster-Decision-Resource/).

### Plugin có timeout request riêng

```yaml
plugin:
  configMapRef:
    name: catalog-generator-plugin
  input:
    parameters:
      profile: training
  requeueAfterSeconds: 300
```

ConfigMap plugin có thể đặt requestTimeout theo giây cho một lần gọi HTTP. Đây không phải cùng tham số với interval kiểm tra lại. Hợp đồng HTTP và lịch kiểm tra của Plugin được mô tả tại [Plugin Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/).

### Không polling nhanh hơn tốc độ dữ liệu có ích một cách mù quáng

Nếu upstream chỉ phát hành snapshot mỗi 10 phút, gọi plugin mỗi 5 giây có thể tăng tải mà dữ liệu không mới hơn. Đo độ tươi nguồn và chi phí xử lý trước khi chọn interval.

Code plugin cần xử lý gọi lặp lại ổn định. Không đặt một side effect cấp phát/migration vào mỗi lần getparams mà chưa có cơ chế điều phối riêng.

### Giữ kết quả rỗng khác lỗi nguồn

Decision không có cluster hoặc plugin trả output.parameters rỗng có thể thay đổi membership. Timeout/403/JSON lỗi không nên được diễn giải thành “không còn app” chỉ để controller nhìn có vẻ thành công.

Kiểm chứng behavior thực của bản cài và lifecycle policy trong lab khi nguồn rỗng hoặc lỗi; không thử bằng cách làm rỗng dữ liệu production.

## 7. Matrix, Merge và nhiều generator dùng lịch chung của ApplicationSet

Cấu trúc kết hợp cần được đánh giá cả requeue lẫn số lần gọi nguồn.

Giả sử Matrix dùng PR và Plugin:

```text
PR requeue: 600 giây
Plugin requeue: 60 giây
Một vòng có 20 PR cần bổ sung dữ liệu plugin
```

Không mặc định PR chỉ bị đọc mỗi 600 giây, còn Plugin chạy độc lập mỗi 60 giây. Vòng tính lại ApplicationSet có thể truy vấn các nguồn và gọi plugin nhiều lần theo cấu trúc tham số.

### Lịch nhỏ nhất có thể kéo các nguồn khác chạy cùng

Mã Matrix và Merge lấy khoảng requeue nhỏ nhất có hiệu lực từ các generator con, bỏ qua nguồn không yêu cầu lịch định kỳ riêng. [Matrix scheduling implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/matrix.go), [Merge scheduling implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/merge.go).

Khi cấu trúc lồng nhau, tính lịch từ những nguồn thật được sử dụng. Không chỉ xem một requeueAfterSeconds ở cấp gần đầu file.

### Event cũng kích hoạt cả vòng đối soát

Webhook hoặc Kubernetes event có thể gây vòng xử lý sớm hơn timer. Một nguồn có interval dài vẫn có thể được đọc trong vòng do nguồn khác kích hoạt.

Nếu thật sự cần cách ly tải/lifecycle, có thể phải cân nhắc cấu trúc ApplicationSet hoặc dịch vụ/cache nguồn, không chỉ đổi timer.

### Ước lượng chi phí theo fan-out

Một request tới provider có thể phân trang. Một generator plugin phía sau Matrix có thể nhận request cho từng bộ đầu vào. Chi phí mỗi vòng phải được đo theo repository/PR/branch/cluster thực, không lấy một đơn vị cố định cho mọi generator.

Ghi cả số Application kết quả để biết một thay đổi polling có làm hệ thống xử lý tập lớn hơn ngoài ý định không.

## 8. Webhook của ApplicationSet là một đường riêng

Webhook có thể giảm thời gian chờ polling cho nguồn/sự kiện được hỗ trợ. Cần cấu hình đường tới webhook server của ApplicationSet, không chỉ webhook API server dành cho Application.

Ví dụ sơ đồ routing:

```text
GitHub/GitLab
→ HTTPS host dành cho ApplicationSet
→ /api/webhook
→ Ingress/Gateway đã xác minh
→ Service webhook ApplicationSet
→ controller enqueue các ApplicationSet liên quan
```

Tên Service/port phụ thuộc bản cài; đọc inventory thực tế và cấu hình chart/manifests trước khi tạo route.

### Cùng path không có nghĩa cùng backend

Hai host có thể cùng dùng `/api/webhook` nhưng đi tới các service khác nhau. Một request tới Argo CD API server thành công chưa chứng minh ApplicationSet webhook đã nhận.

Tài liệu Git generator phân biệt hai webhook và hướng dẫn event, JSON content type, shared secret. [Git Generator — Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#webhook-configuration).

### Payload kích hoạt refresh không tự là nguồn manifest được tin cậy

Webhook là tín hiệu yêu cầu kiểm tra nguồn liên quan. Không xem nó như một API được phép gửi manifest tùy ý để deploy mà bỏ Git/provider/source policy.

Việc có chữ ký hợp lệ không thay quyền commit, review hoặc filter của generator.

### Chọn event theo câu hỏi cần phát hiện

| Nguồn/thay đổi | Event cần đánh giá |
|---|---|
| Git directory/file thay trên ref được theo dõi | Push và khả năng mapping repo/ref của bộ nhận |
| PR/MR mở hoặc đóng | Event vòng đời PR/MR được hỗ trợ |
| PR đổi label quyết định membership | Event label/update theo provider |
| PR có commit mới | Event synchronize/update theo provider |
| Nguồn Plugin/Decision tùy biến | Không tự giả định webhook Git/PR có ý nghĩa cho nguồn này |

Đừng đăng ký mọi event chỉ để thử cho chắc. Bắt đầu từ loại thay đổi và khả năng hỗ trợ đã xác minh của bản cài.

## 9. Credential webhook khác credential đọc nguồn

Có hai chiều xác thực:

```text
Provider → webhook server: chữ ký/shared secret xác thực sự kiện
Controller → Git/provider/plugin: credential đọc dữ liệu hoặc gọi API
```

Một webhook hợp lệ không cấp cho controller quyền đọc private repository. Một token đọc repository tốt cũng không tự xác thực request webhook đi vào từ Internet.

### Khai báo secret bằng cơ chế quản trị đang dùng

Với cấu hình được tài liệu mô tả, key webhook provider nằm trong argocd-secret, chẳng hạn webhook.github.secret hoặc webhook.gitlab.secret. Cung cấp giá trị qua secret manager/GitOps secret mechanism phù hợp, không ghi plaintext thật vào ví dụ hoặc Git.

Nạp lại thành phần nhận theo hướng dẫn đúng phiên bản/cách cài. Kiểm chứng request mới được xác thực sau thay đổi, không chỉ xác nhận object Secret đã có key.

### Quan sát delivery trước rồi mới kết luận reconcile

Ghi delivery ID, thời điểm, event/action, repository/ref, HTTP status và backend đã nhận. Sau đó nối tới log reconcile của đúng ApplicationSet và nội dung Application sau xử lý.

HTTP 2xx chỉ là một bước bằng chứng. Event có thể không liên quan ref/filter, hoặc reconcile xảy ra nhưng nguồn/cache chưa trả dữ liệu mới.

### Giữ polling làm đường kiểm tra lại có chủ đích

Webhook có thể mất, chậm hoặc được cấu hình thiếu loại event. Đừng dùng một giá trị như 0 để tắt polling đồng loạt nếu schema/implementation không định nghĩa rõ ý nghĩa và chưa kiểm chứng khả năng phục hồi.

Chọn interval kiểm tra lại phù hợp ngân sách nguồn và nhu cầu vận hành; không suy “đã có webhook” đồng nghĩa không còn cần xét tính đầy đủ của sự kiện.

## 10. Chọn interval theo mục tiêu và chi phí

Định nghĩa mục tiêu trước, ví dụ:

```text
Thay đổi đăng ký dev nên xuất hiện trong Application trong vài phút.
PR preview cần phản hồi nhanh sau event hợp lệ.
Quét repository toàn organization có thể chấp nhận chậm hơn.
Workload production chỉ sync theo quy trình phát hành đã chọn.
```

Mục tiêu phải tách thời gian cập nhật Application với thời gian rollout ứng dụng.

### Một phép ước lượng tải đơn giản

Nếu có N ApplicationSet tương tự, mỗi vòng cần Q request và interval là T giây, tải trung bình nền xấp xỉ:

```text
request/giây ≈ N × Q / T
```

Ví dụ N=100, Q=10, T=300 cho khoảng 3,3 request/giây, chưa tính webhook, retry, phân trang biến động hoặc generator kết hợp.

Giảm T từ 300 xuống 30 làm phần tải này tăng khoảng 10 lần trong mô hình đơn giản. Đây là phép ước lượng, không thay đo lường trên provider và controller thật.

### Độ trễ không chỉ gồm thời gian chờ timer

Có thể phân tích:

```text
Nguồn cập nhật
+ chờ polling/event
+ queue và rate limiting
+ giải quyết ref/cache, đọc API và sinh tham số
+ ghi Application
+ render/sync/rollout workload nếu có
```

Nếu queue dài hoặc nguồn đang 429/timeout, giảm interval có thể tạo thêm cạnh tranh. Nếu nguồn đã mới nhưng manual sync chưa thực hiện, interval không giải quyết bước còn lại.

### Thay một nhóm nhỏ, giữ phương án quay lại

Ưu tiên một ApplicationSet hoặc một nhóm cùng nguồn để đo. Ghi cấu hình trước/sau, phạm vi, số lần kiểm tra, độ trễ quan sát và tỷ lệ lỗi.

Khi kết quả đạt mục tiêu với tải chấp nhận được, mới mở rộng phạm vi. Không cần sửa mặc định toàn cục cho mọi generator chỉ vì một nhóm dev có yêu cầu nhanh hơn.

## 11. Quan sát lịch thực và độ tươi dữ liệu

ApplicationSet condition giúp đọc lỗi sinh tham số hoặc validation. Log reconcile giúp thấy thời điểm bắt đầu/kết thúc và requeue dự kiến theo phiên bản.

Controller có thể xử lý event/validation theo những đường khác nhau, nên log không nhất thiết khớp một chuỗi thời gian đều đặn tuyệt đối. [ApplicationSet controller implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/controllers/applicationset_controller.go).

### Đừng dùng lastTransitionTime như bộ đếm mọi vòng kiểm tra

Một condition giữ nguyên True có thể không đổi transition time qua nhiều lần reconcile. Muốn biết mỗi vòng chạy, dùng log/metric phù hợp thay vì chỉ đọc một timestamp condition không đổi.

Tương tự, annotation refresh bị gỡ chỉ cho thấy đã có bước xử lý tương ứng; vẫn cần kiểm tra kết quả nguồn và Application cuối.

### Một số metric hữu ích

| Metric theo tài liệu | Câu hỏi hỗ trợ |
|---|---|
| argocd_appset_reconcile | Vòng reconcile mất bao lâu? |
| argocd_appset_info | ApplicationSet có trạng thái cập nhật tài nguyên thế nào? |
| argocd_appset_owned_applications | Tập app do nó sở hữu có thay đổi không? |

Đối chiếu metric/label thực sự được expose ở phiên bản đang chạy. Metric reconcile không tự đo đầy đủ thời gian từ commit tới workload Healthy. [Application Set Controller metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/#application-set-controller-metrics).

### Ghi timeline đủ để phân loại chậm

```text
T0: nguồn chính thức có thay đổi, SHA/PR/snapshot cụ thể
T1: webhook nhận event nếu có
T2: reconcile ApplicationSet xử lý nguồn
T3: Application có spec/metadata mong muốn
T4: sync bắt đầu nếu được thực hiện
T5: workload đạt trạng thái cần quan sát
```

So sánh T3−T0 cho độ trễ cập nhật Application. Chỉ gộp tới T5 nếu câu hỏi thực sự là thời gian triển khai đầu cuối và policy sync cho phép.

## 12. Lab Git file: đo polling mà chưa sync workload

Dùng instance lab riêng, repository thật và namespace workload polling-lab-dev đã được cấp. Project polling-generator-lab cho phép đúng repo, ConfigMap và destination lab; người thực hiện có quyền đọc/cập nhật nguồn ApplicationSet theo quy trình lab.

File `registrations/catalog.json`:

```json
{
  "name": "catalog",
  "workloadPath": "workloads/catalog",
  "revision": "main",
  "releaseMarker": "poll-v1"
}
```

ApplicationSet:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: polling-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/training/polling-labs.git
        revision: main
        requeueAfterSeconds: 180
        files:
          - path: registrations/catalog.json
  template:
    metadata:
      name: 'polling-{{.name}}'
      annotations:
        example.com/release-marker: '{{.releaseMarker}}'
    spec:
      project: polling-generator-lab
      source:
        repoURL: https://git.example.com/training/polling-labs.git
        targetRevision: '{{.revision}}'
        path: '{{.workloadPath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: polling-lab-dev
```

Thay URL thống nhất. Workload path chứa ConfigMap riêng của lab; chưa bật automated sync. releaseMarker nằm trên Application để quan sát bước sinh mà không cần đợi rollout.

### 12.1. Xác minh baseline

Sau khi nguồn đã được đưa vào lab, đọc:

```bash
kubectl get applicationset polling-lab -n argocd -o yaml
kubectl get application polling-catalog -n argocd -o yaml
```

Application dự kiến có marker poll-v1, đúng project/repo/path/namespace. Xác minh không có webhook lab đang kích hoạt phép đo polling đầu tiên, hoặc ghi rõ những event khác có thể tác động.

### 12.2. Đổi marker và ghi timeline

Đổi releaseMarker thành poll-v2, commit/push vào đúng main và ghi SHA/thời điểm nguồn chính thức có thay đổi. Không sửa CR ApplicationSet hoặc tự annotate refresh trong cùng phép đo.

Theo dõi log reconcile và Application cho tới khi marker mới xuất hiện. Ghi T0/T2/T3, revision thực và các yếu tố cache/queue quan sát được.

Một lần cập nhật nhanh có thể trùng thời điểm sắp tới lượt poll; nó chưa chứng minh mọi lần sẽ có độ trễ ấy. So sánh một số thay đổi nhỏ độc lập nếu cần đánh giá khoảng dao động.

### 12.3. Thử 60 giây cho riêng nguồn lab

Sửa requeueAfterSeconds thành 60 tại nguồn quản trị ApplicationSet, áp dụng và xác minh process/object đã nhận cấu hình. Việc sửa spec có thể tự kích hoạt reconcile, nên chờ baseline ổn định rồi tạo một commit marker mới cho phép đo tiếp.

So sánh độ trễ cập nhật Application, số request và reconcile duration. Không kết luận chỉ từ lần reconcile ngay sau khi đổi interval.

Không đổi timeout.reconciliation hoặc mọi global key cùng lúc; nếu cần điều tra cache, thực hiện thành phép thử riêng có bằng chứng.

### 12.4. Refresh có chủ đích là phép thử khác

Trong một thay đổi riêng, có thể yêu cầu refresh:

```bash
kubectl annotate applicationset polling-lab -n argocd argocd.argoproj.io/application-set-refresh=true --overwrite
```

Cơ chế Git refresh được mô tả để resolve ref ngoài revision cache tương ứng. Nó không sync workload và không phải phép đo polling tự nhiên.

Kiểm tra annotation được xử lý, nguồn/marker mới đã vào Application và lỗi cụ thể nếu còn. Không gọi refresh liên tục để che một cấu hình nguồn hoặc timer chưa được hiểu.

## 13. Lab webhook: đối chiếu delivery với kết quả Application

Chuẩn bị host HTTPS trỏ đúng ApplicationSet webhook service của lab, provider shared secret được cấp và nạp theo bản cài. Với GitHub, payload JSON và push event phù hợp nguồn Git; với PR/MR, thêm event mà bộ sinh cần như phần 5.

### 13.1. Kiểm tra route và receiver

Ghi host/path, Service/port thực, thành phần kết thúc TLS và thành phần xác thực webhook. Dùng công cụ inventory của cluster để xác nhận backend; không suy chỉ từ tên DNS có chữ argocd.

Gửi thay đổi marker mới qua Git/provider theo nguồn được theo dõi. Đọc delivery ID, thời điểm/status, log receiver/reconcile và marker trên Application.

Nếu webhook tới API server khác, sửa route về đúng receiver theo thiết kế. Không giảm polling để coi cấu hình webhook đã thành công.

### 13.2. Không dùng 2xx làm tiêu chí duy nhất

Một kết quả đầy đủ cần nối được:

```text
Event đúng repo/ref/action
→ đúng receiver ApplicationSet chấp nhận
→ đúng ApplicationSet xử lý
→ đúng nguồn/revision được đọc
→ Application nhận marker/spec mong muốn
```

Nếu mục tiêu là workload, thực hiện sync lab sau khi xác minh nguồn và diff rồi đo thêm T4/T5. Không tự gộp hai bước vào một kết quả “webhook deploy thành công”.

### 13.3. Kiểm tra polling khi webhook không tới

Trong môi trường lab đã có kế hoạch, tạo một thay đổi không gửi delivery hoặc tạm tắt riêng đường event lab, giữ polling hợp lệ. Quan sát nguồn vẫn được phát hiện theo cơ chế kiểm tra lại.

Phục hồi cấu hình webhook sau phép thử và ghi lại kết quả. Không thay route dùng chung production hoặc xóa credential để giả lập mất event.

## 14. Rollout cấu hình và điều tra sự cố

Trước thay đổi, ghi:

```text
Phiên bản controller, CLI và CRD:
Generator/provider/source scope:
Interval từng nguồn, mặc định toàn cục liên quan:
Generator kết hợp và lịch hiệu lực:
Cache/timeout/rate-limit liên quan:
Webhook host/backend/event/secret mechanism:
Nguồn Git/Helm/operator quản lý cấu hình:
Mục tiêu độ trễ, baseline tải và phương án phục hồi:
```

### Các lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Poll nhanh hơn nhưng không thấy commit mới | Ref, cache, nguồn thật được đọc và queue |
| PR label đổi nhưng app không đổi | Event label/update, filter và quyền provider |
| SCM quét gây rate limit | Số repo/branch, phân trang, token scope và interval |
| Plugin bị gọi nhiều hơn dự kiến | Matrix fan-out, interval nhỏ nhất và event toàn ApplicationSet |
| List không tự cập nhật từ Git | Cơ chế đưa manifest ApplicationSet mới vào cluster |
| Webhook trả 2xx nhưng app không đổi | Receiver, mapping repo/ref/action, log reconcile và kết quả nguồn |
| Cấu hình CM đổi mà lịch không đổi | Nguồn cài đặt, env/args hiệu lực và việc nạp lại process |
| Log không chạy đều theo timer | Event/retry/queue và thời gian xử lý thực |
| App cập nhật nhưng workload cũ | Manual/auto-sync, source revision và operation workload |
| Polling tăng làm app biến mất sớm hơn | Membership nguồn và lifecycle policy, không chỉ timer |

### Đổi lịch không đổi chính sách xóa

Khi PR đóng, file rời pattern hoặc cluster rời tập chọn, Application có thể rời tập mong muốn sớm hơn vì phát hiện nhanh hơn. Tác động xóa vẫn phải xét ApplicationSet policy, ownership/finalizer và dữ liệu cần giữ.

Không dùng interval dài như một biện pháp bảo vệ dữ liệu. Chốt lifecycle độc lập với tốc độ phát hiện nguồn.

### Khôi phục đúng nguồn có thẩm quyền

Nếu interval mới làm tăng lỗi/tải mà không cải thiện mục tiêu, phục hồi giá trị tại Git/Helm/operator đang quản lý cấu hình rồi xác minh hiệu lực. Đừng chỉ patch live để rồi nguồn quản trị ghi lại.

Trước khi tăng concurrency hoặc giảm cache toàn hệ thống, cần có bằng chứng nút thắt tương ứng. Một thay đổi timer thất bại không tự chứng minh mọi thành phần cần tăng tốc.

## 15. Kết quả cần đạt

Bạn cần xác định từng generator nhận event hay polling nào, đặt requeue ở đúng field và hiểu lịch kết hợp có thể làm nhiều nguồn cùng được tính lại. Đồng thời phải phân biệt webhook ApplicationSet với webhook API server, credential webhook với credential đọc nguồn và interval với timeout/sync policy.

Một cấu hình vận hành tốt đáp ứng mục tiêu độ tươi dữ liệu với lượng request chấp nhận được, có timeline từ nguồn tới Application và có đường kiểm tra lại khi event không tới. Khi điều chỉnh, đo đúng lớp bị chậm và mở rộng thay đổi sau khi đã kiểm chứng phạm vi nhỏ.