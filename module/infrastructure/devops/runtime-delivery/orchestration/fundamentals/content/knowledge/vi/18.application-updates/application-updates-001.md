# Sử dụng image và cấu hình có phiên bản xác định để cập nhật

## Vì sao cần cố định phiên bản khi triển khai?

Một bản triển khai chỉ có thể lặp lại và khôi phục đáng tin cậy khi người vận hành biết chính xác mã ứng dụng và cấu hình nào đã được sử dụng. Nếu Deployment tham chiếu image bằng một tag có thể bị ghi đè, hoặc Pod đọc ConfigMap luôn mang cùng tên nhưng nội dung thay đổi theo thời gian, hai lần triển khai cùng một manifest có thể chạy hai bộ nội dung khác nhau.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, cập nhật ứng dụng là thay đổi có kiểm soát đối với Pod template. Kubernetes tạo ReplicaSet mới khi template thay đổi, sau đó điều phối rollout theo chiến lược của Deployment. Muốn rollout có thể truy vết và rollback đáng tin cậy, cần xác định phiên bản image, ConfigMap, Secret và các tham số triển khai mà Pod thực sự sử dụng.

Một bản phát hành có thể được mô tả bằng các thành phần:

- **Image reference:** repository cùng tag hoặc digest xác định image.
- **Configuration revision:** tên hoặc phiên bản của ConfigMap, Secret và cấu hình bên ngoài.
- **Pod template revision:** template của Pod được lưu trong Deployment và ReplicaSet.
- **Release metadata:** mã build, commit, thời điểm phát hành và thông tin truy vết không chứa bí mật.

Nguyên tắc quan trọng là mỗi bản phát hành phải tham chiếu tới các đầu vào xác định. Khi cần rollback, hệ thống có thể quay lại image và cấu hình đã dùng trước đó, miễn là những tài nguyên phiên bản cũ vẫn còn tồn tại.

## 1. Image tag và image digest

Kubernetes nhận diện image bằng tên repository cùng tag hoặc digest. Hai cách tham chiếu này có mức độ xác định khác nhau.

| Cách tham chiếu | Ví dụ | Đặc điểm |
|---|---|---|
| Tag chung | registry.example.com/catalog:latest | Tag có thể được di chuyển sang nội dung image khác |
| Tag theo phiên bản | registry.example.com/catalog:2.4.1 | Dễ đọc và truy vết, nhưng registry vẫn có thể cho phép ghi đè tag |
| Tag theo build | registry.example.com/catalog:build-1842 | Hữu ích để liên hệ với pipeline, nhưng vẫn phụ thuộc chính sách bất biến của registry |
| Digest | registry.example.com/catalog@sha256:... | Xác định nội dung image theo digest; không phụ thuộc tag được di chuyển |

Tag giúp con người nhận biết phiên bản, nhưng không mặc nhiên bất biến. Nếu registry cho phép push một image khác lên cùng tag, Pod được tạo vào các thời điểm khác nhau có thể nhận nội dung khác nhau. Điều này làm khó việc tái tạo môi trường, điều tra sự cố và rollback.

Digest là mã băm của nội dung manifest image được tham chiếu. Khi dùng digest, kubelet yêu cầu đúng nội dung tương ứng với digest đó. Với image đa kiến trúc, digest có thể trỏ tới image index/manifest list; runtime chọn manifest phù hợp với kiến trúc node. Vì vậy, cùng một digest index có thể dẫn tới các layer khác nhau theo kiến trúc, nhưng vẫn thuộc cùng tập nội dung đã được định danh.

Ví dụ tham chiếu image bằng digest:

~~~yaml
containers:
  - name: catalog
    image: registry.example.com/store/catalog@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest trong ví dụ là placeholder minh họa định dạng, cần thay bằng digest thật do registry hoặc pipeline cung cấp. Không tự tạo digest hoặc lấy một chuỗi bất kỳ để thay thế.

### Khi nào nên dùng tag và khi nào nên dùng digest?

- Dùng tag phiên bản để hiển thị release dễ đọc trong tài liệu, dashboard hoặc metadata.
- Dùng digest trong Pod template để khóa nội dung image chính xác.
- Lưu quan hệ giữa tag phát hành, digest, commit và build trong release metadata.
- Bật chính sách registry ngăn ghi đè tag phát hành nếu quy trình tổ chức cần tag bất biến.
- Xác minh image đã được scan và ký theo quy trình supply chain trước khi triển khai.

