# NetworkPolicy, danh tính workload và quyền truy cập backend

Jaeger v2 chạy trên Kubernetes cần kết nối với nhiều thành phần: ứng dụng hoặc OpenTelemetry Collector gửi trace qua OTLP, backend lưu trace như OpenSearch/Elasticsearch, Kafka nếu có buffering, cùng các dịch vụ hỗ trợ như DNS và hệ thống cấp danh tính. Cấu hình bảo mật cần trả lời ba câu hỏi riêng: workload nào được phép kết nối qua mạng, workload xác thực bằng danh tính nào và danh tính đó được phép thực hiện thao tác gì trên backend.

NetworkPolicy kiểm soát luồng mạng ở mức pod, namespace, protocol và port. ServiceAccount cùng cơ chế workload identity cung cấp danh tính cho tiến trình trong pod. Backend authorization quyết định danh tính đó được đọc, ghi hoặc quản trị tài nguyên nào. Ba lớp này bổ sung cho nhau; một kết nối mạng được cho phép không đồng nghĩa caller đã được xác thực hoặc có quyền ghi trace.

## 1. Các lớp kiểm soát trong kiến trúc Jaeger

Một triển khai có thể gồm các luồng chính:

~~~text
Ứng dụng / OpenTelemetry Collector
             |
             | OTLP gRPC/HTTP
             v
        Jaeger v2 pods
             |
             +------> OpenSearch / Elasticsearch
             |
             +------> Kafka (nếu buffering)
             |
             +------> Object storage / dịch vụ khác
             |
             +------> DNS và identity provider

Operator / Jaeger UI
             |
             v
        Query endpoint
~~~

Mỗi mũi tên là một quan hệ kết nối cần được xác định theo deployment thực tế. Ví dụ, một Collector có thể gửi OTLP đến Jaeger; Jaeger lại mở kết nối outbound đến storage. Nếu tách Query và ingest thành các workload riêng, các policy cũng cần tách theo pod labels và port thực tế.

Có ba lớp kiểm soát:

| Lớp | Cơ chế | Câu hỏi được trả lời |
|---|---|---|
| Network | Kubernetes NetworkPolicy, CNI policy, firewall | Pod nào được kết nối đến pod/IP/port nào? |
| Workload identity | Kubernetes ServiceAccount, OIDC federation, cloud workload identity | Tiến trình đang chạy dưới danh tính nào? |
| Backend authorization | IAM role, database role, index permissions, Kafka ACL | Danh tính đó được phép làm gì? |

TLS/mTLS bổ sung bảo vệ dữ liệu trên đường truyền và có thể xác thực hai đầu nếu certificate được kiểm tra đúng. TLS không thay thế quyền truy cập ở backend; NetworkPolicy cũng không xác thực người gọi.

## 2. NetworkPolicy hoạt động ở phạm vi nào?

Kubernetes NetworkPolicy chọn pod bằng namespace và pod selector, sau đó quy định ingress, egress hoặc cả hai. Policy có hiệu lực khi CNI plugin của cluster thực thi NetworkPolicy. Nếu CNI không hỗ trợ hoặc chưa bật policy enforcement, manifest có thể được API server chấp nhận nhưng không tạo ra giới hạn mạng như mong đợi.

Một số quy tắc quan trọng:

- Policy chỉ áp dụng cho các pod khớp podSelector trong namespace chứa policy.
- Khi một pod được chọn bởi một policy ingress, ingress của pod đó trở thành isolated; chỉ các luồng được cho phép bởi các policy ingress áp dụng mới được nhận.
- Egress cũng được cô lập tương tự khi pod được chọn bởi policy egress.
- Nhiều NetworkPolicy cùng chọn một pod có tính cộng gộp: luồng được cho phép bởi bất kỳ policy phù hợp nào đều có thể được phép.
- NetworkPolicy tiêu chuẩn chủ yếu lọc theo L3/L4 như địa chỉ, namespace/pod selector, protocol và port; nó không thay thế policy theo HTTP path, hostname hoặc user identity.
- Hành vi đối với hostNetwork, node traffic, service mesh và một số đường đi đặc biệt có thể phụ thuộc CNI.

Vì policy được cộng gộp, thêm một policy allow rộng có thể vô hiệu hóa mục tiêu hạn chế của default-deny. Cần quản lý toàn bộ tập policy áp dụng cho workload, không đánh giá một manifest đơn lẻ.

## 3. Bắt đầu bằng default-deny có phạm vi rõ ràng

