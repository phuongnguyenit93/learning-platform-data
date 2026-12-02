# Giới hạn của StatefulSet đối với sao chép dữ liệu, đồng thuận và phục hồi ứng dụng

Bạn triển khai một cơ sở dữ liệu bằng StatefulSet với `replicas: 3`, thấy ba Pod đều `Running` và cả ba PersistentVolumeClaim (PVC) đều `Bound`. Có thể kết luận dữ liệu đã được sao chép ba bản, khi một node mất điện hệ thống sẽ tự bầu leader mới, và nếu xóa nhầm dữ liệu có thể khôi phục được không? **Không.**

**StatefulSet điều phối danh tính và vòng đời của các Pod có trạng thái; nó không tự trở thành giao thức replication, thuật toán đồng thuận hay hệ thống backup.** Ba replica Kubernetes có thể chỉ là **ba tiến trình độc lập với ba volume khác nhau**, không có bất kỳ byte dữ liệu nào được sao chép qua lại.

Bài học thuộc chương **StatefulSet** trong lộ trình vận hành Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu là xác định ranh giới giữa **trạng thái mong muốn của workload** mà Kubernetes đối chiếu liên tục và **tính đúng đắn của dữ liệu** mà ứng dụng, hệ thống lưu trữ và quy trình vận hành phải đảm bảo.

Sau bài này, bạn sẽ có thể:

- Nêu chính xác các bảo đảm và giới hạn của StatefulSet về **ordinal, DNS, PVC, thứ tự tạo/xóa và rollout**.
- Giải thích vì sao `replicas: 3` không có nghĩa ba bản sao dữ liệu hay ba thành viên đồng thuận khỏe mạnh.
- Phân biệt **replication, consistency, quorum, leader election, fencing, backup, restore và disaster recovery**.
- Phân tích rủi ro khi node mất liên lạc, Pod bị force-delete, volume không thể attach hoặc dữ liệu bị xóa.
- Thực hành chứng minh **các PVC riêng không tự đồng bộ nội dung** và quan sát persistence qua Pod thay thế.
- Thiết kế checklist nghiệm thu và phản ứng sự cố an toàn cho workload stateful.

## 1. StatefulSet thực sự quản lý những gì?

StatefulSet là Kubernetes workload controller cho những Pod cần **danh tính ổn định** giữa các lần tạo lại. Khác với Deployment thường tạo Pod tên ngẫu nhiên theo ReplicaSet, StatefulSet gán cho mỗi Pod một **ordinal** và tên dựa trên tên StatefulSet:

~~~text
StatefulSet: data-demo
replicas: 3

Pod                 Ordinal
data-demo-0          0
data-demo-1          1
data-demo-2          2
~~~

Khi `data-demo-1` bị xóa và controller có thể tạo lại Pod, Pod mới thường vẫn mang tên `data-demo-1` nhưng có **UID mới**, IP có thể mới và được lên lịch ở node khác nếu ràng buộc storage cho phép. Tên ổn định là công cụ để ứng dụng nhận diện **vai trò/thành viên**, không phải sự bảo đảm tiến trình cũ đã được dừng an toàn trong mọi tình huống lỗi mạng.

### 1.1. Các đặc tính được Kubernetes cung cấp

| Năng lực | StatefulSet hỗ trợ | Ranh giới bảo đảm |
| --- | --- | --- |
| Danh tính Pod | Tên có ordinal ổn định, ví dụ `data-demo-0` | Không bảo đảm Pod IP, UID hoặc node cố định |
| Tìm thành viên qua mạng | Có thể dùng headless Service và DNS theo tên Pod | DNS không tự khám phá leader hay kiểm tra dữ liệu đồng bộ |
| Bộ lưu trữ riêng từng replica | `volumeClaimTemplates` tạo PVC theo ordinal | PVC riêng **không phải** bản sao dữ liệu của nhau |
| Vòng đời replica | Controller khôi phục số Pod mong muốn khi có thể | Không hiểu trạng thái transaction hay replication lag |
| Thứ tự tạo/xóa | `OrderedReady` mặc định, có tùy chọn `Parallel` trong quản lý Pod | Thứ tự Pod không tương đương giao thức khởi tạo cluster dữ liệu |
| Cập nhật Pod template | `RollingUpdate` hoặc `OnDelete` và cơ chế partition phù hợp | Không tự làm schema migration, leader transfer hay rollback dữ liệu |
| Giữ định danh volume | PVC có tên và quan hệ nhất quán với ordinal | Dữ liệu còn hay mất còn phụ thuộc PVC/PV, storage driver và retention policy |

Trong điều kiện bình thường, controller cố duy trì một Pod tương ứng mỗi ordinal mong muốn. Nhưng khi một node mất liên lạc với control plane, **controller không thể tự chứng minh tiến trình trên node đó đã dừng**. Đây là điểm rất quan trọng khi đánh giá rủi ro chạy hai tiến trình cùng tưởng mình là leader.

### 1.2. Những điều StatefulSet không giải quyết

StatefulSet **không**:

1. Sao chép hoặc đồng bộ nội dung giữa các PVC.
2. Ghi transaction log, truyền WAL/binlog hay tái phát log trên follower.
3. Quyết định ai là leader dữ liệu, bỏ phiếu quorum hoặc quản lý membership đồng thuận.
4. Bảo đảm không có split-brain khi mạng phân vùng hoặc node mất kết nối.
5. Kiểm tra tính nhất quán giữa các replica, độ trễ replication hay khả năng đọc sau ghi.
6. Tự cung cấp backup, snapshot ứng dụng nhất quán, khôi phục theo thời điểm hoặc thử nghiệm restore.
7. Bảo đảm ứng dụng sống sót sau mất toàn bộ node/zone/storage backend.
8. Biết lúc nào dữ liệu của một Pod có thể bị xóa, tái khởi tạo hoặc promote thành primary.

Những khả năng này đến từ **phần mềm dữ liệu và kiến trúc ứng dụng**, hệ thống lưu trữ, operator có hiểu nghiệp vụ, automation và quy trình vận hành đã kiểm chứng.

## 2. Phân biệt Pod replica và bản sao dữ liệu

Hai chữ “replica” dễ gây hiểu lầm:

- **Replica của StatefulSet:** một Pod instance được controller quản lý để đạt số lượng mong muốn.
- **Replica dữ liệu:** một bản sao logic/physical của dữ liệu, được tạo và cập nhật bằng một **cơ chế replication cụ thể**.

~~~mermaid
flowchart TB
    SS["StatefulSet replicas=3"] --> P0["Pod data-demo-0"]
    SS --> P1["Pod data-demo-1"]
    SS --> P2["Pod data-demo-2"]
    P0 --> V0["PVC data-data-demo-0"]
    P1 --> V1["PVC data-data-demo-1"]
    P2 --> V2["PVC data-data-demo-2"]
    V0 -. "Không có sao chép mặc định" .-> V1
    V1 -. "Không có sao chép mặc định" .-> V2
~~~

Nếu ứng dụng ghi `record-A` vào `/data` của Pod `data-demo-0`, Kubernetes chỉ đảm bảo thao tác ghi đi tới **volume mà Pod đó mount** nếu filesystem và storage đang hoạt động. Nó không chủ động gửi `record-A` sang volume của Pod `data-demo-1` hay `data-demo-2`.

### 2.1. Hai sơ đồ trông giống nhau nhưng ý nghĩa khác nhau

**Mô hình A — Ba Pod độc lập:**

~~~text
App Pod-0  → PVC-0: [A, B]
App Pod-1  → PVC-1: [C]
App Pod-2  → PVC-2: []

Không có replication protocol.
Mỗi Pod có dữ liệu riêng.
~~~

