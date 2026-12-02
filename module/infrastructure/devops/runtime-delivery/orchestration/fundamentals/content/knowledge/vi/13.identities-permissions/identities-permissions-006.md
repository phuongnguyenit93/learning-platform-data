# Quản lý danh tính ứng dụng khi gọi dịch vụ nền tảng và dịch vụ ngoài

Một ứng dụng chạy trong Kubernetes có thể cần gọi Kubernetes API để đọc trạng thái workload, truy cập Secret hoặc tạo tài nguyên; đồng thời ứng dụng cũng có thể gọi database, object storage, message broker hay API của một nhà cung cấp bên ngoài. Mỗi lời gọi cần một danh tính mà dịch vụ đích có thể xác minh và một tập quyền phù hợp với hành động được phép.

Kubernetes cung cấp ServiceAccount để đại diện cho workload khi gọi Kubernetes API. RBAC quyết định ServiceAccount được phép làm gì với tài nguyên trong cluster. Khi gọi dịch vụ ngoài, ứng dụng cần cơ chế danh tính mà hệ thống đích tin cậy, chẳng hạn workload identity federation để đổi token OIDC ngắn hạn lấy credential của cloud principal, hoặc credential được cấp từ secret manager. Một ServiceAccount không tự động có quyền truy cập mọi dịch vụ ngoài chỉ vì Pod đang chạy trong cluster.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, quản lý danh tính theo từng workload giúp giới hạn phạm vi truy cập, tránh dùng chung credential giữa nhiều ứng dụng, kiểm soát vòng đời token và chẩn đoán đúng lỗi authentication hoặc authorization.

## 1. Danh tính và quyền là hai bước riêng biệt

Khi một ứng dụng gọi dịch vụ, hệ thống đích thường cần trả lời hai câu hỏi:

1. **Authentication:** Ai đang gửi yêu cầu? Credential có hợp lệ và được phát hành bởi issuer đáng tin cậy không?
2. **Authorization:** Danh tính đó được phép thực hiện hành động nào trên tài nguyên nào?

Một request có thể xác thực thành công nhưng vẫn bị từ chối vì thiếu quyền. Ví dụ, API server nhận diện request đến từ ServiceAccount của Pod trong namespace production, nhưng RBAC không cấp quyền đọc Pods trong namespace đó. Tương tự, cloud provider có thể xác thực workload identity thành công nhưng IAM policy không cho phép đọc object trong bucket.

~~~mermaid
flowchart TD
    A["Workload tạo request"] --> B["Gửi token hoặc credential"]
    B --> C["Authentication: xác minh danh tính"]
    C --> D{"Danh tính hợp lệ?"}
    D -->|"Không"| E["401 / lỗi xác thực"]
    D -->|"Có"| F["Authorization: kiểm tra quyền"]
    F --> G{"Được phép?"}
    G -->|"Không"| H["403 / bị từ chối"]
    G -->|"Có"| I["Dịch vụ thực hiện hành động"]
~~~

Các khái niệm này không nên bị gộp với khả năng kết nối mạng. Pod có thể phân giải DNS và mở được TCP connection đến API, nhưng request vẫn có thể bị từ chối do token không hợp lệ hoặc thiếu quyền. Ngược lại, credential đúng không giúp request thành công nếu NetworkPolicy hoặc firewall chặn đường đi.

## 2. ServiceAccount đại diện cho workload trong Kubernetes

### 2.1. Pod dùng ServiceAccount nào?

Mỗi namespace có một ServiceAccount tên default. Nếu Pod không chỉ định danh tính khác, Kubernetes gán ServiceAccount default của namespace đó. Đây là hành vi tiện lợi ban đầu, nhưng không nên dùng một danh tính mặc định cho mọi ứng dụng nếu các workload có nhu cầu quyền khác nhau.

Khai báo ServiceAccount riêng:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
automountServiceAccountToken: false
~~~

Pod chọn ServiceAccount qua trường serviceAccountName:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: production
spec:
  serviceAccountName: orders-api
  containers:
    - name: api
      image: example/orders-api:2.4.0
~~~

Với Deployment, StatefulSet, Job hoặc CronJob, trường này nằm trong Pod template tương ứng. Khi workload được tạo, Pod nhận danh tính ServiceAccount đã khai báo.

