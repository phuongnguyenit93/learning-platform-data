# Phân biệt cụm tự quản, Kubernetes được quản lý và mô hình control plane sẵn sàng cao

> **Ngữ cảnh mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` hướng đến việc nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc trạng thái mong muốn và vận hành an toàn. Trong chương **Kiến trúc cụm**, bài này tập trung vào ranh giới trách nhiệm vận hành và khả năng chịu lỗi của *control plane*.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **cụm tự quản** (*self-managed Kubernetes*) và **dịch vụ Kubernetes được quản lý** (*managed Kubernetes*).
2. Phân biệt **mô hình vận hành** với **kiến trúc sẵn sàng cao (HA)**: một cụm tự quản vẫn có thể HA và một cụm được quản lý vẫn cần thiết kế HA cho workload.
3. Mô tả vai trò của API server, etcd, scheduler, controller manager, load balancer; tính được số thành viên etcd cần có quorum.
4. Phân tích các trường hợp hỏng một node, một vùng sẵn sàng (AZ), endpoint API hoặc kho lưu trữ trạng thái.
5. Chọn phương án cụm phù hợp và đưa ra cách kiểm tra, vận hành, sao lưu, khôi phục an toàn.

## 1. Hai trục quyết định độc lập

Kubernetes gồm **control plane** (nhận yêu cầu qua API, lưu trạng thái, lập lịch và đối soát trạng thái mong muốn) và **worker nodes** (chạy Pod ứng dụng). Khi thiết kế cụm cần trả lời hai câu hỏi khác nhau:

- **Ai chịu trách nhiệm vận hành?** Tổ chức tự triển khai, vá lỗi, nâng cấp control plane và etcd, hay nhà cung cấp dịch vụ quản lý phần đó?
- **Cụm chịu được lỗi nào?** Một máy, một thành phần control plane, một AZ hay cả một vùng địa lý (*region*)?

| Cách vận hành | Control plane đơn lẻ | Control plane HA |
|---|---|---|
| **Tự quản** | Dễ dựng để học/thử nghiệm; API server hoặc etcd hỏng có thể làm mất khả năng quản lý cụm. | Tổ chức tự bố trí nhiều API server, etcd đạt quorum, endpoint cân bằng tải và quy trình khôi phục. |
| **Được quản lý** | Mức HA và phạm vi triển khai control plane phụ thuộc dịch vụ/gói/địa điểm; khách hàng thường không điều khiển topology bên trong. | Nhà cung cấp chịu trách nhiệm phần HA của control plane theo cam kết dịch vụ; khách hàng vẫn chịu trách nhiệm tính sẵn sàng của node, ứng dụng và dữ liệu trong phạm vi đã chọn. |

**Điểm cần nhớ:** *managed* trả lời câu hỏi **ai vận hành**, còn *HA* trả lời câu hỏi **hệ thống chịu lỗi đến đâu**. Không dùng hai từ này thay thế cho nhau. Một control plane HA cũng **không tự động** làm cho ứng dụng HA.

## 2. Các thành phần phải hiểu trước khi so sánh

| Thành phần | Vai trò | Khi thành phần gặp sự cố |
|---|---|---|
| `kube-apiserver` | Cổng truy cập API cho `kubectl`, kubelet, controller và hệ thống tích hợp. | Người dùng và controller có thể không đọc/ghi được trạng thái cụm; Pod đang chạy không tự nhiên biến mất. |
| `etcd` | Kho key-value nhất quán lưu trạng thái Kubernetes. | Không đạt quorum thì control plane không thể tin cậy thực hiện phần lớn thao tác ghi trạng thái. |
| `kube-scheduler` | Chọn node thích hợp cho Pod chưa được gán node. | Pod mới có thể ở trạng thái `Pending` dù Pod cũ còn chạy. |
| `kube-controller-manager` | Chạy các vòng đối soát, ví dụ ReplicaSet và Node controller. | Việc khôi phục số replica, phản ứng với node lỗi hoặc thay đổi tài nguyên có thể bị chậm/ngừng. |
| `kubelet` trên worker | Duy trì vòng đời container/Pod trên node, báo trạng thái lên API server. | Workload của node đó có thể bị gián đoạn; khả năng tái tạo trên node khác phụ thuộc control plane và năng lực cụm. |
| CNI, cơ chế chuyển tiếp Service, DNS, CSI | Kết nối Pod/Service, phân giải tên và cấp lưu trữ. | Control plane khỏe vẫn không đảm bảo kết nối, DNS hoặc dữ liệu của ứng dụng khỏe. |

Kubernetes vận hành theo **trạng thái mong muốn**: ta khai báo, controller quan sát và đưa trạng thái thực tế tiệm cận mong muốn. Nếu control plane tạm mất kết nối, các container đang chạy **thường** tiếp tục hoạt động trên worker còn khỏe; tuy nhiên lập lịch Pod mới, tự phục hồi trên node khác, thay đổi cấu hình và autoscaling phụ thuộc API/controller có thể gián đoạn. Vì thế không thể dùng mỗi chỉ số “Pod hiện còn phục vụ request” để kết luận control plane HA.

## 3. Cụm Kubernetes tự quản (*self-managed*)

Đội vận hành tự cài đặt và quản lý Kubernetes trên máy vật lý, máy ảo hoặc hạ tầng cloud. Có thể dùng `kubeadm` cùng công cụ tự động hóa, nhưng công cụ cài đặt **không** biến cụm thành dịch vụ được quản lý.

Các trách nhiệm điển hình gồm:

- Thiết kế hạ tầng, mạng, DNS, chứng chỉ TLS và endpoint API ổn định.
- Cài và nâng cấp `kube-apiserver`, `etcd`, controller manager, scheduler, kubelet; theo dõi tương thích phiên bản.
- Thiết lập và giám sát quorum của etcd; **sao lưu snapshot, bảo vệ khóa/chứng chỉ và diễn tập khôi phục**.
- Bố trí load balancer và health check cho API server; tránh biến load balancer thành điểm lỗi đơn (*single point of failure*).
- Cài, cấu hình và vá CNI, DNS, ingress, CSI, hệ thống giám sát, phân quyền RBAC và chính sách bảo mật.
- Bảo đảm đủ worker nodes, tài nguyên dự phòng, phân tán workload, quy trình ứng cứu sự cố 24/7 nếu có yêu cầu sản xuất.

**Điểm mạnh:** chủ động kiến trúc, phiên bản và các thành phần; phù hợp môi trường on-premises, edge, yêu cầu mạng/tuân thủ đặc thù hoặc cần tùy biến sâu. **Đánh đổi:** chi phí nhân sự, quy trình nâng cấp, sao lưu/khôi phục và trách nhiệm trực sự cố cao hơn. Việc tự quản chỉ hợp lý khi có năng lực vận hành tương ứng.

Một cụm một control-plane node có thể đủ để học tập hoặc thử nghiệm; không nên xem đó là thiết kế chịu lỗi cho hệ thống cần hoạt động liên tục.

## 4. Kubernetes được quản lý (*managed Kubernetes*)

Ở các dịch vụ như **Amazon EKS**, **Google Kubernetes Engine (GKE)** và **Azure Kubernetes Service (AKS)**, nhà cung cấp vận hành một phần hạ tầng Kubernetes, điển hình là control plane và kho trạng thái phục vụ nó. Chi tiết về topology, phiên bản được hỗ trợ, thời điểm nâng cấp, mức HA, SLA, chi phí và quyền truy cập **khác nhau giữa các dịch vụ/gói/region**; phải đọc tài liệu chính thức của dịch vụ đang chọn.

### Ranh giới trách nhiệm

| Hạng mục | Cụm tự quản | Dịch vụ được quản lý (mô hình thường gặp) |
|---|---|---|
| Control plane/API server | Đội vận hành cài đặt, nâng cấp, vá lỗi, giám sát HA. | Nhà cung cấp vận hành hạ tầng control plane; khách hàng cấu hình các tùy chọn được hỗ trợ, quyền truy cập và lịch nâng cấp trong phạm vi dịch vụ. |
| etcd, quorum và hạ tầng lưu trạng thái của control plane | Đội vận hành chịu trách nhiệm HA, snapshot, mã hóa và khôi phục. | Nhà cung cấp vận hành nội bộ; cơ chế sao lưu/khôi phục và khả năng khách hàng truy cập khác nhau theo sản phẩm. |
| Worker nodes và hệ điều hành | Đội vận hành quản lý. | Khách hàng vẫn có thể quản lý node pool/VM; chế độ node tự quản, node được quản lý hoặc serverless/autopilot chia trách nhiệm khác nhau. |
| CNI, ingress, DNS, CSI, networking | Đội vận hành lựa chọn và tích hợp. | Có tích hợp mặc định hoặc add-on được hỗ trợ, nhưng khách hàng vẫn phải cấu hình mạng, kiểm soát truy cập, quota, lưu trữ và các add-on thuộc phần mình quản lý. |
| RBAC, tài khoản dịch vụ, cấu hình ứng dụng và Secret | Đội vận hành/nhóm ứng dụng chịu trách nhiệm. | Đội vận hành/nhóm ứng dụng vẫn chịu trách nhiệm cấu hình và quyền trong cụm; nhà cung cấp chỉ đảm nhận lớp được nêu rõ trong mô hình chia sẻ trách nhiệm. |
| Khả dụng của ứng dụng, dữ liệu nghiệp vụ, triển khai/rollback | Đội vận hành/nhóm ứng dụng chịu trách nhiệm. | Đội vận hành/nhóm ứng dụng **vẫn** chịu trách nhiệm. |

Ví dụ, chọn một dịch vụ managed có control plane nhiều AZ **không** bảo đảm Deployment một replica sẽ tồn tại sau khi worker chứa replica đó hỏng. Nếu dùng PersistentVolume gắn với một AZ, cách phục hồi dữ liệu còn phụ thuộc loại lưu trữ và topology của CSI. Dịch vụ managed giúp giảm khối lượng vận hành control plane, không thay thế thiết kế chịu lỗi ở lớp ứng dụng.

## 5. Control plane sẵn sàng cao hoạt động thế nào?

Một kiến trúc HA loại bỏ các điểm lỗi đơn trong **đường đi nhận và lưu thay đổi trạng thái**. Thông thường cần:

1. **Nhiều API server** chạy trên các node hoặc miền lỗi khác nhau. API server về bản chất có thể nhân bản phía sau một endpoint ổn định.
2. **Load balancer/API endpoint** chuyển request đến API server còn khỏe; bản thân endpoint, DNS, mạng và load balancer cũng phải có phương án HA.
3. **etcd có quorum**, lưu dữ liệu bền vững, trao đổi mạng ổn định và có kế hoạch snapshot/restore.
4. **Scheduler và controller manager có cơ chế leader election** khi chạy nhiều bản, để khi bản đang lãnh đạo lỗi, một bản khác tiếp quản.
5. **Các miền lỗi độc lập**, ví dụ nhiều AZ với nguồn điện, mạng hoặc node tách biệt; đồng thời dự trù tài nguyên để hệ thống còn hoạt động khi mất một miền lỗi.

### 5.1 Hai topology phổ biến ở cụm tự quản

| Mô hình | Bố trí | Ưu điểm | Đánh đổi |
|---|---|---|---|
| **Stacked etcd** | Mỗi control-plane node thường có một thành viên etcd cục bộ; API server và các thành phần control plane chạy cùng node. | Gọn, ít máy, thường là đường triển khai HA dễ bắt đầu với `kubeadm`. | Lỗi một control-plane node cũng làm mất đồng thời một API server **và** một thành viên etcd; CPU/I/O cùng chia tài nguyên. |
| **External etcd** | Các thành viên etcd chạy trên nhóm máy riêng, tách khỏi những node chạy API server/scheduler/controller. | Tách vòng đời và tài nguyên của etcd; có thể đặt chính sách vận hành riêng cho kho trạng thái. | Nhiều máy, mạng, chứng chỉ và thành phần cần vận hành hơn; phải giữ HA cho **cả hai** nhóm. |

Sơ đồ dưới là ví dụ **stacked etcd gồm ba control-plane node phân tán qua ba AZ**. Các đường giữa các thành viên etcd biểu diễn liên lạc đồng thuận; sơ đồ giản lược và không thể hiện worker nodes, scheduler, controller manager, TLS hoặc cơ chế HA bên trong load balancer.

```mermaid
flowchart TB
    Client["kubectl / controllers / kubelets"] --> LB["API endpoint + load balancer HA"]
    subgraph AZ1["AZ 1"]
        API1["API server 1"] --> E1[("etcd 1")]
    end
    subgraph AZ2["AZ 2"]
        API2["API server 2"] --> E2[("etcd 2")]
    end
    subgraph AZ3["AZ 3"]
        API3["API server 3"] --> E3[("etcd 3")]
    end
    LB --> API1
    LB --> API2
    LB --> API3
    E1 <--> E2
    E2 <--> E3
    E1 <--> E3
