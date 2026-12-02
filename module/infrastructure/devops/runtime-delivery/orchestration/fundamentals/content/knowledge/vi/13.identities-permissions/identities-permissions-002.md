# Xác thực yêu cầu đến API của nền tảng điều phối

## Vì sao nền tảng điều phối phải xác thực yêu cầu?

Kubernetes API là điểm giao tiếp trung tâm để người vận hành, hệ thống CI/CD, controller, scheduler và workload quản lý tài nguyên trong cluster. Một yêu cầu có thể tạo Deployment, đọc Secret, xóa Pod hoặc thay đổi cấu hình mạng. Nếu API server không xác định được ai đang gửi yêu cầu, nền tảng không thể áp dụng chính sách truy cập phù hợp và không thể ghi nhận trách nhiệm cho từng thao tác.

**Authentication (xác thực)** là bước xác định danh tính của bên gửi yêu cầu. Kết quả có thể là người dùng, nhóm người dùng, ServiceAccount hoặc danh tính của một hệ thống tích hợp. Sau khi xác thực, Kubernetes chuyển danh tính và các thuộc tính liên quan sang bước **authorization (ủy quyền)** để quyết định danh tính đó có được phép thực hiện hành động trên tài nguyên hay không.

Hai bước này có quan hệ nhưng không thay thế nhau:

- Xác thực trả lời: **Ai đang gửi yêu cầu?**
- Ủy quyền trả lời: **Danh tính đó được phép làm gì?**

Một người dùng có thể xác thực thành công nhưng vẫn không được phép xóa Pod trong namespace production. Ngược lại, một RoleBinding cấp quyền không giúp người dùng đăng nhập nếu API server chưa xác thực được danh tính của họ.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách API của nền tảng điều phối nhận diện người dùng và workload, cách bảo vệ thông tin xác thực, cũng như cách phân biệt lỗi xác thực với lỗi phân quyền khi vận hành cluster.

## Luồng xử lý một yêu cầu đến Kubernetes API

Khi client như kubectl hoặc hệ thống tự động gửi yêu cầu, API server xử lý qua nhiều lớp. Ở mức khái niệm, luồng thường gồm:

1. Client thiết lập kết nối TLS đến endpoint của API server và xác minh chứng chỉ máy chủ.
2. API server kiểm tra thông tin xác thực của client bằng một hoặc nhiều cơ chế xác thực đã cấu hình.
3. Nếu xác thực thành công, API server tạo thông tin danh tính cho yêu cầu, gồm username, groups và các thuộc tính bổ sung.
4. Authorization kiểm tra danh tính có quyền thực hiện verb trên resource, namespace hoặc phạm vi được yêu cầu hay không.
5. Admission control áp dụng các chính sách bổ sung có thể thay đổi hoặc từ chối đối tượng.
6. API server kiểm tra đối tượng, xử lý yêu cầu và lưu thay đổi vào kho trạng thái nếu yêu cầu hợp lệ.

~~~mermaid
flowchart TD
    Client[Người dùng / kubectl / controller] --> TLS[Kết nối TLS đến API server]
    TLS --> Verify[Client xác minh chứng chỉ máy chủ]
    Verify --> AuthN[Authentication: xác định danh tính]
    AuthN -->|Thất bại| Reject401[Từ chối: 401 Unauthorized]
    AuthN -->|Thành công: UserInfo| AuthZ[Authorization: kiểm tra quyền]
    AuthZ -->|Không đủ quyền| Reject403[Từ chối: 403 Forbidden]
    AuthZ -->|Được phép| Admission[Admission control]
    Admission -->|Bị policy từ chối| RejectPolicy[Từ chối theo policy]
    Admission --> Validate[Kiểm tra và xử lý API]
    Validate --> Store[(Lưu trạng thái)]
~~~

Sơ đồ giản lược để phân biệt các bước. Cấu hình xác thực, ủy quyền và admission có thể khác nhau giữa các cluster. TLS bảo vệ kênh giao tiếp và giúp client xác minh đúng API server; authentication xác định danh tính của client. Đây là hai chức năng riêng biệt.