Một ServiceAccount được định danh trong cluster bằng namespace và tên. Subject thường xuất hiện trong RBAC hoặc audit log theo dạng:

~~~text
system:serviceaccount:production:orders-api
~~~

Tách ServiceAccount theo ứng dụng, namespace và môi trường giúp quyền truy cập có phạm vi rõ ràng. Không nên dùng một ServiceAccount có quyền rộng cho mọi workload chỉ để giảm số lượng tài nguyên cần quản lý.

### 2.2. Không phải Pod nào cũng cần token truy cập API

Khi được cấu hình mặc định, Kubernetes có thể mount token của ServiceAccount vào Pod để ứng dụng xác thực với API server. Nếu workload chỉ nhận traffic và gọi dịch vụ nghiệp vụ, không cần gọi Kubernetes API, có thể tắt tự động mount token:

- Đặt automountServiceAccountToken: false trên ServiceAccount.
- Hoặc đặt trường cùng tên trên Pod spec để ghi đè cho Pod đó.

Ví dụ trên đã tắt tự động mount. Nếu ứng dụng cần gọi Kubernetes API, hãy bật hoặc cung cấp projected token có audience phù hợp. Không cấp token theo thói quen cho mọi container khi không có nhu cầu.

Các container trong cùng Pod chia sẻ danh tính ServiceAccount của Pod. Nếu chỉ một container cần token, có thể dùng projected volume và chỉ mount volume đó vào container cần truy cập API hoặc dịch vụ ngoài. Cách này giảm số container có thể đọc credential, dù các container trong cùng Pod vẫn cần được xem xét trong cùng ranh giới tin cậy.

## 3. ServiceAccount token: audience, thời hạn và rotation

### 3.1. Token được cấp như thế nào?

Kubernetes hiện đại sử dụng cơ chế TokenRequest và projected ServiceAccount token để cấp token có thời hạn và audience. Kubelet có thể yêu cầu token cho Pod và mount token dưới dạng projected volume. Token có thời điểm hết hạn; kubelet tự làm mới trước khi token hết hạn theo cơ chế của nền tảng.

Token mặc định được dùng để xác thực với Kubernetes API có audience mà API server chấp nhận. Token không phải một mật khẩu dùng chung vĩnh viễn cho toàn bộ cluster. Ứng dụng nên đọc token từ file được mount và sử dụng thư viện client có khả năng nhận token mới khi file được cập nhật.

Token được cấp theo cơ chế mới thường có thời hạn ngắn hơn và gắn với Pod/ServiceAccount context. Các token Secret dài hạn kiểu cũ vẫn có thể tồn tại trong một số cluster hoặc cấu hình tương thích, nhưng không nên tạo mới chỉ để tiện sử dụng lâu dài.

### 3.2. Audience giới hạn nơi token được chấp nhận

Audience là đối tượng hoặc dịch vụ mà token được phát hành để sử dụng. Dịch vụ xác thực cần kiểm tra claim aud cùng issuer và subject. Một token dành cho Kubernetes API không nên mặc định được chấp nhận bởi một dịch vụ bên ngoài.

Khi workload cần token cho một dịch vụ cụ thể, có thể yêu cầu projected token với audience tương ứng:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-uploader
  namespace: production
spec:
  serviceAccountName: report-uploader
  automountServiceAccountToken: false
  containers:
    - name: uploader
      image: example/report-uploader:1.0
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: sts.example.com
              expirationSeconds: 3600
~~~

Ví dụ này yêu cầu một token có audience sts.example.com và chỉ mount vào container uploader. Nó chưa tự cấp quyền đọc object storage. Hệ thống identity bên ngoài phải tin cậy issuer của cluster, xác minh subject/audience và ánh xạ workload sang principal hoặc role phù hợp. Cấu hình trust và exchange phụ thuộc nhà cung cấp.

Không gửi token đến một endpoint tùy ý. Nếu audience hoặc issuer không đúng, dịch vụ đích cần từ chối token. Đây là một lớp bảo vệ để token bị đánh cắp không thể dễ dàng dùng lại ở dịch vụ khác.

### 3.3. Rotation và cách ứng dụng đọc token

