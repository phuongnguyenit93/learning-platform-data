# Quản lý chu kỳ reconciliation, jitter và webhook

Argo CD cần biết khi nào trạng thái mong muốn hoặc trạng thái sống có thể đã thay đổi để đánh giá lại Application. Việc này không chỉ diễn ra theo một đồng hồ cố định. Refresh định kỳ, webhook từ Git, thay đổi Application và sự kiện resource trong cluster đều có thể đưa công việc vào quá trình reconciliation.

Quản lý tốt chu kỳ giúp cân bằng thời gian phát hiện thay đổi với tải lên controller, repo-server, Git provider và Kubernetes API. Webhook giảm thời gian chờ nguồn được kiểm tra; jitter phân tán công việc. Cả hai vẫn phải đi cùng chính sách sync và khả năng xử lý của hệ thống để tạo ra kết quả triển khai đúng.

## 1. Phân biệt reconciliation với sync operation

Trong bài này, reconciliation là quá trình Argo CD cập nhật và đối chiếu thông tin Application: nguồn mong muốn, resource sống, khác biệt và các trạng thái liên quan. Sync operation là hành động áp dụng hoặc xóa resource theo kế hoạch triển khai.

~~~text
Polling / Webhook / Application đổi / Resource đổi
                         |
                         v
                Yêu cầu refresh, vào hàng đợi
                         |
                         v
             Đọc nguồn, render và so sánh trạng thái
                         |
                         v
             Cập nhật sync status, health, conditions
                         |
                         v
           Nếu chính sách và điều kiện cho phép: sync
~~~

Một refresh có thể kết thúc với Application vẫn Synced và không cần operation. Một refresh khác phát hiện OutOfSync nhưng Application đang ở chế độ thủ công, nên chỉ cập nhật thông tin để người vận hành quyết định.

Vì vậy:

| Sự kiện | Không được tự suy ra |
| --- | --- |
| Webhook trả HTTP thành công | Workload đã được triển khai |
| Controller đã reconcile Application | Chắc chắn có sync operation mới |
| Có revision mới trong phép so sánh | Toàn bộ resource sống đã triển khai thành công revision đó |
| Đã qua một chu kỳ polling | Workload phải Healthy |

Bước phát hiện và bước triển khai cần được đo, cấu hình và chẩn đoán riêng.

## 2. Những nguồn kích hoạt đánh giá

Các tín hiệu thường gặp:

| Tín hiệu | Thay đổi cần phát hiện | Thành phần cần chú ý |
| --- | --- | --- |
| Refresh định kỳ | Nguồn được theo dõi có phiên bản mới | Application-controller, repo-server |
| Webhook Git | Repository hoặc ref có sự kiện liên quan | Git provider, ingress, argocd-server |
| Resource trong cluster đổi | Live state hoặc health có thể thay đổi | Watch/cache cluster và controller |
| Application spec đổi | Nguồn, đích, values hoặc policy đổi | Controller cùng nguồn quản lý Application |
| Refresh do người vận hành | Cần cập nhật đánh giá hiện tại | CLI/UI/API |
| Lịch retry hoặc self-heal | Cần xử lý tiếp theo chính sách tương ứng | Luồng operation và cấu hình tự động hóa |

Không dùng chu kỳ polling Git để giải thích mọi thay đổi trạng thái. Một Pod đổi trạng thái hoặc một ConfigMap bị sửa có thể được phát hiện qua luồng sự kiện cluster trước lần polling nguồn kế tiếp.

Ngược lại, nếu chỉ có webhook Git mà đường gửi sự kiện bị lỗi, một thay đổi nguồn có thể phải chờ cơ chế kiểm tra định kỳ hoặc thao tác refresh khác.

Argo CD có cơ chế lọc một số resource update để giảm reconciliation không cần thiết. Vì thế, không phải mọi lần resourceVersion đổi đều buộc toàn bộ Application render lại. [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/)

## 3. Hiểu timeout.reconciliation

Cấu hình refresh nguồn định kỳ thường nằm trong `argocd-cm`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  timeout.reconciliation: "120s"
  timeout.reconciliation.jitter: "60s"
