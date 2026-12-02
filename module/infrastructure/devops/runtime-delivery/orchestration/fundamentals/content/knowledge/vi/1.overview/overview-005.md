# Phân biệt container runtime, điều phối container và điều phối quy trình công việc

Khi triển khai một hệ thống gồm nhiều dịch vụ hoặc nhiều bước xử lý, ta thường gặp ba khái niệm: **container runtime**, **điều phối container (container orchestration)** và **điều phối quy trình công việc (workflow orchestration)**. Chúng có liên hệ chặt chẽ nhưng giải quyết những bài toán khác nhau:

- Container runtime thực thi một container trên một máy.
- Nền tảng điều phối container quản lý workload trên nhiều máy trong cluster và duy trì trạng thái mong muốn.
- Bộ điều phối quy trình công việc quản lý thứ tự, điều kiện và kết quả của các tác vụ tạo thành một quy trình.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học tìm hiểu cách cluster duy trì trạng thái workload thông qua scheduling, discovery, lưu trữ và quản lý vòng đời. Ba khái niệm trên giúp xác định thành phần nào chịu trách nhiệm ở từng lớp khi thực hành rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố. Một hệ thống có thể dùng cả ba lớp cùng lúc.

## 1. Nhìn từ ba câu hỏi khác nhau

Hãy bắt đầu bằng ba câu hỏi:

1. **Làm thế nào để chạy tiến trình đã đóng gói trong container trên một node?** Đây là phạm vi của container runtime.
2. **Làm thế nào để chạy đúng số lượng workload trên cluster, đặt chúng lên node phù hợp và khôi phục khi có lỗi?** Đây là phạm vi của điều phối container.
3. **Làm thế nào để chạy các tác vụ theo đúng thứ tự, chỉ chạy bước sau khi bước trước đạt điều kiện và xử lý khi một bước thất bại?** Đây là phạm vi của điều phối quy trình công việc.

Có thể hình dung một ứng dụng cần ba lớp này như sau:

| Lớp | Đơn vị được quản lý | Câu hỏi trung tâm | Phạm vi điển hình |
|---|---|---|---|
| Container runtime | Container và tiến trình bên trong container | Chạy, dừng và quản lý container trên node này như thế nào? | Một máy hoặc một node |
| Container orchestration | Pod, workload, service và tài nguyên cluster | Đặt workload ở đâu và duy trì trạng thái mong muốn ra sao? | Nhiều node trong cluster |
| Workflow orchestration | Task, bước xử lý, lần chạy và quan hệ phụ thuộc | Chạy các bước nào, theo thứ tự và điều kiện nào? | Một quy trình xuyên qua nhiều tác vụ hoặc hệ thống |

Tên gọi có chữ “orchestration” ở hai lớp sau dễ gây nhầm lẫn. Điểm phân biệt quan trọng là **đối tượng được điều phối**: một bên quản lý vòng đời workload hạ tầng; bên kia quản lý tiến trình xử lý ở cấp tác vụ.

## 2. Container runtime: thực thi container trên một node

Container là cách đóng gói ứng dụng cùng các thư viện và cấu hình cần thiết để tiến trình có thể chạy trong một môi trường được cô lập. Trên Linux, cơ chế cô lập thường dựa vào các tính năng của kernel như namespaces và cgroups. Image cung cấp filesystem và metadata để tạo container; container khi chạy vẫn sử dụng kernel của máy chủ.

**Container runtime** là phần mềm chịu trách nhiệm tạo và quản lý môi trường thực thi đó. Tùy cách triển khai, cụm từ này có thể chỉ một runtime cấp cao hoặc runtime cấp thấp:

- **Runtime cấp cao**, chẳng hạn containerd hoặc CRI-O, quản lý vòng đời container và image, chuẩn bị filesystem, phối hợp snapshot và gọi thành phần thực thi cấp thấp.
- **Runtime cấp thấp**, chẳng hạn runc, tạo tiến trình container theo cấu hình runtime, thiết lập các ranh giới cô lập cần thiết rồi khởi chạy tiến trình.
- **Docker Engine** là một nền tảng có daemon và API để xây dựng, phân phối và chạy container. Trong kiến trúc phổ biến, Docker Engine sử dụng containerd và runc ở các lớp bên dưới. Vì vậy, Docker, containerd và runc có liên quan nhưng không phải ba tên gọi có thể thay thế cho nhau.

