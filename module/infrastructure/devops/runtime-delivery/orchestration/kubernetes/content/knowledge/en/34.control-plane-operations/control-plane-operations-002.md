# Quan hệ quorum của etcd với khả năng đọc, ghi và chịu lỗi

Kubernetes hoạt động theo nguyên tắc **trạng thái mong muốn**: người vận hành khai báo Deployment cần bao nhiêu replica, Service định tuyến tới đâu, Pod được lên lịch thế nào; API Server lưu những thay đổi cần thiết và các controller liên tục đối chiếu trạng thái thực tế. Đằng sau quá trình này, **etcd** là kho dữ liệu khóa–giá trị phân tán lưu trạng thái Kubernetes. Nếu etcd không đạt **quorum** (đa số thành viên có quyền biểu quyết), cluster có thể vẫn còn các Pod đang chạy nhưng mất khả năng ghi trạng thái quản trị, bầu leader ổn định hoặc khôi phục workload theo cách bình thường.

Bài thuộc chương **Vận hành control plane** của module Kubernetes, nối kiến thức Pod, Deployment, Service, scheduling, RBAC, autoscaling và xử lý sự cố với bài toán đồng thuận của etcd. Ta sẽ tìm hiểu tại sao cluster ba thành viên chịu lỗi một thành viên, tại sao thêm thành viên thứ tư thường không tăng khả năng chịu lỗi, và vì sao câu nói “etcd mất quorum thì mọi thao tác đọc đều ngừng” cũng cần được giải thích theo **loại đọc và tính nhất quán mong muốn**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tính quorum của tập **voting members**, số lỗi có thể chịu và tác động của cách phân bố thành viên theo AZ.
2. Giải thích vai trò của Raft leader, log replication và điều kiện để một bản ghi được commit.
3. Phân biệt **ghi**, **đọc linearizable** và **đọc serializable** khi cluster khỏe, mất leader hoặc bị phân vùng mạng.
4. Liên hệ sức khỏe etcd với hành vi Kubernetes API Server, scheduler, controller, HPA và Pod đang chạy.
5. Kiểm tra leader, thành viên, độ trễ, disk, mạng và các chỉ số Raft theo cách phù hợp với cluster tự quản lý hoặc managed Kubernetes.
6. Xây dựng quy trình vận hành an toàn khi mất một member, mất quorum hoặc cần thay thế/khôi phục etcd.

## 2. etcd đứng ở đâu trong control plane?

Ở triển khai Kubernetes thông thường, API Server là thành phần truy cập dữ liệu trạng thái trên etcd. Scheduler, controller manager, `kubectl`, GitOps và operator tương tác với **Kubernetes API** thay vì trực tiếp ghi khóa trong etcd. Các thay đổi được xác thực, phân quyền, xử lý admission và sau đó lưu; những controller dùng list/watch để quan sát thay đổi và thực hiện vòng điều phối.

```mermaid
flowchart LR
    User["kubectl / CI/CD / GitOps"] --> API["kube-apiserver<br/>authn, RBAC, admission"]
    Controller["scheduler / controller manager / operator"] <-->|"list, watch, update"| API
    API <-->|"KV requests"| Leader["etcd leader"]
    Leader <-->|"Raft log replication"| F1["etcd follower 1"]
    Leader <-->|"Raft log replication"| F2["etcd follower 2"]
    API -.-> Pods["Kubelet và workload<br/>thông qua hệ API"]
```

Sơ đồ đơn giản hóa một cụm etcd có ba voting member. Client etcd thực tế có thể kết nối tới nhiều endpoint; follower có thể chuyển hướng/trao đổi nội bộ để phục vụ yêu cầu phù hợp. **Một etcd leader không phải là một API Server duy nhất**. Kubernetes có thể chạy nhiều API Server nhưng vẫn dùng cùng một cụm etcd, nên việc tăng số API Server không sửa được lỗi quorum của etcd.

Điểm phân biệt:

- **etcd lưu trạng thái quản trị Kubernetes**, gồm dữ liệu đối tượng Kubernetes, không phải tự động lưu dữ liệu nghiệp vụ trong volume của Pod.
- **kube-apiserver** xử lý Kubernetes API, xác thực/phân quyền và quyền truy cập dữ liệu điều phối.
- **scheduler/controller manager** đọc desired state rồi tạo/cập nhật đối tượng qua API; chúng không tự thay thế etcd.
- **kubelet và Pod đang chạy** có thể tiếp tục thực thi trong một thời gian khi API/etcd lỗi, nhưng cập nhật trạng thái, endpoint, scheduling và khôi phục tự động có thể bị ảnh hưởng.

### Quorum của etcd không giống quorum của ứng dụng

Một database StatefulSet có ba Pod hay ứng dụng dùng leader election riêng **không mặc nhiên dùng cùng quorum của etcd**. Bài này tính đa số cho **etcd voting members**. Nếu hệ thống có database riêng, queue, operator hoặc control plane khác, mỗi hệ thống cần phân tích thêm quy tắc nhất quán/HA của chính nó.

## 3. Công thức quorum và số lỗi có thể chịu

Với `N` là số **voting members** trong cấu hình thành viên hiện hành:

```text
Quorum (Q)           = floor(N / 2) + 1
Số lỗi tối đa (F)    = N - Q = floor((N - 1) / 2)
Điều kiện có quorum = số voting members có thể liên lạc để tạo đa số >= Q
```

Đây là khả năng chịu lỗi **về đồng thuận**, không bảo đảm API Server, DNS, storage, Pod và ứng dụng vẫn đáp ứng SLO. Member đang còn process nhưng không liên lạc được với đa số cũng có thể khiến một phần cluster không đạt quorum.

| Voting members N | Quorum Q | Chịu tối đa F lỗi thành viên | Nếu đúng F member mất |
|---:|---:|---:|---|
| 1 | 1 | 0 | Không có dự phòng voting member |
| 2 | 2 | 0 | Mất một member là không còn đa số |
| 3 | 2 | 1 | Còn 2/3, có thể tiếp tục đồng thuận |
| 4 | 3 | 1 | Còn 3/4, mức chịu lỗi vẫn bằng cụm ba member |
| 5 | 3 | 2 | Còn 3/5, có thể tiếp tục đồng thuận |
| 6 | 4 | 2 | Còn 4/6, mức chịu lỗi vẫn bằng cụm năm member |
| 7 | 4 | 3 | Còn 4/7, có thể tiếp tục đồng thuận |

