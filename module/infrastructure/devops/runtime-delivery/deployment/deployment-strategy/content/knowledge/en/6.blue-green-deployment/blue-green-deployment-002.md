# Chuẩn bị môi trường mới với artifact, cấu hình và phụ thuộc đúng phiên bản

## 1. Môi trường Green phải sẵn sàng trước khi nhận traffic

Trong chiến lược **Blue-Green**, Blue là môi trường đang phục vụ người dùng; Green là môi trường mới được dựng song song để chuẩn bị cho lần phát hành kế tiếp. Đội vận hành triển khai phiên bản mới vào Green, xác minh artifact, cấu hình, runtime và các dịch vụ phụ thuộc, sau đó mới chuyển traffic từ Blue sang Green qua load balancer, gateway, ingress hoặc service mesh.

Mục tiêu của bước chuẩn bị là chứng minh Green có thể vận hành như một môi trường production hoàn chỉnh. Một Pod Green ở trạng thái Running chưa đủ. Green cần đúng image, đúng cấu hình, đúng secret, đúng phiên bản runtime, quyền truy cập đúng, kết nối được tới dependency, đủ capacity và có dữ liệu phù hợp để chạy nghiệp vụ.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A[Blue đang phục vụ traffic] --> B[Dựng môi trường Green]
    B --> C[Đưa artifact bất biến vào Green]
    C --> D[Gắn config và secret đúng revision]
    D --> E[Kiểm tra runtime, IAM, mạng và dependencies]
    E --> F[Kiểm tra dữ liệu và capacity]
    F --> G[Health checks và smoke tests nội bộ]
    G --> H{Green đạt tiêu chí?}
    H -- Chưa --> I[Giữ traffic ở Blue và khắc phục]
    I --> G
    H -- Đạt --> J[Phê duyệt chuyển traffic]
    J --> K[Gateway / Load Balancer chuyển sang Green]
    K --> L[Quan sát và giữ Blue cho rollback]
~~~

Việc chuẩn bị Green phải diễn ra trước thời điểm cutover. Nếu đợi đến khi Blue đã dừng hoặc traffic đã chuyển mới bắt đầu kéo image, cấp secret, chạy migration hay tạo load balancer, thời gian gián đoạn và rủi ro sẽ tăng đáng kể.

## 2. Hiểu đúng phạm vi của một môi trường Green

Một môi trường Blue-Green thường gồm nhiều lớp. Tùy kiến trúc, hai môi trường có thể là hai nhóm Deployment trong cùng Kubernetes cluster, hai namespace, hai cluster, hai VM group hoặc hai environment độc lập trên cloud. Dù chọn cách nào, cần xác định rõ những thành phần nào được tách riêng và những thành phần nào được dùng chung.

| Lớp | Cần chuẩn bị cho Green | Câu hỏi cần xác minh |
| --- | --- | --- |
| Artifact ứng dụng | Image/package đúng release, digest, build metadata | Có đúng artifact đã kiểm thử và phê duyệt không? |
| Cấu hình | ConfigMap, environment variables, feature flags, endpoint và tham số | Có đúng revision cho Green và đúng môi trường production không? |
| Secret và identity | Secret version, certificate, workload identity, IAM/RBAC | Green có quyền cần thiết mà không lộ hoặc dùng nhầm credential không? |
| Runtime | Kubernetes/cloud runtime, OS/base image, CPU architecture, node pool | Runtime có tương thích và đủ capacity không? |
| Network và traffic | DNS, ingress, gateway, service mesh, firewall, TLS | Green có thể được kiểm tra nội bộ và nhận traffic khi cutover không? |
| Dữ liệu | Database/schema, queue, cache, object storage, session | Green đọc/ghi đúng dữ liệu và tương thích với Blue trong thời gian chuyển đổi không? |
| Dependency | Payment, identity, search, email, API bên ngoài và telemetry | Endpoint, protocol, quyền, quota và giới hạn tải có phù hợp không? |
| Quan sát | Dashboard, log, metrics, trace, alert theo release | Có phân biệt được Blue và Green để quyết định cutover/rollback không? |

Trước khi triển khai, lập sơ đồ topology ghi rõ:

- Blue và Green chạy ở đâu, có chung cluster, namespace, VPC, subnet hay database không.
- Thành phần nào được nhân đôi, thành phần nào dùng chung.
- Điểm nào nhận traffic người dùng và điểm nào chỉ dùng để kiểm tra Green.
- Dịch vụ nào có thể tạo side effect như gửi email, thu tiền, phát event hoặc chạy scheduled job.
- Cách chuyển traffic và cách đưa traffic về Blue nếu phát hiện lỗi.

Không nên gọi hai nhóm Pod là hai môi trường độc lập nếu chúng vẫn dùng chung mọi cấu hình, database, queue và dependency mà chưa đánh giá phạm vi ảnh hưởng. Tách lớp nào cần được thể hiện rõ trong release plan.

## 3. Chốt artifact: cùng một nội dung đã build và kiểm thử

