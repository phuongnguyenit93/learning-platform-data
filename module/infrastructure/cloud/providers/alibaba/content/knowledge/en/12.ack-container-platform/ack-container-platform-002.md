# Lựa chọn mô hình cluster ACK theo workload trên Alibaba Cloud

## 1. Bài toán: không phải ứng dụng container nào cũng cần cùng một loại cluster

Một doanh nghiệp chuyển nền tảng Orders lên Alibaba Cloud. Nhóm ứng dụng có ba loại công việc: REST API hoạt động liên tục với nhiều microservice; tác vụ xuất báo cáo chạy theo lịch, có giờ cao điểm; và hệ thống thu thập dữ liệu từ nhà máy cần xử lý gần thiết bị ngay cả khi kết nối về cloud gián đoạn. Nếu chọn một loại Kubernetes cluster cho tất cả, doanh nghiệp có thể phải tự quản lý quá nhiều node, không đáp ứng yêu cầu độ trễ tại edge, hoặc trả phí tài nguyên rỗi không cần thiết.

**Container Service for Kubernetes (ACK)** cung cấp các giải pháp Kubernetes do Alibaba Cloud quản lý ở những mức độ khác nhau. Ngoài ACK managed cluster, hệ sinh thái còn có **Container Compute Service (ACS)** dành cho Kubernetes serverless, **ACK Edge** dành cho cloud–edge và **ACK One** dành cho quản trị đa cluster. Một số mô hình lịch sử như ACK Dedicated hoặc ACK Serverless cluster có **hạn chế tạo mới**; phải hiểu trạng thái sản phẩm trước khi lập kiến trúc năm 2026.

Trong chương **Nền tảng container ACK** của module **CLOUD_PROVIDERS_ALIBABA**, bài này hướng dẫn ra quyết định dựa trên **đặc tính workload**, không dựa vào cảm giác “mô hình nào nhiều tính năng nhất”. Nội dung kết nối với kiến thức về ECS, VPC, RAM, OSS, RDS, NAS, mạng, bảo mật, mở rộng, quan sát và chi phí của toàn bộ hành trình học Alibaba Cloud.

### Mục tiêu sau bài

Người học có thể:

1. Phân biệt **control plane**, **worker node**, **Pod**, **node pool** và trách nhiệm của khách hàng ở từng mô hình.
2. Chọn giữa **ACK managed Pro**, **ACK managed Basic**, **ACK managed Pro Auto Mode**, **ACS cluster**, **ACK Edge** và **ACK One** theo yêu cầu nghiệp vụ.
3. Giải thích tại sao **ACK Dedicated** và **ACK Serverless** không phải lựa chọn tạo mới mặc định trong năm 2026.
4. Lập ma trận quyết định theo quy mô, thời gian chạy, khả năng tùy biến host, HA, lưu trữ, networking, security, đội vận hành và chi phí.
5. Thiết kế đường vào ứng dụng qua ALB, networking VPC, các node pool đa AZ, autoscaling và storage.
6. Phân biệt **mô hình cluster** với **mô hình tính toán của Pod**: ECS node, virtual node và serverless compute.
7. Tạo bản thiết kế lab, triển khai một Deployment Kubernetes và kiểm tra quy tắc placement, capacity, quyền và rollback.

## 2. Ba lớp quyết định trước khi chọn sản phẩm

Kubernetes có các thành phần nền tảng:

```text
Developer / CI/CD / kubectl
            |
            v
Kubernetes API Server + Scheduler + Controllers + etcd
              (Control plane)
            |
            v
       Worker capacity
  +---------+--------------+
  |                        |
ECS / node pools       Serverless compute
  |                        |
Pods / Services        Pods / Jobs
            |
          VPC / ALB / CSI
            |
      RDS / OSS / NAS / logs
```

**Lớp 1 – Ai vận hành control plane?** Với ACK managed, Alibaba Cloud quản lý các thành phần control plane. Với ACK Dedicated cũ, khách hàng chịu trách nhiệm control plane. Với ACS, control plane và node compute được dịch vụ serverless quản lý theo mô hình riêng.

**Lớp 2 – Pod chạy trên đâu?** Một ACK managed Pro cluster có thể dùng **ECS node pools**, node pools được quản lý tự động, và những khả năng co giãn qua virtual nodes/serverless compute khi dịch vụ hỗ trợ. Đây là lựa chọn **compute của workload**, không nhất thiết là loại cluster mới.

**Lớp 3 – Cluster nằm ở đâu và phục vụ gì?** Ứng dụng tập trung trong một Region, hạ tầng nhà máy/edge, hay nhiều cluster trên Alibaba Cloud và cloud khác dẫn tới ACK managed, ACK Edge hoặc ACK One.

### 2.1. Các thuật ngữ cần thống nhất

| Thuật ngữ | Nghĩa trong quyết định kiến trúc |
| --- | --- |
| **Cluster** | Hệ Kubernetes với API và miền điều phối workload |
| **Control plane** | API Server, scheduler, controllers và kho trạng thái etcd |
| **Worker node** | Máy chạy kubelet/container runtime và các Pod |
| **Node pool** | Nhóm node có cùng chính sách instance type, OS, vSwitch, autoscaling và vận hành |
| **Pod** | Đơn vị triển khai gồm một hoặc nhiều container chia sẻ network/storage theo định nghĩa Kubernetes |
| **Deployment** | Quản lý số bản sao và rolling rollout của Pods |
| **Job/CronJob** | Tác vụ kết thúc hoặc chạy theo lịch trong Kubernetes |
| **Service/Ingress** | Khám phá dịch vụ, định tuyến và đưa ứng dụng ra ngoài |
| **HPA/cluster autoscaling** | Tăng giảm số Pod / năng lực node theo chính sách và metric |
| **ECI/ACS compute** | Năng lực chạy container không phải tự vận hành ECS host theo tính năng dịch vụ |

**Lưu ý:** Kubernetes API và hệ sinh thái add-on có thể tương thích ở nhiều loại cluster, nhưng **không có nghĩa mọi loại node, DaemonSet, hostPath, privileged container hoặc CNI plugin đều khả dụng trên tất cả mô hình serverless**.

## 3. Bản đồ các mô hình liên quan trong năm 2026

Theo tài liệu Alibaba Cloud cập nhật đến tháng 11/2026:

| Mô hình | Mô tả ngắn | Trạng thái / đối tượng chính |
| --- | --- | --- |
| **ACK managed Basic** | Alibaba Cloud quản lý control plane; mức cơ bản cho cluster nhỏ | Dev/test và workload nhẹ, ít yêu cầu SLA nâng cao |
| **ACK managed Pro** | Managed control plane với năng lực HA, bảo mật, quy mô và SLA dành cho doanh nghiệp | **Lựa chọn chuẩn cho Production** khi cần node ECS hoặc tích hợp Kubernetes đầy đủ |
| **ACK managed Pro – Auto Mode** | Pro cluster bật tự quản trị node lifecycle, scale node, core add-ons và upgrade theo chính sách | Production muốn giảm vận hành node, ứng dụng tương thích ContainerOS |
| **Container Compute Service (ACS)** | Kubernetes serverless: không cần thiết kế/vận hành node hoặc control plane | **Lựa chọn tạo mới** cho workload Kubernetes theo nhu cầu và team nhỏ |
| **ACK Serverless cluster (ASK/legacy)** | Kubernetes dùng serverless capacity, không phải quản lý node | **Người dùng mới chưa từng tạo ACK Serverless không được tạo cluster mới từ 17/02/2025** |
| **ACK Edge** | Quản lý cloud node và edge/on-prem node trong mô hình cloud–edge | Nhà máy, chi nhánh, IoT, thiết bị gần người dùng, weak network |
| **ACK One** | Quản trị/tổ chức nhiều cluster hiện có qua registered clusters, Fleet hoặc workflow | Hybrid cloud, multi-region, multi-cluster; **không phải lựa chọn thay thế trực tiếp cho một worker pool** |
| **ACK Dedicated (legacy)** | Khách hàng quản lý control plane và worker | **Ngừng tạo mới từ 21/08/2024**, ngoại lệ một số tình huống CloudBox; duy trì/migrate cluster cũ |
| **ACK Lingjun** | Kubernetes trên hạ tầng Intelligent Computing LINGJUN | AI/GPU quy mô chuyên biệt, phải đánh giá dịch vụ và Region hỗ trợ |

Hai điểm tránh nhầm:

- **ACK Pro** là edition của **ACK managed cluster**; **Auto Mode** là cách quản lý node và thành phần trong ACK Pro, không phải một cluster type tách rời về control plane.
- **ACS cluster** là sản phẩm Kubernetes serverless kế tiếp ACK Serverless cho **người dùng tạo mới**; **ECI trực tiếp** là cách chạy container group không cần Kubernetes, không nên gọi là một cluster ACK.

### 3.1. Những thông báo sản phẩm tác động tới dự án mới

**ACK Dedicated:** Alibaba Cloud thông báo dừng tạo cluster Dedicated mới từ ngày **21/08/2024**, ngoại trừ điều kiện CloudBox được tài liệu chính thức nêu. Nếu đang có Dedicated, cần lập kế hoạch duy trì hoặc hot migration sang ACK managed Pro; không chọn Dedicated như phương án greenfield thông thường.

**ACK Serverless:** từ ngày **17/02/2025**, tài khoản chưa từng tạo ACK Serverless cluster không thể dùng giao diện tạo cluster mới. Tài khoản đã có lịch sử sử dụng có thể tiếp tục hoạt động và tạo theo quota được hỗ trợ. Khách hàng mới cần cân nhắc **ACS cluster** hoặc **serverless compute trong ACK managed Pro**.

Đây là các **ràng buộc khả dụng**, không chỉ nhận xét về chi phí. Hãy kiểm tra lại quyền tạo sản phẩm, Region và tài liệu thông báo ngay trước khi thực hiện dự án.

## 4. Bảng so sánh tổng thể cho kiến trúc sư

| Tiêu chí | ACK managed Basic | ACK managed Pro | ACK Pro Auto Mode | ACS cluster | ACK Edge |
| --- | --- | --- | --- | --- | --- |
| Control plane | Alibaba Cloud quản lý | Alibaba Cloud quản lý | Alibaba Cloud quản lý | ACS quản lý | Cloud-managed kết hợp edge-specific capabilities |
| Vận hành worker nodes | Khách hàng quản lý ECS nodes | Khách hàng quản lý hoặc dùng khả năng managed node pool | Tự động hóa vòng đời node theo chính sách | **Không vận hành ECS nodes** | Cloud node/edge node theo vị trí và chính sách |
| SLA/HA control plane | Mức Basic, không tương đương Pro | Enterprise/SLA nâng cao | Dựa trên Pro và Auto Mode | Theo cam kết sản phẩm ACS | Theo edition Edge Pro/Basic |
| Custom host/DaemonSet | Dùng được theo node và quyền | Dùng được theo node và quyền | DaemonSet được hỗ trợ; host OS bất biến có ràng buộc | **Không hỗ trợ DaemonSet/hostPath/hostNetwork/privileged containers** | Tùy loại node, phiên bản Edge và topology |
| Scaling | Pod và ECS nodes theo cấu hình | HPA, node pool autoscaling và khả năng bổ sung serverless | Intelligent managed node pool tự scale | Serverless pod scaling, không cần scale node | Tùy cloud/edge pool và kết nối |
| Workload phù hợp | Lab, test nhỏ | Microservices Production, stateful, AI và nền tảng chung | Microservices Production chuẩn hóa | Batch/online linh hoạt, ít node O&M | Low-latency edge, IoT, hybrid factory |
| Chi phí chính | Cloud resources | Cluster management fee + cloud resources | Phí Pro + resources; Auto Mode không tính phí chức năng riêng | Theo tài nguyên pod và dịch vụ cloud phụ trợ | Theo edition Edge + node/network/cloud resources |
| Độ khó vận hành | Thấp–trung bình | Trung bình–cao | Thấp hơn cho node, vẫn vận hành app/security | Thấp ở lớp host, vẫn cần quản trị workload | Cao do hạ tầng phân tán và liên kết edge |

Đây là **ma trận xu hướng thiết kế**, không phải toàn bộ bảng tính năng. Giá, hạn mức, node families, networking, GPU, security capabilities và vùng hỗ trợ phụ thuộc edition/Region/thời điểm.

### 4.1. Tại sao không chọn một giải pháp cho mọi hệ thống?

ACK Pro trên ECS node pool phù hợp khi một nền tảng có nhiều dịch vụ, có tải nền ổn định, cần kiểm soát node hoặc các add-on đặc thù. ACS phù hợp khi tải thay đổi nhanh và muốn trả theo pod, nhưng workload yêu cầu DaemonSet hay hostNetwork có thể không chạy theo cùng cách. Edge giải quyết yêu cầu **địa lý/độ trễ/mất kết nối**, không phải cách “mua Kubernetes rẻ hơn”.

## 5. Cây quyết định: bắt đầu từ workload

```mermaid
flowchart TD
    A["Workload container hóa"] --> B{"Compute nằm tại nhà máy / edge / on-prem?"}
    B -->|Có| E{"Cần vận hành Kubernetes cloud–edge và offline autonomy?"}
    E -->|Có| EDGE["ACK Edge"]
    E -->|Không| H["Xem hạ tầng tại chỗ; nếu nhiều cluster, dùng ACK One quản trị"]
    B -->|Không| C{"Cần Kubernetes APIs/Service/Deployment/Job?"}
    C -->|Không| X["ECI trực tiếp hoặc Function Compute (ngoài phạm vi cluster ACK)"]
    C -->|Có| D{"Muốn không quản lý worker nodes?"}
    D -->|Có| ACS["ACS cluster\nhoặc serverless compute trong ACK Pro"]
    D -->|Không| P{"Production cần SLA/quy mô/bảo mật nâng cao?"}
    P -->|Có| PRO["ACK managed Pro"]
    P -->|Không| BASIC["ACK managed Basic cho lab/test nhỏ"]
    PRO --> AM{"Muốn tự quản trị node và app tương thích Auto Mode?"}
    AM -->|Có| AUTO["ACK Pro + Auto Mode"]
    AM -->|Không| NODE["ACK Pro + ECS node pools"]
```

**Đọc sơ đồ theo thứ tự:** xác định nơi workload chạy, có cần Kubernetes hay không, sau đó chọn trách nhiệm vận hành và đặc tính node. Nếu tổ chức cần gom nhiều cluster trên nhiều cloud vào một console, cân nhắc **ACK One bên cạnh** cluster thực thi, không thay ACS/ACK Pro bằng ACK One rồi kỳ vọng tự có compute.