Projected token được làm mới theo thời hạn. Ứng dụng cần đọc lại nội dung file token thay vì chỉ đọc một lần lúc khởi động rồi giữ token cũ mãi trong memory. Thư viện Kubernetes client chính thức thường hỗ trợ cơ chế đọc token file; với client tự viết, cần xác minh cách thư viện xử lý file được cập nhật.

Không ghi token ra log, không đưa token vào image, không commit vào Git và không copy token vào ticket hoặc chat. Khi debug, kiểm tra đường dẫn mount, quyền đọc file và thời hạn token mà không in toàn bộ credential ra màn hình.

## 4. RBAC giới hạn quyền gọi Kubernetes API

ServiceAccount trả lời câu hỏi workload là ai. RBAC quyết định workload đó được thao tác những tài nguyên Kubernetes nào.

Các thành phần chính:

- **Role:** tập quyền trong một namespace.
- **RoleBinding:** gắn Role hoặc ClusterRole với user, group hoặc ServiceAccount trong một namespace.
- **ClusterRole:** tập quyền ở phạm vi cluster hoặc có thể được tham chiếu từ RoleBinding.
- **ClusterRoleBinding:** gắn ClusterRole ở phạm vi toàn cluster.

Ví dụ ứng dụng chỉ cần đọc Pod trong namespace production:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-pod-reader
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
~~~

RoleBinding trên cấp quyền đọc Pod trong namespace production cho ServiceAccount orders-api. Nó không cấp quyền đọc Pod ở namespace khác, cũng không cấp quyền sửa Deployment, tạo Secret hoặc đọc mọi tài nguyên cluster.

Nếu ứng dụng không cần gọi Kubernetes API, không tạo Role/RoleBinding cho nó. Một danh tính không có quyền bổ sung sẽ giảm tác động khi token bị lộ.

### 4.1. Chỉ cấp đúng resource và verb

RBAC rule gồm API group, resource, verb và có thể có resourceNames. Một số verb thường gặp:

| Verb | Ý nghĩa |
|---|---|
| get | Đọc một object cụ thể. |
| list | Liệt kê object. |
| watch | Theo dõi thay đổi. |
| create | Tạo object. |
| update | Cập nhật object. |
| patch | Sửa một phần object. |
| delete | Xóa object. |

Tránh dùng wildcard resources hoặc verbs nếu workload chỉ cần một số thao tác cụ thể. Đặc biệt, quyền đọc Secret có thể làm lộ credential của nhiều workload trong namespace. Không cấp quyền create pods, exec, attach hoặc impersonate nếu ứng dụng không có yêu cầu rõ ràng và được kiểm soát.

RoleBinding có thể tham chiếu ClusterRole nhưng vẫn giới hạn việc cấp quyền trong namespace của RoleBinding. ClusterRoleBinding mới cấp quyền theo phạm vi cluster. Không dùng ClusterRoleBinding cho ứng dụng chỉ cần đọc một số tài nguyên trong một namespace.

### 4.2. RBAC không thay thế authorization ở tầng ứng dụng

RBAC kiểm soát thao tác với Kubernetes API. Nó không tự quyết định người dùng cuối có được xem một hóa đơn, sửa một đơn hàng hoặc truy cập một bản ghi database hay không.

Ví dụ, orders-api có quyền đọc Pod không có nghĩa mọi người dùng gọi orders-api được phép đọc Pod. Ứng dụng vẫn cần xác thực client và kiểm tra quyền nghiệp vụ. Tương tự, database có user/role riêng và policy riêng; quyền RBAC không tự chuyển thành quyền SQL.

## 5. Gọi dịch vụ ngoài bằng workload identity

Một workload có thể cần truy cập object storage, cloud API, secret manager, message broker hoặc dịch vụ SaaS. Kubernetes ServiceAccount token chỉ có ý nghĩa với dịch vụ ngoài nếu dịch vụ đó được cấu hình tin cậy issuer và claim tương ứng, hoặc có một cơ chế chuyển đổi credential.

### 5.1. Workload identity federation

Mô hình thường gặp:

1. Pod chạy với ServiceAccount riêng.
2. Kubelet mount một OIDC ServiceAccount token có audience phù hợp.
3. Workload gửi token đến Security Token Service (STS) hoặc endpoint federation của nhà cung cấp.
4. Nhà cung cấp xác minh chữ ký, issuer, audience và subject.
5. Policy ánh xạ subject của ServiceAccount sang cloud principal hoặc role.
6. Workload nhận credential ngắn hạn để gọi API ngoài.

~~~mermaid
sequenceDiagram
    participant W as Workload Pod
    participant K as Kubernetes issuer
    participant S as Cloud STS / Federation
    participant A as External API
    W->>K: Yêu cầu projected ServiceAccount token
    K-->>W: OIDC token có audience
    W->>S: Đổi token lấy credential
    S->>S: Kiểm tra issuer, subject, audience và policy
    S-->>W: Credential ngắn hạn
    W->>A: Gọi API với credential
    A-->>W: Kiểm tra quyền và trả kết quả
~~~

Điểm quan trọng là workload không cần giữ một access key dài hạn trong image hoặc manifest. Credential được cấp theo danh tính Pod/ServiceAccount và có thời hạn ngắn. Khi Pod hoặc binding bị thu hồi, hệ thống có thể ngừng cấp credential mới theo policy và thời hạn token.

Các nền tảng cloud có cách triển khai khác nhau, ví dụ ánh xạ Kubernetes ServiceAccount sang IAM role/service account hoặc dùng workload identity federation. Cần cấu hình đúng OIDC issuer, audience, subject condition, role binding và policy của tài nguyên đích. Chỉ tạo ServiceAccount trong cluster chưa đủ để được cloud provider tin cậy.

### 5.2. Ràng buộc subject thật chặt

Subject của ServiceAccount thường có dạng:

~~~text
system:serviceaccount:<namespace>:<service-account-name>
~~~

Trust policy nên giới hạn đúng issuer, audience và subject. Nếu policy cho phép mọi ServiceAccount trong cluster hoặc mọi subject từ một issuer, workload không liên quan có thể đổi token lấy credential ngoài.

Nên tách danh tính theo ứng dụng và môi trường, ví dụ:

- production/orders-api chỉ được đọc bucket orders-prod.
- production/report-uploader chỉ được ghi prefix reports/.
- staging/orders-api chỉ truy cập tài nguyên staging.
- Job chạy migration có quyền riêng, chỉ tồn tại trong thời gian thực hiện công việc.

Không dùng chung một cloud role rộng cho mọi Pod trong cluster. Nếu nhiều workload dùng cùng danh tính, audit log khó xác định workload nào thực hiện hành động và việc thu hồi quyền cho một ứng dụng có thể ảnh hưởng các ứng dụng khác.

### 5.3. Ví dụ các kiểu tích hợp

| Mô hình | Cách hoạt động | Điểm cần kiểm tra |
|---|---|---|
| OIDC federation với cloud STS | Đổi ServiceAccount token thành credential ngắn hạn. | Issuer, audience, subject, trust policy và IAM permission. |
| Workload identity do nền tảng cloud cung cấp | Nền tảng ánh xạ ServiceAccount sang cloud principal. | Annotation/binding theo nhà cung cấp, node pool và policy. |
| Secret manager cấp credential | Agent hoặc CSI provider lấy secret theo danh tính workload. | Quyền truy cập secret path, rotation và cache. |
| Credential tĩnh trong Secret | Pod đọc credential do quản trị viên cấp. | Encryption at rest, RBAC, rotation, phạm vi quyền và tránh lộ log. |
| mTLS giữa workload | Workload dùng certificate để chứng minh danh tính với service mesh hoặc server. | Trust bundle, certificate rotation, SAN identity và authorization policy. |

mTLS xác thực hai đầu kết nối ở tầng TLS. Nó có thể bổ sung danh tính dịch vụ và mã hóa đường truyền, nhưng vẫn cần policy xác định workload nào được gọi API nào. TLS thành công không đồng nghĩa request được phép thực hiện nghiệp vụ.

## 6. Khi chưa có federation: quản lý credential an toàn

Không phải hệ thống ngoài nào cũng hỗ trợ OIDC federation hoặc workload identity. Khi buộc phải dùng credential, hãy lấy credential từ một nguồn quản lý bí mật và giảm thời gian/phạm vi sử dụng.