Các chuẩn OCI (Open Container Initiative) giúp image và cấu hình thực thi container có định dạng tương thích giữa nhiều công cụ. Nhờ đó, image được tạo bởi một công cụ đóng gói có thể được chạy bởi runtime tương thích mà không phụ thuộc vào chính công cụ đã tạo image.

### Runtime làm những việc gì?

Một runtime thường tham gia các công việc sau:

1. Nhận yêu cầu tạo container cùng image và cấu hình.
2. Tải image nếu image chưa có trên node, sau đó chuẩn bị các lớp filesystem.
3. Tạo container với các thiết lập như lệnh khởi chạy, biến môi trường, mount, giới hạn tài nguyên và các tùy chọn bảo mật được cung cấp.
4. Khởi chạy, theo dõi, dừng và thu thập trạng thái tiến trình container.
5. Giải phóng tài nguyên thực thi khi container kết thúc hoặc bị xóa.

Runtime hoạt động trong phạm vi node mà nó phục vụ. Nó có thể biết container nào đang chạy trên node đó, nhưng không tự quyết định toàn cluster cần bao nhiêu bản sao của ứng dụng, node nào nên nhận workload tiếp theo hoặc service nào cần được công bố cho các workload khác.

### Runtime trong Kubernetes

Trong Kubernetes, kubelet chạy trên mỗi node và giao tiếp với container runtime thông qua **Container Runtime Interface (CRI)**. CRI là giao diện để kubelet gửi các yêu cầu như tạo hoặc dừng sandbox và container. Các runtime như containerd và CRI-O cung cấp khả năng tích hợp theo giao diện này.

Luồng đơn giản trên một node:

1. Kubelet nhận trạng thái Pod mà control plane yêu cầu node duy trì.
2. Kubelet gọi runtime qua CRI để chuẩn bị môi trường và chạy container.
3. Runtime xử lý image và vòng đời container; runtime cấp thấp thực hiện việc tạo tiến trình.
4. Kubelet theo dõi trạng thái và báo cáo lại cho Kubernetes.

Vì vậy, khi một nhóm chọn Docker để build image, điều đó không có nghĩa cluster Kubernetes bắt buộc phải dùng Docker Engine làm runtime. Image tương thích OCI có thể được chạy bởi runtime CRI phù hợp. Khi vận hành cluster, cần kiểm tra runtime thực tế của node thay vì suy luận từ công cụ được dùng để build image.

### Runtime không chịu trách nhiệm gì?

Container runtime không phải scheduler của cluster. Nó không tự:

- Chọn node tốt nhất trong số nhiều node.
- Duy trì ba replica của một ứng dụng khi một replica biến mất.
- Tạo địa chỉ service ổn định để các ứng dụng khác tìm thấy workload.
- Quyết định thứ tự chạy giữa các bước xử lý dữ liệu.
- Thực hiện chính sách rollout toàn cluster hoặc autoscaling theo tải.

Đó là các nhiệm vụ thuộc những lớp quản lý cao hơn.

## 3. Điều phối container: duy trì workload trên cluster

**Container orchestration** là việc quản lý và phối hợp workload được đóng gói trong container trên một nhóm node. Một nền tảng điều phối nhận mô tả về trạng thái mong muốn, phân bổ workload lên cluster và liên tục điều chỉnh trạng thái thực tế để tiến gần trạng thái đó.

Kubernetes là một ví dụ phổ biến. Người vận hành thường khai báo trạng thái mong muốn qua API, chẳng hạn một Deployment cần ba Pod chạy cùng phiên bản image. Control plane và các thành phần trên node phối hợp để thực hiện yêu cầu đó.

### Trạng thái mong muốn và vòng lặp reconciliation

Điểm cốt lõi của mô hình điều phối là **desired state** (trạng thái mong muốn) và **reconciliation loop** (vòng lặp đối soát, điều chỉnh).