## TLS: xác minh endpoint API và bảo vệ kênh giao tiếp

Client cần kết nối đến đúng API server và bảo vệ dữ liệu trên đường truyền. Kubernetes API thường được truy cập qua HTTPS. Trong TLS, client kiểm tra chứng chỉ máy chủ, tên endpoint và chuỗi chứng chỉ tin cậy. Điều này giúp tránh gửi token hoặc thông tin xác thực đến một endpoint giả mạo.

Tùy cơ chế xác thực, client cũng có thể gửi chứng chỉ client trong quá trình bắt tay TLS. Đây là mô hình mutual TLS (mTLS): cả client lẫn server đều chứng minh danh tính ở tầng TLS. Tuy nhiên, không phải mọi cluster đều dùng client certificate cho người dùng; nhiều môi trường dùng OIDC hoặc token.

Cần phân biệt:

- **Server certificate:** chứng minh endpoint mà client đang kết nối là API server được tin cậy.
- **Client certificate:** có thể được API server dùng làm thông tin xác thực cho client nếu CA và cơ chế xác thực tương ứng được cấu hình.
- **Bearer token:** thường được gửi trong HTTP Authorization header sau khi TLS đã thiết lập; token không thay thế TLS.
- **TLS trust configuration:** CA bundle trong kubeconfig giúp client xác minh chứng chỉ máy chủ.

Không nên tắt xác minh chứng chỉ máy chủ để xử lý nhanh lỗi TLS. Cấu hình bỏ qua xác minh có thể khiến client chấp nhận endpoint giả mạo và làm lộ token. Khi chứng chỉ hết hạn hoặc CA thay đổi, cần cập nhật trust bundle và chứng chỉ theo quy trình quản trị cluster.

## Các cơ chế xác thực phổ biến

Kubernetes API server có thể tích hợp nhiều phương thức xác thực. Cơ chế được bật tùy cách triển khai cluster và chính sách của tổ chức.

### Xác thực bằng client certificate

Với client certificate, người dùng hoặc hệ thống có một cặp khóa công khai/riêng và chứng chỉ được ký bởi CA mà API server tin cậy. Khi client trình chứng chỉ, API server xác minh chữ ký và thời hạn chứng chỉ. Danh tính Kubernetes thường được suy ra từ Subject của chứng chỉ:

- Common Name (CN) thường được dùng làm username.
- Organization (O) có thể được ánh xạ thành các group.

Ví dụ, một chứng chỉ có CN là dev-thao và O là platform-readonly có thể tạo danh tính người dùng dev-thao thuộc nhóm platform-readonly. Việc ánh xạ cụ thể phụ thuộc nội dung chứng chỉ và cấu hình xác thực.

Ưu điểm của client certificate là không cần gửi mật khẩu trong từng yêu cầu và có thể phù hợp với môi trường quản trị có quy trình cấp phát chứng chỉ tập trung. Tuy nhiên, tổ chức phải quản lý cấp phát, gia hạn, thu hồi và bảo vệ private key. Nếu khóa riêng bị lộ, kẻ tấn công có thể sử dụng chứng chỉ cho đến khi chứng chỉ hết hạn hoặc cơ chế thu hồi được áp dụng có hiệu lực.

Không nên dùng chung một client certificate cho nhiều người. Mỗi danh tính cần có thông tin nhận diện và vòng đời riêng để audit và thu hồi khi nhân sự hoặc hệ thống thay đổi.

### Bearer token

Bearer token là chuỗi thông tin xác thực mà client gửi trong HTTP header Authorization theo dạng Bearer. API server xác minh token bằng cơ chế được cấu hình, ví dụ token của ServiceAccount, token OIDC hoặc webhook authenticator.

Ví dụ định dạng request:

~~~http
GET /api/v1/namespaces/shop/pods HTTP/1.1
Host: api.cluster.example.com
Authorization: Bearer <ACCESS_TOKEN>
~~~