Không dùng tag latest cho workload production nếu yêu cầu là tái tạo chính xác bản phát hành. Tag latest có thể được cập nhật mà không làm Pod template thay đổi, nên Deployment không nhất thiết tạo rollout mới.

## 2. imagePullPolicy và cách kubelet lấy image

Trường imagePullPolicy quy định khi nào kubelet yêu cầu runtime kéo image:

| Giá trị | Hành vi |
|---|---|
| Always | Kubelet yêu cầu runtime kiểm tra image với registry mỗi lần khởi chạy container; nếu image đã có sẵn theo digest tương ứng, các layer đã tải có thể được tái sử dụng |
| IfNotPresent | Chỉ kéo image khi image chưa có trên node |
| Never | Không kéo image; yêu cầu image đã có sẵn trên node, nếu không container không khởi chạy được |

Kubernetes đặt giá trị mặc định dựa trên image reference tại thời điểm đối tượng được tạo. Thông thường, tag latest hoặc không có tag dẫn tới Always; tag khác latest dẫn tới IfNotPresent; tham chiếu digest thường mặc định IfNotPresent. Giá trị đã được default vào Pod spec không tự thay đổi chỉ vì sau này người dùng sửa tag.

Với image được khóa bằng digest, IfNotPresent thường phù hợp vì nội dung không thay đổi theo digest. Always vẫn có thể được dùng nếu tổ chức muốn kiểm tra registry ở mỗi lần khởi chạy, nhưng nó không làm một digest bất biến trở nên chính xác hơn.

Không nhầm Always với việc tải lại toàn bộ layer mỗi lần. Runtime có thể dùng cache layer đã có, nhưng vẫn thực hiện việc resolve/kiểm tra tham chiếu với registry theo chính sách.

## 3. ConfigMap và Secret có phiên bản

Image chỉ là một phần của bản phát hành. Cùng một image có thể hoạt động khác nhau nếu cấu hình thay đổi. Nếu Pod tham chiếu một ConfigMap tên cố định và nội dung ConfigMap bị sửa tại chỗ, Pod mới có thể nhận cấu hình mới trong khi ReplicaSet cũ vẫn tham chiếu cùng tên.

Để mỗi release có cấu hình xác định, có thể tạo ConfigMap và Secret mới theo phiên bản hoặc mã release:

- catalog-config-v2-4-1
- catalog-db-v7
- catalog-tls-2026-12

Tên phiên bản nên dễ truy vết và không chứa dữ liệu nhạy cảm. Có thể dùng release ID hoặc checksum của cấu hình không bí mật. Không đưa giá trị bí mật, hash dễ suy đoán từ bí mật hoặc nội dung credential vào tên, label hay annotation.

### ConfigMap immutable

ConfigMap có thể đặt immutable: true để ngăn sửa đổi dữ liệu sau khi tạo:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v2-4-1
  namespace: store
immutable: true
data:
  APP_ENV: production
  LOG_LEVEL: info
  CACHE_PROFILE: balanced
  app.yaml: |
    request:
      timeoutSeconds: 5
    cache:
      warmupMode: critical-set
~~~

Khi cần thay đổi cấu hình, tạo ConfigMap mới với tên phiên bản mới rồi cập nhật Pod template để tham chiếu tên mới. Không thể chuyển immutable về false hoặc cập nhật data của đối tượng đã immutable. Cần giữ ConfigMap cũ trong thời gian còn cần rollback.

### Secret có phiên bản

Credential cũng có thể được quản lý theo version hoặc revision, nhưng giá trị thật phải được cung cấp qua secret manager hoặc pipeline an toàn:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db-v7
  namespace: store
type: Opaque
stringData:
  username: <injected-at-deploy-time>
  password: <injected-at-deploy-time>
~~~

Placeholder trong ví dụ không phải credential dùng được. Không commit Secret có giá trị thật vào Git. Nếu dùng External Secrets Operator hoặc Secrets Store CSI Driver, hãy xác định rõ workload đang tham chiếu version nào từ provider và cơ chế cập nhật/rotation của tích hợp đó.

