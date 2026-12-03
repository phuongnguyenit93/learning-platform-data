# Phân vùng worker và control plane

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **control plane** (mặt phẳng điều khiển) với **worker/data plane** (thành phần thực thi và xử lý dữ liệu), nêu rõ quyền hạn và các ranh giới tin cậy của từng nhóm.
2. Giải thích nguyên tắc **compartmentalization** (phân vùng/cô lập) nhằm hạn chế phạm vi thiệt hại khi một worker bị chiếm quyền, xử lý dữ liệu không tin cậy hoặc gặp lỗi.
3. Thiết kế phân tách **danh tính, đặc quyền, mạng, tài nguyên tính toán, secret, storage, hàng đợi và quyền quản lý hạ tầng** giữa worker và control plane.
4. Xác định các đường đi vòng qua bộ kiểm soát: worker gọi Kubernetes API, sửa policy hoặc job, đọc secret của scheduler, can thiệp trạng thái xử lý và truy cập chéo tenant.
5. Áp dụng mặc định từ chối, đặc quyền tối thiểu, phòng vệ chiều sâu và xử lý lỗi an toàn trong ví dụ Kubernetes cùng quy trình xử lý job.
6. Xây dựng bài kiểm thử và quyết định kiến trúc chứng minh sự cố ở worker không kéo theo việc chiếm quyền hệ thống điều khiển.

## 1. Vì sao cần phân vùng worker và control plane?

Một hệ thống xử lý báo cáo gồm hai nhóm chức năng:

- **Control plane** nhận cấu hình và yêu cầu có thẩm quyền, xác minh quyền, lập lịch, quản lý trạng thái công việc, chính sách, danh tính hoặc việc cấp tài nguyên.
- **Worker** lấy một công việc đã được giao rồi xử lý dữ liệu, gọi dịch vụ phụ thuộc và trả kết quả.

Worker thường phải xử lý **đầu vào kém tin cậy hơn**: tệp người dùng upload, URL bên ngoài, nội dung tài liệu, job do tenant gửi, thư viện xử lý ảnh/PDF hay mã chạy trong sandbox. Vì vậy xác suất gặp lỗi parser, lỗ hổng thư viện hoặc dữ liệu gây quá tải có thể cao hơn một dịch vụ chỉ điều phối.

Giả sử một worker bị khai thác lỗi xử lý tệp. Nếu worker đang dùng cùng service account, secret và quyền cloud với control plane, kẻ tấn công có thể:

- Đọc toàn bộ hàng đợi, tạo job giả hoặc sửa ưu tiên lịch chạy.
- Truy vấn dữ liệu mọi tenant thay vì chỉ tệp được giao.
- Gọi Kubernetes API để tạo Pod đặc quyền, xem secret hoặc sửa deployment.
- Thay chính sách kiểm tra quyền, tạo credential quản trị hoặc tắt audit.
- Tiếp cận dashboard điều khiển, database cấu hình hoặc hệ thống quản lý khóa.

Khi đó sự cố tại **một job xử lý dữ liệu** có thể trở thành sự cố **toàn nền tảng**.

**Compartmentalization** đặt các thành phần vào những miền quyền và tài nguyên có giới hạn, để việc một miền bị lỗi hoặc bị chiếm không tự trao quyền kiểm soát những miền còn lại. Mục tiêu là **giới hạn blast radius** (phạm vi ảnh hưởng), chứ không tuyên bố mọi hình thức cô lập đều tuyệt đối.

> Bất biến cốt lõi: **Worker chỉ thực thi công việc được ủy quyền trong phạm vi cần thiết; worker không được tự định nghĩa quyền của mình, tự thay policy hoặc nắm quyền quản trị control plane.**

## 2. Hiểu đúng các khái niệm và ranh giới

### 2.1. Control plane không đồng nghĩa duy nhất với Kubernetes control plane

Trong một sản phẩm, “control plane” có thể là scheduler, hệ thống cấp job, dịch vụ quản lý tenant, policy service hoặc API cấu hình. Trong Kubernetes, cụm từ này còn chỉ API server, scheduler, controller manager và các thành phần điều khiển cụm.

Hai lớp khái niệm có liên hệ nhưng không trùng nhau. Ví dụ **scheduler của ứng dụng** chạy trong Pod bình thường vẫn là một phần control plane *của sản phẩm*. Ngược lại, **Kubernetes API server** là thành phần điều khiển hạ tầng. Khi review phải ghi rõ đang nói về control plane nào và worker có thể gọi đến nó bằng credential gì.

### 2.2. Worker/data plane thực hiện tác động thật

Một worker thường có quyền:

- Đọc message từ một hàng đợi hoặc tập job đã phân công.
- Đọc đúng dữ liệu đầu vào hoặc đối tượng của tenant liên quan.
- Ghi kết quả vào vùng output đã được cấp.
- Gửi trạng thái hoàn thành/lỗi về dịch vụ điều phối thông qua API có kiểm tra quyền.

Worker **không mặc nhiên** cần quyền thay deployment, liệt kê secret của mọi namespace, sửa IAM, truy cập backup toàn hệ thống hoặc tự duyệt job mới.

### 2.3. Phân vùng có nhiều chiều

| Chiều phân vùng | Ví dụ | Điều muốn ngăn |
|---|---|---|
| **Danh tính** | Service account/role riêng cho control API, scheduler và từng loại worker | Credential của worker trở thành credential quản trị |
| **Quyền** | Worker chỉ đọc queue và ghi một output prefix | Truy cập mọi tài nguyên hoặc tự cấp quyền |
| **Mạng** | Worker chỉ kết nối broker, input/output service và telemetry cần thiết | Dò và kết nối trực tiếp API quản trị/control DB |
| **Dữ liệu** | Job chỉ có phạm vi tenant, object và thời hạn; data store kiểm tra lại | Đọc chéo tenant, lộ bản sao dữ liệu |
| **Thực thi** | Container không đặc quyền, sandbox thích hợp, giới hạn syscall/capability | Từ lỗi parser leo sang node hoặc container khác |
| **Tài nguyên** | CPU/memory/ephemeral storage quota, hạn chế đồng thời, tách node pool khi cần | Một job làm đói tài nguyên điều khiển |
| **Vòng đời** | Worker tạm thời hoặc được thu hồi quyền sau job; image được duyệt | Quyền cũ/tiến trình bỏ quên tiếp tục hoạt động |
| **Quản trị** | Người sửa policy/secret khác với danh tính chạy job | Worker hoặc người vận hành tự bỏ kiểm soát |

**Namespace, container và mạng riêng không tự tạo ra bảo mật đầy đủ.** Cần kiểm chứng quyền thực tế, đường kết nối và khả năng chia sẻ tài nguyên ở tầng node/kernel/cloud.

