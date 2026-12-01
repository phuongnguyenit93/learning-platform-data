# Lựa chọn webhook hoặc polling để phát hiện thay đổi nguồn

Sau khi CI cập nhật repository cấu hình và thay đổi được chấp nhận vào nhánh triển khai, Argo CD cần biết rằng nguồn đã thay đổi. Có hai cách phổ biến: Argo CD kiểm tra định kỳ bằng polling, hoặc hệ thống Git gửi webhook để yêu cầu kiểm tra sớm hơn.

Quyết định này ảnh hưởng tới độ trễ phát hiện, tải lên hệ thống Git và Argo CD, cách mở kết nối mạng, cũng như khả năng phục hồi khi thông báo bị mất. Nó không thay thế chính sách đồng bộ, quyền truy cập repository hay kiểm tra sức khỏe ứng dụng.

Bài học tập trung vào nguồn Git của Application, đồng thời phân biệt luồng tạo Application của ApplicationSet. Các ví dụ cấu hình cần được đối chiếu với phiên bản Argo CD và cách cài đặt thực tế của bạn.

## 1. Phát hiện thay đổi là một bước trong chuỗi phân phối

Một luồng GitOps điển hình gồm:

~~~mermaid
flowchart LR
    A[CI tạo artifact] --> B[Cập nhật Git cấu hình]
    B --> C[Review và merge]
    C --> D[Polling hoặc webhook]
    D --> E[Refresh và so sánh]
    E --> F{Có khác biệt?}
    F -->|Có| G[OutOfSync]
    F -->|Không| H[Giữ trạng thái phù hợp]
    G --> I[Sync theo chính sách]
    I --> J[Controller Kubernetes xử lý]
    J --> K[Kiểm tra health và runtime]
~~~

Trong chuỗi này, cần tách các khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| Phát hiện nguồn | Có lý do để kiểm tra lại repository hoặc revision |
| Refresh | Đọc lại thông tin và tính toán trạng thái Application |
| Compare | So sánh manifest mong muốn với trạng thái live theo quy tắc |
| Sync | Thực hiện thao tác đưa tài nguyên về cấu hình mong muốn |
| Health | Đánh giá trạng thái vận hành của tài nguyên |
| Runtime verification | Kiểm tra dịch vụ có thực sự phục vụ đúng yêu cầu hay không |

