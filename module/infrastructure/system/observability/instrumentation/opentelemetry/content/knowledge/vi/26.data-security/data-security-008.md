# Phân quyền cấu hình và hạn chế endpoint quản trị

OpenTelemetry Collector thường chạy với quyền đọc cấu hình, nhận telemetry từ ứng dụng và gửi dữ liệu tới backend. Ngoài OTLP receiver, Collector còn có thể mở các endpoint phục vụ health check và chẩn đoán như `health_check`, `pprof` hoặc `zpages`. Nếu quyền truy cập cấu hình quá rộng hoặc các endpoint quản trị bị mở ra mạng không tin cậy, người khác có thể thay đổi luồng telemetry, đọc thông tin vận hành hoặc lấy dữ liệu chẩn đoán nhạy cảm.

Quản trị an toàn cần tách rõ ba mặt phẳng: **quản lý cấu hình**, **truyền telemetry** và **quản trị/chẩn đoán**. Mỗi mặt phẳng có đối tượng truy cập và quyền khác nhau. Ứng dụng Java/Spring Boot cần quyền gửi OTLP tới receiver; người vận hành cần quyền xem trạng thái hoặc chẩn đoán theo quy trình; chỉ pipeline triển khai được phép cập nhật cấu hình Collector. Không cấp quyền rộng cho tất cả các bên chỉ vì chúng cùng nằm trong một cluster.

## Ba mặt phẳng truy cập

| Mặt phẳng | Thành phần | Ai cần truy cập | Nguyên tắc bảo vệ |
| --- | --- | --- | --- |
| Quản lý cấu hình | File cấu hình, ConfigMap, Secret, GitOps/CI/CD, quyền filesystem | Nhóm vận hành và pipeline triển khai được ủy quyền | Tách quyền đọc/ghi, review thay đổi, không nhúng credential vào file công khai. |
| Truyền telemetry | OTLP receiver, exporter, network giữa ứng dụng, agent, gateway và backend | Workload/Collector được phép gửi dữ liệu | TLS/mTLS, xác thực khi cần, NetworkPolicy và giới hạn nguồn truy cập. |
| Quản trị/chẩn đoán | `health_check`, `pprof`, `zpages`, internal telemetry | Probe và người vận hành có nhiệm vụ phù hợp | Bind vào loopback hoặc mạng riêng, không public, chỉ mở tạm thời khi chẩn đoán. |

OTLP receiver ở cổng 4317/4318 là data plane, không phải endpoint quản trị. `health_check`, `pprof` và `zpages` là các endpoint hỗ trợ vận hành; chúng không nên được đưa vào cùng Service/Ingress công khai với ứng dụng chỉ vì cần kiểm tra trạng thái.

## Phân quyền đọc và ghi cấu hình

Collector cần đọc cấu hình để khởi động, nhưng tiến trình đang chạy thường không cần quyền sửa file cấu hình của chính nó. Tách quyền theo vai trò:

- **Runtime Collector:** chỉ đọc file cấu hình và chứng chỉ cần thiết; chỉ ghi vào thư mục state/queue/log được chỉ định.
- **Pipeline triển khai:** được phép cập nhật ConfigMap, Secret hoặc artifact cấu hình qua cơ chế triển khai có kiểm soát.
- **Developer:** có thể đề xuất thay đổi qua pull request hoặc quy trình review, không mặc định có quyền ghi trực tiếp vào môi trường production.
- **Operator/On-call:** có quyền đọc trạng thái và thực hiện chẩn đoán theo phạm vi được cấp; quyền thay đổi cấu hình production cần kiểm soát riêng.
- **Workload gửi telemetry:** chỉ được kết nối tới receiver tương ứng; không có quyền đọc file cấu hình hoặc endpoint chẩn đoán.

Trên Linux/container, đặt file cấu hình và credential với owner/group phù hợp. Ví dụ:

```bash
chown root:otelcol /etc/otelcol/config.yaml
chmod 0640 /etc/otelcol/config.yaml

chown root:otelcol /etc/otelcol/secrets/receiver-ca.crt
chmod 0640 /etc/otelcol/secrets/receiver-ca.crt

chown root:otelcol /etc/otelcol/secrets/receiver.key
chmod 0640 /etc/otelcol/secrets/receiver.key
```

Ví dụ giả định tiến trình chạy với group `otelcol` và cần đọc các file trên. Điều chỉnh owner/group theo UID thực tế của image. Private key không nên đọc được bởi user không liên quan; có thể dùng quyền chặt hơn như `0600` nếu tiến trình sở hữu file. Không dùng `chmod 777` để xử lý lỗi permission.