Ví dụ, cấu hình Deployment yêu cầu ba replica:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:1.4.0
          ports:
            - containerPort: 8080
~~~

Khi áp dụng cấu hình, người vận hành đang yêu cầu cluster duy trì ba Pod phù hợp với template. Nếu hiện tại chỉ có hai Pod, controller nhận ra chênh lệch và tạo thêm Pod. Nếu có bốn Pod do trạng thái phát sinh ngoài dự kiến, controller có thể đưa số lượng về ba. Scheduler chọn node cho Pod chưa được gán node; kubelet trên node được chọn yêu cầu runtime tạo container.

Vòng lặp này tiếp tục chạy trong suốt vòng đời workload. Nó giúp cluster phản ứng với sự cố và thay đổi cấu hình mà không cần người vận hành tự thực hiện từng thao tác.

### Những năng lực chính của container orchestration

**Scheduling và quản lý tài nguyên.** Scheduler chọn node cho Pod dựa trên yêu cầu tài nguyên, tài nguyên còn trống, ràng buộc placement, taints và tolerations, affinity cùng các điều kiện liên quan. Scheduler quyết định Pod chạy ở node nào; runtime tại node thực hiện việc khởi chạy container.

**Quản lý vòng đời và tự phục hồi.** Controller theo dõi workload và tạo, xóa hoặc thay thế đối tượng để tiến gần trạng thái mong muốn. Khi một Pod thuộc Deployment bị mất, controller có thể tạo Pod thay thế. Khi một node gặp sự cố, các workload phù hợp có thể được lập lịch lại trên node khỏe mạnh, tùy loại workload và điều kiện tài nguyên.

**Rollout và rollback.** Deployment có thể cập nhật Pod theo chiến lược rolling update để thay phiên bản từng phần, theo dõi mức độ sẵn sàng và hỗ trợ quay lại revision trước khi cần. Việc rollout cần kết hợp readiness probe, giới hạn tài nguyên và chính sách cập nhật phù hợp để giảm gián đoạn.

**Service discovery và cân bằng lưu lượng.** Pod có thể được tạo lại và nhận địa chỉ IP khác. Service cung cấp điểm truy cập ổn định cho một nhóm Pod phù hợp với selector. DNS trong cluster giúp workload tìm service theo tên. Cơ chế này giảm sự phụ thuộc vào địa chỉ cụ thể của từng Pod.

**Lưu trữ bền vững.** Volume và PersistentVolumeClaim cho phép workload yêu cầu dung lượng lưu trữ theo nhu cầu. CSI (Container Storage Interface) là giao diện tích hợp các hệ thống lưu trữ. Với workload có dữ liệu cần giữ qua lần thay Pod, cần chọn loại volume và chính sách lưu trữ phù hợp; filesystem tạm thời trong container không nên được xem là nơi lưu dữ liệu bền vững.

**Autoscaling.** Horizontal Pod Autoscaler có thể điều chỉnh số replica dựa trên metrics và mục tiêu cấu hình. Cluster Autoscaler, nếu được triển khai, có thể điều chỉnh số node khi cluster thiếu hoặc dư năng lực. Autoscaling cần metrics đáng tin cậy, request tài nguyên hợp lý và giới hạn min/max phù hợp.

**Phân quyền và giới hạn.** RBAC kiểm soát ai hoặc thành phần nào được phép thực hiện thao tác trên API. ResourceQuota và LimitRange giúp giới hạn mức sử dụng tài nguyên trong namespace. NetworkPolicy có thể kiểm soát luồng mạng giữa các Pod khi plugin mạng hỗ trợ chính sách này.

**Quan sát và chẩn đoán.** Trạng thái Pod, Event, log container, metrics tài nguyên và thông tin node giúp xác định lỗi nằm ở bước scheduling, tải image, mount volume, khởi chạy tiến trình hay kiểm tra readiness. Điều phối tự phục hồi không loại bỏ nhu cầu chẩn đoán nguyên nhân gốc.

### Các loại workload thường gặp

Kubernetes cung cấp nhiều loại đối tượng để mô tả mục đích chạy khác nhau:

| Đối tượng | Mục đích chính | Ví dụ |
|---|---|---|
| Deployment | Duy trì các replica của ứng dụng dạng stateless và hỗ trợ rollout | Web API, frontend |
| StatefulSet | Quản lý các Pod cần định danh ổn định và thường gắn với lưu trữ ổn định | Cụm cơ sở dữ liệu |
| DaemonSet | Chạy Pod trên các node phù hợp trong cluster | Agent thu thập log hoặc metrics |
| Job | Chạy một tác vụ hữu hạn cho đến khi đạt điều kiện hoàn thành | Import một lô dữ liệu |
| CronJob | Tạo Job theo lịch | Tác vụ dọn dẹp chạy mỗi đêm |

Job và CronJob có thể giải quyết nhiều tác vụ định kỳ đơn giản. Tuy nhiên, chúng không tự cung cấp đầy đủ năng lực của một workflow engine khi quy trình có nhiều nhánh, phụ thuộc giữa các bước, trạng thái nghiệp vụ, xử lý bù hoặc cần theo dõi toàn bộ lần chạy như một đơn vị.

## 4. Điều phối quy trình công việc: quản lý các bước và quan hệ phụ thuộc

**Workflow orchestration** là việc xác định, khởi chạy và theo dõi một chuỗi tác vụ để hoàn thành một mục tiêu. Mỗi tác vụ có thể là một container, một câu lệnh SQL, một lời gọi API, một hàm xử lý, một thao tác trên hệ thống bên ngoài hoặc một bước cần con người phê duyệt.

Workflow thường được mô tả dưới dạng **DAG** (directed acyclic graph - đồ thị có hướng không chu trình) hoặc state machine. DAG thể hiện quan hệ phụ thuộc: một bước chỉ được bắt đầu khi các bước tiền nhiệm đáp ứng điều kiện. State machine mô tả các trạng thái và sự kiện cho phép chuyển từ trạng thái này sang trạng thái khác.

Ví dụ, quy trình xử lý dữ liệu hàng ngày có thể gồm:

1. Nhận và kiểm tra file đầu vào.
2. Làm sạch dữ liệu sau khi kiểm tra thành công.
3. Tổng hợp dữ liệu sau khi làm sạch.
4. Ghi kết quả vào kho dữ liệu.
5. Gửi thông báo hoàn thành.

Nếu bước kiểm tra thất bại, hệ thống có thể dừng các bước phụ thuộc và gửi cảnh báo. Nếu bước ghi dữ liệu gặp lỗi tạm thời, workflow engine có thể thử lại theo chính sách. Bước gửi thông báo chỉ chạy sau khi ghi dữ liệu thành công.

### Workflow engine thường quản lý những gì?

- **Định nghĩa và phụ thuộc của task:** task nào chạy trước, task nào có thể chạy song song, nhánh nào được chọn theo kết quả.
- **Lịch hoặc sự kiện kích hoạt:** chạy theo giờ, khi có file mới, khi nhận sự kiện hoặc khi một hệ thống khác yêu cầu.
- **Trạng thái lần chạy:** workflow đang chờ, đang chạy, thành công, thất bại, bị hủy hay cần can thiệp.
- **Retry, timeout và giới hạn đồng thời:** xác định số lần thử lại, khoảng chờ, thời gian tối đa và số workflow/task có thể chạy cùng lúc.
- **Truyền dữ liệu giữa các bước:** xác định đầu ra của task trước trở thành đầu vào của task sau như thế nào.
- **Checkpoint và phục hồi:** lưu tiến độ để tiếp tục hoặc chạy lại phần phù hợp sau sự cố, tùy khả năng của engine.
- **Compensation:** thực hiện hành động bù khi quy trình đã tạo ra một số thay đổi nhưng không thể hoàn thành toàn bộ.
- **Theo dõi và kiểm toán:** lưu lịch sử task, thời điểm chạy, kết quả, lỗi và thông tin cần thiết để điều tra.