## 6. Khi nào chọn ACK managed Pro với ECS node pools?

### 6.1. Phù hợp với nền tảng ứng dụng doanh nghiệp

Một nền tảng Orders có nhiều API và worker luôn chạy, yêu cầu service mesh, security tools, quan sát sâu, tùy chỉnh node pool, chọn ECS instance families và triển khai đa AZ. **ACK managed Pro** phù hợp khi:

- Có đội SRE/Platform quản lý node và networking.
- Có load nền ổn định đủ cao để tận dụng ECS node pools.
- Cần add-on, DaemonSet, logging agent hoặc tính năng host mà serverless pod không hỗ trợ.
- Cần node GPU/instance type chuyên biệt, throughput và placement theo yêu cầu.
- Có chính sách bảo mật và SLO Production yêu cầu control plane SLA, cluster scaling và khả năng giám sát nâng cao.

Alibaba Cloud vận hành **control plane**, nhưng khách hàng vẫn chịu trách nhiệm **worker nodes/node pools**, hệ điều hành hoặc cấu hình node theo mô hình lựa chọn, Kubernetes RBAC, workload, image security, ingress, storage, backup và RDS.

### 6.2. Ví dụ kiến trúc ACK Pro

```mermaid
flowchart TB
    U["Người dùng"] --> DNS["Alibaba Cloud DNS"]
    DNS --> ALB["ALB Ingress / HTTPS"]
    subgraph R["Region R — ACK managed Pro"]
      CP["Managed control plane"]
      subgraph ZA["AZ A"]
        NA["ECS node pool A"]
        PA["Orders API Pods"]
        NA --> PA
      end
      subgraph ZB["AZ B"]
        NB["ECS node pool B"]
        PB["Orders API Pods"]
        NB --> PB
      end
      CP -. "Kubernetes reconciliation" .-> NA
      CP -. "Kubernetes reconciliation" .-> NB
      ALB --> PA
      ALB --> PB
    end
    PA --> DB["RDS HA / OSS / NAS"]
    PB --> DB
```

Sơ đồ mô tả **mục tiêu thiết kế**. ALB Ingress, các Pod ở hai AZ, quyền mạng, health check, database HA và ingress controller phải được triển khai thực tế; không tự xuất hiện chỉ vì chọn edition Pro.

### 6.3. Pro không đồng nghĩa HA cho mọi ứng dụng

Một cluster Pro có SLA control plane vẫn có thể mất dịch vụ nếu toàn bộ Pod được scheduler đặt vào **một AZ**, replica quá ít, backend dựa vào một database single-AZ hoặc thiếu subnet IP. Cần kết hợp node pool ở nhiều AZ, Pod topology spread/anti-affinity, PDB, readiness/liveness probes, autoscaling và dependency HA.

### 6.4. Cân nhắc Reserved Control Plane

ACK managed Pro còn có các mức reserved control plane như Pro XL/2XL/4XL theo tài liệu. Đây là lựa chọn khi cần năng lực API/control plane có thể dự đoán được ở quy mô lớn, không phải tài nguyên cần mua mặc định cho mọi microservice. Đánh giá số node/pod, tần suất API và quota, kiểm thử khối lượng điều phối trước khi chọn.

## 7. Khi nào ACK managed Basic đủ dùng?

**ACK managed Basic** là lựa chọn dành cho thử nghiệm, giáo dục hoặc workload nhỏ, ít yêu cầu về tính năng enterprise và mức cam kết như Pro. Có thể dùng khi một đội muốn học Kubernetes với ECS nodes, triển khai một vài Deployments và khám phá network/volume.

**Không nên chọn Basic cho Production có yêu cầu SLA cao** chỉ vì không có phí quản lý cluster Pro. Theo tài liệu phân loại ACK năm 2026, Basic có giới hạn quy mô nhỏ hơn Pro (ví dụ giới hạn số node mặc định) và không thể chỉ nâng quota như Pro trong mọi trường hợp.

Nếu lab tăng trưởng thành Production, cần lên kế hoạch **hot migration Basic → Pro** theo tính năng được hỗ trợ, kiểm tra version, add-on, API và chi phí trước khi chuyển. Đừng nghĩ đổi edition là tùy chọn không gián đoạn trong mọi cấu hình; luôn làm theo hướng dẫn migration và kiểm tra workload sau thay đổi.

## 8. ACK managed Pro Auto Mode: giảm vận hành node, vẫn tương thích Kubernetes

**Auto Mode** là tính năng **chỉ có trên ACK managed Pro**. Khi bật, Alibaba Cloud quản lý control plane, các thành phần chính và tự động hóa vòng đời node pool: chọn loại máy phù hợp, scale-out/in, nâng cấp OS/software và xử lý một số bản vá theo chính sách.

### 8.1. Những điểm khác biệt

| Vấn đề | ACK Pro node pools truyền thống | ACK Pro Auto Mode |
| --- | --- | --- |
| Chọn instance type | Platform team chủ động chọn nhiều loại | Hệ thống gợi ý/chọn trong phạm vi chính sách, vẫn có cấu hình kiểm soát |
| Scale node | Người dùng thiết kế scaling/autoscaling policies | Intelligent managed pool tự co giãn theo nhu cầu |
| Patch/OS lifecycle | Người dùng quản lý node theo chức năng/node pool | ACK quản lý nhiều tác vụ OS/node O&M |
| Host filesystem | Theo OS và quyền của node pool | **ContainerOS immutable root filesystem**, hạn chế tùy biến |
| DaemonSet | Theo khả năng của node | Auto Mode hỗ trợ DaemonSet |
| Local persistent data | Vẫn phải thiết kế cẩn thận | **Không dựa vào hostPath hay state trên node** do có thể thay node |
| Phí | Phí cluster Pro + ECS/cloud resources | Phí Pro + cloud resources; bật Auto Mode không thêm phí chức năng riêng |

Auto Mode phù hợp với microservices chuẩn hóa, stateless workloads và đội muốn giảm nhiệm vụ patch/reboot/node management. Tuy nhiên, workload cần chỉnh kernel module, SSH vào host để thay cấu hình, disk local cố định, một số instance type đặc thù hoặc sử dụng OS không tương thích ContainerOS cần đánh giá kỹ trước khi bật.

### 8.2. Trách nhiệm chung còn lại

Alibaba Cloud tự động hóa node **không chịu trách nhiệm viết readiness probe**, thiết kế application retry, backup database, cấu hình RAM/RBAC hay quyết định quyền truy cập dữ liệu. Để tránh lỗi khi node được drain bảo trì, ứng dụng phải có nhiều replicas, `preStop`, `terminationGracePeriodSeconds`, `PodDisruptionBudget` và dữ liệu persistent đặt ngoài node.

Một node pool Auto Mode có thể tự scale trong hạn mức; cần kiểm tra **ngưỡng max node**, quota ECS, loại instance được phép, vSwitch IP và cost alert. Không coi chế độ tự động là năng lực vô hạn.

## 9. ACS cluster: Kubernetes serverless cho dự án mới