**Vì sao thường chọn số lẻ?** Cụm `N = 3` và `N = 4` đều chỉ chịu được **một** member lỗi, trong khi cụm bốn member cần thêm máy, disk và lưu lượng Raft. Cụm `N = 5` tăng khả năng chịu lỗi lên **hai**; `N = 6` không tăng thêm mức này. Đây là lập luận về tính sẵn sàng và chi phí, **không** phải khẳng định một cấu hình lớn hơn luôn nhanh hơn hoặc phù hợp mọi hạ tầng.

### Đừng đếm sai thành viên

- `N` là số **voting members** được ghi nhận trong cấu hình etcd, **không phải** số Node Kubernetes, số Pod `etcd` bạn nhìn thấy, hay số endpoint trong một load balancer.
- **Learner member**, nếu được sử dụng trong quy trình thay thế/mở rộng, theo dõi log nhưng **chưa có quyền vote**; không tính learner vào `N` hoặc `Q` cho đến khi được promote.
- Một voting member đã tắt vẫn nằm trong cấu hình và được tính vào `N` cho tới khi được loại khỏi membership bằng quy trình hợp lệ. Không thể lấy “số máy đang sống” làm mẫu số mới theo ý mình.
- Ví dụ ba voting member A/B/C, A đã mất: `N` vẫn là 3, `Q = 2`. B/C cần thấy nhau. Nếu B cũng mất, C một mình không tự hạ quorum xuống 1.

## 4. Raft giúp ghi dữ liệu an toàn như thế nào?

etcd dùng **Raft consensus** để giữ một log các thay đổi trạng thái. Trong một thời điểm ổn định, một member giữ vai trò leader, những member có quyền vote còn lại tham gia đồng thuận. Một thao tác ghi được xem là commit sau khi entry phù hợp đã được lưu/được xác nhận bởi **đa số voting members** theo quy tắc Raft; leader sau đó áp dụng và trả kết quả cho client.

```mermaid
sequenceDiagram
    participant K as kube-apiserver
    participant L as etcd leader A
    participant B as follower B
    participant C as follower C
    K->>L: Ghi đối tượng (Put/Txn)
    L->>B: Replicate Raft entry
    L->>C: Replicate Raft entry
    B-->>L: Xác nhận entry
    Note over L,B: Đã có 2/3 voting members
    L-->>K: Ghi thành công sau commit
    C-->>L: Có thể bắt kịp log sau
```

Trong cụm ba thành viên, leader A và follower B có thể tạo đa số **2/3**, nên follower C chậm hoặc tạm mất kết nối không nhất thiết làm dừng mọi bản ghi. Nếu A mất, B và C cần liên lạc để bầu leader mới trước khi tiếp tục các thao tác yêu cầu đồng thuận.

### Vì sao cần đa số?

Hai tập đa số của cùng một cấu hình đều phải có **ít nhất một thành viên giao nhau**. Nhờ đó hai phe mất kết nối không thể cùng commit hai lịch sử không tương thích theo cùng một cấu hình Raft. Khi cluster phân vùng 2–1, phía hai thành viên có thể tiếp tục; phía một thành viên không thể tự commit dữ liệu mới. Tính chất này ưu tiên **nhất quán** trước việc cho phép mọi phía mạng tiếp tục ghi khi bị phân vùng.

Ví dụ timeline:

```text
t0: A (leader), B, C liên lạc bình thường        => quorum 2/3
t1: A bị mất; B và C còn liên lạc được           => có thể bầu leader mới
t2: B thành leader, C xác nhận entry mới         => ghi có thể tiếp tục
t3: C cũng mất; chỉ B còn hoạt động              => không đạt quorum
t4: Không thể commit các cập nhật trạng thái mới => API write thường lỗi/chờ
```

Tại `t2` có thể có **khoảng gián đoạn ngắn trong lúc bầu leader**, dù tổng số lỗi chưa vượt mức chịu lỗi. Tại `t4`, tăng timeout client hay khởi động thêm API Server không giúp B tự commit được. Cần khôi phục đủ voting members hoặc thực hiện quy trình phục hồi thảm họa khi đa số mất vĩnh viễn.

## 5. Mất quorum ảnh hưởng đến ghi và đọc theo cách khác nhau

Phát biểu “mất quorum thì etcd không thể đọc/ghi” quá đơn giản. Cần tách **ghi**, **đọc linearizable** và **đọc serializable**, đồng thời phân biệt trực tiếp etcd API với phản hồi của Kubernetes API Server.

### 5.1. Ghi: cần một đa số để commit

Các thao tác `Put`, `Delete`, transaction cập nhật và các thay đổi cần ghi log Raft **không thể commit an toàn khi không có quorum**. Một member đơn lẻ không được tự xem mình là một cụm mới hợp lệ chỉ vì các peer khác không trả lời.

Trong Kubernetes, những thao tác như tạo/sửa Deployment, cập nhật Pod status, thay đổi ConfigMap, cập nhật Lease, thay replicas hoặc ghi Event có thể bị chậm, timeout hay thất bại nếu API Server không thể ghi qua etcd. Việc controller cố retry không tự làm xuất hiện quorum.

### 5.2. Đọc linearizable: ưu tiên thấy dữ liệu mới đã commit

Đọc `linearizable` bảo đảm về mặt thứ tự thời gian rằng nếu một lần ghi đã thành công trước khi bắt đầu đọc thì kết quả đọc không quay về trạng thái cũ hơn ghi đó. etcd cung cấp kiểu đọc này **theo mặc định** đối với các yêu cầu KV Range thông thường; nó cần xác nhận được trạng thái đồng thuận hiện tại và **phụ thuộc vào quorum còn hoạt động**.

Nếu mất đa số hoặc chưa có leader ổn định, client có thể gặp timeout/`no leader` với yêu cầu linearizable. Một follower giữ bản sao dữ liệu mới gần đây **không đủ** để tự khẳng định đó là trạng thái mới nhất mà toàn cluster đã commit.

### 5.3. Đọc serializable: có thể đọc bản sao cục bộ nhưng chấp nhận cũ

etcd hỗ trợ kiểu đọc `serializable` cho Range; đọc này có thể được phục vụ từ trạng thái **đã lưu cục bộ của một member** mà không cần vòng xác nhận quorum mới. Vì thế, trong một số tình huống member ở phía thiểu số của phân vùng mạng vẫn **có thể** phục vụ đọc serializable, nhưng kết quả **có thể cũ (stale)** và không chứng minh cluster có thể ghi hoặc có leader hợp lệ.