Một cách tiếp cận an toàn là chọn đúng pod Jaeger rồi cô lập ingress và egress, sau đó thêm các luồng cần thiết. Ví dụ sau tạo default-deny cho egress của các pod có label minh họa:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-deny-egress-by-default
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Egress
~~~

Để cô lập cả ingress, có thể tạo policy tương tự với policyTypes chỉ gồm Ingress. Chỉ thêm default-deny sau khi đã lập danh sách luồng cần thiết và có cách kiểm thử; nếu áp dụng ngay trên workload đang chạy, receiver có thể ngừng nhận OTLP hoặc storage exporter không thể ghi dữ liệu.

Label trong ví dụ phải khớp label thật của pod Jaeger v2. Không giả định Helm chart, Operator hoặc manifest tự viết đều dùng cùng label. Trước khi áp dụng, kiểm tra pod labels và namespace labels trong chính cluster mục tiêu.

## 4. Cho phép OTLP từ đúng workload gửi trace

Nếu Jaeger nhận OTLP gRPC và OTLP HTTP, chỉ cho phép các namespace hoặc pod được giao nhiệm vụ gửi telemetry. Ví dụ:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-otlp-from-collectors
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: telemetry
          podSelector:
            matchLabels:
              app.kubernetes.io/name: opentelemetry-collector
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
~~~

Trong một peer rule, namespaceSelector và podSelector nằm trong cùng phần tử from nghĩa là pod phải thỏa cả hai điều kiện. Nếu đặt chúng thành hai phần tử from riêng, kết quả là cho phép pod thỏa namespace selector hoặc pod thỏa pod selector, thường rộng hơn dự định.

Các port 4317 và 4318 là port OTLP gRPC/HTTP phổ biến, không phải cam kết mọi Jaeger v2 deployment đều lắng nghe tại đó. Hãy đối chiếu receiver config và container ports của workload. Nếu Collector chạy trong nhiều namespace, thêm đúng namespace/pod selectors thay vì cho phép toàn bộ cluster CIDR.

Nếu ứng dụng gửi OTLP trực tiếp, policy cần chọn đúng workload nguồn và chỉ mở port receiver cần dùng. Tránh mở receiver cho toàn bộ namespace chỉ để làm thử nghiệm kết nối thành công.

## 5. Cho phép Jaeger truy cập backend lưu trace

Jaeger thường cần outbound access đến trace storage. Với OpenSearch/Elasticsearch trong Kubernetes, có thể giới hạn egress theo namespace và pod labels:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-to-search-storage
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app.kubernetes.io/name: opensearch
      ports:
        - protocol: TCP
          port: 9200
~~~

Port 9200 là ví dụ phổ biến cho HTTP API của OpenSearch/Elasticsearch. Nếu cluster dùng port khác, HTTPS listener, service proxy hoặc managed endpoint bên ngoài Kubernetes, phải thay theo topology thực tế. NetworkPolicy selector chỉ chọn pod trong cluster; nó không tự hiểu tên DNS của một managed service.

Với Kafka, có thể tạo policy riêng cho broker pods và các port listener thực tế. Với object storage hoặc managed database bên ngoài cluster, cân nhắc egress gateway, private endpoint, firewall hoặc policy extension theo khả năng CNI. Không mở egress đến 0.0.0.0/0 như cách khắc phục mặc định khi chưa xác định đích kết nối.

## 6. Đừng quên DNS và các dịch vụ phụ trợ

Sau khi áp dụng default-deny egress, Jaeger có thể không phân giải được hostname storage hoặc endpoint identity provider. Cần cho phép DNS đến đúng CoreDNS pods hoặc DNS service theo cách CNI hỗ trợ.

Ví dụ policy DNS minh họa:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-allow-cluster-dns
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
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
~~~

Label CoreDNS có thể khác giữa các cluster; hãy kiểm tra labels thật của DNS pods. Một số CNI xử lý egress đến ClusterIP và endpoint sau NAT theo cách có khác biệt, vì vậy cần kiểm thử phân giải DNS sau khi policy được áp dụng.

Ngoài DNS, workload có thể cần truy cập identity token endpoint, proxy, certificate service hoặc telemetry backend. Chỉ mở các đích đã xác định từ cấu hình và log kết nối; không thêm allow rule rộng chỉ để bỏ lỗi timeout.

## 7. Kubernetes ServiceAccount là danh tính của workload

Mỗi pod có thể chạy dưới một Kubernetes ServiceAccount được chỉ định trong pod spec. ServiceAccount cung cấp danh tính trong cluster và có thể được dùng để xác thực với Kubernetes API hoặc làm đầu vào cho workload identity federation.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: jaeger
  namespace: observability
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  template:
    metadata:
      labels:
        app.kubernetes.io/name: jaeger
    spec:
      serviceAccountName: jaeger
      containers:
        - name: jaeger
          image: example.invalid/jaeger-v2:replace-with-approved-version