## 4. Thay đổi ConfigMap có tự tạo rollout không?

Sửa nội dung ConfigMap hoặc Secret không làm Pod template của Deployment thay đổi. Vì vậy, Deployment controller không tự tạo ReplicaSet mới chỉ vì nội dung của đối tượng được tham chiếu thay đổi.

Cách Pod nhận cấu hình cũng khác nhau:

| Cách cung cấp cấu hình | Hành vi khi ConfigMap/Secret thay đổi |
|---|---|
| Environment variable | Giá trị trong môi trường của container đang chạy không tự thay đổi; cần tạo Pod mới để nhận giá trị mới |
| Volume mount thông thường | Kubelet có thể cập nhật nội dung projected volume sau một khoảng trễ; ứng dụng phải đọc lại file hoặc hỗ trợ reload |
| Volume mount qua subPath | Không nhận cập nhật tự động từ thay đổi ConfigMap/Secret |
| Tên ConfigMap/Secret theo version mới | Pod template được cập nhật để tham chiếu tên mới, tạo revision mới và rollout |

Với cấu hình quan trọng đối với hành vi ứng dụng, dùng tên đối tượng theo phiên bản thường giúp mỗi ReplicaSet tham chiếu một bộ cấu hình xác định. Cách này cũng làm cho rollback rõ ràng hơn.

### Checksum annotation cho cấu hình không bí mật

Một lựa chọn khác là tính checksum của nội dung cấu hình không bí mật rồi đưa checksum vào Pod template annotation. Khi nội dung thay đổi, checksum đổi và Deployment tạo revision mới:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256-<computed-config-checksum>"
~~~

Checksum phải được pipeline hoặc công cụ render tính từ nội dung cấu hình thực tế. Annotation nằm trong Pod template nên thay đổi của nó kích hoạt rollout. Không đặt nội dung ConfigMap vào annotation vì metadata có thể được đọc rộng hơn.

Với Secret, không đưa hash trực tiếp của mật khẩu hoặc token có entropy thấp vào annotation. Giá trị hash có thể bị dùng để kiểm tra đoán mật khẩu ngoại tuyến. Dùng version ID từ secret manager, một revision ID ngẫu nhiên hoặc cơ chế HMAC được quản lý khóa nếu cần trigger rollout.

## 5. Cập nhật image và cấu hình trong cùng một release

Một bản phát hành thường cần thay đổi đồng thời image và cấu hình. Nếu chỉ cập nhật một phần, có thể xuất hiện tổ hợp không tương thích, ví dụ image mới yêu cầu key cấu hình mới nhưng Pod vẫn dùng ConfigMap cũ.

Quy trình triển khai có thể chia thành các bước:

1. Build image từ commit đã xác định.
2. Scan, ký và push image vào registry.
3. Lấy digest thực tế của image sau khi push.
4. Tạo ConfigMap/Secret revision mới bằng cơ chế bảo vệ phù hợp.
5. Kiểm tra schema và tương thích giữa image với cấu hình mới.
6. Cập nhật Pod template để tham chiếu digest cùng các tên cấu hình mới.
7. Theo dõi rollout, readiness và lỗi ứng dụng.
8. Chỉ dọn tài nguyên cấu hình cũ khi không còn revision cần dùng để rollback.

Thứ tự này giúp bảo đảm các tài nguyên mà Pod mới cần đã tồn tại trước khi Deployment tạo Pod mới. Nếu Pod template tham chiếu ConfigMap hoặc Secret chưa tồn tại, Pod có thể không khởi động được.

### Sơ đồ phát hành

~~~mermaid
flowchart TD
    C[Commit source và config] --> B[Build image]
    B --> S[Scan, ký và push registry]
    S --> D[Lấy image digest]
    C --> V[Tạo ConfigMap/Secret revision]
    D --> T[Cập nhật Pod template]
    V --> T
    T --> R[Deployment tạo ReplicaSet mới]
    R --> H[Readiness và rollout checks]
    H --> Q{Release đạt yêu cầu?}
    Q -- Có --> A[Đánh dấu release thành công]
    Q -- Không --> U[Rollback về template trước]
~~~

