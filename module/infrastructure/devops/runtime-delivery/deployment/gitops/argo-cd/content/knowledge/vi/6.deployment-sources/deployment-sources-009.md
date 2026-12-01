# Cấu hình webhook và đối chiếu vai trò với cơ chế thăm dò định kỳ

Argo CD có thể phát hiện thay đổi Git qua thăm dò định kỳ hoặc nhận webhook do Git provider gửi. Webhook giúp yêu cầu đối soát sớm khi có sự kiện, còn polling vẫn hữu ích khi sự kiện không tới được hoặc cấu hình webhook gặp sự cố.

Điểm quan trọng là phân biệt **phát hiện thay đổi**, **refresh/đối chiếu** và **sync**. Một webhook được nhận thành công không có nghĩa ứng dụng đã được triển khai, và không tự bật automated sync. Bài này cấu hình GitHub làm ví dụ, kiểm chứng luồng sự kiện và so sánh với polling trong một lab riêng.

## 1. Hai cách khởi động việc kiểm tra nguồn

### 1.1. Polling: Argo CD chủ động kiểm tra theo lịch

Argo CD định kỳ kiểm tra nguồn đang được Application theo dõi. Nếu nhánh đã có commit mới, hệ thống lấy manifest tương ứng và đối chiếu với live state. Không cần Git provider kết nối vào Argo CD cho luồng polling này.

Tài liệu hiện hành mô tả cấu hình mặc định `timeout.reconciliation: 120s` và `timeout.reconciliation.jitter: 60s`, tức có thêm độ trễ ngẫu nhiên tối đa 60 giây để phân tán lịch kiểm tra. Cách nói “khoảng ba phút” là mô tả lịch kiểm tra thông thường, không phải cam kết mọi ứng dụng được triển khai trong ba phút. Hàng đợi, truy cập Git và render còn cần thời gian. [Argo CD polling FAQ](https://argo-cd.readthedocs.io/en/stable/faq/#how-often-does-argo-cd-check-for-changes-to-my-git-or-helm-repository)

### 1.2. Webhook: Git provider báo có sự kiện

Khi có push thuộc loại sự kiện đã đăng ký, provider gửi HTTP request đến Argo CD. Handler kiểm tra sự kiện, tìm các Application phù hợp và yêu cầu refresh; controller tiếp tục đối soát nguồn theo cấu hình Application.

Luồng khái niệm:

```text
Git push
   -> Git provider gửi webhook
   -> Argo CD nhận và xử lý sự kiện
   -> yêu cầu refresh Application phù hợp
   -> đọc revision và render manifest
   -> so với live state
   -> sync nếu policy/quyền/điều kiện cho phép
```

Payload webhook là tín hiệu kích hoạt; nguồn manifest vẫn là Git mà Application đã khai báo. Webhook không thay credentials đọc repository, không mang quyền Kubernetes đích và không phải một lệnh apply bất kỳ manifest nào được gửi đến.

## 2. Refresh không đồng nghĩa sync

| Trạng thái cấu hình | Sau khi phát hiện một thay đổi manifest thực sự |
| --- | --- |
| Manual sync | Argo CD có thể cập nhật kết quả so sánh và báo `OutOfSync`; người được phép quyết định sync |
| Automated sync bật | Controller có thể khởi động sync theo policy và các điều kiện vận hành |
| Revision cố định ở commit cũ | Một push mới lên nhánh không tự thay commit mà Application đang yêu cầu |
| Commit mới không đổi đầu ra manifest | Có revision mới nhưng không nhất thiết có khác biệt resource |

Automated sync có các quy tắc riêng về trạng thái ứng dụng, revision/parameters, retry, self-heal và các điều kiện hạn chế. Webhook không bỏ qua các quy tắc đó. Nếu operation thành công, health và hoạt động thực tế của workload vẫn cần được kiểm tra riêng. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Vì vậy câu “webhook trả 200 nhưng chưa deploy” chưa mô tả một lỗi hoàn chỉnh. Trước hết xác nhận Application theo dõi đúng nguồn/ref, refresh đã xử lý xong, manifest có thay đổi và policy có yêu cầu tự sync hay không.

## 3. Chuẩn bị endpoint và hai chiều mạng

Endpoint Git webhook thông thường của Argo CD là:

```text
https://argocd.example.com/api/webhook
```

Thay host bằng URL instance thực tế. Nếu hệ thống phục vụ Argo CD qua prefix/proxy riêng, phải dùng đường dẫn bên ngoài được cấu hình để request tới đúng handler `/api/webhook`. Không dùng URL trang UI của một Application làm webhook URL. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/)