**Container Compute Service (ACS)** là sản phẩm Kubernetes-compliant serverless của Alibaba Cloud, được giới thiệu như bước phát triển từ ACK Serverless. ACS quản lý control plane và năng lực tính toán Pod: người dùng triển khai Deployment, Job, CronJob hoặc StatefulSet theo tính năng hỗ trợ mà **không cần tự tạo node pools ECS**.

### 9.1. Phù hợp khi nào?

- Job/ETL/CI chạy theo lô với số Pod dao động lớn.
- API/worker nhiều thời điểm ít tải, muốn giảm năng lực rỗi và node O&M.
- Đội nhỏ muốn dùng `kubectl`, Helm, HPA, PVC, Service/Ingress nhưng không đủ người vận hành ECS nodes.
- Workload stateless hoặc persistent volumes có tích hợp storage phù hợp và được kiểm thử.

ACS hỗ trợ các **compute classes** và QoS classes cho CPU/GPU theo availability và Region; một số năng lực GPU có thể ở trạng thái preview/được mời tham gia. Cần xem loại Pod, quotas và pricing trước khi chọn cho AI inference hoặc batch lớn.

### 9.2. Những giới hạn kiến trúc phải kiểm tra

Theo tài liệu ACS năm 2026, ACS cluster **không hỗ trợ**:

- **DaemonSet**.
- `hostPath` và `hostNetwork` trong Pod manifest.
- **Privileged containers**.
- **NodePort Services** và session affinity theo các giới hạn sản phẩm.

Vì vậy một hệ thống đòi cài agent bằng DaemonSet, dùng host filesystem tùy ý, hoặc chương trình cần đặc quyền hệ thống có thể không chuyển nguyên xi sang ACS. Hãy thay bằng sidecar, log collection tích hợp, CSI volume hoặc đưa workload đó lên ACK Pro với ECS node pool khi phù hợp.

**Một cluster không có node tự quản lý vẫn phải được quản trị:** RAM/RBAC, NetworkPolicy theo CNI được hỗ trợ, quyền OSS/RDS, secrets, container images, requests/limits, Pod health, cost/quota, logging và backup vẫn là trách nhiệm người dùng.

### 9.3. Chi phí ACS

ACS sử dụng mô hình trả theo tài nguyên Pod được cấp (vCPU, memory, GPU/compute class và thời gian), theo chính sách sản phẩm; không có **cluster management fee** của ACS trong thông tin sản phẩm năm 2026. ECS node pools truyền thống lại phát sinh phí node từ khi máy hoạt động, kể cả khi container chưa dùng hết tài nguyên.

Tuy nhiên **serverless không mặc định rẻ hơn**: với tải nền ổn định và node được tận dụng hiệu quả, ACK Pro + ECS node pools có thể có chi phí tốt. Phải cộng ALB/EIP, OSS/NAS, RDS, log, traffic cross-AZ và phí quản trị của mô hình tương ứng.

## 10. ACK Serverless và ACK Dedicated: quản lý hệ thống có sẵn

### 10.1. ACK Serverless legacy

ACK Serverless cluster (còn gặp tên ASK trong tài liệu cũ) từng cho phép chạy Kubernetes Pods mà không tự quản lý worker nodes. Từ **17/02/2025**, tài khoản mới chưa từng tạo ACK Serverless không được tạo cluster mới; người dùng hiện hữu có thể tiếp tục theo quota.

Nếu tổ chức đang dùng:

1. Kiểm tra edition Basic/Pro, workload hiện tại, network và add-on hỗ trợ.
2. Phân loại những Pod không tương thích với các giới hạn serverless (như DaemonSet, hostPath).
3. Đánh giá ACS để xây cluster mới hoặc ACK Pro với serverless compute/node pool.
4. Lập kế hoạch migration, image/version, DNS/Ingress, PV data, RAM và rollback.
5. Không hủy cluster cũ trước khi ứng dụng và dữ liệu chạy ổn định ở đích.

### 10.2. ACK Dedicated legacy

ACK Dedicated yêu cầu khách hàng tự quản lý control plane (master/etcd) và worker nodes, nên tốn nhiều năng lực vận hành hơn ACK managed. **Không tạo mới theo chính sách sau 21/08/2024** ngoại trừ trường hợp được công bố. Với Dedicated hiện hữu, xem khả năng **hot migrate sang ACK managed Pro**, sao lưu cấu hình và đánh giá version, control plane capacity và ứng dụng.

Đừng đưa Dedicated vào shortlist cho dự án greenfield chỉ vì muốn quyền kiểm soát cao; hãy xem nhu cầu tùy chỉnh đó có thể giải quyết qua ACK Pro node pools, ACS, CloudBox hoặc sản phẩm chuyên dụng được hỗ trợ hay không.

## 11. ACK Edge: khi workload phải hoạt động gần thiết bị và nhà máy

**ACK Edge** là Kubernetes quản lý kết hợp cloud/edge. Cluster có control plane được cloud host, kết nối **cloud node pools** và **edge node pools** để chạy workload tại IDC, gateway hoặc địa điểm gần thiết bị. Mục tiêu chính là giảm độ trễ, tận dụng dữ liệu cục bộ và giữ ứng dụng edge vận hành khi mạng kết nối về cloud yếu hoặc gián đoạn.

```mermaid
flowchart LR
    CP["ACK Edge control plane (cloud)"] --> CN["Cloud node pool (ECS)"]
    CP --> EN1["Edge node pool: Factory A"]
    CP --> EN2["Edge node pool: Factory B"]
    EN1 --> IOT1["Cảm biến / camera A"]
    EN2 --> IOT2["Cảm biến / camera B"]
    CN --> DATA["Cloud analytics / OSS / RDS"]
```

**Ví dụ phù hợp:**

- Nhà máy cần phân tích hình ảnh tại chỗ để phản hồi trong vài chục mili giây.
- Kho hàng/chuỗi cửa hàng có edge gateway và đường Internet không ổn định.
- Hệ thống video hoặc IoT cần xử lý cục bộ, chỉ tổng hợp dữ liệu lên cloud.
- Doanh nghiệp muốn quản lý cả edge node và cloud node qua Kubernetes API.

### 11.1. Phải thiết kế vùng lỗi của edge

Nhiều địa điểm edge không có cùng chất lượng mạng/điện và tiêu chuẩn phần cứng. Cần thiết kế:

- **Edge autonomy:** workload tiếp tục chạy khi tạm mất kết nối control plane theo tính năng sản phẩm; không coi mọi thao tác quản trị sẽ khả dụng offline.
- **Edge unit/node pool:** cấu hình ứng dụng và traffic theo địa điểm; tránh một factory nhận request của factory khác khi mạng liên kết mất.
- **Network modes:** có thể kết nối qua public/private network, VPN hoặc đường chuyên dụng tùy topology; quản lý chứng chỉ và access control.
- **Data reconciliation:** có local buffering/checkpoints, đồng bộ event khi nối lại cloud, xử lý dữ liệu gửi trùng và thứ tự sự kiện.
- **Heterogeneous hardware:** CPU architecture, GPU/driver, OS, storage và version Kubernetes phù hợp.

Tài liệu Edge còn phân biệt **Pro và Basic** về quy mô/SLA và tính năng. ACK Edge không phải “ACK Pro mở rộng miễn phí ra nhiều AZ”; Edge có các ràng buộc riêng về networking, Ingress, autoscaling và một số security add-on.