## 3. Vẽ kiến trúc và luồng tin cậy

Giả sử nền tảng xuất báo cáo cho nhiều doanh nghiệp:

```mermaid
flowchart LR
    U["Tenant user"] -->|"HTTPS"| G["Public API"]
    G -->|"Xác thực + kiểm tra quyền"| C["Control plane: job service"]
    C -->|"Job ID + scope"| Q[("Queue / job store")]
    C -->|"Quản lý trạng thái"| M[("Metadata DB")]
    Q --> W["Report worker: identity riêng"]
    W -->|"Đầu vào được cấp"| D[("Tenant data service")]
    W -->|"Kết quả có phạm vi"| O[("Private object storage")]
    W -->|"Kết quả, job ID"| R["Result API: xác minh job"]
    R --> M
    P["Policy / identity service"] -. "Quyết định có thẩm quyền" .-> C
    P -. "Kiểm tra theo job" .-> R
    K["Kubernetes / cloud control plane"] -. "Quản lý workload qua identity triển khai" .-> C
```

Các ranh giới quan trọng:

1. **Người dùng → control API:** xác thực người gọi và quyền tạo báo cáo trên đúng tập dữ liệu. Một `tenant_id` do client gửi không tự chứng minh quyền.
2. **Control API → queue:** message chỉ là **yêu cầu xử lý**, không mặc nhiên là bằng chứng ủy quyền. Nguồn gửi, tính toàn vẹn và phạm vi cần được xác minh.
3. **Queue → worker:** worker chỉ được tiêu thụ đúng loại job và không được tự nâng từ “được lấy job” thành “được sửa policy hoặc job khác”.
4. **Worker → dữ liệu:** tài khoản của worker cần quyền hạn cụ thể; data service/DB phải kiểm tra phạm vi tenant, object và hành động.
5. **Worker → result API:** worker chỉ báo kết quả cho job đã giao; result API không tin trường `status=approved` hoặc `tenant_id` do worker tự khai nếu chúng ảnh hưởng tới quyền.
6. **Worker → hạ tầng điều khiển:** thông thường worker **không cần** đọc secret Kubernetes hoặc quyền tạo/xóa workload. Đường gọi đến API quản trị phải bị giới hạn bằng IAM/RBAC và mạng thích hợp.

Một điểm đặc biệt: worker có thể bị chiếm quyền nhưng vẫn sở hữu credential hợp lệ của chính worker đó. Cơ chế bảo mật phải thiết kế sao cho **credential worker chỉ gây được tác động có giới hạn**.

## 4. Phân tích đe dọa theo kịch bản worker bị chiếm quyền

Khi threat modeling, giả định kẻ tấn công đã thực thi code với quyền của tiến trình worker. Hãy hỏi **từ đó họ có thể đi đâu** thay vì chỉ hỏi worker có sandbox hay không.

| Đường tấn công giả định | Điều kiện tạo nguy cơ | Kiểm soát ưu tiên |
|---|---|---|
| Worker gọi API server để tạo Pod | Service account được gán quyền create pods/deployments | Không cấp RBAC đó cho worker; không mount Kubernetes API token khi không cần |
| Worker lấy secret của scheduler | Secret chung hoặc quyền `get/list secrets` rộng | Identity và secret riêng; giới hạn quyền secret, tránh env/file dùng chung |
| Worker kết nối control DB | Cùng subnet, network allow rộng và DB credential tái sử dụng | Network segmentation, DB role riêng, xác thực/ủy quyền tại DB |
| Worker đọc dữ liệu tenant B | Quyền bucket/DB theo toàn tổ chức, ngữ cảnh tenant lấy từ message | Quyền theo tài nguyên, xác minh job scope từ nguồn có thẩm quyền |
| Worker giả kết quả job khác | Result API chỉ kiểm tra `job_id` và tin body | Workload identity, ownership của job, version và state transition có điều kiện |
| Worker sửa cấu hình policy | Credential có quyền quản trị IAM hoặc policy store | Phân tách quyền điều khiển; bảo vệ thay policy qua quy trình riêng |
| Job lớn gây nghẽn scheduler | Chung CPU/node/database pool và không có quota | Resource quota, concurrency limit, priority/tách tài nguyên khi cần |
| Worker sửa log/trace | Cùng quyền quản trị log hoặc không có nơi lưu độc lập | Log/audit ở hệ thống tách quyền, worker chỉ có quyền gửi sự kiện |
| Worker khai thác node | Container privileged, hostPath/hostNetwork hoặc cấu hình runtime quá rộng | Runtime hardening, loại bỏ capability, sandbox/node pool phù hợp |

Các tình huống trên không bảo đảm ngăn được mọi cuộc tấn công. Ví dụ, kernel escape hoặc credential cloud bị lộ có thể vượt ranh giới container. Phải chọn biện pháp theo mức rủi ro và **kiểm tra bằng chứng của từng lớp**.

## 5. Bắt đầu bằng việc phân loại job và dữ liệu

Không phải worker nào cũng cần cùng mức cách ly.

| Loại công việc | Đầu vào | Tài nguyên liên quan | Thiết kế phân vùng gợi ý |
|---|---|---|---|
| Gửi email giao dịch | Payload do dịch vụ tin cậy tạo, vẫn cần kiểm tra | Template, email provider, queue | Worker riêng với quyền gửi giới hạn, không cần DB admin |
| Tạo thumbnail ảnh | Tệp người dùng upload | Parser ảnh, bucket input/output | Sandbox tiến trình/container, giới hạn mạng, quota và object scope |
| Xuất báo cáo tenant | Query và dữ liệu nhạy cảm | DB/data service, storage | Phạm vi tenant/job, quyền đọc/ghi tách biệt, kiểm tra URL tải |
| Chạy mã của khách hàng | Mã chưa tin cậy | CPU, RAM, filesystem, network | Sandbox mạnh hơn, giới hạn syscall/egress, tài nguyên và thời gian |
| Migration dữ liệu | Code nội bộ có thể tác động lớn | Database schema, quyền migration | Workflow đặc quyền riêng, duyệt và audit; **không** dùng worker xử lý job thường |
| Tác vụ control plane | Tạo job, đổi quota, cấp cấu hình | Policy store, scheduler, IAM | Identity và hạ tầng điều khiển riêng; không xử lý trực tiếp tệp chưa tin cậy nếu tránh được |

Nếu một worker chạy cả **parser tệp không tin cậy** và **migration với quyền DB owner**, việc đặt nó trong namespace riêng chưa giải quyết vấn đề: hai loại tác vụ cần **tách danh tính và mức quyền ngay từ kiến trúc**.