Đối với Secret do hệ thống ngoài quản lý, bước tạo revision phải theo cơ chế của provider. Không sao chép credential thật vào file manifest chỉ để đồng bộ với image.

## 6. Ví dụ Deployment dùng image digest và ConfigMap theo phiên bản

Ví dụ dưới đây triển khai image bằng digest và tham chiếu ConfigMap cùng Secret có tên theo version:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
  labels:
    app: catalog
spec:
  replicas: 3
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
      annotations:
        release.example.com/id: "catalog-2.4.1-build-1842"
    spec:
      containers:
        - name: app
          image: registry.example.com/store/catalog@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          imagePullPolicy: IfNotPresent
          envFrom:
            - configMapRef:
                name: catalog-config-v2-4-1
          env:
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-db-v7
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-db-v7
                  key: password
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
~~~

Các tên ConfigMap, Secret và digest là ví dụ. Trước khi apply Deployment, pipeline phải tạo hoặc xác minh các đối tượng cấu hình tương ứng trong namespace store. Release annotation là metadata để truy vết, không phải nguồn xác thực image; digest mới là tham chiếu xác định nội dung image.

Với Deployment này:

- Image digest xác định nội dung image.
- ConfigMap versioned cung cấp cấu hình không bí mật.
- Secret versioned xác định bộ credential được tham chiếu.
- Release ID liên hệ Pod template với bản build.
- Mọi thay đổi image digest, tên ConfigMap, tên Secret hoặc annotation trong Pod template đều tạo revision Deployment mới.

Nếu chỉ thay nội dung của ConfigMap cùng tên mà không thay Pod template, Deployment không tự tạo revision. Đây là lý do nên dùng versioned object hoặc checksum trigger.

## 7. Theo dõi revision và rollout

Deployment quản lý ReplicaSet theo Pod template. Khi Pod template thay đổi, controller tạo ReplicaSet mới và điều chỉnh số replica giữa ReplicaSet cũ và mới theo chiến lược rollout.

Các lệnh thường dùng:

~~~bash
# Xem image hiện tại trong Deployment
kubectl get deployment catalog -n store -o wide

# Xem Pod và image thực tế trong Pod spec
kubectl get pods -n store -l app=catalog -o wide
kubectl describe pod <pod-name> -n store

# Xem các ReplicaSet thuộc rollout
kubectl get replicasets -n store -l app=catalog

# Theo dõi rollout
kubectl rollout status deployment/catalog -n store

# Xem lịch sử revision
kubectl rollout history deployment/catalog -n store

# Xem chi tiết một revision
kubectl rollout history deployment/catalog -n store --revision=3
~~~

Rollout status cho biết tiến độ đạt trạng thái mong muốn, nhưng cần kết hợp readiness, log, metric và kiểm tra chức năng. Một Pod Ready không chứng minh mọi luồng nghiệp vụ đều đúng; readiness endpoint chỉ phản ánh điều kiện do ứng dụng định nghĩa.

### Pod template là cơ sở tạo revision

Deployment revision được tạo khi Pod template thay đổi. Thay đổi trường ngoài template, như số replicas, không nhất thiết tạo revision mới. Thay đổi nội dung ConfigMap mà Pod tham chiếu theo tên cũ cũng không làm Pod template thay đổi.

Annotation release ID trong template giúp người vận hành liên hệ ReplicaSet với bản build hoặc release. Không đưa thông tin nhạy cảm vào annotation.

## 8. Rollback cần giữ lại image và cấu hình cũ

Có thể rollback Deployment về revision trước:

~~~bash
kubectl rollout undo deployment/catalog -n store

# Hoặc chọn revision cụ thể
kubectl rollout undo deployment/catalog -n store --to-revision=3
~~~

Rollback thay đổi Pod template về nội dung của revision được chọn. Nó không tự khôi phục dữ liệu database, không đảo ngược migration schema và không khôi phục nội dung ConfigMap/Secret nếu đối tượng cũ đã bị sửa hoặc xóa.

Với versioned ConfigMap và Secret, revision cũ tiếp tục tham chiếu đúng tên cũ. Do đó, cần giữ các đối tượng này cho tới khi thời hạn rollback kết thúc và không còn ReplicaSet/Pod nào cần dùng.