Token có đặc tính bearer: bên nắm giữ token có thể sử dụng nó. Vì vậy, token cần được bảo vệ như mật khẩu. Không ghi token vào source code, log, ticket, ảnh chụp màn hình hoặc command history có thể chia sẻ. Chỉ truyền token qua HTTPS và cấp token có thời hạn, audience cùng phạm vi phù hợp khi cơ chế hỗ trợ.

Nếu token bị lộ, cần thu hồi hoặc vô hiệu hóa theo cơ chế phát hành token, kiểm tra audit log và đánh giá các thao tác đã được thực hiện bằng danh tính đó.

### OpenID Connect (OIDC)

OIDC cho phép Kubernetes tích hợp với hệ thống định danh bên ngoài như identity provider của tổ chức. Người dùng đăng nhập qua nhà cung cấp danh tính; client nhận token OIDC và gửi token đến API server. API server kiểm tra chữ ký, issuer, audience, thời hạn và các claim cần thiết theo cấu hình.

Các claim thường được dùng gồm:

- **sub:** định danh chủ thể trong identity provider.
- **iss:** issuer phát hành token.
- **aud:** đối tượng nhận token.
- **exp:** thời điểm token hết hạn.
- **email**, **preferred_username** hoặc claim tương tự: có thể được dùng làm username nếu cấu hình cho phép.
- **groups:** danh sách nhóm người dùng, nếu identity provider phát hành claim này.

OIDC giúp tổ chức dùng chung quy trình đăng nhập, MFA, vòng đời tài khoản và quản lý nhóm. Khi người dùng rời tổ chức hoặc bị khóa tài khoản, identity provider có thể ngăn cấp token mới. Tuy nhiên, token đã phát hành có thể còn hiệu lực đến khi hết hạn, tùy cơ chế xác minh và thu hồi của hệ thống. Vì vậy, thời hạn token và quy trình xử lý tài khoản bị vô hiệu hóa cần được thiết kế phù hợp.

API server cần cấu hình đúng issuer và audience. Nếu audience không khớp, token có thể bị từ chối dù chữ ký hợp lệ. Claim groups cũng cần được ánh xạ thống nhất để bước RBAC sử dụng đúng tên nhóm.

### ServiceAccount token cho workload

Pod thường cần danh tính để gọi Kubernetes API, ví dụ controller đọc Deployment hoặc operator cập nhật Custom Resource. Kubernetes cung cấp **ServiceAccount** làm danh tính cho workload.

Mỗi namespace có ServiceAccount mặc định, nhưng ứng dụng nên dùng ServiceAccount riêng với tên và quyền phù hợp. Khi Pod sử dụng ServiceAccount, Kubernetes có thể cung cấp token thông qua projected volume. Với cơ chế hiện đại, kubelet yêu cầu token qua TokenRequest API, token có thể giới hạn thời hạn và audience, đồng thời được làm mới theo vòng đời.

Ví dụ Pod sử dụng ServiceAccount riêng:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-controller
  namespace: shop
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: catalog-sync
  namespace: shop
spec:
  serviceAccountName: catalog-controller
  automountServiceAccountToken: true
  containers:
    - name: sync
      image: registry.example.com/shop/catalog-sync:v1.0.0
~~~

Ví dụ bật mount token ở Pod để minh họa; trong thực tế cần xác định container có thật sự cần gọi API hay không. Nếu workload không cần truy cập Kubernetes API, nên tắt tự động mount token ở ServiceAccount hoặc Pod. Nếu cần, chỉ cấp quyền RBAC tối thiểu và tránh dùng ServiceAccount mặc định cho mọi ứng dụng.

Các token ServiceAccount dạng projected thường có thời hạn và được làm mới tự động. Không nên phụ thuộc vào các Secret token dài hạn tự động tạo theo cách cũ nếu cluster hỗ trợ TokenRequest/projected token. Cách cấp token, thời hạn và audience phụ thuộc phiên bản Kubernetes cùng cấu hình API server.

### Webhook token authentication

API server có thể chuyển token đến một dịch vụ xác thực bên ngoài thông qua webhook authenticator. Dịch vụ này nhận yêu cầu TokenReview và trả về kết quả xác thực cùng thông tin UserInfo nếu token hợp lệ.