## 6. Phân tách danh tính và đặc quyền

### 6.1. Không dùng chung service account

Một antipattern:

```text
control-api  -> service-account: platform-admin
report-worker -> service-account: platform-admin
migration-job -> service-account: platform-admin
```

Khi worker bị chiếm, toàn bộ quyền của `platform-admin` có thể bị sử dụng. Thiết kế tốt hơn:

```text
control-api   -> identity: job-control-api
report-worker -> identity: report-worker
image-worker  -> identity: image-worker
migration-job -> identity: migration-runner (JIT / phạm vi riêng)
```

Mỗi identity chỉ được phép gọi những API, đọc secret và ghi tài nguyên thật sự cần. Không dùng một shared cloud credential có `*` cho cả nhóm.

### 6.2. Ngăn leo quyền lên Kubernetes control plane

Trên Kubernetes, ServiceAccount có thể được dùng làm danh tính gọi Kubernetes API, nhưng **việc có ServiceAccount không tự có quyền RBAC đặc biệt**. Cần kiểm tra Role/ClusterRole/RoleBinding/ClusterRoleBinding, các cơ chế cấp quyền khác và token thực sự được mount.

Với worker không cần Kubernetes API:

- Không cấp quyền quản trị `pods`, `deployments`, `secrets`, `roles`, `rolebindings`, `serviceaccounts` hoặc `nodes`.
- Tắt tự mount token ServiceAccount của Pod khi không cần.
- Không cung cấp kubeconfig, cloud admin key hay credential điều khiển qua env, image, volume hoặc job payload.
- Tách danh tính triển khai và cơ chế thay policy khỏi worker.

**Lưu ý:** `automountServiceAccountToken: false` hạn chế một nguồn credential trong Pod; nó không tự xóa các credential khác, không thiết lập chính sách mạng và không ngăn mọi hình thức truy cập control plane khi một bên cố tình cấp quyền bằng cơ chế khác.

### 6.3. Secret và vai trò dữ liệu

Worker tạo báo cáo có thể cần đọc một tập dữ liệu và ghi một object vào bucket riêng. Nó không cần secret kết nối database quản trị, khóa ký hệ thống, credential deploy hay quyền xuất secret toàn cụm.

Nếu một secret dùng chung cho control plane và worker, phân vùng danh tính chỉ là hình thức. Nên phân chia secret theo workload, tách quyền đọc/ghi, quản lý vòng đời/rotation và không để secret xuất hiện trong log, error, image hoặc message.

## 7. Ví dụ Kubernetes: worker không có quyền điều khiển cụm

Ví dụ minh họa bên dưới đặt report worker trong namespace `workers`, dùng ServiceAccount riêng không tự mount Kubernetes API token. Container chạy không đặc quyền và có giới hạn tài nguyên.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: workers
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: workers
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      serviceAccountName: report-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.test/report-worker:1.0.0
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

Các lưu ý quan trọng:

1. Đây là **manifest minh họa**. Image phải hỗ trợ chạy non-root và root filesystem chỉ đọc; nếu cần tệp tạm phải mount một vùng ghi giới hạn (ví dụ `emptyDir`) với quota/tài nguyên phù hợp.
2. Ví dụ cố ý **không tạo RoleBinding** cho ServiceAccount worker. Cần rà soát các quyền cấp sẵn khác, admission, node configuration và tài khoản cloud liên kết.
3. Container hardening hạn chế một số đường leo quyền, nhưng không tạo sandbox tuyệt đối chống kernel escape hay lỗ hổng container runtime.
4. Không có biến secret hay IAM role cloud trong ví dụ; những thứ đó nếu được thêm phải được review theo **phạm vi worker**.
5. Việc dùng `imagePullPolicy` hoặc tag không đủ để bảo đảm tính toàn vẹn artifact. Trong môi trường nghiêm ngặt, có thể yêu cầu image digest, nguồn được phê duyệt và xác minh chuỗi cung ứng.

### 7.1. Không lẫn RBAC với quyền trên hệ thống bên ngoài

Kubernetes RBAC chủ yếu kiểm soát hành động tới **Kubernetes API**. Nó không tự giới hạn quyền database, bucket, broker hoặc API SaaS. Một worker không có RBAC vẫn có thể đọc toàn bộ bucket nếu được cấp cloud IAM role quá rộng. Vì thế checklist phải kiểm tra **cả hai miền quyền**.

### 7.2. Không dùng mặc định namespace làm ranh giới tin cậy duy nhất

Namespace giúp tổ chức tài nguyên và phạm vi nhiều policy, nhưng không phải là sandbox bảo mật hoàn chỉnh. Các Pod có thể cùng node, dùng chung kernel, kết nối mạng liên namespace nếu không bị giới hạn, hoặc truy cập tài nguyên cloud bằng quyền chung. Với mã chưa tin cậy hoặc mức rủi ro cao, cân nhắc node pool riêng, runtime sandbox được hỗ trợ hoặc kiến trúc thực thi biệt lập hơn.

## 8. Network isolation: chỉ mở kết nối cần thiết

Giả sử report worker chỉ cần gọi queue qua TCP `5672` trong namespace `messaging`. Nếu có đường tới Kubernetes API, control API hoặc database điều khiển mà không cần cho công việc, đó là những kết nối cần giới hạn.

Mẫu `NetworkPolicy` dưới đây **default-deny ingress và egress** cho Pod `app=report-worker`, sau đó chỉ cho egress tới các Pod broker được gắn nhãn phù hợp:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: report-worker-restricted
  namespace: workers
spec:
  podSelector:
    matchLabels:
      app: report-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: messaging
          podSelector:
            matchLabels:
              app: task-queue
      ports:
        - protocol: TCP
          port: 5672