Kubernetes Secret có thể cung cấp dữ liệu nhạy cảm cho Pod qua volume hoặc environment variable. Tuy nhiên, Secret không tự động có nghĩa dữ liệu đã được mã hóa trong mọi cluster. Cần xem encryption at rest của API datastore, RBAC, quyền truy cập node, audit và quy trình backup.

Ví dụ mount Secret thành file:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: partner-client
  namespace: production
spec:
  serviceAccountName: partner-client
  containers:
    - name: client
      image: example/partner-client:1.0
      volumeMounts:
        - name: partner-credential
          mountPath: /var/run/partner
          readOnly: true
  volumes:
    - name: partner-credential
      secret:
        secretName: partner-api-credential
        defaultMode: 0400
~~~

Ứng dụng đọc credential từ file dưới /var/run/partner. Không đưa giá trị credential trực tiếp vào YAML được commit lên Git, Dockerfile, command line hoặc log. Nếu dùng environment variable, cần lưu ý giá trị có thể bị lộ qua crash dump, debug output hoặc công cụ quan sát có quyền đọc process environment.

Secret nên được cấp quyền đọc cho đúng ServiceAccount và đúng namespace. Với yêu cầu rotation, cần biết ứng dụng có đọc lại file khi Secret volume được cập nhật hay phải restart/reload Pod. Nếu secret được inject qua environment variable, Pod thường cần được tạo lại để nhận giá trị mới.

Một secret manager ngoài cluster hoặc CSI Secrets Store provider có thể giúp tránh lưu credential dài hạn trực tiếp trong Kubernetes Secret, tùy kiến trúc. Dù chọn cách nào, cần kiểm tra cơ chế cache, rotation, revocation và hành vi khi secret manager không truy cập được.

## 7. Quyền truy cập phải theo nguyên tắc least privilege

Least privilege nghĩa là danh tính chỉ có những quyền cần thiết để hoàn thành nhiệm vụ hiện tại. Một số nguyên tắc thực hành:

1. Tạo ServiceAccount riêng cho mỗi ứng dụng hoặc nhóm workload có cùng ranh giới tin cậy.
2. Tắt automount token khi workload không cần gọi Kubernetes API hoặc không cần token projected.
3. Cấp Role trong namespace thay vì ClusterRoleBinding nếu quyền chỉ cần trong namespace.
4. Chỉ cấp đúng resource và verb; tránh wildcard.
5. Không cấp quyền đọc Secret rộng cho ứng dụng chỉ cần đọc Pod.
6. Tách quyền đọc và ghi nếu workload có vai trò khác nhau.
7. Dùng cloud role riêng cho từng workload và môi trường.
8. Ưu tiên credential ngắn hạn, có rotation tự động.
9. Kiểm tra audit log để biết danh tính nào đã thực hiện hành động.
10. Có quy trình thu hồi quyền khi workload, namespace hoặc ứng dụng không còn được sử dụng.

Namespace giúp nhóm và giới hạn một số tài nguyên, nhưng không nên coi namespace là ranh giới bảo mật duy nhất. Cần kết hợp RBAC, NetworkPolicy, admission policy, node isolation khi cần, quản lý secret và policy ở dịch vụ đích.

## 8. Vòng đời danh tính khi rollout, scale và thay Pod

Danh tính workload cần tiếp tục đúng khi controller tạo Pod mới:

- Deployment tạo Pod từ cùng Pod template; Pod mới thường dùng cùng ServiceAccount đã khai báo.
- StatefulSet tạo Pod theo ordinal; mỗi Pod có thể dùng cùng ServiceAccount của StatefulSet hoặc được thiết kế tách danh tính theo workload nếu kiến trúc yêu cầu.
- Job/CronJob tạo Pod theo template; nên cấp danh tính riêng cho tác vụ batch và giới hạn thời gian tồn tại.
- HPA tăng replica; mọi Pod mới thường dùng cùng ServiceAccount, vì vậy số lượng client có credential cũng tăng.
- Rollout có thể chạy Pod cũ và mới song song; cả hai phiên bản có thể cùng sử dụng danh tính trong thời gian chuyển tiếp.