**Mô hình B — Ứng dụng tự thực hiện replication:**

~~~text
Client write
    |
    v
Leader Pod-0 → log/stream replication → Follower Pod-1
       \                            → Follower Pod-2
        \→ ghi dữ liệu cục bộ vào PVC-0

Mỗi follower ghi bản sao nhận được vào PVC riêng.
Quy tắc xác nhận write phụ thuộc giao thức ứng dụng.
~~~

StatefulSet có thể cung cấp danh tính và volume cho **cả hai mô hình**, nhưng **chỉ mô hình B có replication**, nhờ phần mềm ứng dụng. Kể cả trong mô hình B, việc ba PVC khác nhau nằm trên cùng một storage backend hoặc cùng zone vẫn có thể tạo **điểm lỗi chung**.

### 2.2. Replication đồng bộ và bất đồng bộ

| Kiểu | Cách xác nhận ghi thường gặp | Rủi ro hoặc đánh đổi |
| --- | --- | --- |
| Bất đồng bộ (asynchronous) | Primary có thể xác nhận trước khi follower nhận/ghi bền vững | Nếu primary mất trước khi dữ liệu đến follower, các write đã xác nhận có thể mất |
| Đồng bộ (synchronous) | Xác nhận có thể chờ một số bản sao/điều kiện commit theo giao thức | Tăng latency; có thể giảm availability khi quorum/replica đích không đáp ứng |
| Bán đồng bộ hoặc policy tùy hệ thống | Chờ một mức xác nhận trung gian | Cần đọc chính xác semantics của hệ thống, không suy đoán từ tên gọi |

Không có một chế độ replication tốt nhất cho mọi ứng dụng. Ví dụ, số dư ngân hàng và cache có thể yêu cầu mức nhất quán khác nhau. StatefulSet không áp đặt lựa chọn này và **không có tham số YAML chung** giúp biến các PVC thành dữ liệu replicated chính xác.

## 3. Danh tính ổn định, headless Service và discovery không phải là đồng thuận

Để các Pod tìm được nhau, StatefulSet thường được kết hợp với một **headless Service**, có `clusterIP: None` và selector khớp nhãn Pod. DNS tên riêng của Pod có thể ở dạng:

~~~text
data-demo-0.data-demo-headless.stateful-lab.svc.cluster.local
data-demo-1.data-demo-headless.stateful-lab.svc.cluster.local
data-demo-2.data-demo-headless.stateful-lab.svc.cluster.local
~~~

Trong đó `cluster.local` là domain phổ biến, **không bắt buộc**; cluster có thể dùng domain DNS khác. DNS và EndpointSlice còn phụ thuộc readiness và các tùy chọn publish địa chỉ Pod chưa ready.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: data-demo-headless
spec:
  clusterIP: None
  selector:
    app: data-demo
  ports:
    - name: app
      port: 8080
      targetPort: 8080
~~~

Headless Service hỗ trợ tìm địa chỉ Pod theo danh tính. Nó **không**:

- Tự mở cổng 8080 trong container nếu ứng dụng không có tiến trình nghe.
- Tự chọn leader/primary.
- Xác minh follower đã nhận đủ WAL/log để được promote.
- Tự chứng thực peer hoặc mã hóa dữ liệu trao đổi.
- Tự xử lý phân vùng mạng hay thay thế quorum.

**Địa chỉ ổn định không đồng nghĩa vai trò ổn định.** Trong nhiều hệ thống, leader có thể chuyển từ ordinal 0 sang ordinal 2. Ứng dụng cần cơ chế discovery vai trò riêng (qua giao thức cluster, operator hoặc endpoint được quản lý) và client phải kết nối đúng endpoint theo ngữ nghĩa đọc/ghi.

### 3.1. Readiness cho stateful workload phải nói đúng sự thật

Một container chạy và nghe cổng TCP chưa chắc đã sẵn sàng phục vụ:

- Follower đang restore snapshot và bắt kịp log có thể chưa được phép nhận đọc.
- Node mới khởi tạo chưa có dữ liệu nhất quán, dù tiến trình đã `Running`.
- Primary mất quorum có thể cần từ chối write, dù TCP vẫn mở.

Readiness probe phải phản ánh **khả năng phục vụ của replica theo vai trò**, không chỉ kiểm tra `pgrep` hoặc cổng TCP. Liveness probe nên phát hiện tình huống cần restart, **không nên giết container chỉ vì cluster tạm mất quorum hoặc backend đang recovery**.

Lưu ý một số hệ thống cần discovery thành viên **trước khi tất cả Pod Ready** để bootstrap; tùy thiết kế có thể cần `publishNotReadyAddresses: true` trên headless Service. Tùy chọn này giúp publish endpoint chưa Ready cho discovery, **không làm dữ liệu hoặc ứng dụng tự trở nên an toàn**. Client phục vụ nghiệp vụ phải vẫn kiểm tra health và vai trò thích hợp.

## 4. PVC riêng giúp giữ dữ liệu qua vòng đời Pod, không phải backup

Với `volumeClaimTemplates`, Kubernetes tạo một PVC cho mỗi ordinal, thường có tên:

~~~text
volumeClaimTemplates.metadata.name: data
StatefulSet.metadata.name: data-demo

data-data-demo-0
data-data-demo-1
data-data-demo-2
~~~

Khi Pod `data-demo-1` được tạo lại, nó có thể mount lại PVC `data-data-demo-1` và đọc dữ liệu đã ghi nếu volume còn tồn tại và storage backend có thể gắn/mount phù hợp.

**Đây là persistence của từng thành viên, không phải replication giữa các thành viên.** StatefulSet cũng không tự snapshot định kỳ, kiểm tra checksum, lưu bản sao ngoài failure domain hoặc chứng minh dữ liệu có thể restore khi volume bị xóa/hỏng.

### 4.1. Điều gì xảy ra khi xóa Pod, scale down hoặc xóa StatefulSet?

| Tác vụ | Hành vi thường gặp | Điều phải kiểm tra |
| --- | --- | --- |
| Xóa một Pod do StatefulSet quản lý | Controller tạo Pod thay thế cùng tên ordinal khi đủ điều kiện | PVC cũ còn và mount được, tiến trình cũ đã dừng an toàn |
| Scale down từ 3 xuống 2 | Pod ordinal cao, như `data-demo-2`, bị xóa theo chính sách quản lý Pod | **Mặc định PVC thường được giữ**, không tự dọn dữ liệu |
| Scale up từ 2 lên 3 | Pod `data-demo-2` được tạo lại | Có thể dùng lại PVC cũ, tức dữ liệu cũ cũng quay lại |
| Xóa StatefulSet | Controller ngừng quản lý Pod; các Pod thuộc nó bị xóa theo propagation policy áp dụng | PVC thường được giữ theo mặc định; không suy đoán từ việc thấy Pod biến mất |
| Xóa PVC | Có thể làm PV/backend volume bị xóa tùy reclaim policy và driver | Cần bảo vệ dữ liệu, xác nhận `Delete`/`Retain` và backup trước |

Một số phiên bản Kubernetes hỗ trợ `persistentVolumeClaimRetentionPolicy` với lựa chọn `whenDeleted` và `whenScaled`; chính sách có thể đặt `Retain` hoặc `Delete`. **Không được mặc định tất cả cluster đều giữ PVC trong mọi cấu hình.** Hãy đọc chính sách thực tế của StatefulSet và trạng thái PVC/PV trước khi scale hoặc delete.

Để quan sát:

~~~bash
kubectl -n TEN_NAMESPACE get statefulset TEN_STS -o yaml
kubectl -n TEN_NAMESPACE get pvc
kubectl get pv
kubectl get storageclass
~~~