### 3.1. Dùng artifact bất biến

Artifact là gói có thể triển khai: container image, binary, package hoặc bundle đã được build. Green phải nhận đúng artifact đã được kiểm thử, không tự build lại một phiên bản khác trong lúc triển khai.

Nên định danh artifact bằng:

- Tên ứng dụng và release version dễ đọc.
- Image digest hoặc checksum bất biến.
- Commit ID và build ID.
- Thời điểm build, pipeline run và nguồn artifact.
- SBOM, chữ ký hoặc provenance nếu quy trình tổ chức yêu cầu.
- Phiên bản schema/API và các dependency contract mà artifact hỗ trợ.

Tag như orders:2.4.0 giúp con người nhận biết release, nhưng tag có thể bị gán lại nếu registry cho phép ghi đè. Digest xác định nội dung image cụ thể và phù hợp hơn để bảo đảm Blue và Green không vô tình chạy hai nội dung khác nhau cùng mang một tag.

Ví dụ tham chiếu image trong Deployment:

~~~yaml
containers:
  - name: orders
    image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
~~~

Chuỗi digest ở trên là chỗ giữ chỗ; khi phát hành phải thay bằng digest đã được registry và pipeline xác nhận. Không copy một digest từ môi trường khác nếu chưa kiểm tra nguồn artifact và quyền truy cập.

### 3.2. Lập release manifest

Tập hợp thông tin phát hành vào một release manifest để người vận hành biết Green đang chạy chính xác tổ hợp nào. Ví dụ cấu trúc mô tả:

~~~yaml
release:
  service: orders
  version: 2.4.0
  image: registry.example.com/orders
  digest: sha256:REPLACE_WITH_APPROVED_DIGEST
  source_commit: REPLACE_WITH_COMMIT
  build_id: REPLACE_WITH_BUILD_ID
  config_revision: orders-prod-r17
  secret_references:
    - orders-db-credential-v8
    - orders-payment-certificate-v3
  schema:
    minimum_supported: 12
    maximum_supported: 14
  runtime:
    platform: kubernetes
    namespace: prod
    architecture: amd64
~~~

Đây là ví dụ về metadata để quản lý release; không phải manifest Kubernetes hoàn chỉnh để apply trực tiếp. Không ghi giá trị password, token hay private key vào release manifest. Chỉ ghi tham chiếu hoặc version của secret trong secret manager.

Manifest nên được lưu cùng pipeline run hoặc release record để đối chiếu sau này. Khi Green chạy, cần có cách quan sát digest, config revision và release ID từ Pod annotation, label hoặc telemetry.

### 3.3. Xác minh artifact trước khi deploy

Trước khi tạo Green:

1. Kiểm tra image tồn tại trong registry đích và node có quyền pull.
2. Đối chiếu digest với artifact đã qua kiểm thử và phê duyệt.
3. Xác nhận architecture/OS phù hợp node pool.
4. Kiểm tra signature/provenance nếu chính sách yêu cầu.
5. Xem release notes để xác định migration, API contract, config mới và dependency cần thay đổi.
6. Bảo đảm artifact cũ của Blue vẫn có thể truy cập trong cửa sổ rollback.

Không chỉ kiểm tra tên tag. Nếu Blue đang chạy digest A còn Green chạy digest B nhưng cùng tag v2.4.0, việc so sánh theo tag sẽ không phát hiện được sai lệch.

## 4. Gắn cấu hình đúng revision với artifact

### 4.1. Cấu hình là một phần của release

Cùng một image có thể có hành vi khác nhau nếu cấu hình thay đổi. Một release Green cần xác định rõ:

- Endpoint database, cache, queue và dịch vụ nội bộ.
- Timeout, retry, connection pool, concurrency và circuit breaker.
- Feature flag và rollout mode.
- Mức log, tracing, metrics và sampling.
- Locale, timezone, giới hạn upload, kích thước payload và các tham số nghiệp vụ.
- Tài nguyên CPU/memory, autoscaling và các giới hạn ứng dụng.

Không lấy cấu hình development hoặc staging rồi giả định nó phù hợp production. Đồng thời, không copy nguyên cấu hình Blue nếu Green cần endpoint hoặc feature flag khác. Mỗi khác biệt phải được chủ sở hữu xác nhận.

### 4.2. Version hóa ConfigMap và Secret

Với Kubernetes, có thể đặt tên ConfigMap theo revision thay vì sửa nội dung tại chỗ, ví dụ orders-config-r17. Pod template tham chiếu trực tiếp revision đó. Khi cần thay cấu hình, tạo revision mới và cập nhật Pod template để rollout có thể được theo dõi.

Ví dụ:

~~~yaml
envFrom:
  - configMapRef:
      name: orders-config-r17
  - secretRef:
      name: orders-secret-r8
~~~

Giá trị Secret không xuất hiện trong manifest ví dụ. Secret cần được bảo vệ bằng RBAC, mã hóa, audit và secret management phù hợp. Tên version của Secret chỉ là tham chiếu; cần kiểm tra workload Green thực sự có quyền đọc đúng secret đó.