Đừng coi đây là giải pháp khôi phục Kubernetes API:

- Một số client, API Server và workflow yêu cầu semantics mạnh hơn hoặc phụ thuộc vào watch/reconcile.
- Không có bảo đảm mọi request API Kubernetes GET/LIST đều biến thành đúng một Range `serializable` trực tiếp tới etcd; Kubernetes có các đường cache, watch và xử lý riêng, thay đổi theo phiên bản.
- Một đáp án đọc cũ có thể khiến operator hoặc người trực ca hiểu sai số replica, Lease hay trạng thái phân công leader.
- **Không** nên đổi cơ chế đọc nhất quán của các thành phần Kubernetes chỉ để làm bảng điều khiển “có số liệu” khi quorum đã mất.

| Trạng thái etcd | Ghi cần consensus | Đọc linearizable | Đọc serializable trên member còn truy cập |
|---|---|---|---|
 Đủ quorum, có leader ổn định | Thành công nếu không có lỗi khác | Có thể phục vụ với dữ liệu mới theo bảo đảm | Có thể phục vụ, nhưng có nguy cơ kém mới hơn so với quorum |
 Mất leader tạm thời, đa số vẫn liên lạc | Có thể dừng/timeout ngắn cho tới khi bầu leader | Có thể chậm/timeout khi chờ leader | Có thể đọc local theo điều kiện member |
 Mất quorum do phân vùng hoặc nhiều voting member lỗi | Không thể commit bản ghi mới | Không thể bảo đảm đọc mới nhất qua đồng thuận | **Có thể** đọc local/stale; không bảo đảm ứng dụng hay API Kubernetes vẫn usable |
 Không còn member truy cập được | Không | Không | Không |

### 5.4. Watch và cache không có nghĩa đã phục hồi

etcd Watch gửi các thay đổi theo revision; khi mất kết nối hoặc cluster không khỏe, watch có thể không nhận event mới. API Server có watch cache để tối ưu nhiều đường đọc Kubernetes. Vì vậy, một dashboard vẫn hiển thị vài object cũ hoặc một Pod vẫn chạy **không chứng minh** etcd có leader/quorum và có thể tiếp nhận cập nhật.

Khi xác minh phục hồi, cần đối chiếu **đọc nhất quán và khả năng ghi cập nhật hợp lệ** ở mức phù hợp, kết quả reconcile của controller và sức khỏe ứng dụng; tuyệt đối tránh tạo tải thử nghiệm quá lớn khi control plane còn bất ổn.

## 6. Network partition: phía nào được tiếp tục?

Mất quorum không nhất thiết là máy tắt. Đứt mạng giữa các peer cũng làm cluster bị chia thành các nhóm không nhìn thấy nhau. Với cụm ba voting member A/B/C:

```mermaid
flowchart LR
    subgraph P1["Phân vùng 1: 2 voting members"]
      A["A"] <--> B["B"]
    end
    subgraph P2["Phân vùng 2: 1 voting member"]
      C["C"]
    end
    P1 ~~~ P2
```

Phía A/B có **2/3**, có thể tiếp tục đồng thuận và bầu leader nếu cần. Phía C chỉ có **1/3**, không thể commit write mới hoặc chứng minh linearizable read mới nhất. Nếu leader cũ nằm ở C, nó phải nhường quyền khi không giữ được quorum; phía A/B có thể bầu leader mới. Khi mạng phục hồi, C có thể đồng bộ lại log với phía đa số.

Đối với cụm bốn member phân vùng `2–2`, **không bên nào đạt quorum 3/4**; kết quả là cả hai phía đều không thể ghi. Cụm năm member phân vùng `3–2` thì chỉ phía 3 có thể ghi. Một cluster có số voting member lẻ giúp tránh hòa hai nửa bằng nhau khi xét một phân vùng hai phía, nhưng vẫn phụ thuộc vào khả năng giao tiếp thực tế của đa số.

**Không tạo hai “leader thật” bằng cách khởi động riêng mỗi nửa thành cluster mới.** Can thiệp membership/restore không có fencing có nguy cơ tạo hai lịch sử Kubernetes không thể đồng bộ tự động, gây xung đột trạng thái và hỏng dữ liệu điều phối.

## 7. Chịu lỗi theo Availability Zone phụ thuộc cách đặt member

Số lỗi có thể chịu theo member là điều kiện cần nhưng **không tương đương** số AZ có thể mất. Cần đếm số voting member nằm trong từng failure domain.

| Cấu hình voting members | Placement theo AZ | Quorum | Mất AZ lớn nhất | Có giữ quorum? |
|---|---|---:|---|---|
 3 | AZ-a: 1, AZ-b: 1, AZ-c: 1 | 2 | Mất 1 member | **Có**, còn 2/3 |
 3 | AZ-a: 2, AZ-b: 1 | 2 | Mất AZ-a (2 member) | **Không**, còn 1/3 |
 5 | AZ-a: 2, AZ-b: 2, AZ-c: 1 | 3 | Mất AZ-a hoặc AZ-b (2 member) | **Có**, còn 3/5 |
 5 | AZ-a: 3, AZ-b: 1, AZ-c: 1 | 3 | Mất AZ-a (3 member) | **Không**, còn 2/5 |
 4 | AZ-a: 2, AZ-b: 2 | 3 | Mất một AZ (2 member) | **Không**, còn 2/4 |

Trong cluster tự quản lý, etcd thường được triển khai kiểu **stacked** (etcd cùng Node với control-plane component) hoặc **external** (các member etcd tách khỏi control-plane Node). Cả hai mô hình đều phải xét failure domain, disk, mạng và thao tác nâng cấp. Một Kubernetes cluster multi-AZ chỉ có **worker Nodes ở ba zone** nhưng mọi etcd voting member ở một zone vẫn có điểm lỗi đơn ở lớp lưu trữ trạng thái.

Một cấu hình etcd trải **region** xa nhau có thể làm tăng độ trễ Raft và độ nhạy với packet loss; đa số phải trao đổi qua mạng. Việc đặt member xuyên region có thể giúp giảm một số kiểu lỗi hạ tầng nhưng tăng thời gian commit và nguy cơ leader election do mạng chậm. Nếu mục tiêu là DR khi mất cả region, có thể phải cân nhắc **các cluster Kubernetes độc lập theo region** cùng chiến lược phục hồi dữ liệu thay vì kéo dài một cụm etcd không được đo latency.