~~~

Đây là ví dụ cấu trúc Kubernetes; image, command, ports và các trường deployment phải lấy từ manifest triển khai thật. automountServiceAccountToken=false phù hợp khi tiến trình không cần token Kubernetes API mặc định. Nếu cloud workload identity hoặc một integration yêu cầu projected token, phải cấu hình projection và audience theo cơ chế đó; không tắt token một cách máy móc.

Không dùng ServiceAccount mặc định cho mọi workload. Tạo danh tính riêng cho Jaeger Query/Collector hoặc các thành phần tách biệt nếu chúng có quyền backend khác nhau. Điều này giúp thu hẹp quyền khi một thành phần bị xâm nhập.

## 8. Workload identity cho backend bên ngoài cluster

Khi storage là managed service, tránh nhúng access key dài hạn vào image hoặc manifest. Nền tảng cloud thường hỗ trợ liên kết Kubernetes ServiceAccount với danh tính cloud bằng OIDC federation hoặc cơ chế tương đương.

Một số mô hình phổ biến:

- Amazon EKS có thể dùng IAM Roles for Service Accounts (IRSA) hoặc EKS Pod Identity tùy cấu hình cluster.
- Google Kubernetes Engine có thể liên kết Kubernetes ServiceAccount với Google service account qua Workload Identity Federation for GKE.
- Azure Kubernetes Service có thể dùng Microsoft Entra Workload ID với federated identity credential.
- Các nền tảng khác có thể dùng OIDC federation, SPIFFE/SPIRE hoặc secret broker.

Tên annotation, label, audience và bước cấu hình khác nhau theo nền tảng. Cần dùng tài liệu của cluster/provider và kiểm tra token projection, issuer, subject cùng audience. Không sao chép annotation của EKS sang GKE hoặc AKS.

Workload identity chỉ có ích khi backend hoặc một identity-aware proxy chấp nhận danh tính đó. Ví dụ managed OpenSearch có thể dùng IAM-based authentication tùy dịch vụ; một OpenSearch tự quản lý có thể yêu cầu client certificate, basic authentication hoặc plugin security riêng. Kafka có thể dùng mTLS, SASL/SCRAM hoặc OAuth tùy listener. Chọn đúng cơ chế mà backend hỗ trợ.

## 9. Phân biệt NetworkPolicy, RBAC và backend authorization

Các cơ chế này kiểm soát các phạm vi khác nhau:

| Cơ chế | Phạm vi | Ví dụ quyền |
|---|---|---|
| NetworkPolicy | Kết nối mạng giữa pod/endpoint | Jaeger pod được kết nối TCP đến OpenSearch port |
| Kubernetes RBAC | Thao tác với Kubernetes API | ServiceAccount được đọc một số ConfigMap hoặc Secret |
| Cloud IAM/workload identity | Danh tính và quyền trên tài nguyên cloud | Jaeger được phép ghi vào một managed endpoint |
| Backend authorization | Tài nguyên và thao tác bên trong backend | Ghi vào index trace cụ thể, produce vào Kafka topic được chỉ định |
| TLS/mTLS | Mã hóa và xác thực đầu kết nối | Xác minh server certificate hoặc client certificate |

Một policy cho phép TCP 9200 không cấp quyền index document. Một IAM role cho phép ghi storage cũng không tự mở đường mạng đến endpoint. Một ServiceAccount không cần Kubernetes API access không nên được cấp ClusterRole rộng chỉ vì Jaeger cần ghi trace vào backend.

## 10. Cấp quyền tối thiểu trên OpenSearch/Elasticsearch

Jaeger storage exporter thường cần quyền ghi dữ liệu trace và có thể cần quyền đọc metadata hoặc template/index management tùy adapter và cách bootstrap. Query component cần quyền đọc dữ liệu và index liên quan. Không nên cấp quyền cluster-admin hoặc quyền quản trị toàn bộ OpenSearch chỉ để tránh lỗi permission.

Nên phân biệt:

- Quyền khởi tạo index/template/mapping trong giai đoạn provisioning.
- Quyền ghi document của storage exporter khi vận hành.
- Quyền tìm kiếm/đọc trace của Query service.
- Quyền quản trị index, snapshot và lifecycle dành cho operator.