Nếu dùng một ConfigMap cùng tên và cập nhật nội dung tại chỗ, rollback Deployment có thể vẫn trỏ tới tên đó nhưng nhận nội dung mới. Khi đó rollback Pod template không khôi phục cấu hình cũ. Đây là một trong những lý do versioned configuration có giá trị vận hành.

### revisionHistoryLimit không dọn ConfigMap/Secret

revisionHistoryLimit giới hạn số ReplicaSet cũ mà Deployment giữ lại trong lịch sử. Nó không tự động xóa ConfigMap, Secret hoặc tài nguyên ngoài được Pod tham chiếu. Cần có quy trình dọn riêng, có kiểm tra tham chiếu từ Pod template, ReplicaSet, Job hoặc workload khác.

Không xóa ConfigMap/Secret cũ ngay sau khi rollout mới thành công nếu tổ chức vẫn cần khả năng rollback về revision cũ. Cũng không xóa Secret chỉ dựa trên việc tên không xuất hiện trong Pod hiện tại; ReplicaSet cũ có thể vẫn cần khi rollback.

## 9. Tương thích cấu hình và database schema

Image mới có thể yêu cầu một cấu hình mới hoặc schema database mới. Triển khai cần xét thứ tự và khả năng tương thích giữa phiên bản cũ và mới.

Một số nguyên tắc:

- **Backward-compatible config:** image mới nên đọc được cấu hình hiện tại trong giai đoạn chuyển tiếp nếu rollout có thể chạy song song hai phiên bản.
- **Expand-and-contract migration:** thêm trường hoặc bảng trước, triển khai ứng dụng tương thích cả schema cũ và mới, sau đó mới loại bỏ cấu trúc cũ ở một release riêng.
- **Feature flag:** bật hành vi mới sau khi code và cấu hình đã được triển khai ổn định.
- **Default an toàn:** nếu một key mới chưa có, ứng dụng nên có default rõ ràng hoặc fail fast với thông báo dễ chẩn đoán.
- **Validation trước rollout:** kiểm tra schema cấu hình, giá trị bắt buộc và phạm vi tương thích với image.

Không phải mọi thay đổi đều có thể rollback đơn giản. Một migration xóa hoặc biến đổi dữ liệu có thể không đảo ngược được. Với các thay đổi đó, cần backup, kế hoạch phục hồi và quy trình tương thích nhiều phiên bản.

## 10. Kiểm soát drift giữa khai báo và nội dung thực tế

Một manifest có thể giống nhau nhưng kết quả chạy khác nhau nếu tham chiếu tới đầu vào có thể thay đổi:

| Đầu vào | Nguồn drift | Biện pháp |
|---|---|---|
| Image tag | Registry cho phép ghi đè tag | Pin digest và bảo vệ tag |
| ConfigMap cùng tên | Nội dung được sửa tại chỗ | Versioned name hoặc checksum rollout |
| Secret cùng tên | Credential được rotation tại chỗ | Version ID hoặc tên version; xác định cơ chế reload |
| Secret manager alias | Alias trỏ tới secret version mới | Pin version nếu cần tái tạo chính xác; theo dõi provider revision |
| Helm values hoặc Kustomize input | Giá trị render thay đổi giữa môi trường | Lưu release artifact và cấu hình đã render an toàn |
| Admission mutation | Webhook thêm/sửa trường Pod | Quan sát Pod spec thực tế và lưu metadata phù hợp |

Để điều tra một Pod đang chạy, kiểm tra Pod spec, imageID do runtime báo cáo, tên ConfigMap/Secret được tham chiếu, release annotation và trạng thái cấu hình mà ứng dụng báo cáo. Tránh in nội dung Secret ra terminal chỉ để xác định version.

### ImageID và image reference

Trường image trong Pod spec là tham chiếu được khai báo. Trường imageID trong container status phản ánh định danh image mà runtime đã sử dụng, thường bao gồm digest. Khi cần xác minh nội dung image thực tế, so sánh imageID với digest được phê duyệt trong release record.

Ví dụ:

~~~bash
kubectl get pod <pod-name> -n store -o jsonpath="{.status.containerStatuses[*].imageID}"
~~~