Lưu ý:

- Biến môi trường được nạp lúc container khởi động; Pod đang chạy không tự nhận giá trị mới nếu ConfigMap/Secret được sửa.
- Volume mount có thể cập nhật nội dung sau một độ trễ, nhưng ứng dụng phải hỗ trợ reload; mount qua subPath không nhận cập nhật tự động theo cách này.
- Secret rotation có thể làm credential cũ mất hiệu lực. Nếu Blue vẫn cần credential cũ để rollback, không thu hồi nó quá sớm.
- ConfigMap/Secret có cùng tên ở hai namespace không nhất thiết có cùng nội dung. Phải xác minh đúng namespace và revision.

### 4.3. Không để Green vô tình chạy tính năng hoặc side effect ngoài ý muốn

Green thường được dựng trước khi nhận traffic người dùng. Trong giai đoạn này, một số chức năng có thể cần tắt hoặc trỏ vào sandbox:

- Gửi email/SMS/push notification.
- Thanh toán, hoàn tiền, tạo hóa đơn hoặc gọi đối tác.
- Phát message vào topic production.
- CronJob, scheduler, worker định kỳ và tác vụ đồng bộ.
- Webhook hoặc callback có thể tác động hệ thống ngoài.

Nếu Green dùng chung queue production hoặc tự chạy scheduled job, nó có thể xử lý dữ liệu thật dù chưa nhận traffic web. Hãy xác định rõ consumer nào được phép hoạt động, dùng leader election/lock ra sao và thời điểm chuyển quyền xử lý. Có thể giữ worker Green ở trạng thái pause cho đến cutover.

Feature flag nên phản ánh rõ trạng thái trước và sau cutover. Việc bật flag có thể phụ thuộc schema, quyền và dependency mới; không bật chỉ vì Pod đã Ready.

## 5. Chuẩn bị runtime, quyền và hạ tầng cho Green

### 5.1. Runtime phải tương đương với môi trường đích

Green cần có runtime phù hợp với artifact và tải dự kiến:

- Kubernetes version, API version, node OS và CPU architecture.
- Container runtime, base image, JVM/Node/Python/.NET runtime nếu ứng dụng phụ thuộc.
- Namespace, service account, security context và Pod Security policy.
- Requests/limits, node selector, taints/tolerations, affinity và topology spread.
- Storage class, PVC, CSI driver, volume permission và mount path.
- DNS, CNI, ingress controller, service mesh sidecar và certificate.

Nếu Blue và Green ở hai cluster, so sánh version, policy, admission webhook, node pool, storage, DNS và network. Nếu cùng cluster, vẫn cần kiểm tra quota, network policy và resource contention giữa hai nhóm.

### 5.2. Identity và quyền truy cập

Phân biệt:

1. **Deployer identity:** quyền tạo Green, cập nhật route và đọc trạng thái triển khai.
2. **Runtime identity:** quyền mà Pod Green sử dụng để đọc secret, truy cập database, queue, object storage và cloud API.
3. **Operator identity:** quyền phê duyệt cutover hoặc rollback trong trường hợp cần can thiệp.

Kiểm tra quyền theo nguyên tắc tối thiểu. Green có thể cần workload identity hoặc IAM role riêng để thử nghiệm, nhưng quyền production cần được cấp đúng thời điểm. Không cấp quyền quản trị rộng chỉ để làm smoke test.

Với Kubernetes, các lệnh đọc sau giúp xác minh context và một số quyền RBAC:

~~~bash
kubectl config current-context
kubectl -n prod auth can-i get deployments
kubectl -n prod auth can-i create deployments
kubectl -n prod auth can-i get secrets
kubectl -n prod auth can-i patch services
kubectl -n prod auth can-i get endpointslices
~~~

Chạy bằng đúng identity của pipeline hoặc danh tính kiểm tra được ủy quyền. Kết quả can-i không xác nhận được mọi admission policy, cloud IAM, network permission hay quyền database; cần kiểm tra các lớp đó riêng.

### 5.3. Network và traffic path

Green cần được kiểm tra trước khi public traffic được chuyển tới. Có thể cung cấp:

- Internal Service hoặc private load balancer chỉ cho phép tester truy cập.
- Gateway route nội bộ có header hoặc hostname kiểm thử.
- Service mesh route tới subset green nhưng chưa thêm vào public weighted route.
- Synthetic test chạy trong cùng network zone với ứng dụng.

Xác minh DNS, TCP, TLS, certificate, SNI, firewall/security group, NetworkPolicy, egress allowlist và quyền xác thực. Kiểm tra từ đúng network namespace hoặc runner có đường đi tương tự Pod. Lệnh curl từ laptop không chứng minh Pod Green truy cập được dependency.

## 6. Chuẩn bị dependencies đúng phiên bản

### 6.1. Lập dependency matrix