Kiểm tra hai chiều kết nối độc lập:

| Chiều | Điều cần có |
| --- | --- |
| Git provider → Argo CD webhook | DNS, route, HTTPS hợp lệ và ingress/proxy cho HTTP POST tới handler |
| Argo CD → Git repository | DNS/egress/proxy, CA hoặc known hosts và credentials đọc Git nếu cần |

Một instance Argo CD chỉ truy cập qua port-forward trên laptop thường không nhận được request trực tiếp từ GitHub.com. Với Git provider nội bộ, cần đường mạng từ hệ thống gửi webhook tới endpoint. Chọn phương án mạng được tổ chức chấp nhận; bài học không yêu cầu mở toàn bộ UI quản trị ra Internet.

Nếu proxy yêu cầu đăng nhập SSO trước mọi request, provider có thể nhận trang login thay vì response webhook. Cần route webhook phù hợp với xác thực sự kiện của nó, bảo toàn body/header cần thiết và không thay payload trước khi kiểm tra chữ ký.

Một lần mở URL bằng trình duyệt chỉ kiểm tra được một phần DNS/TLS/route theo HTTP GET. Nó không chứng minh provider gửi đúng HTTP POST có loại sự kiện và chữ ký hợp lệ.

## 4. Thiết lập shared secret cho GitHub

### 4.1. Secret webhook khác credentials clone Git

Tạo chuỗi bí mật ngẫu nhiên riêng cho việc xác minh webhook, lưu bằng cơ chế quản lý bí mật của đội và cấu hình giống nhau ở hai phía. Không dùng access token đọc Git làm webhook secret chỉ để tái sử dụng một giá trị.

GitHub dùng secret để ký payload; chữ ký SHA256 được gửi trong header `X-Hub-Signature-256`. Việc xác minh giúp nhận diện request được gửi với secret đúng và payload không bị thay đổi. Argo CD thực hiện phần xử lý webhook; bạn không cần viết một server xác minh mới cho lab. [Validating webhook deliveries](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)

### 4.2. Cấu hình khóa tại Argo CD

Với GitHub, khóa mặc định trong Secret `argocd-secret` là `webhook.github.secret`. Ví dụ fragment cấu hình:

```yaml
stringData:
  webhook.github.secret: REPLACE_WITH_GENERATED_WEBHOOK_SECRET
```

Đây là **fragment cần hợp nhất vào nguồn quản lý Secret hiện có**, không phải file hoàn chỉnh để tạo lại `argocd-secret`. Placeholder phải được thay qua cơ chế giữ bí mật phù hợp, không commit secret thật dạng rõ vào Git. Giữ các key khác của Secret đang được bộ cài sử dụng.

Nếu Secret do Helm hoặc một cơ chế quản lý bí mật tạo ra, cập nhật đúng nguồn đó rồi xác nhận cấu hình đã được áp dụng. Không xuất toàn bộ Secret hoặc token vào log/ticket chỉ để chứng minh webhook đã được cấu hình.

Một số khóa theo provider khác có tên riêng:

| Provider | Khóa cấu hình thông thường |
| --- | --- |
| GitHub | `webhook.github.secret` |
| GitLab | `webhook.gitlab.secret` |
| Bitbucket Server/Data Center | `webhook.bitbucketserver.secret` |
| Gogs | `webhook.gogs.secret` |

