# Thu thập log tập trung để giữ bằng chứng khi workload bị thay thế

## Vì sao log cần tồn tại lâu hơn Pod?

Pod và container trong Kubernetes có vòng đời ngắn. Deployment có thể thay Pod khi rollout, Job có thể kết thúc, node có thể bị drain hoặc gặp sự cố, và kubelet có thể khởi động lại container. Khi một Pod bị xóa, dữ liệu chỉ lưu trong filesystem của container thường biến mất cùng Pod. Log nằm trên node cũng có thể bị xoay vòng hoặc mất khi node được thay thế.

Trong lúc điều tra sự cố, log thường là bằng chứng quan trọng nhất để biết tiến trình đã làm gì trước khi dừng. Ví dụ, một worker bị OOMKilled sau khi xử lý một message lỗi; một Pod API bị thay trong rollout; hoặc node bị mất kết nối trước khi kubelet kịp gửi log cuối cùng. Nếu log chỉ được giữ trong container hoặc node, người vận hành có thể không còn dữ liệu để xác định nguyên nhân.

Kubernetes cung cấp lệnh đọc log container, nhưng không tự cung cấp kho log tập trung bền vững cho toàn cluster. Muốn giữ bằng chứng sau khi workload bị thay thế, cần chuyển log ra khỏi node càng sớm càng tốt, gắn metadata để truy ngược nguồn phát và lưu ở backend có retention cùng quyền truy cập phù hợp.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần thiết kế luồng thu thập log tập trung cho workload Kubernetes, hiểu giới hạn của log cục bộ, cấu hình agent theo node, bảo đảm log được chuyển và lưu an toàn, rồi truy vấn lại log của Pod đã bị thay thế.

## Luồng log từ ứng dụng đến kho tập trung

Mô hình phổ biến là ứng dụng ghi log ra stdout/stderr. Container runtime ghi các dòng này theo định dạng log của runtime trên node; kubelet quản lý vị trí và vòng xoay log container. Một agent chạy trên mỗi node đọc log, bổ sung metadata Kubernetes rồi gửi đến backend tập trung.

~~~mermaid
flowchart LR
    App[Application] -->|stdout / stderr| Runtime[Container runtime]
    Runtime --> Local[Node log files]
    Kubelet[Kubelet log rotation] --> Local
    Local --> Agent[Node log agent DaemonSet]
    Agent --> Parse[Parse and enrich metadata]
    Parse --> Buffer[Retry and disk buffer]
    Buffer --> Backend[Central log backend]
    Backend --> Search[Search, dashboards and alerts]
    Search --> Incident[Incident investigation after Pod replacement]
~~~

Các thành phần có trách nhiệm khác nhau:

- **Ứng dụng:** phát log có cấu trúc, timestamp, severity và thông tin tương quan cần thiết.
- **Container runtime:** ghi stdout/stderr của container vào log file trên node theo định dạng runtime.
- **Kubelet:** quản lý log container và rotation theo cấu hình node.
- **Node log agent:** đọc log file, theo dõi file mới và file bị rotate, làm giàu metadata rồi chuyển tiếp.
- **Buffer/queue:** giữ log tạm thời khi backend chậm hoặc mất kết nối.
- **Central log backend:** lưu trữ, lập chỉ mục, kiểm soát truy cập, retention và cung cấp truy vấn.
- **Dashboard/alerting:** giúp tìm lỗi theo service, namespace, workload, Pod, container, node và thời gian.

Agent thường được triển khai dưới dạng **DaemonSet** để có một Pod thu thập log trên mỗi node phù hợp. DaemonSet có thể được cấu hình toleration để chạy trên node có taint; cần xác định node nào có workload cần thu thập và node nào được loại trừ.

## Vì sao kubectl logs không phải kho log lâu dài?

Có thể đọc log hiện tại bằng:

~~~bash
kubectl logs <pod-name> -n <namespace>
~~~

Nếu container trong cùng Pod đã restart, có thể xem log của instance container trước đó:

~~~bash
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous
~~~