```

Trong topology external etcd, đặt `etcd 1/2/3` trên **ba máy riêng**; các API server truy cập cụm etcd qua các endpoint được cấu hình và bảo vệ TLS. Chỉ việc tạo ba API server chưa đủ nếu cả ba vẫn phụ thuộc vào **một** etcd, một load balancer hoặc một nguồn điện.

### 5.2 Quorum của etcd và giới hạn chịu lỗi

etcd dùng đồng thuận Raft. Đa số thành viên bỏ phiếu (*voting members*) phải còn liên lạc để cụm tiếp tục cam kết thay đổi một cách nhất quán:

\[
\operatorname{quorum}(n)=\left\lfloor\frac{n}{2}\right\rfloor+1
\]

| Số thành viên có quyền bỏ phiếu `n` | Quorum | Số thành viên có thể hỏng mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Vì vậy **ba thành viên** là lựa chọn phổ biến cho HA cơ bản. Tăng từ một lên **hai** thành viên etcd không tạo khả năng chịu mất một thành viên; tăng từ ba lên bốn cũng không tăng số lỗi chịu được. Năm thành viên có thể chịu hai lỗi nhưng tăng chi phí, độ phức tạp và lưu lượng đồng thuận. Không chọn số thành viên chỉ theo số API server; đó là hai nhóm năng lực khác nhau.

**Quorum phụ thuộc miền lỗi, không chỉ số máy.** Với ba thành viên nhưng hai thành viên cùng một AZ, khi AZ đó mất, chỉ còn `1/3`, không đạt quorum. Phân bố một thành viên mỗi AZ cho phép chịu mất một AZ nếu hai AZ còn lại kết nối được với nhau. Việc mất kết nối mạng chia cụm cũng có thể làm mất quorum ở một phía dù máy chưa hỏng.

**Quorum không phải bản sao lưu.** Nó giúp tiếp tục vận hành khi đủ thành viên khỏe; thao tác xóa dữ liệu nhầm, hỏng logic, lỗi bảo mật hoặc mất toàn bộ cụm vẫn đòi hỏi snapshot đáng tin cậy và kế hoạch khôi phục đã được kiểm thử.

### 5.3 Control plane HA khác với workload HA và DR

| Mục tiêu | Cơ chế tiêu biểu | Điều cơ chế đó **chưa** giải quyết |
|---|---|---|
| **Control plane HA** | API server nhân bản, endpoint cân bằng tải, etcd quorum, leader election, nhiều miền lỗi. | Pod một replica, thiếu năng lực worker, gián đoạn dữ liệu ứng dụng. |
| **Workload HA** | Nhiều replica, trải node/AZ, Service/Ingress, readiness probe, PodDisruptionBudget, đủ tài nguyên thay thế. | Mất toàn bộ trạng thái etcd hoặc mất khả năng quản lý cụm lâu dài. |
| **Data HA** | Lưu trữ có khả năng sao chép/khôi phục theo yêu cầu, bảo đảm tính nhất quán của dữ liệu và topology phù hợp. | Không nhất thiết có backup lịch sử, phục hồi sau xóa nhầm hoặc DR qua region. |
| **Disaster recovery (DR)** | Backup ngoài miền lỗi, hạ tầng thay thế, kế hoạch phục hồi theo RPO/RTO và diễn tập định kỳ. | Không đồng nghĩa tự động chuyển đổi tức thời hoặc không mất dữ liệu. |

**RPO** là mức dữ liệu có thể chấp nhận mất tính theo thời gian; **RTO** là thời gian mục tiêu để phục hồi dịch vụ. Một cụm trải nhiều AZ trong **cùng region** chưa tương đương kiến trúc DR nhiều region. Đặc biệt, PVC của ứng dụng cần được xét theo giới hạn vùng của storage class, cơ chế replica và khả năng attach lại volume.

## 6. Phân tích các kịch bản lỗi

Giả sử cụm tự quản dùng ba control-plane node, mỗi node có một thành viên etcd, ba node nằm ở ba AZ, endpoint API có HA và có worker nodes đủ dự phòng.

| Sự kiện | Điều có thể xảy ra | Điều kiện để duy trì hoạt động |
|---|---|---|
| Một API server không còn đáp ứng nhưng etcd vẫn đủ quorum | Load balancer có thể chuyển kết nối đến API server khác. | Health check đúng, endpoint/LB khỏe, các API server khác hoạt động. |
| Một control-plane node mất hoàn toàn | Mất một API server và một etcd member; hai etcd còn lại là `2/3` nên còn quorum. | Hai AZ còn lại kết nối được với nhau; cấu hình LB loại node lỗi. |
| Mất một AZ với một etcd member | Còn hai thành viên etcd, vẫn có thể điều phối qua control plane còn lại. | Không đặt phụ thuộc chung trong AZ hỏng; còn tài nguyên và mạng ở hai AZ kia. |
| Mất kết nối giữa các nhóm etcd | Nhóm không đạt đa số không thể cam kết ghi. | Phải phục hồi mạng/quorum theo quy trình; tránh “chữa” bằng cách khởi tạo một cụm etcd mới độc lập rồi gây phân nhánh dữ liệu. |
| Load balancer/endpoint API duy nhất hỏng | Client không tới được API dù các control-plane node còn khỏe. | Endpoint/LB và DNS có HA, có giám sát độc lập. |
| Một worker node hỏng | Pod trên node đó có thể gián đoạn; controller có thể tạo Pod thay thế. | Control plane hoạt động, còn node nhận được Pod, dữ liệu và chính sách scheduling cho phép. |
| Tất cả worker trong một AZ hỏng | Ứng dụng có thể giảm công suất hoặc gián đoạn dù control plane còn tốt. | Replica trải AZ, dự phòng tài nguyên, định tuyến và storage hỗ trợ khôi phục. |

Đối với dịch vụ managed, khách hàng thường không thấy các Pod control plane hoặc trạng thái etcd nội bộ, nên phải dùng **chỉ số sức khỏe/độ khả dụng do nhà cung cấp công bố** thay cho giả định rằng có đúng ba master hay đúng ba etcd member.

## 7. Ví dụ quyết định kiến trúc

### Tình huống A — Môi trường học, sandbox hoặc CI tạm thời

Một nhóm cần triển khai Pod, Deployment, Service, thử scheduling và quan sát trạng thái mong muốn. Có thể chọn cụm tự quản nhỏ hoặc cụm cục bộ một control plane để hiểu cơ chế; chấp nhận gián đoạn và tái tạo lại dữ liệu môi trường thử nghiệm khi cần. Không dùng topology này làm bằng chứng sẵn sàng cao cho production.

### Tình huống B — Ứng dụng thương mại chạy trên cloud, đội vận hành gọn

Yêu cầu là triển khai định kỳ, tự mở rộng worker/workload, có cơ chế cập nhật và khôi phục ứng dụng. Dịch vụ Kubernetes được quản lý thường là ứng viên phù hợp **nếu** phạm vi trách nhiệm, mức HA control plane, chi phí, giới hạn mạng, SLA và region đáp ứng yêu cầu. Thiết kế vẫn cần node pool nhiều AZ, nhiều replica, health probe, ngân sách dự phòng, chính sách gián đoạn, giám sát và phương án backup dữ liệu.

Chẳng hạn, ứng dụng `checkout` có ba replica, phân tán qua các AZ sẵn có. Đoạn cấu hình **minh họa phần scheduling và gián đoạn của workload**, không cấu hình HA cho control plane và cần điều chỉnh theo label node, số AZ thực tế, tài nguyên và phiên bản cụm:

```yaml
# Trích đoạn spec.template.spec của một Deployment có label app: checkout
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout

---
# Tài nguyên PDB riêng cho Deployment checkout
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
```

`topologySpreadConstraints` hướng scheduler cân bằng Pod giữa các miền có nhãn zone; nó không sinh thêm node hoặc AZ và không bảo đảm đủ ba miền nếu môi trường không có. `PodDisruptionBudget` giới hạn **gián đoạn tự nguyện** như drain node; nó **không ngăn** mất Pod do node/AZ hỏng đột ngột. Muốn mô hình này hiệu quả còn cần readiness probe, tài nguyên phù hợp và kiểm tra ứng dụng/volume có thể hoạt động sau khi mất một AZ.

### Tình huống C — Nền tảng on-premises hoặc yêu cầu kiểm soát sâu

Đội nền tảng có năng lực quản trị Linux, networking, chứng chỉ, etcd, backup/restore và trực sự cố. Có thể chọn self-managed HA, ví dụ **ba control-plane node trải qua ba miền lỗi**, stacked etcd và API load balancer có HA; cân nhắc external etcd khi có lý do rõ ràng về vận hành/tách tài nguyên. Kế hoạch triển khai phải tính cả tình huống mất quorum, khôi phục chứng chỉ và backup; chưa có những khả năng đó thì “ba control-plane node” vẫn chưa đủ để công bố mức sẵn sàng mong muốn.

### Bảng chọn nhanh theo ràng buộc

| Câu hỏi | Khi nghiêng về tự quản | Khi nghiêng về managed |
|---|---|---|
| Hạ tầng phải chạy ở đâu? | On-prem/edge hoặc nền tảng mà dịch vụ managed không đáp ứng. | Cloud/region có dịch vụ đáp ứng yêu cầu mạng và tuân thủ. |
| Có đội chuyên trực control plane, etcd và nâng cấp? | Có năng lực, runbook và diễn tập. | Muốn giao phần vận hành control plane cho nhà cung cấp. |
| Cần tùy chỉnh đến mức nào? | Phải kiểm soát sâu topology hoặc thành phần nội bộ. | Chấp nhận các API và tùy chọn nhà cung cấp hỗ trợ. |
| Đánh đổi tổng chi phí? | Tính VM/máy, LB, storage, vận hành và trực sự cố. | Tính phí control plane, node, network, storage, add-on và phần trách nhiệm còn lại. |
| Yêu cầu khôi phục và mức chịu lỗi? | Có thể thiết kế và tự chứng minh qua thử nghiệm. | Kiểm tra cụ thể SLA/HA của nhà cung cấp **và** tự kiểm chứng HA workload/dữ liệu. |

Không thể kết luận “managed luôn rẻ hơn” hoặc “self-managed luôn mạnh hơn”: điều đó phụ thuộc quy mô, nhân sự, ràng buộc kiến trúc và mục tiêu RTO/RPO.

## 8. Kiểm tra thực tế và vận hành an toàn

Các lệnh dưới đây chỉ **đọc trạng thái**. Chạy bằng context có quyền phù hợp và kiểm tra `kubectl config current-context` trước khi thao tác trên môi trường quan trọng:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get --raw='/readyz?verbose'
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get storageclass
```