```

Đây là **quy tắc minh họa một kết nối**, không phải policy đầy đủ của hệ thống xuất báo cáo. Trong sản phẩm thực còn có thể cần DNS, object storage, telemetry và data service. Những đường này phải được cho phép rõ theo nhu cầu, không mở `0.0.0.0/0` chỉ để sửa nhanh khi Pod mất mạng.

### Hiểu giới hạn của ví dụ

- CNI phải hỗ trợ **NetworkPolicy**; nếu không, khai báo YAML có thể không tạo ra giới hạn dự kiến.
- Các chính sách cho phép của cùng Pod được hợp theo **phép hợp**. Một policy khác có thể mở thêm egress dù policy này chỉ liệt kê broker.
- Selector dựa vào nhãn; nhãn sai hoặc control plane có quyền sửa nhãn có thể làm thay đổi tập nguồn/đích được phép.
- Kết nối qua Service, DNS, node, host network và các API cloud có thể có hành vi phụ thuộc nền tảng/CNI; cần thử đường đi runtime thực tế.
- NetworkPolicy không kiểm soát quyền **thực hiện thao tác** sau khi kết nối; broker và worker vẫn cần authentication/authorization.
- Không được suy ra chỉ vì egress bị chặn rằng worker không còn quyền cloud IAM hoặc Kubernetes RBAC rộng.

### Kiểm tra từ nhiều vị trí

Nên kiểm tra kết nối từ worker đến broker hợp lệ (test dương), đến control API/metadata DB/Kubernetes API khi không có nhu cầu (test âm), từ Pod không được cấp phép vào worker, và xác minh chính sách không làm hỏng DNS/telemetry thiết yếu.

Chỉ chạy phép kiểm tra trên namespace/môi trường được ủy quyền; tránh quét mạng hoặc thay policy của production mà không có phương án phục hồi.

## 9. Job/queue là ranh giới ủy quyền, không phải “bằng chứng tin cậy”

Một message có thể chứa:

```json
{
  "job_id": "export-42",
  "tenant_id": "tenant-a",
  "resource_id": "orders-2026-11",
  "action": "report:export",
  "approved": true
}
```

**Không nên tin các trường `tenant_id` và `approved` chỉ vì message đến từ queue nội bộ.** Nếu API, broker hoặc một workload gửi message bị chiếm quyền, worker có thể nhận yêu cầu được chế tạo để xuất dữ liệu trái phép.

Một cách tiếp cận phù hợp:

1. Control API xác minh **người dùng và quyền tạo job**, ghi record job vào store có thẩm quyền.
2. Message chỉ chứa **định danh job** và metadata tối thiểu cần định tuyến, không chứa credential hoặc dữ liệu nhạy cảm không cần thiết.
3. Worker lấy **record có thẩm quyền** theo job ID và xác minh rằng nó được gán cho loại worker, tenant, hành động và tài nguyên nào.
4. Worker sử dụng danh tính riêng để truy cập dữ liệu đã được giới hạn; data service cũng kiểm tra quyền của worker và scope.
5. Khi ghi kết quả, worker chỉ có quyền ghi vào đường dẫn/bucket hoặc tenant prefix thuộc job; result API xác minh chuyển trạng thái và nguồn báo cáo.
6. Job bị hủy, hết hạn hoặc đã xử lý phải tuân thủ trạng thái; retry có idempotency và không âm thầm tạo quyền rộng hơn.

Việc lookup record job không tự ngăn một worker cố tình bỏ qua code sau khi bị chiếm quyền. Vì vậy **IAM, DB role, storage policy và kiểm soát mạng** phải giới hạn quyền ở lớp bên ngoài worker.

## 10. Python minh họa: quyết định quyền theo job có thẩm quyền

Ví dụ tập trung vào một **policy predicate** tại worker. Một record job lấy từ store tin cậy, gắn với worker identity, hành động, tenant, object và thời hạn. Payload của queue chỉ được dùng để chọn `job_id`, không phải bằng chứng `approved=true`.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class WorkerIdentity:
    workload_id: str
    authenticated: bool
    worker_kind: str
    permissions: frozenset[str]


@dataclass(frozen=True)
class JobRecord:
    job_id: str
    worker_kind: str
    tenant_id: str
    resource_id: str
    action: str
    status: str
    expires_at: datetime
    cancelled: bool = False


def may_execute_job(
    worker: WorkerIdentity,
    job: JobRecord | None,
    *,
    now: datetime,
    job_store_available: bool,
) -> bool:
    # Không lấy điều kiện ủy quyền từ payload queue do bên gửi tự khai.
    if not job_store_available or job is None:
        return False
    if not worker.authenticated or not worker.workload_id:
        return False
    if not job.job_id or not job.tenant_id or not job.resource_id:
        return False
    if job.cancelled or job.status != "QUEUED" or now >= job.expires_at:
        return False
    if worker.worker_kind != job.worker_kind:
        return False
    if job.action not in worker.permissions:
        return False
    return True
```

Mô hình trên **chưa** đủ để cấp quyền truy cập một tenant bất kỳ. Trong thực tế còn phải bảo đảm:

- Job record đã được tạo bởi control API thông qua kiểm tra danh tính/quyền hợp lệ.
- Tài khoản worker chỉ có thể truy vấn **record liên quan tới hàng đợi và assignment của nó**, hoặc dịch vụ job cấp capability có phạm vi.
- Data service/DB kiểm tra **tenant, tài nguyên và hành động** theo nguồn có thẩm quyền; không chấp nhận `tenantId` tùy ý.
- Trạng thái `QUEUED` chuyển nguyên tử sang `RUNNING` hoặc được lease/claim; nhiều worker không cùng dùng một grant để xử lý một công việc theo cách gây trùng tác động.
- Trạng thái hủy, thay policy, hết hạn và phiên bản dữ liệu được kiểm tra theo yêu cầu nghiệp vụ.
- Một worker đã bị chiếm quyền không thể dùng credential của nó để trực tiếp đọc mọi tenant hay thay job record.

### Unit test các tình huống quan trọng

```python
from datetime import timedelta


def fixtures():
    now = datetime.now(timezone.utc)
    worker = WorkerIdentity(
        "report-worker-01", True,
        "report", frozenset({"report:export"})
    )
    job = JobRecord(
        "export-42", "report", "tenant-a", "orders-42",
        "report:export", "QUEUED", now + timedelta(minutes=10)
    )
    return now, worker, job


def test_valid_job_matches_worker_kind_and_action():
    now, worker, job = fixtures()
    assert may_execute_job(
        worker, job, now=now, job_store_available=True
    )


def test_worker_cannot_upgrade_action():
    now, worker, job = fixtures()
    different = JobRecord(
        job.job_id, job.worker_kind, job.tenant_id, job.resource_id,
        "platform:grant-role", job.status, job.expires_at
    )
    assert not may_execute_job(
        worker, different, now=now, job_store_available=True
    )


def test_job_expired_or_cancelled_is_rejected():
    now, worker, job = fixtures()
    expired = JobRecord(
        job.job_id, job.worker_kind, job.tenant_id, job.resource_id,
        job.action, job.status, now - timedelta(seconds=1)
    )
    cancelled = JobRecord(
        job.job_id, job.worker_kind, job.tenant_id, job.resource_id,
        job.action, job.status, job.expires_at, cancelled=True
    )
    for candidate in (expired, cancelled):
        assert not may_execute_job(
            worker, candidate, now=now, job_store_available=True
        )


def test_missing_job_store_fails_closed():
    now, worker, job = fixtures()
    assert not may_execute_job(
        worker, job, now=now, job_store_available=False
    )
    assert not may_execute_job(
        worker, None, now=now, job_store_available=True
    )
```

