# Áp dụng NetworkPolicy, TLS và giới hạn truy cập các thành phần

Argo CD giữ kết nối tới Git, dữ liệu manifest/cache và quyền thao tác nhiều cluster. Vì vậy, bảo vệ một hostname HTTPS của giao diện chưa đủ: cần giới hạn ai kết nối trực tiếp tới repo-server, Redis, metrics và các endpoint điều khiển, đồng thời xác thực đúng đối tác trên các kết nối được phép.

Bài này xây dựng ma trận kết nối, áp dụng NetworkPolicy theo phạm vi nhỏ, kiểm tra TLS và giới hạn đường truy cập vào từng thành phần. Phần thực hành dùng một Argo CD lab độc lập; các thay đổi vào lớp mạng/PKI của nền tảng phải qua nguồn cấu hình đang sở hữu chúng.

## 1. Ba lớp kiểm soát có trách nhiệm khác nhau

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| NetworkPolicy, firewall và routing | Luồng nào tới được socket nào? | Workload tenant không kết nối trực tiếp Redis |
| TLS và trust | Kết nối có mã hóa và xác thực đúng endpoint không? | Client repo-server kiểm tra CA và SAN, không chỉ bật TLS |
| Authentication, RBAC và policy ứng dụng | Danh tính đã tới API được làm gì? | Người xem ứng dụng không được sync/sửa app ngoài phạm vi |

Cho phép TCP không cấp quyền Argo CD. TLS không tự giới hạn namespace/pod nào được kết nối. RBAC của Argo CD cũng không bảo vệ Redis hoặc API nội bộ nếu một tiến trình khác truy cập trực tiếp chúng mà không đi qua argocd-server.

Mục tiêu thực tế là có đường đi được kiểm soát cho từng nghiệp vụ: UI/CLI, đối soát, render, đăng nhập, webhook và quan sát. Cần kiểm tra cả luồng được phép lẫn luồng bị chặn; “mọi Pod Ready” chưa chứng minh đã thu hẹp truy cập.

## 2. Vẽ luồng trước khi viết policy

```mermaid
flowchart LR
    U[Người dùng và CLI] --> G[Gateway hoặc Ingress được quản lý]
    G --> S[argocd-server]
    S --> R[argocd-repo-server]
    C[application-controller] --> R
    AS[ApplicationSet / Notifications khi cần] --> R
    S --> D[Dex hoặc IdP theo cấu hình]
    R --> Git[Git Helm OCI và dependency được phép]
    S --> Cache[Redis]
    C --> Cache
    R --> Cache
    C --> K[Kubernetes API các cluster đích]
    S --> K
    M[Monitoring được phép] --> Metrics[Metrics của từng thành phần]
```

Sơ đồ mô tả các nhóm luồng thường gặp, không thay thế inventory của bản cài. Có hệ thống không dùng Dex, có HA Redis/proxy, CMP sidecar, ApplicationSet generator gọi SCM hoặc notification gọi dịch vụ ngoài. Service mesh, proxy, DNS và external identity cũng làm ma trận thay đổi.

Một bảng để điền từ cấu hình thực:

| Nguồn | Đích | Cổng thường gặp ở Pod/endpoint | Bằng chứng chức năng |
| --- | --- | --- | --- |
| Gateway được quản lý | argocd-server | TCP 8080 ở Pod theo manifest phổ biến | UI và CLI qua hostname hợp lệ |
| Server/controller và client được cấu hình | repo-server | TCP 8081 | Render/refresh từ repository đã biết |
| Server, controller, repo-server | Redis đơn instance | TCP 6379 | Cache/kết nối phục vụ hoạt động bình thường |
| Monitoring | Metrics từng component | Ví dụ server 8083, repo-server 8084, controller 8082 | Scrape đúng target; tenant bị chặn |
| Server | Dex khi dùng | Theo endpoint thực, thường 5556/5557 | Đăng nhập và callback hoạt động |
| Repo-server | Git/Helm/OCI/dependency | Theo transport, chẳng hạn HTTPS 443 hoặc SSH 22 | Fetch/render không dựa vào cache cũ |
| Server/controller và component cần thiết | Kubernetes API | Theo endpoint, thường 443/6443 | List/watch/đối soát cluster đúng quyền |
| Component cần resolve | DNS thực tế | UDP và TCP 53 hoặc cấu hình NodeLocal | Resolve service và endpoint được phép |
| Generator/notification/SSO | SCM, webhook, IdP | Theo provider và proxy thực | Từng tích hợp đã bật được kiểm tra |

Cổng là đầu vào cần xác minh, không phải danh sách mở mọi cổng cho mọi Pod. Service 443 của argocd-server có thể chuyển tới targetPort 8080; policy ở Pod phải khớp cách CNI xử lý đích đó. HA Redis/Sentinel, tên service và labels của Helm chart có thể khác bản manifest đơn instance.