## 12. ACK One: quản trị đa cluster và hybrid, không phải worker pool

**Distributed Cloud Container Platform for Kubernetes (ACK One)** quản lý nhiều Kubernetes clusters trên Alibaba Cloud, IDC và cloud thứ ba. Những hình thức chính:

| Mô hình ACK One | Đối tượng | Ví dụ |
| --- | --- | --- |
| **Registered clusters** | Gắn một cluster Kubernetes có sẵn vào hệ quản trị ACK | Đội Platform quản lý cluster on-prem và ở Alibaba Cloud |
| **Multi-cluster Fleet** | Phối hợp phân phối ứng dụng, giám sát và traffic trên nhiều cluster | Production chạy hai Region, chính sách phát hành tập trung |
| **Distributed Argo workflow clusters** | Chạy workflow Kubernetes theo khả năng dịch vụ | Data engineering phân phối nhiều job có phụ thuộc |

Ví dụ tổ chức đã có hai ACK Pro clusters tại hai Region và một cluster Kubernetes on-prem. Cần quản trị ứng dụng và policy tập trung; **ACK One bổ sung lớp điều phối**, còn mỗi cluster vẫn chịu trách nhiệm worker capacity, networking, storage và workload.

**Không hiểu nhầm:** một registered cluster không có nghĩa toàn bộ tính năng ACK hoặc SLB đều chạy trên mọi cụm ngoài Alibaba Cloud. Phải kiểm tra khả năng agent/network/plugin và giới hạn của từng mô hình registered cluster.

## 13. Chọn compute ở cấp Pod trong ACK Pro: ECS, virtual node hay phối hợp?

Giải pháp có thể là **một ACK Pro cluster với nhiều loại tài nguyên**, không cần tạo một cluster riêng cho mỗi loại workload.

### 13.1. ECS node pool

- Dùng ECS instance types phù hợp: general-purpose, compute optimized, memory optimized, GPU tùy Region.
- Có DaemonSet, host-level tooling và disk/network features theo các quyền/node configuration được hỗ trợ.
- Tiết kiệm với tải ổn định nếu tối ưu bin-packing và autoscaling.
- Đội Platform vẫn quản lý node lifecycle, container runtime, upgrade/patch và quota theo loại node pool.

### 13.2. Serverless/virtual compute trong ACK Pro

- Có thể tận dụng cơ chế **virtual node** và serverless compute được tích hợp theo khả năng và phiên bản ACK (ECI/ACS compute).
- Phù hợp đỉnh tải hoặc Jobs/CI cần burst capacity khi không muốn mở rộng ECS nodes cho mọi thời điểm.
- Khác biệt về Pod scheduling, storage, networking, security contexts, pod-to-node interaction và tính phí phải được kiểm tra theo adapter/service thực tế.
- **Không đồng nhất** mọi Kubernetes feature với ECS worker node, đặc biệt DaemonSet/hostPath và quyền privileged.

### 13.3. Mô hình hybrid trong một cluster

Ví dụ một nền tảng e-commerce:

```text
ACK managed Pro
   |
   +-- ECS node pool "web-stable" -> Orders API / auth (24/7)
   |
   +-- ECS node pool "data-stateful" -> cache/worker yêu cầu node features
   |
   +-- Serverless virtual capacity -> batch reports / CI burst
```

Đây là topology **minh họa**, cần xác minh khả năng sử dụng đồng thời ECI/ACS virtual compute với cụm và Kubernetes version cụ thể, quotas, selector/taint/toleration và chi phí. Khi tính năng không được hỗ trợ, chạy batch trên ACS cluster riêng và dùng queue/API để phối hợp.

## 14. Workload matrix: lựa chọn theo tình huống điển hình

| Workload | Đặc tính nổi bật | Điểm bắt đầu hợp lý | Vì sao |
| --- | --- | --- | --- |
| REST microservices Production 24/7 | Traffic tương đối ổn định, yêu cầu HA/observability | ACK managed Pro + ECS node pools | Hỗ trợ Kubernetes add-ons và tối ưu node utilization |
| REST microservices đội vận hành ít người | Stateless, chuẩn hóa, ít host customization | ACK Pro Auto Mode hoặc ACS | Giảm patch/node O&M |
| CSV/report batch đột biến | Chạy theo lịch, không lưu local state lâu dài | ACS Jobs/CronJobs hoặc serverless trong ACK Pro | Không giữ nhiều ECS idle |
| Lab học Kubernetes | Nhỏ, ít tải, không yêu cầu SLA Production | ACK managed Basic | Đủ học Service/Deployment/Ingress/PVC với chi phí được kiểm soát |
| Workload cần hostPath/DaemonSet | Agent host, logging/observability hoặc system integration | ACK Pro với ECS nodes hoặc Auto Mode nếu tương thích | ACS không hỗ trợ các host-level patterns này |
| AI inference/training GPU | GPU/driver, dữ liệu lớn, scheduling chuyên biệt | ACK Pro GPU pools, ACS GPU theo quyền hỗ trợ hoặc ACK Lingjun | Cần đánh giá GPU instance, dữ liệu và quota |
| IoT ở nhà máy, có khả năng mất mạng | Low-latency, local data, heterogeneous edge nodes | ACK Edge | Edge autonomy và cloud–edge management |
| Nhiều cluster đa Region/cloud | Central policy, fleet rollout, cross-cluster visibility | Các cluster phù hợp + ACK One | ACK One quản trị, không thay cluster thực thi |
| Ứng dụng cực đơn giản không cần Kubernetes | Một container/process độc lập | ECI trực tiếp hoặc Function Compute | Tránh chi phí và độ phức tạp Kubernetes không cần thiết |

**Bài học:** mô hình đúng là mô hình đáp ứng **yêu cầu khó nhất của workload** với tổng chi phí và gánh nặng vận hành chấp nhận được, không nhất thiết là model cung cấp nhiều tính năng nhất.

## 15. Thiết kế mạng và storage trước khi tạo cluster

Mô hình cluster chỉ là một phần; lựa chọn VPC/CNI và storage có thể khó đổi sau khi tạo.

### 15.1. VPC, vSwitch, Pod CIDR và Service CIDR

Ví dụ dành cho một ACK Pro cluster trong Region hỗ trợ hai AZ:

```text
VPC:                    10.42.0.0/16
AZ A - worker vSwitch:  10.42.0.0/24
AZ B - worker vSwitch:  10.42.1.0/24
AZ A - ingress:         10.42.20.0/24
AZ B - ingress:         10.42.21.0/24

Pod network:            theo CNI được chọn và phạm vi CIDR đã phê duyệt
Kubernetes Service CIDR: không chồng với VPC, on-prem và Pod CIDR
```

Các subnet chỉ là ví dụ. Khi dùng **Terway** (ENI/VPC networking) hay **Flannel** (overlay theo khả năng), cách cấp địa chỉ Pod, security policy, IP capacity và giới hạn route khác nhau. Không áp dụng máy móc một Pod CIDR cho mọi loại CNI, và không để Pod/Service CIDR chồng lấn với hệ thống hybrid.

**Quy tắc chọn trước:** cần Pod nhận IP VPC hay overlay? Có dùng NetworkPolicy hoặc workload high throughput không? Mỗi node/pod cần bao nhiêu IP/ENI? Có kết nối CEN/IDC không? CNI, VPC hoặc Service CIDR có thể rất khó thay đổi sau khi cluster tạo.