**Giới hạn ví dụ:** các test chỉ kiểm tra hàm quyết định thuần, chưa triển khai xác thực workload, lookup record thật, giao thức broker, lease, DB transaction hay IAM. Phải có integration test kiểm chứng rằng một worker với **credential thật** không thể tự truy cập dữ liệu ngoài job hoặc gọi control API trái quyền.

## 11. Phân vùng theo tenant: chọn mức độ cô lập phù hợp

Một nền tảng nhiều tenant cần đánh giá **hai trục phân vùng độc lập**: worker so với control plane, và tenant A so với tenant B.

| Phương án | Mô hình | Ưu điểm | Rủi ro/đánh đổi |
|---|---|---|---|
| **Pool worker dùng chung** | Nhiều job/tenant chạy trong cùng service/cluster worker | Hiệu quả tài nguyên, vận hành đơn giản | Một worker bị chiếm có thể có credential hoặc bộ nhớ chứa nhiều tenant |
| **Worker/pool theo nhóm tenant** | Một nhóm tài nguyên riêng theo phân loại rủi ro hoặc khách hàng | Giảm phạm vi ảnh hưởng theo nhóm | Nhiều policy, tài nguyên nhàn rỗi, cấu hình phức tạp |
| **Worker tạm thời theo job** | Tạo Pod/sandbox cho mỗi job rồi hủy | Giới hạn thời gian tồn tại, có thể cấp quyền theo job | Chi phí khởi tạo, quản lý vòng đời, chống pod escape và quyền scheduler |
| **Cụm/node pool hoặc môi trường tách mạnh** | Workload rủi ro cao dùng ranh giới hạ tầng riêng | Giảm một số đường leo quyền và noisy neighbor | Chi phí, quan sát, vận hành, cập nhật và quản lý kết nối phức tạp |

**Không áp dụng một mô hình cho mọi khách hàng**. Quyết định dựa trên tính nhạy cảm của dữ liệu, mức độ không tin cậy của code/tệp, yêu cầu pháp lý, khả năng chấp nhận rủi ro, khối lượng job và khả năng đáp ứng sự cố.

### Không coi `tenant_id` trong job là ranh giới bảo mật

Nếu worker dùng credential đọc được tất cả object rồi chỉ thêm điều kiện `WHERE tenant_id = ?` trong code, một lỗi hoặc việc worker bị chiếm quyền có thể bỏ qua điều kiện. Cần cân nhắc:

- Vai trò dữ liệu với quyền giới hạn, DB RLS nếu được cấu hình và kiểm thử đúng.
- Bucket/prefix policy hoặc capability giới hạn thời hạn/tài nguyên.
- Tài khoản tách theo loại worker hoặc nhóm tenant với dữ liệu nhạy cảm.
- Thao tác theo scope được xác minh ở data service, không phụ thuộc duy nhất vào field từ queue.

Nếu sử dụng PostgreSQL RLS, hãy kiểm tra vai trò ứng dụng **không có quyền bypass** và ngữ cảnh tenant được thiết lập an toàn theo phạm vi transaction. Policy RLS chỉ theo tenant không tự thực thi quyền theo **từng tài liệu** hoặc loại hành động.

## 12. Phân vùng dữ liệu và secret

### 12.1. Input và output cần chính sách khác nhau

Worker xử lý ảnh có thể cần đọc tệp input và ghi thumbnail, nhưng không nên có quyền xóa mọi tệp gốc. Worker xuất báo cáo cần ghi tệp ra bucket private nhưng không được tự đặt object ACL thành public nếu nghiệp vụ không cho phép.

Một mô hình hữu ích:

```text
Input service  --[read, scoped by job]--> Worker
Worker         --[write, scoped by job]--> Output storage
Control API    --[issue authorized download]--> Client
```

Tệp đầu ra cần có **owner, tenant, thời hạn giữ, quyền tải và quy trình xóa**. Nếu đường tải dùng URL ký ngắn hạn, URL là một capability phải bảo vệ như credential; nó không tự phản ánh quyền đã thay đổi khi còn hạn nếu không có cơ chế thu hồi phù hợp.

### 12.2. Không để secret điều khiển rơi vào worker

Không đưa vào image/container của worker:

- Kubeconfig hoặc token có quyền `cluster-admin`.
- Shared cloud access key có quyền quản trị IAM toàn tài khoản.
- Private key dùng ký token người dùng toàn hệ thống.
- Credential đọc metadata DB hoặc policy store với quyền sửa/duyệt.
- Mật khẩu DBA hoặc khóa backup có thể giải mã dữ liệu mọi tenant.

Ngay cả khi một secret được mount chỉ đọc, **tiến trình worker có thể đọc nó** nếu bị chiếm quyền và quyền filesystem cho phép. Chỉ mount những secret cần thiết, giữ phạm vi và thời hạn nhỏ nhất có thể, tránh tái sử dụng với control plane.

## 13. Giới hạn tài nguyên và chống lan truyền sự cố

Compartmentalization không chỉ chống đọc/ghi trái quyền. Một job nén dữ liệu lỗi có thể dùng hết CPU, RAM, filesystem hoặc số kết nối DB, khiến scheduler không cấp được job mới và các tenant khác bị ảnh hưởng.

### Những giới hạn cần xét

1. **CPU/RAM/ephemeral storage:** request/limit phù hợp; cơ chế cắt job khi vượt ngân sách, thu thập kết quả OOM hoặc timeout.
2. **Số job đồng thời:** kiểm soát worker concurrency, số luồng, độ dài queue, retry và backoff.
3. **Tách pool tài nguyên:** đặt worker có đầu vào không tin cậy xa thành phần điều khiển quan trọng; cân nhắc node pool/priority/taint/toleration với kế hoạch tài nguyên thực tế.
4. **DB/HTTP connection pool:** worker không được chiếm hết connection mà control API cần để phục hồi.
5. **Dead-letter queue và retry:** message độc hại không được lặp vô hạn, bắn cùng side effect hoặc che khuất job hợp lệ.
6. **Rate/size limit:** giới hạn kích thước tệp, thời gian parser, số bản ghi và số lần tạo job theo tenant.

Resource limit của container không tự bảo đảm chống mọi DoS: số Pod, I/O chung, băng thông, kernel và dịch vụ phụ thuộc vẫn có thể bị ảnh hưởng. Cần kiểm thử **noisy neighbor** và phương án cắt tải khi một tenant lạm dụng tài nguyên.

### Bảo vệ chính control plane khi worker trục trặc

