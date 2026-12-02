# Vai trò của API server và các giao diện UI, CLI, API

Trong Argo CD, `argocd-server` là điểm tiếp nhận phần lớn thao tác tương tác của người dùng và hệ thống tích hợp. Web UI giúp quan sát trực quan, CLI hỗ trợ thao tác bằng lệnh, còn API cho phép phần mềm khác làm việc với Argo CD. Các giao diện này cùng đi vào lớp dịch vụ quản lý, xác thực và phân quyền của API server trong mô hình cài đặt đầy đủ.

API server nằm trong hệ thống phân phối theo GitOps, nhưng việc đối soát liên tục và thực hiện rollout còn liên quan application controller, repository server và Kubernetes. Hiểu đúng ranh giới này giúp bạn chọn giao diện phù hợp và tìm đúng nơi khi xảy ra lỗi.

Sau bài học, bạn có thể:

- Phân biệt Argo CD API server với Kubernetes API server.
- Giải thích cách UI, CLI và HTTP API tương tác với cùng một hệ thống.
- Theo dõi luồng yêu cầu xem trạng thái và yêu cầu sync.
- Nhận diện vai trò của TLS, token, SSO và RBAC.
- Chẩn đoán lỗi giao diện, giao thức và quyền mà không nhầm với lỗi đối soát ứng dụng.

## 1. Hai API server khác nhau

Cụm từ “API server” có thể chỉ hai thành phần ở hai lớp:

| Thành phần | Tên thường gặp | Đối tượng được quản lý | Ví dụ người gọi |
|---|---|---|---|
| Argo CD API server | `argocd-server` | Các khả năng quản lý và vận hành Argo CD | Web UI, `argocd` CLI, phần mềm tích hợp |
| Kubernetes API server | `kube-apiserver` | Tài nguyên Kubernetes, gồm cả custom resource của Argo CD | `kubectl`, controller và các client Kubernetes |

Argo CD Application là một custom resource được Kubernetes lưu trữ. Người dùng có thể làm việc với Application qua API Argo CD hoặc qua Kubernetes API nếu có quyền tương ứng, nhưng hai đường truy cập sử dụng cơ chế phân quyền khác nhau.

Ví dụ:

~~~sh
argocd app get orders-dev
~~~

Trong chế độ thông thường, CLI gửi yêu cầu tới Argo CD API server.

~~~sh
kubectl -n argocd get application orders-dev
~~~

Lệnh này gửi yêu cầu tới Kubernetes API theo kubeconfig hiện tại.

Cả hai có thể quan sát cùng một đối tượng Application, nhưng kết quả hiển thị, cách tổng hợp thông tin và quyền cần có không hoàn toàn giống nhau. Việc một lệnh thành công không bảo đảm lệnh còn lại cũng được phép.

### Vị trí trong kiến trúc

~~~mermaid
flowchart LR
    UI["Web UI"] --> Server["Argo CD API server"]
    CLI["argocd CLI thông thường"] --> Server
    Integration["HTTP API client"] --> Server
    Server --> Kube["Kubernetes API"]
    Server --> Repo["Repository server"]
    Controller["Application controller"] --> Kube
    Controller --> Repo
    Repo --> Git["Git và nguồn manifest"]
    Kube --> Work["Workload"]
    Kubectl["kubectl"] --> Kube
~~~

Sơ đồ mô tả quan hệ ở mức khái niệm, không liệt kê mọi kết nối hay thành phần. Một số dữ liệu và kết quả sinh manifest được cache; không phải mỗi thao tác xem ứng dụng đều dẫn tới một lần clone Git mới hoặc đọc lại toàn bộ cluster.

## 2. API server làm những việc gì?

Tài liệu kiến trúc Argo CD mô tả API server là dịch vụ gRPC/REST phục vụ UI, CLI và các hệ thống CI/CD. Các nhiệm vụ chính gồm quản lý ứng dụng và báo trạng thái, tiếp nhận thao tác ứng dụng, quản lý kết nối repository/cluster, xác thực, thực thi RBAC và tiếp nhận/chuyển tiếp sự kiện Git webhook. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

Có thể hiểu các nhiệm vụ này thành các nhóm sau.

### 2.1. Cung cấp dữ liệu quản lý và trạng thái

Người dùng cần xem:

- Application lấy cấu hình từ repository, revision và path nào.
- Đích triển khai là cluster và namespace nào.
- Trạng thái sync, health và điều kiện lỗi hiện tại.
- Tài nguyên thuộc ứng dụng và các khác biệt cần điều tra.
- Kết quả thao tác gần nhất và thông tin liên quan.

API server cung cấp các khả năng truy vấn để UI hoặc CLI trình bày dữ liệu đó. Giao diện có thể tổng hợp nhiều lời gọi, nên một trang ứng dụng không nhất thiết tương ứng với đúng một HTTP request.

### 2.2. Tiếp nhận yêu cầu thay đổi

Người dùng có thể yêu cầu tạo hoặc sửa Application, sync, xóa ứng dụng hay thực hiện action được hỗ trợ trong phạm vi quyền.

Cần phân biệt hai việc:

1. Hệ thống đã tiếp nhận một yêu cầu hợp lệ.
2. Toàn bộ công việc phía sau đã hoàn tất và workload hoạt động đúng.

Một yêu cầu sync có thể được chấp nhận trước khi các Pod mới sẵn sàng. Client cần theo dõi kết quả thao tác và trạng thái tài nguyên theo điều kiện mà mình yêu cầu.

### 2.3. Xác thực và phân quyền

API server xác định danh tính người gọi, đánh giá quyền của danh tính đó và quyết định yêu cầu có được thực hiện hay không.

Một tài khoản đăng nhập thành công có thể chỉ được xem ứng dụng. Quyền xem, sync, quản lý project, quản lý repository, xem log hoặc thực hiện các thao tác khác cần được cấu hình theo vai trò.

### 2.4. Quản lý kết nối tích hợp

Các cấu hình truy cập Git, chart repository và cluster là đầu vào quan trọng của hệ thống phân phối. API server cung cấp giao diện quản lý chúng trong phạm vi được hỗ trợ, còn thông tin nhạy cảm liên quan được quản lý bằng cơ chế Kubernetes Secret và cấu hình của hệ thống.

Một lỗi thêm repository có thể nằm ở credential hoặc kết nối nguồn. Một lỗi sync khác có thể nằm ở quyền Kubernetes. Dù cùng xuất hiện qua UI, chúng thuộc những đoạn đường khác nhau.

## 3. Ranh giới với controller và repository server

API server tập trung vào tương tác quản lý. Để hiểu một thao tác sync, cần thêm hai thành phần:

| Thành phần | Câu hỏi chính |
|---|---|
| Repository server | Từ nguồn và tham số đã chọn, manifest mong muốn là gì? |
| Application controller | Cluster đang khác trạng thái mong muốn ở đâu và cần thực hiện gì? |
| API server | Người gọi muốn xem hoặc yêu cầu gì, và họ có quyền làm việc đó không? |

Repository server có thể sinh manifest từ YAML, Helm hoặc Kustomize theo cấu hình nguồn. Application controller theo dõi trạng thái, so sánh và điều phối đồng bộ. Kubernetes tiếp nhận tài nguyên và các controller của Kubernetes tiếp tục thực hiện công việc của chúng.

Do đó:

- Một nút sync trên UI là điểm khởi đầu của yêu cầu.
- Việc render manifest không chạy trong trình duyệt.
- Việc tạo Pod là công việc của Kubernetes sau khi tài nguyên được áp dụng.
- Đóng trình duyệt không có nghĩa dừng quá trình đối soát.
- CI không cần giữ cửa sổ CLI mở để auto-sync tiếp tục hoạt động.

Nếu API server hoặc ingress gặp lỗi, người dùng có thể mất khả năng truy cập UI/CLI/API trong khi controller vẫn đối soát, nếu controller và các dependency cần thiết còn hoạt động. Đây là khả năng suy ra từ cách tách thành phần, không phải cam kết rằng mọi sự cố `argocd-server` đều không ảnh hưởng phần còn lại.

Tương tự, workload đang chạy không tự dừng chỉ vì giao diện quản trị Argo CD không truy cập được. Cần đánh giá riêng tình trạng cluster và ứng dụng.

## 4. Web UI: quan sát và thao tác trực quan

Web UI phù hợp khi cần:

- Xem danh sách ứng dụng và phát hiện điểm bất thường.
- Đọc nguồn, đích và các thiết lập của Application.
- Quan sát quan hệ giữa tài nguyên.
- Xem diff trước khi quyết định sync.
- Theo dõi thao tác, trạng thái tài nguyên và lỗi liên quan.
- Thực hiện thao tác thủ công được phân quyền.