Các lệnh này hữu ích cho chẩn đoán nhanh, nhưng có giới hạn:

- Log được đọc từ node đang lưu file container log; kubelet/runtime cần còn khả năng truy cập file đó.
- Tùy chọn --previous chỉ giúp lấy log của lần chạy container trước trong cùng Pod khi log còn tồn tại.
- Khi Pod object bị xóa và Pod mới có tên/UID khác, lệnh kubectl logs không phải cơ chế tìm lại log của Pod cũ.
- Kubelet có thể xoay vòng log theo giới hạn kích thước và số file; log cũ hơn có thể bị xóa.
- Node bị hỏng ổ đĩa, mất nguồn hoặc bị thay thế có thể làm mất log chưa được chuyển đi.
- Log trong filesystem riêng của container không tự trở thành log tập trung.

Vì vậy, hãy xem kubectl logs là công cụ xem log gần nguồn và trong thời gian còn giữ được trên node. Backend tập trung mới là nơi lưu bằng chứng dài hạn theo chính sách của tổ chức.

## Nơi log container được lưu trên node

Với container runtime tuân theo CRI, log container thường được ghi dưới thư mục do kubelet quản lý. Trên nhiều cấu hình Linux, đường dẫn thường thấy gồm:

- **/var/log/containers/**: các đường dẫn log theo tên Pod/container, thường là symlink.
- **/var/log/pods/**: cây thư mục log theo namespace, Pod và container.
- File log thực tế có định dạng do runtime ghi, phổ biến là CRI log format.

Đường dẫn cụ thể và hành vi rotation phụ thuộc cấu hình kubelet, runtime và bản phân phối Kubernetes. Không nên giả định mọi cluster đều có cùng cấu trúc filesystem hoặc runtime.

CRI log format có các thành phần như timestamp, stream (stdout/stderr), trạng thái partial/full và nội dung log. Agent cần parser phù hợp để ghép các phần log dài hoặc nhiều dòng đúng cách. Nếu parser sai, log có thể bị tách thành nhiều bản ghi hoặc ghép nhầm các dòng thuộc những sự kiện khác nhau.

Kubelet có các tham số cấu hình rotation, thường gặp như **containerLogMaxSize** và **containerLogMaxFiles**. Chúng giới hạn kích thước file và số file log được giữ cho container. Đây là lớp bảo vệ cục bộ để tránh log lấp đầy node, không phải chính sách retention dài hạn. Tăng số file chỉ kéo dài cửa sổ thu thập; nó không thay thế việc chuyển log ra backend.

## Ứng dụng nên ghi log ra stdout và stderr

Với ứng dụng container, cách đơn giản và dễ vận hành nhất thường là ghi log ra stdout/stderr để runtime và agent của node có thể thu thập thống nhất.

Nên dùng log có cấu trúc, ví dụ JSON:

~~~json
{
  "timestamp": "2026-12-02T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database query timed out",
  "service": "order-api",
  "service_version": "3.2.0",
  "environment": "production",
  "operation": "reserve_inventory",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-8c17a2",
  "error_type": "QueryTimeout"
}
~~~

Các trường cần có tùy ứng dụng, nhưng nên chuẩn hóa tối thiểu:

- timestamp có timezone hoặc UTC;
- severity như DEBUG, INFO, WARN, ERROR;
- message ngắn gọn và có ý nghĩa;
- service name và version;
- environment;
- operation hoặc route đã chuẩn hóa;
- trace ID/span ID hoặc request ID khi có;
- error type và stack trace khi cần.

Không ghi password, access token, cookie, private key, dữ liệu thanh toán hoặc dữ liệu cá nhân nhạy cảm. Nếu cần định danh người dùng để điều tra, dùng mã giả danh theo chính sách và tránh đưa định danh có cardinality cao vào metric labels.

### Không ghi toàn bộ log chỉ để dễ debug

Log quá nhiều có thể làm tăng chi phí ingest và lưu trữ, gây áp lực I/O trên node, làm agent tốn CPU và khiến tín hiệu quan trọng bị chìm. Nên chọn mức log phù hợp:

- DEBUG chỉ bật có thời hạn hoặc theo phạm vi hẹp.
- INFO ghi sự kiện nghiệp vụ và trạng thái quan trọng.
- WARN ghi điều kiện bất thường nhưng tiến trình vẫn tiếp tục.
- ERROR ghi lỗi làm thao tác thất bại hoặc cần điều tra.
- FATAL/PANIC chỉ dùng khi tiến trình không thể tiếp tục.

Tránh ghi cùng một lỗi ở mọi tầng nếu nó tạo hàng chục bản sao cho một request. Ghi lỗi tại nơi có đủ ngữ cảnh, rồi truyền trace ID để liên kết các thành phần.

## Triển khai agent thu thập log trên mỗi node

DaemonSet là mô hình phù hợp khi agent cần đọc log file của các Pod trên node hiện tại. Agent thường mount thư mục log của host ở chế độ read-only và có thư mục riêng để lưu checkpoint hoặc buffer.

Một manifest minh họa rút gọn:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-log-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-log-agent
  template:
    metadata:
      labels:
        app: node-log-agent
    spec:
      serviceAccountName: node-log-agent
      tolerations:
        - operator: Exists
      containers:
        - name: agent
          image: registry.example.com/observability/log-agent:v1.0.0
          args:
            - --config=/etc/log-agent/config.yaml
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: container-logs
              mountPath: /var/log
              readOnly: true
            - name: agent-state
              mountPath: /var/lib/log-agent
            - name: agent-config
              mountPath: /etc/log-agent
              readOnly: true
      volumes:
        - name: container-logs
          hostPath:
            path: /var/log
            type: Directory
        - name: agent-state
          hostPath:
            path: /var/lib/log-agent
            type: DirectoryOrCreate
        - name: agent-config
          configMap:
            name: node-log-agent
~~~

Đây là khung triển khai để giải thích mô hình, không phải manifest hoàn chỉnh cho mọi log agent. Cần thay image, tham số, parser, RBAC, securityContext, node selector, volume và cấu hình output theo agent thực tế. Một số agent cần đọc thêm metadata hoặc log hệ thống ở đường dẫn khác.

Các điểm cần kiểm tra:

- DaemonSet chạy trên đúng node pool, kể cả node có taint cần thu thập.
- Agent chỉ đọc các file log cần thiết; host log mount ở read-only.
- Agent có quyền đọc metadata Kubernetes cần thiết, không cần cluster-admin.
- Checkpoint và buffer được ghi vào thư mục bền trên node, không nằm trong writable layer của container agent.
- CPU/memory request/limit đủ để agent theo kịp log volume.
- Có metric giám sát trạng thái agent, số file đang tail, số bản ghi gửi thành công/thất bại và dung lượng buffer.
- Cấu hình TLS và xác thực khi gửi đến backend.
- Có chính sách tránh thu thập Secret, token hoặc file chứa dữ liệu nhạy cảm ngoài phạm vi.

DaemonSet agent thường có quyền đọc metadata của nhiều namespace. Hãy giới hạn RBAC theo nhu cầu, bảo vệ cấu hình và credential gửi log, đồng thời kiểm soát ai có thể đọc backend tập trung.

## Làm giàu metadata để truy ngược Pod đã bị thay thế

Một dòng log chỉ có message và timestamp thường chưa đủ để điều tra trong cluster lớn. Agent nên bổ sung metadata từ Kubernetes API hoặc từ thông tin file path:

- cluster;
- namespace;
- Pod name và Pod UID;
- container name;
- node name;
- workload kind/name nếu có thể suy ra;
- image name, tag hoặc digest khi backend/collector lấy được;
- labels đã được tổ chức chuẩn hóa như team, project, environment.

Pod name có thể được tái sử dụng trong những tình huống khác nhau theo thời gian; Pod UID là định danh duy nhất cho một lần tạo Pod. Hãy lưu cả hai. Khi Pod bị thay thế, truy vấn theo namespace, workload, service và khoảng thời gian vẫn có thể tìm log của Pod UID cũ.

Metadata của Pod cần được gắn tại thời điểm agent thu thập log. Sau khi Pod bị xóa, agent có thể không còn truy vấn được object đó từ API. Vì vậy, không nên chỉ dựa vào việc lookup metadata hiện tại; hãy lưu các trường cần thiết cùng bản ghi log trước khi object biến mất.

Ví dụ một bản ghi sau khi enrich:

~~~json
{
  "timestamp": "2026-12-02T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database query timed out",
  "service.name": "order-api",
  "service.version": "3.2.0",
  "k8s.cluster.name": "prod-ap-southeast-1",
  "k8s.namespace.name": "commerce-prod",
  "k8s.pod.name": "order-api-7c8d9f6b8d-k2m4p",
  "k8s.pod.uid": "6d2b4f7a-3e2b-4f9b-9b1f-2b6b3a4c5d6e",
  "k8s.container.name": "api",
  "k8s.node.name": "worker-07",
  "container.image.name": "registry.example.com/commerce/order-api",
  "container.image.tag": "3.2.0",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Dữ liệu trên là ví dụ giả lập. Không phải agent nào cũng tự lấy được image digest hoặc workload owner reference; cần xác minh khả năng enrichment của collector và backend.

### Chọn labels và fields để tránh cardinality quá cao

Một số backend như hệ thống log dựa trên label index có thể tạo chi phí lớn nếu mọi trường đều trở thành label. Pod UID, request ID, trace ID và user ID thay đổi liên tục; nếu đưa tất cả vào index label, số tổ hợp có thể tăng rất nhanh.

Nên phân biệt:

- **Index labels/fields có cardinality thấp:** cluster, namespace, service, environment, severity, workload.
- **Structured metadata hoặc field chỉ lọc khi truy vấn:** Pod UID, Pod name, container ID, trace ID, request ID, image digest.
- **Nội dung log:** message, stack trace và payload đã được làm sạch.

Cách lưu cụ thể phụ thuộc backend. Mục tiêu là vẫn truy vấn được Pod cũ và trace liên quan, nhưng không tạo chỉ mục quá lớn hoặc chi phí ingest không kiểm soát.

## Xử lý log nhiều dòng, log lớn và định dạng CRI

Một exception có thể gồm nhiều dòng stack trace. Nếu agent coi mỗi dòng là một bản ghi độc lập, người vận hành sẽ thấy stack trace bị chia nhỏ và khó tìm. Ngược lại, parser ghép nhầm có thể gộp hai sự kiện riêng thành một bản ghi.

Agent cần hiểu định dạng runtime và quy tắc multiline của ứng dụng. Với CRI, parser cần xử lý timestamp, stdout/stderr và cờ partial/full. Với JSON logs, ưu tiên một event trên một dòng để đơn giản hóa việc phân tích. Nếu ứng dụng buộc phải ghi multiline, cấu hình multiline parser theo dấu bắt đầu sự kiện, ví dụ timestamp hoặc severity, và kiểm thử với log thực.

Đối với log rất dài:

- đặt giới hạn kích thước bản ghi phù hợp;
- bật xử lý long line theo khả năng agent;
- tránh bỏ dòng âm thầm khi vượt giới hạn;
- theo dõi counter bản ghi bị truncate hoặc drop;
- lưu stack trace đầy đủ ở field riêng nếu backend hỗ trợ.

Nếu parser lỗi, cần có metric và log nội bộ của agent để nhận ra. Không nên để lỗi parser khiến agent dừng toàn bộ pipeline thu thập.

## Buffer, retry và bảo đảm chuyển log

Backend tập trung có thể chậm, mất kết nối hoặc từ chối ghi do quota. Agent cần cơ chế retry và buffer để giảm mất log trong thời gian gián đoạn.

Một luồng gửi có thể gồm:

1. Agent đọc file và ghi checkpoint vị trí đã đọc.
2. Bản ghi được parse và enrich metadata.
3. Agent đưa bản ghi vào queue/buffer.
4. Agent gửi batch đến backend qua kết nối có xác thực và mã hóa.
5. Backend xác nhận batch đã nhận.
6. Agent cập nhật trạng thái gửi/checkpoint theo semantics của sản phẩm.

Nên cấu hình:

- retry có backoff và jitter;
- batch size và timeout hợp lý;
- queue giới hạn dung lượng;
- buffer trên disk nếu agent và plugin hỗ trợ;
- cảnh báo khi buffer gần đầy;
- theo dõi dropped records và retry count;
- chính sách khi hết dung lượng: drop oldest, drop newest, block hoặc giảm thu thập theo mức ưu tiên.

Buffer trong memory có thể mất khi agent restart hoặc node reboot. Buffer trên disk bền hơn trong vòng đời node, nhưng vẫn mất nếu node hoặc ổ đĩa bị phá hủy. Nếu cần bảo vệ trước mất node, phải chuyển log đến backend hoặc relay bền ở ngoài node đủ sớm.

Không nên hứa hẹn exactly-once delivery chỉ dựa vào agent. Khi agent gửi lại batch sau timeout, backend có thể đã nhận batch trước đó nhưng ACK bị mất; kết quả là bản ghi trùng. Nhiều hệ thống thực tế cung cấp semantics gần at-least-once hoặc best-effort tùy cấu hình. Dùng timestamp, Pod UID, container ID, offset và event ID nếu có để nhận diện hoặc loại trùng ở tầng xử lý.

### Backpressure và node disk pressure

Nếu backend ngừng nhận log trong thời gian dài, buffer tăng dần. Khi ổ đĩa node gần đầy, chính agent ghi buffer có thể làm node chịu DiskPressure, gây eviction Pod và tạo thêm log lỗi.

Cần đặt giới hạn disk buffer theo dung lượng node, có cảnh báo sớm và quyết định rõ dữ liệu nào quan trọng hơn khi buffer đầy. Một số hệ thống ưu tiên ERROR/WARN hơn DEBUG/INFO; nếu lọc hoặc drop log, phải ghi nhận số lượng bị loại và nguyên nhân để người vận hành hiểu khoảng trống dữ liệu.

Không đặt buffer không giới hạn trên hostPath. Hãy tính dung lượng dựa trên log rate, thời gian backend gián đoạn cần chịu đựng và số node. Ví dụ, nếu node phát 2 MiB log mỗi phút và muốn chịu được 3 giờ mất kết nối, riêng buffer thô cần khoảng 360 MiB, chưa tính overhead và tăng trưởng đột biến.

## Backend tập trung: retention, tìm kiếm và quyền truy cập

Backend log cần đáp ứng ba mục tiêu:

- lưu dữ liệu đủ lâu theo nhu cầu điều tra và audit;
- truy vấn được theo service, namespace, workload, Pod UID, node, version và thời gian;
- phân quyền người dùng theo team, môi trường và loại dữ liệu.

Retention nên được xác định theo mức độ quan trọng và quy định tổ chức. Log debug có thể giữ ngắn; log ứng dụng production có thể giữ lâu hơn; security/audit logs có thể cần chính sách riêng. Không có một thời hạn chung cho mọi hệ thống.

Cần kiểm tra:

- backend có xác nhận ghi bền hay chỉ nhận vào memory queue;
- replication và backup của kho log;
- retention, deletion và legal hold nếu có;
- khả năng truy vấn theo namespace/team;
- mã hóa khi truyền và khi lưu;
- audit trail cho truy cập và export log;
- giới hạn dung lượng, ingest rate và query concurrency.

Log tập trung có thể chứa dữ liệu nhạy cảm hơn database metrics. Phân quyền đọc log quan trọng không kém quyền triển khai workload. Không cấp quyền đọc toàn cluster cho mọi team nếu log có thể chứa thông tin của tenant khác.

## Bảo mật dữ liệu và quyền đọc log

Log có thể chứa token, email, địa chỉ IP, nội dung request, câu truy vấn hoặc dữ liệu cá nhân. Cần giảm dữ liệu nhạy cảm ngay tại ứng dụng trước khi phát ra stdout/stderr; che dữ liệu ở collector chỉ là lớp bảo vệ bổ sung vì log thô đã tồn tại trên node.

Các biện pháp nên áp dụng:

- allowlist field được ghi; không log toàn bộ request/response mặc định;
- mask hoặc loại bỏ token, password, cookie, authorization header và dữ liệu thanh toán;
- mã hóa TLS khi agent gửi log;
- dùng credential riêng cho agent, rotation và quyền tối thiểu;
- phân quyền backend theo team, namespace và environment;
- ghi audit khi người dùng truy vấn hoặc export dữ liệu nhạy cảm;
- đặt retention và xóa dữ liệu theo chính sách;
- bảo vệ hostPath, cấu hình agent và ServiceAccount.

RBAC quyền đọc Pod logs qua Kubernetes API và quyền truy cập backend log tập trung là hai phạm vi riêng. Một người có thể không được phép gọi kubectl logs nhưng vẫn đọc được log từ backend nếu backend cấp quyền quá rộng. Cần quản lý cả hai mặt.

## Log ứng dụng, log hệ thống và audit log

Không nên trộn mọi loại log vào một chính sách:

| Loại log | Nguồn | Mục đích | Cách lưu |
| --- | --- | --- | --- |
| Application logs | stdout/stderr của container | Lỗi, request, nghiệp vụ, dependency | Backend log theo service/team |
| Container/runtime logs | container runtime và kubelet | Vòng đời container, runtime | Backend hạ tầng và thời gian lưu phù hợp |
| Node/system logs | journald, syslog, kernel | Node, filesystem, network, kubelet | Pipeline hạ tầng riêng hoặc chung có nhãn rõ |
| Kubernetes Events | API objects/events | Scheduling, probe, mount, controller | Thu thập tập trung vì Events có retention ngắn |
| API audit logs | API server audit pipeline | Ai gọi API, hành động nào, trên resource nào | Kho bảo mật/audit có quyền truy cập nghiêm ngặt |

API audit log không tự xuất hiện trong stdout/stderr của Pod. Việc bật và xuất audit log phụ thuộc cấu hình control plane hoặc dịch vụ Kubernetes managed. Không dùng application log thay cho audit log khi cần biết ai đã sửa Deployment, Secret hoặc RoleBinding.

## Truy vấn log sau khi Pod đã bị thay thế

Khi một Pod bị thay thế, hãy tìm log theo định danh ổn định trước, rồi thu hẹp theo Pod UID và thời gian. Ví dụ một truy vấn dạng khái niệm:

~~~text
cluster = "prod-ap-southeast-1"
AND namespace = "commerce-prod"
AND service = "order-api"
AND workload = "Deployment/order-api"
AND timestamp BETWEEN incident_start AND incident_end
~~~

Sau đó lọc theo:

- Pod name hoặc Pod UID cũ;
- container name;
- node name;
- service version hoặc image digest;
- trace ID/request ID;
- severity và error type.

Pod name có thể thay đổi sau rollout, vì vậy truy vấn theo service/workload và thời gian thường là bước đầu tốt hơn. Khi đã tìm được Pod cũ, dùng UID để tránh nhầm với một instance khác. Đối chiếu log với event, Deployment revision, rollout timestamp, metrics và traces.

Có thể giữ một số thông tin phục vụ điều tra trong annotation hoặc labels của workload, nhưng log backend phải lưu metadata tại thời điểm thu thập. Không phụ thuộc vào việc Pod object còn tồn tại để tái tạo toàn bộ ngữ cảnh.

## Kịch bản thực hành: điều tra worker đã bị xóa

Giả sử một Job xử lý dữ liệu tạo Pod worker-abc. Pod thoát với mã lỗi, controller tạo Pod mới và Pod cũ sau đó bị dọn. Người vận hành cần biết worker cũ đã xử lý shard nào và vì sao thất bại.

Thực hành theo trình tự:

1. Tìm Job theo namespace và khoảng thời gian xảy ra sự cố.
2. Từ log backend, lọc service/workload, Job name, Pod name hoặc Pod UID của worker cũ.
3. Kiểm tra container name, node name, image digest và version.
4. Tìm log theo trace ID hoặc shard ID để nối các bước xử lý.
5. Đối chiếu với Kubernetes Events, Job status và metrics restart/failure.
6. Xác định log có bị mất đoạn hay trùng do retry/agent resend không.
7. Kiểm tra agent trên node có backlog, dropped records hoặc lỗi export trong thời gian đó không.
8. Xác minh kết quả nghiệp vụ và ghi lại timeline.

Tiêu chí hoàn tất:

- Tìm lại được log của Pod đã bị thay thế trong backend.
- Mỗi bản ghi có namespace, Pod UID, container và timestamp.
- Có thể xác định node, image/version và workload sở hữu Pod.
- Trace ID hoặc shard ID giúp liên kết các bước xử lý nếu ứng dụng phát ra chúng.
- Có thể đối chiếu log với Job condition, event và metric.
- Biết rõ khoảng trống dữ liệu nếu node mất trước khi agent chuyển log hoặc buffer bị đầy.

## Checklist triển khai logging tập trung

1. Chuẩn hóa ứng dụng ghi log ra stdout/stderr và ưu tiên cấu trúc JSON một event mỗi dòng.
2. Chuẩn hóa timestamp, severity, service, version, environment và trace/request ID.
3. Triển khai node agent bằng DaemonSet trên mọi node cần thu thập.
4. Mount log host read-only; đặt checkpoint và buffer ở vùng lưu trữ agent riêng.
5. Cấu hình parser CRI và multiline, theo dõi lỗi parse và long line.
6. Enrich namespace, Pod name, Pod UID, container, node và workload metadata.
7. Dùng TLS, credential riêng và RBAC tối thiểu khi gửi đến backend.
8. Bật retry, backoff, disk buffer và cảnh báo backlog/dropped records.
9. Chọn retention, replication, backup và quyền truy cập theo loại log.
10. Tách application logs, node logs, Events và API audit logs theo mục đích.
11. Kiểm thử Pod restart, Pod deletion, rollout, node drain và backend outage.
12. Diễn tập truy vấn lại log của Pod cũ sau khi object đã bị xóa.

## Nguyên tắc vận hành

- Xem log cục bộ trên node là dữ liệu tạm thời; chuyển log ra ngoài node sớm.
- Dùng stdout/stderr làm luồng log chuẩn cho container nếu ứng dụng phù hợp.
- Triển khai agent theo node và theo dõi trạng thái thu thập của chính agent.
- Lưu Pod UID cùng Pod name để phân biệt các lần tạo Pod.
- Gắn service, namespace, workload, container, node, version và timestamp vào log.
- Dùng buffer có giới hạn, retry và cảnh báo khi backend chậm hoặc buffer gần đầy.
- Hiểu rằng node mất trước khi log được chuyển có thể làm mất dữ liệu; buffer cục bộ không bảo vệ trước mất node.
- Chấp nhận khả năng log trùng khi retry và thiết kế truy vấn/ingestion để xử lý phù hợp.
- Quản lý retention, backup, TLS, credential và quyền đọc log.
- Không ghi dữ liệu nhạy cảm và không coi application log là API audit log.
- Kiểm thử việc truy vấn log sau Pod replacement, rollout và node failure.

Thu thập log tập trung giúp giữ bằng chứng vượt qua vòng đời ngắn của Pod và container. Ứng dụng phát log ra stdout/stderr; runtime và kubelet ghi log tạm trên node; agent DaemonSet chuyển log cùng metadata đến backend có retention. Khi Pod bị thay thế, người vận hành vẫn có thể truy vấn theo service, workload, Pod UID, node, version và thời gian. Muốn luồng này đáng tin cậy, cần giám sát agent, parser, buffer, retry, quyền truy cập và khoảng trống dữ liệu khi node mất trước khi log được gửi đi.