### Quorum chưa đủ để nói ứng dụng đạt HA

Ngay cả khi còn quorum 2/3, control plane vẫn có thể chậm vì Node chứa API Server bị mất, admission webhook lỗi, etcd disk bị nghẽn, load balancer không đi được tới API Server còn khỏe hoặc quá ít tài nguyên. Cần quan sát toàn bộ đường Kubernetes API → controllers → scheduling → kubelet → Service và ứng dụng.

## 8. Quorum mất tác động cụ thể lên Kubernetes ra sao?

| Thành phần/thao tác | Khi etcd không thể ghi trạng thái | Điều người vận hành có thể quan sát |
|---|---|---|
 `kubectl apply`/PATCH/DELETE | Các thay đổi cần commit có thể timeout hoặc lỗi | `context deadline exceeded`, `etcdserver: no leader`, HTTP 5xx |
 Deployment/ReplicaSet controller | Khó cập nhật trạng thái hoặc tạo Pod thay thế qua API | Desired/available replicas lệch lâu, rollout không tiến |
 Scheduler | Không ghi được Pod binding/assignment mới | Pod Pending, Node chưa được gán, scheduling không hoàn tất |
 HPA | Không cập nhật được `scale` hoặc trạng thái tương ứng | Desired replica không được áp dụng dù metric cao |
 Kubelet/Node status | Status/Lease có thể không ghi được | Node readiness/Lease bị cũ; trạng thái API khó tin cậy |
 Service/EndpointSlice | Controller không cập nhật endpoint theo Pod mới | Một số đường traffic cũ còn hoạt động, endpoint mới không xuất hiện |
 RBAC/admission/resource config | Không commit cập nhật chính sách hoặc đối tượng | Tạo/sửa Role, ConfigMap, Secret và webhook config lỗi |
 Pod/container đã chạy | Không phụ thuộc việc ghi etcd cho từng CPU instruction | **Có thể tiếp tục phục vụ**, nhưng quản trị và tự phục hồi hạn chế |

Lưu ý: Kubernetes API có thể trả lỗi khác nhau theo phiên bản, gateway, admission, timeout và lớp caching. Một `kubectl get` thành công trong lúc `kubectl apply` lỗi **không đủ để kết luận toàn bộ API ổn hoặc quorum còn**. Ngược lại, một request client timeout cũng chưa chứng minh mất quorum: cần phân biệt DNS, API Server, network, APF, webhook, etcd và lỗi phân quyền.

### Dữ liệu ứng dụng có tự mất khi etcd mất quorum?

Không thể kết luận như vậy. etcd lưu **control-plane state**; một PVC chứa dữ liệu ứng dụng được quản lý bởi storage backend riêng. Mất quorum etcd có thể làm Kubernetes không cập nhật được đối tượng PVC/PV, controller hoặc Pod, nhưng **không đồng nghĩa dữ liệu trên volume lập tức bị xóa**. Rủi ro lớn nằm ở việc tự ý restore snapshot cũ, sửa membership không an toàn, hoặc các controller/ứng dụng dùng trạng thái cũ để thao tác sau khi phục hồi.

## 9. Trước khi can thiệp: xác định loại cluster và quyền vận hành

Đường điều tra khác nhau theo mô hình triển khai:

- **Managed Kubernetes:** nhà cung cấp có thể không công bố Pod/endpoint etcd, không cho đọc membership hoặc log trực tiếp. Cần dùng control-plane metric, audit/log, trạng thái dịch vụ và kênh hỗ trợ nền tảng. Không suy ra “cluster không có etcd” vì `kubectl -n kube-system get pods` không liệt kê.
- **kubeadm/self-managed với stacked etcd:** có thể thấy etcd dưới dạng static Pod/mirror Pod trên control-plane Node, hoặc kiểm tra dịch vụ/kubelet/journal trên máy có quyền. Nếu API hỏng, `kubectl` có thể không chạy, nên cần đường quản trị Node/control plane độc lập.
- **External etcd:** membership, peer addresses và quyền truy cập có thể nằm ngoài namespace Kubernetes; kiểm tra endpoint theo runbook của hệ thống vận hành etcd.

Không mặc định có thể SSH vào control-plane Node hoặc sử dụng client certificate của etcd. Thông tin certificate/key truy cập etcd cho quyền rất nhạy cảm vì kho dữ liệu có thể chứa Secret Kubernetes và cấu hình toàn cluster. Không đưa key, token hay snapshot lên chat, ticket hoặc stdout không được kiểm soát.

### Phép kiểm tra nhẹ từ Kubernetes API

```bash
# Chạy từ môi trường được phép; đặt timeout để không treo vô hạn.
kubectl config current-context
kubectl --request-timeout=8s get --raw='/readyz?verbose'
kubectl --request-timeout=8s get namespace default

# Chỉ tham khảo nếu môi trường triển khai etcd dạng mirror Pod trong kube-system.
kubectl -n kube-system get pods -l component=etcd -o wide
kubectl -n kube-system get pods -l component=kube-apiserver -o wide
```

`/readyz` của API Server có thể chứa phép kiểm tra liên quan etcd, nhưng trạng thái `readyz` là **health signal của API Server**, không thay thế phép xác định membership/quorum bằng metric và trạng thái các member. `kubectl` cũng có thể thất bại vì mất API endpoint dù quorum etcd vẫn bình thường.

## 10. Quan sát trực tiếp etcd khi có quyền

Trong môi trường tự quản lý, quản trị viên có thể dùng `etcdctl` từ một vị trí có kết nối tới các endpoint. Địa chỉ client thường dùng cổng **2379**, còn giao tiếp peer Raft thường qua **2380** theo cấu hình phổ biến; cả hai **không phải** cam kết cho mọi cluster. Đường mạng client → etcd và peer → peer khác nhau: client kết nối được 2379 chưa chứng minh các member liên lạc được 2380.

Ví dụ bên dưới dùng placeholder và yêu cầu đã được cấp credential TLS hợp lệ trong môi trường shell được bảo vệ. Không copy/paste vào cluster nếu chưa đối chiếu endpoint, certificate path và quyền:

```bash
# Xem trạng thái các endpoint, leader, term, index, DB size.
etcdctl \
  --endpoints=https://<etcd-endpoint-a>:2379,https://<etcd-endpoint-b>:2379 \
  --cacert=<ca-cert-path> \
  --cert=<client-cert-path> \
  --key=<client-key-path> \
  endpoint status --write-out=table

# Kiểm tra membership từ cluster đang truy cập được.
etcdctl \
  --endpoints=https://<etcd-endpoint-a>:2379 \
  --cacert=<ca-cert-path> \
  --cert=<client-cert-path> \
  --key=<client-key-path> \
  member list --write-out=table

# Health check có thể dùng một phép thử đề xuất/ghi nội bộ,
# vì thế chỉ chạy có chủ đích khi cần xác minh quorum.
etcdctl \
  --endpoints=https://<etcd-endpoint-a>:2379,https://<etcd-endpoint-b>:2379 \
  --cacert=<ca-cert-path> \
  --cert=<client-cert-path> \
  --key=<client-key-path> \
  endpoint health --write-out=table
```

`<etcd-endpoint-a>`, `<ca-cert-path>`… là ký hiệu phải thay bằng cấu hình thật; shell không hiểu chúng như tham số hợp lệ nếu giữ nguyên. Khi dữ liệu nhạy cảm, tránh để đường dẫn credential và mọi bí mật bị lộ trong history/log của terminal. Trong môi trường có nhiều endpoint, kiểm tra **từng member** và membership đang được cluster xác nhận, không chỉ một load balancer có thể che khuất member lỗi.

### Diễn giải output

| Trường/tín hiệu | Ý nghĩa | Cẩn trọng |
|---|---|---|
 `IS LEADER` | Endpoint có đang giữ vai trò leader hay không | Một leader cục bộ chưa chứng minh còn đa số nếu mạng phân vùng |
 `RAFT TERM` | Epoch của nhiệm kỳ Raft | Term tăng liên tục cùng leader changes gợi ý instability |
 `RAFT INDEX` / `RAFT APPLIED INDEX` | Tiến độ log và áp dụng log | Chênh lệch kéo dài cần kết hợp load/latency |
 `DB SIZE` | Kích thước DB backend ở member | Không tự kết luận quota/hết disk; kiểm tra cả filesystem và metrics |
 `member list` | Các voting/learner member trong cấu hình | Member không truy cập được vẫn có thể nằm trong membership |
 `endpoint health` | Kiểm tra khả năng phục vụ theo semantics health endpoint | Không phải bằng chứng hoàn toàn không có lỗi, và có thể làm phép thử Raft proposal |

**Tuyệt đối không** chạy `member remove`, `member add`, `force-new-cluster`, xóa data directory, restore hay thay election timeout trong lúc chưa xác định chính xác topology và trạng thái quorum. Những thao tác này có thể làm tình hình nghiêm trọng hơn.

## 11. Các metric nên theo dõi

Nguồn metric trực tiếp của etcd và kube-apiserver giúp ghép triệu chứng từ tầng Raft đến Kubernetes API. Tên metric, label và khả năng truy cập phụ thuộc phiên bản etcd, nền tảng, cơ chế scrape và quyền vận hành.

| Metric ví dụ | Đọc điều gì? | Cách dùng |
|---|---|---|
 `etcd_server_has_leader` | Member có quan sát thấy leader không (0/1) | Nhìn **từng member**, phát hiện mất leader hoặc bị phân vùng |
 `etcd_server_is_leader` | Member có giữ vai trò leader không | Theo dõi leadership và thay đổi bất thường |
 `etcd_server_leader_changes_seen_total` | Counter số lần leader thay đổi mà member quan sát | Tăng liên tục gợi ý mạng/disk/CPU/timeout bất ổn |
 `etcd_server_proposals_pending` | Số đề xuất Raft đang chờ xử lý | Tăng kéo dài có thể đi kèm nghẽn consensus/disk |
 `etcd_server_proposals_failed_total` | Số proposal lỗi | Phối hợp với log và trạng thái leader/quorum |
 `etcd_disk_wal_fsync_duration_seconds_bucket` | Histogram độ trễ đồng bộ WAL | Chẩn đoán disk latency |
 `etcd_disk_backend_commit_duration_seconds_bucket` | Histogram độ trễ commit backend | Chẩn đoán I/O backend |
 `etcd_network_peer_round_trip_time_seconds_bucket` | Độ trễ mạng peer ↔ peer nếu được expose | Tìm vùng/đường peer chậm hoặc jitter |
 `apiserver_request_total` | Request API Server theo verb/code/resource | Kiểm tra ảnh hưởng tới API write |
 `apiserver_request_duration_seconds_bucket` | Độ trễ request API | Phát hiện p95/p99 tăng theo verb/resource |
 `etcd_request_duration_seconds_bucket` | Độ trễ thao tác etcd nhìn từ API Server | Nối API slowdown với storage/etcd |

Đọc metric bằng PromQL trong hệ thống đã scrape các endpoint trên, ví dụ:

```promql
# Endpoint etcd không nhìn thấy leader.
etcd_server_has_leader == 0
```

```promql
# Tốc độ leader change quan sát theo endpoint trong 10 phút.
rate(etcd_server_leader_changes_seen_total[10m])
```

```promql
# p99 của WAL fsync latency, kết quả tính bằng giây.
histogram_quantile(
  0.99,
  sum by (instance, le) (
    rate(etcd_disk_wal_fsync_duration_seconds_bucket[5m])
  )
)
```

```promql
# p99 thời gian API Server tương tác với etcd theo operation.
histogram_quantile(
  0.99,
  sum by (operation, le) (
    rate(etcd_request_duration_seconds_bucket[5m])
  )
)
```

Nếu series không có trong Prometheus, kiểm tra scrape target, nhãn và phiên bản trước khi kết luận “giá trị bằng 0”. Metric `etcd_server_has_leader == 0` ở **một member** là dấu hiệu member đó không quan sát thấy leader; không đủ để tính số voting member sống hay xác định toàn cluster mất quorum. Phép kiểm tra qua mạng monitoring có thể khác kết nối **peer-to-peer** của Raft; hãy đối chiếu `member list`, log và topology thực tế.

### Cảnh báo có ý nghĩa

Một bộ cảnh báo nên phân biệt:

- **Mất leader / thay leader liên tục** trên các member trong một khoảng thời gian.
- **Quorum margin** suy ra từ membership và tình trạng kết nối peer thực tế, không chỉ từ số endpoint Prometheus scrape được.
- **Disk fsync/backend commit latency** tăng cùng `proposals_pending` và API write latency.
- **API write failure/latency**, controller reconcile lag và những rollout/Pod scheduling bị treo.
- **Mất nguồn quan sát**, ví dụ scrape target mất dữ liệu, để không hiểu nhầm “không có metric lỗi” là hệ thống khỏe.

Cảnh báo khẩn cấp nên gắn với **khả năng quản trị và phục vụ ứng dụng**. Một follower mất ngắn hạn của cụm 3 member có thể chưa làm API write ngừng, nhưng đã giảm mức dự phòng từ một lỗi xuống **không còn dự phòng**; đó là tín hiệu phải xử lý sớm, không nên đợi mất thành viên thứ hai.

## 12. Runbook khi nghi ngờ mất quorum

Runbook này hướng đến **điều tra và quyết định**; các thay đổi membership, restore và thao tác dữ liệu là tác vụ đặc quyền cần runbook riêng của nền tảng.

### Bước A — xác nhận phạm vi ảnh hưởng

1. Ghi mốc bắt đầu, số API request lỗi, verb/resource bị ảnh hưởng, `kubectl apply`/GitOps/controller còn hoạt động hay không.
2. Kiểm tra dịch vụ người dùng: ingress success rate, latency, số Pod Ready/Available và khả năng truy cập dữ liệu nghiệp vụ.
3. Phân biệt lỗi **API endpoint/LB**, lỗi **admission webhook**, lỗi **APF 429** và lỗi **etcd** bằng thông báo, metric, log; không gán mọi `context deadline exceeded` cho quorum.
4. Tránh chạy nhiều vòng `kubectl get all -A` hoặc test ghi đồng thời lúc API đang quá tải.

### Bước B — lập sơ đồ quorum thực tế

1. Xác định **N voting members** từ membership, ghi rõ learner nếu có.
2. Tính `Q = floor(N/2)+1`; xác định còn bao nhiêu voting member có thể trao đổi với nhau.
3. Đối chiếu theo Node, AZ, region, peer URL, TLS, network partition và ổ đĩa.
4. Kiểm tra log `no leader`, `leader changed`, `request timed out`, `failed to commit proposal` và metric Raft/disk.
5. Xác định sự cố là **tạm thời** (network/Node reboot) hay có member **mất vĩnh viễn** (disk hỏng, dữ liệu bị hủy).

### Bước C — chọn nhánh phục hồi

```mermaid
flowchart TD
    A["API write lỗi, nghi etcd quorum"] --> B["Kiểm tra membership và<br/>sức khỏe từng voting member"]
    B --> C{"Còn đa số có thể<br/>liên lạc với nhau?"}
    C -->|"Có"| D["Khắc phục member, peer network,<br/>TLS, disk và leader instability"]
    D --> E["Giữ quorum trong mọi thao tác<br/>thay thế/nâng cấp có kiểm soát"]
    C -->|"Không"| F{"Có thể khôi phục đủ<br/>member hiện hữu không?"}
    F -->|"Có"| G["Khôi phục Node/network/disk<br/>để đa số tái lập"]
    F -->|"Không; mất đa số vĩnh viễn"| H["Kích hoạt runbook disaster recovery<br/>snapshot/restore và fencing"]
    E --> I["Kiểm tra etcd và API write,<br/>controller reconcile, dịch vụ"]
    G --> I
    H --> I
```

**Còn quorum:** ưu tiên khôi phục follower lỗi trong khi giữ đa số đang chạy. Nếu member mất vĩnh viễn, thay thế bằng quy trình membership được kiểm soát, thường có thể thêm learner và chỉ promote sau khi bắt kịp log khi phiên bản/cấu hình hỗ trợ. Không ngừng/thay thế nhiều voting member cùng lúc.

**Mất quorum nhưng các member chưa mất vĩnh viễn:** khôi phục đường mạng hoặc khởi động lại member hỏng theo đúng runbook để tái lập đa số. Khi kết nối trở lại, etcd có thể tự bầu leader và đồng bộ log mà **không cần restore**.

**Mất đa số vĩnh viễn:** cluster không thể tự reconfigure membership qua đồng thuận bình thường. Đây là tình huống **disaster recovery**: xác định snapshot/nguồn dữ liệu đáng tin cậy, cô lập các member cũ và phục hồi theo quy trình được phê duyệt. Không tự dựng một cụm mới trên phần thiểu số trong khi các thành viên cũ vẫn có thể quay lại.

### Bước D — xác nhận phục hồi nhiều tầng

- etcd có membership mong đợi, có leader ổn định và các voting member cần thiết liên lạc được.
- Kiểm tra được phép ghi/đọc nhất quán (theo quy trình của nền tảng); `etcdctl endpoint health`/metric và log không còn lỗi kéo dài.
- Kubernetes API Server phục hồi khả năng đọc và ghi những đối tượng kiểm thử an toàn; `readyz` bình thường và latency/error rate về baseline.
- Scheduler và controller bắt kịp trạng thái: Pod Pending có thể được gán Node, Deployment đạt `availableReplicas`, HPA và operator cập nhật lại.
- Service trả request thật, dependency và dữ liệu ứng dụng vẫn chính xác; nếu có restore snapshot, kiểm tra những thay đổi Kubernetes phát sinh sau snapshot và các tác động còn tồn đọng.

## 13. Vận hành membership và bảo vệ khả năng chịu lỗi

### 13.1. Thêm member không phải lúc nào cũng giúp

Ví dụ cụm ba voting member A/B/C đã mất C nhưng A/B còn liên lạc được. Hiện tại `N = 3`, `Q = 2`: **vừa đủ quorum**. Nếu thay đổi trực tiếp cấu hình thành bốn voting member mà member mới không khởi động hoặc kết nối được, `Q` tăng thành **3**, có thể khiến cluster rơi từ 2/3 còn hoạt động thành **2/4 không đủ quorum**.

Do đó, việc thêm một **learner** để đồng bộ log trước khi promote là cơ chế hữu ích cho quá trình thay thế khi được hỗ trợ. Tuy nhiên, mọi thay đổi membership phải được thực hiện theo phiên bản, runbook và tình trạng hiện tại; không nên tự chạy `member add` dựa trên một hướng dẫn rút gọn. Việc loại member hỏng trước hay thêm member mới phụ thuộc điều kiện an toàn/quorum và phương pháp reconfiguration của hệ thống.

### 13.2. Nâng cấp và bảo trì