Một số công cụ thường gặp là Apache Airflow cho pipeline dữ liệu, Argo Workflows cho workflow chạy trên Kubernetes và Temporal cho các workflow ứng dụng cần quản lý trạng thái thực thi bền vững. Mỗi công cụ có mô hình lập trình và thế mạnh riêng; cần chọn theo loại quy trình, yêu cầu lưu trạng thái, cách tích hợp và năng lực vận hành.

### Retry ở cấp workflow cần thiết kế cẩn thận

Workflow engine có thể thử lại một task sau lỗi mạng hoặc lỗi dịch vụ tạm thời. Điều này không có nghĩa task chắc chắn chỉ tạo ra tác động một lần. Một task có thể đã ghi dữ liệu thành công nhưng bị mất phản hồi trước khi workflow engine nhận được kết quả. Khi thử lại, task có nguy cơ ghi trùng hoặc tạo tác động lặp.

Vì vậy, các task có side effect nên được thiết kế **idempotent** (thực hiện lặp lại với cùng đầu vào vẫn đưa hệ thống về cùng kết quả mong muốn), hoặc dùng khóa idempotency, transaction, kiểm tra trạng thái trước khi ghi và cơ chế đối soát. Với các bước đã tạo ra tác động bên ngoài mà không thể hoàn tác trực tiếp, cần xem xét hành động bù và quy tắc xử lý thủ công.

Workflow engine quản lý ngữ nghĩa của quy trình, nhưng không thể tự đảm bảo mọi hệ thống bên ngoài đều hỗ trợ transaction phân tán hoặc exactly-once. Độ tin cậy phụ thuộc vào thiết kế task, lưu trạng thái, giao thức tích hợp và cách xử lý kết quả không chắc chắn.

## 5. So sánh trực tiếp ba lớp

| Tiêu chí | Container runtime | Container orchestration | Workflow orchestration |
|---|---|---|---|
| Mục tiêu | Thực thi container | Duy trì và quản lý workload trên cluster | Hoàn thành quy trình gồm nhiều task |
| Đơn vị chính | Container, tiến trình | Pod, Deployment, Job, Service và tài nguyên cluster | Task, DAG, workflow run hoặc state machine |
| Phạm vi | Một node | Cluster nhiều node | Một hoặc nhiều cluster/hệ thống |
| Quyết định chính | Cách tạo và quản lý tiến trình container | Đặt workload ở đâu, giữ bao nhiêu replica và phục hồi thế nào | Chạy bước nào, khi nào, theo điều kiện nào |
| Phụ thuộc | Image, cấu hình thực thi và tài nguyên node | API/control plane, scheduler, controller, kubelet, runtime và plugin | Định nghĩa workflow, trạng thái task, lịch/sự kiện và tích hợp |
| Ví dụ công cụ | containerd, CRI-O, runc; Docker Engine là nền tảng container có sử dụng runtime bên dưới | Kubernetes | Airflow, Argo Workflows, Temporal |
| Cách xử lý lỗi | Báo trạng thái hoặc kết thúc container; thực thi yêu cầu dừng/xóa | Đối soát trạng thái, tạo lại hoặc lập lịch workload theo chính sách | Retry task, chạy nhánh lỗi, dừng quy trình, tiếp tục hoặc compensation |

Ba lớp có thể cùng xuất hiện trong một hệ thống. Runtime không thay thế control plane; control plane không thay thế workflow engine; workflow engine cũng cần một môi trường thực thi cho các task của nó.

## 6. Ví dụ kết hợp: pipeline xử lý dữ liệu chạy trên Kubernetes

Giả sử một công ty nhận file giao dịch mỗi đêm và cần kiểm tra, biến đổi, tổng hợp rồi nạp dữ liệu vào kho phân tích.

**Workflow orchestrator** quản lý quy trình:

- Sự kiện file mới kích hoạt một lần chạy.
- Task kiểm tra định dạng chạy trước.
- Nếu hợp lệ, task biến đổi và task tổng hợp có thể chạy theo quan hệ phụ thuộc đã khai báo.
- Task nạp dữ liệu chỉ chạy sau khi dữ liệu đã được tổng hợp.
- Nếu task nạp dữ liệu gặp lỗi tạm thời, workflow engine áp dụng retry và ghi nhận lịch sử lần chạy.
- Nếu dữ liệu không hợp lệ, workflow chuyển sang nhánh thông báo lỗi và không chạy các bước phụ thuộc.