Webhook không mang ý nghĩa “chạy lệnh deploy từ payload”. Với Application, nó là tín hiệu để Argo CD làm mới ứng dụng phù hợp. Trong [mã xử lý webhook của Argo CD](https://github.com/argoproj/argo-cd/blob/master/util/webhook/webhook.go), việc chọn ứng dụng xét nguồn và revision, sau đó yêu cầu refresh; chính sách sync vẫn thuộc luồng điều khiển ứng dụng. Khi dùng mã nguồn để đối chiếu hành vi, hãy chọn tag tương ứng với bản đang vận hành, vì nhánh phát triển có thể thay đổi.

Một Application tắt automated sync vẫn có thể phát hiện commit mới và chuyển sang OutOfSync. Ngược lại, nhận webhook thành công không chứng minh đã render được manifest, sync được tài nguyên hoặc đạt Healthy.

## 2. Polling hoạt động như thế nào?

Polling là việc hệ thống chủ động kiểm tra nguồn theo chu kỳ. Nó không cần nhà cung cấp Git mở kết nối vào Argo CD; Argo CD vẫn cần đường kết nối ra ngoài và credential phù hợp để đọc nguồn.

Với Application, các thiết lập quan trọng nằm trong `argocd-cm`:

~~~yaml
data:
  timeout.reconciliation: "120s"
  timeout.reconciliation.jitter: "60s"
~~~

Theo [tài liệu automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics), giá trị mặc định là `120s` với jitter `60s`, tạo khoảng định kỳ tối đa danh nghĩa ba phút. Đây là cấu hình nhịp đối soát, không phải cam kết mọi thay đổi sẽ được triển khai trong ba phút.

Jitter phân tán thời điểm kiểm tra để nhiều Application không cùng đánh thức một lúc. Khi chẩn đoán, đọc giá trị thực tế của hệ thống; không suy từ câu mô tả “poll mỗi ba phút” rằng mọi Application có cùng một bộ đếm chính xác 180 giây.

### 2.1. Ưu điểm

Polling phù hợp khi:

- Argo CD nằm trong mạng riêng, không có endpoint nhận webhook từ nhà cung cấp Git.
- Tổ chức chấp nhận một khoảng chờ hữu hạn trước khi phát hiện thay đổi.
- Số lượng ứng dụng và giới hạn truy cập nguồn cho phép kiểm tra định kỳ.
- Muốn có cơ chế phục hồi không phụ thuộc lịch sử delivery của webhook.

Nếu một thông báo bị mất nhưng polling vẫn hoạt động, lần kiểm tra nguồn sau có thể nhìn thấy trạng thái mới nhất. Điều này giúp hệ thống hội tụ về desired state, dù không nhất thiết xử lý từng commit trung gian như một lần triển khai riêng.

### 2.2. Chi phí

Polling vẫn tạo công việc khi repository không đổi. Công việc đó có thể bao gồm lấy revision, sử dụng cache, tạo manifest và so sánh trạng thái, tùy loại nguồn và tình trạng cache.

Giảm chu kỳ từ năm phút xuống mười giây có thể tăng đáng kể tần suất công việc. Đừng suy rằng “Git ít thay đổi” thì polling ngắn sẽ không tốn gì.

Tải không chỉ phụ thuộc số repository:

- Một repository có thể được nhiều Application sử dụng.
- Một Application có thể có nhiều source.
- Các Application có thể dùng những revision hoặc cấu hình render khác nhau.
- Cache và việc gộp yêu cầu có thể giảm số lần truy cập nguồn thực tế.
- Các sự kiện khác cũng có thể gây refresh ngoài chu kỳ polling.

Vì vậy số Application chia cho chu kỳ chỉ là một ước lượng ban đầu về nhịp công việc, không phải số request HTTP hoặc Git chính xác.

## 3. Webhook hoạt động như thế nào?

Webhook là thông báo do nhà cung cấp nguồn gửi khi có một sự kiện phù hợp. Với GitHub và Application, endpoint thông dụng là:

~~~text
https://argocd.example.com/api/webhook
~~~

Trong GitHub, dùng content type `application/json` và chọn sự kiện cần thiết cho mục tiêu phát hiện thay đổi Git, thường là push. Shared secret cho GitHub được cấu hình qua khóa `webhook.github.secret` của `argocd-secret`. [Hướng dẫn webhook của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/) mô tả các thiết lập này.

Không dùng URL giao diện web hoặc URL API sync thay cho endpoint webhook. Không gửi token quản trị Argo CD trong cấu hình Git webhook chỉ để “cho phép deploy”.

### 3.1. Tín hiệu và trạng thái nguồn là hai thứ khác nhau

Một event cho biết có điều đáng kiểm tra, còn Git vẫn là nguồn để Argo CD lấy cấu hình mong muốn. Payload webhook không thay thế nội dung repository, quyền đọc Git hay cấu hình Application.

Nếu Git không truy cập được, event đến nhanh vẫn không giúp Argo CD đọc được manifest. Nếu Application trỏ vào commit cố định cũ, một push mới lên main cũng không tự sửa `targetRevision` sang commit mới.

Khi một repository có nhiều push liên tiếp, ứng dụng theo dõi một nhánh có thể hội tụ trực tiếp về trạng thái mới hơn tại lúc xử lý. Không coi webhook là một hàng đợi bảo đảm “mỗi commit tương ứng đúng một lần deploy theo thứ tự”.

### 3.2. Ưu điểm

Webhook thường giảm khoảng chờ trước khi bắt đầu kiểm tra. Nó đặc biệt hữu ích khi:

- Có yêu cầu phát hiện thay đổi sớm.
- Repository ít thay đổi nhưng mỗi thay đổi cần được thấy nhanh.
- Có nhiều ứng dụng và muốn tránh dùng polling rất ngắn.
- Có khả năng vận hành endpoint, ingress và xác thực webhook đáng tin cậy.

Webhook cũng tạo dữ liệu chẩn đoán phía nhà cung cấp: event, thời điểm delivery, mã phản hồi và số lần gửi lại. Những dữ liệu này hữu ích khi nối chuỗi bằng chứng từ push tới refresh.

### 3.3. Chi phí và giới hạn

Webhook bổ sung một đường đi mạng và một thành phần vận hành:

~~~text
Git provider
  → DNS/TLS
  → firewall hoặc gateway
  → ingress hoặc reverse proxy
  → webhook handler
  → hàng đợi refresh
  → application controller
  → repo-server và Git
~~~

Bất kỳ điểm nào trong đường đi cũng có thể gây chậm hoặc lỗi. Một HTTP 2xx chỉ phản ánh delivery ở lớp HTTP theo cách endpoint xử lý; nó không phải biên nhận hoàn tất sync.

Webhook có thể bị mất, trùng, chậm hoặc được gửi lại. Cần kiểm tra cơ chế delivery của nhà cung cấp thay vì mặc định mọi bên đều tự retry. Chẳng hạn [GitHub không tự động redeliver các delivery thất bại](https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries); có thể gửi lại thủ công hoặc xây dựng một cơ chế xử lý riêng.

## 4. So sánh ba phương án triển khai

| Tiêu chí | Chỉ polling | Chỉ webhook | Webhook kết hợp polling |
|---|---|---|---|
| Độ trễ khi đường đi bình thường | Chờ lần kiểm tra tiếp theo | Thường phát hiện sớm | Thường phát hiện sớm |
| Mất delivery | Không phụ thuộc delivery | Cần cơ chế khôi phục khác | Polling làm đường dự phòng |
| Kết nối vào Argo CD | Không bắt buộc cho phát hiện Git | Cần một đường nhận event | Cần cho đường nhanh |
| Công việc khi Git không đổi | Vẫn có kiểm tra định kỳ | Có thể giảm kiểm tra theo chu kỳ | Phụ thuộc chu kỳ dự phòng |
| Độ phức tạp vận hành | Thấp hơn | Endpoint, auth, delivery, recovery | Thêm endpoint nhưng có đường phục hồi |
| Phù hợp mạng kín | Thường dễ bố trí hơn | Cần relay hoặc đường nhận thích hợp | Tùy kiến trúc mạng |
| Khả năng hội tụ khi mất event | Lần poll sau | Không được mặc định bảo đảm | Lần poll sau, nếu nguồn truy cập được |

Với phần lớn hệ thống cần phát hiện nhanh và vẫn muốn phục hồi khi mất event, webhook kết hợp polling là điểm khởi đầu hợp lý. Đây là khuyến nghị thiết kế, không phải yêu cầu bắt buộc của Argo CD.

Chỉ polling vẫn là lựa chọn tốt nếu yêu cầu độ trễ cho phép và tổ chức muốn giữ control plane trong mạng riêng. Chỉ webhook cần một quyết định có chủ đích: ai phát hiện event bị mất, phát hiện sau bao lâu và cơ chế nào chủ động đối soát lại nguồn?

### 4.1. Bật webhook không tự làm giảm tải polling

Nếu giữ nguyên chu kỳ polling, bật webhook có thể thêm các lần refresh sớm mà không bỏ công việc định kỳ. Lợi ích đầu tiên là giảm độ trễ.

Để giảm tải định kỳ, cần đánh giá việc kéo dài chu kỳ dự phòng. Khi đó chấp nhận một đánh đổi rõ ràng: lúc webhook hỏng, thời gian chờ phát hiện từ đường dự phòng có thể dài hơn.

Không nên vừa tăng chu kỳ lên nhiều giờ vừa tiếp tục báo rằng “có polling nên mất webhook cũng không sao”. Độ trễ khi mất event phải được đo và phù hợp yêu cầu vận hành.

### 4.2. Chọn từ yêu cầu, không chọn từ tên công nghệ

Một bảng quyết định đơn giản:

| Điều kiện | Hướng xem xét |
|---|---|
| Mạng không cho phép inbound và chấp nhận chờ vài phút | Polling |
| Cần phản hồi nhanh, có endpoint an toàn | Webhook cùng polling dự phòng |
| Nguồn có giới hạn API/Git nghiêm ngặt | Webhook, cache và polling phù hợp tải |
| Không có quy trình theo dõi failed delivery | Tránh phụ thuộc duy nhất vào webhook |
| Có hàng nghìn ứng dụng trong monorepo | Đo fan-out, queue, cache và cả hai loại trigger |
| Application pin vào commit cố định | Cần thay đổi desired revision; trigger không tự nâng revision |

## 5. Thiết kế ngân sách thời gian phát hiện

Không đo thời gian từ push tới Pod Ready rồi quy toàn bộ cho webhook hoặc polling.

Có thể tách:

~~~text
t0: commit hoặc ref mới đã sẵn sàng ở nguồn
t1: event đến endpoint, hoặc tới lượt polling
t2: refresh bắt đầu được xử lý
t3: resolve nguồn và render thành công
t4: trạng thái so sánh được cập nhật
t5: sync được bắt đầu
t6: sync kết thúc
t7: ứng dụng đạt điều kiện health/runtime
~~~

Các khoảng thời gian có ý nghĩa khác nhau:

- `t1 - t0`: chờ trigger, gồm delivery hoặc lịch polling.
- `t2 - t1`: hàng đợi và điều phối.
- `t3 - t2`: truy cập nguồn, cache và render.
- `t4 - t0`: độ trễ phát hiện thay đổi theo định nghĩa vận hành đã chọn.
- `t7 - t0`: thời gian phân phối hoàn chỉnh theo điều kiện runtime.

Đây là mô hình đo lường đề xuất cho bài học. Trong triển khai thực, các mốc có thể phải suy từ nhiều log hoặc metric; không phải mọi phiên bản đều xuất sẵn một metric cho từng mốc.

### 5.1. Ví dụ về polling

Giả sử một chu kỳ cố định 300 giây, không có jitter, không có lỗi và commit có thể xuất hiện đều trong chu kỳ. Thời gian chờ tới lượt kiểm tra có thể gần 0 tới 300 giây; trung bình gần 150 giây trong giả định đó.

Đây chỉ là thời gian chờ lịch, chưa có queue, fetch hay render. Có jitter hoặc các sự kiện khác, phân bố thực sẽ khác. Không dùng phép tính này làm SLA cứng cho controller.

### 5.2. Ví dụ về đường dự phòng

Đội vận hành đặt mục tiêu:

~~~text
Đường webhook bình thường:
  phần lớn thay đổi được so sánh trong vòng một phút.

Khi mất webhook:
  thay đổi vẫn được phát hiện trong khoảng dự phòng đã thống nhất,
  với điều kiện Git và Argo CD hoạt động bình thường.
~~~

Nếu chu kỳ dự phòng là 10 phút cộng jitter, mục tiêu dự phòng phải tính cả jitter và tải xử lý. Việc endpoint trả lỗi trong 20 phút không có nghĩa ứng dụng phải chờ đủ 20 phút nếu polling vẫn hoạt động.

Ngược lại, Git cùng lúc mất kết nối thì cả webhook và polling đều có thể không đọc được desired state mới. Hai trigger khác nhau không tạo ra hai bản sao độc lập của repository.

## 6. Cấu hình polling và hiểu tác động của cache

### 6.1. Đọc cấu hình thực tế trước khi thay đổi

Ví dụ lệnh đọc:

~~~bash
kubectl -n argocd get configmap argocd-cm \
  -o jsonpath='{.data.timeout\.reconciliation}{"\n"}{.data.timeout\.reconciliation\.jitter}{"\n"}'
~~~

Tên namespace có thể khác nếu Argo CD được cài ở namespace khác. Nếu key không được khai báo, cần kiểm tra mặc định của phiên bản và cấu hình tham số khởi động đang dùng.

Nếu triển khai qua Helm, Kustomize hoặc một repository quản lý chính Argo CD, cập nhật tại nguồn quản lý đó. Sửa trực tiếp một ConfigMap do GitOps quản lý có thể bị khôi phục ở vòng đối soát sau.

### 6.2. Thay đổi chu kỳ cần đúng thành phần nhận cấu hình

[Tài liệu argocd-cm](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/) ghi rằng `timeout.reconciliation` còn ảnh hưởng thời hạn cache Git revision của repo-server, và thay đổi thiết lập này cần restart repo-server cùng application controller theo cách triển khai phù hợp. Không suy rằng lưu ConfigMap là mọi tiến trình đã dùng giá trị mới.

Trong môi trường dùng Deployment, StatefulSet, chart tùy biến hoặc tên resource khác, phải xác định đúng workload. Tránh sao chép một lệnh restart toàn bộ namespace chỉ để áp dụng một thay đổi chu kỳ.

### 6.3. Vì sao không tắt polling một cách máy móc?

Đặt:

~~~yaml
data:
  timeout.reconciliation: "0"
~~~

sẽ tắt đối soát theo timeout cho Application. Nó không có nghĩa tắt mọi loại reconcile, cũng không tự tắt chu kỳ generator của ApplicationSet.

Theo cùng [tài liệu cấu hình](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/), khi giá trị này bằng 0, thời hạn cache revision của repo-server chuyển sang cấu hình default cache expiration, mặc định có thể là 24 giờ nếu không override. Do đó cần đánh giá cả trigger lẫn cache trước khi thiết kế hệ thống phụ thuộc duy nhất vào webhook.

Không nên suy rằng mọi kiểu refresh, nguồn và phiên bản đều xử lý cache giống nhau. Cần kiểm chứng trong bản đang chạy bằng một thay đổi nguồn thực và bằng thử nghiệm mất event.

Đặc biệt, đặt reconciliation timeout bằng 0 không phải cách dừng triển khai an toàn cho một sự cố. Automated sync, các sự kiện khác và operation đang chạy là những yếu tố riêng. Nếu cần dừng một luồng phân phối, dùng cơ chế kiểm soát phù hợp với phạm vi đó thay vì xem việc tắt polling như một nút pause.

## 7. Cấu hình webhook GitHub theo từng lớp

Ví dụ sau hướng tới một Application đọc GitHub. Với nhà cung cấp khác, kiểm tra event, cơ chế xác thực và khả năng hỗ trợ của phiên bản Argo CD.

### 7.1. Endpoint và mạng

Xác định đường đi mà GitHub có thể truy cập:

~~~text
https://argocd.example.com/api/webhook
~~~

Có thể dùng một hostname chuyên biệt ở gateway rồi chỉ chuyển tiếp đúng đường webhook tới Argo CD, nếu kiến trúc mạng yêu cầu. Không cần mở toàn bộ giao diện và API quản trị chỉ để nhận một loại event.

Kiểm tra các lớp sau:

| Lớp | Điều cần xác nhận |
|---|---|
| DNS | Nhà cung cấp resolve được hostname |
| TLS | Chuỗi chứng chỉ và hostname hợp lệ |
| Firewall | Cho phép đường đi cần thiết |
| Ingress | Route đúng path, method và backend |
| Proxy auth | Không chuyển webhook sang trang đăng nhập SSO |
| Payload | Body và header xác thực được giữ đúng |
| Handler | Event và nguồn được hỗ trợ |

Nếu hệ thống SSO ở gateway áp dụng cho mọi đường dẫn, một webhook có thể nhận HTML đăng nhập hoặc redirect. Cần thiết kế ngoại lệ đúng endpoint kết hợp xác thực webhook, thay vì bỏ xác thực cho toàn bộ control plane.

### 7.2. Shared secret

Fragment minh họa khóa cấu hình:

~~~yaml
stringData:
  webhook.github.secret: "<gia-tri-bi-mat-duoc-cap-an-toan>"
~~~

Đây là phần cần tích hợp vào cơ chế quản lý `argocd-secret` hiện có, không phải manifest đầy đủ để thay thế Secret. Giữ nguyên các key khác và không commit giá trị bí mật thật vào repository công khai hoặc repository cấu hình không được thiết kế để lưu bí mật.

Webhook secret xác thực thông báo; credential repository cho phép đọc Git; token Argo CD cho phép gọi API theo RBAC. Ba thứ này có vai trò riêng, không nên dùng thay thế cho nhau.

GitHub dùng chữ ký của payload với shared secret để kiểm tra nguồn gửi và tính toàn vẹn. Nếu có relay tự viết hoặc gateway xử lý body, phải giữ đúng dữ liệu cần xác thực. [Hướng dẫn xác thực webhook của GitHub](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) mô tả việc kiểm tra chữ ký trước khi xử lý.

Không đưa shared secret vào query string của URL GitHub webhook. Không cần tạo credential có quyền sync để dùng cơ chế xác thực này.

### 7.3. Chọn event và kiểm tra delivery

Tạo webhook trong repository Git dùng làm nguồn của Application, chọn JSON và event cần thiết. Khi CI build code ở repository A nhưng Argo CD đọc cấu hình ở repository B, webhook phát hiện triển khai phải liên quan tới B. Một push code vào A không thay thế commit cấu hình ở B.

Sau một push thử, xem delivery ở phía nhà cung cấp:

- Event nào được gửi?
- Repository và ref trong payload có đúng không?
- Delivery gửi tới URL nào?
- Phản hồi có phải từ handler mong đợi không?
- Thời gian phản hồi có phù hợp không?

Một ping kiểm tra endpoint không chứng minh push event sẽ chọn đúng Application. Một HTTP 200 từ reverse proxy cũng chưa chứng minh request đã tới backend đúng.

### 7.4. Giới hạn tải và payload

Endpoint nhận thông báo từ bên ngoài cần được bảo vệ phù hợp. Chọn event tối thiểu, dùng HTTPS và xác thực payload; đây cũng là các khuyến nghị trong [hướng dẫn webhook của GitHub](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks).

Đánh giá body-size limit, timeout và rate limit ở gateway/ingress. Argo CD có thiết lập `webhook.maxPayloadSizeMB`; kiểm tra tài liệu của bản đang dùng khi chọn giá trị. Một giới hạn quá nhỏ có thể loại bỏ push hợp lệ lớn; một giới hạn quá rộng có thể tăng chi phí xử lý.

Ví dụ fragment sau chỉ minh họa việc đặt giới hạn sau khi đã đo payload:

~~~yaml
data:
  webhook.maxPayloadSizeMB: "5"
~~~

Năm MB không phải khuyến nghị chung. Cần tính cả giới hạn thấp hơn ở proxy và trường hợp batch push nhiều file. Nếu gateway từ chối request, handler Argo CD không có cơ hội xử lý payload.

## 8. Phân biệt Application và ApplicationSet

Có hai câu hỏi khác nhau:

1. Workload của một Application hiện có đã có desired state mới chưa?
2. Generator có cần tạo, sửa hoặc loại bỏ các Application không?

Hai câu hỏi có thể liên quan cùng một commit nhưng được xử lý bởi các controller khác nhau.

| Luồng | Thành phần chính | Ví dụ thay đổi |
|---|---|---|
| Refresh Application | Argo CD API server và application controller | Đổi ConfigMap trong path ứng dụng |
| Reconcile ApplicationSet | ApplicationSet controller | Thêm thư mục tạo ứng dụng hoặc đổi dữ liệu generator |
| Sync workload | Application controller | Apply tài nguyên của Application sau khi được phép |

### 8.1. Git generator có chu kỳ riêng

Theo [tài liệu Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-polling-interval), ApplicationSet dùng chu kỳ Git polling riêng, mặc định thường là ba phút, có thể đổi qua cấu hình controller hoặc `requeueAfterSeconds`.

Fragment minh họa:

~~~yaml
spec:
  generators:
    - git:
        repoURL: https://github.com/example/gitops-config.git
        revision: main
        requeueAfterSeconds: 300
        directories:
          - path: apps/*
~~~

Đây là fragment generator, chưa phải ApplicationSet hoàn chỉnh. Việc đổi `timeout.reconciliation` của Application không tự đặt giá trị `requeueAfterSeconds` này.

### 8.2. Webhook của ApplicationSet là endpoint xử lý riêng

ApplicationSet có webhook server riêng; không phải cùng backend với webhook API server dùng để refresh Application. Có thể cùng dùng path `/api/webhook` nhưng cần route tới đúng service theo cấu hình. [Hướng dẫn Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#webhook-configuration) mô tả yêu cầu expose webhook server của ApplicationSet.

Nếu muốn một event thúc đẩy cả hai luồng, cần thiết kế delivery/routing tương ứng. Một path giống nhau không tự phát quảng bá event tới mọi controller.

Không giả định service name hoặc port của chart này sẽ giống mọi cách cài đặt khác. Đọc service và cấu hình chart/manifests của bản đang dùng.

### 8.3. Pull Request generator cũng không dùng lịch của Application

Pull Request generator kiểm tra trạng thái PR, không chỉ commit của một nhánh. [Tài liệu PR generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/#webhook-configuration) mô tả polling mặc định 30 phút và webhook cho các sự kiện PR liên quan.

Nếu ứng dụng preview chỉ xuất hiện khi thêm label, một push webhook tới API server của Application không thay thế event label mà generator cần nhận. Việc đóng PR cũng là thay đổi vòng đời ứng dụng cần được phát hiện theo luồng generator.

Độ trễ tổng có thể gồm hai tầng: generator phát hiện thay đổi để cập nhật Application, sau đó Application phát hiện và xử lý desired state workload. Chẩn đoán đúng tầng sẽ hiệu quả hơn việc giảm mọi chu kỳ xuống mức rất ngắn.

## 9. Thực hành so sánh polling và webhook

Thực hiện trong môi trường học có một repository Git và một Argo CD dùng riêng hoặc được cho phép thử nghiệm. Bài tập không yêu cầu thay đổi cấu hình toàn cục của hệ thống production.

### 9.1. Chuẩn bị ứng dụng nhỏ

Giả định đã có:

- Namespace đích `webhook-lab`.
- AppProject `gitops-lab` cho phép đúng repository, cluster và namespace cần dùng.
- Quyền đọc Git của Argo CD.
- Quyền tạo Application trong namespace Argo CD của môi trường học.

Trong repository riêng, tạo `apps/webhook-lab/settings.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delivery-settings
  namespace: webhook-lab
data:
  MESSAGE: "revision-one"
~~~

Tạo `apps/webhook-lab/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - settings.yaml
~~~

Application minh họa:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: webhook-lab
  namespace: argocd
spec:
  project: gitops-lab
  source:
    repoURL: https://github.com/example/gitops-webhook-lab.git
    targetRevision: main
    path: apps/webhook-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: webhook-lab
~~~

Thay URL, tên project, cluster và namespace bằng giá trị thực tế. Không khai báo automated sync trong bài tập để quan sát phát hiện thay đổi độc lập với apply tài nguyên.

Đưa commit ban đầu lên nhánh main và tạo Application theo quy trình của môi trường học. Thực hiện manual sync ban đầu khi đã review diff để có một mốc live state tương ứng `revision-one`.

### 9.2. Quan sát mà không chủ động refresh

Dùng lệnh đọc trạng thái:

~~~bash
kubectl -n argocd get application webhook-lab \
  -o jsonpath='{.status.reconciledAt}{"\n"}{.status.sync.revision}{"\n"}{.status.sync.status}{"\n"}'
~~~

Lệnh này đọc Application CR. Nó không yêu cầu một lần refresh từ API Argo CD.

Có thể đọc lặp lại bằng watch hoặc một công cụ quan sát tương ứng. Khi đo polling tự nhiên, tránh bấm Refresh trong UI hoặc chạy lệnh có `--refresh`; các thao tác đó sẽ thay đổi nguyên nhân kích hoạt.

`reconciledAt` là một mốc đối soát, không phải bằng chứng đầy đủ rằng commit mong muốn đã được triển khai. Kết hợp revision so sánh, diff của ConfigMap và trạng thái live để hiểu đúng.

### 9.3. Lần thử chỉ dựa vào polling

Trong repository lab, chưa bật webhook hoặc tạm vô hiệu hóa webhook riêng của lab.

1. Đổi `MESSAGE` thành `revision-two`.
2. Commit và push lên nhánh main theo quy trình của repository.
3. Ghi thời điểm Git đã nhận push và full commit SHA.
4. Quan sát Application mà không manual refresh.
5. Ghi thời điểm revision so sánh và diff thể hiện thay đổi mới.
6. Xác nhận live ConfigMap vẫn giữ giá trị cũ do chưa manual sync.

Đọc live ConfigMap:

~~~bash
kubectl -n webhook-lab get configmap delivery-settings \
  -o jsonpath='{.data.MESSAGE}{"\n"}'
~~~

Kết quả dự kiến là Application phát hiện thay đổi và OutOfSync trong khi live vẫn `revision-one`. Nếu revision nguồn mới không làm manifest đổi, trạng thái có thể vẫn Synced; đó là lý do lab chủ động đổi dữ liệu ConfigMap.

### 9.4. Lần thử có webhook

Cấu hình webhook riêng của repository lab theo hướng dẫn ở phần trước, giữ polling hoạt động.

1. Xử lý trạng thái lab hiện tại để có một mốc đã biết; nếu cần sync, review rồi thực hiện thủ công.
2. Đổi `MESSAGE` sang một giá trị mới, chẳng hạn `revision-three`.
3. Commit và push.
4. Ghi delivery ID, thời điểm gửi và mã phản hồi.
5. Quan sát thời điểm Application so sánh với revision mới.
6. Kiểm tra log để xác định có dấu hiệu refresh liên quan webhook.

Một lần phát hiện nhanh chưa đủ chứng minh webhook là nguyên nhân, vì polling có thể vừa đến lượt. Hãy đối chiếu delivery, log và mốc reconcile; có thể lặp lại vài lần với các commit riêng để đánh giá phân bố thời gian.

Không dùng cùng một commit cho mọi lần thử rồi kết luận không có refresh vì manifest không đổi. Mỗi lần đo cần một thay đổi xác định và một mốc ban đầu rõ ràng.

### 9.5. Thử mất event và phục hồi

Chỉ trên webhook của lab:

1. Tạm vô hiệu hóa delivery hoặc tạo một khoảng chặn đã được kiểm soát.
2. Push một thay đổi mới.
3. Xác nhận không có delivery thành công tương ứng.
4. Quan sát liệu polling có phát hiện thay đổi sau đó hay không.
5. Khôi phục webhook và kiểm tra một push mới.

Không tắt polling toàn cục để làm bài đo này. Mục tiêu là kiểm chứng đường dự phòng, không gây ảnh hưởng tới các Application khác.

Ghi bảng kết quả:

| Lần thử | Commit | Webhook delivery | Thời điểm phát hiện | Cơ chế có bằng chứng | Live đã đổi chưa? |
|---|---|---|---|---|---|
| Polling | SHA A | Không bật | Mốc đo thực tế | Chu kỳ kiểm tra | Chưa nếu chưa sync |
| Webhook | SHA B | Thành công | Mốc đo thực tế | Delivery và log | Chưa nếu chưa sync |
| Mất event | SHA C | Không thành công | Mốc đo thực tế | Polling dự phòng | Theo sync policy |
| Khôi phục | SHA D | Thành công | Mốc đo thực tế | Delivery và log | Theo sync policy |

Không điền sẵn các con số lý tưởng vào báo cáo. Chính số liệu thực đo mới cho thấy hệ thống đang hoạt động ra sao.

## 10. Quan sát hệ thống và đặt cảnh báo phù hợp

Một thiết kế vận hành nên quan sát ít nhất bốn tầng:

| Tầng | Bằng chứng cần có |
|---|---|
| Nhà cung cấp Git | Delivery thành công/thất bại, thời điểm, event, ref |
| Endpoint và gateway | HTTP status, latency, body-size rejection, TLS/network error |
| Argo CD | Refresh được yêu cầu, lỗi source/render, queue hoặc thời gian xử lý |
| Ứng dụng | Revision so sánh, sync operation, health và runtime |

Không cần lưu toàn bộ payload chứa thông tin repository vào log phổ biến. Lưu metadata đủ để liên kết sự kiện; bảo vệ dữ liệu chẩn đoán theo quyền phù hợp.

### 10.1. Đừng chỉ cảnh báo “không có webhook”

Repository có thể không có thay đổi trong nhiều ngày, nên không có event chưa phải sự cố. Một cảnh báo có ý nghĩa cần một tín hiệu kỳ vọng, ví dụ biết Git đã có một revision mới nhưng sau khoảng thời gian quy định Application vẫn chưa so sánh tới revision phù hợp.

Có thể dùng một repository hoặc Application canary dành riêng cho kiểm tra đường phát hiện, nếu tổ chức cần kiểm chứng định kỳ. Không tạo commit giả vào repository production chỉ để sinh số liệu mà chưa có quy trình thống nhất.

### 10.2. Phân biệt độ mới của so sánh và độ mới của triển khai

Một Application có thể đã so sánh revision mới nhưng chờ manual sync hoặc sync window. Cảnh báo “chưa deploy” khi đó có nguyên nhân khác với “chưa phát hiện nguồn”.

Với ứng dụng nhiều source, cần theo dõi tập revision phù hợp thay vì chỉ một trường revision đơn. Với ứng dụng pin commit, revision kỳ vọng phải lấy từ cấu hình đã được chấp nhận, không phải luôn lấy HEAD của main.

### 10.3. Chọn metric theo bản đang chạy

Tên metric, label và khả năng quan sát queue có thể thay đổi theo phiên bản. Xác nhận endpoint metrics và tài liệu release trước khi viết dashboard hoặc alert.

Một metric HTTP thành công chỉ đo delivery. Một metric số lần reconcile không tự chứng minh repository mới nhất đã được đọc. Cần kết hợp các tín hiệu để tránh tạo một dashboard xanh trong khi desired state vẫn cũ.

## 11. Chẩn đoán theo chuỗi bằng chứng

### 11.1. Push rồi không thấy webhook delivery

Kiểm tra webhook thuộc repository nào, có bị disable không, event có được chọn không và push vào ref nào. Xác nhận CI đã push cấu hình tới đúng repository mà Application đọc.

Build image thành công không chứng minh bước cập nhật Git đã chạy. Nếu CI tạo PR nhưng chưa merge, Application theo dõi main không bắt buộc phải thấy nội dung của nhánh PR.

### 11.2. Delivery lỗi HTTP

| Dấu hiệu | Hướng kiểm tra |
|---|---|
| Không kết nối được | DNS, firewall, route, endpoint khả dụng |
| Lỗi chứng chỉ | TLS chain, hostname, hạn chứng chỉ |
| Redirect hoặc HTML login | Gateway SSO và route webhook |
| 404 | Path, ingress rewrite, backend |
| 401/403 | Secret, xác thực, gateway policy |
| 413 | Giới hạn body tại proxy hoặc handler |
| 429 | Rate limit tại thành phần đang trả phản hồi |
| 5xx hoặc timeout | Backend, overload, proxy timeout, log liên quan |

Mã trạng thái chỉ gợi ý một lớp lỗi. Đọc body phản hồi và log của thành phần thực sự trả mã đó; không mặc định mọi 403 đều do Argo CD webhook secret sai.

### 11.3. Delivery thành công nhưng Application không đổi

Kiểm tra tuần tự:

1. Request có tới đúng webhook backend cho Application hay ApplicationSet không?
2. Repository trong event có tương ứng nguồn Application không?
3. Ref được push có liên quan `targetRevision` không?
4. Application có đang theo dõi commit cố định hoặc một nhánh khác không?
5. Có bộ lọc path hoặc cấu hình bỏ qua reconcile không?
6. Refresh có bị chậm trong queue không?
7. Có lỗi đọc repository hoặc render không?
8. Commit mới có thực sự làm manifest thay đổi không?

Đừng bắt đầu bằng cách bật automated sync. Điều đó không sửa được route sai, ref sai hoặc lỗi đọc Git, và còn trộn lẫn hai giai đoạn đang cần chẩn đoán.

### 11.4. Manual refresh có tác dụng nhưng tự động phát hiện chậm

Đối chiếu webhook delivery, chu kỳ thực tế, việc áp dụng cấu hình sau restart, cache và queue. Một hard refresh có thể làm mất dấu vấn đề cache trong phép thử, vì vậy ghi rõ đã dùng kiểu refresh nào.

Lệnh hỗ trợ chẩn đoán:

~~~bash
argocd app get webhook-lab --app-namespace argocd --refresh

argocd app get webhook-lab --app-namespace argocd --hard-refresh
~~~

Theo [tham chiếu argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/), hai tùy chọn có ý nghĩa khác nhau; hard refresh bao gồm làm mới cache manifest mục tiêu. Đây là thao tác yêu cầu refresh, không phải lệnh sync.

Dùng chúng sau khi đã thu số liệu của quá trình tự nhiên. Đừng dùng manual refresh mỗi vài giây rồi lấy thời gian đó làm kết quả đo polling.

### 11.5. Refresh đã xảy ra nhưng ứng dụng chưa triển khai

Chuyển sang kiểm tra sync policy, sync window, quyền, operation, hook, lỗi apply và health. Nếu trạng thái đã phản ánh revision mới cùng diff đúng thì đường phát hiện nguồn đã làm được nhiệm vụ; phần chậm còn lại nằm ở giai đoạn sau.

## 12. Monorepo, fan-out và những bộ lọc dễ bỏ sót

Một push vào monorepo có thể liên quan hàng trăm Application. Webhook có thể giảm độ trễ trigger nhưng đồng thời tạo một đợt refresh lớn.

Cần đo:

- Số Application chịu ảnh hưởng của một event.
- Queue và thời gian render trong đợt push lớn.
- CPU, memory và khả năng truy cập Git.
- Tỷ lệ output thực sự đổi so với số ứng dụng được kiểm tra.
- Hiệu quả cache trong các tình huống thường gặp.

### 12.1. Bộ lọc path phải chứa dependency thật

Argo CD có annotation `argocd.argoproj.io/manifest-generate-paths` để hỗ trợ tránh công việc không cần thiết. [Tài liệu mở rộng quy mô monorepo](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#manifest-paths-annotation) giải thích cách nó tương tác với thay đổi file và cache.

Ví dụ fragment:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/manifest-generate-paths: "/apps/catalog;/shared/catalog"
~~~

Chỉ dùng khi hai đường dẫn thực sự bao phủ đầu vào liên quan. Nếu catalog còn phụ thuộc một base ở `platform/common` mà không được xét, thay đổi base có thể không tạo hành vi làm mới như mong đợi.

Khả năng xử lý changed files và hỗ trợ provider cần được đối chiếu với phiên bản. Annotation không biến một webhook thành bộ phân tích dependency hoàn chỉnh cho mọi công cụ template.

Không dùng path filter để che một nguồn quá tải chưa được hiểu. Khi chưa chắc dependency, phạm vi rộng và đúng thường tốt hơn một bộ lọc hẹp nhưng bỏ sót desired state.

### 12.2. Jitter không chỉ liên quan polling

Các bản Argo CD hỗ trợ cấu hình webhook refresh jitter có thể phân tán đợt refresh khi một event ảnh hưởng nhiều ứng dụng. [Tài liệu HA hiện hành](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#webhook-reconciliation-jitter) mô tả các tùy chọn cho cơ chế này.

Đối chiếu phiên bản trước khi dùng các key mới; không chép chúng vào bản cũ rồi giả định có tác dụng. Tăng độ phân tán cũng tăng độ trễ cho một số ứng dụng, nên phải tính vào ngân sách thời gian.

Không nên tăng số worker vô hạn để xử lý mọi event ngay lập tức. Nếu repo-server, Git hoặc Kubernetes API đã là nút nghẽn, tăng concurrency có thể chỉ chuyển tải sang thành phần đang quá tải.

## 13. Các trường hợp nguồn không đổi theo cách bạn nghĩ

### 13.1. Application pin commit

~~~yaml
source:
  repoURL: https://github.com/example/gitops-config.git
  targetRevision: "<full-commit-sha>"
  path: apps/catalog
~~~

Push vào main không thay đổi commit đã pin. Muốn promotion sang commit mới, cần thay đổi revision trong nguồn quản lý Application theo quy trình đã chọn.

Polling hay webhook chỉ thay đổi thời điểm kiểm tra, không thay đổi ý nghĩa của pinning.

### 13.2. CI cập nhật repository khác

Repository code, repository GitOps và repository values có thể tách riêng. Thiết kế event theo dependency mà Argo CD thực sự đọc. Nếu một Application có nhiều source, từng nguồn có thể thay đổi độc lập.

Một webhook trên repository code không tự tạo commit image digest trong repository GitOps. Bước cập nhật cấu hình vẫn phải xảy ra.

### 13.3. Image tag bị ghi đè nhưng Git không đổi

Nguồn Git có thể vẫn chứa cùng chuỗi image tag. Điều đó khác với desired manifest thay đổi. Không kỳ vọng một Git webhook hoặc Git polling sẽ tự giải quyết việc theo dõi image registry, chọn version mới và ghi lại desired state.

Nếu dùng nguồn OCI hoặc webhook registry, cần kiểm tra khả năng hỗ trợ của đúng phiên bản, loại nguồn Application và cơ chế matching. Hỗ trợ một loại event OCI không đồng nghĩa mọi workload dùng image tag đều được tự cập nhật.

### 13.4. Commit mới nhưng manifest giống cũ

Một commit có thể chỉ sửa tài liệu hoặc chỉnh giá trị bị override ở nơi khác. Argo CD có thể thấy revision mới mà không có khác biệt cần sync.

Trong trường hợp này, trạng thái Synced không có nghĩa webhook hỏng. Kiểm tra nội dung desired output và revision so sánh, không chỉ tìm một lần rollout mới.

## 14. Đưa lựa chọn vào vận hành

Một quyết định có thể được ghi ngắn gọn:

~~~text
Nguồn:
  Repository cấu hình của ứng dụng, nhánh triển khai main.

Đường phát hiện nhanh:
  Git webhook qua HTTPS tới backend Application phù hợp.

Đường dự phòng:
  Polling với chu kỳ và jitter đã được xác minh trên bản đang chạy.

Mục tiêu:
  Định nghĩa riêng độ trễ phát hiện bình thường
  và độ trễ chấp nhận được khi mất event.

Bảo vệ:
  Xác thực provider, quyền đọc nguồn tối thiểu,
  giới hạn tải và bảo vệ metadata chẩn đoán.

Quan sát:
  Delivery → refresh/compare → sync → health/runtime.

Thử nghiệm:
  Push bình thường, event bị mất, event sai ref,
  endpoint lỗi, thay đổi base dùng chung, queue tăng.
~~~

Khi thay đổi cấu hình, thực hiện theo từng bước: đo hệ thống hiện tại, thêm webhook, kiểm chứng đường nhanh, kiểm chứng polling dự phòng, sau đó mới điều chỉnh chu kỳ nếu cần giảm tải. Giữ một phương án quay về cấu hình đã biết hoạt động.

Bài học được hoàn thành khi bạn có thể giải thích vì sao chọn cơ chế phát hiện, chứng minh một commit được nhận biết bằng bằng chứng cụ thể và chỉ ra hệ thống phục hồi thế nào khi event bị mất. Webhook giúp bắt đầu sớm; polling tạo một nhịp kiểm tra độc lập với delivery. Hiệu quả của toàn bộ chuỗi vẫn phụ thuộc việc đọc đúng nguồn, render thành công và thực hiện đúng chính sách triển khai.