Nếu ServiceAccount được cấp quyền rộng, scale từ 2 lên 20 replica cũng nhân số tiến trình có khả năng dùng quyền đó. Nếu credential ngoài có giới hạn số kết nối hoặc rate limit theo principal, cần tính đến tác động của việc tăng replica.

Khi thay đổi quyền, RoleBinding mới có thể có hiệu lực cho mọi Pod dùng ServiceAccount đó. Không cần tạo lại Pod chỉ để RBAC thay đổi, nhưng ứng dụng có thể cần khởi động lại nếu token hoặc credential được cấp theo một cách riêng. Khi thay ServiceAccount trong Pod template, Deployment sẽ rollout Pod mới.

Khi thu hồi danh tính, cần xử lý cả các lớp:

- Xóa hoặc thu hẹp RoleBinding/ClusterRoleBinding.
- Thu hồi hoặc cập nhật trust binding phía cloud/provider.
- Vô hiệu hóa credential tĩnh hoặc secret đã cấp.
- Xóa workload cũ và kiểm tra Pod còn tồn tại.
- Chờ credential ngắn hạn hết hạn hoặc dùng cơ chế revocation của nhà cung cấp.
- Kiểm tra audit log sau thay đổi.

Xóa ServiceAccount không phải lúc nào cũng lập tức vô hiệu hóa mọi credential đã phát hành hoặc mọi session đang hoạt động. Token có thể còn hợp lệ cho đến khi hết hạn hoặc bị issuer/resource server từ chối theo cơ chế cụ thể. Vì vậy, thu hồi phải bao gồm policy ở dịch vụ đích và thời hạn credential.

## 9. Ví dụ tổng thể: API đọc trạng thái Kubernetes và ghi báo cáo ra object storage

Giả sử một workload report-uploader cần hai quyền khác nhau:

- Đọc danh sách Pod trong namespace reports để lấy thông tin trạng thái.
- Ghi file báo cáo vào một bucket bên ngoài.

Không nên dùng một credential chung cho cả hai mục tiêu. Có thể tách:

- ServiceAccount riêng cho report-uploader.
- Role/RoleBinding chỉ cho phép get/list/watch Pods trong namespace reports.
- Workload identity federation ánh xạ ServiceAccount sang cloud role chỉ được ghi vào bucket/prefix reports/.
- Token cho Kubernetes API và token dùng cho STS có audience khác nhau.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-uploader
  namespace: reports
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-pod-reader
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-uploader-pod-reader
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-uploader
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: report-pod-reader
---
apiVersion: v1
kind: Pod
metadata:
  name: report-uploader
  namespace: reports
spec:
  serviceAccountName: report-uploader
  automountServiceAccountToken: false
  containers:
    - name: uploader
      image: example/report-uploader:1.0
      volumeMounts:
        - name: k8s-api-token
          mountPath: /var/run/k8s-api-identity
          readOnly: true
        - name: external-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: k8s-api-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: https://kubernetes.default.svc
              expirationSeconds: 3600
    - name: external-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: sts.example.com
              expirationSeconds: 3600
~~~

Đây là cấu hình minh họa. Audience của Kubernetes API phải khớp audience mà API server chấp nhận trong cluster; endpoint STS và trust policy phải được cấu hình riêng. Volume API token được mount tại đường dẫn riêng nên ứng dụng cần cấu hình Kubernetes client đọc token từ **/var/run/k8s-api-identity/token** và cung cấp API server endpoint cùng CA bundle tin cậy theo cấu hình cluster. Khi token được làm mới, client phải đọc lại file. Phần external identity cần đổi token qua STS theo giao thức nhà cung cấp, sau đó dùng credential ngắn hạn để ghi object.

Nếu workload không cần gọi Kubernetes API, bỏ Role/RoleBinding và volume token dành cho API; chỉ giữ danh tính cần thiết cho object storage. Không cấp quyền rộng hơn chỉ vì ứng dụng có thể cần trong tương lai.

## 10. Chẩn đoán lỗi authentication và authorization

Khi một request bị từ chối, hãy phân loại lỗi trước khi sửa quyền.