Điểm mạnh của UI là đặt nhiều thông tin gần nhau. Một người trực có thể đi từ Application Degraded tới Deployment rồi tới Pod cần điều tra.

Tuy nhiên, màu trạng thái chỉ là điểm bắt đầu. Khi đánh giá một phiên bản, cần xem revision thực tế, thời điểm quan sát, thông báo lỗi và kết quả phục vụ.

### Tải được trang chưa đủ chứng minh hệ thống hoạt động

Có thể gặp tình huống trang HTML và tài nguyên tĩnh đã tải nhưng lời gọi API bị lỗi. Giao diện có thể hiển thị khung trang hoặc trang đăng nhập trong khi dữ liệu ứng dụng không lấy được.

Khi đó cần phân biệt:

1. Trình duyệt có tải được nội dung UI không?
2. Lời gọi API có tới đúng backend không?
3. Danh tính có hợp lệ không?
4. Người dùng có quyền đọc phạm vi đang mở không?
5. Backend có lấy được dữ liệu và dependency cần thiết không?

Trong môi trường dùng reverse proxy hoặc đường dẫn con, cấu hình URL của UI và API phải nhất quán. Lỗi redirect, đường dẫn hoặc asset không tự có nghĩa Application bị lỗi.

## 5. CLI: cùng khả năng quản lý qua câu lệnh

`argocd` CLI phù hợp khi người dùng cần thao tác lặp lại, lọc dữ liệu, lấy đầu ra có cấu trúc hoặc đưa bước quan sát vào script.

### 5.1. Kết nối và đăng nhập

Ví dụ dưới đây dùng địa chỉ minh họa và giả định môi trường đã có TLS hợp lệ cùng SSO được cấu hình:

~~~sh
argocd login argocd.example.com --sso
~~~

CLI thực hiện luồng đăng nhập tương ứng rồi dùng context đã lưu cho các lệnh tiếp theo. Nếu môi trường dùng tài khoản local được phép đăng nhập, có thể dùng:

~~~sh
argocd login argocd.example.com
~~~

Thông tin đăng nhập được nhập qua luồng tương tác; không cần chép mật khẩu vào script.

### 5.2. Quan sát một Application

~~~sh
argocd app list
argocd app get orders-dev
argocd app get orders-dev -o json
argocd app diff orders-dev
~~~

Các lệnh cho phép chuyển từ tổng quan tới dữ liệu chi tiết và diff. Với nhiều môi trường, cần kiểm tra context CLI trước thao tác có ảnh hưởng để biết đang kết nối instance nào.

Lấy JSON phù hợp cho script hơn việc cắt các cột của bảng terminal. Cấu trúc bảng phục vụ con người có thể thay đổi theo tùy chọn hiển thị.

### 5.3. Refresh và sync khác nhau

~~~sh
argocd app get orders-dev --refresh
~~~

Lệnh này yêu cầu làm mới dữ liệu ứng dụng khi truy vấn. `--hard-refresh` còn liên quan việc làm mới cache manifest đích. Cả hai cần được dùng với hiểu biết về chi phí xử lý, thay vì liên tục gọi hard refresh để che một lỗi nguồn hoặc quyền. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

Refresh yêu cầu đánh giá lại thông tin; sync là yêu cầu đưa tài nguyên tới trạng thái đã chọn. Tuy vậy, khi auto-sync đang bật, đánh giá lại có thể phát hiện thay đổi rồi dẫn tới đồng bộ theo chính sách. Vì thế, không nên mô tả refresh như một cơ chế bảo đảm sẽ không có thay đổi phía sau.

### 5.4. Chờ một điều kiện cụ thể

~~~sh
argocd app wait orders-dev --sync --health --timeout 180
~~~

Lệnh minh họa việc chờ ứng dụng đạt trạng thái sync và health với thời hạn hữu hạn. Cần đối chiếu thêm revision dự kiến nếu nguồn theo dõi một branch đang tiếp tục nhận commit. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

Trạng thái Healthy theo đánh giá tài nguyên vẫn chưa thay thế kiểm tra nghiệp vụ hoặc tiêu chí chất lượng dịch vụ.

### 5.5. CLI thông thường và chế độ core

Trong chế độ thông thường, CLI làm việc với Argo CD API server. Cờ `--core` chuyển sang sử dụng Kubernetes trực tiếp thay cho đường API server Argo CD; quyền và context Kubernetes vì vậy trở thành yếu tố quyết định.