Một release thường phụ thuộc nhiều thành phần ngoài image. Lập ma trận phiên bản để xác định Green cần gì và dependency đó đang ở trạng thái nào.

| Dependency | Thông tin cần chốt | Kiểm tra với Green |
| --- | --- | --- |
| Database | Engine/version, schema revision, migration, connection policy | Đăng nhập được, quyền đúng, truy vấn cần thiết hoạt động và schema tương thích |
| Cache | Engine/version, key prefix, TTL, serialization format | Không đọc nhầm namespace/key của release khác; cache có thể warm-up |
| Queue/event bus | Broker, topic, schema/contract, ACL, consumer group | Producer/consumer hiểu message và không xử lý trùng |
| API nội bộ | Host, API version, authentication, timeout, rate limit | Contract tương thích và route đúng môi trường |
| Payment/email/SMS | Endpoint, credential version, idempotency, sandbox/live mode | Không tạo side effect thật trong test; quyền và quota đủ khi cutover |
| Object storage | Bucket/container, region, encryption, IAM, lifecycle | Đọc/ghi đúng vị trí và không lẫn dữ liệu giữa môi trường |
| Identity provider | Issuer, audience, client ID, certificate/JWKS | Token được xác minh và callback/redirect URI hợp lệ |
| Telemetry | Metrics/log/trace endpoint, tenant, labels | Green xuất hiện riêng trên dashboard và alert |

Ghi cả phiên bản lẫn endpoint và phạm vi dữ liệu. Chỉ ghi “database hoạt động” là chưa đủ nếu Green đang kết nối nhầm database staging hoặc nhầm schema.

### 6.2. Chọn mô hình dữ liệu: dùng chung hay tách riêng

Có hai cách tổ chức thường gặp:

**Dùng chung database hoặc data service:** Blue và Green cùng đọc/ghi một nguồn dữ liệu. Cách này giảm độ phức tạp đồng bộ, nhưng đòi hỏi schema và dữ liệu tương thích với cả hai phiên bản trong thời gian overlap. Smoke test Green cần dùng dữ liệu thử nghiệm an toàn, tránh ghi side effect vào giao dịch thật.

**Mỗi môi trường có database riêng:** Green dùng bản sao, replica hoặc database được dựng riêng. Cách này cô lập thử nghiệm tốt hơn nhưng cần kế hoạch đồng bộ, kiểm tra replication lag, consistency, cutover write path và xử lý dữ liệu phát sinh trong thời gian chuyển đổi. Một bản copy cũ không đủ nếu dữ liệu production thay đổi liên tục.

Không nên tự động nhân đôi mọi database chỉ vì nhân đôi ứng dụng. Chọn mô hình theo yêu cầu nhất quán, thời gian cutover, dung lượng và khả năng chịu mất dữ liệu. Nếu dùng chung database, hãy kiểm thử backward/forward compatibility. Nếu dùng database riêng, hãy diễn tập đồng bộ và chuyển quyền ghi.

### 6.3. Schema migration và cửa sổ rollback

Blue và Green thường tồn tại cùng lúc. Nếu cả hai cùng truy cập một database, schema cần hỗ trợ phiên bản đang phục vụ và phiên bản mới trong thời gian chuyển đổi, kể cả khi traffic đã chuyển nhưng Blue còn giữ lại để rollback.

Áp dụng mô hình Expand–Migrate–Contract:

1. **Expand:** thêm cột, bảng hoặc field mới theo cách không phá phiên bản hiện tại.
2. **Migrate:** backfill dữ liệu theo lô, kiểm tra invariant và theo dõi tải database.
3. **Switch:** chuyển traffic sang Green khi ứng dụng và dữ liệu đạt tiêu chí.
4. **Observe:** giữ Blue và schema cũ đủ lâu cho cửa sổ rollback.
5. **Contract:** chỉ xóa cấu trúc cũ trong một release sau khi Blue, job cũ, consumer và client cũ không còn cần đến.

Nếu Green ghi giá trị mà Blue không hiểu, rollback route về Blue có thể khiến ứng dụng lỗi dù Blue vẫn chạy tốt trước cutover. Kiểm tra cả schema lẫn **giá trị dữ liệu thực tế** được sinh ra bởi Green.

### 6.4. Queue, worker và scheduled job

Khi Blue và Green cùng tồn tại, hai nhóm consumer có thể cùng đọc queue hoặc chạy cùng một job. Cần quyết định:

- Chỉ Blue được consume trước cutover, hay Green có thể consume với consumer group riêng?
- Nếu Green consume thử, message có được xử lý thật hay chỉ được replay trong môi trường cô lập?
- Ai giữ lock cho tác vụ độc quyền?
- Làm sao tránh gửi email, thanh toán hoặc phát event hai lần?
- Khi cutover, consumer group/offset được chuyển như thế nào?

Dùng idempotency, deduplication, lease/leader election và cơ chế pause/resume phù hợp. Đừng chỉ scale worker Green lên 0 mà quên CronJob hoặc scheduler có thể tự tạo Pod mới.