~~~

Đây là phần minh họa để bổ sung vào ConfigMap hiện có. Không thay toàn bộ `argocd-cm` bằng file tối giản rồi làm mất các cấu hình đang sử dụng.

Theo tài liệu hiện tại, giá trị cơ sở mặc định là 120 giây và jitter mặc định tối đa 60 giây. Lịch định kỳ có thêm một độ trễ ngẫu nhiên trong phạm vi jitter để các Application không cùng đổ vào hàng đợi tại một thời điểm. [Mẫu argocd-cm](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/)

Tên có chữ timeout nhưng không có nghĩa operation chỉ được chạy 120 giây. Nó cũng không phải timeout chờ readiness của Deployment hoặc `--timeout` của lệnh `argocd app wait`.

Đọc phiên bản và cấu hình có hiệu lực của bản cài đặt. Một chart, operator hoặc biến môi trường được đặt riêng có thể làm thực tế khác với ví dụ trong tài liệu.

## 4. Jitter phân tán lịch như thế nào

Giả sử:

~~~text
Thời gian cơ sở T = 5 phút
Jitter tối đa J = 1 phút
Khoảng lịch định kỳ minh họa = T + một phần ngẫu nhiên từ 0 đến J
~~~

Thời điểm theo lịch có thể nằm trong khoảng 5 đến 6 phút thay vì mọi Application cùng được lên lịch đúng phút thứ 5.

Jitter giúp giảm hiện tượng nhiều Application cùng được refresh sau khi controller khởi động hoặc sau một đợt thay đổi. Nó chủ yếu làm công việc bớt tập trung; không làm mỗi lần render trở nên rẻ hơn và không tạo thêm năng lực CPU.

Hai điểm cần hiểu:

- Phạm vi trên mô tả lịch định kỳ theo cấu hình, không phải cam kết commit mới được triển khai trong tối đa 6 phút.
- Những tín hiệu khác có thể yêu cầu refresh sớm hơn; hàng đợi hoặc lỗi nguồn có thể khiến xử lý thực tế chậm hơn.

Ví dụ có 600 Application và lịch cơ sở 120 giây, phép chia đơn giản cho khoảng 5 lượt định kỳ mỗi giây nếu giả sử công việc được phân bố đều và bỏ qua các yếu tố khác. Giảm cơ sở xuống 60 giây có thể làm lượng công việc định kỳ danh nghĩa tăng đáng kể. Đây chỉ là mô hình tải để suy nghĩ; không đồng nghĩa chính xác 5 hay 10 Git request mỗi giây vì cache, repository dùng chung, jitter và sự kiện khác đều ảnh hưởng.

Muốn kết luận hiệu quả, đo hàng đợi và thời gian reconcile sau thay đổi, thay vì chỉ thấy một con số timeout nhỏ hơn.

## 5. Tách các loại thời gian trong vận hành

Một bản cài đặt có nhiều đồng hồ:

| Cấu hình hoặc cơ chế | Mục đích |
| --- | --- |
| `timeout.reconciliation` | Lịch kiểm tra, refresh nguồn định kỳ |
| `timeout.reconciliation.jitter` | Phân tán lịch định kỳ |
| Webhook delivery/retry | Đường Git provider gửi hoặc gửi lại sự kiện |
| Webhook refresh jitter, nếu phiên bản hỗ trợ | Phân tán refresh do một đợt webhook |
| Self-heal delay/backoff | Nhịp sửa drift theo chính sách |
| Retry backoff | Khoảng giữa các lần thử lại operation thất bại |
| Repo-server request timeout | Giới hạn một yêu cầu xử lý nguồn |
| CLI wait timeout | Giới hạn thời gian người gọi chờ điều kiện |

Sửa một mục không tự thay đổi tất cả mục còn lại. Nếu Git được phát hiện nhanh nhưng hook chạy 20 phút, giảm reconciliation từ 2 phút xuống 30 giây chưa giải quyết phần chờ hook.

Nếu live bị drift mà selfHeal chưa bật, refresh nhanh hơn có thể giúp thấy OutOfSync sớm hơn nhưng chưa tự cấp quyền cho việc sửa drift. Nếu source không render được, polling dày hơn có thể lặp lỗi nhiều hơn.