| Triệu chứng | Lớp có thể gặp lỗi | Cách kiểm tra |
|---|---|---|
| HTTP 401 từ Kubernetes API | Token thiếu, hết hạn, sai audience, issuer không được tin cậy hoặc token không hợp lệ. | Kiểm tra ServiceAccount, projected token volume, thời hạn, audience và API server authentication config. |
| HTTP 403 từ Kubernetes API | Authentication thành công nhưng RBAC không cấp quyền hoặc admission policy từ chối. | Kiểm tra Role/RoleBinding, verb, resource, namespace và policy. |
| Cloud STS từ chối token | Issuer, audience, subject hoặc trust condition không khớp. | Đối chiếu OIDC issuer, claim aud/sub và binding phía provider. |
| External API trả 403 | Credential hợp lệ nhưng IAM/resource policy không cho phép thao tác. | Kiểm tra principal, role, resource scope và policy của dịch vụ đích. |
| Token file không tồn tại | Token automount bị tắt hoặc projected volume/mount path sai. | Kiểm tra Pod spec, volume và volumeMount. |
| Token hết hạn trong ứng dụng chạy lâu | Ứng dụng chỉ đọc token một lần hoặc không xử lý rotation. | Kiểm tra client library và cơ chế reread token file. |
| Một số Pod gọi được, Pod khác bị từ chối | Replica dùng ServiceAccount, namespace, image hoặc cấu hình khác nhau. | So sánh Pod template, owner, token audience và metadata. |
| Network timeout trước khi nhận 401/403 | Lỗi mạng, DNS, route, policy hoặc endpoint. | Kiểm tra DNS, Service, NetworkPolicy, TLS và kết nối trước khi điều tra RBAC. |

### 10.1. Kiểm tra quyền Kubernetes bằng kubectl auth can-i

Ví dụ kiểm tra ServiceAccount có được đọc Pod trong namespace reports không:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:reports:report-uploader \
  -n reports
~~~

Kiểm tra một hành động khác:

~~~bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:reports:report-uploader \
  -n reports
~~~

Kết quả no là dấu hiệu RBAC không cấp quyền cho hành động được kiểm tra. Kết quả yes cho biết authorizer cho phép theo cấu hình hiện tại; nó không chứng minh token trong Pod đang hợp lệ hoặc network path hoạt động. Người chạy lệnh impersonation cần có quyền impersonate subject tương ứng.

### 10.2. Xem ServiceAccount và RoleBinding

~~~bash
kubectl get serviceaccount report-uploader -n reports -o yaml
kubectl get role,rolebinding -n reports
kubectl describe rolebinding report-uploader-pod-reader -n reports
kubectl get pod report-uploader -n reports -o yaml
~~~

Kiểm tra serviceAccountName, automountServiceAccountToken, projected volumes, mount path và audience. Không dùng lệnh cat token hoặc in JWT ra log để chẩn đoán. Nếu cần kiểm tra claim, dùng công cụ nội bộ an toàn chỉ hiển thị issuer, subject, audience và expiration; không chia sẻ giá trị token.

### 10.3. Phân biệt RBAC với NetworkPolicy

RBAC kiểm soát thao tác với Kubernetes API sau khi request được xác thực. NetworkPolicy kiểm soát luồng mạng giữa Pod theo khả năng CNI. Một policy cho phép TCP đến API server không cấp quyền đọc Pod; một RoleBinding cho phép đọc Pod cũng không mở đường mạng nếu egress bị chặn.

Khi request timeout, điều tra DNS, route, CNI, firewall và NetworkPolicy. Khi API trả 401, điều tra credential. Khi trả 403, điều tra authorization hoặc policy của dịch vụ đích. Không giải quyết lỗi 403 bằng cách mở rộng NetworkPolicy; hai cơ chế này kiểm soát hai lớp khác nhau.

## 11. Audit và theo dõi việc sử dụng danh tính

Audit log giúp trả lời danh tính nào đã gọi API, hành động gì, trên tài nguyên nào và kết quả ra sao. Với Kubernetes API, audit event có thể ghi user.username, user.groups, verb, objectRef, sourceIPs và responseStatus tùy audit policy.

Đối với cloud API hoặc dịch vụ ngoài, bật audit ở hệ thống đích để liên kết principal, role/session, resource và action. Nếu mọi workload dùng chung một cloud role, khó xác định Pod hoặc ứng dụng nào tạo hành động. Danh tính riêng giúp truy vết và thu hồi chính xác hơn.