Nếu exporter và Query chạy cùng một process hoặc dùng chung backend credential, việc tách quyền có thể bị giới hạn bởi kiến trúc triển khai. Khi cần least privilege rõ hơn, cân nhắc tách workload hoặc dùng backend role có phạm vi index và action phù hợp.

Với Elasticsearch/OpenSearch tự quản lý, xác thực có thể dựa trên user/password, client certificate hoặc security plugin. Lưu credentials trong Kubernetes Secret được mã hóa at rest theo cấu hình cluster, external secret manager hoặc secret CSI driver. Không commit password vào Git và không đưa credential vào command-line argument có thể xuất hiện trong process list hoặc logs.

## 11. Quyền truy cập Kafka và các backend khác

Nếu Jaeger hoặc Collector dùng Kafka làm buffer, cần kiểm soát cả network path lẫn Kafka ACL:

- Producer chỉ được ghi vào topic cần thiết.
- Consumer chỉ được đọc topic và dùng consumer group được cấp.
- Không cấp quyền tạo/xóa topic nếu workload không cần.
- Dùng listener TLS và cơ chế SASL/mTLS/OAuth theo policy của cluster.
- Quản lý credential bằng Secret hoặc workload identity nếu broker hỗ trợ.
- Theo dõi authorization failures, authentication failures và consumer lag.

Với object storage, giới hạn quyền theo bucket/prefix và thao tác cần dùng như put/get/list nếu backend thực sự yêu cầu. Với database, cấp role chỉ đủ thao tác của storage adapter. Đừng giả định mọi Jaeger storage backend đều hỗ trợ cùng một mô hình quyền.

## 12. TLS và xác thực hai chiều

Khi Jaeger kết nối backend qua mạng, TLS bảo vệ dữ liệu khỏi bị đọc hoặc sửa trên đường truyền và xác minh danh tính server nếu client kiểm tra certificate chain/hostname. mTLS bổ sung client certificate để server xác thực workload gọi đến.

Cần xác định:

- CA bundle mà Jaeger dùng để xác minh backend.
- SAN/hostname mà client kết nối có khớp certificate không.
- Certificate và private key được mount từ nguồn quản lý an toàn.
- Cơ chế xoay vòng certificate và thời điểm reload.
- Backend có yêu cầu client certificate hay không.
- TLS version/cipher policy phù hợp với nền tảng.

Không tắt certificate verification để xử lý lỗi hostname hoặc CA. Sửa trust bundle, endpoint DNS hoặc certificate SAN cho đúng. Nếu dùng service mesh mTLS, xác định mesh đã mã hóa hop nào và liệu kết nối từ sidecar đến backend có còn cần TLS end-to-end hay không.

## 13. Mô hình policy theo vai trò workload

Nếu Jaeger được tách thành nhiều workload, policy có thể giới hạn mỗi vai trò vào các đích khác nhau:

| Workload | Ingress cần thiết | Egress cần thiết |
|---|---|---|
| OTLP receiver/Collector | Từ ứng dụng hoặc upstream Collector | Kafka hoặc storage exporter tùy pipeline |
| Query service | Từ UI, operator hoặc client được phép | Trace storage và dependency query |
| Storage writer | Chỉ nhận dữ liệu từ pipeline nội bộ nếu tách riêng | Backend trace |
| Kafka broker | Từ producer/consumer được phép | Replication/controller traffic theo cấu hình Kafka |
| OpenSearch | Từ Jaeger writer/query và operator cần thiết | Cluster communication, snapshot endpoint nếu dùng |

Bảng là mô hình phân quyền logic. Một Jaeger v2 binary có thể chạy receiver, query và exporter trong cùng pod; khi đó một NetworkPolicy chọn pod sẽ áp dụng cho tất cả luồng của pod. Nếu cần tách quyền mạng thực sự, phải tách deployment/process hoặc dùng CNI policy có khả năng phù hợp.

## 14. Kiểm tra policy trước và sau khi áp dụng

Trước khi bật default-deny, lập sơ đồ kết nối từ cấu hình và quan sát runtime. Ghi lại:

- Namespace/pod labels của Jaeger và Collector.
- Receiver ports và query ports thực tế.
- Storage endpoint, protocol, port và DNS name.
- Kafka brokers/topics nếu buffering được dùng.
- DNS pods/service và identity endpoints cần truy cập.
- Backend authentication mode và credential source.
- Luồng health check, metrics scrape và service mesh nếu có.

Sau khi áp dụng, kiểm tra từng luồng từ đúng pod:

1. DNS phân giải được hostname backend.
2. TCP connection đến port backend thành công.
3. TLS handshake và hostname verification thành công.
4. Authentication thành công.
5. Backend authorization cho phép thao tác dự kiến.
6. Jaeger ghi được trace và Query đọc lại trace đó.
7. Các luồng không được phép thực sự bị chặn.

Một TCP test thành công chỉ chứng minh đường mạng, không chứng minh quyền backend. Tương tự, backend trả 403 có thể cho thấy DNS, routing và TLS đã hoạt động nhưng authorization chưa đúng.

## 15. Chẩn đoán khi Jaeger không truy cập được backend

| Triệu chứng | Lớp cần kiểm tra | Nguyên nhân thường gặp |
|---|---|---|
| DNS lookup thất bại | Egress/DNS | Default-deny chưa cho phép DNS hoặc selector sai |
| Connection timeout | NetworkPolicy/CNI/routing | Chưa có egress allow, port sai hoặc endpoint không reachable |
| Connection refused | Listener/backend | Service không lắng nghe port hoặc targetPort sai |
| TLS handshake error | TLS/certificate | CA, SAN, expiry hoặc client certificate sai |
| HTTP 401 | Authentication | Credential thiếu, sai hoặc hết hạn |
| HTTP 403 | Backend authorization | Identity đã xác thực nhưng thiếu quyền |
| Kafka authorization failure | Kafka ACL | Thiếu quyền topic hoặc consumer group |
| Jaeger nhận OTLP nhưng storage không có trace | Egress/storage exporter | Queue, retry hoặc backend write failure |
| Query đọc được nhưng writer không ghi được | Backend role separation | Query role có read nhưng writer role thiếu write/index permissions |
| Policy có vẻ không tác dụng | CNI enforcement | CNI không hỗ trợ, policy selector sai hoặc có policy allow khác |
| Cloud identity token bị từ chối | Federation | Subject, issuer, audience hoặc ServiceAccount mapping sai |

Điều tra theo thứ tự lớp giúp tránh thay đổi policy quá rộng. Ví dụ, nếu backend trả 403, mở thêm NetworkPolicy thường không giải quyết vấn đề vì kết nối đã đến được backend; cần kiểm tra role/ACL. Nếu DNS không phân giải, đổi credential không có ích.

## 16. Thực hành tốt

- Dùng ServiceAccount riêng cho Jaeger workload và chỉ cấp Kubernetes RBAC khi thật sự cần gọi Kubernetes API.
- Dùng workload identity/OIDC federation cho managed backend khi nền tảng hỗ trợ; tránh key dài hạn trong image.
- Áp dụng default-deny theo từng workload sau khi đã xác định đủ luồng hợp lệ.
- Chỉ cho phép OTLP từ namespace/pod được giao gửi telemetry.
- Giới hạn egress đến đúng storage, Kafka, DNS và identity endpoint cần thiết.
- Kiểm tra policy selectors, CNI enforcement và tính cộng gộp của nhiều NetworkPolicy.
- Tách network permission khỏi backend authentication và authorization.
- Cấp quyền index/topic/bucket ở mức tối thiểu theo vai trò writer và reader.
- Dùng TLS/mTLS, xác minh CA/hostname và có kế hoạch xoay vòng certificate.
- Quản lý password, token và private key bằng Secret hoặc secret manager.
- Không dùng allow-all egress hoặc quyền backend quản trị như cách sửa lỗi nhanh.
- Kiểm thử cả luồng được phép lẫn luồng phải bị chặn; xác nhận bằng trace ghi và đọc lại.
- Theo dõi NetworkPolicy drops, DNS failures, TLS errors, 401/403, exporter retries và backend health.

## 17. Tóm tắt

NetworkPolicy giới hạn workload nào có thể kết nối đến Jaeger và backend theo namespace, pod, protocol và port. Kubernetes ServiceAccount cùng workload identity xác định danh tính tiến trình; backend IAM, role hoặc ACL quyết định danh tính đó được phép đọc/ghi tài nguyên nào. TLS/mTLS bảo vệ và xác thực kết nối. Các lớp này cần được cấu hình đồng bộ nhưng không thay thế nhau.

Với Jaeger v2, hãy lập bản đồ luồng OTLP ingress và storage egress trước khi áp dụng default-deny. Cho phép DNS và đúng endpoint phụ trợ, dùng danh tính riêng cho workload, cấp quyền backend tối thiểu và xác minh CNI thực thi NetworkPolicy. Khi chẩn đoán, phân biệt timeout mạng, lỗi TLS, 401 authentication và 403 authorization. Một cấu hình tốt cho phép đúng các luồng ingest/query/storage cần thiết, đồng thời chặn kết nối không có lý do vận hành.
