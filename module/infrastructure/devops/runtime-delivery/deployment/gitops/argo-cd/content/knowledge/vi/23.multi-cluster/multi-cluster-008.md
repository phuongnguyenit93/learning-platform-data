# Luân chuyển thông tin xác thực và xử lý cluster mất kết nối

Khi Argo CD quản lý nhiều cluster, kết nối tới một target có thể hỏng vì token hết hạn, cloud trust thay đổi, chứng thư được xoay, API endpoint đổi hoặc đường mạng bị gián đoạn. Workload trên target có thể vẫn phục vụ trong khi Argo CD không còn quan sát và điều khiển được nó. Cần tách sự cố quản lý khỏi sự cố runtime để hành động đúng.

Luân chuyển credential cũng không kết thúc ở bước ghi giá trị mới vào Secret. Phải chứng minh credential mới hoạt động với đúng quyền, tất cả consumer cần thiết đã dùng nó và credential cũ được vô hiệu hóa theo mục tiêu đặt ra. Nếu quy trình thất bại giữa chừng, trạng thái ở cluster quản lý và target có thể đã khác nhau.

Bài này trình bày runbook rotation, phân loại mất kết nối, phục hồi có kiểm soát và lab sử dụng hai token ngắn hạn. Ví dụ là hướng dẫn thực hành; cần đối chiếu phiên bản Argo CD, Kubernetes và cơ chế cloud đang dùng.

## 1. Ba trạng thái không được đánh đồng

| Trạng thái | Điều cần biết | Ví dụ |
|---|---|---|
| Kết nối quản lý | Argo CD có gọi được target API bằng credential hiện tại không? | Controller bị Unauthorized |
| Trạng thái triển khai được quan sát | Argo CD đang có dữ liệu mới hay dữ liệu/cache từ trước? | UI vẫn hiện Healthy từ lần quan sát trước |
| Trạng thái dịch vụ thực tế | Ứng dụng có phục vụ và dữ liệu có đúng không? | Pod vẫn chạy, HTTP vẫn thành công |

Một thông báo mất kết nối không đủ để kết luận phải failover traffic. Ngược lại, HTTP của ứng dụng vẫn thành công không đủ để kết luận rotation credential đã thành công.

Mô hình sự cố:

~~~mermaid
flowchart LR
    A["Credential / trust / network thay đổi"] --> B["Argo CD không gọi được target API"]
    B --> C["Quan sát và đối soát bị ảnh hưởng"]
    C --> D["Drift hoặc thay đổi Git chưa được áp dụng"]
    W["Workload đang chạy trên target"] --> R["Có thể vẫn phục vụ"]
    B -. "không đồng nghĩa lập tức dừng" .-> W
~~~

Trong GitOps, trạng thái mong muốn vẫn có thể thay đổi trong Git khi target offline. Khi kết nối trở lại, phải đánh giá desired state, operation đang dở và drift trước khi cho automation tiếp tục rộng rãi.

## 2. Lập inventory credential theo từng cluster

Trước rotation, cần một bản ghi không chứa bí mật:

~~~text
Cluster ID / registration:
API endpoint:
Namespace Argo CD:
Secret hoặc nguồn secret quản lý:
Authentication mode:
Target principal:
Phạm vi namespace / resource:
Issuer hoặc identity provider:
Thời hạn / đường refresh:
Consumer / replica cần dùng:
Chủ sở hữu:
Đường bootstrap khẩn cấp:
Phương án thu hồi:
Lần kiểm chứng gần nhất:
~~~

Đừng chỉ ghi “token Kubernetes”. Cần phân biệt:

| Loại | Cách cấp/gia hạn | Cách kết thúc cần kiểm chứng |
|---|---|---|
| ServiceAccount token Secret dài hạn | Cấp theo cơ chế token Secret; có thể không có hạn tự động | Thu hồi Secret/SA hoặc quyền theo cơ chế target |
| TokenRequest ngắn hạn | Được cấp có hạn và audience; cần đường lấy lại | Hết hạn hoặc vô hiệu hóa đối tượng ràng buộc/SA khi phù hợp |
| Cloud token qua exec/federation | Runtime lấy token theo trust và identity của Pod | Trust, quyền, session và token có vòng đời riêng |
| Client certificate | PKI cấp cert/key | Hạn, thay cert và cơ chế thu hồi/trust của API server |
| Server CA trust | Cấu hình client tin API endpoint nào | Loại CA cũ sau chuyển đổi phù hợp |

Credential của Git repository, token đăng nhập Argo CD và credential gọi target Kubernetes API không dùng thay cho nhau.

## 3. Nguyên tắc rotation không tự khóa đường phục hồi

Một quy trình khái quát:

~~~text
Kiểm kê và chuẩn bị
    → cấp B
    → kiểm chứng B độc lập
    → chuyển consumer sang B
    → kiểm chứng request mới và quyền
    → vô hiệu hóa A
    → kiểm chứng A không còn dùng được
    → hoàn tất kiểm tra workload và hồ sơ
~~~

Trong đó `A` là credential cũ, `B` là credential mới.

### 3.1. Có thời gian chồng lấn khi cơ chế cho phép

Trong thời gian chuyển, A và B có thể cùng hợp lệ. Khoảng chồng lấn giúp đổi cấu hình mà không phải ngắt ngay mọi consumer. Nhưng nó phải có thời hạn và bước thu hồi rõ, không trở thành hai credential tồn tại vô hạn.

Nếu loại credential không hỗ trợ chồng lấn theo cách mong muốn, phải thiết kế maintenance window và khả năng phục hồi riêng. Không mặc định mọi IAM policy, client certificate hay token đều vô hiệu hóa theo cùng một cơ chế.

### 3.2. Giữ đường bootstrap độc lập