Khi chẩn đoán “Argo CD chậm”, trước hết xác định chậm ở giai đoạn nhận tín hiệu, chờ hàng đợi, xử lý nguồn, apply hay đạt health.

## 6. Kiểm tra nơi cấu hình thực sự được nạp

Đọc ConfigMap và workload của bản cài đặt:

~~~shell
kubectl -n argocd get configmap argocd-cm -o yaml
kubectl -n argocd get deployment,statefulset
~~~

Kiểm tra manifest của application-controller và repo-server để biết chúng lấy giá trị từ đâu. Trong manifest chính thức hiện tại, các giá trị liên quan được đưa vào container qua biến môi trường tham chiếu ConfigMap. [Manifest application-controller](https://github.com/argoproj/argo-cd/blob/master/manifests/base/application-controller/argocd-application-controller-statefulset.yaml), [manifest repo-server](https://github.com/argoproj/argo-cd/blob/master/manifests/base/repo-server/argocd-repo-server-deployment.yaml)

Thay ConfigMap không tự thay môi trường của container đã chạy. Tài liệu cấu hình yêu cầu khởi động lại repo-server và application-controller sau thay đổi mục reconciliation tương ứng. Thực hiện rollout theo cách cài đặt, tên resource và quy trình vận hành đang dùng.

Với cách cài mặc định, lệnh minh họa có thể là:

~~~shell
kubectl -n argocd rollout restart deployment argocd-repo-server
kubectl -n argocd rollout restart statefulset argocd-application-controller
~~~

Không chạy nguyên lệnh nếu controller của bạn là Deployment, được chart đổi tên hoặc do operator quản lý. Trước hết xác định đúng resource và đưa cấu hình vào nguồn quản lý thật để thay đổi không bị ghi đè.

Đây là điều chỉnh cấp bản cài Argo CD, ảnh hưởng nhiều Application. Bài lab thay thông số cần dùng môi trường Argo CD thử nghiệm riêng hoặc một phạm vi vận hành đã được xác định; không coi nó như cài đặt chỉ cho một Application.

## 7. Webhook Git rút ngắn phần chờ phát hiện

Thay vì chỉ chờ lần polling tiếp theo, Git provider gửi sự kiện tới Argo CD khi có push hoặc sự kiện nguồn được hỗ trợ.

Đường đi minh họa:

~~~text
Push tới repository
       |
       v
Git provider gửi HTTP webhook
       |
       v
Ingress / proxy tới argocd-server /api/webhook
       |
       v
Xác minh và nhận diện repository/ref liên quan
       |
       v
Yêu cầu refresh các Application phù hợp
       |
       v
Luồng reconciliation và chính sách sync thông thường
~~~

Payload không trở thành manifest để apply trực tiếp. Argo CD vẫn xử lý nguồn được cấu hình trên Application. Webhook cũng không sửa `targetRevision` thành commit mới nếu Application đang pin một commit khác.

Nếu Application ở chế độ thủ công, webhook có thể giúp cập nhật OutOfSync sớm hơn; nó không phải quyền bỏ qua quyết định sync thủ công. Nếu automated sync đang bật, operation vẫn chịu điều kiện thực thi hiện tại.

Tài liệu webhook mô tả endpoint `/api/webhook` và các provider Git được hỗ trợ. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/)

## 8. Cấu hình một webhook GitHub minh họa

Với GitHub, chuẩn bị các thông tin sau:

| Mục | Giá trị minh họa hoặc yêu cầu |
| --- | --- |
| Payload URL | `https://argocd.example.com/api/webhook` |
| Content type | `application/json` |
| Sự kiện | Push phù hợp ca thử nguồn Git |
| Secret | Giá trị chia sẻ giữa provider và Argo CD |
| Đường mạng | Provider truy cập được endpoint qua HTTPS |

URL trên là ví dụ, phải thay bằng endpoint thật. Nếu Argo CD được triển khai dưới một base path hoặc proxy rewrite, xác minh đường URL cuối cùng tới đúng handler. Một endpoint trả HTML đăng nhập hoặc trang chủ không phải bằng chứng webhook đã được xử lý.