Không đưa credential vào log. Có thể ghi request ID, workload name, namespace, service account name, cloud principal/session ID và kết quả authorization mà không ghi token hoặc secret. Khi cần correlation giữa Kubernetes và cloud audit, lưu metadata không nhạy cảm để liên kết Pod/ServiceAccount với principal được cấp.

## 12. Những hiểu lầm thường gặp

- **“Pod chạy trong cluster thì tự có quyền truy cập mọi API.”** Pod có thể có ServiceAccount token nhưng chỉ được phép làm những gì RBAC hoặc policy cấp.
- **“ServiceAccount là danh tính cho mọi dịch vụ ngoài.”** ServiceAccount là danh tính Kubernetes; dịch vụ ngoài phải tin cậy issuer hoặc nhận credential qua cơ chế federation/secret riêng.
- **“Token có chữ ký hợp lệ thì dịch vụ nào cũng chấp nhận.”** Dịch vụ cần xác minh issuer, audience, subject và trust policy.
- **“RBAC cấp quyền cho người dùng cuối của ứng dụng.”** RBAC kiểm soát Kubernetes API; authorization nghiệp vụ vẫn do ứng dụng và dịch vụ dữ liệu thực hiện.
- **“Tắt automount token làm Pod không chạy được.”** Workload không gọi Kubernetes API thường không cần token tự động mount; cần giữ token chỉ khi có nhu cầu xác thực.
- **“Xóa ServiceAccount lập tức thu hồi mọi credential.”** Token hoặc session đã cấp có thể còn hiệu lực theo thời hạn và cơ chế kiểm tra của dịch vụ đích.
- **“Secret trong Kubernetes luôn được mã hóa.”** Cần xác minh encryption at rest, RBAC, audit và quyền truy cập node.
- **“NetworkPolicy cho phép kết nối nghĩa là đã có quyền.”** NetworkPolicy chỉ kiểm soát luồng mạng; authentication và authorization vẫn được kiểm tra riêng.
- **“Tăng replica không ảnh hưởng hệ thống identity.”** Nhiều Pod hơn có thể tạo nhiều client, token exchange và connection hơn; cần tính quota/rate limit của provider.
- **“Một RoleBinding rộng sẽ tiện cho mọi ứng dụng.”** Quyền dùng chung làm tăng blast radius và khiến audit khó xác định nguồn hành động.

## 13. Câu hỏi tự kiểm tra

1. Authentication và authorization khác nhau như thế nào trong một request đến Kubernetes API?
2. Vì sao nên tạo ServiceAccount riêng cho workload thay vì dùng default cho mọi ứng dụng?
3. Audience của ServiceAccount token giới hạn việc sử dụng token ra sao?
4. Vì sao projected token cần được làm mới và ứng dụng cần đọc lại file token?
5. Role/RoleBinding khác ClusterRole/ClusterRoleBinding ở phạm vi cấp quyền như thế nào?
6. RBAC có kiểm soát quyền đọc object trong database hoặc bucket bên ngoài không?
7. Workload identity federation đổi OIDC token thành credential ngắn hạn qua những bước nào?
8. Vì sao trust policy phải ràng buộc issuer, audience và subject?
9. Khi nào cần dùng Secret hoặc secret manager thay cho federation, và cần kiểm soát rotation ra sao?
10. Phân biệt lỗi 401, 403 và network timeout bằng những bằng chứng nào?
11. Vì sao xóa ServiceAccount chưa chắc đã thu hồi ngay mọi session hoặc credential đã phát hành?
12. Khi HPA tăng replica, cần đánh giá thêm những giới hạn nào ở hệ thống identity bên ngoài?

Quản lý danh tính workload bắt đầu bằng việc xác định ứng dụng là ai, cần gọi dịch vụ nào và hành động nào thực sự cần thiết. ServiceAccount và token cung cấp danh tính cho Kubernetes; RBAC giới hạn quyền với API server; workload identity federation hoặc secret manager cung cấp credential cho dịch vụ ngoài; audit và rotation kiểm soát vòng đời truy cập. Khi tách rõ các lớp này, đội ngũ có thể cấp quyền tối thiểu, giảm credential dài hạn và điều tra chính xác lỗi xác thực hoặc phân quyền.