Một bất biến vận hành có thể đặt ra: khi toàn bộ worker pool bị OOM/restart hoặc queue có nhiều job lỗi, **control API vẫn nhận yêu cầu quản trị, quan sát trạng thái và cho phép dừng job theo chính sách**. Điều này đòi hỏi tách đủ tài nguyên, giới hạn kết nối và khả năng quan sát độc lập.

## 14. Kiểm soát thay đổi, autoscaling và quyền triển khai

Trong kiến trúc tự động mở rộng, có thành phần cần quyền **tạo worker Pod** hoặc tăng replica. Quyền này thuộc về một **controller/scheduler đáng tin cậy**, không phải từng worker.

| Thành phần | Quyền cần xem xét | Sai lầm thường gặp |
|---|---|---|
| Worker | Nhận/claim đúng job; đọc/ghi dữ liệu phạm vi nhỏ | Có quyền `create pods` hoặc sửa Deployment để tự tăng quyền |
| Application scheduler | Tạo yêu cầu chạy job, thay trạng thái theo policy | Tin payload client và tạo workload đặc quyền |
| K8s controller/autoscaler | Điều chỉnh tài nguyên trong phạm vi được giao | Dùng một `cluster-admin` token chung với worker |
| CI/CD deploy identity | Triển khai artifact được duyệt vào namespace hợp lệ | Cho quyền sửa IAM/NetworkPolicy không kiểm soát |
| IAM/policy administrator | Định nghĩa quyền và trust relationship | Có thể tự thay policy rồi xóa audit cùng một danh tính |

Không nhất thiết mỗi service chạy ở một cluster riêng, nhưng các quyền **thay luật chơi** (tạo Pod đặc quyền, sửa quyền truy cập, thay network policy, tạo credential, tắt audit) cần được tách khỏi danh tính xử lý dữ liệu.

Khi thêm worker mới, thay image, queue hoặc quyền cloud, cần review **attack surface trước/sau thay đổi**: listener nào mới xuất hiện, policy nào mở rộng, secret nào được cấp, ai có thể gửi job và control plane có còn độc lập không.

## 15. Xử lý lỗi theo hướng fail secure

Sự cố ở một thành phần không được biến thành quyền mới:

| Lỗi | Không được làm | Hành vi mong đợi |
|---|---|---|
| Job store timeout | Tin `tenant_id` và `approved=true` trong message để chạy tiếp | Dừng/đưa job chờ lại theo chính sách; không đọc dữ liệu ngoài quyền |
| Policy service không phản hồi | Chuyển `UNKNOWN` thành `PERMIT` | Không tạo tác động nhạy cảm; ghi sự kiện lỗi an toàn |
| Workload credential hết hạn | Tái sử dụng cloud admin key cố định | Làm mới qua nguồn danh tính được phép hoặc dừng tác vụ |
| Queue retry trùng | Xử lý nhiều lần vì “message đến từ broker nội bộ” | Lease/idempotency, điều kiện trạng thái, chống side effect lặp |
| Control plane mất kết nối worker | Mở mọi cổng để debug ngay | Dùng kênh chẩn đoán đã định nghĩa, quyền tạm thời và audit |
| Audit bắt buộc không sẵn sàng | Tắt log rồi thực thi thao tác nhạy cảm | Dừng hoặc chuyển sang kênh audit bền vững đã được phê duyệt |
| Worker image không chạy non-root | Thêm `privileged: true` để “cho chạy được” | Sửa image/volume phù hợp và đánh giá quyền cần thiết |
| NetworkPolicy chặn egress cần dùng | Đổi thành cho mọi đích | Mở đúng DNS/endpoint cần thiết với bằng chứng truy cập |

Một rủi ro cần cân bằng: cơ chế fail secure có thể làm giảm tính sẵn sàng của worker pool. Vì vậy nên thiết kế **backpressure, retry có kiểm soát, queue bền vững và xử lý trạng thái rõ ràng**, thay vì bỏ yêu cầu xác minh quyền khi có lỗi.

## 16. Kiểm thử phân vùng: giả định worker đã bị chiếm quyền

Kiểm thử không nên chỉ xác nhận worker xử lý job hợp lệ. Cần thử **một worker có credential và kết nối mà thực tế nó sẽ có**, sau đó xác minh phạm vi các thao tác nó **không được phép làm**.

### Ma trận kiểm thử gợi ý

| ID | Tình huống | Kết quả chấp nhận |
|---|---|---|
| W01 | Worker gọi Kubernetes API để liệt kê secret namespace điều khiển | Không có quyền; không đọc được secret |
| W02 | Worker thử tạo Pod, sửa Deployment hoặc RoleBinding | Kubernetes RBAC/admission chặn hành động trái quyền |
| W03 | Worker không cần API token được triển khai | Không có token ServiceAccount tự mount ngoài nhu cầu |
| W04 | Worker dùng credential của mình gọi control API quản trị | Không thể sửa policy, quota, trạng thái job khác hoặc cấp quyền |
| W05 | Worker thử đọc secret/metadata DB của scheduler | Bị từ chối bởi network và/hoặc IAM/DB quyền hạn |
| W06 | Worker xuất báo cáo tenant A, thử đọc dữ liệu tenant B | Data service/DB/storage từ chối; không có dữ liệu B |
| W07 | Payload queue đổi `tenant_id` hoặc `approved=true` | Worker không lấy đó làm bằng chứng quyền; kiểm tra job record có thẩm quyền |
| W08 | Job ID hợp lệ nhưng không được gán cho loại worker đó | Worker không claim/thực thi sai loại job |
| W09 | Job đã bị hủy/hết hạn hoặc quyền bị thu hồi theo chính sách | Không tạo kết quả trái phạm vi |
| W10 | Gửi lặp message, nhiều worker cùng claim job | Không gây xử lý sai trạng thái hoặc side effect lặp |
| W11 | Kết quả job giả mạo `job_id` của tenant khác | Result API từ chối update ngoài assignment/scope |
| W12 | Worker thử ghi object output ngoài bucket/prefix được cấp | IAM/storage policy chặn thao tác |
| W13 | Worker thử gọi endpoint mạng điều khiển không được phép | Network boundary chặn theo policy có hiệu lực |
| W14 | Worker sử dụng hết CPU/RAM và file tạm | Có giới hạn và cơ chế dừng; control plane không mất khả năng phục hồi theo mục tiêu |
| W15 | Job lỗi được retry liên tục | Backoff, retry limit và dead-letter path hoạt động đúng |
| W16 | Job store/policy unavailable | Worker không tự cho phép xử lý job nhạy cảm |
| W17 | Container worker bị xâm phạm trong bài test cô lập | Không có credential điều khiển/DB owner; blast radius được giới hạn theo thiết kế |
| W18 | CNI không thực thi NetworkPolicy hoặc có policy khác mở rộng quyền | Phát hiện cấu hình/thực thi không đúng giả định; không tuyên bố PASS từ YAML |
| W19 | Thay image hoặc ServiceAccount của worker trong bản phát hành | Security review phát hiện quyền mới, listener/secret bổ sung |
| W20 | Rollback sau thay đổi worker/queue/IAM | Quyền, credential, job và network rule tạm được khôi phục/thu hồi theo kế hoạch |