Mục tiêu là **giữ quorum trong mọi bước**:

- Kiểm tra leader, voting members, tình trạng backup và khoảng dự phòng lỗi trước khi bắt đầu.
- Không nâng cấp hoặc khởi động lại nhiều voting member đồng thời khi vượt quá fault tolerance.
- Cân nhắc trì hoãn bảo trì nếu cluster 3-member đã mất một member; hiện không còn khả năng chịu thêm lỗi.
- Kiểm tra từng member sau thao tác: đã vào cluster đúng, bắt kịp Raft log, latency ổn định.
- Không dùng autoscaling group tự ý co giãn số member etcd như workload stateless; cấu hình member cần được quản lý có chủ đích.

Số member nhiều hơn có thể tăng khả năng chịu lỗi nhưng làm tăng số peer cần đồng bộ, chi phí mạng/disk và độ phức tạp vận hành. Chọn số thành viên theo rủi ro và latency thực tế, thường dùng **3 hoặc 5 voting members**, không tối ưu theo “càng nhiều càng tốt”.

### 13.3. Backup, snapshot và disaster recovery

Quorum bảo vệ tính nhất quán trước lỗi thành viên và phân vùng, nhưng **không thay thế backup**. Một thao tác xóa sai qua API, cấu hình hỏng được ghi hợp lệ hoặc mất đa số vĩnh viễn cần chiến lược khôi phục dữ liệu.

- Tạo snapshot theo chu kỳ, lưu ở nơi độc lập với lỗi đang phòng vệ, mã hóa và kiểm soát truy cập.
- Kiểm tra khả năng **restore thật** trong môi trường tách biệt; ghi nhận phiên bản etcd, revision, hash và phụ thuộc Kubernetes API.
- Định nghĩa **RPO/RTO**: thời gian mất dữ liệu quản trị tối đa có thể chấp nhận và thời gian phục hồi control plane.
- Với etcd v3 hiện đại, dùng `etcdutl` theo hướng dẫn đúng phiên bản để phục hồi snapshot; không mặc định `etcdctl snapshot restore` là quy trình chuẩn mới.
- Sau restore, phải xét **revision/compaction/watch cache/informer** và dữ liệu Kubernetes được hồi về thời điểm cũ. Các controller có thể còn trạng thái cache khác; phục hồi phải được phối hợp trên toàn control plane.
- Cần **fencing/cô lập** các member cũ trước khi dùng tập dữ liệu phục hồi để tránh hai cluster etcd độc lập cùng được ứng dụng sử dụng.

Snapshot etcd có thể chứa Secret Kubernetes và dữ liệu vận hành rất nhạy cảm. Cần áp dụng kiểm soát bảo mật ngang với dữ liệu control plane, kể cả khi môi trường bật encryption at rest ở tầng Kubernetes.

## 14. Các tình huống suy luận thực tế

### Tình huống A — cụm ba member mất một follower

**Trạng thái:** A leader, B follower và C follower. C lỗi disk và ngừng hoạt động.

**Tính toán:** `N = 3`, `Q = 2`, A/B còn liên lạc ⇒ **vẫn có quorum**. Kubernetes API write có thể tiếp tục, dù capacity và latency có thể bị ảnh hưởng. Cụm hiện không còn dự phòng cho việc mất thêm một member.

**Hành động:** xử lý C hoặc thay thế qua runbook an toàn; theo dõi `has_leader`, proposal, disk metrics, API latency. Không khởi động lại A hoặc B để “làm mới” cùng lúc.

### Tình huống B — leader chết, hai follower còn liên lạc

**Trạng thái:** A leader mất nguồn, B và C vẫn khỏe.

**Tính toán:** B/C tạo đa số 2/3, có thể bầu leader mới. Trong lúc election, client có thể gặp timeout hoặc `no leader`; sau khi bầu thành công, write và linearizable read có thể phục hồi.

**Hành động:** kiểm tra thời gian bầu leader, term và peer network; phân biệt **gián đoạn tạm thời** với mất quorum vĩnh viễn.

### Tình huống C — mạng chia 1–2

**Trạng thái:** A bị cô lập khỏi B/C. API Server nào chỉ kết nối được A có thể lỗi, dù B/C vẫn giữ quorum.

**Tính toán:** A có 1/3 ⇒ không ghi; B/C có 2/3 ⇒ vẫn ghi được. **Khả năng API Server kết nối được phía đa số** trở thành điều kiện thực tế để người dùng quản trị cluster.

**Hành động:** sửa routing và TLS/peer network đúng đường, kiểm tra API endpoint load balancer và client endpoint; không tự nâng A thành cluster mới.

### Tình huống D — cụm năm member mất hai member

**Trạng thái:** `N = 5`, hai member mất, ba member còn lại có kết nối đủ tốt.

**Tính toán:** `Q = 3` ⇒ còn quorum nhưng **không còn dự phòng**; một member thứ ba mất sẽ chặn commit. Không triển khai thay đổi membership tùy tiện khi đang ở ranh giới an toàn.

**Hành động:** ưu tiên phục hồi/thay thế từng member, giữ trạng thái log/đồng thuận, giám sát network và disk, không thực hiện bảo trì song song.

### Tình huống E — `kubectl get` trả được nhưng `kubectl apply` timeout

**Trạng thái:** Người trực ca thấy một số GET trả về nhưng POST/PATCH không hoàn tất.

**Phân tích:** Có thể API Server đang dùng cache cho một đường đọc, hoặc có một member cho phép serializable read stale; **cũng có thể** write bị chặn bởi admission webhook, APF hoặc lỗi storage khác. Không thể khẳng định “quorum mất” chỉ từ hai lệnh.

**Hành động:** xem lỗi thực, `readyz`, metrics API/etcd, membership và leader. Đặc biệt không dùng kết quả GET cũ để thực hiện chỉnh sửa dữ liệu nguy hiểm.

### Tình huống F — cluster nhiều AZ nhưng đặt member lệch

**Trạng thái:** Cụm năm voting member có phân bố `3–1–1` ở ba AZ.

**Tính toán:** `Q = 3`. Mất AZ có ba member ⇒ chỉ còn 2/5 và mất quorum; số thành viên năm **không bảo đảm chịu được bất kỳ AZ nào mất**.

**Hành động:** thiết kế lại placement/failure domain qua một kế hoạch di chuyển thành viên có giữ quorum; xem xét phân bố `2–2–1` hoặc thiết kế phù hợp khác, cùng HA control plane và networking.