Cơ chế webhook hữu ích khi tổ chức có hệ thống định danh riêng hoặc cần tích hợp một nguồn token không được xử lý trực tiếp bởi authenticator tích hợp. Đổi lại, API server phụ thuộc vào độ sẵn sàng, độ trễ, chứng chỉ TLS và khả năng mở rộng của dịch vụ webhook. Cần có timeout, cache phù hợp, giám sát và kế hoạch khi webhook không truy cập được.

Webhook authenticator chỉ xác minh danh tính. Việc danh tính đó được phép đọc hoặc sửa tài nguyên vẫn do authorization xử lý.

### Authenticating proxy

Một số cluster đặt reverse proxy hoặc hệ thống xác thực ở phía trước API server. Proxy xác thực người dùng rồi chuyển thông tin danh tính qua các HTTP header đã quy định. API server chỉ nên tin những header này khi kết nối đến từ proxy được xác thực bằng chứng chỉ client và CA tin cậy.

Không được tin các header như X-Remote-User hoặc X-Remote-Group từ kết nối tùy ý. Nếu API server chấp nhận header do client bên ngoài tự đặt, người gửi có thể giả mạo danh tính người dùng hoặc nhóm. Cần giới hạn đường truy cập API server, xác minh proxy và cấu hình danh sách header được chấp nhận rõ ràng.

## Danh tính người dùng và ServiceAccount

Kubernetes phân biệt danh tính người dùng bên ngoài với ServiceAccount dùng cho workload:

| Thuộc tính | User / Group | ServiceAccount |
| --- | --- | --- |
| Đối tượng đại diện | Con người hoặc hệ thống bên ngoài | Workload chạy trong cluster |
| Nguồn danh tính | Client certificate, OIDC, proxy hoặc webhook | ServiceAccount và token được phát hành |
| Phạm vi quản lý | Thường do identity provider hoặc hệ thống chứng chỉ quản lý | Là tài nguyên Kubernetes trong namespace |
| Vòng đời | Theo tài khoản nhân sự hoặc hệ thống bên ngoài | Theo ứng dụng, namespace và quy trình triển khai |
| Ví dụ username | dev-thao, ci-release | system:serviceaccount:shop:catalog-controller |

Kubernetes không cung cấp một API object User hoặc Group để tạo người dùng như cách tạo Pod hay Service. API server nhận danh tính từ authenticator. ServiceAccount là tài nguyên Kubernetes có thể tạo và quản lý bằng API.

Khi xác thực thành công, API server có thể cung cấp các thuộc tính như username, UID, groups và extra fields cho bước authorization và audit. Một số danh tính hệ thống có tiền tố system:, ví dụ system:anonymous hoặc system:serviceaccount:namespace:name. Không nên tự gán tên trùng với danh tính hệ thống nếu không hiểu ảnh hưởng.

## Kubeconfig: cấu hình endpoint và thông tin xác thực cho client

kubectl thường đọc cấu hình từ kubeconfig. Một kubeconfig có thể chứa:

- **clusters:** endpoint API server và cấu hình CA để xác minh server.
- **users:** thông tin xác thực, ví dụ client certificate, token hoặc exec credential plugin.
- **contexts:** kết hợp cluster, user và namespace mặc định.
- **current-context:** context đang được chọn.

Ví dụ cấu trúc rút gọn, không chứa thông tin xác thực thật:

~~~yaml
apiVersion: v1
kind: Config
clusters:
  - name: production
    cluster:
      server: https://api.cluster.example.com:6443
      certificate-authority: /etc/kubernetes/ca.crt
users:
  - name: platform-operator
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: corp-kubectl-login
        interactiveMode: Never
        args:
          - get-token
contexts:
  - name: production-platform
    context:
      cluster: production
      user: platform-operator
      namespace: platform
current-context: production-platform
~~~

Trường exec cho phép kubectl gọi một chương trình bên ngoài để lấy credential, ví dụ token từ identity provider. Plugin phải tuân theo giao thức client authentication của Kubernetes và được cài đặt từ nguồn đáng tin cậy. Nếu plugin không có, sai phiên bản API hoặc không đăng nhập được, kubectl có thể không lấy được token.