## 7. Bảo đảm Green có đủ capacity để nhận toàn bộ traffic

Blue-Green thường cần hai nhóm ứng dụng chạy song song trong thời gian chuẩn bị và quan sát. Green phải có khả năng chịu tải sau cutover, không chỉ đủ tài nguyên cho smoke test.

Ước tính:

- Nếu Blue có N replica, Green thường cần chuẩn bị capacity cho N replica hoặc số lượng được tính theo tải production và SLO.
- Tổng CPU/memory requests của hai nhóm cùng tồn tại gần bằng tổng requests Blue cộng Green.
- Cần thêm headroom cho sidecar, ingress/gateway, cache warm-up, connection pool, HPA và tác vụ migration.
- Cloud quota có thể giới hạn số load balancer, target, IP, volume hoặc instance.
- Database/queue cũng cần capacity cho quá trình Green khởi động, cache cold và tăng connection đồng thời.

Ví dụ: Blue có 8 Pod, mỗi Pod request 500m CPU và 1 GiB memory. Green dự kiến cũng có 8 Pod với requests tương tự. Trong giai đoạn overlap, riêng hai nhóm ứng dụng cần khoảng 8 CPU và 16 GiB memory requests, chưa tính sidecar, hệ thống và phần dự phòng. Nếu node pool chỉ đủ capacity cho Blue, Green có thể ở trạng thái Pending và cutover không thể diễn ra.

Kiểm tra trên Kubernetes:

~~~bash
kubectl -n prod get resourcequota
kubectl -n prod describe resourcequota
kubectl -n prod get limitrange
kubectl get nodes
kubectl describe nodes
kubectl top nodes
kubectl -n prod get hpa
kubectl -n prod get pdb
kubectl -n prod get pods -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Lưu ý scheduler quyết định theo requests và allocatable, không chỉ CPU/memory usage trung bình. Kiểm tra node affinity, taints, topology spread, Pod IP, volume attach limit, zone capacity và thời gian autoscaler bổ sung node. Không coi autoscaling là tài nguyên tức thời nếu chưa đo thời gian đáp ứng.

### 7.1. Yêu cầu chuẩn bị khác nhau giữa các chiến lược

| Chiến lược | Trọng tâm chuẩn bị | Khác biệt khi chuẩn bị môi trường |
| --- | --- | --- |
| **Recreate** | Cửa sổ downtime, dừng/drain nhóm cũ và khởi động nhóm mới | Thường không cần giữ hai nhóm ứng dụng cùng chạy; phải chấp nhận khoảng không có endpoint |
| **Rolling Update** | Tương thích giữa Pod cũ và mới, maxSurge, readiness và capacity theo từng đợt | Một Deployment có thể đồng thời có hai phiên bản; config và data contract phải hỗ trợ giai đoạn chồng lấn |
| **Blue-Green** | Dựng đầy đủ môi trường Green và xác minh trước cutover | Cần capacity gần bằng một môi trường phục vụ hoàn chỉnh, route riêng để test và kế hoạch giữ Blue cho rollback |
| **Canary** | Nhóm canary nhỏ, weighted routing và telemetry theo phiên bản | Cần cơ chế chia traffic và health gate theo tỷ trọng; dependency dùng chung vẫn có thể chịu side effect của canary |

Blue-Green đòi hỏi Green sẵn sàng nhận toàn bộ traffic tại thời điểm cutover. Vì vậy, một nhóm nhỏ đủ cho smoke test chưa chắc đủ capacity cho production. Nếu muốn dùng Green theo từng phần traffic trước cutover, cần xác định đó là cơ chế kiểm tra nội bộ hoặc một quy trình Canary có weighted routing và tiêu chí riêng.

## 8. Tạo và xác minh Green trên Kubernetes

### 8.1. Tách nhóm Green khỏi Blue

Một cách triển khai là dùng label track để phân biệt hai Deployment. Blue đang phục vụ qua Service chính; Green có Service nội bộ riêng để smoke test.

Ví dụ Deployment Green:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-green
  namespace: prod
spec:
  replicas: 4
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: orders
      track: green
  template:
    metadata:
      labels:
        app: orders
        track: green
        app-version: v2.4.0
      annotations:
        release-id: orders-2.4.0-build-1842
        config-revision: orders-prod-r17
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders
          image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config-r17
            - secretRef:
                name: orders-secret-r8
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

Digest, release ID và tên ConfigMap/Secret là chỗ giữ chỗ hoặc ví dụ. Thay bằng giá trị đã được pipeline xác nhận. Label selector của Deployment phải khớp với label trong Pod template.

Service nội bộ cho Green:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-green
  namespace: prod
spec:
  selector:
    app: orders
    track: green
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Service chính có thể đang chọn track=blue. Green Service cho phép tester trong mạng nội bộ gọi Green mà không đổi route người dùng. Kiểm soát quyền truy cập Service này và tránh công khai nó qua Ingress ngoài ý muốn.