Định dạng imageID phụ thuộc container runtime. Hãy kiểm tra kết quả thực tế thay vì giả định mọi runtime đều trả cùng một chuỗi.

## 11. Bảo đảm nguồn gốc và tính toàn vẹn của image

Pin digest xác định nội dung image nhưng không tự chứng minh image an toàn hoặc được build từ source đáng tin cậy. Quy trình supply chain có thể bổ sung:

- Scan lỗ hổng và license trước khi promote image.
- Sinh SBOM gắn với digest image.
- Ký image hoặc artifact và xác minh chữ ký ở pipeline/admission policy.
- Lưu provenance gồm commit, builder, workflow và tham số build.
- Giới hạn quyền push/pull và tách registry giữa môi trường build với production.
- Chặn image không đạt policy trước khi tạo workload.

Các bước này bổ sung bằng chứng về nguồn gốc và chất lượng. Không nên coi tag hoặc digest là thay thế cho scan, signature verification hay kiểm soát quyền registry.

## 12. Quy trình phát hành và rollback có thể lặp lại

Một quy trình phát hành có thể chuẩn hóa như sau:

1. Chọn commit và phiên bản cấu hình dự kiến.
2. Build image một lần, scan và push vào registry.
3. Lấy digest từ registry; lưu cùng tag dễ đọc, commit và build ID.
4. Tạo ConfigMap/Secret revision mới bằng kênh an toàn.
5. Render manifest để Pod template tham chiếu image digest và cấu hình versioned.
6. Kiểm tra manifest, policy, resource requests và quyền triển khai.
7. Apply thay đổi và theo dõi rollout.
8. Kiểm tra readiness, log, metrics và một số luồng nghiệp vụ.
9. Ghi lại release record gồm image digest, config revision, Deployment revision và kết quả xác minh.
10. Nếu lỗi, rollback Pod template về release record trước và xác minh các tài nguyên cấu hình cũ vẫn tồn tại.

Release record nên lưu metadata không bí mật, ví dụ:

~~~yaml
release:
  id: catalog-2.4.1-build-1842
  sourceCommit: 7f3a1c2
  image:
    reference: registry.example.com/store/catalog
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  configuration:
    configMap: catalog-config-v2-4-1
    secretRevision: catalog-db-v7
  deploymentRevision: 12
~~~

Đây là ví dụ metadata phát hành, không phải Kubernetes API object bắt buộc. Không lưu password, token hoặc private key trong release record. Nếu secret manager có revision ID, lưu ID đó thay vì nội dung bí mật.

## 13. Chẩn đoán lỗi khi cập nhật image hoặc cấu hình

Khi rollout không thành công, cần xác định lỗi xảy ra ở image pull, tham chiếu cấu hình, khởi động ứng dụng hay kiểm tra readiness:

~~~bash
# Xem trạng thái Deployment và rollout
kubectl describe deployment catalog -n store
kubectl rollout status deployment/catalog -n store

# Xem Pod, node và image
kubectl get pods -n store -l app=catalog -o wide

# Xem image và imageID của container
kubectl get pod <pod-name> -n store -o jsonpath="{range .status.containerStatuses[*]}{.name}{' '}{.image}{' '}{.imageID}{'\n'}{end}"

# Xem sự kiện và log
kubectl describe pod <pod-name> -n store
kubectl logs <pod-name> -n store -c app --previous

# Kiểm tra tên tài nguyên cấu hình
kubectl get configmaps -n store
kubectl get secrets -n store

# Xem ReplicaSet và lịch sử revision
kubectl get replicasets -n store -l app=catalog
kubectl rollout history deployment/catalog -n store
~~~