Đây là một chế độ có chủ đích, không phải mẹo để khắc phục mọi lỗi đăng nhập. Cần hiểu việc chuyển đường truy cập cũng thay đổi mô hình xác thực, phân quyền và khả năng hỗ trợ thao tác. Tài liệu CLI mô tả riêng `--core`, cùng các tùy chọn kết nối khác. [argocd Command Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd/)

## 6. HTTP API: cho hệ thống tích hợp

API phù hợp khi một chương trình cần lấy trạng thái, hiển thị dữ liệu trong một công cụ nội bộ hoặc thực hiện một thao tác đã được ủy quyền.

Trong cài đặt đầy đủ, có thể xem tài liệu API qua đường dẫn `/swagger-ui` của instance khi endpoint đó được bật và truy cập được. Cần đọc schema của đúng phiên bản đang vận hành thay vì suy đoán request từ giao diện UI.

### 6.1. Ví dụ đọc trạng thái bằng PowerShell

Giả định:

- `https://argocd.example.com` là base URL thật của môi trường.
- Application tên `orders-dev` thuộc project `orders`.
- Biến môi trường `ARGOCD_AUTH_TOKEN` đã được cung cấp bằng cơ chế quản lý secret phù hợp.
- Token có quyền đọc Application này.
- Chứng chỉ TLS được máy chạy tin cậy.

~~~powershell
$argoBaseUrl = 'https://argocd.example.com'

$argoHeaders = @{
    Authorization = "Bearer $env:ARGOCD_AUTH_TOKEN"
}

$application = Invoke-RestMethod -Method Get -Uri "$argoBaseUrl/api/v1/applications/orders-dev?project=orders" -Headers $argoHeaders

[pscustomobject]@{
    Name = $application.metadata.name
    Project = $application.spec.project
    TargetRevision = $application.spec.source.targetRevision
    ComparedRevision = $application.status.sync.revision
    Sync = $application.status.sync.status
    Health = $application.status.health.status
}
~~~

Đoạn mã dành cho Application một nguồn trong mô hình thông thường. Với nhiều nguồn hoặc Applications in any namespace, cần dùng trường dữ liệu và tham số API phù hợp.

Đăng nhập CLI không tự động tạo ra biến môi trường `ARGOCD_AUTH_TOKEN` cho script này. Cách cấp token, lưu giữ và thu hồi phải được tổ chức quyết định riêng.

Tài liệu API mô tả việc gửi bearer token qua header `Authorization` và tham số project của Applications API. Endpoint tạo session bằng username/password dành cho tài khoản local có khả năng đăng nhập; tài khoản SSO cần luồng xác thực phù hợp với identity provider, không gửi mật khẩu SSO tới endpoint session local. [API Docs](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/)

### 6.2. Dữ liệu có ý nghĩa gì?

Một phần kết quả có thể được hình dung như sau:

~~~json
{
  "metadata": {
    "name": "orders-dev",
    "namespace": "argocd"
  },
  "spec": {
    "project": "orders",
    "source": {
      "targetRevision": "main"
    }
  },
  "status": {
    "sync": {
      "status": "Synced",
      "revision": "<resolved-git-commit-sha>"
    },
    "health": {
      "status": "Healthy"
    }
  }
}
~~~

Đây là dữ liệu rút gọn để giải thích, không phải toàn bộ response.

- `spec.source.targetRevision` là chỉ dẫn theo dõi, chẳng hạn branch `main`.
- `status.sync.revision` cho biết revision đã được resolve trong trạng thái so sánh.
- `status.sync.status` mô tả kết quả so sánh trạng thái.
- `status.health.status` phản ánh đánh giá health của ứng dụng.

Không được chỉ thấy `targetRevision: main` rồi kết luận môi trường đã chạy commit mới nhất. Branch có thể đổi trong khi hệ thống vẫn đang render, đối soát hoặc cập nhật trạng thái.

### 6.3. Thiết kế client tích hợp

Client cần có cách xử lý rõ ràng cho:

| Tình huống | Hành vi phù hợp |
|---|---|
| Token hết hạn hoặc không hợp lệ | Làm mới hoặc cấp lại theo cơ chế danh tính; không lặp request vô hạn |
| Không đủ quyền | Báo đúng phạm vi và thao tác bị từ chối |
| Timeout mạng | Giới hạn retry và ghi nhận request bị gián đoạn |
| Yêu cầu thay đổi đã gửi nhưng mất response | Kiểm tra trạng thái trước khi gửi lại |
| Thao tác còn chạy | Theo dõi operation và điều kiện hoàn tất |
| Revision nguồn tiếp tục đổi | So sánh với revision mà công việc đang muốn xác nhận |

Một HTTP response thành công chỉ có ý nghĩa theo hợp đồng endpoint. Không nên coi mọi mã thành công là bằng chứng workload đã chạy tốt.

## 7. Luồng xem trạng thái và luồng sync

### 7.1. Xem trạng thái

~~~mermaid
sequenceDiagram
    participant User as UI, CLI hoặc API client
    participant Server as Argo CD API server
    participant State as Dữ liệu Application và cache
    User->>Server: Yêu cầu xem orders-dev
    Server->>Server: Xác thực và kiểm tra quyền
    Server->>State: Lấy dữ liệu cần thiết
    State-->>Server: Spec, status và thông tin liên quan
    Server-->>User: Kết quả hoặc lỗi có ngữ cảnh
~~~

Đây là luồng đơn giản hóa. Một truy vấn diff, log hoặc yêu cầu refresh có thể cần thêm tương tác với các thành phần khác.

Điểm cần nhớ là dữ liệu có thời điểm quan sát. Khi điều tra một lần phát hành, hãy ghi lại revision và thời điểm thay vì chỉ chụp một ô màu trên UI.

### 7.2. Yêu cầu sync

~~~mermaid
sequenceDiagram
    participant User as Người dùng
    participant Server as API server
    participant Controller as Application controller
    participant Repo as Repository server
    participant Kube as Kubernetes API
    User->>Server: Yêu cầu sync Application
    Server->>Server: Xác thực, RBAC và kiểm tra yêu cầu
    Server->>Kube: Ghi nhận yêu cầu thao tác
    Controller->>Kube: Quan sát yêu cầu và trạng thái
    Controller->>Repo: Lấy manifest theo nguồn đã chọn
    Repo-->>Controller: Manifest hoặc lỗi sinh cấu hình
    Controller->>Kube: Thực hiện các bước đồng bộ
    Kube-->>Controller: Kết quả và trạng thái tài nguyên
    Controller->>Kube: Cập nhật trạng thái thao tác
    User->>Server: Theo dõi kết quả
    Server-->>User: Operation, sync và health
~~~

Sơ đồ thể hiện vai trò chính, không mô tả mọi chi tiết thực thi hoặc cache.

Một lần sync có thể thất bại ở các giai đoạn khác nhau: quyền gửi yêu cầu, sinh manifest, apply bị admission từ chối, hook không hoàn thành hoặc workload không đạt điều kiện. Chọn log và thông báo lỗi tương ứng với giai đoạn đó giúp giảm thời gian điều tra.

## 8. TLS, ingress và gRPC

### 8.1. Vì sao UI hoạt động nhưng CLI lỗi?

Web UI và CLI có thể đi qua cùng hostname nhưng dùng cách giao tiếp khác nhau. CLI sử dụng gRPC trong chế độ kết nối thông thường, trong khi proxy hoặc ingress có thể chỉ được cấu hình đúng cho lưu lượng web.

Cờ `--grpc-web` hỗ trợ giao tiếp gRPC-web trong những môi trường proxy không hỗ trợ HTTP/2 phù hợp. Với đường dẫn con, có thể cần cấu hình `--grpc-web-root-path` tương ứng. Việc chọn tùy chọn phải theo thiết kế ingress và server thật. [Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/)

Ví dụ khi môi trường được cấu hình gRPC-web:

~~~sh
argocd login argocd.example.com --sso --grpc-web
~~~

Đây không phải lệnh bắt buộc cho mọi cài đặt. Nếu lỗi gốc là DNS, chứng chỉ, token hoặc RBAC, đổi giao thức sẽ không giải quyết được nguyên nhân đó.

### 8.2. TLS có thể kết thúc ở đâu?

Có thể có các mô hình:

- TLS kết thúc tại API server.
- TLS kết thúc tại ingress hoặc gateway rồi kết nối backend theo thiết kế.
- TLS kết thúc tại ingress và được mã hóa lại tới backend.

Cấu hình client, proxy và server phải thống nhất. Nếu một lớp nói HTTPS tới backend đang chờ HTTP, hoặc ngược lại, kết quả có thể là lỗi handshake, lỗi gateway hay redirect không phù hợp.