### 8.2. Kiểm tra rollout và endpoint Green

~~~bash
kubectl -n prod apply -f orders-green.yaml
kubectl -n prod rollout status deployment/orders-green --timeout=5m
kubectl -n prod get deployment orders-green
kubectl -n prod get pods -l app=orders,track=green -o wide
kubectl -n prod describe deployment orders-green
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders-green
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Kiểm tra:

- Đủ số replica desired, updated, ready và available.
- Pod chạy đúng image digest và config revision.
- Không có ImagePullBackOff, CrashLoopBackOff, Pending hoặc probe failure.
- EndpointSlice chứa đúng Pod Green Ready.
- Pod có đúng ServiceAccount, security context, resource requests và node placement.
- Log, metrics và trace có release ID hoặc nhãn track=green.

### 8.3. Kiểm tra đường truy cập nội bộ

Có thể gọi Service Green từ một Pod kiểm thử trong namespace:

~~~bash
kubectl -n prod run green-check --rm -it --restart=Never --image=curlimages/curl -- +  curl -fsS http://orders-green/health/ready
~~~

Image curl trong ví dụ cần được cho phép trong registry policy của tổ chức. Nếu cluster không cho phép chạy Pod tạm, dùng runner hoặc công cụ kiểm tra đã được phê duyệt. Không đưa token hoặc credential thật vào command line hay output.

Readiness chỉ xác nhận điều kiện phục vụ do ứng dụng định nghĩa. Tiếp tục chạy smoke test đọc/ghi an toàn, xác minh API contract, truy cập dependency và kết quả nghiệp vụ. Tránh tạo giao dịch thật hoặc gửi side effect trong lúc kiểm thử.

## 9. Smoke test, health gate và quan sát trước cutover

### 9.1. Kiểm tra theo nhiều lớp

| Nhóm kiểm tra | Ví dụ | Bằng chứng đạt |
| --- | --- | --- |
| Process và Pod | Startup, readiness, liveness, restart | Pod ổn định, đủ replica Ready |
| Network | DNS, TCP, TLS, route nội bộ | Green truy cập đúng dependency qua đường mạng dự kiến |
| Identity | ServiceAccount, workload identity, IAM | Đọc được đúng secret và gọi API được cấp quyền |
| Application | Health endpoint, API contract, smoke test | Request hợp lệ, response và mã lỗi đúng |
| Data | Schema, bản ghi mẫu, transaction, invariant | Đọc/ghi an toàn, không sai lệch dữ liệu |
| Dependency | DB, queue, cache, storage, external API | Đúng endpoint/version, quota và latency phù hợp |
| Observability | Metrics, log, trace, dashboard, alert | Phân biệt Green với Blue và truy được release ID |
| Capacity | CPU/memory, connection, queue, latency | Green có thể chịu tải mục tiêu sau cutover |

### 9.2. Smoke test không được gây tác động production ngoài dự kiến

Ưu tiên test:

- Read-only endpoint và truy vấn có giới hạn.
- Tenant hoặc dữ liệu synthetic được đánh dấu rõ.
- Payment/email/webhook sandbox hoặc mock.
- Transaction có rollback trong database test; nếu dùng production database thì phải được thiết kế an toàn và phê duyệt.
- Consumer/worker Green ở trạng thái pause cho đến thời điểm chuyển quyền.

Nếu Green dùng chung database production, một lệnh tạo đơn thử có thể trở thành dữ liệu thật, gửi message thật hoặc kích hoạt hóa đơn. Cần xác định side effect của từng API trước khi gọi.

### 9.3. Đặt health gate trước khi chuyển traffic

Trước cutover, thống nhất tiêu chí PASS như:

- Tất cả replica Green Ready liên tục trong một khoảng thời gian đủ quan sát.
- Smoke test qua internal route thành công.
- Tỷ lệ 5xx, timeout và p95/p99 latency nằm trong SLO hoặc ngưỡng đã phê duyệt.
- Không có lỗi migration, DB lock bất thường, queue backlog tăng hoặc lỗi xác thực.
- Metrics và log được thu thập; alert có thể phân biệt release Green.
- Đã xác nhận đủ capacity cho 100% traffic dự kiến.
- Người chịu trách nhiệm cutover và người quyết định rollback đang sẵn sàng.

Không dùng một con số health gate chung cho mọi hệ thống. Chọn ngưỡng dựa trên baseline, SLO, lưu lượng và độ nhạy nghiệp vụ.

## 10. Chuẩn bị cutover và giữ Blue cho rollback

### 10.1. Trước khi chuyển

1. Chốt release manifest, image digest, config revision, secret references và dependency matrix.
2. Xác nhận Green đã vượt qua health gate và có capacity nhận toàn bộ tải.
3. Kiểm tra database/schema/data compatibility với cả Blue và Green.
4. Xác định cách chuyển route: Service selector, ingress, gateway, service mesh hay cloud load balancer.
5. Kiểm tra connection draining, session affinity, WebSocket, long polling, DNS cache và request đang mở.
6. Xác định thời gian quan sát, ngưỡng rollback và người có quyền thực hiện.
7. Giữ Blue và artifact/config cũ ở trạng thái có thể khởi động lại trong cửa sổ rollback.

