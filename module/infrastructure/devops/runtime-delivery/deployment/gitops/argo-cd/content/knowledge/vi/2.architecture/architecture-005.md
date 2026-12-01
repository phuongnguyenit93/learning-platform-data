# Vai trò của Redis và dữ liệu cache trong hệ thống

Redis giúp Argo CD tránh lặp lại các công việc tốn chi phí như dựng manifest và truyền lại dữ liệu ứng dụng đã tính được. Nó là một phần quan trọng của đường xử lý, nhưng không phải nơi định nghĩa trạng thái mong muốn hay nơi lưu duy nhất các tài nguyên ứng dụng.

Trong chương **Kiến trúc** của module `DEVOPS_ARGO_CD`, bài học này phân biệt Redis với Git, Kubernetes và các lớp cache khác. Bạn sẽ hiểu vì sao cache có thể tái tạo mà sự cố Redis vẫn cần được xử lý, khi nào refresh có ích và cần thu thập bằng chứng nào trước khi thay đổi cấu hình cache.

## 1. Dữ liệu gốc và dữ liệu dẫn xuất

Tài liệu Argo CD mô tả dữ liệu bền vững của hệ thống được lưu dưới dạng Kubernetes objects; Redis được dùng như cache có thể bỏ và dựng lại. Đây là nguyên tắc kiến trúc, không có nghĩa Redis không ảnh hưởng độ trễ hoặc mọi yêu cầu đều thành công khi Redis mất kết nối. [Argo CD High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/)

Hãy tách bốn câu hỏi:

| Câu hỏi | Nơi cần xem trước |
|---|---|
| Nhóm muốn triển khai cấu hình nào? | Nguồn Git/chart và cấu hình Application |
| Application, AppProject và cấu hình Argo CD hiện khai báo thế nào? | Kubernetes objects trong cluster quản lý Argo CD |
| Tài nguyên workload đang tồn tại và hoạt động thế nào? | Kubernetes API của cluster đích |
| Kết quả nào đã được tính và có thể dùng lại? | Các lớp cache, trong đó có Redis |

Ví dụ, một Application `catalog-dev` trỏ đến commit A. Repo-server dựng manifest từ A rồi lưu kết quả vào cache. Bản manifest đã dựng là dữ liệu dẫn xuất: có thể tính lại nếu còn nguồn A, đúng đầu vào và công cụ dựng cần thiết. Việc mất bản cache đó không đồng nghĩa commit A hay Deployment đang chạy bị xóa.

Tương tự, lưu được snapshot Redis không thay thế backup Kubernetes objects, credential/configuration cần phục hồi, nguồn triển khai và dữ liệu của ứng dụng.

## 2. Vì sao Argo CD cần Redis?

Một lần dựng manifest có thể phải đọc repo, resolve revision, tải chart/dependency, chạy Helm/Kustomize hoặc plugin và xử lý một tập tài nguyên lớn. Nếu mọi lần xem giao diện và reconcile đều làm lại mọi bước, số ứng dụng tăng sẽ kéo theo nhiều công việc trùng lặp.

Cache giúp tái sử dụng kết quả khi đầu vào tương ứng vẫn phù hợp. Mô hình đơn giản:

```text
Yêu cầu dữ liệu
    |
    v
Có kết quả cache phù hợp?
    | Có                         | Không
    v                            v
Đọc kết quả có sẵn          Đọc nguồn / tính lại
                                 |
                                 v
                           Ghi kết quả vào cache
                                 |
                                 v
                            Trả dữ liệu
```

Đây là nguyên lý chung, không mô tả tất cả nhánh xử lý lỗi và tối ưu nội bộ. Cache miss là tình huống thường gặp của một cache; lỗi kết nối Redis là một loại lỗi khác.

Ví dụ ước lượng để hiểu chi phí: nếu 100 yêu cầu độc lập đều phải render lại và mỗi lần tốn 3 giây công việc, tổng công việc render là 300 giây. Tái sử dụng kết quả có thể giảm phần tính lại. Con số này chỉ minh họa, không phải benchmark hoặc cam kết thời gian phản hồi của Argo CD.

## 3. Những nhóm dữ liệu nào có thể đi qua Redis?