**Kubernetes** quản lý các workload thực thi task:

- Workflow engine yêu cầu tạo Pod hoặc Job cho một task.
- API server tiếp nhận đối tượng; scheduler chọn node đáp ứng yêu cầu.
- Kubelet trên node theo dõi Pod và gọi runtime qua CRI.
- Controller của workload và các cơ chế của cluster xử lý vòng đời đối tượng theo loại workload.
- Service, volume, quota và RBAC cung cấp các năng lực hạ tầng cần thiết.

**Container runtime** thực thi chương trình trên node:

- Runtime tải hoặc sử dụng image đã có.
- Runtime tạo môi trường container theo cấu hình.
- Runtime khởi chạy tiến trình kiểm tra, biến đổi, tổng hợp hoặc nạp dữ liệu.
- Runtime cung cấp trạng thái thực thi để kubelet có thể cập nhật trạng thái Pod.

Sơ đồ luồng tổng quát:

~~~mermaid
flowchart TD
    A["Sự kiện hoặc lịch kích hoạt"] --> B["Workflow orchestrator"]
    B --> C["Task: kiểm tra dữ liệu"]
    C -->|Đạt điều kiện| D["Task: biến đổi và tổng hợp"]
    D --> E["Task: nạp dữ liệu"]
    C -->|Không hợp lệ| F["Nhánh thông báo lỗi"]
    E --> G["Task: thông báo hoàn thành"]
    C -. "Tạo workload cho task" .-> H["Kubernetes API và control plane"]
    D -. "Tạo workload cho task" .-> H
    E -. "Tạo workload cho task" .-> H
    H --> I["Scheduler chọn node"]
    I --> J["Kubelet trên node"]
    J --> K["Container runtime qua CRI"]
    K --> L["Tiến trình trong container"]
    L -. "Trạng thái và kết quả" .-> B
~~~

Sơ đồ thể hiện hai luồng trách nhiệm song song. Workflow engine điều khiển quan hệ giữa các task. Kubernetes điều khiển nơi và cách workload được chạy. Runtime thực thi tiến trình container trên node đã được chọn.

### Khi có sự cố, lớp nào xử lý?

| Tình huống | Thành phần xử lý chính | Điều cần kiểm tra |
|---|---|---|
| Image không tải được trên node | Runtime và kubelet báo lỗi; cluster cung cấp trạng thái Pod | Tên image, tag/digest, quyền truy cập registry, DNS và kết nối mạng |
| Pod chưa được gán node | Scheduler và trạng thái cluster | CPU/memory request, node capacity, taints/tolerations, affinity và PVC |
| Tiến trình trong container thoát với mã lỗi | Ứng dụng, runtime và chính sách restart của workload | Log, exit code, cấu hình, secret, quyền và tài nguyên |
| Pod của ứng dụng bị mất | Controller của workload trong Kubernetes | Replica mong muốn, trạng thái node, readiness và event |
| Task nạp dữ liệu thất bại sau khi đã ghi một phần | Workflow engine cùng logic của task | Task có idempotent không, checkpoint, transaction và khả năng compensation |
| Bước gửi thông báo chạy trước bước nạp dữ liệu | Định nghĩa workflow | Quan hệ phụ thuộc, điều kiện thành công và nhánh thực thi |

Một container được khởi động lại không đồng nghĩa workflow task đã được retry đúng cách. Chính sách restart của Pod xử lý vòng đời tiến trình/container theo cấu hình workload; workflow engine xử lý trạng thái và chính sách thử lại của task. Nếu hai lớp cùng retry, cần thiết kế rõ để tránh tạo nhiều lần thực thi ngoài ý muốn.

## 7. Những nhầm lẫn thường gặp

**“Docker và Kubernetes là hai runtime cạnh tranh nhau.”** Docker Engine là nền tảng để xây dựng và chạy container; Kubernetes là nền tảng điều phối workload trên cluster. Kubernetes cần runtime trên từng node, nhưng runtime đó có thể là containerd hoặc CRI-O. Image được build bằng Docker vẫn có thể chạy trên runtime tương thích OCI.