### 10.2. Chuyển selector Service trong Kubernetes

Ví dụ Service chính ban đầu trỏ tới Blue:

~~~yaml
spec:
  selector:
    app: orders
    track: blue
~~~

Sau khi Green đạt yêu cầu, cập nhật selector:

~~~yaml
spec:
  selector:
    app: orders
    track: green
~~~

Đây là hai trạng thái của cùng một Service, không phải hai manifest hoàn chỉnh để apply đồng thời. Sau khi đổi selector, kiểm tra EndpointSlice và gửi request qua public route. Việc cập nhật endpoint không có nghĩa mọi kết nối đang mở lập tức chuyển sang Green; cần xem xét connection draining, session và thời gian cập nhật của gateway/load balancer.

Với cloud load balancer hoặc service mesh, thay selector bằng cập nhật backend pool/target group hoặc route tương ứng. Xác minh cấu hình đã được controller nhận và traffic thực sự đi tới Green trước khi kết luận cutover hoàn tất.

### 10.3. Quan sát sau cutover

Theo dõi cùng một tập chỉ số trên Blue và Green:

- Request rate, 4xx/5xx, timeout và p95/p99 latency.
- Tỷ lệ nghiệp vụ thành công, giao dịch trùng, lỗi thanh toán hoặc đơn hàng thất bại.
- CPU/memory, throttling, restart và autoscaling.
- Database connection, lock, slow query và replication lag.
- Queue lag, dead-letter, retry và worker activity.
- Log/trace theo release ID, track và config revision.

Giữ Blue đủ lâu để có thể quay lại. Không scale về 0 hoặc xóa Blue ngay sau khi route chuyển thành công nếu cửa sổ rollback chưa kết thúc. Ngược lại, không để hai nhóm cùng chạy scheduled job hoặc consumer độc quyền mà không có cơ chế điều phối.

### 10.4. Rollback route về Blue

Nếu Green vượt ngưỡng lỗi, chuyển Service selector hoặc route về Blue, sau đó xác minh endpoint và request thực tế. Ví dụ trạng thái quay về:

~~~yaml
spec:
  selector:
    app: orders
    track: blue
~~~

Route rollback chỉ giải quyết hướng request. Nó không tự đảo schema, bản ghi, message, email, thanh toán hoặc side effect do Green đã tạo. Trước khi quay về, kiểm tra Blue có đọc được dữ liệu do Green ghi hay không. Nếu không, cần dừng thay đổi dữ liệu, đánh giá roll forward hoặc quy trình phục hồi dữ liệu.

## 11. Các lỗi thường gặp khi chuẩn bị Green

| Triệu chứng | Nguyên nhân | Cách phòng ngừa |
| --- | --- | --- |
| Green chạy sai code dù tag giống nhau | Tag registry bị ghi đè, digest khác | Pin image digest và đối chiếu release manifest |
| Pod Ready nhưng gọi API phụ thuộc bị 403 | Workload identity hoặc IAM của Green thiếu quyền | Kiểm tra runtime identity và policy trên từng dependency |
| Green kết nối nhầm database | ConfigMap/Secret tham chiếu sai endpoint hoặc namespace | Version hóa config, kiểm tra endpoint và schema trước smoke test |
| Green dùng certificate cũ/hết hạn | Secret version hoặc trust store không đồng bộ | Kiểm tra certificate chain, expiry và secret reference |
| Green không schedule được | Thiếu CPU/memory, quota, IP hoặc node placement | Tính overlap capacity theo node/zone và cloud quota trước khi tạo |
| Smoke test làm phát sinh đơn thật | Green dùng chung DB/queue và side effect production | Dùng dữ liệu synthetic, sandbox, pause worker và kiểm soát API test |
| Green nhận traffic nhưng lỗi tăng | Health gate chỉ kiểm tra Pod, không kiểm tra nghiệp vụ/capacity | Smoke test qua route thực, kiểm tra tải và telemetry theo release |
| Rollback về Blue nhưng vẫn lỗi | Green đã ghi schema/value mà Blue không hiểu | Duy trì tương thích dữ liệu và kiểm thử rollback trước cutover |
| Cả Blue và Green cùng gửi email/job | Worker hoặc CronJob chạy ở cả hai môi trường | Chỉ định owner, leader lock, pause/resume và idempotency |

## 12. Bài thực hành: chuẩn bị Green cho dịch vụ orders

**Bối cảnh:** Blue đang chạy orders v1 với bốn replica. Đội chuẩn bị Green cho orders v2, dùng image mới, ConfigMap revision mới, Secret tham chiếu mới và một schema database đã được mở rộng. Green phải vượt qua kiểm tra trước khi nhận traffic người dùng.