Đọc kết quả đúng phạm vi:

- `cluster-info` và `/readyz` giúp kiểm tra endpoint/API server **đang truy cập**, nhưng một kết quả thành công **không chứng minh** có nhiều API server hoặc load balancer HA.
- `get nodes` cho biết các node Kubernetes hiển thị qua API; ở nhiều dịch vụ managed, máy control plane **không xuất hiện** trong danh sách này. Trên cụm tự quản, muốn xác minh topology còn phải kiểm tra hạ tầng LB, các node control plane và thành viên etcd bằng công cụ quản trị tương ứng.
- `get pods -A` cho biết Pod đang được lập lịch ở đâu, nhưng muốn xác thực cân bằng theo AZ phải đối chiếu label zone của node, replica, yêu cầu scheduling và trạng thái của chính ứng dụng.
- `get pdb -A` chỉ là một phần của kiểm soát gián đoạn tự nguyện; `get storageclass` chỉ cho thấy cấu hình lớp lưu trữ, không chứng minh dữ liệu đã được sao lưu hoặc có thể khôi phục liên AZ.

**Checklist vận hành production:**

1. **Khả dụng của đường API:** endpoint ổn định, TLS hợp lệ, health check và LB không có điểm lỗi đơn; giám sát lỗi, độ trễ và tỷ lệ request thành công.
2. **Sức khỏe trạng thái:** ở self-managed, theo dõi etcd member, quorum, dung lượng, độ trễ đĩa và mạng; có snapshot bảo vệ ngoài miền lỗi, kiểm chứng phục hồi định kỳ. Với managed, đối chiếu cơ chế này theo tài liệu/metric nhà cung cấp.
3. **Nâng cấp an toàn:** kiểm tra tương thích phiên bản, backup trước thay đổi lớn và nâng cấp tuần tự theo hướng dẫn; không đồng thời hạ đủ thành viên khiến etcd mất quorum.
4. **Khả dụng của ứng dụng:** có replica trên nhiều node/AZ, readiness/liveness phù hợp, PDB cho bảo trì chủ động, tài nguyên dự phòng và kiểm chứng hành vi với PVC.
5. **Khôi phục:** xác định RTO/RPO, người trực, điểm khôi phục dữ liệu và thực hành phương án mất node/AZ bằng môi trường kiểm thử được phép. Không thử phá quorum, tắt node hoặc xóa tài nguyên trên production chỉ để “xem có HA không”.