### 15.2. Ingress và DNS

Đối với REST API, hướng phổ biến là `orders.example.com` → DNS → **ALB Ingress** → Kubernetes Service → Pods. Health check, TLS, certificate, Security Group và điều phối backend cần cấu hình riêng. Với edge, ingress topology có thể khác vì ứng dụng cần traffic local tại từng site.

### 15.3. Stateful workloads

| Nhu cầu | Lựa chọn thường gặp | Phân tích |
| --- | --- | --- |
| App config nhỏ | ConfigMap/Secret theo chính sách Kubernetes | Secret phải có phân quyền và encryption phù hợp |
| Stateful app cần block disk | EBS/cloud disk qua CSI | AZ placement, PVC binding và snapshots |
| Nhiều Pod cùng đọc file | NAS qua CSI | NFS permissions, performance và data access |
| Image, tài liệu, output report | OSS qua API/SDK | IAM, lifecycle và object semantics |
| Database giao dịch | RDS/PolarDB phù hợp | Tách DB lifecycle khỏi Pod để giảm gánh nặng |

**Không mặc định dùng hostPath cho dữ liệu quan trọng.** Node có thể được scale-in/replaced; trong ACS/ACK Serverless, hostPath còn có thể không được hỗ trợ. Dùng PVC hoặc dịch vụ dữ liệu bền vững theo yêu cầu RPO/RTO.

## 16. Tính sẵn sàng cao, scaling và thay đổi cluster

### 16.1. Đừng đồng nhất cluster HA với app HA

Một ACK Pro cluster có control plane managed và SLA vẫn có thể không phục vụ được request nếu chỉ một Pod, một AZ, hoặc database single point of failure. Với một Deployment Production cần:

- Có replicas ở **ít nhất hai AZ** khi workload/Region cho phép.
- `readinessProbe` để chỉ gửi traffic đến Pod sẵn sàng; `livenessProbe` dành cho tình trạng process cần restart.
- `topologySpreadConstraints` hoặc anti-affinity để không dồn mọi replica vào một node/AZ.
- `PodDisruptionBudget` để bảo vệ số Pod khỏe trong **voluntary disruption**, không phải cơ chế chịu lỗi mọi sự cố.
- Graceful shutdown, `preStop`, connection draining và retry ở ứng dụng.
- Node pool với capacity, quota và IP dự phòng để scheduler có nơi đặt Pod thay thế.
- HA/backup cho RDS, OSS/NAS và các thành phần stateful khác.

### 16.2. HPA khác cluster autoscaling

```text
Traffic tăng
   |
HPA tăng số replica Pods
   |
Pods Pending vì không còn tài nguyên?
   |
Node autoscaling / Auto Mode / ACS capacity cấp thêm compute
   |
Pods Ready và nhận traffic
```

HPA tăng **số Pod**; node autoscaling tăng **worker capacity** trên cụm có ECS nodes. ACS không yêu cầu cấp phát ECS nodes thủ công, nhưng vẫn có quota/giới hạn Pod compute. Thiết kế metric, startup time, quota và áp lực RDS để tránh “scale API mạnh khiến DB hết kết nối”.

### 16.3. Chiến lược nâng cấp

| Đối tượng thay đổi | Trách nhiệm trong ACK Pro | Trách nhiệm trong Auto Mode/ACS |
| --- | --- | --- |
| Kubernetes version / control plane | Alibaba Cloud hỗ trợ quản lý, người dùng chọn window và kiểm tra compatibility | Nhiều tác vụ tự động hóa hơn, vẫn cần giám sát ứng dụng |
| Node OS/worker pool | Team quản lý nâng cấp/rolling thay node | Auto Mode quản lý nhiều tác vụ node; ACS không có node pool ECS để quản lý |
| App image | Team ứng dụng triển khai và rollback | Team ứng dụng triển khai và rollback |
| DB schema/volume data | Team ứng dụng/data | Team ứng dụng/data |
| Add-on/CNI/Ingress | Kiểm tra edition, version, change và quyền | Một số managed add-ons, vẫn có shared responsibility |

Không áp dụng thao tác nâng cấp không tương thích lên Production mà chưa thử ở Staging và có rollback plan. Phần cluster O&M được quản lý không có nghĩa ứng dụng không bị ảnh hưởng khi Pod bị evict/drain.

## 17. Bảo mật, RBAC và mô hình trách nhiệm

### 17.1. Phân tách quyền cloud và quyền Kubernetes

- **RAM** quy định người/role nào được tạo, xóa, xem và sửa tài nguyên Alibaba Cloud như ACK, ECS, VPC, ALB, OSS.
- **Kubernetes RBAC** quy định ai được tạo Pod, Deployment, Service, Secret trong namespace/cluster.
- **ServiceAccount/Workload Identity** và cơ chế cấp quyền được hỗ trợ cho Pod giúp truy cập OSS/RDS/API mà không nhúng AccessKey dài hạn.
- **NetworkPolicy, Security Group và CNI** quy định đường đi Pod–Pod, Pod–VPC, VPC–Internet theo khả năng hỗ trợ.
- **Image registry/ACR security** bảo vệ image, provenance, scan và quyền pull.

Tạo một cluster managed không tự cấu hình role tối thiểu cho từng workload. Cần tách quyền Platform/SRE, developer, CI/CD, security audit và application runtime.

### 17.2. Các tình huống phải từ chối hoặc đánh giá lại

1. Ứng dụng cần privileged Pod/hostNetwork, nhưng kiến trúc sư chọn ACS mà không kiểm tra giới hạn.
2. Pod đọc OSS bằng AccessKey hardcode trong environment hoặc image.
3. Đặt secret Production vào ConfigMap plain text rồi chia sẻ rộng RBAC.
4. Mở Kubernetes API endpoint ra Internet mà không có ACL/nguồn tin cậy.
5. Cho mọi namespace dùng chung một tài khoản runtime có quyền `oss:*` hoặc quản trị RDS.
6. Không bật audit/log/alert và không có nhóm chịu trách nhiệm cập nhật container image.

Giải pháp là chọn mô hình runtime đúng, gắn least privilege, bảo vệ nguồn image và ghi nhận hoạt động quản trị; không giải quyết bằng cách cấp quyền cao nhất cho mọi tài khoản.

## 18. FinOps: so sánh tổng chi phí thay vì phí cluster

### 18.1. Những khoản thường bị bỏ sót

| Mô hình | Phí chính | Phí đi kèm |
| --- | --- | --- |
| ACK managed Basic | Không có phí quản lý cluster Basic theo biểu phí hiện hành; ECS/cloud resources | Node ECS, disk, ALB, EIP, traffic, SLS/Prometheus, storage |
| ACK managed Pro | **Cluster management fee** + ECS/cloud resources | Add-on/monitoring/network/storage, backup và nhân lực O&M |
| ACK Pro Auto Mode | Phí Pro + cloud resources; **không có phí bật Auto Mode riêng** | Tài nguyên node được scale, storage/ALB và logging |
| ACS cluster | Không thu cluster management fee theo tài liệu ACS hiện tại; tính phí compute Pod | Network, ALB, NAS/EBS/OSS, log, volume/data |
| ACK Edge | Theo edition và các dịch vụ hỗ trợ | Edge hardware, line/VPN/Internet, local storage, vận hành onsite |
| ACK One | Nhiều tính năng quản trị không có phí bản thân; các cluster/workflow/cloud resources có thể tính phí | Backup/snapshot, cross-region traffic, monitoring, integration |