## 15. Thực hành tư duy không phá hủy cluster

### Bài 1 — điền quorum

| N voting member | Q cần bao nhiêu? | Mất tối đa bao nhiêu member? |
|---:|---:|---:|
| 3 | ? | ? |
| 4 | ? | ? |
| 5 | ? | ? |
| 7 | ? | ? |

**Đáp án:** `N = 3 → Q = 2, F = 1`; `N = 4 → Q = 3, F = 1`; `N = 5 → Q = 3, F = 2`; `N = 7 → Q = 4, F = 3`.

### Bài 2 — một learner có làm tăng quorum không?

Cụm có ba voting member A/B/C và thêm learner D. Hỏi quorum hiện tại bao nhiêu?  
**Đáp án:** Vẫn là **2/3 voting members** vì D chưa được promote. Khi D được promote thành voting member, `N = 4`, `Q = 3`; điều này thay đổi mức yêu cầu đồng thuận và phải có kế hoạch an toàn.

### Bài 3 — phân tích mạng

Cụm năm voting member chia thành hai nhóm A/B và C/D/E, hai nhóm không trao đổi được. Hỏi phía nào có thể commit?  
**Đáp án:** Nhóm C/D/E có 3/5 ⇒ đủ quorum; A/B chỉ có 2/5 ⇒ không thể commit. Một serializable read tại member A/B **có thể** trả dữ liệu cục bộ, nhưng không chứng minh dữ liệu mới nhất và không phục hồi khả năng ghi.

### Bài 4 — đánh giá blast radius

Cụm Kubernetes có ba API Server trải ba AZ nhưng chỉ **một** etcd voting member. Hỏi mất AZ chứa etcd có thể ảnh hưởng gì?  
**Đáp án:** Không còn etcd để duy trì trạng thái API. Ba API Server không tạo thêm voting members; việc tự động schedule/rollout khó hoạt động. Pod cũ có thể vẫn chạy. Cần thiết kế HA ở **etcd**, không chỉ ở API Server.

### Bài 5 — viết runbook bằng các phép đọc an toàn

Ở lab tự quản lý có quyền phù hợp, thu lại:

1. Membership voting và learner.
2. Leader/term và sức khỏe endpoint.
3. Latency disk/network, proposal pending và API request errors.
4. Phân bố member theo Node/AZ.
5. Kế hoạch giữ quorum khi bảo trì một member.

Không cần tắt member, xóa Pod etcd, thay membership hoặc thử mất quorum thật trong môi trường production để hoàn thành bài này. Có thể dùng **tabletop exercise** với kịch bản giả định và metric lịch sử.

## 16. Những hiểu lầm phổ biến

| Hiểu lầm | Điều đúng |
|---|---|
 “Có ba Kubernetes API Server là có quorum etcd 2/3.” | Quorum dựa trên **etcd voting members**, không đếm API Server. |
 “Cụm bốn etcd member chịu được hai lỗi vì có bốn máy.” | Quorum 3/4 ⇒ chỉ chịu một lỗi. |
 “Thấy hai Pod etcd Running trong cụm ba member thì chắc chắn ghi được.” | Cần **đúng voting membership, peer connectivity, leader và storage khỏe**, không chỉ Pod phase. |
 “Một member còn sống có thể tự sửa quorum về 1.” | Không; cấu hình/quorum không tự hạ khi member khác mất. |
 “Mất quorum thì không thể đọc bất kỳ byte dữ liệu nào.” | Read linearizable không thể đảm bảo; serializable local read **có thể** phục vụ stale data trong một số tình huống. |
 “Đọc được từ member thiểu số nghĩa là dữ liệu mới nhất.” | Sai; đọc local có thể cũ và không chứng minh có consensus. |
 “GET từ API chạy được nghĩa là etcd khỏe.” | API có cache/đường xử lý khác; cần đối chiếu khả năng ghi và metrics. |
 “Pod chạy ổn chứng minh control plane ổn.” | Pod hiện hữu có thể phục vụ dù reconciliation đã tê liệt. |
 “Thêm member thứ tư giúp cluster 3 member chịu thêm lỗi.” | 3 và 4 đều chỉ chịu một lỗi; tăng quorum từ 2 lên 3. |
 “Mỗi member ở một AZ là toàn hệ thống đã HA.” | Còn API Server, LB, network, storage, Node capacity và dependency khác. |
 “Backup không cần vì etcd có replication.” | Consensus không bảo vệ trước xóa nhầm hoặc mất đa số vĩnh viễn. |
 “Khôi phục snapshot cũ chỉ ảnh hưởng metadata vô hại.” | Snapshot chứa trạng thái Kubernetes, Secret/Lease và revision; restore có rủi ro đáng kể. |

## 17. Ghi nhớ vận hành

- Với `N` **voting members**, `quorum = floor(N/2) + 1`; số lỗi thành viên có thể chịu là `floor((N-1)/2)`.
- **Ghi** và **đọc linearizable** phụ thuộc việc duy trì đa số/leader theo Raft; **đọc serializable** có thể phục vụ dữ liệu cục bộ cũ mà không khôi phục được consensus.
- Network partition làm phía **đa số** có thể tiếp tục; phía **thiểu số** không thể tự commit một lịch sử mới. Đừng bỏ qua fencing khi disaster recovery.
- Để chống lỗi AZ, phân bố **voting members** theo failure domain, đo peer latency và bảo vệ HA của API Server, network, disk cùng các workload phụ thuộc.
- Với Kubernetes, **Pod đang chạy** và **control plane có thể cập nhật trạng thái** là hai năng lực khác nhau; xác minh cả hai khi sự cố.
- Khi bảo trì hoặc khôi phục, ưu tiên **giữ quorum**, **xác minh membership**, **bảo vệ snapshot** và thực hiện theo runbook được phê duyệt.

### Tài liệu tham khảo chính thức

- [etcd — FAQ: quorum, số member lẻ và fault tolerance](https://etcd.io/docs/v3.6/faq/)
- [etcd — API guarantees: linearizable và serializable reads](https://etcd.io/docs/v3.6/learning/api_guarantees/)
- [etcd — Failure modes: leader, member và network partition](https://etcd.io/docs/v3.6/op-guide/failures/)
- [etcd — Disaster recovery](https://etcd.io/docs/v3.6/op-guide/recovery/)
- [Kubernetes — Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/)