Kubeconfig là dữ liệu nhạy cảm nếu chứa token hoặc private key. Cần giới hạn quyền đọc file, không đưa kubeconfig production vào repository công khai, không gửi qua kênh chat không an toàn và thu hồi credential khi nghi ngờ bị lộ. Khi dùng nhiều cluster, cần kiểm tra context trước thao tác có ảnh hưởng lớn để tránh chạy nhầm môi trường.

Các lệnh hữu ích:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl auth whoami
~~~

Lệnh whoami có ở các phiên bản kubectl hỗ trợ; nếu không có, kiểm tra danh tính qua công cụ identity provider hoặc cơ chế xác thực của tổ chức. Không dùng tùy chọn hiển thị dữ liệu thô của kubeconfig khi chia sẻ output vì có thể làm lộ credential.

## Vòng đời credential và bảo vệ danh tính

Xác thực chỉ an toàn khi thông tin xác thực được cấp phát, lưu giữ, gia hạn và thu hồi đúng cách. Một quy trình quản lý credential nên bao gồm:

1. **Cấp phát:** danh tính được tạo từ nguồn tin cậy, gắn với cá nhân hoặc workload cụ thể.
2. **Phân phối:** credential được chuyển đến client hoặc Pod qua kênh bảo mật và chỉ đến đúng nơi cần dùng.
3. **Sử dụng:** client gửi credential qua TLS; ứng dụng không ghi credential vào log hoặc response.
4. **Gia hạn:** chứng chỉ và token được làm mới trước khi hết hạn theo cơ chế được hỗ trợ.
5. **Thu hồi:** khi nhân sự rời tổ chức, workload bị loại bỏ hoặc credential bị lộ, hệ thống phải chặn việc sử dụng tiếp.
6. **Kiểm toán:** ghi nhận danh tính, thời gian, nguồn và thao tác để điều tra khi có sự cố.

Một số biện pháp thực tế:

- Ưu tiên OIDC hoặc hệ thống định danh tập trung cho người dùng khi phù hợp.
- Dùng ServiceAccount riêng cho từng workload cần truy cập API.
- Ưu tiên token ngắn hạn, giới hạn audience và tự động xoay vòng khi cơ chế hỗ trợ.
- Bảo vệ private key và CA; thiết lập lịch gia hạn chứng chỉ.
- Không nhúng token, mật khẩu hoặc private key vào image, manifest công khai hay source code.
- Hạn chế quyền đọc Secret và dùng secret manager nếu tổ chức có cung cấp.
- Bật audit policy phù hợp để ghi nhận thao tác quản trị mà không ghi nội dung nhạy cảm.
- Có quy trình phản ứng khi token, certificate hoặc kubeconfig bị lộ.

Xác thực mạnh không đồng nghĩa quyền rộng. Sau khi xác thực, cần cấp quyền tối thiểu qua RBAC hoặc cơ chế authorization được cluster cấu hình.

## Phân biệt lỗi xác thực và lỗi phân quyền

Khi một lệnh kubectl thất bại, mã HTTP và thông báo lỗi giúp xác định bước cần kiểm tra:

| Dấu hiệu | Ý nghĩa thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| 401 Unauthorized | API server không xác thực được yêu cầu | Credential thiếu, sai, hết hạn, issuer/audience không khớp, chứng chỉ không tin cậy |
| 403 Forbidden | Danh tính đã được xác định nhưng không có quyền thực hiện hành động | Role, RoleBinding, ClusterRoleBinding và phạm vi namespace |
| Lỗi x509 hoặc TLS handshake | Client không thiết lập được kênh TLS tin cậy | Endpoint, CA bundle, hostname và thời hạn chứng chỉ |
| exec plugin failed | kubectl không lấy được credential từ plugin | Plugin đã cài chưa, quyền thực thi, phiên bản giao thức và đăng nhập IdP |
| Token expired hoặc invalid audience | Token không còn hợp lệ cho API server | Đăng nhập/lấy token mới và kiểm tra cấu hình audience |
| Không kết nối được API server | Có thể là lỗi mạng hoặc endpoint | DNS, route, firewall, load balancer và trạng thái API server |