Giá cụ thể thay đổi theo Region, edition, cam kết sử dụng và thời điểm. Với ACK Pro, tài liệu tháng 6/2026 nêu **phí quản lý cluster tính theo giờ** bên cạnh các tài nguyên khác; không dùng một giá USD cố định cho mọi Region. Với ACS, cần xem compute class, QoS và GPU availability. Các khoản EIP/NAT, traffic cross-zone/inter-region, NAS/OSS, backup và ACR có thể chiếm phần lớn hóa đơn.

### 18.2. So sánh theo mô hình tải

Giả sử workload có:

```text
Orders API: 8 Pods chạy 24/7, tải nền ổn định
Reports:    0-100 Jobs xuất hiện vài giờ/ngày
CI tests:   bùng tải theo mỗi lần merge
```

Phương án A: dùng ACK Pro với ECS node pools cho API, còn Job burst qua serverless capacity nếu có tích hợp. Phương án B: chạy mọi Pod trên ACS. **Không thể chọn phương án rẻ hơn chỉ bằng số Pod**: cần đo requests/limits, CPU/memory thực, thời gian sử dụng, mức bin-packing ECS, startup overhead, storage/network và chi phí vận hành.

Chi phí hạ tầng tham khảo:

```text
ACK Pro + ECS:
  cluster_management_hours × unit_price
  + sum(ECS_node_hours × instance_price)
  + disks + ALB/EIP + network + logs + data services

ACS:
  sum(Pod_allocated_resources × billable_duration × relevant_unit_prices)
  + ALB/EIP + network + logs + data services

ACK Edge:
  ACK Edge edition fees + edge/cloud compute
  + network links + onsite operations + data services
```

Tính cả **giá trị vận hành**: thời gian SRE vá node, thời gian xử lý lỗi, chi phí diễn tập DR và bảo mật. Dùng tagging, cost allocation, cảnh báo chi tiêu và thời gian chạy thực đo để ra quyết định.

## 19. Ba kiến trúc mẫu cho ba nhu cầu khác nhau

### 19.1. Nền tảng e-commerce đa AZ

**Yêu cầu:** REST APIs, authentication, Orders, Payment, nhiều microservice hoạt động liên tục, SLA Production, kết nối RDS/OSS.

**Lựa chọn:** ACK managed Pro; dùng ECS node pools đa AZ khi cần custom instrumentation và tải nền cao, cân nhắc Auto Mode nếu ứng dụng tương thích immutable node host. ALB Ingress làm điểm vào HTTPS, RDS HA và OSS/NAS cho dữ liệu.

**Điều kiện nghiệm thu:** mỗi service có readiness, replicas ở hai AZ, khả năng phục hồi khi một node lỗi; RBAC không cấp quyền quản trị mặc định; metric 5xx/p95/RDS connections và backup có ngưỡng cảnh báo.

### 19.2. Batch ETL theo sự kiện

**Yêu cầu:** số lượng Job thay đổi từ gần 0 đến vài trăm, không cần host access, dữ liệu nằm trên OSS.

**Lựa chọn:** ACS cluster cho Kubernetes Job/CronJob, hoặc serverless compute trong ACK Pro nếu platform team đã có cụm Pro. Nếu không cần Kubernetes, đánh giá ECI trực tiếp hoặc Function Compute.

**Điều kiện nghiệm thu:** Job có idempotency/retry, quota/concurrency, giới hạn CPU/RAM, log bền vững, không để output trong Pod filesystem, benchmark cold start và hóa đơn với dữ liệu thật.

### 19.3. Nhà máy có mạng không ổn định

**Yêu cầu:** gateway ghi dữ liệu cảm biến, camera inference tại chỗ, có lúc mất Internet, đồng bộ bản tóm tắt lên cloud khi mạng khôi phục.

**Lựa chọn:** ACK Edge với edge node pools theo site; cloud node pool chạy phần quản trị/dịch vụ tổng hợp. Dùng local buffer và công cụ đồng bộ idempotent.

**Điều kiện nghiệm thu:** edge app phục vụ trong khoảng mất kết nối đã định, xử lý sự kiện không trùng lặp khi reconnect, phân vùng trách nhiệm mạng/thiết bị, alert cho trạng thái site và OTA/image rollout an toàn.

## 20. Bài thực hành: lựa chọn cluster rồi triển khai Orders API

### 20.1. Đề bài

Doanh nghiệp giả lập có ba nhóm:

- **Nhóm A – Orders:** 6 replica API chạy 24/7, cần HTTPS, DB và HA đa AZ.
- **Nhóm B – Reports:** 40–100 Jobs theo đợt, mỗi Job kết thúc sau khi ghi output OSS.
- **Nhóm C – Factory:** 10 gateway tại nhà máy, phải xử lý tại chỗ khi mất WAN.

Tài khoản lab có thể chỉ cho phép tạo một ACK managed Basic/Pro cluster hoặc một ACS cluster. Nếu chưa có ngân sách/quota, nộp **bản thiết kế và manifest** mà không tạo tài nguyên tính phí, ghi rõ chưa thử trên cloud.

### 20.2. Nhiệm vụ thiết kế

1. Lập bảng chọn mô hình cho A/B/C; giải thích vì sao A có thể dùng ACK Pro, B dùng ACS, C dùng ACK Edge.
2. Phân biệt lựa chọn ACK Pro Auto Mode với ACK Pro quản lý ECS nodes đối với A, đặc biệt khi có DaemonSet/hostPath.
3. Ghi ràng buộc **ACK Dedicated ngừng tạo mới** và **ACK Serverless không cho người dùng mới tạo**; đề xuất ACS thay thế.
4. Thiết kế VPC/vSwitch đa AZ, Pod/Service networking, ALB Ingress, RAM/RBAC và RDS/OSS.
5. Lập ngân sách có phí cluster, node hoặc Pod compute, ALB/EIP, storage và logs.
6. Mô tả workload placement, scaling và khi nào cần PDB hoặc durable volume.
7. Đưa ra runbook migration/rollback nếu từ Basic lên Pro hoặc từ ACK Serverless legacy sang ACS.

### 20.3. Deployment YAML dùng cho ACK Pro hoặc ACS (theo khả năng hỗ trợ)

Mẫu Deployment triển khai REST API đơn giản; container image và tham số chỉ là placeholder, không phải artifact đã tồn tại:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/orders/api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 20
            periodSeconds: 10
          terminationMessagePolicy: FallbackToLogsOnError