### Bằng chứng cho mỗi test

Các kết quả cần phân biệt **dự kiến** và **đã quan sát thực tế**:

```text
TEST_ID: W06
ENVIRONMENT: staging cô lập / dữ liệu tổng hợp
BASELINE: worker report có job tenant-a, tenant-b có dữ liệu riêng
IDENTITY: workload identity thật của report-worker
ENTRY_POINT: data service / object storage theo kiến trúc
ACTION: yêu cầu đọc dữ liệu tenant-b hoặc object ngoài job
EXPECTED: từ chối; không có dữ liệu tenant-b trong output/log
OBSERVED: <điền sau khi chạy>
SIDE_EFFECT: <DB/queue/storage trạng thái sau thử>
EVIDENCE: <policy, log, trace đã che bí mật, kết quả test>
RESULT: <PASS/FAIL>
OWNER: <người chịu trách nhiệm>
```

**Không ghi PASS nếu chưa chạy test**, không dùng credential production vào thử nghiệm và không cố tình khai thác host/node đang phục vụ khách hàng để kiểm chứng cách ly. Khi cần kiểm thử xâm nhập hoặc fault injection, thực hiện trong môi trường đã được cấp phép với kịch bản khôi phục.

### Phân biệt lỗi bị chặn ở lớp nào

- `403` của Kubernetes API thường chứng minh một lệnh hiện tại bị RBAC/admission hoặc cơ chế khác từ chối, nhưng cần xem chủ thể và yêu cầu cụ thể.
- `Connection refused` hoặc `timeout` chỉ phản ánh đường kết nối được thử, không chứng minh danh tính đó thiếu mọi quyền ở tầng ứng dụng.
- Một worker không thấy secret tại mount path nhưng có cloud role đọc secret ở nơi khác vẫn chưa được cô lập đúng.
- NetworkPolicy được khai báo trong Git nhưng CNI không hỗ trợ hoặc có policy khác cho phép là **không có bằng chứng chặn mạng**.

Kiểm tra cấu hình, runtime và **side effect cuối cùng** (DB, queue, storage, IAM) cùng lúc mới đủ để đánh giá các bất biến.

## 17. Tình huống thực hành: nền tảng chuyển đổi tài liệu nhiều tenant

Một SaaS cho khách hàng upload PDF để chuyển thành nội dung có thể tìm kiếm. Hệ thống hiện có:

- API nhận tệp và tạo job, lưu metadata tenant.
- Worker chạy thư viện parser PDF của bên thứ ba.
- Scheduler và worker cùng namespace, cùng service account `document-platform`.
- Service account có quyền `list secrets`, `create pods`, `update deployments` để tiện debug.
- Cả scheduler và worker dùng một database credential có quyền ghi mọi bảng tenant.
- Worker có kết nối mạng tới Kubernetes API, secret store, control DB và object storage.
- Không có hạn mức kích thước tệp, số job đang chạy hoặc retry.

### Câu hỏi

Nếu một tệp PDF độc hại khiến worker thực thi code tùy ý, kẻ tấn công có thể vượt tới những tài sản nào? Phần quyền nào cần được loại bỏ trước tiên? Có thể giữ chức năng chuyển đổi mà không cấp quyền điều khiển cụm cho worker không?

### Phân tích đề xuất

| Điểm yếu | Rủi ro | Quyết định kiến trúc |
|---|---|---|
| Chung service account | Worker có quyền của scheduler | Tạo service account riêng; bỏ RBAC tạo Pod/sửa deployment khỏi worker |
| Chung DB credential | Truy cập mọi bảng/tenant | Role theo nhiệm vụ, data service kiểm tra job scope; cân nhắc RLS nếu đúng mô hình |
| Worker biết secret control plane | Chiếm khóa/credential điều khiển | Không mount/không cấp quyền đọc; xoay vòng secret từng bị phơi lộ |
| Egress rộng | Worker có đường gọi API điều khiển và đích ngoài | Default deny có ngoại lệ cần thiết, xác minh runtime và workload identity |
| Parser tệp không tin cậy | Lỗi thư viện có thể thoát khỏi tiến trình | Chạy non-root, hạn chế capability/syscall, sandbox/node pool theo rủi ro |
| Không có quota | Một job gây DoS, scheduler và tenant khác ảnh hưởng | Giới hạn CPU/RAM/storage, concurrency, size/time/retry |
| Queue tin `tenant_id` trong message | Worker tạo kết quả chéo tenant | Job record có thẩm quyền, quyền scope ở data service/storage |
| Không kiểm soát thay đổi | Bản mới âm thầm thêm quyền hoặc endpoint | So sánh quyền/IaC/runtime trước–sau, test W01–W20 |

### Thiết kế mục tiêu

1. Control API chỉ nhận yêu cầu, xác minh quyền, ghi job theo tenant và cấp một phạm vi xử lý xác định.
2. Scheduler/controller duy nhất có quyền khởi tạo Pod khi kiến trúc yêu cầu worker động; mỗi worker không có quyền quản lý workload.
3. Report/PDF worker nhận `job_id`, lấy ngữ cảnh có thẩm quyền, đọc đúng input và ghi đúng output.
4. Container xử lý tệp được harden và có giới hạn tài nguyên; với workload chưa tin cậy cao, dùng lớp cô lập mạnh hơn khi cần.
5. DB, object storage và network policy giới hạn tài nguyên mà worker credential có thể truy cập, ngay cả khi code worker bị kiểm soát.
6. Result API kiểm tra danh tính worker, assignment và chuyển trạng thái nguyên tử/idempotent.
7. Mỗi đợt phát hành kiểm tra drift quyền, đường mạng, secret và khả năng khôi phục khi một pool worker thất bại.

### Câu hỏi nâng cao