GitHub cần content type JSON cho cách tích hợp được tài liệu Argo CD hướng dẫn. Không dùng payload tự bịa thiếu header rồi suy ra provider không tương thích.

Phần secret tương ứng trong `argocd-secret` có key:

~~~yaml
stringData:
  webhook.github.secret: REPLACE_WITH_SHARED_WEBHOOK_SECRET
~~~

Đây là phần cấu hình minh họa, không phải Secret hoàn chỉnh để thay thế đối tượng hiện có. Dùng cơ chế quản lý secret của môi trường; không commit giá trị thực dưới dạng rõ vào repository cấu hình. Key GitLab là `webhook.gitlab.secret`; các provider khác có cách xác minh riêng, cần theo tài liệu đúng loại.

Secret webhook không phải token truy cập Git repository, mật khẩu quản trị Argo CD hoặc chứng chỉ SSH của repo-server. Chúng phục vụ những luồng khác nhau.

## 9. Kiểm chứng webhook theo từng chặng

Sau khi cấu hình, dùng một sự kiện push thật trong repository thử nghiệm và xem delivery ở provider.

Đối chiếu các tầng:

1. Provider đã tạo delivery đúng sự kiện và repository.
2. Request tới đúng URL, có content type cùng header tương ứng.
3. Đường DNS, TLS và proxy cho phép request tới handler.
4. Argo CD chấp nhận xác minh theo cấu hình.
5. Repository/ref của event khớp với Application cần refresh.
6. Controller quan sát revision và đánh giá Application.
7. Nếu có sync, operation cùng resource thể hiện đúng kết quả.

Một mã HTTP thành công chỉ nói về chặng nhận request theo semantics handler, chưa chứng minh có Application được refresh, càng chưa chứng minh rollout hoàn tất.

Nếu cần thử gửi lại, dùng chức năng redelivery của provider và ghi rõ delivery nào được gửi lại. Nó tạo thêm một tín hiệu cho cùng sự kiện; không phải tạo commit mới. Sau redelivery, vẫn đối chiếu revision và trạng thái Application.

Tránh dùng lệnh POST rỗng tới endpoint làm phép kiểm tra trọn luồng. Nó chỉ có thể kiểm tra một phần đường mạng hoặc cách handler xử lý request không hợp lệ, không mô phỏng đầy đủ sự kiện được provider ký/xác minh.

## 10. Vì sao webhook nhận được nhưng Application chưa đổi

Các tình huống hợp lý gồm:

| Tình huống | Cách diễn giải |
| --- | --- |
| Application pin commit A | Push B không tự chuyển targetRevision từ A sang B |
| Push vào branch khác | Ref đang theo dõi có thể chưa thay đổi |
| Commit chỉ sửa tài liệu | Manifest của Application có thể không đổi |
| Manifest path filtering loại sự kiện | Không có đường dẫn đầu vào liên quan theo cấu hình |
| Application đã Synced với cùng manifest | Không cần operation mới |
| Automated sync tắt | Chỉ cập nhật đánh giá, không tự apply |
| Sync window chặn | Phát hiện thay đổi nhưng chưa được phép sync |
| Nguồn render lỗi | Đã nhận tín hiệu nhưng chưa có desired manifest hợp lệ |

Khi branch và tag trùng tên, đọc kỹ ref thực sự được theo dõi. Một số cách xử lý webhook có thể refresh Application có ref cùng tên mà không tự chứng minh ref đó phải chuyển nội dung theo branch event.

Webhook cũng không phải công cụ tự cập nhật image tag trong YAML. Đẩy một image container thông thường trong khi manifest vẫn dùng cùng chuỗi image không tự trở thành một commit đổi Deployment. Nếu dùng OCI artifact làm nguồn manifest hoặc chart, đó là một dạng nguồn và webhook khác, cần cấu hình theo phiên bản hỗ trợ.

## 11. Giữ polling làm một đường đối soát bổ sung