Trong lệnh trên, `TEN_STS` là placeholder cho tên StatefulSet của bạn. Trường liên quan là `spec.persistentVolumeClaimRetentionPolicy` nếu xuất hiện; không có trường này thì kiểm tra hành vi mặc định và phiên bản cluster đang vận hành.

### 4.2. Access mode và khả năng di chuyển Pod

- `ReadWriteOnce` (RWO) thường biểu thị volume được gắn read-write bởi **một node tại một thời điểm**, không tự đảm bảo “chỉ một tiến trình ứng dụng”.
- `ReadWriteOncePod` (RWOP) có thể giới hạn mount read-write ở **một Pod** khi CSI và phiên bản hỗ trợ, nhưng không thay thế fencing hoặc bầu leader ở cấp ứng dụng.
- `ReadWriteMany` (RWX) cho phép mount read-write từ nhiều node khi storage hỗ trợ, **không tự giải quyết tranh chấp ghi hoặc transaction consistency**.
- Local PV có `nodeAffinity` có thể buộc Pod dùng volume chạy trên một node nhất định. Nếu node đó chết, không thể mặc định scheduler chuyển được dữ liệu sang node khác.
- StorageClass có vùng/zones hoặc topology constraints; Pod mới có thể `Pending` hoặc `ContainerCreating` do `FailedAttachVolume`/`FailedMount` dù StatefulSet vẫn đang cố khôi phục replica.

**PV có khả năng sống lâu hơn Pod không có nghĩa PV chống hỏng ổ đĩa, chống xóa nhầm hoặc chống lỗi toàn zone.** Mức độ bền phụ thuộc backend, snapshot/replication của storage, chính sách dữ liệu và khả năng phục hồi đã thử nghiệm.

## 5. Đồng thuận, quorum và leader election nằm ở lớp nào?

**Consensus (đồng thuận)** là cách các thành viên thống nhất một chuỗi trạng thái/quyết định dù có lỗi hoặc gián đoạn liên lạc trong phạm vi giả định của giao thức. Các giao thức như Raft có khái niệm leader, term, log, majority quorum và quy trình bầu chọn. Kubernetes StatefulSet **không triển khai Raft thay ứng dụng**.

Đối với một hệ thống dùng đa số `majority` của `N` **thành viên bỏ phiếu**, ngưỡng quorum thường là:

\[
Q = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Thành viên bỏ phiếu N | Quorum Q | Số lỗi thành viên có thể chịu trong mô hình majority đơn giản |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Ví dụ, hệ thống ba thành viên cần **hai phiếu** để commit/bầu leader trong mô hình majority thông thường. Nếu một node bị mất, hai thành viên còn lại **có thể** tiếp tục hoạt động khi còn kết nối được với nhau và có dữ liệu hợp lệ theo protocol.

Tuy nhiên, bảng này chỉ có ý nghĩa khi:

1. Phần mềm thực sự có **ba voting member** và membership được cấu hình đúng.
2. Các thành viên chạy **giao thức đồng thuận phù hợp**.
3. Mỗi thành viên có dữ liệu, lịch sử log và khóa định danh hợp lệ.
4. Network, storage và failure domain đáp ứng giả định của hệ thống.

`replicas: 3` của StatefulSet **không có nghĩa N=3 voting member**. Một hệ thống PostgreSQL primary–standby có thể dùng streaming replication mà **không** tự trở thành cụm Raft ba phiếu; một cụm database khác có thể có voting/non-voting members hoặc witness riêng. Hãy đọc tài liệu của engine và operator cụ thể.

### 5.1. Bầu leader không chỉ là chọn Pod ordinal nhỏ nhất

Không nên hardcode “Pod-0 luôn là primary”, vì:

- Primary có thể thất bại hoặc mất quorum.
- Quá trình failover có thể promote follower khác.
- Một follower cần catch-up/replay log trước khi đủ điều kiện làm leader.
- Vai trò hiện hành phải được công bố theo một **nguồn thông tin đáng tin**, không chỉ dựa trên tên Pod.

Nếu client ghi vào ordinal 0 vì nghĩ đó là leader nhưng cluster đã promote ordinal 2, dữ liệu có thể bị từ chối, sai định tuyến hoặc gây nguy cơ ghi trên node không còn quyền lãnh đạo. Kubernetes cung cấp DNS địa chỉ của Pod, **không bảo đảm vai trò logic của Pod đó**.

### 5.2. Quy tắc quorum không phải đảm bảo dữ liệu không bao giờ mất

Quorum giúp đạt các mục tiêu nhất quán trong phạm vi một giao thức chính xác, nhưng hệ thống còn đối mặt với:

- Dữ liệu đã phản hồi thành công trước khi được flush bền vững hay chưa?
- Sự cố tương quan: ba PVC cùng backend, ba Pod cùng node/zone.
- Lỗi vận hành: operator xóa sai PVC hoặc đồng loạt sửa credential.
- Lỗi ứng dụng, schema migration hoặc dữ liệu bị ghi sai và **được replicate đúng cách** sang mọi bản sao.
- Bản sao log/metadata bị hỏng hoặc snapshot không thể restore.

Vì vậy **replication và consensus không thay thế backup**, và backup cũng không thay thế cấu hình high availability.

## 6. Split-brain, fencing và giới hạn khi node mất liên lạc

**Split-brain** là tình huống hai phía đều tin mình có quyền thực hiện vai trò độc quyền (ví dụ hai primary cùng cho phép ghi), khiến dữ liệu phân kỳ hoặc gây hỏng tính nhất quán.

### 6.1. Kịch bản mất kết nối với API server

~~~mermaid
flowchart LR
    CP["Kubernetes control plane"] -. "Mất kết nối" .- OLD["Node A: tiến trình primary cũ"]
    CP --> NEW["Node B: Pod mới cùng ordinal<br/>nếu được tạo"]
    OLD --> S1["Backend/storage có thể vẫn truy cập"]
    NEW --> S2["Ứng dụng có thể cố nhận vai trò primary"]
    S1 -. "Nguy cơ hai writer" .- S2
~~~

Một node có thể không còn giao tiếp với API server nhưng tiến trình database trên node đó **vẫn đang chạy**, hoặc vẫn có đường mạng tới một số client/backend. Trên control plane, đối tượng Pod có thể được đánh dấu mất kết nối, bị xóa hoặc một đối tượng thay thế có thể được tạo sau những quyết định vận hành/khôi phục.

**Không được đồng nhất “đối tượng Pod đã biến mất khỏi API” với “tiến trình cũ chắc chắn đã tắt”.** Đây là lý do force-delete Pod stateful trên node không liên lạc được đặc biệt nguy hiểm.

### 6.2. Fencing là gì?

**Fencing** là cơ chế ngăn một thành viên cũ tiếp tục thực hiện hành động có thể làm hỏng dữ liệu sau khi đã mất vai trò/lease. Tùy hệ thống, fencing có thể dựa trên:

- **Quorum/term/epoch** trong giao thức, buộc writer với term cũ bị từ chối.
- **Lease có kiểm soát** và kiểm tra tính hợp lệ tại điểm ghi.
- **Storage fencing** hoặc cơ chế thu hồi quyền truy cập volume.
- **STONITH/power fencing** hoặc biện pháp cô lập node được kiểm chứng trong hạ tầng.
- Cơ chế operator/cluster manager được thiết kế riêng cho sản phẩm dữ liệu.

Fencing phải được thực hiện tại lớp có quyền chặn **ghi sai**, không chỉ thay nhãn Pod hay thay DNS. Việc đổi Service selector hoặc xóa endpoint có thể ngừng gửi lưu lượng mới qua Service nhưng **không chắc chắn ngăn tiến trình cũ đang có kết nối trực tiếp hoặc quyền truy cập storage**.

### 6.3. Khi nào cần dừng tự động hóa?

Nếu xuất hiện một trong các dấu hiệu:

- Hai Pod/tiến trình nghi đều là primary.
- Node cũ chưa được xác nhận đã dừng mà cluster sắp promote primary mới.
- PVC bị multi-attach hoặc đang gắn trên node không liên lạc.
- Không rõ bản nào có transaction mới nhất.
- Phần mềm đồng thuận báo mất quorum hoặc membership phân kỳ.

Hãy **dừng các thao tác force-delete, scale/rollout hoặc promote tùy tiện**, thu thập log/quorum/term/storage evidence và thực hiện quy trình ứng cứu của phần mềm dữ liệu. Giữ nguyên bằng chứng và bản dữ liệu có khả năng khôi phục trước khi ghi đè.

## 7. Thứ tự Pod và RollingUpdate không phải thứ tự dữ liệu

StatefulSet mặc định sử dụng `podManagementPolicy: OrderedReady`. Với cấu hình thông thường, khi tạo mới từ `0` đến `N-1`, controller đợi Pod trước ở trạng thái phù hợp trước khi tiếp tục; khi giảm replica, thường loại ordinal cao trước. Đây là quy tắc **quản lý Pod**.

~~~text
Tạo mới (OrderedReady):
data-demo-0 → chờ Ready → data-demo-1 → chờ Ready → data-demo-2

Scale down từ 3 xuống 1:
data-demo-2 → data-demo-1
~~~

Điều đó không bảo đảm:

- Pod-0 đã sẵn sàng làm primary dữ liệu.
- Pod-1 đã replay hết transaction của Pod-0.
- Việc xóa Pod-2 không làm mất quorum.
- Schema phiên bản mới tương thích với bản cũ.

### 7.1. OrderedReady và Parallel

| Chính sách | Điều phối Pod | Điều không thay đổi |
| --- | --- | --- |
| `OrderedReady` (thường mặc định) | Tạo/xóa Pod theo thứ tự ordinal và chờ điều kiện tương ứng | Không kiểm tra replication log/quorum; có thể làm bootstrap bị kẹt nếu readiness phụ thuộc đủ peer |
| `Parallel` | Cho phép quản lý tạo/xóa Pod song song hơn trong các thao tác scale | Không tự bầu leader, không làm ứng dụng an toàn với khởi tạo đồng thời |

`Parallel` chủ yếu tác động việc **tạo/xóa Pod trong quản lý replica**, không biến chính sách RollingUpdate thành đồng bộ dữ liệu tự động. Cần thử nghiệm cách ứng dụng bootstrap: một số quorum cluster cần các peer được tạo gần đồng thời; một số hệ thống lại cần bootstrap ban đầu có kiểm soát.

### 7.2. RollingUpdate, partition và vai trò primary

StatefulSet có chiến lược `RollingUpdate` và `OnDelete`. Với `RollingUpdate` thông thường, controller cập nhật Pod theo thứ tự ordinal từ cao xuống thấp; có thể dùng `rollingUpdate.partition` để cập nhật một tập ordinal theo kế hoạch.

Ví dụ đoạn cấu hình:

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
~~~

Trong StatefulSet ba Pod ordinal 0, 1, 2, việc đặt `partition: 2` thường chỉ định những Pod với ordinal **từ 2 trở lên** nhận Pod template mới, còn ordinal nhỏ hơn giữ phiên bản trước. Đây là công cụ **canary/rolling update có kiểm soát**, không phải cơ chế bảo đảm migration dữ liệu hay giữ quorum.

Nếu phiên bản mới tạo Pod không Ready, cập nhật StatefulSet có thể kẹt. Với một số tình huống lịch sử của controller, sửa lại template về phiên bản hoạt động vẫn có thể cần xóa Pod lỗi theo quy trình để controller phục hồi; không force-delete hoặc xóa PVC nếu chưa hiểu chính xác phiên bản/controller và trạng thái dữ liệu.

Trước khi rollout database, phải xác định:

1. Cluster manager có hỗ trợ rolling restart/upgrade không?
2. Có cần **leader transfer** hoặc drain connection trước khi kết thúc primary không?
3. Có bảo đảm quorum còn đủ trong suốt quá trình update không?
4. Phiên bản cũ/mới có tương thích protocol và schema/format dữ liệu không?
5. Có backup/restoration point và kế hoạch rollback **ứng dụng lẫn dữ liệu** không?

**`kubectl rollout status statefulset/...` thành công chỉ phản ánh trạng thái rollout mà controller theo dõi, không thay thế kiểm tra consistency/lag của engine.**

## 8. Thực hành: chứng minh PVC riêng không tự sao chép dữ liệu

Lab này chạy ba container BusyBox đơn giản, **không chạy database thật**. Mỗi Pod có `/data` đến từ PVC riêng. Ta ghi một file vào Pod-0, đọc ở Pod-1 và thấy file **không tự xuất hiện**. Sau đó xóa Pod-0 để quan sát dữ liệu vẫn ở PVC của ordinal 0.

### 8.1. Yêu cầu và an toàn

Chỉ thực hiện trong cluster thử nghiệm được phép, có:

- `kubectl` và quyền tạo namespace, StatefulSet, Service, PVC, Pod.
- Khả năng kéo `busybox:1.36` hoặc image mirror được cho phép.
- **StorageClass mặc định** có provisioner hoạt động, hoặc một StorageClass phù hợp được cấu hình rõ. Ví dụ yêu cầu **ba PVC mỗi cái 1Gi**; hãy xem quota/cost trước.
- Node đủ tài nguyên và khả năng mount volume theo access mode/topology.

Không có StorageClass/PV phù hợp thì ghi `BLOCKED: persistent storage`, **không tự cài driver hay sửa storage production** chỉ để chạy bài. Nếu chỉ muốn quan sát ordinal mà không cần persistence, xem phần thay thế `emptyDir` ở dưới.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
kubectl get namespace stateful-lab
~~~

Lệnh cuối có thể trả `NotFound` nếu namespace chưa tồn tại. Khi chắc chắn tên `stateful-lab` chưa được người khác sử dụng:

~~~bash
kubectl create namespace stateful-lab
kubectl auth can-i create statefulsets -n stateful-lab
kubectl auth can-i create persistentvolumeclaims -n stateful-lab
kubectl auth can-i create pods/exec -n stateful-lab
~~~

Thiếu quyền thì dùng namespace được cấp riêng hoặc dừng ở phần đọc cấu hình; không tự nâng RBAC.

### 8.2. Manifest headless Service và StatefulSet

Tạo file `stateful-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: data-demo-headless
spec:
  clusterIP: None
  selector:
    app: data-demo
  ports:
    - name: peer
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: data-demo
spec:
  serviceName: data-demo-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: data-demo
  template:
    metadata:
      labels:
        app: data-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: tools
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 360000"]
          volumeMounts:
            - name: data
              mountPath: /data
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -d /data"]
            periodSeconds: 5
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 64Mi
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
~~~

**Giải thích:**

- `serviceName` liên kết StatefulSet với headless Service phục vụ discovery tên Pod.
- `replicas: 3` yêu cầu ba Pod có ordinal 0, 1, 2.
- `volumeClaimTemplates.metadata.name: data` tạo PVC có tên `data-data-demo-0`, `data-data-demo-1` và `data-data-demo-2`.
- Mỗi container gắn PVC **của chính ordinal đó** vào `/data`.
- Readiness `test -d /data` chỉ xác nhận **thư mục đã mount có thể nhìn thấy**, **không** đánh giá bất kỳ tình trạng database, data consistency hoặc khả năng replication nào.
- Cổng 8080 trong headless Service chỉ dùng làm ví dụ khai báo port; **BusyBox không chạy server lắng nghe cổng này**. Lab chỉ kiểm chứng danh tính, PVC và DNS, không phải truy cập một API trên port 8080.
- Nếu không có StorageClass mặc định nhưng có một lớp storage phù hợp, thêm `storageClassName: TEN_STORAGE_CLASS` dưới `spec` của `volumeClaimTemplates` trước khi apply, với giá trị thực tế từ `kubectl get storageclass`.

### 8.3. Khởi tạo và quan sát

~~~bash
kubectl -n stateful-lab apply -f stateful-demo.yaml
kubectl -n stateful-lab get statefulset,pods,pvc -o wide
kubectl -n stateful-lab rollout status statefulset/data-demo --timeout=300s
kubectl -n stateful-lab get pods -o wide
kubectl -n stateful-lab get pvc
~~~

**PASS khởi tạo lab:** có ba Pod tên `data-demo-0`, `data-demo-1`, `data-demo-2` đạt Ready, ba PVC khác nhau ở trạng thái `Bound`. Nếu PVC `Pending` do `WaitForFirstConsumer`, chờ scheduler/provisioner xử lý khi có Pod; nếu kéo dài, xem Events, StorageClass, node topology và CSI driver.

~~~bash
kubectl -n stateful-lab describe statefulset data-demo
kubectl -n stateful-lab describe pod data-demo-0
kubectl -n stateful-lab describe pvc data-data-demo-0
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
~~~

Nếu Pod không Ready do quota, image pull, CNI hoặc PVC, chưa thể kết luận về dữ liệu; phải giải quyết lỗi hạ tầng của lab trước.

### 8.4. Đọc hostname và DNS theo ordinal

~~~bash
kubectl -n stateful-lab exec data-demo-0 -- hostname
kubectl -n stateful-lab exec data-demo-1 -- hostname
kubectl -n stateful-lab exec data-demo-2 -- hostname
kubectl -n stateful-lab exec data-demo-1 -- nslookup data-demo-0.data-demo-headless.stateful-lab.svc
~~~

Kết quả `hostname` thường phản ánh tên Pod theo ordinal. Với DNS cluster hoạt động và endpoint được publish, tên Pod sẽ phân giải. **Phân giải tên không chứng minh ứng dụng trên Pod đã biết vai trò leader/follower**, và IP có thể đổi sau khi Pod được tái tạo. Trong cluster dùng domain tùy chỉnh, dùng hậu tố tìm kiếm DNS thực tế từ `/etc/resolv.conf` khi cần.

### 8.5. Chứng minh không có sao chép dữ liệu mặc định

Ghi marker vào PVC của Pod-0:

~~~bash
kubectl -n stateful-lab exec data-demo-0 -- sh -c 'printf "only-on-ordinal-zero\n" > /data/marker.txt; sync; cat /data/marker.txt'
~~~

Sau đó kiểm tra Pod-1 và Pod-2:

~~~bash
kubectl -n stateful-lab exec data-demo-1 -- sh -c 'test ! -e /data/marker.txt && echo "marker absent on pod-1"'
kubectl -n stateful-lab exec data-demo-2 -- sh -c 'test ! -e /data/marker.txt && echo "marker absent on pod-2"'
~~~

**PASS chứng minh giới hạn:** Pod-1 và Pod-2 không có marker của Pod-0. Ba PVC khác nhau **không tự đồng bộ file**. Nếu một file cùng tên đã được tạo bởi ai đó trong PVC cũ, kết quả có thể không như dự kiến; do đó chỉ chạy lab với PVC mới và namespace thuộc quyền kiểm soát của bạn.

### 8.6. Xóa Pod nhưng giữ PVC của ordinal

Trước tiên ghi lại UID:

~~~bash
kubectl -n stateful-lab get pod data-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n stateful-lab get pvc data-data-demo-0
~~~

Trong namespace lab, xóa **chỉ Pod-0**, không xóa PVC:

~~~bash
kubectl -n stateful-lab delete pod data-demo-0 --wait=true
kubectl -n stateful-lab rollout status statefulset/data-demo --timeout=300s
kubectl -n stateful-lab wait --for=condition=Ready pod/data-demo-0 --timeout=180s
kubectl -n stateful-lab get pod data-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n stateful-lab exec data-demo-0 -- cat /data/marker.txt
~~~

StatefulSet sẽ cố tạo lại Pod cùng ordinal 0. Lệnh `rollout status` giúp chờ controller khôi phục trạng thái mong muốn trước khi gọi `wait` lên Pod mới; nếu vừa xóa xong nhưng controller chưa kịp tạo Pod và `wait` gặp `NotFound`, hãy kiểm tra `get pods -w` rồi chạy lại khi Pod mới xuất hiện. Khi Pod mới mount lại PVC cũ thành công, marker còn đó, mặc dù **Pod UID thay đổi**. Nếu thao tác mount mất lâu, cần kiểm tra Pod/PVC/Events, không force-delete để đẩy nhanh attach.

**Kết luận đúng:** cùng PVC có thể giữ dữ liệu qua Pod thay thế trong tình huống này. **Kết luận sai:** vì marker còn nên đã có backup hoặc dữ liệu chịu được mất node/zone.

### 8.7. Scale down rồi scale up: cẩn thận PVC retention

Chỉ khi đã kiểm tra chính sách PVC retention, có thể thử:

~~~bash
kubectl -n stateful-lab get statefulset data-demo -o yaml
kubectl -n stateful-lab scale statefulset/data-demo --replicas=2
kubectl -n stateful-lab get pods,pvc
~~~

Với chính sách **Retain mặc định**, Pod ordinal 2 bị xóa nhưng PVC `data-data-demo-2` thường **vẫn còn**. Nếu cluster/StatefulSet đã cấu hình `whenScaled: Delete`, PVC có thể được tự động dọn theo thiết lập — **không thực hiện phép thử scale trên dữ liệu cần giữ**.

Nếu PVC vẫn còn và không có thao tác xóa:

~~~bash
kubectl -n stateful-lab scale statefulset/data-demo --replicas=3
kubectl -n stateful-lab rollout status statefulset/data-demo --timeout=300s
kubectl -n stateful-lab get pods,pvc
~~~

Pod ordinal 2 có thể dùng lại PVC cũ. Nếu người vận hành tưởng scale down luôn xóa dữ liệu, họ có thể vô tình khởi động ứng dụng với dữ liệu thành viên cũ. Trong hệ thống consensus/replication, tái sử dụng dữ liệu cũ phải tuân theo **quy trình membership/rejoin của phần mềm**, không chỉ tăng `replicas`.

### 8.8. Nếu cluster không có storage phù hợp

Có thể thay `volumeClaimTemplates` bằng một `emptyDir` trong `spec.template.spec.volumes` để chỉ học **Pod identity**:

~~~yaml
# Ví dụ vị trí thay thế trong spec.template.spec:
volumes:
  - name: data
    emptyDir: {}
~~~

Giữ `volumeMounts[].name: data`, nhưng **bỏ hoàn toàn `volumeClaimTemplates`**. Khi đó mỗi Pod có vùng dữ liệu tạm riêng, việc ghi file chỉ kiểm chứng không có replication; khi xóa Pod, dữ liệu trên `emptyDir` sẽ **mất**, nên không thể dùng biến thể này để chứng minh persistence qua Pod thay thế. Đây là **đoạn cấu hình hướng dẫn sửa manifest**, không phải YAML StatefulSet hoàn chỉnh độc lập.

## 9. Backup, restore và disaster recovery: ba bài toán khác với HA

Một StatefulSet có Pod và PVC khỏe không thể trả lời các câu hỏi:

- Nếu người dùng **xóa nhầm bảng** và thao tác xóa được replicate khắp cluster thì lấy dữ liệu cũ ở đâu?
- Nếu tất cả node/PV cùng nằm trong một zone bị lỗi, replica được chạy ở nơi nào?
- Nếu version mới thực hiện **schema migration không tương thích**, rollback image có sử dụng được dữ liệu hiện tại không?
- Nếu PVC bị xóa hoặc backend bị hỏng, có bản backup độc lập, được mã hóa và restore được không?
- Khi phục hồi hệ thống, client sẽ thấy **mất tối đa bao nhiêu dữ liệu** và phải chờ bao lâu?

Để trả lời, cần phân biệt:

| Khái niệm | Mục tiêu | Ví dụ | Không thay thế được |
| --- | --- | --- | --- |
| **High availability (HA)** | Duy trì dịch vụ khi một số thành phần lỗi | Replica, failover và quorum ở cấp ứng dụng | Backup khi dữ liệu bị xóa/hỏng logic |
| **Replication** | Duy trì nhiều bản sao trạng thái/dữ liệu | WAL streaming, log replication | Backup độc lập, restore theo thời điểm |
| **Backup** | Lưu bản sao có khả năng phục hồi tại một thời điểm/chuỗi thời điểm | Full backup + incremental/WAL archive | Failover tức thời; không tự có replica online |
| **Restore** | Khôi phục dữ liệu từ backup/snapshot theo quy trình | Restore vào môi trường sạch rồi replay log | Không tự đảm bảo ứng dụng cấu hình đúng sau restore |
| **Disaster recovery (DR)** | Khôi phục dịch vụ sau sự cố phạm vi lớn | Runbook phục hồi cluster, storage, DNS, secrets | Không thể xác nhận chỉ từ `kubectl get pods` |

### 9.1. RPO và RTO

- **RPO (Recovery Point Objective):** mức mất dữ liệu có thể chấp nhận, tính theo mốc thời gian trạng thái có thể khôi phục. Ví dụ RPO 5 phút nghĩa là phải thiết kế để có thể chấp nhận mất tối đa khoảng 5 phút dữ liệu theo mục tiêu, không phải cam kết tự có.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau sự cố.

Một hệ thống ba replica có thể có RPO tốt cho lỗi một node nhưng vẫn có **RPO rất tệ cho thao tác xóa nhầm dữ liệu được sao chép ngay** nếu không có backup point-in-time. Ngược lại, có backup hằng ngày nhưng không có HA có thể phải mất nhiều thời gian mới khôi phục được dịch vụ.

### 9.2. VolumeSnapshot là một thành phần, không phải chiến lược backup hoàn chỉnh

Kubernetes có API `VolumeSnapshot` khi cluster cài đặt các CRD/controller/CSI phù hợp, nhưng:

- Không phải StorageClass/CSI driver nào cũng hỗ trợ snapshot.
- Snapshot có thể chỉ bảo đảm **crash consistency** theo cơ chế lưu trữ; ứng dụng có nhiều volume hoặc transaction đang chạy có thể cần quiesce/flush, checkpoint và phối hợp riêng để có **application-consistent backup**.
- Snapshot nằm cùng backend/failure domain có thể mất cùng backend.
- Khôi phục từ snapshot có thể cần tạo PVC mới, quyền/secret và quy trình riêng.
- Snapshot không tự chứng minh restore thành công nếu chưa thực sự **thử restore** và kiểm tra tính nhất quán.

Vì vậy một chiến lược backup trưởng thành cần lịch sử backup, retention/immutability, lưu ngoài failure domain, kiểm soát khóa mã hóa, theo dõi lỗi và **diễn tập khôi phục định kỳ**.

### 9.3. Phục hồi phải hiểu cả identity lẫn dữ liệu

Giả sử PVC `data-data-demo-1` được restore từ thời điểm khác với PVC `data-data-demo-0`. StatefulSet vẫn có thể tạo ra ba Pod tên đúng ordinal, nhưng bộ dữ liệu có thể **không cùng snapshot logic**. Khởi động cả ba như một quorum cluster mà không theo quy trình recovery của engine có thể tạo inconsistency hoặc bị từ chối kết nạp.

Phục hồi stateful workload thường cần quyết định:

1. Thành viên/bản backup nào là **nguồn dữ liệu chuẩn**?
2. Có cần dừng toàn cluster, tạm khóa writer hay ngăn automation reconcile trước khi restore không?
3. Có khôi phục metadata thành viên, khóa định danh cluster, transaction log và term/epoch đúng không?
4. PVC cũ có nên giữ lại làm bằng chứng thay vì ghi đè không?
5. Có kiểm tra integrity, replication lag, leader election và read/write correctness sau khôi phục không?

Đây là quy trình của **engine/operator cụ thể**, không có một lệnh `kubectl rollout undo` chung cho mọi cơ sở dữ liệu.

## 10. Thiết kế HA/DR cho StatefulSet: những lớp cần ghép

~~~mermaid
flowchart TD
    K["Kubernetes StatefulSet<br/>identity, Pod lifecycle, PVC mapping"] --> A["Ứng dụng/DB engine<br/>replication, recovery, transaction"]
    K --> N["DNS/Service và network<br/>peer/client routing"]
    K --> ST["CSI/PV/storage<br/>durability, topology"]
    A --> Q["Quorum + leader/failover + fencing"]
    A --> B["Backup/PITR + restore tests"]
    N --> SEC["NetworkPolicy/TLS/auth"]
    ST --> B
    Q --> OBS["Metrics/alerts/runbook"]
    B --> OBS
~~~

Các lớp cần có **hợp đồng rõ ràng** về trách nhiệm:

| Lớp | Chủ thể đảm nhiệm thường gặp | Kiểm chứng thực tế |
| --- | --- | --- |
| Pod identity, restart, rollout | StatefulSet controller, scheduler, kubelet | Ordinal/UID/ownerReferences, readiness, Events |
| Persistent storage | CSI driver, PV/PVC, backend | Mount thành công, dữ liệu còn sau Pod thay thế, khả năng chuyển node |
| Replication và leader election | Database engine hoặc cluster manager/operator chuyên dụng | Role, lag, commit index/LSN, quorum, membership |
| Fencing | Giao thức/cluster manager/storage/infra | Node cũ không thể tiếp tục ghi sau mất vai trò |
| Client routing | Service, proxy, operator hoặc endpoint theo role | Request ghi đến primary hợp lệ, đọc có semantics phù hợp |
| Backup/restore | Công cụ của engine, CSI snapshot kết hợp quy trình, hệ thống backup | Backup hoàn tất, checksum, diễn tập restore, RPO/RTO đo được |
| Khả năng chịu lỗi zone/node | Scheduler/topology, số node, backend phân tán | Pod/volume không dồn failure domain; thử failover có kiểm soát |
| Bảo mật | RBAC, TLS, Secret, NetworkPolicy, admission | Không cho peer giả mạo; quyền tối thiểu, token/secret rotation |

### 10.1. Phân bố Pod không phải là phân bố dữ liệu

Nếu ba Pod chạy trên **cùng một node**, một lỗi node có thể dừng cả ba tiến trình. Nếu ba PVC được provision trên **cùng storage backend một vùng**, một lỗi storage có thể làm mất quyền truy cập tất cả bản sao dữ liệu dù Pod trải trên nhiều node.

Có thể dùng `topologySpreadConstraints` hoặc `podAntiAffinity` để khuyến khích/bắt buộc phân tán Pod qua node/zone, nhưng:

- Cần đủ node/zone, label topology chính xác và scheduler phù hợp.
- Ràng buộc cứng có thể làm Pod `Pending` khi không đủ failure domain.
- Storage topology và replication của backend phải được thiết kế tương ứng.
- Ba Pod nằm ở ba zone vẫn **không tạo ba bản sao dữ liệu** nếu ứng dụng không replicate.

### 10.2. Operator có thể giúp gì?

Operator chuyên dụng cho một database có thể quản lý bootstrap, replication config, TLS, leader switchover, backup, restore hoặc upgrade. Nhưng chức năng thực tế **phụ thuộc implementation và cấu hình**; không nên mặc định mọi operator hỗ trợ mọi tình huống DR.

Khi chọn operator, cần kiểm tra:

- Nó có hiểu membership, quorum, replication lag và fencing của engine không?
- Đã có runbook failure scenario và upgrade/rollback được kiểm chứng chưa?
- Backup có tách failure domain, có hỗ trợ PITR và restore đã thử chưa?
- Nó xử lý thế nào khi API server mất kết nối, node unreachable hoặc PVC attach lỗi?
- Điều kiện readiness của operator có khớp trạng thái phục vụ dữ liệu không?

Kubernetes API và CRD của operator có thể báo trạng thái `Healthy`, nhưng vẫn cần giám sát từ **client perspective**: truy vấn/ghi thử, latency, tính nhất quán và khả năng truy cập theo quyền thực tế.

## 11. Ma trận xử lý tình huống sự cố

| Tình huống | StatefulSet thường làm gì? | Điều StatefulSet không biết/làm | Ưu tiên điều tra |
| --- | --- | --- | --- |
| Process trong Pod crash | Kubelet có thể restart container theo restart policy | Dữ liệu có commit đúng hay không | `lastState`, log ứng dụng, recovery WAL/checkpoint |
| Pod bị xóa có chủ đích | Cố tạo Pod mới cùng ordinal, mount PVC cũ | Lưu lượng đang xử lý và transaction hoàn tất chưa | Graceful shutdown, PVC, role, replication state |
| Node chết đột ngột | Phát hiện node lỗi qua controller; phục hồi Pod phụ thuộc điều kiện thực tế | Tiến trình cũ thực sự dừng chưa, primary mới có an toàn không | Fencing, quorum, backend attach, Node Conditions |
| Mạng phân vùng | Pod có thể còn chạy ở mỗi phía | Phía nào được phép ghi? | Protocol/term/quorum và routing client |
| Pod mới `Pending` | Chờ scheduler và điều kiện gắn volume | Cách chọn leader hoặc nơi dữ liệu mới nhất | Events, taints, PV node affinity, topology |
| PVC `Bound` nhưng mount lỗi | Pod không thể phục vụ bình thường | Cách sửa dữ liệu đang hỏng | CSI attach/mount, `VolumeAttachment`, backend logs |
| Scale down từ 3 thành 2 | Xóa ordinal cao theo chính sách | Có mất quorum? Thành viên đã được remove an toàn? | Membership change protocol, PVC retention |
| Scale up lại 3 | Tạo ordinal mới hoặc cũ, dùng lại PVC nếu còn | Dữ liệu trong PVC cũ có hợp lệ để rejoin không? | Log/term/cluster ID, catch-up/rebootstrap |
| Rollout image mới | Tạo/thay Pod theo updateStrategy | Version schema/protocol có tương thích? | Upgrade matrix, leader transfer, lag, backup |
| Xóa nhầm bảng/dữ liệu | Controller tiếp tục giữ Pod Running | Khôi phục bản trước khi xóa | Backup/PITR và quy trình restore |
| Mất cả zone hoặc storage backend | Có thể chờ tài nguyên không thể thay thế | Tự tái tạo dữ liệu từ không khí | DR plan, backup ngoài vùng, RPO/RTO |
| Người dùng force-delete Pod | API object có thể biến mất ngay | Tiến trình cũ đã hết quyền ghi chưa | Ngừng thao tác, đánh giá split-brain, fencing |

### 11.1. Chẩn đoán theo đường đi

Khi thấy StatefulSet không Ready:

~~~bash
kubectl -n TEN_NAMESPACE get statefulset TEN_STS -o wide
kubectl -n TEN_NAMESPACE describe statefulset TEN_STS
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get pvc
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Tiếp tục theo câu hỏi:

1. **Pod đã được tạo và schedule chưa?** `Pending`/`FailedScheduling` thường là tài nguyên/node/topology.
2. **Storage đã mount được chưa?** `ContainerCreating`, `FailedMount`, `Multi-Attach` hoặc PVC `Pending` liên quan storage/CSI.
3. **Container đã khởi động chưa?** `ImagePullBackOff`, `CrashLoopBackOff`, `OOMKilled` cần log và Events.
4. **Ứng dụng đủ điều kiện Ready chưa?** Đọc application health theo vai trò, lag, quorum, không chỉ Pod phase.
5. **Dữ liệu có an toàn không?** Xem replication protocol, leader/term, follower lag, commit evidence, backup và recovery point.

Nếu chỉ dùng Kubernetes `get pods` để trả lời câu 5, kết luận rất dễ sai.

### 11.2. Những chỉ số nên theo dõi

| Nhóm | Ví dụ chỉ số/nguồn | Tại sao cần |
| --- | --- | --- |
| Kubernetes | Desired/Ready replicas, Pod restarts, termination, PVC `Bound`, Pending Events | Định vị lỗi điều phối và vòng đời |
| Storage | IOPS/latency, saturation, volume capacity, filesystem usage, attach failures | Phát hiện nút thắt hoặc rủi ro mất dữ liệu |
| Replication | Follower lag, WAL/LSN, log index/commit index, số replica đồng bộ | Đánh giá dữ liệu đã tới các bản sao chưa |
| Consensus | Leader, term, quorum membership, election count, failed proposals | Nhận biết mất đa số, bầu lại hoặc nguy cơ split-brain |
| Ứng dụng | Transaction failure, read/write latency, retry, integrity check | Xác nhận dịch vụ thực sự hoạt động |
| Backup/DR | Last successful backup, restore test result, độ trễ archive, RPO/RTO đo được | Chứng minh có thể phục hồi thay vì chỉ “có backup job” |

Tên metric cụ thể khác nhau theo engine và exporter; không có bộ metric consensus chung được StatefulSet tự sinh cho mọi sản phẩm.

## 12. Bài tập tình huống

1. **Ba Pod, ba PVC:** một StatefulSet ba replica dùng `volumeClaimTemplates`, Pod-0 ghi file `a.txt`. Vì sao Pod-1 không nhất thiết có file? Muốn sao chép, cần bổ sung lớp nào?
2. **Sự cố node:** Pod primary ở node A mất kết nối API server; operator muốn force-delete Pod để tạo primary mới trên node B. Hãy nêu ít nhất ba rủi ro và các bằng chứng cần có trước quyết định.
3. **Quorum:** với 5 voting member dùng majority đơn giản, quorum là bao nhiêu? Nếu mất ba thành viên, vì sao hai thành viên còn lại thường không thể commit an toàn?
4. **Hai replica:** vì sao một cluster majority hai voting member thường không chịu được lỗi của một thành viên, dù nhìn thấy “replicas: 2”?
5. **PVC được giữ:** scale StatefulSet từ 3 xuống 2, sau đó lên 3. Vì sao dữ liệu của ordinal 2 có thể quay lại? Trường nào cần kiểm tra trước khi scale?
6. **Readiness:** Pod PostgreSQL follower mới đã mở port 5432 nhưng đang replay log. Readiness theo TCP port có đủ cho lưu lượng đọc cần độ mới dữ liệu cao không? Tại sao?
7. **Kube DNS:** `data-demo-0.data-demo-headless...` phân giải thành công. Từ đó có kết luận Pod-0 vẫn là leader không? Cơ chế nào phải trả lời câu hỏi này?
8. **Xóa nhầm bảng:** mọi replica đã đồng bộ transaction `DROP TABLE`. Vì sao thêm replica không khôi phục dữ liệu cũ? Cần backup/khả năng khôi phục nào?
9. **Cùng zone:** ba Pod trên ba node nhưng các PVC cùng hạ tầng lưu trữ một zone. Những loại lỗi nào vẫn là rủi ro chung?
10. **RollingUpdate:** Pod thứ hai nhận image mới nhưng không Ready. Vì sao xóa thủ công PVC của Pod đó không phải bước đầu hợp lý?
11. **Snapshot:** vì sao VolumeSnapshot thành công chưa đủ chứng minh database multi-volume restore nhất quán?
12. **Operator:** một operator báo cả ba Pod Healthy nhưng replication lag tăng nhanh và backup ba ngày chưa thành công. Bạn có nên báo đạt HA/DR không? Thiếu các bằng chứng nào?

### Gợi ý đáp án

- **Câu 1:** PVC riêng không tự đồng bộ; cần replication protocol/engine và cấu hình thành viên, kiểm chứng dữ liệu.
- **Câu 2:** node cũ có thể vẫn ghi, hai primary/split-brain, multi-attach hoặc dữ liệu phân kỳ; cần fencing, role/quorum/term, xác nhận trạng thái node và storage.
- **Câu 3:** quorum 3; còn 2 là dưới majority 3 nên không đủ phiếu theo giao thức.
- **Câu 4:** quorum của 2 là 2; thiếu 1 thì còn 1 không đủ đa số.
- **Câu 5:** mặc định PVC được Retain, khi scale up cùng ordinal mount lại PVC; kiểm tra `persistentVolumeClaimRetentionPolicy` và PVC/PV thực tế.
- **Câu 6:** không đủ; TCP mở không đảm bảo follower catch-up/consistency hoặc vai trò cho phép truy vấn.
- **Câu 7:** không; DNS chỉ định danh/tìm địa chỉ. Cần engine/cluster manager định danh leader theo protocol đáng tin cậy.
- **Câu 8:** replication cũng sao chép lỗi logic; cần backup và point-in-time restore trước transaction xóa.
- **Câu 9:** mất zone/backend, lỗi cấu hình chung, quyền/cấp phát storage, corruption; cần phân bố failure domain thật.
- **Câu 10:** có thể xóa dữ liệu cần để rejoin, mất khả năng forensic/restore; cần kiểm tra logs/probe/version/schema trước.
- **Câu 11:** ứng dụng có transaction đang chạy và nhiều volume không được snapshot nguyên tử cùng mốc; cần quiesce/checkpoint và quy trình app-consistent.
- **Câu 12:** chưa; cần lag/consistency metrics, quorum/fencing evidence, backup gần nhất và thử restore, mục tiêu RPO/RTO.

## 13. Checklist trước khi triển khai StatefulSet cho dữ liệu quan trọng

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| StatefulSet cấp danh tính đúng chưa? | Ordinal, headless Service, Pod DNS, selector và ownerReferences |
| PVC có đúng mapping và retention policy? | `volumeClaimTemplates`, `persistentVolumeClaimRetentionPolicy`, PVC/PV, StorageClass |
| Replication thực sự chạy không? | Test ghi/đọc qua các thành viên, lag/log/LSN hoặc chỉ số phù hợp |
| Có cơ chế bầu leader/đồng thuận hợp lệ? | Membership/quorum, term/leader, health endpoints và runbook |
| Có fencing khi node unreachable? | Kịch bản node partition được kiểm chứng; writer cũ không tiếp tục ghi |
| Cluster được trải qua failure domain thích hợp? | Pod/node/zone topology và backend storage thực tế |
| Thao tác scale có quản lý membership không? | Quy trình join/remove/rejoin, xử lý PVC cũ, xác nhận quorum |
| Upgrade có an toàn dữ liệu không? | Tương thích version/schema, backup, leader switchover, canary |
| Backup độc lập có hoạt động không? | Last backup, retention, immutable/offsite, encryption/keys |
| Restore đã được diễn tập chưa? | Restore vào môi trường sạch, integrity, read/write test, đo RPO/RTO |
| Hệ thống có quan sát ngoài Kubernetes? | Engine metrics, replication lag, consensus, lỗi nghiệp vụ |
| Đã kiểm soát quyền và network chưa? | RBAC tối thiểu, TLS giữa peer/client, NetworkPolicy, quản lý Secret |

**Nguyên tắc điều hành:** mọi quyết định promote, scale, xóa PVC hoặc force-delete Pod stateful cần xét **giao thức dữ liệu, quorum, fencing và khả năng phục hồi**, không chỉ dựa vào số Pod Ready hoặc thành công của lệnh `kubectl`.

## 14. Dọn dẹp lab và tránh mất dữ liệu

Khi chắc chắn chỉ có dữ liệu giả của bài học và bạn sở hữu namespace `stateful-lab`, trước tiên đọc lại:

~~~bash
kubectl -n stateful-lab get statefulset,service,pods,pvc
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
kubectl -n stateful-lab get statefulset data-demo -o yaml
~~~

**Không dùng `kubectl get all` làm căn cứ duy nhất để dọn** vì lệnh này không liệt kê mọi loại tài nguyên, đặc biệt PVC trong nhiều ngữ cảnh. Khi đã xác nhận dữ liệu thử nghiệm có thể bị hủy, có thể xóa tài nguyên workload:

~~~bash
kubectl -n stateful-lab delete statefulset data-demo --ignore-not-found
kubectl -n stateful-lab delete service data-demo-headless --ignore-not-found
kubectl -n stateful-lab get pvc
~~~

PVC có thể vẫn còn vì chính sách Retain; điều này là bình thường. **Chỉ xóa PVC khi đã chủ động xác nhận dữ liệu không cần giữ**, vì PV/storage backend có thể bị dọn theo reclaim policy `Delete`:

~~~bash
# CHỈ THỰC HIỆN SAU KHI ĐÃ XÁC NHẬN TẤT CẢ PVC LÀ DỮ LIỆU THỬ NGHIỆM
kubectl -n stateful-lab delete pvc data-data-demo-0 data-data-demo-1 data-data-demo-2 --ignore-not-found
kubectl -n stateful-lab get pvc
kubectl delete namespace stateful-lab
~~~

Nếu đã dùng `persistentVolumeClaimRetentionPolicy` dạng `Delete`, PVC có thể đã được controller xóa khi scale/xóa StatefulSet. Nếu storage dùng `Retain`, PV/backend có thể còn và cần xử lý qua quy trình quản trị. Không ép xóa PV, finalizer hoặc volume thực nếu chưa xác nhận quyền sở hữu và tác động.

## Ghi nhớ

**StatefulSet quản lý Pod có danh tính ổn định, thứ tự lifecycle và ánh xạ PVC theo ordinal; nó không tự sao chép dữ liệu, bầu leader, đạt quorum, ngăn split-brain hay sao lưu và khôi phục ứng dụng.** `replicas: 3` chỉ nói controller muốn ba Pod, không nói ba thành viên đã đồng bộ hoặc hệ thống chịu được lỗi một node. Persistence của một PVC khác với replication giữa nhiều PVC; replication khác với backup; và một bản backup tồn tại khác với một quy trình restore đã kiểm chứng. Khi triển khai workload stateful quan trọng, hãy thiết kế cùng lúc **engine replication/consensus, fencing, storage/failure domain, readiness đúng vai trò, backup/restore, monitoring và runbook sự cố**. Chỉ khi đã kiểm tra các lớp này dưới tình huống lỗi có kiểm soát mới có cơ sở đánh giá độ tin cậy dữ liệu và khả năng phục hồi thực sự.