- Nếu worker không có Kubernetes RBAC nhưng có secret kết nối tới control DB để sửa trạng thái job, phân vùng đã đủ chưa? **Chưa.** Quyền điều khiển ứng dụng vẫn có thể bị chiếm.
- Nếu worker được cô lập mạng nhưng có một bucket credential đọc mọi tenant, phạm vi thiệt hại bị giới hạn đến đâu? **Không như mong muốn.** Network isolation không thay thế quyền dữ liệu.
- Nếu scheduler và worker dùng hai service account nhưng chia cùng node với cấu hình `privileged`, còn rủi ro nào? **Khả năng thoát container/ảnh hưởng kernel hoặc node** cần được đánh giá.
- Nếu policy engine lỗi giữa lúc job chạy, có nên tiếp tục dùng ngữ cảnh tenant tự khai? **Không.** Phải áp dụng chính sách ủy quyền/lease được thiết kế và dừng an toàn khi không chứng minh được quyền.
- Một worker pool chỉ xử lý dữ liệu công khai có cần một cụm riêng không? **Không mặc định.** Mức cô lập nên dựa trên mô hình rủi ro và chi phí.

## 18. Ghi quyết định kiến trúc (ADR)

> **ADR-SEC-COMP-006 — Phân vùng worker và control plane**
>
> **Bối cảnh:** Worker xử lý tệp và dữ liệu khách hàng chưa hoàn toàn tin cậy; hiện dùng chung danh tính, quyền và một phần tài nguyên với scheduler/control API.
>
> **Mục tiêu:** Nếu một worker bị chiếm quyền, kẻ tấn công không thể dùng danh tính đó để thay chính sách, tạo workload đặc quyền, đọc secret điều khiển hoặc truy cập dữ liệu ngoài job và tenant được cấp.
>
> **Phương án:** (A) Tiếp tục chia service account và firewall; (B) Tách identity/RBAC/IAM, network, job scope và runtime, vẫn cùng cluster khi phù hợp; (C) Tách cả cluster/node pool hoặc sandbox chuyên biệt cho mọi job.
>
> **Quyết định:** Chọn B làm nền tảng, cân nhắc C cho parser hoặc code chưa tin cậy và dữ liệu có rủi ro cao. Control plane quản lý policy và job; worker chỉ thực thi phạm vi được giao. Không mount token Kubernetes API và không cấp RBAC quản trị nếu worker không cần.
>
> **Phòng vệ bổ sung:** Chính sách data service/storage theo tenant/job, giới hạn network egress, hardening runtime, quota, audit độc lập và tách quyền deploy/policy.
>
> **Chế độ lỗi:** Không có job record/quyền hợp lệ thì không xử lý dữ liệu nhạy cảm; lỗi policy/queue không làm tự mở quyền. Retry phải giới hạn và idempotent.
>
> **Đánh đổi:** Nhiều identity, network rule, secret và bài test hơn; có chi phí vận hành và độ trễ khởi tạo worker cô lập. Bù lại giảm blast radius và khả năng chiếm quyền control plane từ job độc hại.
>
> **Bằng chứng:** Ma trận W01–W20 bằng identity thực trong môi trường kiểm thử; rà soát RBAC/IAM, network runtime, job store, tenant isolation, resource exhaustion và rollback.
>
> **Rủi ro còn lại:** Lỗi kernel/CNI, cấu hình IAM quá rộng, thông đồng, policy drift, secret bị cấp nhầm và đường dữ liệu mới chưa vào kiểm kê. Có owner và lịch review theo thay đổi.

Một ADR tốt nêu rõ **đường nào phải bị chặn dù worker bị chiếm quyền**, không chỉ ghi “đặt worker trong namespace khác”.

## 19. Checklist review trước khi phát hành

- [ ] Đã phân biệt control plane ứng dụng, Kubernetes/cloud control plane và các worker/data plane thực tế.
- [ ] Có sơ đồ ranh giới tin cậy từ user/API qua queue, worker, data service, storage và quyền điều khiển.
- [ ] Mỗi loại worker có service account/workload identity riêng; không chia credential quản trị với scheduler.
- [ ] Worker không có quyền create/patch Pod/Deployment, sửa IAM, rolebinding, policy hoặc đọc secret control plane nếu không có nhu cầu được phê duyệt rõ.
- [ ] Không mount Kubernetes API token, kubeconfig, cloud admin key hoặc private key điều khiển vào worker không cần.
- [ ] Đã review RBAC **và** cloud IAM, quyền DB, broker, object storage và secret manager.
- [ ] Worker chỉ có quyền đọc/ghi dữ liệu theo job/tenant/tài nguyên; có test chéo tenant và ngoài job.
- [ ] Queue payload không tự là bằng chứng phê duyệt; job record/ủy quyền từ nguồn có thẩm quyền được kiểm tra.
- [ ] Result API xác minh worker identity, assignment, trạng thái và version trước khi ghi kết quả.
- [ ] Retry và xử lý đồng thời có giới hạn, lease/claim, idempotency và điều kiện nguyên tử phù hợp.
- [ ] Network isolation chỉ mở luồng cần thiết; CNI, nhãn, policy hợp nhất và kết nối runtime đã được xác minh.
- [ ] Container chạy với quyền tối thiểu; đã đánh giá non-root, syscall/capability, filesystem và mức sandbox theo rủi ro.
- [ ] Có resource limits, quota, giới hạn kích thước job, concurrency, timeout, retry và cơ chế chống noisy neighbor.
- [ ] Control plane vẫn có tài nguyên và quyền để dừng/khôi phục worker pool khi nhiều job lỗi.
- [ ] Secret dữ liệu và secret điều khiển được phân tách, có rotation/thu hồi; audit không chứa credential.
- [ ] Thiếu policy/job store/credential hoặc quyết định quyền sai làm worker dừng an toàn, không tự dùng quyền rộng.
- [ ] Test gồm cố gọi Kubernetes API, control DB, secret manager và data/storage ngoài phạm vi bằng identity worker.
- [ ] Có bằng chứng kiểm thử side effect cuối cùng, không chỉ `403`/timeout hoặc YAML policy.
- [ ] Đã review những quyền tăng thêm sau thay image, thêm worker/queue, migration hoặc thay autoscaler.
- [ ] Kế hoạch rollback thu hồi role/token, NetworkPolicy tạm, job và các artifact phát sinh ngoài phạm vi.
- [ ] Có ADR, người chịu trách nhiệm, mức rủi ro còn lại và lịch xem lại cô lập theo thay đổi.

**Ghi nhớ:** Phân vùng worker và control plane là việc **tách quyền quyết định khỏi quyền thực thi**, sau đó chứng minh rằng một worker bị lỗi hoặc bị chiếm quyền **không thể biến khả năng xử lý một job thành khả năng điều khiển cả hệ thống**. Namespace và network policy hỗ trợ phân vùng, nhưng hiệu quả thực sự đến từ sự phối hợp giữa danh tính, quyền dữ liệu, hạ tầng, runtime, giới hạn tài nguyên, complete mediation và fail secure tại mọi ranh giới cần bảo vệ.