Trong container, chạy Collector bằng user không phải root nếu image/distribution hỗ trợ. Mount cấu hình và secret ở chế độ read-only; chỉ cấp quyền ghi cho thư mục queue hoặc state cần thiết. Có thể kết hợp `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false`, drop Linux capabilities và seccomp profile theo chính sách cluster.

## Quản lý cấu hình trong Kubernetes

ConfigMap phù hợp với cấu hình không bí mật như pipeline, endpoint nội bộ và processor options. Secret phù hợp với private key, token, password và credential. Base64 trong Kubernetes Secret chỉ là encoding; cần bảo vệ quyền đọc Secret bằng RBAC và bật encryption at rest cho datastore của cluster theo chính sách nền tảng.

Một số nguyên tắc:

- Dùng ServiceAccount riêng cho từng Collector deployment hoặc nhóm workload có cùng quyền.
- Chỉ cấp `get`, `list`, `watch` trên resource mà Collector thực sự cần.
- Không cấp `cluster-admin` chỉ để đọc metadata pod.
- Không cho ứng dụng gửi telemetry quyền đọc ConfigMap hoặc Secret của Collector.
- Tách Secret chứa exporter credential khỏi ConfigMap chứa pipeline.
- Mount Secret read-only và giới hạn namespace/subject được phép đọc.
- Quản lý thay đổi qua GitOps/CI/CD có review và audit trail.

Nếu dùng `k8sattributes` processor hoặc receiver cần discovery metadata, ServiceAccount có thể cần quyền đọc một số resource như pods, namespaces hoặc nodes. Danh sách chính xác phụ thuộc processor, metadata cần enrich và phiên bản. Bắt đầu từ quyền tối thiểu được tài liệu component yêu cầu; kiểm tra audit log khi có lỗi authorization rồi chỉ bổ sung verb/resource còn thiếu.

Ví dụ RBAC tối thiểu ở mức minh họa cho việc đọc pod và namespace metadata trong một namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: otel-collector
  namespace: observability
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: otel-collector-metadata-reader
  namespace: observability