Không dùng lệnh in toàn bộ Secret ra terminal hoặc log. Chỉ cần xác minh tên, metadata, revision và quyền tham chiếu khi điều tra thông thường.

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| ImagePullBackOff | Sai repository/tag/digest, thiếu quyền registry hoặc registry không truy cập được | Kiểm tra image reference, pull secret, DNS/network và registry events |
| ErrImagePull | Image không tồn tại hoặc digest sai | Đối chiếu digest từ registry và release record |
| Pod CreateContainerConfigError | ConfigMap/Secret hoặc key tham chiếu không tồn tại | Kiểm tra tên, namespace và key trong Pod template |
| Pod dùng cấu hình cũ | Environment variable được tạo từ Pod cũ hoặc file chưa reload | Kiểm tra Pod UID, volume projection, subPath và cơ chế reload |
| Rollout không tạo ReplicaSet mới | Chỉ sửa nội dung ConfigMap/Secret cùng tên, Pod template không đổi | Dùng versioned reference hoặc checksum annotation |
| ReplicaSet mới không Ready | Image/config không tương thích, probe thất bại hoặc thiếu tài nguyên | Xem logs, events, startup/readiness và resource usage |
| Rollback nhưng hành vi vẫn mới | ConfigMap/Secret cũ đã bị ghi đè hoặc xóa | Khôi phục revision cấu hình đúng; giữ tài nguyên cũ cho rollback |
| Các Pod chạy image khác nhau | Dùng tag mutable, node cache khác nhau hoặc Pod thuộc revision khác | Kiểm tra imageID, digest và ReplicaSet của từng Pod |

## 14. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng latest trong production | Khó xác định nội dung image và tái tạo release | Pin digest |
| Ghi đè tag phiên bản | Cùng manifest có thể kéo nội dung khác | Registry immutability và digest |
| Sửa ConfigMap tại chỗ rồi chờ Deployment rollout | Pod template không đổi nên không có revision mới | Versioned ConfigMap hoặc checksum annotation |
| Dùng Secret cùng tên cho mọi credential revision | Rollback có thể nhận credential mới hoặc giá trị đã rotation | Version ID và quy trình rotation có kiểm soát |
| Xóa ConfigMap/Secret cũ ngay sau release | Rollback về revision cũ không khởi động được | Giữ tài nguyên theo retention policy |
| Dùng checksum trực tiếp của password | Có thể tạo tín hiệu kiểm tra đoán bí mật ngoại tuyến | Dùng secret revision ID hoặc HMAC có quản lý khóa |
| Chỉ kiểm tra rollout status | Bỏ sót lỗi nghiệp vụ dù Pod Ready | Kết hợp smoke test, metric và log |
| Gắn release ID ngoài Pod template | Không tạo revision để truy vết theo ReplicaSet | Đặt metadata release trong Pod template |

## 15. Tự kiểm tra mức độ hiểu

1. Vì sao image tag không bảo đảm nội dung bất biến? **Registry có thể cho phép ghi đè tag để trỏ tới image khác; digest mới khóa nội dung được tham chiếu.**
2. imagePullPolicy Always có nghĩa tải lại toàn bộ layer mỗi lần không? **Không. Runtime kiểm tra tham chiếu với registry nhưng có thể tái sử dụng layer đã cache.**
3. Sửa ConfigMap có tự tạo Deployment revision không? **Không. Pod template phải thay đổi, ví dụ tham chiếu tên version mới hoặc đổi checksum annotation.**
4. Vì sao nên dùng ConfigMap immutable và versioned? **Nó ngăn sửa đổi tại chỗ và giúp mỗi Pod template tham chiếu một cấu hình xác định.**
5. Rollback Deployment có khôi phục nội dung Secret đã bị ghi đè không? **Không. Rollback chỉ khôi phục Pod template; cần giữ Secret revision cũ hoặc khôi phục từ secret manager.**
6. Có nên đưa hash password vào annotation để trigger rollout không? **Không nên. Hash có thể bị dùng để kiểm tra đoán bí mật; hãy dùng revision ID an toàn hoặc HMAC được quản lý khóa.**
7. imageID giúp xác minh điều gì? **Nó cho biết định danh image runtime đã sử dụng; cần đối chiếu digest với release record được phê duyệt.**

Một bản cập nhật có thể tái tạo cần khóa cả image và cấu hình. Digest xác định nội dung image; ConfigMap/Secret theo version hoặc revision xác định dữ liệu cấu hình; Pod template kết nối chúng thành một Deployment revision. Khi rollout, hãy xác minh imageID, trạng thái Pod và hành vi ứng dụng. Khi rollback, phải bảo đảm image cùng tài nguyên cấu hình cũ vẫn còn và tương thích với dữ liệu đang tồn tại. Cách quản lý này giúp release có thể truy vết, so sánh và khôi phục theo đúng đầu vào đã được kiểm thử.