Đường cấp B hoặc khôi phục kết nối không nên chỉ phụ thuộc vào A sắp hết hạn. Ví dụ một automation muốn gia hạn token nhưng chỉ có token đó để gọi API, không có quyền/đường cấp mới độc lập, có thể ngừng hoàn toàn khi trễ lịch.

Bootstrap identity nên được bảo vệ và audit, nhưng vẫn dùng được khi registration của Argo CD bị hỏng. Nó không cần được cấp cho mọi runtime component.

### 3.3. Đổi credential không được làm đổi phạm vi ngoài ý muốn

Khi cập nhật cluster registration, giữ nguyên và đối chiếu:

- Server endpoint và CA/server name.
- Tên, project và phạm vi namespace.
- `clusterResources` và proxy nếu có.
- Label làm đầu vào Cluster generator.
- Principal và bộ quyền mục tiêu.
- Chủ sở hữu cấu hình Secret.

Không xóa rồi tạo registration mới chỉ để đổi token nếu không có lý do đã đánh giá. Việc đó có thể tác động tới selector ApplicationSet, inventory và các workflow phụ thuộc.

## 4. Chọn cách rotation theo cơ chế xác thực

### 4.1. Token ngắn hạn được copy vào bearerToken

TokenRequest có thời hạn, nhưng khi giá trị token được copy vào `config.bearerToken`, Argo CD sử dụng giá trị đã lưu. Bản sao đó không tự thay đổi theo token projected đang được kubelet xoay cho một Pod khác.

Muốn vận hành lâu dài cần một đường refresh thật, chẳng hạn:

- Exec credential plugin lấy token mới theo identity phù hợp.
- Federation được runtime hỗ trợ.
- Một secret controller hoặc pipeline rotation có vòng đời và kiểm chứng rõ.