### Phần A – Lập release manifest

1. Ghi release version, commit, build ID và image digest.
2. Ghi config revision, secret references, runtime và schema revision.
3. Liệt kê dependency endpoint, API version, queue/topic, cache và quyền IAM.
4. So sánh release manifest của Blue và Green để xác định khác biệt có chủ đích.

**Kết quả cần ghi:** một bản release manifest không chứa secret value và có thể truy vết tới artifact đã kiểm thử.

### Phần B – Dựng Green

1. Tạo Deployment orders-green với label track=green.
2. Tham chiếu image digest đã duyệt và ConfigMap/Secret đúng revision.
3. Cấu hình requests/limits, service account, probes và graceful shutdown.
4. Tạo Service nội bộ orders-green để kiểm tra mà không thay public route.
5. Chờ rollout hoàn tất và xác minh EndpointSlice chứa đúng Pod Ready.

**Kết quả cần ghi:** digest, config revision, Pod status, endpoint, node placement và lỗi đã xử lý.

### Phần C – Xác minh dependency và dữ liệu

1. Kiểm tra DNS/TLS và quyền truy cập database, queue, cache, storage.
2. Xác nhận Green dùng đúng schema và đọc được dữ liệu hiện tại.
3. Chạy smoke test an toàn, dùng synthetic record hoặc tenant kiểm thử.
4. Kiểm tra worker/CronJob và bảo đảm không phát sinh side effect ngoài ý muốn.
5. Đo CPU/memory, connection pool, latency và khả năng nhận toàn bộ tải.

**Kết quả cần ghi:** dependency matrix với PASS/FAIL, bằng chứng và người sở hữu từng mục.

### Phần D – Diễn tập cutover và rollback

1. Gửi request qua internal Green Service và kiểm tra log/metrics theo release ID.
2. Xác nhận health gate và người phê duyệt cutover.
3. Trong môi trường lab, chuyển public Service/gateway sang Green.
4. Kiểm tra request thực, endpoint và telemetry sau chuyển.
5. Mô phỏng lỗi, chuyển route về Blue và kiểm tra Blue đọc được dữ liệu Green đã ghi.
6. Đo thời gian cutover/rollback và ghi rõ giới hạn của việc đảo dữ liệu.

**Tiêu chí hoàn thành:** người học chứng minh Green chạy đúng artifact, config và dependency; kiểm tra được sức khỏe, dữ liệu và capacity trước cutover; chuyển traffic có kiểm soát; và giải thích được điều kiện để rollback an toàn.

## 13. Checklist chuẩn bị môi trường Green

### Artifact và cấu hình

- [ ] Image/package đã được build, kiểm thử và định danh bằng digest/checksum.
- [ ] Release manifest có commit, build ID, config revision và schema revision.
- [ ] ConfigMap/Secret tham chiếu đúng revision; không ghi secret value vào file/log.
- [ ] Feature flag và external integration ở trạng thái phù hợp trước cutover.
- [ ] Artifact và cấu hình Blue còn sẵn sàng cho rollback.

### Runtime và quyền

- [ ] Cluster/namespace/runtime version và CPU architecture phù hợp.
- [ ] ServiceAccount, workload identity, IAM/RBAC và registry pull được xác minh.
- [ ] Requests/limits, node placement, storage và policy bảo mật phù hợp.
- [ ] DNS, TLS, firewall, NetworkPolicy, ingress/gateway và service mesh sẵn sàng.

### Dependencies và dữ liệu

- [ ] Database/schema revision và dữ liệu tương thích với Blue trong cửa sổ rollback.
- [ ] Queue, consumer, CronJob và scheduler có kế hoạch pause/resume/ownership.
- [ ] Cache, object storage, identity provider và API ngoài trỏ đúng endpoint.
- [ ] Smoke test không tạo side effect production ngoài dự kiến.
- [ ] Backup/restore, RPO/RTO và kế hoạch roll forward đã rõ.

### Health, capacity và cutover

- [ ] Green đủ replica Ready và EndpointSlice đúng.
- [ ] Health check, smoke test, metrics/log/trace và dashboard hoạt động.
- [ ] Capacity đủ cho toàn bộ traffic dự kiến và phần headroom cần thiết.
- [ ] Route nội bộ và public route được phân biệt; cutover/rollback đã diễn tập.
- [ ] Có ngưỡng dừng, người phê duyệt, người rollback và cửa sổ giữ Blue.

**Ghi nhớ:** Blue-Green chỉ phát huy tác dụng khi Green được chuẩn bị như một môi trường production hoàn chỉnh. Artifact phải đúng digest, cấu hình phải đúng revision, runtime và quyền phải phù hợp, dependency phải tương thích, dữ liệu phải an toàn và capacity phải đủ để nhận tải. Chỉ chuyển traffic sau khi các điều kiện này được kiểm chứng; giữ Blue trong cửa sổ rollback và nhớ rằng chuyển route không tự hoàn tác dữ liệu hay side effect của Green.