Tham khảo [manifest cài đặt chính thức](https://github.com/argoproj/argo-cd/blob/stable/manifests/install.yaml) của release đang dùng, rồi đối chiếu live Services/EndpointSlices/Pod labels. Pin release trong nguồn nền tảng; URL stable thay đổi theo thời gian.

## 3. Ngữ nghĩa NetworkPolicy dễ gây nhầm

### 3.1. Policy cộng quyền cho phép, không có thứ tự deny thắng

NetworkPolicy namespaced chọn Pod bằng selector. Khi một hướng bị isolate, tập kết nối được phép là hợp của các rule cho phép từ mọi policy áp vào Pod theo hướng đó. Thêm một policy “chỉ cho gateway” không thu hẹp policy khác đang có `ingress: - {}`.

Ví dụ, policy mới không chặn được luồng đang được policy cũ allow-all mở. Muốn thu hẹp phải sửa/loại rule rộng qua đúng nguồn sở hữu, rồi kiểm tra tập policy hiệu lực. Không xóa tất cả policy trong namespace để “bắt đầu lại”. Xem [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

`podSelector: {}` trong `spec` chọn mọi Pod của namespace. Nó không chọn toàn cluster. `policyTypes: [Ingress]` không tự hạn chế egress; nếu chỉ làm ingress, repo-server vẫn có thể đi ra ngoài theo các rule egress hiện có hoặc trạng thái không isolate.

### 3.2. Selector cùng một peer là AND, nhiều peer là OR

Để chỉ cho một nhóm Pod trong một namespace cụ thể:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: edge-lab
    podSelector:
      matchLabels:
        learning.example.com/role: argocd-gateway
```

NamespaceSelector và podSelector ở cùng một phần tử peer. Nếu tách chúng thành hai phần tử `-`, kết quả mở rộng thành hai tập nguồn riêng.

Một podSelector peer không có namespaceSelector chỉ chọn Pod cùng namespace với policy. NamespaceSelector rỗng có thể mở tới mọi namespace. Quản lý ai được tạo Pod/sửa labels hoặc namespace labels là phần của ranh giới tin cậy; label không phải chứng thư mật mã của một tiến trình.

### 3.3. Phải có CNI thực thi và kiểm tra đường dữ liệu thật

API chấp nhận NetworkPolicy chưa chứng minh dataplane thực thi. Xác nhận CNI/chế độ cài hỗ trợ policy, và thử một kết nối trước/sau từ Pod chưa được phép. Nếu denied test vẫn đi qua, kiểm tra rule cộng gộp, labels và CNI trước khi tuyên bố policy thành công.

Nếu cả nguồn và đích bị isolate, egress nguồn và ingress đích đều phải cho phép. Có kết nối TCP không cần hai rule “trả lời” đối xứng như hai kết nối mới độc lập; nhưng ứng dụng mở thêm connection/callback vẫn cần ma trận riêng.

### 3.4. Những việc NetworkPolicy chuẩn không cung cấp

| Yêu cầu | Điểm cần thêm ngoài YAML NetworkPolicy chuẩn |
| --- | --- |
| Cho phép đúng FQDN Git thay vì mọi IP HTTPS | Egress proxy/firewall hoặc khả năng FQDN của CNI đã được xác nhận |
| Giới hạn URL `/api/webhook` nhưng chặn phần còn lại | Gateway/Ingress/L7 policy phù hợp |
| Nhận diện người dùng Argo CD | Authentication/RBAC và audit |
| Xác thực certificate của repo-server | TLS trust/SAN hoặc mTLS nếu thiết kế yêu cầu |
| Chặn mọi đường host/admin/port-forward | RBAC, node/network isolation và cơ chế nền tảng tương ứng |

NAT, Service implementation và hostNetwork có thể làm IP quan sát khác IP dự đoán. NodeLocal DNS có thể dùng IP node/link-local thay vì Pod CoreDNS. Không copy ipBlock của một môi trường rồi coi là ACL chính xác cho môi trường khác.

Không dùng truy cập qua `kubectl port-forward` làm bằng chứng tenant Pod bị NetworkPolicy chặn hay cho phép: đó là đường quản trị qua Kubernetes API, khác đường Pod-to-Pod bình thường. Quyền tạo port-forward/exec phải được kiểm soát riêng.

## 4. TLS theo từng chặng, không chỉ ở trình duyệt

### 4.1. Người dùng tới Gateway và argocd-server

Chọn một mô hình rồi ghi rõ chỗ kết thúc TLS:

| Mô hình | Chặng được bảo vệ | Việc cần xác nhận |
| --- | --- | --- |
| TLS passthrough | Client kết nối TLS tới argocd-server qua gateway | Server có cert cho hostname ngoài; gateway hỗ trợ luồng HTTP/gRPC cần dùng |
| Terminate rồi TLS lại backend | Client–gateway và gateway–server đều TLS | Gateway xác thực backend CA/SAN đúng, không chỉ dùng HTTPS mà bỏ verify |
| Terminate rồi HTTP backend | TLS kết thúc ở gateway | Chặng sau plaintext phải được chấp nhận trong thiết kế và giới hạn mạng phù hợp |

Không coi annotation `backend-protocol: HTTPS` là bằng chứng gateway xác thực certificate backend. Cấu hình controller-specific khác nhau; dùng tài liệu đúng Gateway/Ingress đang được nền tảng hỗ trợ. Argo CD phục vụ UI và API gRPC, nên phải kiểm tra CLI lẫn UI; gRPC-web chỉ dùng khi proxy yêu cầu và đã được thiết kế. Xem [Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/).

Ở server, `--insecure` vô hiệu TLS. Ở CLI, một tùy chọn insecure có thể mang nghĩa bỏ xác minh certificate. Cùng chữ không đồng nghĩa cùng tác dụng. Đừng thêm một tùy chọn insecure để làm hết lỗi x509 mà chưa sửa hostname/trust/chain.

### 4.2. Certificate và trust của endpoint

Certificate cần chain tin cậy, SAN đúng tên client dùng, thời hạn phù hợp và private key được bảo vệ. CA certificate công khai không phải private key; trust store đúng không có nghĩa mọi client được dùng private key server.

argocd-server hỗ trợ certificate qua Secret `argocd-server-tls`; đừng sửa cả Secret cấu hình tài khoản/credential của Argo CD để thay một cặp TLS key. Việc quản lý key có thể dùng cert-manager/secret mechanism của nền tảng, với ownership và rotation rõ ràng.

Repo-server và Dex có endpoint/certificate riêng. TLS đang bật có thể vẫn không xác thực certificate ở một số kết nối nội bộ mặc định; phải kiểm tra cấu hình client. Tài liệu hiện phân biệt CA path tường minh cho repo-server với các cờ strict-TLS cũ. Xem [TLS configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/) theo release.

### 4.3. Client repo-server phải tin đúng CA

Với bản hỗ trợ, các client repo-server có cờ CA path, chẳng hạn:

```text
argocd-server / application-controller / applicationset-controller:
  --repo-server-ca-cert-path=/duong-dan-ca-duoc-mount/ca.crt

notifications-controller:
  --argocd-repo-server-ca-cert-path=/duong-dan-ca-duoc-mount/ca.crt
```

Đây là yêu cầu cấu hình client, không phải lệnh chạy chung trên máy người học. File CA phải được mount ở đúng container và path; certificate server phải hợp SAN của service hostname thực. Kiểm tra tất cả client đang dùng, không chỉ server giao diện. Cờ/ConfigMap key khác theo phiên bản, đối chiếu command reference của [argocd-server](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-server/) và [application-controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-application-controller/).

Một triển khai có TLS mã hóa nhưng bỏ verify vẫn có rủi ro kết nối nhầm server. Một allowlist mạng hẹp giảm đường tới endpoint, nhưng không thay thế CA/SAN validation.

### 4.4. mTLS không tự tạo RBAC của API nội bộ

Nếu cần repo-server yêu cầu client certificate, kiểm tra tính năng mTLS của release và triển khai cả phía server lẫn mọi client. Giữ TLS một chiều và mTLS là hai yêu cầu riêng.

mTLS có thể chứng minh client giữ khóa được CA tin cậy cấp; nó không mặc nhiên phân quyền chi tiết theo từng component. Dùng chung client certificate còn làm danh tính của nhiều client giống nhau. Tài liệu [repo-server mTLS](https://argo-cd.readthedocs.io/en/stable/operator-manual/mtls/) mô tả giới hạn này và cấu hình certificate/key/CA paths.

Đừng bật mTLS trên repo-server trước khi chuẩn bị đủ client/trust rồi chữa downtime bằng mở mạng hoặc bỏ verify. Kế hoạch rotation phải gồm trust overlap, thời điểm reload/restart theo phiên bản và negative test với client không có cert.

### 4.5. Redis và kết nối ra ngoài là các chặng độc lập

HTTPS của giao diện không mã hóa traffic Redis. Kiểm tra transport/auth Redis thực tế, kể cả HA/Sentinel/proxy; cấu hình TLS phải khớp cả server và các client. Không gửi lệnh HTTP tới Redis để kiểm tra “HTTPS có chạy” vì đây không phải HTTP service.

Git HTTPS cần trust CA và hostname; Git SSH cần known_hosts được xác thực. Kết nối Kubernetes API cần CA/serverName/credential đúng. Đừng dùng một cert ngoài cho mọi chặng hoặc vô hiệu server verification cho toàn bộ repo/cluster để sửa một chứng chỉ lỗi. Xem [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/) về quản lý trust Git.

## 5. Giới hạn đường truy cập vào các thành phần

### 5.1. Chỉ public endpoint có chủ ý

Dùng ClusterIP cho repo-server/Redis/metrics và không gắn public LoadBalancer, NodePort hoặc public route vào chúng. Với argocd-server, giới hạn đường tới gateway/VPN/proxy được quản lý tùy mô hình tổ chức. ClusterIP không tự là tường lửa; Pod khác có thể tới service nếu policy/routes cho phép.

Bảo vệ metrics, health/profiling/debug theo phạm vi cần thiết. Có thể để monitoring đọc metrics mà không cho mọi workload tenant đọc cache/API nội bộ. Không dùng `namespaceSelector: {}` cho metrics theo thói quen khi yêu cầu là chỉ monitoring.

### 5.2. Webhook, SSO và tích hợp không đồng nghĩa mở cả mạng

Webhook Git cần đường nhận sự kiện và xác minh webhook theo cấu hình; dùng endpoint/gateway rule và secret phù hợp. Không mở toàn bộ UI/API và Redis ra ngoài chỉ để webhook tới được.

SSO có luồng trình duyệt redirect/callback và luồng back-channel từ server/Dex tới IdP. Một lần login mới sau khi siết egress có giá trị hơn một tab UI vẫn dùng session cũ. ApplicationSet/notification cũng cần test nghiệp vụ thực đang bật.

### 5.3. Quyền sửa cấu hình bảo mật thuộc miền nền tảng

Người có quyền sửa NetworkPolicy/Gateway, namespace labels, certificate Secret, Deployment sidecar hoặc identity của Argo CD có thể đổi ranh giới truy cập. Không trao các quyền ấy cho một workload tenant chỉ vì cùng dùng Argo CD.

Giữ manifest bảo vệ control plane ở nguồn nền tảng được review, AppProject/cluster RBAC giới hạn app thường không sửa chúng. Kiểm soát thêm exec, debug, port-forward, Secret read và quyền sửa Pod. Một Pod giả mạo label được allow là minh họa lý do label selector phải dựa trên namespace có quyền quản trị đáng tin cậy.

## 6. Triển khai theo phạm vi nhỏ và có đường phục hồi

Một kế hoạch phù hợp trước khi đổi mạng:

1. Inventory version, components, labels, Services/EndpointSlices, mọi NetworkPolicy chọn các Pod và các luồng cần giữ.
2. Xác nhận CNI thực thi; chuẩn bị kiểm tra dương/âm và quyền Kubernetes khôi phục độc lập với UI Argo CD.
3. Tạo allow rules cần thiết trong cấu hình đích, review tập hợp policy cuối cùng; xác định rõ rule rộng nào sẽ được sửa.
4. Áp dụng từng nhóm ingress hoặc egress, quan sát chức năng bằng kết nối mới và dữ liệu/revision mới.
5. Làm TLS/trust theo từng chặng riêng; không đổi cert, route, CNI và credential trong cùng một bước khó chẩn đoán.
6. Ghi lại kết quả và cập nhật nguồn cấu hình sở hữu, tránh controller khác áp lại policy/cert cũ.

NetworkPolicy không phải giao dịch nguyên tử trên mọi Pod. Khi rule thay đổi, connection cũ có thể có hành vi khác connection mới tùy dataplane. Kiểm tra kết nối mới và các replica/node liên quan sau khi policy có hiệu lực.

Không bắt đầu bằng default-deny egress toàn namespace control plane khi chưa biết DNS, Kubernetes API, IdP, Git/dependencies và proxy. Lab dưới chỉ isolate egress của repo-server với tập dependency nhỏ đã định; nó không tự hoàn thành egress policy cho mọi thành phần.

## 7. Lab: thu hẹp ingress và egress của một Argo CD riêng

### 7.1. Điều kiện của môi trường

Lab giả định nền tảng đã tạo một Argo CD độc lập trong namespace `argocd-net-lab`, có Redis đơn instance và labels theo manifest mẫu. Không áp các file dưới vào namespace Argo CD đang phục vụ nhóm khác.

| Thành phần | Hợp đồng lab |
| --- | --- |
| Kubernetes context | `gitops-lab` |
| Namespace Argo CD | `argocd-net-lab` |
| Gateway Pod | Namespace `edge-lab`, label `learning.example.com/role: argocd-gateway`, không hostNetwork |
| Monitoring | Namespace `monitoring-lab`, Pod label `learning.example.com/role: argocd-monitor` |
| Tenant thử kết nối bị chặn | Namespace riêng `tenant-net-lab` |
| DNS | CoreDNS Pod ở kube-system có label `k8s-app: kube-dns`, UDP/TCP 53 |
| Git lab được phép | Service `git-lab.git-lab.svc:443`, backend Pod label `app: git-backend` ở namespace git-lab, target TCP 8443 |
| Endpoint thử egress bị chặn | Service `git-denied.git-lab.svc:443`, backend khác label `app: git-denied`, target TCP 8443 |
| Hostname UI/CLI | `argocd.lab.example` qua gateway được quản lý |

Thay các tên/labels/port theo môi trường thật. Hợp đồng DNS ở bảng không áp dụng tự động cho NodeLocal DNS hoặc CNI khác. Hai endpoint Git thử nghiệm phải thực sự reachable từ network namespace repo-server trước khi siết egress; endpoint bị hỏng sẵn không thể làm negative test có ý nghĩa.

Repo-server trong lab chỉ cần DNS, Redis và Git lab. Repository không có Helm dependencies, Kustomize remote bases, Git submodules/LFS, OCI sources, CMP truy cập KMS hoặc tracing endpoint khác. Nếu có, thêm từng luồng cần thiết sau review; không mở mọi HTTPS để giữ một demo thiếu inventory.

Nền tảng đã chuẩn bị TLS/trust của Git, gateway và Argo CD; người học có đường Kubernetes quản trị để phục hồi, nguồn cấu hình/baseline đã pin và quyền chỉnh policy của riêng lab. Các namespace ngoài đã có source egress/destination ingress phù hợp cho luồng muốn kiểm tra. Không sửa policy dùng chung của chúng theo suy đoán.

### 7.2. Đọc inventory có phạm vi

```powershell
kubectl --context gitops-lab -n argocd-net-lab get pods --show-labels
kubectl --context gitops-lab -n argocd-net-lab get services -o wide
kubectl --context gitops-lab -n argocd-net-lab get endpointslices
kubectl --context gitops-lab -n argocd-net-lab get networkpolicies
kubectl --context gitops-lab -n argocd-net-lab get networkpolicies -o yaml
kubectl --context gitops-lab -n edge-lab get pods --show-labels
kubectl --context gitops-lab -n monitoring-lab get pods --show-labels
kubectl --context gitops-lab -n kube-system get pods -l k8s-app=kube-dns --show-labels
```

Đây là đọc cấu hình mạng, không xuất Secret. Ghi lại policy nào chọn server/repo-server/Redis, ai đang quản lý chúng và rule rộng nào sẽ được thay. Nếu còn một policy cho toàn namespace ingress/egress, phải xử lý nó trong cấu hình đích hoặc ghi rõ lab chưa có điều kiện kiểm chứng thu hẹp.

Đặc biệt, manifest upstream ở một số release có server ingress rộng và metrics cho nhiều namespace. Bài dùng đúng tên policy phổ biến bên dưới để minh họa **thay cấu hình đối tượng đang sở hữu trong lab**, không thêm một tên mới rồi mặc định rule cũ hết hiệu lực. Nếu bản cài có tên khác, lập patch tương ứng trong nguồn sở hữu thay vì tạo hai bộ policy chồng nhau.

## 8. Các policy đích của lab

Lưu các file sau trong overlay nền tảng của lab, review toàn bộ tập policy được render. Chúng chỉ thay ba ingress policy và thêm một egress policy cho repo-server; các thành phần khác giữ chính sách của nền tảng đã được kiểm tra.

### 8.1. Server chỉ nhận từ gateway và monitoring

`network/server-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-server-network-policy
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-server
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-lab
          podSelector:
            matchLabels:
              learning.example.com/role: argocd-gateway
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring-lab
          podSelector:
            matchLabels:
              learning.example.com/role: argocd-monitor
      ports:
        - protocol: TCP
          port: 8083
```

Rule đầu là gateway Pod được chọn trong edge-lab, không phải mọi Pod có label đó ở namespace bất kỳ. Rule metrics riêng không cho monitoring gọi UI/API qua 8080. Nếu gateway thật dùng hostNetwork hoặc source NAT làm mất Pod identity, YAML này chưa đúng hợp đồng; xác minh dataplane và thiết kế peer phù hợp trước apply.

Health probe của kubelet có hành vi mạng riêng; kiểm tra readiness/liveness của bản cài sau thay đổi. Không mở mọi nguồn vào 8080 chỉ vì một probe cần được điều chỉnh theo CNI.

### 8.2. Repo-server chỉ nhận client nội bộ đã liệt kê

`network/repo-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-repo-server-network-policy
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-repo-server
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchExpressions:
              - key: app.kubernetes.io/name
                operator: In
                values:
                  - argocd-server
                  - argocd-application-controller
                  - argocd-applicationset-controller
                  - argocd-notifications-controller
      ports:
        - protocol: TCP
          port: 8081
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring-lab
          podSelector:
            matchLabels:
              learning.example.com/role: argocd-monitor
      ports:
        - protocol: TCP
          port: 8084
```

Peer client ở đây chỉ chọn Pod cùng namespace với policy. Danh sách component phản ánh luồng client của lab; loại component không dùng hoặc bổ sung client thực sự cần theo cấu hình/release. Không mở toàn bộ namespace ứng dụng để giải quyết một generator/CMP thiếu kết nối.

### 8.3. Redis không nhận từ workload tenant

`network/redis-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-redis-network-policy
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-redis
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchExpressions:
              - key: app.kubernetes.io/name
                operator: In
                values:
                  - argocd-server
                  - argocd-repo-server
                  - argocd-application-controller
      ports:
        - protocol: TCP
          port: 6379
```

Đây là Redis đơn instance theo hợp đồng. Không áp vào HA Redis rồi bỏ qua proxy/Sentinel/health/metrics hoặc đích khác của client. Policy chỉ giới hạn mạng; auth/TLS của Redis vẫn phải được cấu hình/kiểm chứng riêng.

### 8.4. Repo-server chỉ đi tới DNS, Redis và Git lab

`network/repo-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-repo-server-egress
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-repo-server
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: argocd-redis
      ports:
        - protocol: TCP
          port: 6379
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: git-lab
          podSelector:
            matchLabels:
              app: git-backend
      ports:
        - protocol: TCP
          port: 8443
```

Git Service nhận 443 nhưng backend theo hợp đồng là 8443. Kiểm tra cách CNI thực thi Service translation; phép thử phải đi qua cùng hostname/service path repo-server sẽ dùng. Không thay bằng IP Pod tạm thời để có một phép thử pass không bền vững.

Policy này không tạo FQDN allowlist. Nó cho phép Pod backend được selector chọn trong namespace git-lab ở port đó; ai được sửa labels/triển khai backend là một phần quyền tin cậy. Với Git bên ngoài cluster, thiết kế egress proxy/CNI FQDN hoặc firewall được hỗ trợ, kiểm tra redirects/CDN/dependency và TLS trust, không dịch một hostname thành ipBlock tĩnh theo cảm tính.

## 9. Apply có kiểm soát và kiểm tra cấu hình hiệu lực

Chuẩn bị overlay/baseline có thể khôi phục trước. Nếu Git/controller đang sở hữu các policy này, thay ở nguồn ấy và đồng bộ theo quy trình; không đồng thời chạy một apply thủ công và để Git áp lại bản cũ.

Với lab seed do một người quản trị sở hữu, từng file có thể được kiểm tra schema rồi apply theo giai đoạn:

```powershell
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/server-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/repo-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/redis-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/repo-egress.yaml
```

Dry-run không chạy dataplane hoặc chứng minh CNI chặn được traffic. Xem diff với nguồn sở hữu; khi đúng, áp từng nhóm, kiểm tra sau mỗi bước:

```powershell
kubectl --context gitops-lab -n argocd-net-lab apply -f network/server-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply -f network/repo-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply -f network/redis-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply -f network/repo-egress.yaml
```

Các lệnh được tách để người vận hành dừng ở bước làm thay đổi hành vi ngoài ý định. Sau mỗi nhóm, đọc lại đối tượng và mọi policy khác đang chọn cùng Pod:

```powershell
kubectl --context gitops-lab -n argocd-net-lab describe networkpolicy argocd-server-network-policy
kubectl --context gitops-lab -n argocd-net-lab describe networkpolicy argocd-repo-server-network-policy
kubectl --context gitops-lab -n argocd-net-lab describe networkpolicy lab-repo-server-egress
kubectl --context gitops-lab -n argocd-net-lab get pods
```

Nếu một policy rộng khác còn hiệu lực, negative test có thể vẫn pass kết nối. Ghi đúng kết quả chưa thu hẹp thay vì tiếp tục thêm nhiều policy deny mang tên khác.

## 10. Kiểm tra mạng theo cặp dương/âm

### 10.1. Image và nguồn probe được chuẩn bị riêng

Dùng image chẩn đoán đã được nền tảng duyệt, ví dụ `registry.example.com/lab/netcheck:1.0.0`, có curl, nc, getent và `/bin/sh`, chạy được non-root. Thay bằng image thật có đúng công cụ/cú pháp tương ứng.

Chuẩn bị hai Pod probe do người quản trị lab tạo: một trong edge-lab và một trong tenant-net-lab. Chỉ Pod edge-lab nhận label gateway dùng trong rule; không dùng labels component thật của Argo CD cho một Pod giả vì các Service có thể chọn nhầm nó làm endpoint.

Ví dụ probe được phép, với ConfigMap `lab-public-ca` chứa CA công khai để xác thực server đã được nền tảng tạo trong edge-lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gateway-netcheck
  namespace: edge-lab
  labels:
    learning.example.com/role: argocd-gateway
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: netcheck
      image: registry.example.com/lab/netcheck:1.0.0
      command: [/bin/sh, -c, 'sleep 1800']
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: [ALL]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
      volumeMounts:
        - name: trust
          mountPath: /trust
          readOnly: true
  volumes:
    - name: trust
      configMap:
        name: lab-public-ca
```

Probe không phải gateway thật, chỉ là nguồn kiểm tra do quản trị viên tin cậy tạo theo label cho lab. Quyền tạo Pod mang label này trong edge-lab phải được kiểm soát. Không dùng việc tenant tự đặt label để mô phỏng một ranh giới quyền production.

Tạo bản probe thứ hai tên `tenant-netcheck` trong namespace tenant-net-lab; chuẩn bị ConfigMap CA công khai tương ứng ở namespace đó. Có thể đặt cùng label gateway ở bản tenant để chứng minh namespaceSelector cũng bắt buộc. Không tạo/sửa Namespace dùng chung chỉ để phép thử dễ pass.

### 10.2. Kết nối server từ nguồn được phép

Với certificate server có SAN cho `argocd-server.argocd-net-lab.svc`, thử kết nối mới:

```powershell
kubectl --context gitops-lab -n edge-lab exec gateway-netcheck -- curl --cacert /trust/ca.crt --connect-timeout 3 --max-time 8 --silent --show-error --output /dev/null --write-out '%{http_code}' https://argocd-server.argocd-net-lab.svc/healthz
```

Kỳ vọng TLS xác thực thành công và health endpoint đáp ứng theo baseline lab. Không dùng `-k` để biến lỗi CA/SAN thành một phép thử “network pass”. Có thể dùng TCP probe riêng nếu muốn tách L4 khỏi TLS, nhưng kết quả phải ghi rõ lớp đang kiểm tra.

Từ tenant-net-lab, cùng đích phải không thiết lập được kết nối khi rule hiệu lực:

```powershell
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- getent hosts argocd-server.argocd-net-lab.svc
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- curl --cacert /trust/ca.crt --connect-timeout 3 --max-time 8 --silent --show-error --output /dev/null https://argocd-server.argocd-net-lab.svc/healthz
```

Kỳ vọng DNS còn hoạt động nhưng kết nối bị chặn. Nếu lỗi chỉ là DNS không resolve, chưa có bằng chứng ingress policy đã chặn. Nếu nhận được HTTP 401/403 hoặc lỗi x509 từ đích, đã tới lớp ứng dụng/TLS; đó không phải kết quả “không tới được socket” mà NetworkPolicy cần chứng minh.

### 10.3. Tenant không truy cập trực tiếp repo-server/Redis

```powershell
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- nc -z -w 3 argocd-repo-server.argocd-net-lab.svc 8081
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- nc -z -w 3 argocd-redis.argocd-net-lab.svc 6379
```

Kỳ vọng connection mới không thành công, trong khi các Service/backend Ready. Không gửi credential hoặc lệnh đọc cache để thử chặn Redis. Kiểm tra source egress của probe không tự chặn mọi đích; nếu không, chưa phân biệt được ingress đích với policy ở nguồn.

Giá trị exit code/thông báo khác nhau giữa bản nc. Ghi source Pod/namespace/node, đích, thời điểm, kết quả trước/sau và policy revision; khi cần dùng flow logs/CNI verdict đã được nền tảng cung cấp để xác nhận điểm drop.

### 10.4. Egress repo-server dùng đúng network namespace

Để chứng minh policy repo-server, probe phải dùng mạng của Pod repo-server. Tạo một Pod chẩn đoán mang label khác sẽ không chịu cùng selector và không chứng minh gì về egress của renderer.

Người quản trị lab có thể dùng ephemeral debug container được giới hạn quyền trong đúng Pod, nếu nền tảng cho phép; xem [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/). Nó chia sẻ mạng Pod và chịu policy áp cho Pod, không cần giả mạo label component trên Pod mới.

Ví dụ sau khi chọn chính xác một Pod repo-server của lab, với image chẩn đoán phù hợp profile restricted:

```powershell
$repoPod = '<TEN_POD_REPO_SERVER_LAB_DA_XAC_NHAN>'
if ($repoPod.Contains('<')) { throw 'Select the actual lab repo-server Pod first' }
kubectl --context gitops-lab -n argocd-net-lab debug "pod/$repoPod" --container=netcheck --image=registry.example.com/lab/netcheck:1.0.0 --profile=restricted --attach=false -- /bin/sh -c 'sleep 600'
```

Không dùng privileged/sysadmin profile hoặc mount private keys cho probe. Nếu ephemeral container không được phép, dùng cơ chế quan sát dataplane đã được nền tảng chuẩn bị; không cấp debug rộng chỉ để hoàn thành lab.

Chạy trước và sau khi siết egress, trong thời gian container còn chạy:

```powershell
kubectl --context gitops-lab -n argocd-net-lab exec $repoPod -c netcheck -- getent hosts git-lab.git-lab.svc
kubectl --context gitops-lab -n argocd-net-lab exec $repoPod -c netcheck -- nc -z -w 3 git-lab.git-lab.svc 443
kubectl --context gitops-lab -n argocd-net-lab exec $repoPod -c netcheck -- nc -z -w 3 git-denied.git-lab.svc 443
```

Sau policy, Git được phép vẫn reachable, git-denied không reachable. Cả hai phải hoạt động ở baseline trước đó và ingress phía Git không thay đổi trong phép thử. Đây là thử L4, chưa thay thế xác thực TLS/Git hoặc render nghiệp vụ.

Debug container hết hạn theo sleep, nhưng bản ghi ephemeral container có thể còn trong Pod cho tới khi Pod được thay. Không xóa Pod/rollout thành phần chỉ để làm biến mất bản ghi chẩn đoán nếu chưa có lý do vận hành.

### 10.5. Render phải lấy dữ liệu mới từ nguồn được phép

Chuẩn bị một Application lab riêng tên `net-policy-demo` trong Argo CD lab, đọc main/path demo của Git được phép, chỉ triển khai một ConfigMap vô hại vào namespace workload lab đã được cấp. Baseline manifest trong repo có thể là:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: net-policy-demo
data:
  marker: policy-test-v1
```

Application/Project phải giới hạn đúng repository/path/destination và kind ConfigMap, theo quy trình tạo app của nền tảng lab. Không lấy một app production làm phép thử render. Trước khi siết mạng, xác nhận baseline sync/health đã đạt và ghi Git SHA.

Sau policy, tạo commit mới hợp lệ chỉ đổi marker thành `policy-test-v2`, ghi SHA được main chấp nhận rồi refresh qua endpoint đã xác thực:

```powershell
argocd app get net-policy-demo --refresh --argocd-context net-lab
argocd app manifests net-policy-demo --argocd-context net-lab
```

Đối chiếu revision mới và marker v2. Cùng app vẫn Healthy nhờ cache v1 chưa chứng minh repo-server đi tới Git được. Nếu cần hard refresh trong lab để buộc sinh lại manifest, dùng có chủ ý trong phạm vi một app; không hard refresh hàng loạt control plane.

Sau khi diff đúng, có thể sync app lab theo quyền đã cấp và xác nhận ConfigMap live. Đồng thời thử login mới/CLI qua gateway, kiểm tra metrics từ monitoring và negative test metrics từ tenant. Phép thử cần bao phủ những luồng còn bật trong ma trận, không chỉ một socket.

## 11. Áp dụng và kiểm chứng TLS trong lab

### 11.1. Chuẩn bị certificate theo endpoint cuối cùng

Lab chọn TLS passthrough tới server hoặc TLS lại từ gateway có backend verification. Trong cả hai trường hợp, server vẫn bật TLS. Nếu thiết kế thật chọn HTTP sau gateway, phải ghi riêng chặng plaintext và kiểm soát bù; không dùng cấu hình đó cho phép thử TLS trực tiếp ở phần 10.

Nền tảng cấp cặp key/cert lab với SAN gồm hostname ngoài `argocd.lab.example` và service hostname `argocd-server.argocd-net-lab.svc` dùng trong probe. Các tên phải khớp đích thật, không lấy Common Name làm thay thế SAN. CA công khai cho client/probe là trust anchor của cặp certificate này.

Trên máy quản trị lab, chỉ xem thông tin certificate công khai, không in private key:

```powershell
openssl x509 -in C:/lab-pki/argocd-server-chain.pem -noout -subject -issuer -dates -ext subjectAltName
```

File chain phải chứa leaf và intermediate theo yêu cầu phía server/client. Kiểm tra key pair/thuật toán/usage qua quy trình PKI; không dùng một private key dùng chung ngoài phạm vi lab để thử.

Nếu Secret `argocd-server-tls` chưa tồn tại và lab dùng bootstrap thủ công thay vì certificate controller, người quản trị có thể tạo trực tiếp từ file được bảo vệ:

```powershell
kubectl --context gitops-lab -n argocd-net-lab get secret argocd-server-tls
kubectl --context gitops-lab -n argocd-net-lab create secret tls argocd-server-tls --cert=C:/lab-pki/argocd-server-chain.pem --key=C:/lab-pki/argocd-server-key.pem
```

Chỉ chạy create sau khi đã xác nhận Secret chưa có và nguồn quản trị cho phép cách seed này. Nếu Secret đã được cert-manager/secret controller/Git quản lý, cập nhật qua chủ sở hữu hiện có; không xóa để tạo lại. Không commit key, dump Secret hoặc sinh một manifest chứa key vào repo để tiện apply.

Trong nguồn cấu hình server, giữ TLS bật. Ví dụ trường cấu hình cần hợp nhất vào ConfigMap hiện có của release hỗ trợ:

```yaml
data:
  server.insecure: "false"
```

Đây là fragment cấu hình, không phải toàn bộ ConfigMap để ghi đè mọi key khác. Nếu thay env/startup parameters, rollout đúng workload theo runbook của lab. Phân biệt thay certificate mà server có thể reload với thay startup option cần tiến trình khởi động lại.

### 11.2. Kiểm chứng endpoint ngoài không bỏ verify

Từ mạng người dùng được phép đi qua gateway:

```powershell
curl.exe --cacert C:/lab-pki/lab-root-ca.pem --connect-timeout 3 --max-time 10 --silent --show-error --output NUL --write-out '%{http_code}' https://argocd.lab.example/healthz
```

Đây là ví dụ PowerShell trên Windows dùng curl.exe; ở môi trường khác đổi sink output phù hợp. Không dùng `-k`, không gửi token đăng nhập trước khi xác minh trust/hostname. Với passthrough, certificate ngoài phải là của server; với terminate/re-encrypt, certificate ngoài là của gateway và backend phải được kiểm tra riêng.

Có thể dùng OpenSSL để kiểm tra handshake, SNI và hostname một cách tường minh:

```powershell
'' | openssl s_client -connect argocd.lab.example:443 -servername argocd.lab.example -CAfile C:/lab-pki/lab-root-ca.pem -verify_hostname argocd.lab.example -verify_return_error -brief
```

`-servername` gửi SNI, còn verify_hostname kiểm tra tên đích; thấy một certificate được trả về chưa chứng minh xác minh đã thành công. Kiểm tra exit/result theo bản OpenSSL đang dùng. Tham khảo [openssl s_client](https://docs.openssl.org/master/man1/openssl-s_client/) và [openssl x509](https://docs.openssl.org/master/man1/openssl-x509/).

Sau đó login bằng client tin CA theo cơ chế đã cấu hình, không lưu context lab với cờ bỏ xác minh. Kiểm tra UI mới, API/CLI đọc app và SSO mới nếu có. Một health endpoint 200 chưa chứng minh gRPC routing hay OIDC callback hoạt động.

Negative test TLS phải tách khỏi negative test mạng: từ nguồn được phép, một CA không phù hợp hoặc hostname không thuộc SAN phải làm xác minh thất bại. Chỉ thử với endpoint lab và không gửi credential. Không cần tạo thêm route public hoặc đổi DNS dùng chung để tạo phép thử âm.

### 11.3. Cấu hình trust nội bộ repo-server theo bản hỗ trợ

Để kiểm chứng TLS giữa các component, chuẩn bị certificate riêng cho repo-server với SAN đúng service hostname nội bộ và đưa vào Secret chuyên dụng theo runbook. Không gộp nó với private key của endpoint người dùng.

Một cách triển khai CA path tường minh là mount một bundle CA công khai tại cùng đường dẫn ở mọi client. Fragment Pod template dưới là mẫu cần hợp nhất vào từng Deployment/StatefulSet client trong nguồn nền tảng, không phải một Deployment hoàn chỉnh để apply:

```yaml
spec:
  template:
    spec:
      containers:
        - name: TEN_CONTAINER_CLIENT_THUC_TE
          volumeMounts:
            - name: repo-server-trust
              mountPath: /app/config/lab-repo-trust
              readOnly: true
      volumes:
        - name: repo-server-trust
          configMap:
            name: lab-repo-server-ca
```

ConfigMap `lab-repo-server-ca` chứa key `ca.crt` là bundle CA công khai đã xác thực. Thay tên container thực tế và thêm fragment vào đúng server/controller/ApplicationSet/notifications đang kết nối; không vô tình thay cả danh sách containers/volumes bằng một mục.

Với release có các key hiện hành, fragment cấu hình client tương ứng có thể là:

```yaml
data:
  server.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
  controller.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
  applicationsetcontroller.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
  notificationscontroller.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
```

Đối chiếu bản cài và chỉ đặt key cho component đang dùng. Không đồng thời giữ plaintext mode trên client hoặc disable TLS ở repo-server rồi kỳ vọng CA path có tác dụng. CA file phải có trong container khi client khởi động; kiểm tra mounts/config được render mà không dump Secret.

Lập kế hoạch thay certificate repo-server và rollout các tiến trình cần reload theo tài liệu release, rồi kiểm tra render revision mới, mọi client và negative handshake từ nguồn được phép. Khi CA đổi, có thể cần bundle chồng lấp trong giai đoạn chuyển; thu hồi trust cũ sau khi đã chứng minh mọi endpoint/client dùng chain mới.

Nếu dùng mTLS, bổ sung client CA phía repo-server, client cert/key phía từng client và kiểm tra client thiếu certificate bị từ chối. Không suy từ CA path server rằng đã có client authentication. Nếu dùng service mesh, xác định cả TLS tại sidecar lẫn đường đi có thể bypass sidecar; YAML NetworkPolicy không tự chứng minh tất cả traffic đã qua mesh.

### 11.4. Rotation và giám sát TLS

Theo dõi expiry/certificate issuance và lỗi handshake trước khi chúng trở thành outage. Test reconnect sau rotation; session cũ có thể che việc client mới không còn xác thực được.

Xác định từng loại thay đổi cần hot reload hay rollout theo release. Tài liệu phân biệt server user-facing với repo-server/Dex; đừng áp một quy tắc reload cho mọi component. Giữ cửa sổ dung lượng/HA và quan sát controller/repository operations trong quá trình thay.

Không đưa private key vào log, incident ticket hoặc Git diff để chứng minh certificate đã thay. Dùng issuer/serial/fingerprint, SAN, expiry và kết quả handshake mới làm bằng chứng phù hợp; metadata certificate công khai vẫn cần cân nhắc mức độ công bố của môi trường.

## 12. Kiểm chứng quyền và các đường vòng quản trị

Sau khi policy/TLS hoạt động, kiểm tra ranh giới quản trị liên quan:

| Quyền/đường truy cập | Tại sao cần giới hạn |
| --- | --- |
| Tạo Pod/sửa labels trong namespace được allow | Có thể tạo nguồn traffic khớp selector |
| Sửa NetworkPolicy hoặc Gateway routes | Có thể mở lại luồng bị chặn |
| Read certificate Secret/client key | Có thể chiếm danh tính TLS hoặc phát lại kết nối |
| Exec/debug vào Pod được allow | Dùng mạng và khả năng của Pod đó để truy cập nội bộ |
| Port-forward tới component | Là đường quản trị ngoài phép thử Pod-to-Pod |
| Sửa Deployment/CMP image/command | Có thể đổi code thực thi trong miền có quyền/secret |
| Quyền node/CNI hoặc cluster admin | Có khả năng thay đổi hoặc bypass nhiều lớp kiểm soát |

NetworkPolicy không phải hàng rào chống người đang quản trị node/CNI. Chọn miền quản trị và mức tách cluster/namespace phù hợp. Khi nhiều nhóm có trust khác nhau cùng dùng Argo CD, xem xét instance/renderer riêng, quyền Git và credentials, không chỉ thêm một policy chung.

Đánh giá các quyền bằng nguồn RBAC/identity được quản lý. Không thử leo quyền hoặc đọc secret thật để chứng minh khả năng có thể xảy ra. Với tenant test, dùng danh tính lab có quyền đã xác định và ghi kết quả allow/deny không kèm token.

## 13. Chẩn đoán theo thứ tự DNS, L4, TLS và ứng dụng

| Dấu hiệu | Kiểm tra đầu tiên | Cách diễn giải |
| --- | --- | --- |
| Không resolve hostname | DNS egress, CoreDNS/NodeLocal và search domain | Chưa tới bước kiểm tra TCP/TLS |
| DNS đúng nhưng connect timeout | CNI rules hai đầu, NAT/Service endpoint, route/firewall | Có thể bị mạng chặn; cần bằng chứng source/đích và baseline |
| Connection refused | Endpoint/listener/port/readiness và dataplane | Không tự kết luận là NetworkPolicy đã deny |
| x509 unknown authority | CA bundle/chain và mount/path của client | Mạng đã tới TLS; sửa trust đúng chặng |
| Hostname/SAN mismatch hoặc expired | Certificate của endpoint client thực sự dùng | Thêm CA không sửa được tên sai hoặc cert hết hạn |
| TLS pass nhưng HTTP 401/403 | Authentication, RBAC, session/CSRF theo endpoint | Không mở NetworkPolicy để sửa một quyết định ứng dụng |
| UI pass, CLI gRPC lỗi | Gateway HTTP/2/gRPC hoặc gRPC-web/path | Kiểm tra route/protocol tương ứng |
| Login cũ pass, login mới lỗi | SSO back-channel/redirect/callback và egress IdP | Session cache cũ có thể che dependency bị chặn |
| App vẫn Healthy nhưng refresh revision mới lỗi | Repo-server tới Git/dependency hoặc TLS/cache | Đối chiếu commit mới, không dựa vào trạng thái cũ |
| Tenant vẫn vào Redis/repo được | Policy allow rộng khác, selector hoặc CNI chưa enforce | Kiểm tra hợp rule, không thêm một deny mới theo tên |
| Chỉ một replica/node lỗi | Labels, policy propagation, CA/config rollout, CNI node | Thử connection mới tới từng đường liên quan |
| Metrics biến mất sau siết mạng | Monitoring Pod/source egress và cổng metrics | Cho đúng nguồn/cổng, không mở tất cả ingress |

Không dùng curl insecure, mở 0.0.0.0/0 mọi port, tắt toàn bộ policy hoặc cấp cluster-admin như bước chẩn đoán đầu tiên. Giữ phép thử nhỏ để biết lớp nào vừa thay đổi kết quả.

Nếu cần rollback lab, khôi phục đúng bản policy/cấu hình đã biết hoạt động qua đường Kubernetes quản trị và nguồn sở hữu. Không phụ thuộc UI đang bị chặn để tự sửa chính rule chặn nó. Không xóa hàng loạt NetworkPolicy/certificate Secret; điều đó có thể mở truy cập hoặc phá endpoint khác.

## 14. Bằng chứng hoàn thành và vận hành lâu dài

Hoàn thành bài khi có ma trận kết nối gắn với components/version thực, danh sách nguồn cấu hình sở hữu và bộ kiểm chứng hai phía:

- UI/CLI/login mới đi qua gateway đúng route và xác thực TLS, không bỏ verify.
- Tenant không kết nối trực tiếp repo-server/Redis/metrics ngoài phạm vi cho phép, với DNS và nguồn probe được kiểm soát.
- Repo-server vẫn lấy/render revision mới từ nguồn được phép, nhưng không kết nối endpoint lab đã bị loại khỏi egress allowlist.
- Monitoring và các tích hợp đang dùng còn hoạt động; những luồng không kiểm tra phải được ghi rõ.
- Client nội bộ xác thực repo-server theo trust thiết kế; mTLS/Redis TLS chỉ được gọi là đã bật khi chính chặng đó có cấu hình và bằng chứng tương ứng.
- Có cách rotation/khôi phục và quyền quản trị cần thiết được giới hạn/audit.

Ghi policy revision, labels/namespace/source Pod/node, hostname/port, certificate metadata công khai và thời điểm phép thử. Không thu thập credential/manifest secret đầy đủ làm bằng chứng mạng.

Một hệ thống chỉ áp ba ingress policy của lab chưa được gọi là đã isolate egress toàn bộ Argo CD. HTTPS ngoài cũng chưa chứng minh Redis có TLS. Báo cáo nên nói đúng các chặng đã được xác nhận và phần còn phụ thuộc thiết kế nền tảng.

Khi nâng Argo CD/chart/CNI hoặc thêm ApplicationSet generator, CMP, OCI source hay IdP mới, cập nhật ma trận và chạy lại các phép thử có liên quan. Diff manifest không chỉ là image version: label/port/Service/NetworkPolicy mặc định và TLS option thay đổi cũng có thể làm ranh giới mạng khác đi.

## 15. Dọn lab có ownership rõ ràng

Xác định các Pod probe, app demo, ConfigMap workload, policy overlay và PKI identity nào dành riêng cho lab. Dọn probes theo tên đã xác nhận; không xóa gateway/monitoring thật chỉ vì chúng nằm trong namespace dùng cho phép thử.

Nếu giữ Argo CD lab, giữ cấu hình bảo vệ đã review hoặc khôi phục baseline được chấp nhận qua nguồn sở hữu. Xóa egress policy duy nhất có thể làm repo-server trở lại trạng thái không isolate; xóa một deny policy không đồng nghĩa hệ thống “giữ nguyên bảo vệ”.

Nếu hủy cả instance, lập kế hoạch dọn Application/workload theo finalizer/cascade, route, certificate/identity và namespaces riêng. Không xóa CRD, CNI policy dùng chung, gateway controller, CA gốc hoặc certificate/private key của môi trường khác. Thu hồi quyền/credential lab qua hệ thống cấp phát, không chỉ xóa file trên máy người học.