**“Kubernetes scheduler quyết định thứ tự các bước nghiệp vụ.”** Scheduler chọn node phù hợp cho Pod đang chờ được lập lịch. Nó không hiểu rằng bước đối soát dữ liệu phải thành công trước khi bước thanh toán được chạy. Quan hệ nghiệp vụ đó thuộc workflow orchestration hoặc logic của ứng dụng.

**“CronJob tương đương một workflow engine.”** CronJob hữu ích khi cần tạo Job theo lịch. Nếu quy trình chỉ có một tác vụ độc lập, đây có thể là giải pháp đủ dùng. Khi cần DAG nhiều bước, nhánh điều kiện, trạng thái lần chạy, retry theo ngữ nghĩa nghiệp vụ hoặc compensation, cần cân nhắc workflow engine.

**“Pod chạy lại nghĩa là task đã được xử lý lại an toàn.”** Pod mới có thể chạy lại cùng chương trình, nhưng tác động mà lần chạy trước đã tạo ra vẫn có thể tồn tại. Task cần idempotency hoặc cơ chế đối soát để tránh ghi trùng và thực hiện side effect lặp.

**“Workflow engine có thể thay thế Kubernetes.”** Workflow engine có thể quyết định khi nào tạo task và theo dõi kết quả, nhưng nếu task được triển khai dưới dạng Pod thì vẫn cần Kubernetes hoặc một môi trường thực thi tương ứng để cấp tài nguyên và chạy workload.

## 8. Chọn lớp phù hợp với bài toán

- Chỉ cần tạo, chạy, dừng một container trên một máy: dùng container runtime hoặc nền tảng container cung cấp runtime.
- Cần triển khai dịch vụ trên nhiều node, giữ số replica, rollout phiên bản, service discovery, gắn storage và tự phục hồi: dùng container orchestration.
- Cần điều khiển chuỗi tác vụ có phụ thuộc, nhánh, lịch, retry, timeout, trạng thái và xử lý bù: dùng workflow orchestration.
- Cần cả pipeline tác vụ lẫn môi trường chạy phân tán: kết hợp workflow orchestration với Kubernetes; Kubernetes tiếp tục sử dụng runtime trên từng node.

Khi thiết kế, hãy xác định rõ nguồn sự thật cho từng loại trạng thái. Kubernetes lưu và đối soát trạng thái workload; workflow engine lưu trạng thái lần chạy và tiến độ task; runtime quản lý trạng thái thực thi container trên node. Việc phân định này giúp xác định nơi cần xem log, event và trạng thái khi có sự cố.

## 9. Tự kiểm tra

1. Một Pod đã được gán node nhưng container không khởi chạy vì image không tải được. Thành phần nào trực tiếp thực hiện thao tác tải và tạo container? Vì sao scheduler không giải quyết lỗi này?
2. Một Deployment yêu cầu bốn replica nhưng hiện chỉ có ba Pod phù hợp. Thành phần nào phát hiện chênh lệch và yêu cầu tạo Pod mới?
3. Một pipeline gồm bước kiểm tra, biến đổi và nạp dữ liệu. Bước nạp chỉ được chạy sau khi biến đổi thành công. Quan hệ phụ thuộc này nên được mô tả ở lớp nào?
4. Một task đã ghi dữ liệu nhưng workflow engine không nhận được phản hồi và quyết định retry. Vì sao task cần idempotency hoặc cơ chế đối soát?
5. Một CronJob chạy mỗi đêm chỉ thực hiện một lệnh dọn dẹp. Khi nào CronJob là đủ, và dấu hiệu nào cho thấy nên dùng workflow engine?

Nếu trả lời được các câu hỏi trên, người học đã phân biệt được ba phạm vi trách nhiệm: runtime thực thi container, container orchestration duy trì workload trên cluster và workflow orchestration quản lý tiến trình gồm nhiều task. Đây là nền tảng để tiếp tục tìm hiểu sâu hơn về desired state, scheduling, discovery, storage, rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố trong Kubernetes.