Không nên suy ra mô hình TLS chỉ từ số cổng service. Cần xem protocol thực tế và cấu hình của các lớp trên đường đi.

### 8.3. Hai cờ có ý nghĩa khác nhau

Ở CLI:

- `--insecure` bỏ qua kiểm tra chứng chỉ và tên máy chủ.
- `--plaintext` tắt TLS cho kết nối client.

Chúng giải quyết hai tình huống khác nhau và làm thay đổi bảo vệ của đường kết nối. Với hệ thống vận hành, nên cung cấp chứng chỉ và cấu hình tin cậy phù hợp.

Ngoài ra, `--insecure` của tiến trình `argocd-server` là cấu hình phía server về phục vụ không dùng TLS. Tên cờ giống nhau không có nghĩa tác dụng ở hai chương trình giống nhau.

## 9. Quyền ở API server và quyền ở Kubernetes

Một yêu cầu có thể vượt qua một lớp quyền rồi thất bại ở lớp khác.

Ví dụ:

1. Người dùng có quyền `applications, sync` trong Argo CD.
2. API server chấp nhận yêu cầu.
3. Controller cố áp dụng tài nguyên.
4. Kubernetes từ chối vì credential của controller không được phép tạo tài nguyên đó.

Cần phân biệt:

| Lớp | Bảo vệ điều gì? | Dấu hiệu lỗi thường cần xem |
|---|---|---|
| Xác thực Argo CD | Danh tính người gọi API | Token, session, issuer hoặc luồng SSO |
| RBAC Argo CD | Người gọi được thao tác khả năng nào của Argo CD | Project, Application, resource/action/object |
| AppProject và chính sách ứng dụng | Nguồn và đích nào được phép | Repository, destination, loại tài nguyên |
| Kubernetes RBAC và admission | Thao tác API cluster có được chấp nhận không | Forbidden, policy từ chối, namespace hoặc CRD |
| Quyền trên Git | Ai sửa được nguồn cấu hình được tin cậy | Quyền branch, review, merge và quyền bot |

Có quyền trực tiếp ghi Application bằng Kubernetes API không đồng nghĩa người dùng đã đi qua Argo CD RBAC. Vì vậy, khi đánh giá ranh giới truy cập cần xem cả hai đường.

Quyền mặc định, ánh xạ nhóm và policy kết hợp đều ảnh hưởng quyền hiệu lực. Nên kiểm tra bằng danh tính đại diện thay vì chỉ nhìn một dòng allow trong cấu hình. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)

## 10. API server có phải nơi lưu trạng thái lâu dài?

Application và nhiều cấu hình Argo CD được biểu diễn bằng tài nguyên Kubernetes. Git lưu đầu vào khai báo khi tổ chức quản lý cấu hình theo GitOps. Cache và các bản sao trong bộ nhớ giúp hệ thống làm việc hiệu quả nhưng không thay thế toàn bộ nguồn dữ liệu lâu dài.

Do đó, khi đánh giá việc mất một Pod `argocd-server`, cần phân biệt:

- Tiến trình tiếp nhận request có bị gián đoạn không.
- Các tài nguyên và cấu hình Kubernetes còn tồn tại không.
- Cache hoặc dependency khác có hoạt động không.
- Các controller có tiếp tục làm việc không.
- Session và cơ chế ký/xác thực token còn hợp lệ theo cấu hình không.

Không nên coi file nằm trong container API server là nơi cần sửa cấu hình nghiệp vụ lâu dài. Cấu hình phải được thay đổi qua nguồn và cơ chế quản lý phù hợp.