Ví dụ:

~~~bash
# Xác định context đang sử dụng
kubectl config current-context

# Xem danh sách context để tránh nhầm cluster
kubectl config get-contexts

# Kiểm tra danh tính nếu kubectl hỗ trợ
kubectl auth whoami

# Kiểm tra quyền sau khi đã xác thực
kubectl auth can-i get pods -n shop
kubectl auth can-i delete deployments -n production
~~~

Lệnh **kubectl auth can-i** kiểm tra authorization, không phải phép thử trực tiếp cho authentication. Nếu danh tính chưa được xác thực, API server có thể trả 401 trước khi đánh giá quyền. Nếu danh tính hợp lệ nhưng lệnh can-i trả no, cần xem lại Role và Binding.

Khi gặp 401, không nên vội sửa RoleBinding vì lỗi nằm trước bước phân quyền. Hãy kiểm tra credential, thời hạn, issuer, audience, client certificate, CA hoặc exec plugin. Khi gặp 403, trước hết xác nhận danh tính và context, sau đó kiểm tra verb, resource, namespace và các binding áp dụng.

## Ví dụ luồng xác thực của một hệ thống CI/CD

Giả sử pipeline cần cập nhật Deployment catalog trong namespace shop. Tổ chức dùng OIDC để cấp danh tính cho pipeline:

1. Pipeline xác thực với identity provider bằng workload identity hoặc cơ chế đăng nhập được tổ chức hỗ trợ.
2. Identity provider phát hành token có issuer, audience, subject và thời hạn phù hợp.
3. Pipeline gửi request đến API server qua HTTPS với token trong Authorization header.
4. API server xác minh token và ánh xạ subject hoặc claim thành danh tính Kubernetes.
5. Authorization kiểm tra danh tính có quyền patch Deployment trong namespace shop hay không.
6. Admission policy kiểm tra image, label, security context hoặc quy tắc triển khai.
7. Nếu tất cả bước hợp lệ, API server chấp nhận thay đổi và controller tiếp tục rollout.

Pipeline không cần dùng kubeconfig cá nhân của nhân viên. Danh tính workload riêng giúp audit rõ thao tác tự động và có thể thu hồi độc lập. Token cần giới hạn audience, thời hạn và quyền; không nên cấp quyền cluster-admin chỉ để pipeline cập nhật một Deployment.

## Nguyên tắc vận hành API an toàn

- Bảo vệ API server bằng TLS và xác minh chứng chỉ máy chủ ở client.
- Chọn cơ chế xác thực phù hợp: OIDC hoặc certificate cho người dùng, ServiceAccount token cho workload, webhook/proxy khi có nhu cầu tích hợp cụ thể.
- Tách danh tính con người khỏi danh tính workload; không dùng chung credential.
- Dùng token ngắn hạn, audience đúng và cơ chế xoay vòng khi có thể.
- Bảo vệ kubeconfig, private key, bearer token và Secret như dữ liệu nhạy cảm.
- Chỉ tin header danh tính từ proxy đã xác thực; không nhận danh tính do client tùy ý gửi.
- Phân biệt 401 với 403 để điều tra đúng lớp.
- Cấp quyền tối thiểu sau khi danh tính được xác thực.
- Theo dõi audit log và có quy trình thu hồi credential khi có sự cố.
- Kiểm tra context trước khi chạy lệnh thay đổi tài nguyên production.

API authentication là cổng đầu tiên xác định ai đang yêu cầu nền tảng điều phối thực hiện một thao tác. TLS bảo vệ kênh và xác minh endpoint; các authenticator chuyển certificate, token hoặc danh tính bên ngoài thành UserInfo; authorization tiếp tục quyết định quyền. Khi hiểu đúng từng lớp và quản lý credential xuyên suốt vòng đời, tổ chức có thể kiểm soát truy cập API, phân biệt lỗi nhanh và bảo vệ cluster trước việc sử dụng danh tính trái phép.