Không mặc định mọi provider đều xác minh bằng cùng header hoặc cơ chế GitHub. Bitbucket Cloud và Azure DevOps có hướng dẫn riêng. Đối chiếu tài liệu đúng provider/phiên bản trước khi chuyển cấu hình. [Webhook secrets trong Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/#2-configure-argo-cd-with-the-webhook-secret-optional)

## 5. Tạo webhook ở repository GitHub

Với repository lab mà bạn có quyền quản trị webhook:

1. Mở Settings → Webhooks → Add webhook.
2. Đặt Payload URL là endpoint Argo CD đã chuẩn bị.
3. Chọn Content type `application/json`.
4. Nhập shared secret vừa cấu hình ở phía Argo CD.
5. Chọn sự kiện push cần dùng cho lab, giữ webhook active và giữ kiểm tra SSL.
6. Lưu rồi xem delivery ban đầu.

GitHub gửi một sự kiện ping khi tạo webhook. Ping hữu ích để kiểm tra đường gửi cơ bản, nhưng cần một push thực sự để kiểm chứng luồng phát hiện thay đổi của Application. Chỉ đăng ký các sự kiện cần dùng thay vì mọi loại sự kiện của repository. [Creating webhooks](https://docs.github.com/en/webhooks/using-webhooks/creating-webhooks)

Với Argo CD/GitHub, chọn JSON trực tiếp; không để body ở dạng form URL encoded rồi kỳ vọng handler xử lý như cùng một payload. Khi kiểm tra delivery, xác nhận content type và event headers thực tế, không chỉ cấu hình bạn nhớ đã chọn trong UI.

Secret là cấu hình phía nhận và gửi; đăng nhập Argo CD bằng tài khoản admin trên trình duyệt không thay thế xác thực request do provider gửi. Tương tự, GitHub App/credentials đọc repository không tự tạo webhook subscription đúng cho instance này.

## 6. Giữ polling và hiểu cách chỉnh chu kỳ

### 6.1. Cấu hình nằm trong `argocd-cm`

Fragment thể hiện các giá trị mặc định thường gặp:

```yaml
data:
  timeout.reconciliation: "120s"
  timeout.reconciliation.jitter: "60s"
```

Đây là các key trong ConfigMap `argocd-cm`, không phải field của `Application.spec.syncPolicy`. Khi chỉnh, hợp nhất vào cấu hình hiện có qua nguồn quản lý instance. Đừng apply một ConfigMap rút gọn làm mất các key khác.

Tài liệu cấu hình yêu cầu khởi động lại repo-server và application controller sau khi thay `timeout.reconciliation` để giá trị được dùng theo cách cài đặt tương ứng. Nếu controller chạy StatefulSet hoặc tên workload do Helm đổi, dùng đúng tài nguyên thực tế. Không đổi toàn instance chỉ để đo một webhook lab. [argocd-cm configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/)

### 6.2. Polling là đường phát hiện bổ sung

Nếu webhook mất do route, provider hoặc secret cấu hình sai, polling vẫn có thể phát hiện commit tiếp theo khi đến lượt kiểm tra, miễn đường đọc Git hoạt động. Nếu Git repository mất kết nối, cả refresh do webhook và polling đều có thể thất bại khi cần lấy nguồn.

Đặt `timeout.reconciliation: "0"` vô hiệu hóa polling tự động theo cấu hình này. Việc đó làm phát hiện thay đổi Git phụ thuộc vào webhook hoặc refresh được kích hoạt theo cách khác và còn có các tương tác cache cần xem tài liệu. Không chọn giá trị 0 chỉ vì vừa thấy webhook chạy thành công một lần.

Tắt polling Git cũng không đồng nghĩa dừng mọi watch tài nguyên Kubernetes hay mọi phản ứng với drift phía cluster. Đó là các luồng sự kiện và policy khác cần xét riêng.

Khi muốn giảm số lần polling, đánh giá thời gian phát hiện chấp nhận được khi webhook gặp lỗi và khả năng Git/repo-server/controller. Giữ polling với chu kỳ phù hợp thường tạo được đường phục hồi phát hiện nguồn mà không cần người dùng nhớ bấm refresh.

## 7. Lab: chuẩn bị một thay đổi nhỏ, dễ kiểm chứng

### 7.1. Nguồn workload chỉ là ConfigMap

Trong repository GitHub lab của bạn, tạo `apps/webhook-lab/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: webhook-demo
data:
  message: "version-1"
```

Commit và push lên `main`. Không thêm Secret, Deployment hay dữ liệu thật vào phép thử này. Mỗi lần thử chỉ sửa `data.message` để đầu ra manifest chắc chắn thay đổi mà không cần tạo một rollout container.

### 7.2. Application theo dõi nhánh và dùng manual sync

Giả sử namespace workload `gitops-demo` đã có, Argo CD ở `argocd`, cluster tại chỗ được quản lý và project `default` cho phép nguồn/đích. Thay URL repository rồi lưu Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: webhook-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/webhook-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

Application không bật automated sync. Kiểm tra/read manifest rồi thực hiện sync ban đầu theo quy trình lab để live ConfigMap có `version-1` và Application đạt baseline `Synced`. Xác nhận đây là namespace riêng không có object cùng tên do ứng dụng khác quản lý.

```bash
argocd app get webhook-lab --app-namespace argocd --refresh
argocd app manifests webhook-lab --app-namespace argocd
argocd app diff webhook-lab --app-namespace argocd
argocd app sync webhook-lab --app-namespace argocd
```

Các lệnh giả định Application đã được lưu ở cluster cài Argo CD và CLI đang đăng nhập đúng instance. `app manifests` cho bạn xem đầu ra nguồn; đọc diff trước sync. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

### 7.3. Ghi baseline trước phép thử

Ghi commit hiện tại, target revision đã đối chiếu, sync policy và trạng thái live. Đọc YAML Application qua API hoặc CLI:

```bash
argocd app get webhook-lab --app-namespace argocd -o yaml
```

Trong phần đo sau push, **không thêm `--refresh`**, không bấm Refresh ở UI và không dùng một lệnh khác tự yêu cầu refresh. Nếu làm vậy, bạn đã đưa thêm tác nhân phát hiện thay đổi và không còn tách được webhook/polling như dự định. Lệnh get có tùy chọn refresh riêng; đọc trạng thái và chủ động yêu cầu cập nhật là hai thao tác khác nhau. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 8. Thử luồng webhook và đọc bằng chứng theo từng bước

### Bước 1: Push một thay đổi thuộc nguồn ứng dụng

Sửa `message` thành `version-2`, commit và push lên `main`. Ghi SHA đầy đủ và thời điểm push. Thay đổi một file README ngoài nguồn có thể không làm manifest khác; ở đây cần thay đổi ConfigMap để kết quả đối chiếu rõ ràng.

### Bước 2: Xem delivery tại provider

Trong phần Recent deliveries của webhook, xem request push tương ứng:

- Đúng repository và ref `refs/heads/main`.
- Thời điểm gửi, delivery ID và commit liên quan.
- Payload URL, loại sự kiện, content type.
- HTTP response, message/body liên quan nếu có.

GitHub cho xem header, payload, thời điểm và response của các deliveries gần đây. Đây là bằng chứng chặng gửi/nhận, không phải trạng thái operation Kubernetes. [Viewing webhook deliveries](https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/viewing-webhook-deliveries)

Một HTTP 2xx chỉ cho biết request đã được chấp nhận/xử lý ở tầng HTTP theo response đó. Nó chưa chứng minh Application đúng đã refresh, đã sync hoặc đã healthy. Với lỗi hoặc response lạ, kiểm tra route/proxy và log nhận sự kiện trước.

### Bước 3: Xem kết quả đối chiếu của Application

Đọc Application mà không chủ động refresh trong thời gian quan sát. Đối chiếu revision ở trạng thái, thời điểm reconcile và message/log liên quan với sự kiện vừa gửi. Xác nhận target manifest đã có `version-2` khi kiểm tra sau khi đã ghi bằng chứng thời điểm phát hiện.

Vì lab là manual, kết quả mong đợi sau đối chiếu là có khác biệt giữa Git `version-2` và live `version-1`, thường thể hiện `OutOfSync`. Không có một operation sync tự động chỉ vì webhook tới.

Đừng dùng riêng `status.sync.revision` như bằng chứng rằng live đã được áp dụng commit đó: đây còn là thông tin phục vụ trạng thái so sánh. Khi cần chứng minh đã triển khai, xem kết quả operation và tài nguyên live.

### Bước 4: Hoàn tất bằng sync thủ công có chủ đích

Sau khi đã kiểm chứng phần phát hiện/refresh, review diff rồi sync Application lab. Kiểm tra live ConfigMap trên **context cluster đích**:

```bash
argocd app diff webhook-lab --app-namespace argocd
argocd app sync webhook-lab --app-namespace argocd
kubectl -n gitops-demo get configmap webhook-demo -o yaml
```

Chỉ dùng lệnh kubectl với context đích đúng. Kết quả cuối cần là live message `version-2` và operation đạt, thay vì chỉ một delivery màu xanh ở Git provider.

## 9. So sánh với polling mà không tắt toàn instance

Để thử đường polling, chỉ vô hiệu hóa webhook **của repository lab** tại provider trong khoảng thử đã thống nhất; giữ cấu hình polling Argo CD hiện tại. Đảm bảo không có Application hoặc người vận hành khác phụ thuộc vào webhook lab đó.

Sau khi baseline đã trở lại `Synced` tại `version-2`, sửa message sang `version-3`, commit/push và ghi thời điểm/SHA. Quan sát Application mà không gọi refresh. Nếu polling hoạt động và không có tác nhân khác, lần đối chiếu định kỳ sẽ phát hiện commit mới; manual Application có thể chuyển sang `OutOfSync` trong khi live vẫn là `version-2`.

Bật lại webhook lab sau phép thử và xác nhận cấu hình active/secret/URL đúng. Hoàn tất hoặc hoàn nguyên thay đổi ConfigMap qua Git và sync theo ý định lab; không chỉ sửa live rồi coi nguồn đã quay về.

| Điểm so sánh | Webhook | Polling |
| --- | --- | --- |
| Tác nhân khởi động | Provider gửi sự kiện | Argo CD kiểm tra theo lịch |
| Chiều mạng phát hiện | Provider cần vào endpoint Argo CD | Argo CD cần đọc Git |
| Độ trễ phát hiện | Thường sớm sau delivery, còn phụ thuộc xử lý | Phụ thuộc lịch, jitter, queue và xử lý |
| Khi delivery bị mất | Cần đường phát hiện khác hoặc gửi lại | Có thể phát hiện ở lần kiểm tra sau |
| Khi Git không đọc được | Refresh vẫn có thể lỗi | Polling cũng có thể lỗi |
| Có tự bật sync không? | Không | Không |

So sánh này là phép quan sát, không phải benchmark chính xác. Polling có thể trùng ngay thời điểm webhook tới; manual refresh, một commit khác hoặc nhiều sự kiện có thể làm kết quả khó tách. Muốn kết luận do webhook, cần cả bằng chứng delivery/log nhận và thời điểm xử lý phù hợp, không chỉ một lần đo “nhanh hơn ba phút”.

## 10. Gửi lại sự kiện và phục hồi phát hiện

Nếu delivery thất bại do một khoảng gián đoạn, sửa nguyên nhân rồi dùng chức năng redeliver được provider hỗ trợ. Với GitHub, failed deliveries không tự được gửi lại theo cơ chế redelivery mặc định; có thể dùng Recent deliveries để gửi lại trong phạm vi thời gian provider cho phép. [Redelivering webhooks](https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/redelivering-webhooks)

Gửi lại có thể làm Application được yêu cầu đối chiếu thêm; nó không nên được hiểu như “chạy lại một lần deploy của commit cũ” vì Application vẫn có ref/policy hiện tại và ref có thể đã tiến tới commit mới. Nếu cần triển khai một SHA cụ thể, dùng quy trình revision/sync phù hợp.

Trong tình huống cần khôi phục nhanh khả năng quan sát, một manual refresh có thể hữu ích sau khi đã sửa lỗi. Ghi rõ tác nhân này trong báo cáo để không nhầm với webhook đã tự phục hồi.

## 11. Các trường hợp cần xem thêm trước khi tối ưu

### Monorepo và lọc đường dẫn

Một push có thể liên quan nhiều Application cùng repository. Argo CD có các cơ chế tối ưu theo đường dẫn manifest ở phiên bản/cấu hình hỗ trợ. Chỉ áp dụng khi đã liệt kê đầy đủ file phụ thuộc, chẳng hạn shared base hoặc values dùng chung; lọc quá hẹp có thể làm một thay đổi quan trọng không tạo refresh như mong đợi. [Manifest paths annotation](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#manifest-paths-annotation)

Lab chưa bật lọc nâng cao để giữ quan hệ push → nguồn ConfigMap rõ ràng. Với nhiều ứng dụng, hãy kiểm tra việc sự kiện nào khớp nguồn nào và liệu queue/repo-server còn xử lý kịp không.

### ApplicationSet có webhook riêng

Git generator của ApplicationSet có luồng webhook riêng để phát hiện dữ liệu sinh Application. Đừng dùng việc `/api/webhook` của Argo CD xử lý được Application như bằng chứng ApplicationSet đã được cấu hình webhook đúng. Hai controller làm hai công việc: sinh/cập nhật Application và đối chiếu workload của Application. [Git generator webhook configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#webhook-configuration)

### Tải request và độ trễ xử lý

Một đợt push hàng loạt có thể kích hoạt nhiều lần refresh. Giới hạn payload, route, khả năng xử lý và các tùy chọn phân tán tải cần được xét theo phiên bản và quy mô instance. Thêm webhook giúp giảm thời gian chờ đến lần poll kế tiếp, không tự tăng năng lực render hay số operation có thể chạy đồng thời.

## 12. Khoanh vùng lỗi theo tầng

| Dấu hiệu | Hướng kiểm tra |
| --- | --- |
| Provider không gửi delivery | Hook active, loại sự kiện, đúng repository và quyền cấu hình |
| Timeout/DNS/TLS từ provider | Endpoint có tới được từ bên gửi, chứng chỉ HTTPS và route mạng |
| 404, redirect hoặc trang login | Path `/api/webhook`, prefix/proxy/SSO và đúng Argo CD instance |
| Chữ ký/secret bị từ chối | Key đúng provider, giá trị hai phía, body/header bị proxy đổi |
| Body không đọc được | JSON/content type và event headers thực tế |
| 2xx nhưng app chưa thấy commit | Repo/ref khớp, queue, nguồn đã push, path/filter và việc handler có chọn app không |
| App theo SHA cũ không tiến | Application đang cố định revision; webhook không tự đổi spec |
| Đã refresh nhưng vẫn lỗi nguồn | Credentials, CA/known hosts, quyền project, revision/path và render |
| OutOfSync nhưng không deploy | Manual/automated policy, quyền, sync window và lỗi operation |
| Webhook tắt mà không thấy poll | Giá trị reconciliation thực tế, việc nạp cấu hình, cache và controller |
| Pod chưa healthy sau sync | Kiểm tra workload/runtime; không chỉ chẩn đoán webhook |

Một báo cáo kiểm chứng tốt tách thời điểm push, delivery, reconcile, operation và kết quả live. Khi đọc riêng từng chặng, bạn sẽ biết webhook đang giúp giảm chờ phát hiện ở đâu, polling đang bổ sung đường phục hồi nào và vấn đề còn lại thuộc nguồn, policy hay Kubernetes.