Webhook có thể bị trễ hoặc mất do endpoint đổi, secret lệch, lỗi mạng, delivery bị vô hiệu hóa hoặc cấu hình provider không còn đúng. Polling định kỳ giúp hệ thống vẫn có cơ hội phát hiện nguồn thay đổi khi đường sự kiện gặp vấn đề.

Với nhiều môi trường, một lựa chọn hợp lý là webhook cho độ trễ thấp và một chu kỳ định kỳ đủ thưa để cân bằng tải. Giá trị cụ thể phải dựa trên yêu cầu cùng số liệu của bản cài đặt.

Đặt:

~~~yaml
data:
  timeout.reconciliation: "0"
~~~

sẽ tắt cơ chế polling định kỳ tương ứng. Nó không có nghĩa mọi reconciliation bị tắt. Sự kiện resource cluster, thay đổi Application hoặc yêu cầu refresh khác vẫn là những luồng riêng.

Khi dùng giá trị 0, phải xem thêm ảnh hưởng tới cache revision phía repo-server và cấu hình cache liên quan của phiên bản đó. Không dùng 0 như một cách “tạm ngừng tự triển khai”; automated policy và các nguồn kích hoạt khác vẫn cần được quản lý.

FAQ Argo CD mô tả việc tắt polling cùng các lý do phải cân nhắc, và gợi ý có thể chọn chu kỳ thưa hơn nếu muốn giảm polling trong khi sử dụng webhook. [FAQ về tần suất kiểm tra repository](https://argo-cd.readthedocs.io/en/stable/faq/#how-often-does-argo-cd-check-for-changes-to-my-git-or-helm-repository)

## 12. Phân biệt jitter định kỳ với jitter webhook

Trong các phiên bản hỗ trợ, webhook còn có cấu hình phân tán refresh riêng:

~~~yaml
data:
  webhook.refresh.jitter: "30s"
  webhook.refresh.jitter.threshold: "10"
~~~

Ví dụ này minh họa việc thêm một độ trễ ngẫu nhiên tối đa 30 giây cho đợt webhook ảnh hưởng nhiều Application theo ngưỡng được hỗ trợ. Theo tài liệu hiện tại, với ngưỡng 10, jitter được áp dụng khi số Application bị ảnh hưởng lớn hơn ngưỡng, không phải cứ đúng 10 là chắc có delay.

Cần kiểm tra hai điểm:

- Bản Argo CD đang chạy có hỗ trợ các key này không.
- Cấu hình được nạp bởi thành phần nào, có cần rollout theo cách cài đặt không.

`timeout.reconciliation.jitter` phân tán lịch định kỳ; `webhook.refresh.jitter` phân tán refresh từ webhook. Đổi một key không tự kiểm soát luồng của key còn lại.

Khi một merge lớn trong monorepo ảnh hưởng hàng trăm Application, webhook có thể làm chúng cùng được đưa vào hàng đợi. Jitter webhook giúp phân tán đợt đó nhưng đánh đổi bằng thêm thời gian chờ có chủ đích. [High Availability: Webhook Reconciliation Jitter](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#webhook-reconciliation-jitter)

Đừng bật một cơ chế trễ rồi dùng việc không xử lý ngay lập tức để kết luận webhook hỏng. Ghi cấu hình vào hồ sơ đo để giải thích kết quả.

## 13. Cache và manifest paths ảnh hưởng phép quan sát

Reconciliation không đồng nghĩa clone lại toàn bộ repository và render lại mọi Application trong mỗi lần. Argo CD sử dụng cache và các cơ chế tối ưu để giảm công việc lặp.

Trong monorepo, annotation `argocd.argoproj.io/manifest-generate-paths` giúp mô tả các đường dẫn đầu vào cần quan tâm. Ví dụ minh họa:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/manifest-generate-paths: .;../shared
~~~

Đường tương đối được giải thích theo path nguồn của Application; phải liệt kê cả phụ thuộc dùng chung nếu chúng tham gia render. Nếu chỉ ghi `.` trong khi overlay lấy base từ thư mục khác, một thay đổi quan trọng có thể không được xét theo cách bạn mong đợi.

Hỗ trợ đường dẫn từ webhook phụ thuộc provider, dữ liệu changed files và phiên bản. Không suy ra một annotation tạo cùng tác động trong mọi kiểu nguồn hoặc mọi hệ thống Git.

Dùng tối ưu này sau khi biết đường đi dữ liệu và có ca kiểm thử cho thay đổi ở cả thư mục chính lẫn thư mục dùng chung. [Monorepo Scaling Considerations](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#monorepo-scaling-considerations)

Khi chẩn đoán, đừng xóa toàn bộ Redis hoặc dùng hard refresh liên tục như cách đầu tiên. Xác định cache nào, revision nào và đầu vào nào đang được dùng. Hard refresh chủ động làm mất lợi ích cache, có thể gây thêm tải và không sửa được cấu hình path hoặc quyền nguồn bị sai.

## 14. Thiết kế phép đo không tự can thiệp

Một lỗi thường gặp là đo thời gian phát hiện polling bằng cách liên tục chạy:

~~~shell
argocd app get timing-lab --refresh
~~~

Cờ refresh tự yêu cầu đánh giá, làm phép đo không còn chỉ phản ánh polling hoặc webhook. Kết quả có thể nhanh nhưng không chứng minh luồng đang nghiên cứu hoạt động như dự kiến.

Trong thời gian đo tự nhiên, dùng thao tác đọc không ép refresh:

~~~shell
argocd app get timing-lab --app-namespace argocd -o json
~~~

Ghi nhận các mốc:

| Mốc | Dữ liệu cần lưu |
| --- | --- |
| T0 | Push được provider tiếp nhận và commit đầy đủ |
| T1 | Webhook được gửi/nhận, nếu có |
| T2 | Argo CD đã so sánh với revision mục tiêu |
| T3 | Operation bắt đầu, nếu auto-sync bật |
| T4 | Apply hoàn tất hoặc operation kết thúc |
| T5 | Health/kiểm thử ứng dụng đạt, nếu có workload |

Thời gian T2−T0 là một thước đo phát hiện/đánh giá nguồn, không giống T5−T0 là thời gian tới một điều kiện ứng dụng.

Nếu phải chạy refresh để chẩn đoán sau khi chờ quá lâu, ghi rõ từ thời điểm đó phép đo đã có can thiệp. Một kết quả sau refresh không thể quy hoàn toàn cho webhook vừa gửi trước đó.

## 15. Chuẩn bị bài thực hành với ConfigMap

Dùng một Application riêng tên `timing-lab`, namespace workload `timing-lab` và branch Git riêng. Resource nguồn:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: reconciliation-marker
  namespace: timing-lab
data:
  release: A
~~~

Cấu hình Application trỏ đúng repository/path. Để tách phát hiện khỏi triển khai, giai đoạn đầu dùng sync thủ công, không có automated policy đang bật. Có thể đồng bộ baseline A trước khi bắt đầu đo, rồi xác nhận revision và live value.

Chuẩn bị bảng thử:

| Lượt | Polling hiệu lực | Webhook | Auto-sync | Mục tiêu |
| --- | --- | --- | --- | --- |
| A | Có | Không gửi cho repository lab | Tắt | Quan sát phát hiện định kỳ |
| B | Giữ nguyên | Đã cấu hình | Tắt | Quan sát refresh từ event |
| C | Giữ nguyên | Đã cấu hình | Bật trong lab | Tách phát hiện và operation |
| D | Một đường webhook lab bị lỗi có kiểm soát | Không tới được | Tắt hoặc ghi rõ policy | Quan sát đường polling dự phòng |

Không sửa global timeout chỉ để có số liệu đầu tiên. Có thể đo với cấu hình hiện có, rồi thực hiện điều chỉnh trong Argo CD thử nghiệm riêng nếu bài yêu cầu so sánh.

Trước mỗi lượt, đợi baseline ổn định và ghi lại các cấu hình thật. Không dùng một tài liệu mặc định thay cho dữ liệu của bản cài đặt.

## 16. Lượt A: quan sát polling

Với repository lab chưa gửi webhook, đổi `release: A` thành `release: B` trong Git, commit và push. Ghi T0 và SHA đầy đủ.

Trong thời gian quan sát:

- Không bấm Refresh hoặc Hard Refresh.
- Không chạy lệnh sync.
- Không sửa Application hoặc resource live.
- Không tiếp tục push commit khác vào cùng branch.
- Dùng lệnh đọc và log/metrics để theo dõi revision.

Khi Argo CD đã nhìn thấy B, ghi T2. Nếu manifest khác baseline và automated tắt, kỳ vọng Application biểu diễn khác biệt mà chưa tự đổi ConfigMap sống sang B.

Lặp lại với vài commit có thay đổi thực trong ConfigMap. Một commit rỗng hoặc chỉ sửa file ngoài đầu vào render không phải ca tốt để đo thời gian phát hiện thay đổi manifest.

Các lần đo không nhất thiết giống nhau vì push xảy ra ở vị trí khác nhau trong chu kỳ cùng jitter và tải xử lý. Không lấy một lần nhanh nhất làm cam kết cho mọi lần triển khai.

## 17. Lượt B: quan sát webhook

Đưa baseline về trạng thái được kiểm soát, cấu hình webhook cho repository lab và kiểm chứng delivery. Giữ nguyên timeout và jitter định kỳ để chỉ thay một yếu tố chính.

Đổi release sang giá trị mới, commit và push. Ghi các mốc T0, T1 và T2. Quan sát log phía server/controller cùng delivery ID của provider.

Nếu Application được đánh giá sớm sau webhook, có thể kết luận luồng sự kiện đã hỗ trợ cập nhật nhanh hơn trong lần thử đó khi có bằng chứng tương ứng. Nếu một lần polling cũng tới gần thời điểm ấy, đừng chỉ dùng độ trễ ngắn để xác định nguyên nhân; đọc log và delivery để tăng độ chắc chắn.

Với auto-sync tắt, ConfigMap sống chưa tự đổi chỉ vì webhook đã được chấp nhận. Đây là ca chứng minh webhook kích hoạt refresh, còn policy quyết định phần triển khai.

Khi thử redelivery, ghi riêng lượt đó để không lẫn với một push mới. Không spam nhiều lần gửi lại nếu hàng đợi đang bận; trước hết xác định request đầu đã đi đến tầng nào.

## 18. Lượt C và D: kiểm tra triển khai và đường dự phòng

**Lượt C:** Bật auto-sync cho Application lab tại nguồn quản lý thật, xác nhận policy có hiệu lực và baseline đã ổn định. Push một thay đổi mới có SHA riêng. Đo riêng lúc revision được nhìn thấy, lúc operation bắt đầu và lúc ConfigMap sống đổi giá trị.

Với ConfigMap, bài chỉ chứng minh cấu hình đã được triển khai; không có một dịch vụ nghiệp vụ để xác nhận Healthy hay thời gian phục vụ người dùng. Nếu thay bằng Deployment, cần thêm mốc health và kiểm thử ứng dụng phù hợp.

**Lượt D:** Trong phạm vi webhook của repository lab, tạo một tình huống không gửi được sự kiện hoặc tạm vô hiệu hóa đúng webhook thử nghiệm. Giữ polling hoạt động. Push một thay đổi mới và quan sát nó được phát hiện qua đường định kỳ.

Sau đó khôi phục webhook lab và kiểm chứng lại delivery. Không dùng lỗi của webhook production để tạo ca thử và không tắt polling toàn hệ thống chỉ để chứng minh webhook hoạt động.

Kết quả lượt D giúp trả lời thời gian phát hiện dự phòng có phù hợp yêu cầu vận hành không. Nếu chọn chu kỳ rất dài để giảm tải, cần hiểu khoảng chờ khi webhook lỗi cũng có thể dài hơn.

## 19. Quan sát tải trước và sau điều chỉnh

Các số liệu có ích gồm:

| Nhóm số liệu | Câu hỏi |
| --- | --- |
| Thời gian reconcile | Controller mất bao lâu để xử lý Application? |
| Hàng đợi và thời gian chờ | Công việc có tích tụ trước khi được xử lý không? |
| Git request và lỗi fetch | Polling hoặc webhook có gây tải/lỗi ở nguồn không? |
| CPU, memory, throttling | Thành phần nào đang thiếu năng lực? |
| Redis/cache | Tỉ lệ và thời gian truy cập có thay đổi không? |
| Thời gian render | Helm/Kustomize/plugin có chiếm phần lớn thời gian không? |
| Operation và health | Độ trễ còn lại nằm ở triển khai hay runtime? |

Theo danh mục metrics hiện tại, `argocd_app_reconcile` mô tả hiệu năng reconciliation, `argocd_git_request_total` đếm Git requests của repo-server và `argocd_app_sync_total` phản ánh sync history. Chúng không phải cùng một phép đếm. [Metrics của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/)

Xem metrics của đúng phiên bản trước khi viết truy vấn. Trong hệ thống nhiều replica/shard, cần thu thập đủ thành phần liên quan; một Pod ít tải không chứng minh toàn hệ thống rảnh.

Chỉ điều chỉnh concurrency hoặc rate limit sau khi xác định giới hạn. Tăng worker có thể đẩy tải sang Git provider hoặc Kubernetes API mà không giảm tổng thời gian mong muốn.

## 20. Chẩn đoán theo giai đoạn

| Hiện tượng | Kiểm tra ưu tiên |
| --- | --- |
| Thay timeout nhưng hành vi không đổi | Nguồn cấu hình, env/args, rollout các thành phần cần thiết |
| Webhook không có delivery | Cấu hình event, repository và trạng thái webhook ở provider |
| Delivery lỗi DNS/TLS | Đường mạng, chứng chỉ, URL và proxy |
| Delivery trả lỗi xác minh | Secret đúng provider, giá trị đồng bộ và header/payload |
| HTTP thành công nhưng app không refresh | Repository/ref khớp, path filter, phiên bản hỗ trợ |
| Refresh có revision mới nhưng không sync | Automated policy, sync window, operation hiện tại |
| Sync bắt đầu nhưng lâu Healthy | Hook, wave, controller workload và readiness |
| CPU tăng khi giảm chu kỳ | Lượng công việc định kỳ, render, Git requests và hàng đợi |
| Tắt polling nhưng vẫn thấy reconcile | Luồng resource event, Application đổi hoặc refresh khác |
| Polling chậm sau khi webhook lỗi | Chu kỳ dự phòng đã chọn, cache nguồn và tải xử lý |

Một lỗi kết nối repository không được sửa bằng cách gửi thêm webhook. Một Deployment không Ready không được sửa bằng cách giảm jitter. Chọn thay đổi ở tầng đang gây độ trễ thay vì điều chỉnh toàn bộ đồng hồ cùng lúc.

Không nhầm webhook của Application với webhook phục vụ generator ApplicationSet. ApplicationSet có luồng webhook riêng cho việc sinh/cập nhật Application; nhận event ở một endpoint không chứng minh luồng còn lại đã được cấu hình.

## 21. Tiêu chí hoàn thành

Hoàn thành bài khi có thể trình bày:

- Timeout và jitter hiệu lực, nguồn cấu hình cùng cách nạp chúng.
- Endpoint webhook, provider, event, cơ chế xác minh và bằng chứng delivery.
- Sự khác nhau giữa refresh, automated sync, self-heal và retry.
- Bảng đo tách thời gian phát hiện khỏi thời gian apply/health.
- Kết quả một ca polling, một ca webhook và một ca dự phòng.
- Số liệu tải trước/sau nếu đã điều chỉnh cấu hình.
- Cách khôi phục cấu hình hoặc webhook thử nghiệm về trạng thái đã xác định.

Câu hỏi tự kiểm tra: “Đặt chu kỳ 120 giây có bảo đảm ứng dụng được phát hành trong 120 giây không?”, “Webhook thành công nhưng Application pin commit cũ thì chuyện gì xảy ra?” và “Tắt polling có dừng mọi tự động hóa không?”.

Khi trả lời bằng đường đi của tín hiệu và bằng chứng từng giai đoạn, bạn có thể chọn chu kỳ, jitter và webhook phù hợp mà vẫn hiểu rõ thời gian phát hiện, khả năng dự phòng và chi phí vận hành.