Argo CD Core minh họa việc GitOps engine có thể được triển khai với tập thành phần nhỏ hơn và dựa vào Kubernetes API/RBAC thay cho đầy đủ API, RBAC và OIDC của Argo CD. Đây là một mô hình cài đặt khác, cần đánh giá riêng về cách dùng UI/CLI và quản trị. [Argo CD Core](https://argo-cd.readthedocs.io/en/stable/operator-manual/core/)

## 11. Chẩn đoán lỗi theo đoạn đường

| Hiện tượng | Đoạn đường cần kiểm tra trước | Thông tin hữu ích |
|---|---|---|
| Hostname không truy cập được | Client → DNS/mạng/ingress | DNS, kết nối TCP, VPN, route |
| Lỗi chứng chỉ | TLS giữa các lớp | Tên chứng chỉ, CA, chain và thời hạn |
| UI tải nhưng dữ liệu không hiện | UI → API và session | Network request, redirect, mã lỗi API |
| UI hoạt động, CLI báo lỗi giao thức | CLI → proxy → API server | HTTP/2, gRPC-web, root path |
| Đăng nhập được nhưng không xem được Application | API server và quyền | Danh tính, nhóm, project, namespace Application |
| Sync bị từ chối ngay | Quyền hoặc điều kiện gửi thao tác | Action cần thiết, policy và thông báo lỗi |
| Sync được nhận nhưng apply thất bại | Controller → Kubernetes | Operation message, RBAC/admission/CRD |
| Nhiều ứng dụng không render được | Controller → repository server → nguồn | Log sinh manifest, kết nối nguồn và dependency |
| CLI xem được nhưng kubectl bị Forbidden | Kubernetes API và kubeconfig | Context, namespace và quyền Kubernetes |
| API server lỗi nhưng Pod ứng dụng vẫn chạy | Hai đường quản lý và phục vụ | Tình trạng controller, cluster và workload |

Mã lỗi HTTP cần được đọc cùng endpoint và phản hồi. Một hệ thống có thể hạn chế tiết lộ sự tồn tại của Application cho người không có quyền; không nên kết luận từ mã lỗi rằng dữ liệu chắc chắn đã bị xóa.

### Thứ tự điều tra thực tế

1. Xác định đang dùng instance, hostname, context và Application nào.
2. Xác định request có tới đúng API server không.
3. Xem xác thực và quyền trước khi điều tra rollout.
4. Nếu request đã thành công, đọc operation và lỗi phía controller.
5. Kiểm tra nguồn/render hoặc Kubernetes tùy giai đoạn thất bại.
6. Sau khi xử lý, xác nhận lại revision và kết quả workload.

Khi thu thập log, giữ lại thời điểm, Application, thao tác và thông báo lỗi; che token, header xác thực và thông tin nhạy cảm.

## 12. Thực hành đọc cùng một ứng dụng qua ba giao diện

Thực hành với Application dev có sẵn, bằng danh tính được giao quyền quan sát. Các ví dụ trong bài không yêu cầu triển khai vào production.

### Phần A: Web UI

Mở Application và ghi lại:

- Tên, project và namespace của Application.
- Repository, target revision và đường dẫn nguồn.
- Cluster và namespace đích.
- Revision đang được so sánh, sync status và health.
- Operation gần nhất nếu có.

### Phần B: CLI

Đăng nhập đúng instance rồi chạy:

~~~sh
argocd app get orders-dev -o json
argocd app diff orders-dev
~~~

Đối chiếu dữ liệu với UI. Nếu kết quả khác, kiểm tra thời điểm quan sát, context, quyền và việc UI/CLI có đang xem cùng Application hay không.

### Phần C: HTTP API

Dùng đoạn PowerShell ở trên với token có quyền đọc phù hợp. Chỉ hiển thị những trường trạng thái cần đối chiếu; không in token vào terminal hoặc đưa token vào báo cáo.

Nếu được cấp quyền Kubernetes tương ứng, xem thêm:

~~~sh
kubectl -n argocd get application orders-dev -o yaml
~~~

Ghi rõ đường nào dùng Argo CD API server, đường nào dùng Kubernetes API server và loại quyền áp dụng cho mỗi đường.

### Phần D: Theo dõi một thay đổi dev đã được phép

Sau một thay đổi cấu hình dev theo quy trình của nhóm:

1. Ghi commit cấu hình mong đợi.
2. Quan sát revision và trạng thái từ UI.
3. Dùng CLI lấy JSON và theo dõi điều kiện cần đạt.
4. Dùng API lấy cùng các trường dữ liệu.
5. Xác nhận workload và chức năng dịch vụ bằng kiểm tra phù hợp.
6. Ghi nhận giai đoạn nào cho thấy yêu cầu được tiếp nhận, giai đoạn nào cho thấy tài nguyên đã đồng bộ và giai đoạn nào chứng minh dịch vụ đạt yêu cầu.

Kết quả thực hành cần giải thích được toàn bộ đường đi từ giao diện tới API server rồi tới quá trình đối soát, đồng thời phân biệt lỗi truy cập công cụ với lỗi triển khai ứng dụng.