### 3.1. Kết quả liên quan đến nguồn và manifest

Repo-server có cơ chế cache cho kết quả dựng manifest, thông tin ứng dụng trong nguồn và metadata của revision. Mã nguồn cũng thể hiện khả năng cache kết quả lỗi dựng manifest để tránh lặp lại công việc lỗi liên tục. Tên key và chi tiết cấu trúc là nội bộ, cần đọc theo phiên bản khi điều tra chuyên sâu. [Argo CD repo-server cache](https://raw.githubusercontent.com/argoproj/argo-cd/master/reposerver/cache/cache.go)

Ví dụ:

| Đầu vào/tình huống | Kết quả có thể tái sử dụng |
|---|---|
| Chart, revision và values xác định | Tập YAML sau render |
| Một revision đã được truy vấn metadata | Thông tin revision |
| Lần render gặp một lỗi đã ghi nhận | Kết quả lỗi theo cơ chế cache/retry hiện hành |

Vì vậy, thấy cùng một lỗi render xuất hiện lại không đủ để kết luận tiến trình vừa chạy lại toàn bộ lệnh dựng. Cần đọc log, revision và hành vi refresh của phiên bản đang dùng.

### 3.2. Dữ liệu ứng dụng đã được controller tính

Lớp app-state cache trong mã nguồn Argo CD có các thao tác lưu/đọc managed resources, resource tree và thông tin cluster. Đây là dữ liệu phục vụ trao đổi/đọc kết quả quan sát ứng dụng, không biến Redis thành Kubernetes API thay thế. [Argo CD app-state cache](https://raw.githubusercontent.com/argoproj/argo-cd/master/util/cache/appstate/cache.go)

Ví dụ, giao diện cần dựng cây `Application → Deployment → ReplicaSet → Pod`. Tái sử dụng cây tài nguyên đã tính có thể giảm công việc cho mỗi lượt đọc, nhưng cây đó vẫn phản ánh một quá trình quan sát có độ trễ. Khi có nghi ngờ, cần đối chiếu với trạng thái nguồn và cluster ở thời điểm liên quan.

### 3.3. Không dùng cấu trúc Redis như giao diện quản trị ổn định

Một key nội bộ có thể thay đổi giữa các phiên bản, được chia nhỏ, nén hoặc gắn với nhiều đầu vào. Không xây quy trình vận hành dựa vào việc sửa trực tiếp giá trị cache để thay cấu hình triển khai.

Muốn đổi desired state, sửa nguồn/cấu hình được quản lý. Muốn xem hoặc yêu cầu đối soát, dùng API/CLI được hỗ trợ. Redis không phải nơi để sửa image, đặt `Synced` hay đổi quyền Application bằng tay.

## 4. Redis không phải toàn bộ hệ thống cache

Một nhầm lẫn phổ biến là gọi mọi dữ liệu tạm của Argo CD là “Redis cache”. Thực tế có các lớp khác nhau:

| Lớp | Nơi lưu điển hình | Công việc được giảm |
|---|---|---|
| Clone/working copy Git | Đĩa của repo-server | Tải và chuẩn bị lại repo từ đầu |
| Kết quả dựng manifest và dữ liệu ứng dụng chia sẻ | Redis, cùng các lớp cache nội bộ liên quan | Render/tính/truyền lại kết quả |
| Live cluster cache | Bộ nhớ application controller, cập nhật qua Kubernetes watch | Truy vấn lại toàn bộ trạng thái cluster cho từng lượt reconcile |
| Trạng thái trên màn hình người dùng | Dữ liệu UI/API đang quan sát | Cách hiển thị tại một thời điểm |

Repo-server giữ bản clone cục bộ; application controller sử dụng watch để duy trì cache cluster. Vì vậy, làm mới manifest không đồng nghĩa xóa bản clone Git hay dựng lại toàn bộ live cache. [Argo CD Scaling Up](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#scaling-up)

Hãy nối triệu chứng với lớp dữ liệu:

- Repo-server hết dung lượng vì nhiều repo lớn: cần xem đĩa/bản clone, không chỉ RAM Redis.
- Controller thiếu bộ nhớ do quy mô tài nguyên: cần xem live cluster cache và tải controller.
- Cây tài nguyên đọc chậm cùng lỗi Redis: cần điều tra đường đọc/ghi cache liên quan.
- UI chưa đổi sau một commit: còn phải xem revision, refresh/reconcile và kết nối nguồn trước khi quy lỗi cho Redis.

## 5. Cache key, thời hạn và tính mới của dữ liệu

### 5.1. Cache phải gắn với đầu vào có ý nghĩa

Một kết quả render không chỉ phụ thuộc tên repo. Hai Application có cùng commit nhưng values khác nhau có thể sinh manifest khác nhau. Khi phân tích cache, luôn xác định revision đã resolve, path/chart, các tham số và bối cảnh dựng tương ứng.

Mô hình học tập:

```text
Kết quả manifest = Render(nguồn, revision, đường dẫn/chart, đầu vào cấu hình)
```

Đây không phải công thức tạo key nội bộ của Argo CD. Nó giúp giải thích vì sao “hai ứng dụng dùng chung repo” chưa đủ để kết luận chúng phải dùng cùng một kết quả.

### 5.2. TTL và eviction là hai cơ chế khác nhau

**TTL** là thời gian còn lại trước khi key hết hạn. Trong Redis, lệnh `TTL` trả thời gian còn lại, hoặc giá trị đặc biệt khi key không tồn tại/không có hạn dùng. [Redis TTL](https://redis.io/docs/latest/commands/ttl/)

**Eviction** là loại bỏ key theo chính sách khi vượt giới hạn bộ nhớ. Tùy chính sách, Redis có thể đẩy key ra hoặc từ chối thao tác ghi khi không thể giải phóng phù hợp. Giới hạn bộ nhớ Redis cũng phải được thiết kế cùng giới hạn tài nguyên container. [Redis Key Eviction](https://redis.io/docs/latest/develop/reference/eviction/)

Một cache entry có thể biến mất trước TTL vì eviction hoặc vì được vô hiệu hóa theo cơ chế ứng dụng. Ngược lại, key còn tồn tại không chứng minh dữ liệu phản ánh trạng thái mới nhất mà người dùng mong muốn; còn phải xem đầu vào và quá trình quan sát.

### 5.3. Thời hạn cache khác chu kỳ reconcile

Các tham số như `--repo-cache-expiration` và `--revision-cache-expiration` phục vụ những nhóm dữ liệu khác nhau. Chúng không phải cùng một ý nghĩa với thời gian application controller kiểm tra/reconcile nguồn. Tài liệu lệnh repo-server mô tả rõ các nhóm cache đó. [Lệnh argocd-repo-server](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-repo-server/)

Nếu giảm TTL quá thấp, hệ thống có thể phải render, đọc Git và tính lại nhiều hơn. Nếu quá dài trong một quy trình có đầu vào ngoài không được pin ổn định, dữ liệu đích có thể khó dự đoán. Cách bền vững hơn là quản lý revision/dependency rõ ràng, rồi tuning cache dựa trên số đo.

Ví dụ, một remote base hoặc chart bị sửa nội dung mà giữ nguyên tham chiếu/phiên bản làm việc tái sử dụng kết quả khó diễn giải. Trước khi thay TTL, hãy xác định nguồn thực tế nào có thể thay đổi mà cấu hình Application không thể hiện thành một revision mới.

## 6. Refresh, hard refresh và sync liên quan thế nào đến cache?

| Thao tác | Mục đích cần nhớ | Không nên suy ra |
|---|---|---|
| Refresh Application | Cập nhật dữ liệu quan sát/đối chiếu | Mọi cache toàn hệ thống đều bị xóa |
| Hard refresh Application | Làm mới cả dữ liệu ứng dụng và target manifest cache | Deployment/PVC/Pod sẽ bị tạo lại |
| Sync | Thực hiện thay đổi để đưa tài nguyên về đích | Bắt buộc xóa Redis hoặc bỏ qua mọi cache |

CLI hỗ trợ:

```bash
argocd app get catalog-dev --refresh
argocd app get catalog-dev --hard-refresh
```

`--hard-refresh` bao gồm làm mới target manifests cache. Nó là một cơ chế làm mới dữ liệu, không phải chế độ đồng bộ cưỡng bức. [Lệnh argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

Tuy nhiên, trong môi trường auto-sync, diff mới sau refresh có thể làm controller khởi động sync theo chính sách. Do đó, muốn quan sát mà kiểm soát thời điểm triển khai trong lab, cần chuẩn bị chính sách phù hợp từ đầu.

Hard refresh có thể hữu ích khi đã sửa một nguyên nhân bên ngoài nhưng còn gặp kết quả render cache, hoặc cần kiểm chứng đầu ra được dựng lại. Nếu nguyên nhân gốc vẫn là DNS, quyền repo, template lỗi hay dependency sai, làm mới cache không tự sửa nguyên nhân đó.

## 7. Phân biệt mất cache với Redis không khả dụng

Hai tình huống này thường bị gộp nhầm:

| Tình huống | Điều xảy ra về nguyên lý | Hướng xử lý |
|---|---|---|
| Redis hoạt động nhưng một key không còn | Cache miss; hệ thống có thể lấy/tính lại từ nguồn theo luồng xử lý | Quan sát chi phí tái tạo, không coi mọi miss là lỗi hạ tầng |
| Client không kết nối/đọc/ghi được Redis | Lỗi dependency; các đường xử lý liên quan có thể chậm hoặc lỗi | Kiểm tra endpoint, network, auth/TLS và tình trạng Redis |

Khả năng tái tạo cache không bảo đảm mọi tính năng vẫn hoạt động như thường khi service Redis không thể truy cập. Hành vi cụ thể phụ thuộc thành phần, loại yêu cầu và phiên bản; phải đọc lỗi thực tế thay vì chỉ dựa vào khẩu hiệu “cache có thể bỏ”.

### Các hệ quả cần phân biệt

- **Workload đã triển khai:** Pod/Service vẫn do Kubernetes quản lý; Redis của Argo CD không phải database nghiệp vụ của ứng dụng.
- **Control plane Argo CD:** xem dữ liệu, đối soát, render hoặc sync có thể bị ảnh hưởng ở các bước sử dụng Redis.
- **Sau khi cache được tạo lại:** nhiều lượt tính lại có thể tăng tải lên repo-server, Git/chart registry và controller trong giai đoạn đầu.

Ví dụ: Redis vừa trở lại nhưng repo nguồn đang mất kết nối. Những dữ liệu đã mất cache không thể được dựng lại thành công chỉ nhờ Redis khỏe. Cần phục hồi cả nguồn và các dependency tính toán tương ứng.

## 8. Redis đơn lẻ, HA và mục tiêu khả dụng

Cài đặt Argo CD có thể dùng Redis đơn lẻ hoặc cấu hình Redis có tính khả dụng cao tùy môi trường. Mục tiêu HA là giảm gián đoạn đường truy cập cache khi một thành phần lỗi; nó không thay thế tính đúng đắn của Git, quyền Kubernetes hoặc khả năng render.

Redis Sentinel hỗ trợ giám sát, phát hiện lỗi và điều phối failover cho Redis không dùng Redis Cluster; client cần sử dụng cách khám phá/kết nối phù hợp. Sentinel và Redis Cluster là các cơ chế khác nhau. [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)

Khi tiếp quản hệ thống, cần trả lời:

1. Redis được quản lý bởi manifest/chart Argo CD hay dịch vụ bên ngoài?
2. Client đang trỏ đến Service/proxy trực tiếp hay dùng Sentinel?
3. Cơ chế auth, CA/TLS và compression có đồng nhất giữa các client không?
4. Redis và các replica được bố trí ra sao giữa node/vùng lỗi?
5. Khi failover, client có phục hồi kết nối đúng và thời gian gián đoạn đã được đo chưa?

Không chỉ tăng số replica của một Deployment Redis rồi coi như đã có failover hoàn chỉnh. Topology, replication, discovery và client configuration cần khớp nhau. Các giá trị cài đặt phải được đọc theo chart/manifests và phiên bản hiện hành của hệ thống.

## 9. Điều tra Redis theo một chuỗi bằng chứng

### 9.1. Bắt đầu từ lỗi người dùng thấy

Ghi Application, thời điểm, API/CLI bị lỗi và message đầy đủ sau khi che thông tin nhạy cảm. Xác định vấn đề chỉ ở một ứng dụng, một repo, một cluster hay trên nhiều luồng cùng lúc.

Ví dụ: nếu một chart duy nhất báo YAML parse error nhưng các ứng dụng khác bình thường, đó không phải bằng chứng đủ mạnh cho sự cố Redis toàn hệ thống.

### 9.2. Kiểm tra tài nguyên nền tảng

Nếu namespace cài đặt là `argocd`:

```bash
kubectl -n argocd get pods,services
kubectl -n argocd get endpointslices
kubectl -n argocd get events --sort-by=.metadata.creationTimestamp
```

Xác định đúng tên Pod/Service Redis theo cách cài đặt; kiểm tra Ready, restart, OOMKilled, scheduling và endpoint. Sau đó đọc describe/log của Pod liên quan. Không giả định mọi môi trường đều có Pod tên `argocd-redis`.

### 9.3. Kiểm tra từ phía client bị ảnh hưởng

Đọc log của `argocd-server`, `argocd-repo-server` hoặc `argocd-application-controller` tương ứng. Dùng thời gian và message để phân biệt:

| Dấu hiệu | Giả thuyết cần kiểm chứng |
|---|---|
| DNS không phân giải endpoint | Tên service, namespace, DNS và cấu hình client |
| Timeout/refused | Service/endpoints, mạng, listener hoặc tải |
| Auth không khớp | Client dùng đúng credential và cơ chế xác thực chưa |
| TLS/certificate error | Client/server có khớp chế độ TLS, CA và hostname không |
| Lỗi ghi/bộ nhớ | Memory policy, giới hạn Redis và container, eviction/áp lực dữ liệu |
| Lỗi sau failover | Endpoint/discovery và khả năng phục hồi kết nối của client |

Kiểm tra từ một Pod ngẫu nhiên chưa chắc đại diện đường kết nối từ đúng client. Khi dùng công cụ chẩn đoán được tổ chức cho phép, thực hiện từ cùng phạm vi mạng và danh tính cần kiểm chứng.

### 9.4. Đọc metrics cùng nhau

Các metric của Argo CD như `argocd_redis_request_duration` và `argocd_redis_request_total` giúp theo dõi độ trễ/lỗi theo client và lệnh. Kết hợp với thời gian reconcile và metrics repo-server để xem ảnh hưởng lan sang đâu. [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/)

Ở Redis, cần theo dõi thêm bộ nhớ, connection, CPU, eviction và trạng thái replication/failover tùy topology. Đừng kết luận Redis là nút thắt chỉ từ CPU của Redis thấp hoặc một lần kiểm tra kết nối thành công.

### 9.5. Phục hồi theo nguyên nhân

Sửa đúng endpoint, network policy, credential/TLS hoặc tài nguyên trước. Khi kết nối ổn, theo dõi cache được tạo lại, tải render và Application quay về trạng thái quan sát mới. Nếu vẫn lỗi, nối lại chuỗi từ nguồn → render → cache → controller/API.

Không dùng xóa toàn bộ key như thao tác thử đầu tiên. Mất cache hàng loạt có thể tạo nhiều công việc tái tạo và xóa mất bằng chứng. Nếu cần một thao tác trên cache theo runbook, phải biết phạm vi, dữ liệu ảnh hưởng và điều kiện phục hồi trước khi thực hiện.

## 10. Cache có thể tái tạo vẫn có thể chứa dữ liệu nhạy cảm

Tính chất “có thể bỏ” nói về khả năng dựng lại, không nói dữ liệu được phép công khai. Argo CD cache manifest đã sinh trong Redis; nếu plugin đưa Secret vào giai đoạn render, nội dung đã giải mã có thể đi vào cache. Tài liệu Secret Management mô tả rõ rủi ro truy cập trực tiếp Redis/repo-server trong trường hợp này. [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/)

Những hệ quả thiết kế:

- Giới hạn bên có thể kết nối trực tiếp Redis và repo-server.
- Kiểm tra auth/TLS theo topology, không suy ra UI dùng HTTPS thì Redis cũng đã được bảo vệ tương tự.
- Không xuất key/value hoặc dump cache vào ticket, log dùng chung hay repo Git để tiện điều tra.
- Nén dữ liệu giúp giảm kích thước; nén không phải mã hóa bảo mật.
- Khi thiết kế cấp Secret, hiểu Secret được tạo ở cluster đích hay được chèn vào manifest trước khi cache.

Tài liệu repo-server có các tùy chọn Redis endpoint, TLS, CA và compression; phải cấu hình nhất quán ở các thành phần sử dụng cache và xác minh theo bản cài đặt thực tế. [Argo CD repo-server Options](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-repo-server/)

## 11. Thực hành quan sát cache mà không xóa Redis

Dùng Application lab `catalog-dev`, nguồn ổn định, không chứa Secret trong nội dung cần quan sát. Đặt sync thủ công và bảo đảm không có thay đổi đồng thời để tập trung vào dữ liệu đọc.

### Bước 1 — Ghi đầu vào và trạng thái

```bash
argocd app get catalog-dev -o yaml
argocd app get catalog-dev --show-operation
```

Ghi lại source/revision, path, đầu vào Helm/Kustomize, sync status và health. Không chia sẻ phần cấu hình có thông tin truy cập nhạy cảm.

### Bước 2 — Refresh thông thường

```bash
argocd app get catalog-dev --refresh
```

Quan sát log/metrics repo-server và controller quanh thời điểm đó. Xác định có lần render mới hay có kết quả được dùng lại nếu log/metric hiện hành cung cấp bằng chứng. Thời gian lệnh ngắn chưa đủ chứng minh cache hit.

### Bước 3 — Hard refresh một Application

```bash
argocd app get catalog-dev --hard-refresh
```

Quan sát target manifests và thông tin render. Với nguồn/đầu vào ổn định, kết quả cấu hình cần tương đương sau khi dựng lại. Không kỳ vọng hard refresh tự tạo lại Pod hoặc xóa tài nguyên.

### Bước 4 — Phân tích kết quả

| Quan sát | Cách diễn giải cần kiểm tra |
|---|---|
| Hard refresh chậm hơn | Có thêm tính toán/đọc nguồn hay còn độ trễ mạng khác? |
| Hai lần có thời gian gần nhau | Ứng dụng nhỏ, trạng thái cache và tải có giải thích được không? |
| Manifest đổi dù revision Git không đổi | Dependency ngoài, tham số, plugin hoặc dữ liệu dựng có ổn định không? |
| Cả hai đều lỗi kết nối Redis | Đây là lỗi dependency, không chỉ một cache miss |

Bài tập yêu cầu giải thích bằng log, revision và dữ liệu đầu ra. Không cần làm Redis ngừng hoạt động hay xóa key để chứng minh cache có giá trị.

## 12. Backup, khôi phục và tiêu chí hiểu đúng

Redis snapshot có thể giúp một số mục tiêu vận hành riêng, nhưng chiến lược phục hồi Argo CD phải bảo vệ dữ liệu quản lý và nguồn triển khai cần thiết. Argo CD cung cấp cơ chế export/import dữ liệu phục hồi; lựa chọn phạm vi, phiên bản và bảo vệ credential phải được xác định theo runbook. [Argo CD Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/)

Tách riêng backup dữ liệu nghiệp vụ/PVC của workload: cache Argo CD không thay thế cơ chế đó.

Bạn nên tự trả lời được:

- Mất một cache entry khác Redis không thể kết nối ở điểm nào?
- Vì sao Pod ứng dụng có thể tiếp tục chạy khi Redis của Argo CD lỗi?
- Cache Git trên đĩa, cache manifest và live cache trong controller khác nhau thế nào?
- TTL của manifest khác chu kỳ reconcile và thao tác refresh thế nào?
- Vì sao hard refresh có thể làm tăng công việc render nhưng không phải lệnh triển khai lại?
- Vì sao dữ liệu cache có thể tái tạo vẫn cần bảo vệ như dữ liệu nhạy cảm?

Redis giúp giảm công việc lặp lại và chia sẻ dữ liệu dẫn xuất trong Argo CD. Khi điều tra, hãy xác định rõ loại dữ liệu, lớp cache, client và dependency nguồn; từ đó chọn cách làm mới, phục hồi hoặc tuning có căn cứ.