## 9. Câu hỏi tự kiểm tra

1. Một cụm có **ba API server** cùng truy cập **một etcd đơn lẻ** có được coi là control plane HA hoàn chỉnh không? Vì sao?
2. etcd có ba voting members trải trên ba AZ. Mất một AZ thì còn quorum bao nhiêu thành viên? Điều kiện nào khác vẫn có thể làm API không truy cập được?
3. Vì sao một cụm managed có control plane khỏe vẫn có thể ngừng phục vụ ứng dụng khi một worker node hỏng?
4. PDB giúp gì khi drain node? Nó có ngăn được việc AZ hỏng đột ngột không?
5. Với yêu cầu tiếp tục phục vụ sau khi mất một AZ và giới hạn RPO/RTO cụ thể, ngoài control plane HA bạn phải kiểm tra thêm những phần nào?

**Gợi ý đáp án:** (1) Chưa, etcd là điểm lỗi đơn. (2) Còn `2/3`, đủ quorum, nhưng endpoint/LB, mạng, tài nguyên có thể vẫn gây gián đoạn. (3) Ứng dụng có thể chỉ một replica, không còn node dự phòng hoặc volume không thể attach nơi khác. (4) Giới hạn gián đoạn *tự nguyện*, không bảo vệ trước lỗi đột ngột. (5) Worker capacity, trải replica/zone, networking/ingress, storage và backup, cơ chế chuyển đổi, thử nghiệm phục hồi, giám sát và vận hành.

## Kết luận

Khi thiết kế kiến trúc cụm, hãy ghi rõ **mô hình trách nhiệm** (tự quản hay managed), **mức chịu lỗi của control plane** (API endpoint, API server, etcd quorum, miền lỗi), và **mức chịu lỗi của workload cùng dữ liệu** (replica, scheduling, networking, storage, backup/DR). Chỉ khi cả ba lớp được thiết kế và kiểm chứng phù hợp với RTO/RPO thì tuyên bố “Kubernetes sẵn sàng cao” mới có ý nghĩa đối với dịch vụ đang vận hành.