rules:
  - apiGroups: [""]
    resources: ["pods", "namespaces"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: otel-collector-metadata-reader
  namespace: observability
subjects:
  - kind: ServiceAccount
    name: otel-collector
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: otel-collector-metadata-reader
```

Manifest này chỉ là ví dụ cho một phạm vi namespace. Nếu Collector cần đọc metadata ở nhiều namespace hoặc resource cluster-scoped như nodes, cần đánh giá ClusterRole/ClusterRoleBinding riêng và chỉ thêm đúng resource/verb cần thiết. Không sao chép quyền này nếu Collector không dùng Kubernetes discovery.

## Không đưa secret trực tiếp vào cấu hình

Các giá trị như mật khẩu exporter, API token, private key và credential backend không nên được ghi trực tiếp vào file cấu hình nằm trong Git hoặc image. Thay vào đó:

- Dùng Kubernetes Secret, secret manager hoặc cơ chế mount secret của nền tảng.
- Giới hạn quyền đọc secret theo ServiceAccount và namespace.
- Không đưa secret vào command-line argument nếu có nguy cơ bị lộ qua process listing.
- Tránh in toàn bộ cấu hình đã resolve vào log hoặc support bundle.
- Luân chuyển token/chứng chỉ theo lịch và có quy trình thu hồi khi lộ.
- Dùng credential riêng cho từng môi trường và từng backend khi có thể.

Ví dụ cấu hình exporter tham chiếu đường dẫn certificate/key được mount:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.observability.svc.cluster.local:4317
    tls:
      ca_file: /etc/otelcol/secrets/backend-ca.crt
      cert_file: /etc/otelcol/secrets/client.crt
      key_file: /etc/otelcol/secrets/client.key
```

Không nhúng nội dung private key vào YAML. Đường dẫn chỉ rõ vị trí file đã được mount vào container; quyền truy cập file cần phù hợp với UID chạy Collector.

## Bảo vệ OTLP receiver

Receiver là cửa vào của telemetry. Nếu receiver mở trên mọi interface mà không có TLS, authentication hoặc network restriction, bất kỳ workload nào truy cập được mạng đó có thể gửi dữ liệu giả, gây quá tải, tạo chi phí lưu trữ hoặc chèn thông tin gây nhiễu.

Ví dụ OTLP/gRPC receiver sử dụng TLS và xác minh client certificate:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/secrets/server.crt
          key_file: /etc/otelcol/secrets/server.key
          client_ca_file: /etc/otelcol/secrets/client-ca.crt
```

Server certificate/key dùng cho TLS server; CA file dùng để xác minh client certificate theo khả năng TLS của phiên bản Collector. Cần cấu hình client exporter gửi certificate phù hợp. Kiểm tra tài liệu đúng phiên bản và thử nghiệm mTLS đầu cuối trước khi bật enforcement trong production.

TLS mã hóa và có thể xác thực peer; nó không thay thế NetworkPolicy hoặc phân quyền ở tầng ứng dụng. Chỉ cho phép các workload cần thiết truy cập receiver. Nếu dùng HTTP receiver, bảo vệ tương tự cho endpoint OTLP/HTTP.

### Thêm authentication khi cần

Một số môi trường cần xác thực ở tầng ứng dụng, ví dụ token hoặc basic authentication. Collector có thể dùng authentication extension tương thích với receiver và distribution đang chạy. Ví dụ dưới đây minh họa `basicauth` extension trong bản phân phối có component này:

```yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/otelcol/secrets/receivers.htpasswd

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: basicauth/server

service:
  extensions: [basicauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Extension phải có trong Collector distribution và được bật trong `service.extensions`. Không giả định mọi binary core đều đóng gói mọi authentication extension. Dùng credential mạnh, luân chuyển định kỳ và truyền credential qua kênh TLS; basic authentication không tự mã hóa dữ liệu truyền trên mạng.

## Hạn chế endpoint quản trị và chẩn đoán

Collector có thể mở các extension endpoint để health check hoặc debug. Chúng hữu ích cho vận hành nhưng có thể tiết lộ trạng thái nội bộ, profile tài nguyên, cấu trúc pipeline hoặc thông tin giúp kẻ tấn công hiểu hệ thống.

| Endpoint/extension | Mục đích | Rủi ro nếu mở rộng |
| --- | --- | --- |
| `health_check` | Kiểm tra Collector còn hoạt động và phục vụ probe. | Có thể tiết lộ trạng thái dịch vụ và bị dùng để dò tìm hạ tầng. |
| `pprof` | Thu CPU/heap profile và dữ liệu runtime để chẩn đoán. | Profile có thể tiết lộ tên hàm, cấu trúc ứng dụng, dữ liệu nằm trong heap hoặc thông tin nội bộ. |
| `zpages` | Trang chẩn đoán nội bộ về traces, pipeline và trạng thái telemetry. | Có thể hiển thị thông tin vận hành hoặc metadata không dành cho người dùng bên ngoài. |

Các extension và port mặc định có thể thay đổi theo distribution/version hoặc cấu hình. Hãy khai báo endpoint rõ ràng, xác minh binary đang chạy và chỉ bật extension thực sự cần thiết. Không tạo Service/Ingress công khai cho cổng debug.

Ví dụ cấu hình endpoint quản trị:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777
  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [health_check, pprof, zpages]
```

Trong ví dụ, `pprof` và `zpages` chỉ lắng nghe loopback. `health_check` bind trên interface của pod để kubelet probe có thể truy cập trong topology Kubernetes; không expose port 13133 qua public Ingress hoặc Service dùng chung cho client. Cần giới hạn đường truy cập probe theo cơ chế của cluster và kiểm tra hành vi NetworkPolicy/kubelet trên nền tảng đang dùng. Với Collector chạy trực tiếp trên host và probe cùng host, có thể bind `health_check` vào `127.0.0.1`.

Nếu không cần profiling hoặc zpages trong production, không bật các extension đó. Khi cần điều tra, ưu tiên mở truy cập tạm thời qua port-forward, bastion hoặc kênh quản trị được kiểm soát; kết thúc phiên debug thì đóng đường truy cập. Không để `pprof`/`zpages` lắng nghe `0.0.0.0` trên mạng có thể truy cập rộng.

## Không nhầm health check với OTLP receiver

`health_check` chỉ phản ánh trạng thái health theo cấu hình extension; nó không xác thực rằng mọi exporter đều gửi dữ liệu thành công hoặc backend có thể truy vấn telemetry. OTLP receiver tiếp nhận dữ liệu trên cổng khác. Cần kiểm tra riêng:

- Health/readiness của Collector process.
- Receiver có nhận telemetry từ ứng dụng không.
- Processor có từ chối hoặc drop dữ liệu không.
- Exporter có gửi tới backend thành công không.
- Backend có ingest và cho phép truy vấn dữ liệu không.

Không dùng việc endpoint health trả HTTP 200 làm bằng chứng rằng toàn bộ pipeline observability hoạt động bình thường. Health check và internal telemetry/dashboard cần bổ sung cho nhau.

## NetworkPolicy cho các cổng cần thiết

Trong Kubernetes, NetworkPolicy có thể giới hạn pod nào được kết nối tới OTLP receiver. Ví dụ sau chỉ minh họa ý tưởng cho phép workload thuộc namespace `apps` truy cập cổng gRPC 4317 của Collector:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-otlp-from-apps
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
      ports:
        - protocol: TCP
          port: 4317
```

Policy này không mở cổng quản trị 13133, 1777 hoặc 55679 cho namespace ứng dụng. Cần điều chỉnh labels, namespace và ports theo deployment thực tế. Nếu dùng OTLP/HTTP, thêm cổng 4318 theo nhu cầu. NetworkPolicy chỉ có hiệu lực khi CNI của cluster hỗ trợ enforcement; xác minh bằng kiểm thử kết nối thực tế.

Đường truy cập của kubelet probe có thể được xử lý khác nhau tùy nền tảng/CNI. Không thêm một rule rộng cho toàn cluster chỉ để probe hoạt động; hãy kiểm tra chính sách mạng của cluster và chọn endpoint/bind phù hợp.

## RBAC và quyền chẩn đoán

Endpoint quản trị không nên được xem là công cụ công khai cho mọi developer hoặc ứng dụng. Xác định ai có quyền truy cập:

- Kubelet/probe: chỉ cần quyền gọi health endpoint đã cấu hình.
- On-call: có thể được phép port-forward tới pprof/zpages theo quy trình incident.
- Platform operator: quản lý rollout, ConfigMap/Secret và ServiceAccount theo phạm vi cluster.
- Application workload: chỉ gửi telemetry tới OTLP receiver, không truy cập endpoint chẩn đoán.

Khi cần debug, ghi nhận người truy cập, lý do, thời gian mở đường truy cập và thời điểm đóng. Không để port-forward hoặc firewall rule tạm thời tồn tại vô thời hạn. Profile và trang chẩn đoán tải xuống cần được lưu như dữ liệu vận hành nhạy cảm, có thời hạn và quyền đọc giới hạn.

## Bảo vệ cấu hình khỏi thay đổi ngoài ý muốn

Thay đổi cấu hình Collector có thể làm mất telemetry, chuyển dữ liệu sang backend khác, bỏ lọc dữ liệu nhạy cảm hoặc mở receiver ra mạng ngoài. Vì vậy, cấu hình cần được quản lý như code:

1. Lưu cấu hình trong repository có kiểm soát quyền.
2. Review thay đổi receiver, exporter, endpoint, authentication, processor và extension.
3. Validate cấu hình bằng đúng Collector binary/version trong CI.
4. Kiểm tra diff để phát hiện endpoint quản trị mới hoặc bind `0.0.0.0` không chủ đích.
5. Triển khai theo môi trường, có rollback và audit trail.
6. Giới hạn ai có quyền cập nhật ConfigMap/Secret hoặc thay đổi deployment.

Không cho phép một workload telemetry tự ghi cấu hình Collector hoặc gọi API quản trị để thay đổi pipeline. Nếu nền tảng có cơ chế dynamic configuration, phải xác thực caller, phân quyền theo vai trò, ghi audit log và giới hạn network riêng; không bật endpoint điều khiển chỉ để tiện debug.

## Checklist kiểm tra endpoint trước production

- Liệt kê tất cả cổng receiver, exporter, health và debug đang lắng nghe.
- Xác định bind address của từng endpoint.
- Xác nhận `pprof` và `zpages` chỉ truy cập từ loopback/kênh quản trị.
- Chỉ mở health endpoint cho probe cần thiết; không đưa vào public Ingress.
- Bảo vệ OTLP receiver bằng TLS/mTLS hoặc authentication phù hợp.
- Dùng NetworkPolicy/firewall giới hạn nguồn gửi tới receiver.
- Không cấp workload quyền truy cập endpoint quản trị.
- Kiểm tra các extension thực sự cần được bật trong `service.extensions`.
- Kiểm tra port mặc định theo Collector distribution/version đang chạy.
- Thử kết nối từ workload được phép và từ workload không được phép.

## Checklist phân quyền cấu hình

- Collector runtime chỉ đọc cấu hình và secret cần thiết.
- File cấu hình/credential có owner, group và mode tối thiểu.
- Container chạy non-root nếu khả thi; filesystem root read-only khi phù hợp.
- ConfigMap chỉ chứa cấu hình không bí mật; Secret chứa credential và private key.
- ServiceAccount riêng, không dùng `cluster-admin` nếu không có yêu cầu đã chứng minh.
- RBAC chỉ cấp resource và verb cần cho processor/receiver thực tế.
- Pipeline triển khai có review, validation, audit và rollback.
- Không ghi secret vào Git, image, command line hoặc log.
- Có quy trình luân chuyển và thu hồi credential.

## Kiểm thử quyền truy cập

Trong staging, kiểm thử cả trường hợp được phép và bị từ chối:

1. Collector khởi động với file cấu hình và secret chỉ đọc được bởi UID/group được cấp.
2. Workload hợp lệ gửi OTLP qua TLS/mTLS và nhận phản hồi thành công.
3. Workload không có certificate/token hoặc nằm ngoài NetworkPolicy không kết nối được receiver.
4. Pod ứng dụng không thể truy cập pprof/zpages.
5. Probe hợp lệ gọi được health endpoint theo topology cluster.
6. Người không có RBAC không thể đọc Secret hoặc sửa ConfigMap/deployment.
7. Operator được ủy quyền có thể dùng port-forward để chẩn đoán theo quy trình và đóng phiên sau đó.
8. CI từ chối cấu hình mở endpoint debug ra interface/network không được phê duyệt.

Kiểm tra log Kubernetes API/audit, NetworkPolicy, Collector startup log và kết nối thực tế. Không chỉ dựa vào YAML review vì hành vi phụ thuộc CNI, Service, bind address, image và cách mount file.

## Lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Collector không đọc được config | File owner/mode hoặc mount path không đúng UID. | Kiểm tra UID/GID, mount read-only và permission cụ thể. |
| Receiver bị truy cập từ workload lạ | Bind rộng và thiếu NetworkPolicy/authentication. | Giới hạn nguồn, bật TLS/mTLS hoặc auth extension. |
| Pprof/zpages truy cập được từ mạng ngoài | Endpoint bind `0.0.0.0` hoặc Service expose port debug. | Bind loopback, bỏ Service/Ingress và dùng kênh debug có kiểm soát. |
| Kubelet không gọi được health endpoint | Endpoint chỉ bind loopback trong pod hoặc NetworkPolicy chặn probe. | Chọn bind phù hợp cho pod probe và giới hạn truy cập theo nền tảng. |
| Secret xuất hiện trong log hoặc Git | Nhúng credential trực tiếp vào config hoặc dump config đã resolve. | Dùng Secret/secret manager, redaction và audit repository. |
| Collector cần quyền cluster-admin | RBAC được cấp rộng để xử lý lỗi discovery. | Xác định resource/verb thực tế và cấp quyền tối thiểu. |
| Health check xanh nhưng backend không có dữ liệu | Health extension không kiểm tra toàn bộ export pipeline. | Theo dõi receiver, processor, exporter và backend riêng. |

## Nguyên tắc triển khai an toàn

- Tách quyền quản lý cấu hình, gửi telemetry và quản trị/chẩn đoán.
- Runtime Collector chỉ đọc cấu hình và secret cần thiết; pipeline triển khai mới có quyền ghi.
- Dùng RBAC tối thiểu và ServiceAccount riêng; không cấp `cluster-admin` theo mặc định.
- Bảo vệ OTLP receiver bằng TLS/mTLS, authentication và network restriction phù hợp.
- Giới hạn `health_check`, `pprof`, `zpages`; không public endpoint chẩn đoán.
- Bind endpoint debug vào loopback và mở truy cập tạm thời qua kênh quản trị khi cần.
- Dùng ConfigMap cho dữ liệu không bí mật và Secret/secret manager cho credential.
- Validate, review, audit và kiểm thử quyền truy cập trước production.

Phân quyền cấu hình và hạn chế endpoint quản trị giúp Collector chỉ nhận thay đổi từ người hoặc pipeline được ủy quyền, đồng thời giới hạn khả năng dò tìm và truy cập thông tin nội bộ. Với ứng dụng Java/Spring Boot, hãy bảo vệ OTLP receiver như một điểm tiếp nhận dữ liệu qua mạng; giữ các endpoint health/debug trong phạm vi quản trị; và tách quyền của Collector runtime khỏi quyền triển khai cấu hình. Khi RBAC, file permissions, TLS/mTLS, NetworkPolicy và quy trình review được phối hợp, pipeline telemetry có thể vận hành an toàn mà không mở rộng quyền truy cập ngoài nhu cầu thực tế.