Thời hạn yêu cầu qua `--duration` có thể được server điều chỉnh. Audience phải phù hợp API nhận token. Theo dõi hạn thực tế và lỗi refresh, không chỉ lịch cron của pipeline. [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

### 4.2. Token dài hạn và argocd cluster rotate-auth

CLI có lệnh:

~~~bash
argocd cluster rotate-auth https://api.target.example.com:6443
~~~

Chỉ dùng sau khi xác nhận đúng registration và loại credential được hỗ trợ. Đây không phải lệnh rotation chung cho mọi cloud token, mọi JWT, mọi client certificate hoặc CA.

Trong Argo CD `v3.6.0` được đối chiếu, đường xử lý server:

1. Kiểm tra quyền truy cập/cập nhật cluster registration.
2. Lấy bearer token hiện tại và đọc các claim service account mà helper sử dụng.
3. Dùng kết nối hiện tại để tạo Secret token service account mới trên target.
4. Thử credential mới.
5. Cập nhật registration trong Argo CD.
6. Thực hiện thay reference liên quan và xóa Secret token cũ.

Luồng này gắn với dạng token service account có Secret/claim mà implementation nhận biết. TokenRequest có claim khác hoặc exec/cloud authentication không nên được coi là tương đương chỉ vì đều dùng chuỗi token. [Tham chiếu rotate-auth](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rotate-auth/), [server xử lý v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/cluster/cluster.go), [helper clusterauth](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go).

Những hệ quả vận hành:

- Credential cũ phải còn dùng được để thực hiện các request cần thiết.
- Target principal phải có các quyền Secret/ServiceAccount mà luồng rotation cần.
- SA chỉ được cấp quyền ứng dụng trong một namespace có thể cố ý không có các quyền bootstrap này.
- Không mở wildcard runtime chỉ để lệnh rotation chạy được; có thể dùng quy trình bootstrap riêng.
- Lệnh trả lỗi ở bước cuối không chứng minh registration vẫn chứa A.
- B đã được ghi nhưng A chưa bị thu hồi là một trạng thái cần xử lý tiếp, không phải “chưa có gì thay đổi”.

Sau lỗi, đọc trạng thái hiện tại ở hai phía trước khi retry. Không ghi lại A một cách mù quáng khi Secret token A đã bị xóa hoặc A đã bị thu hồi. Không xóa mọi token Secret có cùng tiền tố.

### 4.3. Cloud identity và exec provider

Với cloud authentication, rotation thường nằm ở đường cấp credential động và trust:

~~~text
Kubernetes ServiceAccount của Pod Argo CD
    → identity của workload / federation
    → cloud role hoặc service account
    → token dùng với API target
~~~

Cần kiểm tra:

- Trust đúng namespace/SA/subject và audience.
- Quyền assume role hoặc lấy access token.
- Access mapping/policy/RBAC trên target.
- Binary exec có trong image và chạy không tương tác.
- Token file, environment và quyền đọc có ở mọi Pod cần thiết.
- Hạn của token/session và cách client gọi lại plugin.
- Kết nối tới STS/metadata/identity endpoint.

Thay một trust policy có thể chặn cấp session mới nhưng session/token cũ có vòng đời riêng. Phải kiểm tra cơ chế nền tảng thay vì hứa mọi bản credential cũ mất hiệu lực ngay lập tức.

Một Pod có credential cache hoạt động trong khi Pod mới không khởi tạo được là dấu hiệu đường refresh chưa được chứng minh. Diễn tập restart/scale ở phạm vi được kiểm soát và kiểm tra từng consumer liên quan. [Cluster authentication trong Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

### 4.4. Client certificate và server CA

Tách hai thay đổi:

| Thay đổi | Thành phần tin cậy nào thay |
|---|---|
| Client cert/key mới | API server xác thực client bằng credential mới |
| Server cert/CA mới | Argo CD xác minh target API endpoint bằng trust mới |

Nếu nền tảng hỗ trợ chuyển đổi CA có thời gian chồng lấn, có thể phân phối trust bundle thích hợp trước, thay server certificate theo kế hoạch, kiểm chứng rồi bỏ CA cũ. Cách làm cụ thể phụ thuộc PKI và dịch vụ quản lý cluster.

Không dùng `insecure: true` như bước chuẩn của rotation. Nó loại bỏ xác minh server thay vì sửa trust. Không thay đồng thời endpoint, CA, principal và scope nếu không cần; nhiều biến thay cùng lúc làm khó điều tra.

Đối với client cert, ghi hạn và cơ chế thu hồi đã được nền tảng xác nhận. Gỡ RoleBinding có thể bỏ quyền thao tác nhưng không đồng nghĩa chứng thư không còn xác thực được. [Kubernetes certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/).

## 5. Chuẩn bị trước một đợt rotation

Một kế hoạch tối thiểu:

| Việc | Bằng chứng |
|---|---|
| Định danh target | Endpoint, registration và namespace đúng |
| Chọn canary | Một target ít ảnh hưởng và một Application phù hợp |
| Xác định cấu hình điều khiển | Secret live do ai quản lý; cập nhật ở nguồn nào |
| Chuẩn bị rollback/phục hồi | A còn hợp lệ tới khi nào; nếu A đã mất thì dùng bootstrap nào |
| Giữ revision ổn định | Desired Git revision và operations hiện tại đã được ghi nhận |
| Kiểm tra credential B | Xác thực và quyền dương/âm đúng |
| Quan sát | Log, metric, audit và thời gian kiểm chứng |
| Thu hồi | Loại credential cũ nào, ở đâu, sau gate nào |
| Kết thúc | Tiêu chí kết nối, đối soát, workload và cleanup |

Nếu Secret được External Secrets, GitOps hoặc một controller khác quản lý, cập nhật upstream phù hợp. Patch live có thể bị ghi đè ở chu kỳ tiếp theo. Một lần test thành công rồi 10 phút sau quay về token cũ thường liên quan quyền sở hữu cấu hình hoặc cơ chế refresh.

Tránh ghi token vào Git, command line có thể bị lưu lịch sử, log trace, diff công khai hoặc ticket. Base64 trong Kubernetes Secret không phải mã hóa bảo mật.

## 6. Runbook khi một cluster mất kết nối

### Bước 1 — Xác nhận phạm vi và tác động

Ghi:

~~~text
Thời điểm phát hiện:
Cluster / endpoint:
Argo CD component đang báo lỗi:
Lần quan sát thành công gần nhất:
Credential hoặc network vừa thay:
Application/operation đang bị ảnh hưởng:
Runtime và traffic thực tế:
Desired Git revision hiện tại:
~~~

Các lệnh Bash minh họa:

~~~bash
argocd cluster list
argocd cluster get https://api.target.example.com:6443

kubectl --context=argocd-management -n argocd \
  get application affected-app -o json |
  jq '{
    source: .spec.source,
    sources: .spec.sources,
    destination: .spec.destination,
    sync: .status.sync,
    health: .status.health,
    conditions: .status.conditions,
    operation: .operation,
    operationState: .status.operationState
  }'
~~~

Dùng server URL chính xác để giảm nhầm registration có tên giống nhau. Output Argo CD API được thiết kế để che credential theo implementation; vẫn kiểm tra trước khi đưa vào ticket và không dump trực tiếp `Secret.data.config`.

Không coi lệnh `cluster get` là một phép thử ghi resource mới hoặc một yêu cầu refresh cache bắt buộc. Kiểm tra timestamp và bằng chứng từ request/reconcile mới. Tham chiếu flags đúng release; không tự thêm `--refresh` vào mọi subcommand. [argocd cluster get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_get/).

### Bước 2 — Phân loại lỗi trước khi sửa

| Lỗi | Nhánh kiểm tra |
|---|---|
| DNS không resolve | DNS từ runtime Argo CD, endpoint đã đổi, search/proxy |
| TCP timeout/refused | Route, firewall, private endpoint, API server, proxy |
| TLS unknown authority | CA chain, server CA rotation, đúng endpoint |
| TLS hostname mismatch | SAN/server name, endpoint sai |
| TLS/client cert hết hạn | Loại chứng thư, hạn và clock |
| Unauthorized | Token hết hạn, issuer/audience, SA/anchor bị xóa, plugin hoặc mapping |
| Forbidden | Principal đã được nhận nhưng thiếu quyền; kiểm tra cả message và authorizer |
| API 429 hoặc timeout do tải | Rate limit, burst, concurrent reconcile, API health |
| Chỉ UI logs lỗi | Component/identity hoặc quyền pods/log |
| Chỉ Pod mới lỗi | Cache credential che lỗi refresh, mount hoặc image khác |
| Chỉ một số kind lỗi | Target RBAC, discovery/cache hoặc API version |

Một lỗi HTTP có thể được trả bởi proxy/gateway, không nhất thiết là Kubernetes API đích. Xem hostname, request path, certificate và log phù hợp để xác nhận.

Không cấp cluster-admin cho một lỗi TLS. Không đổi CA để sửa một RoleBinding. Không thu hồi thêm credential khi lỗi thật sự là route bị ngắt.

### Bước 3 — Thu log đúng consumer

~~~bash
kubectl --context=argocd-management -n argocd \
  logs statefulset/argocd-application-controller \
  --since=20m --all-containers=true

kubectl --context=argocd-management -n argocd \
  logs deployment/argocd-server \
  --since=20m --all-containers=true
~~~

Tên và loại workload trên là ví dụ phổ biến, phải thay theo cách cài đặt. Với nhiều replica/shard, lấy log của Pod phụ trách target và các consumer liên quan qua hệ thống tập trung. Không xem một replica rồi kết luận toàn hệ thống đã nhận credential mới.

Từ đúng môi trường runtime, kiểm tra DNS/TCP/TLS bằng công cụ chẩn đoán đã được tổ chức cho phép. Một máy cá nhân có VPN truy cập được không chứng minh Pod Argo CD có route tương tự.

Không in Authorization header hoặc bật trace có thể lộ credential. Nếu dùng debug Pod/ephemeral container, cần quyền và phạm vi phù hợp; đừng mặc định mọi image Argo CD có sẵn curl, openssl hoặc shell.

### Bước 4 — Giữ automation ở trạng thái đã biết

Trong thời gian điều tra:

- Tránh tiếp tục promotion sang các cluster khác khi nguyên nhân có thể ảnh hưởng chung.
- Ghi desired revision và cân nhắc giữ/pin theo kế hoạch.
- Kiểm tra retry, operation đang chạy, hooks và các thay đổi đang chờ.
- Nếu cần tạm dừng, dùng cơ chế đã diễn tập đúng phạm vi.

Ở các release hỗ trợ, có cơ chế skip reconcile ở cluster Secret:

~~~bash
kubectl --context=argocd-management -n argocd \
  annotate secret target-registration \
  argocd.argoproj.io/skip-reconcile=true --overwrite
~~~

Chỉ dùng sau khi xác nhận phiên bản và semantics thực tế. Tài liệu mô tả cluster vẫn được đăng ký nhưng các Application target cluster đó bị bỏ qua đối soát. Đây không phải cách dừng workload hoặc hoàn tác các request đã gửi, và không thay thế việc kiểm tra operations đang dở. Khi kết thúc phải gỡ annotation theo kế hoạch. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

Nếu dùng thay đổi sync policy để giữ rollout, sửa ở nguồn điều khiển đúng của Application/ApplicationSet. Patch child Application có thể bị parent ghi lại. Tắt autosync không tự rollback thay đổi đã áp hoặc hủy mọi operation hiện tại.

Lệnh `argocd app terminate-op <APP>` phục vụ yêu cầu kết thúc operation, nhưng không được hiểu là giao dịch hoàn tác; Job hoặc tác động bên ngoài đã khởi động có vòng đời riêng. [terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

### Bước 5 — Sửa đúng lớp

Một số hướng phục hồi:

- Token hết hạn: cấp credential mới bằng đường bootstrap hoặc sửa refresh.
- Bound object/SA bị xóa: đánh giá nguyên nhân, cấp token mới cho đối tượng hợp lệ; tạo lại cùng tên không phục hồi UID cũ.
- Cloud trust sai: phục hồi trust/quyền đúng; kiểm tra phiên mới.
- Target permission đổi: phục hồi rule cần thiết có giới hạn, không mở wildcard.
- CA đổi: cập nhật trust đúng theo kế hoạch.
- Endpoint đổi: cập nhật registration và các policy phụ thuộc endpoint; xác nhận đúng target.
- Network gián đoạn: sửa route/firewall/proxy; không đổi credential khi chưa có bằng chứng nó sai.

Nếu target đang mất kết nối thật sự, đăng ký lại bằng CLI không tự tạo route. Nếu credential đã hết hạn, lệnh rotation dựa vào chính credential đó có thể không hoạt động. Lúc này cần đường bootstrap độc lập.

### Bước 6 — Kiểm chứng kết nối mới và quyền

Cần ít nhất ba loại bằng chứng:

1. Request mới xác thực được, đúng principal.
2. Read/list/watch và thao tác ứng dụng cần thiết được phép.
3. Quyền ngoài phạm vi vẫn bị từ chối.

Một request đọc `/version` thành công không chứng minh có quyền patch Deployment hoặc delete ConfigMap. Một status connection trong cache cũng không chứng minh client mới đã dùng B.

Kiểm tra luồng application-controller và các tính năng server cần dùng. Nếu dùng exec provider, kiểm tra refresh sau expiry và startup của Pod mới ở canary thay vì chỉ test một token còn cache.

### Bước 7 — Đánh giá backlog trước khi mở lại đối soát

Khi mất kết nối:

- Git có thể đã tiến từ SHA1 đến SHA5.
- Live resource có thể được người vận hành sửa khẩn cấp.
- Operation trước đó có thể áp một phần hoặc vẫn chờ.
- Hook/migration có thể đã có tác động ngoài Kubernetes.
- Một Application có thể đang được xóa và chờ finalizer.

Khi trở lại, không giả định Argo CD sẽ “chạy lần lượt mọi commit đã bỏ lỡ”. Desired revision, operation cụ thể và cơ chế sync quyết định hành vi. Review diff của revision sẽ áp và kiểm tra operation thực tế.

Mở lại theo canary hoặc nhóm nhỏ, theo dõi quota/API load, rồi mở rộng. Nếu có skip reconcile, gỡ đúng annotation ở thời điểm đã chuẩn bị:

~~~bash
kubectl --context=argocd-management -n argocd \
  annotate secret target-registration \
  argocd.argoproj.io/skip-reconcile-
~~~

Chỉ gỡ khi mục tiêu rollout đã được xác nhận; việc gỡ có thể làm automation tiếp tục xử lý.

## 7. Lab: chuyển từ token A sang B và thu hồi riêng A

Lab này dùng TokenRequest có thời hạn và Secret làm đối tượng ràng buộc. Nó không dùng `cluster rotate-auth` và không chứng minh luồng token Secret legacy. Mục tiêu là diễn tập thứ tự “cấp mới → chuyển consumer → thu hồi cũ → kiểm chứng”.

### 7.1. Chuẩn bị môi trường cô lập

Cần:

- Argo CD lab và một target lab.
- Kubernetes/kubectl hỗ trợ token bound vào Secret.
- Một registration riêng `rotation-target-lab` chỉ phục vụ lab.
- Target SA `argocd-rotation-lab` ở namespace `argocd-access-lab`.
- Namespace ứng dụng `rotation-demo` đã tồn tại.
- SA được get/list/watch/create/update/patch/delete ConfigMap trong `rotation-demo` và discovery/self-review cần thiết; không có quyền ghi RBAC, tạo namespace hay đọc Secret không cần thiết.
- Controller lab đã được cấu hình quan sát phù hợp với quyền giới hạn, chẳng hạn `resource.respectRBAC` theo phiên bản.
- Một AppProject lab cho đúng repo, endpoint, namespace và kind ConfigMap.
- Một Application `credential-rotation-lab` sync thủ công, không do ApplicationSet hoặc công cụ khác ghi lại.
- Bootstrap context có quyền tạo anchor Secret và TokenRequest; runtime SA không cần quyền đó.

Một Role và RoleBinding cho phần resource ứng dụng có dạng:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argocd-rotation-lab
  namespace: rotation-demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argocd-rotation-lab
  namespace: rotation-demo
subjects:
  - kind: ServiceAccount
    name: argocd-rotation-lab
    namespace: argocd-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argocd-rotation-lab
~~~

Bootstrap tạo namespace/SA và các quyền discovery cần thiết trước. Role này không tự tạo SA và không phải bộ quyền bootstrap toàn bộ môi trường.

Repo lab có một folder manifest hợp lệ chứa:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rotation-proof
data:
  desired: "git-version-one"
~~~

Application trỏ tới commit đã chọn, target `rotation-target-lab` và namespace `rotation-demo`. Ghi lại SHA; không đổi desired revision trong lúc thử credential để tránh trộn hai nguyên nhân.

### 7.2. Hai anchor khác nhau trên target

Dùng Bash trong terminal riêng, không bật shell tracing:

~~~bash
management_context=argocd-lab
target_context=target-lab
cluster_secret=rotation-target-lab

umask 077
lab_dir="$(mktemp -d)"
~~~

Bootstrap tạo hai Opaque Secret làm mốc ràng buộc:

~~~bash
kubectl --context="$target_context" -n argocd-access-lab \
  create secret generic rotation-anchor-a \
  --from-literal=purpose=credential-rotation-lab

kubectl --context="$target_context" -n argocd-access-lab \
  create secret generic rotation-anchor-b \
  --from-literal=purpose=credential-rotation-lab
~~~

Hai Secret này không phải Secret token kiểu `kubernetes.io/service-account-token` và không cần chứa JWT. TokenRequest tham chiếu tên/UID của anchor tương ứng. Xóa anchor A sẽ làm token ràng buộc A không còn hợp lệ theo cơ chế kiểm tra target, trong khi B có anchor riêng.

Không dùng anchor đang có consumer khác. Nếu tên đã tồn tại từ một lần thực hành trước, điều tra và dọn theo inventory lab thay vì ghi đè.

Cấp hai token:

~~~bash
kubectl --context="$target_context" -n argocd-access-lab \
  create token argocd-rotation-lab \
  --bound-object-kind Secret \
  --bound-object-name rotation-anchor-a \
  --duration=1h > "$lab_dir/token-a"

kubectl --context="$target_context" -n argocd-access-lab \
  create token argocd-rotation-lab \
  --bound-object-kind Secret \
  --bound-object-name rotation-anchor-b \
  --duration=1h > "$lab_dir/token-b"
~~~

Dừng nếu lệnh lỗi hoặc file rỗng. Không in token. Thời hạn server cấp có thể khác yêu cầu. Hai token vẫn dùng cùng SA và quyền; phần thay đổi là credential và đối tượng ràng buộc.

Kubernetes mô tả token bound tới Secret có thể được thu hồi bằng cách xóa Secret đó. Nếu object đang pending deletion, có quy tắc về thời gian kiểm tra; nếu object không còn hoặc UID không khớp, token không được xác thực. Tạo lại Secret cùng tên nhưng UID khác không làm token cũ sống lại. [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/), [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

### 7.3. Chuẩn bị config A/B và phép thử độc lập

Lấy riêng endpoint và CA từ context target:

~~~bash
kubectl --context="$target_context" config view \
  --minify --flatten --raw -o json |
  jq '{
    server: .clusters[0].cluster.server,
    caData: .clusters[0].cluster["certificate-authority-data"]
  }' > "$lab_dir/target-metadata.json"
~~~

Kiểm tra CA có nội dung và endpoint truy cập được từ Pod Argo CD. Không lưu kubeconfig admin đầy đủ vào artifact lab.

Tạo kubeconfig chỉ dùng token được chọn:

~~~bash
make_lab_kubeconfig() {
  local task_token_file="$1"
  local task_output_file="$2"

  jq -n \
    --slurpfile metadata "$lab_dir/target-metadata.json" \
    --rawfile token "$task_token_file" '
    {
      apiVersion: "v1",
      kind: "Config",
      clusters: [{
        name: "target",
        cluster: {
          server: $metadata[0].server,
          "certificate-authority-data": $metadata[0].caData
        }
      }],
      users: [{
        name: "lab",
        user: {token: ($token | rtrimstr("\n") | rtrimstr("\r"))}
      }],
      contexts: [{
        name: "target",
        context: {
          cluster: "target",
          user: "lab",
          namespace: "rotation-demo"
        }
      }],
      "current-context": "target"
    }' > "$task_output_file"
}

make_lab_kubeconfig "$lab_dir/token-a" "$lab_dir/kubeconfig-a"
make_lab_kubeconfig "$lab_dir/token-b" "$lab_dir/kubeconfig-b"
~~~

Kiểm tra cả A và B bằng request mới:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig-a" \
  -n rotation-demo get configmaps

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmaps

kubectl --kubeconfig="$lab_dir/kubeconfig-b" auth can-i \
  patch configmaps -n rotation-demo

kubectl --kubeconfig="$lab_dir/kubeconfig-b" auth can-i \
  create clusterrolebindings.rbac.authorization.k8s.io
~~~

Kỳ vọng hai token đều đọc được, B có quyền patch ConfigMap và không có quyền tạo ClusterRoleBinding. Phân biệt kết quả `no` với lỗi mạng/credential trong phép thử âm.

Tạo config chỉ có bearer token và TLS:

~~~bash
make_lab_cluster_config() {
  local task_token_file="$1"
  local task_output_file="$2"

  jq -n \
    --slurpfile metadata "$lab_dir/target-metadata.json" \
    --rawfile token "$task_token_file" '
    {
      bearerToken: ($token | rtrimstr("\n") | rtrimstr("\r")),
      tlsClientConfig: {
        insecure: false,
        caData: $metadata[0].caData
      }
    }' > "$task_output_file"
}

make_lab_cluster_config "$lab_dir/token-a" "$lab_dir/config-a.json"
make_lab_cluster_config "$lab_dir/token-b" "$lab_dir/config-b.json"
~~~

Trong lab này không trộn exec provider, AWS config hoặc client cert vào cùng config; nếu một đường xác thực khác còn hoạt động, thử token sai có thể không kiểm tra đúng điều mong muốn.

### 7.4. Đăng ký hoặc xác nhận trạng thái A

Nếu registration riêng của lab chưa có, tạo nó bằng config A:

~~~bash
target_server="$(jq -r '.server' "$lab_dir/target-metadata.json")"

kubectl --context="$management_context" -n argocd \
  create secret generic "$cluster_secret" \
  --from-literal=name=rotation-target-lab \
  --from-literal=server="$target_server" \
  --from-literal=namespaces=rotation-demo \
  --from-literal=clusterResources=false \
  --from-file=config="$lab_dir/config-a.json" \
  --dry-run=client -o json |
  jq '.metadata.labels = {"argocd.argoproj.io/secret-type":"cluster"}' |
  kubectl --context="$management_context" -n argocd \
    apply --server-side --field-manager=rotation-lab -f -
~~~

Nếu registration đã có, xác nhận owner và nội dung đang đúng phạm vi lab; không dùng lệnh này để ghi đè một registration chưa biết. Kiểm tra mọi bước pipeline thành công.

Tạo Application/AppProject lab đã chuẩn bị rồi sync ConfigMap:

~~~bash
argocd app diff credential-rotation-lab
argocd app sync credential-rotation-lab
argocd app wait credential-rotation-lab --sync --timeout 120

kubectl --kubeconfig="$lab_dir/kubeconfig-a" \
  -n rotation-demo get configmap rotation-proof
~~~

Lưu UID Application và UID ConfigMap, desired SHA và timestamp. Không có lý do tạo lại Application hoặc workload chỉ vì sẽ đổi token.

### 7.5. Cập nhật riêng config với kiểm tra phiên bản Secret

Helper sau thay đúng `data.config` và kiểm tra `resourceVersion` để tránh ghi đè thay đổi đồng thời:

~~~bash
patch_lab_cluster_config() {
  local task_config_file="$1"
  local task_rv

  task_rv="$(kubectl --context="$management_context" -n argocd \
    get secret "$cluster_secret" -o jsonpath='{.metadata.resourceVersion}')"

  jq -n \
    --arg rv "$task_rv" \
    --slurpfile config "$task_config_file" '
    [
      {
        op: "test",
        path: "/metadata/resourceVersion",
        value: $rv
      },
      {
        op: "replace",
        path: "/data/config",
        value: ($config[0] | tojson | @base64)
      }
    ]' > "$lab_dir/config-patch.json"

  kubectl --context="$management_context" -n argocd \
    patch secret "$cluster_secret" \
    --type=json --patch-file="$lab_dir/config-patch.json"
}
~~~

File patch cũng chứa credential dưới dạng base64; giữ riêng tư như các file token.

Chuyển sang B:

~~~bash
patch_lab_cluster_config "$lab_dir/config-b.json"
~~~

Nếu test resourceVersion thất bại, dừng và đọc lại trạng thái/owner, không tự bỏ test hoặc force overwrite. Trong lab không có controller khác quản lý config; production nên cập nhật upstream secret manager thay cho patch live nếu đó là nguồn điều khiển.

Kiểm tra:

~~~bash
argocd cluster list
argocd app get credential-rotation-lab --refresh

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

Đợi bằng chứng reconcile/request mới, xem log sau lúc patch và xác nhận registration vẫn giữ endpoint/scope. Lệnh read status một lần không đủ chứng minh tất cả consumer đã dùng B.

### 7.6. Thu hồi A sau khi B đã được xác nhận

Xóa **anchor A trên target**, không xóa registration Argo CD, SA hay anchor B:

~~~bash
kubectl --context="$target_context" -n argocd-access-lab \
  delete secret rotation-anchor-a
~~~

Đợi việc xóa hoàn tất và kiểm tra bằng các request mới:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig-a" \
  -n rotation-demo get configmap rotation-proof

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

Kỳ vọng A không còn xác thực được còn B vẫn thành công. Ghi đúng lỗi và thời điểm. Nếu A còn dùng được, điều tra loại token, UID anchor, trạng thái xóa, cache và semantics phiên bản; không kết luận thu hồi thành công chỉ vì lệnh delete đã được chấp nhận.

Refresh/đối soát lại Application và xem log mới để chứng minh Argo CD tiếp tục hoạt động sau khi A mất hiệu lực. Đây là bằng chứng mạnh hơn việc patch Secret xong rồi chỉ xem một status cũ.

## 8. Lab: mô phỏng credential sai và phục hồi registration

Chỉ thực hiện trên registration lab vừa tạo. B đang hoạt động và đã có file config B để phục hồi; A đã bị thu hồi nên không dùng A làm rollback.

### 8.1. Gây lỗi ở một field xác thực

Tạo config lỗi từ B nhưng giữ nguyên TLS:

~~~bash
jq '.bearerToken = "invalid-token-for-isolated-lab"' \
  "$lab_dir/config-b.json" > "$lab_dir/config-invalid.json"

patch_lab_cluster_config "$lab_dir/config-invalid.json"
~~~

Yêu cầu refresh và quan sát qua một khoảng reconcile phù hợp:

~~~bash
argocd app get credential-rotation-lab --refresh
argocd cluster list
~~~

Kỳ vọng các request dùng credential sai không được target chấp nhận và controller ghi lỗi xác thực/kết nối tương ứng. Status có thể cập nhật trễ; kiểm tra log và thời điểm request mới.

Đồng thời dùng đường độc lập B để kiểm tra target:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

ConfigMap vẫn tồn tại với UID cũ chứng minh lỗi credential của Argo CD không tự xóa resource đó. Lab chỉ dùng ConfigMap nên không đo khả năng phục vụ dịch vụ; với workload thực tế cần kiểm tra HTTP, readiness và dữ liệu bằng kênh vận hành độc lập.

Không sync lặp hàng loạt để “ép” credential sai hoạt động. Không tắt TLS, không đổi server và không tạo lại cluster registration.

### 8.2. Phục hồi bằng B còn hợp lệ

~~~bash
patch_lab_cluster_config "$lab_dir/config-b.json"

argocd app get credential-rotation-lab --refresh
argocd cluster list
~~~

Kiểm tra log sau khôi phục, quyền resource và một operation lab có kiểm soát. Chẳng hạn thay `desired` trong Git thành `git-version-two`, chọn commit mới, review diff rồi sync:

~~~bash
argocd app diff credential-rotation-lab
argocd app sync credential-rotation-lab
argocd app wait credential-rotation-lab --sync --timeout 120

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

Nếu Application pin SHA, phải cập nhật pin tới commit mới bằng nguồn quản lý manifest của nó trước khi sync. Không nhầm “Git có commit mới” với “Application đã chọn revision mới”.

Kỳ vọng ConfigMap có giá trị mới; Application không bị tạo lại. Kiểm tra UID và desired/runtime revision tương ứng. Sau đó kiểm tra quyền âm vẫn bị từ chối, không có phần quyền rộng nào bị thêm trong lúc điều tra.

### 8.3. Bảng kết quả cần ghi

| Giai đoạn | A | B | Argo CD config | Bằng chứng |
|---|---|---|---|---|
| Ban đầu | Hợp lệ | Hợp lệ | A | Sync ban đầu và UID |
| Sau chuyển | Hợp lệ | Hợp lệ | B | Request/reconcile mới |
| Sau thu hồi A | Không hợp lệ | Hợp lệ | B | A bị từ chối, B thành công |
| Fault injection | Không hợp lệ | Hợp lệ | Token sai | Lỗi mới từ Argo CD, resource còn tồn tại |
| Phục hồi | Không hợp lệ | Hợp lệ | B | Sync thay đổi nhỏ thành công |
| Kết thúc | Đã kết thúc | Kết thúc theo cleanup | Registration được giữ/gỡ có chủ đích | Không còn credential lab ngoài kế hoạch |

### 8.4. Dọn lab

Thực hiện cleanup resource/Application khi B và quyền target còn hoạt động. Chờ operation/finalizer hoàn tất trước khi gỡ credential.

Sau đó gỡ registration riêng khi không còn consumer, xóa anchor B để kết thúc token B, gỡ SA/Role/Binding riêng nếu không còn dùng và xóa các file tạm chứa token/config/kubeconfig/patch.

Không xóa namespace Argo CD. Không xóa các token anchor của consumer khác. Không dùng lại tên Secret cũ rồi giả định token ràng buộc UID cũ sẽ hoạt động.

## 9. Xử lý rotation thất bại giữa chừng

Sự cố rotation thường không chỉ có hai trạng thái thành công/thất bại.

| Trạng thái quan sát | Có thể đã xảy ra | Hành động tiếp theo |
|---|---|---|
| B được tạo, registration vẫn A | Thử B hoặc ghi cấu hình thất bại | Kiểm tra B, owner/config và kế hoạch retry |
| Registration đã B, A còn hợp lệ | Bước thu hồi A chưa hoàn tất | Giữ B hoạt động, hoàn tất thu hồi đúng A |
| Registration B nhưng một consumer vẫn lỗi | Cache/mount/replica hoặc refresh chưa thống nhất | Kiểm tra đúng Pod và request mới |
| A đã bị thu hồi, B không hoạt động | Mất đường credential đang dùng | Bootstrap cấp/sửa credential hợp lệ |
| Secret live liên tục quay về A | Nguồn điều khiển khác ghi lại | Cập nhật upstream và giải quyết ownership |
| Kết nối đọc tốt nhưng sync bị Forbidden | Credential mới có quyền khác | So sánh principal, binding, namespace/kind/verb |
| Thông báo thành công nhưng A vẫn gọi được | Chưa chứng minh thu hồi | Kiểm tra bản sao, session/token lifecycle và request mới |

Giữ bằng chứng không chứa token: tên/UID Secret liên quan, resourceVersion, fingerprint phù hợp, thời điểm, principal và kết quả request. Không đưa nguyên credential vào báo cáo để chứng minh hai giá trị khác nhau.

Nếu endpoint hoặc target đã được tái tạo, xác nhận đúng cluster trước khi khôi phục quyền. Một API endpoint được tái sử dụng không tự chứng minh đang quản lý cùng tài nguyên và dữ liệu như trước.

## 10. Quan sát và cảnh báo

Theo dõi ba nhóm tín hiệu:

| Nhóm | Ví dụ |
|---|---|
| Credential/identity | Hạn cert/token có thể biết, lỗi refresh/exec, trust thay đổi, rotation job thất bại |
| Kết nối/đối soát | Connection status, HTTP 401/403/429, timeout, reconcile lỗi, operations pending |
| Runtime | Availability, lỗi dịch vụ, rollout, dữ liệu và tác động người dùng |

Tài liệu metrics Argo CD liệt kê các metric như:

- `argocd_cluster_connection_status`.
- `argocd_kubectl_requests_total`.
- `argocd_kubectl_exec_plugin_call_total`.
- `argocd_cluster_cache_age_seconds`.

Kiểm tra tên, label và semantics trên endpoint của phiên bản đang chạy trước khi viết alert. Đặc biệt, tuổi cache không nên bị mặc định là “số giây từ lần cuối dữ liệu còn chính xác”; cần hiểu implementation và đối chiếu connection/request/reconcile. Một cluster ít thay đổi cũng có thể không phát sinh resource event mới trong khoảng dài.

Cảnh báo nên phân biệt một target lỗi với một dependency chung lỗi, chẳng hạn STS, proxy hoặc CA bundle dùng cho nhiều cluster. Không chỉ cảnh báo số lượng Application Healthy giảm; dữ liệu health cũ có thể che sự cố quản lý. [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/).

## 11. Những hành động cần tránh trong sự cố

| Hành động | Vì sao không giải quyết đúng vấn đề |
|---|---|
| Xóa registration rồi đăng ký lại ngay | Có thể làm co inventory ApplicationSet và mất cấu hình cần điều tra |
| Gỡ finalizer để kết thúc xóa | Có thể để resource không còn được quản lý, không sửa kết nối |
| Cấp cluster-admin khi thấy Forbidden | Bỏ qua việc xác định verb/resource/principal cần thiết |
| Tắt xác minh TLS khi CA đổi | Làm yếu trust thay vì chuyển CA đúng |
| Retry rotate-auth liên tục | Có thể tạo thêm token/Secret và làm khó xác định partial state |
| Khôi phục token A sau khi A bị thu hồi | Ghi lại credential không còn hoạt động |
| Dùng token admin cá nhân để kiểm chứng runtime | Identity và quyền khác với Argo CD |
| Đóng incident khi UI xanh một lần | Có thể chỉ là cache hoặc token vẫn còn hạn trước lần refresh tiếp |
| Mở lại tất cả autosync ngay khi API tới được | Có thể áp backlog chưa được review |
| Xóa file token mới rồi gọi đó là thu hồi | Bản sao khác vẫn có thể dùng cho tới khi target vô hiệu hóa |

## 12. Tiêu chí hoàn tất

Một đợt rotation hoặc phục hồi kết nối chỉ hoàn tất khi:

1. Target, registration và principal được xác nhận đúng.
2. Credential mới xác thực được bằng request mới.
3. Quyền cần thiết hoạt động, quyền ngoài phạm vi vẫn bị từ chối.
4. Các consumer/replica cần thiết dùng cấu hình đúng.
5. Cơ chế refresh được thử nếu dùng credential có hạn.
6. Credential cũ đã kết thúc theo mục tiêu thu hồi và có bằng chứng.
7. Desired revision, operations pending và drift đã được đánh giá.
8. Workload/resource đạt kiểm tra phù hợp và không bị tạo lại ngoài ý muốn.
9. Các skip/pause/pin tạm thời được giữ có thời hạn hoặc gỡ có kiểm chứng.
10. Secret manager/GitOps source, hồ sơ và cảnh báo đã phản ánh trạng thái cuối.

Mục tiêu không phải chỉ làm hết thông báo lỗi. Mục tiêu là khôi phục một đường quản lý đáng tin cậy, giữ đúng trạng thái mong muốn và biết rõ credential nào còn có thể tác động tới từng cluster.

## 13. Câu hỏi tự kiểm tra

1. Vì sao workload vẫn có thể hoạt động khi Argo CD mất kết nối target?
2. Tại sao copy TokenRequest vào bearerToken không tạo cơ chế tự gia hạn?
3. Khi nào cluster rotate-auth không phù hợp với loại credential đang dùng?
4. Lệnh rotation trả lỗi sau bước cập nhật registration có thể để lại trạng thái nào?
5. Vì sao cấp credential mới và thu hồi credential cũ cần hai bằng chứng riêng?
6. Xóa Secret anchor của token bound khác xóa Argo CD cluster Secret như thế nào?
7. Vì sao một phép thử bằng admin kubeconfig không chứng minh runtime principal có quyền?
8. Trước khi mở lại đối soát sau outage cần đánh giá backlog gì?
9. Đổi trust của cloud identity có luôn thu hồi ngay mọi session đã cấp không?
10. Điều gì khiến một rotation chỉ hỏng sau restart Pod hoặc sau khi token cache hết hạn?

## Tài liệu tham khảo

- [argocd cluster rotate-auth](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rotate-auth/): giao diện lệnh.
- [Argo CD server cluster v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/cluster/cluster.go), [clusterauth v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go): đối chiếu thứ tự rotation và quyền target liên quan.
- [Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters): cấu trúc registration và các cơ chế cloud authentication.
- [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/): kết nối và cơ chế skip reconcile theo release.
- [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/), [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): vòng đời token và đối tượng ràng buộc.
- [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/): TokenRequest và tham số bound object.
- [Kubernetes certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/): trust và chứng thư.
- [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/): tín hiệu quan sát kết nối, request và exec provider.