```

Đây là **manifest minh họa**, chưa có Namespace, Service, TLS, Ingress, image thật hoặc credential. Namespace `orders` phải được tạo trước. Pod chạy được cần một image application có `/ready`, `/health`, cổng 8080 và phụ thuộc đã cấu hình. Không dùng image từ domain `.invalid` để triển khai thật.

### 20.4. Service và PDB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

PDB bảo vệ số lượng Pod khỏe trong **voluntary disruptions** như node drain; không giữ được Pod khi một AZ bị mất đột ngột. Với ACK Pro đa AZ, bổ sung `topologySpreadConstraints` vào Pod spec và phải kiểm tra node labels/capacity. Với ACS, không mặc định cấu hình node/zone scheduling giống ECS pools; dùng cơ chế scheduling được ACS hỗ trợ.

### 20.5. Các lệnh kiểm tra sau triển khai

```bash
# Kết nối phải sử dụng kubeconfig/RBAC của cluster lab đã được cấp phép.
kubectl get nodes -o wide
kubectl get pods -n orders -o wide
kubectl get deploy,svc,pdb -n orders
kubectl describe deployment orders-api -n orders
kubectl get events -n orders --sort-by=.lastTimestamp
kubectl rollout status deployment/orders-api -n orders
```

Trên ACS, việc hiển thị node có thể khác node ECS tự quản lý; không kết luận không chạy được chỉ vì không thấy EC2/ECS node như ở ACK Pro. Với ACK Pro, kết hợp `kubectl get nodes -L topology.kubernetes.io/zone` và thông tin node pool trong console để xác nhận placement.

### 20.6. Ma trận nghiệm thu

| Test | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Ma trận mô hình cho A/B/C | Có giải thích dựa trên workload, quyền tạo sản phẩm năm 2026 |
| T02 | Cluster đang dùng | Edition/Region/VPC và chi phí đúng bản thiết kế |
| T03 | Orders Deployment | 4 Pods Ready, logs và health probes phù hợp |
| T04 | Kiểm tra Pod placement | Đúng AZ và khả năng scheduling; không giả định replicate tự động đa AZ |
| T05 | Service và ALB Ingress theo lab | HTTPS và request tới backend khỏe; không mở Pod public trực tiếp |
| T06 | Cố dùng workload hostPath/DaemonSet trên ACS | Mô tả/quan sát giới hạn sản phẩm, chọn thay thế phù hợp |
| T07 | Thay một Pod trong lab | Replica được tạo lại, ứng dụng vẫn đạt tiêu chí |
| T08 | Tăng tải/replicas | HPA/scale được theo quota; không cạn IP hoặc DB connection |
| T09 | Job báo cáo trên ACS hoặc thiết kế tương đương | Có terminal state, output OSS và log |
| T10 | Security | User Developer không có quyền xóa cluster/secret Production |
| T11 | Cost review | Phân biệt cluster fee, ECS node hours, Pod compute và cloud services |
| T12 | Cleanup/rollback | Xóa lab đúng thứ tự, giữ dữ liệu cần backup và kiểm soát phí |

**Đầu ra cần nộp:** bảng quyết định, sơ đồ topology, ràng buộc sản phẩm hiện hành, manifest thử nghiệm, kết quả quan sát, phân quyền, kế hoạch HA/scaling/rollback và budget. Không diễn tập hỏng AZ hay xóa cluster Production thật; chỉ kiểm tra trong phạm vi lab được phép.

## 21. Checklist trước khi quyết định tạo cluster Production

- [ ] Workload thật sự cần Kubernetes; nếu không, cân nhắc ECI trực tiếp hoặc Function Compute.
- [ ] Đã xác minh chính sách tạo mới năm 2026 của ACK Dedicated và ACK Serverless.
- [ ] Đã chọn managed Pro/Basic/ACS/Edge dựa vào SLA, HA, workloads và đội vận hành.
- [ ] Nếu dùng Auto Mode, đã kiểm tra ContainerOS immutable, DaemonSet và hạn chế host customization.
- [ ] Nếu dùng ACS, đã kiểm tra DaemonSet, hostPath/hostNetwork, privileged, NodePort, session affinity và GPU support.
- [ ] Region, AZ, VPC, vSwitch, Pod/Service CIDR, Terway/Flannel và IP/ENI quota đã được hoạch định.
- [ ] Có chiến lược node pool/virtual compute, instance families, storage và workload placement.
- [ ] RAM, RBAC, network security, workload identity và registry/image scan được thiết kế.
- [ ] Đường vào ứng dụng qua Ingress/ALB, TLS và health checks được kiểm thử.
- [ ] Dữ liệu lưu trên RDS/OSS/NAS/EBS theo semantics, có backup và RPO/RTO.
- [ ] Có đủ năng lực khi node/AZ lỗi, readiness, replica, topology spread, PDB và graceful shutdown.
- [ ] Monitoring/log/audit, cảnh báo SLO, quota và ngân sách đã được thiết lập.
- [ ] Có kế hoạch upgrade/migration/rollback, kiểm thử tính tương thích trước Production.
- [ ] Đã phân biệt phí quản lý cluster, phí ECS node/Pod compute và tất cả phí network/storage/phụ trợ.

## 22. Nguồn tài liệu Alibaba Cloud tham khảo

Tài liệu chính thức được dùng để rà soát lựa chọn và trạng thái sản phẩm tại thời điểm biên soạn:

- [ACK — What is Container Service for Kubernetes?](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/what-is-ack) — managed Basic/Pro, Dedicated legacy, workload và dịch vụ liên quan.
- [ACK — ACK clusters comparison](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/ack-cluster-overview/) — cluster edition, quy mô, hot migration và Auto Mode.
- [ACK — Product introduction](https://www.alibabacloud.com/help/en/ack/product-overview/product-introduction) — danh mục managed/Serverless/Edge/Lingjun.
- [ACK — Auto Mode overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-mode-overview/) — managed nodes, immutable ContainerOS, limits và shared responsibility.
- [ACK — Create an Auto Mode cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-ack-managed-clusters-in-auto-mode) — quy trình tạo, VPC và yêu cầu đa AZ.
- [ACK — Managed cluster billing](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) — cluster management fee và cloud resources.
- [ACK — ACK Serverless creation announcement](https://www.alibabacloud.com/help/en/ack/product-overview/product-change-announcement-on-deprecation-of-cluster-creation-interface-for-ack-serverless-clusters) — hạn chế tài khoản mới từ 17/02/2025.
- [ACK — What is ACK Serverless](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ask-overview) — legacy service, migration direction và hạn chế Pod.
- [ACS — Product overview](https://www.alibabacloud.com/help/en/cs/product-overview/product-introduction) — Kubernetes serverless, compute classes, billing và limitations.
- [ACK Edge — What is ACK Edge?](https://www.alibabacloud.com/help/en/ack/ack-edge/product-overview/ack-edge-overview) — cloud–edge, khả năng offline và workloads.
- [ACK Edge — Pro vs Basic](https://www.alibabacloud.com/help/en/ack/ack-edge/user-guide/cluster-management/) — quy mô, SLA và features theo edition.
- [ACK One — Product overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/product-overview/ack-one-overview) — registered clusters, Fleet và workflows.
- [ACK — Quotas and limits](https://www.alibabacloud.com/help/en/ack/product-overview/limits) — giới hạn VPC, cluster type và quota.

**Ghi chú triển khai:** Ví dụ workload, CIDR, image, cấu hình và ngân sách trong bài là minh họa. Tên sản phẩm, chính sách tạo cluster, edition, tính năng Kubernetes, phí và Region hỗ trợ có thể thay đổi; phải tra tài liệu/quota của tài khoản ngay trước triển khai. **Lựa chọn mô hình cluster đúng là kết quả của yêu cầu workload, khả năng vận hành và kiểm thử thực tế — không chỉ là việc chọn một tên dịch vụ trong Console.**
