# Kiến trúc nhiều availability zone cho ứng dụng Java trên Alibaba Cloud

## 1. Mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud bằng VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, giám sát và các chính sách bảo mật. Bài thuộc chương **Thiết kế độ tin cậy**, tập trung vào khả năng tiếp tục phục vụ khi một **availability zone (AZ)** gặp sự cố hoặc phải bảo trì.

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **region, availability zone, fault domain, high availability (HA)** và **disaster recovery (DR)**.
2. Phác thảo kiến trúc Java/Spring Boot có nhiều replica trải trên ít nhất hai AZ, có cân bằng tải, kiểm tra sức khỏe và bảo vệ dữ liệu.
3. Phân biệt triển khai **ECS + Auto Scaling + Application Load Balancer (ALB)** với **Container Service for Kubernetes (ACK)**.
4. Chọn **ApsaraDB RDS multi-zone** và dịch vụ state/cache/queue phù hợp; nêu được giới hạn của failover về thời gian gián đoạn và mất dữ liệu.
5. Thiết kế ứng dụng Java không phụ thuộc vào một máy hoặc một AZ: stateless API, session chia sẻ, timeout, retry có giới hạn, transaction và xử lý thông điệp idempotent.
6. Tính khả năng chịu tải sau khi mất một AZ, thiết lập các chỉ số SLI/SLO và cơ chế quan sát/diễn tập.
7. Thực hiện bài lab chuyển traffic khỏi một AZ theo cách kiểm soát được, kiểm chứng tài nguyên còn lại thực sự phục vụ được và ghi nhận RTO/RPO thực tế.

## 2. Vùng (region), zone và ranh giới sự cố

**Region** là khu vực địa lý triển khai tài nguyên Alibaba Cloud. **Availability zone** là miền hạ tầng độc lập trong một region, với hệ thống điện và mạng riêng, được kết nối với các AZ khác trong cùng region bằng mạng nội bộ có độ trễ thấp. Một **vSwitch** trong VPC thuộc về **một AZ**, còn VPC là cấu trúc mạng ở mức region. <https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning>

| Khái niệm | Phạm vi | Minh họa |
| --- | --- | --- |
| Region | Khu vực triển khai; ranh giới địa lý và dịch vụ | Singapore `ap-southeast-1` |
| Availability zone | Miền lỗi vật lý trong region | Zone A, Zone B hoặc Zone C khi region hỗ trợ |
| VPC | Mạng riêng ảo trong một region | `learning-prod-vpc` |
| vSwitch | Mạng con thuộc một AZ | `vsw-app-a` ở Zone A, `vsw-app-b` ở Zone B |
| Fault domain | Tập tài nguyên có khả năng cùng hỏng do một nguyên nhân | Máy chủ, rack, AZ, region, dependency chung |
| HA | Giảm gián đoạn nhờ dư thừa và failover trong phạm vi đã thiết kế | API vẫn phục vụ khi một AZ lỗi |
| DR | Phục hồi sau sự cố lớn, có mục tiêu RTO/RPO | Chuyển dịch vụ sang region khác sau thảm họa |

Một ứng dụng có **ba ECS cùng trong Zone A** vẫn có một điểm lỗi cấp AZ. Tương tự, hai pod Kubernetes trên cùng node không tạo ra khả năng chịu lỗi node. Dự phòng hiệu quả cần trải tài nguyên trên **các miền lỗi độc lập**, xác minh cả đường vào, tính toán, lưu trữ, dữ liệu và dependency.

### 2.1. Multi-AZ không đồng nghĩa với multi-region

- **Multi-AZ:** thường hoạt động trong **cùng một region**; giảm tác động khi một zone bị lỗi hoặc bảo trì.
- **Multi-region:** có thể bảo vệ trước lỗi toàn region, nhưng phải giải quyết đồng bộ dữ liệu, DNS/global traffic routing, cấu hình độc lập, vận hành hai vùng và chi phí cao hơn.
- Hai AZ cùng region vẫn có thể chịu **common-mode failure**, ví dụ cấu hình sai, lỗi cập nhật ứng dụng, secret hết hạn, sự cố IAM/DNS hoặc một dependency dùng chung.

**Độ tin cậy đầu cuối bị giới hạn bởi thành phần yếu nhất trên đường phục vụ request.** Hai replica ứng dụng ở hai AZ không có tác dụng đủ lớn nếu cả hai đều phụ thuộc một database một zone không có standby.

### 2.2. Ba mức mục tiêu cần phân biệt

| Mục tiêu | Đo bằng | Ví dụ câu hỏi |
| --- | --- | --- |
| Availability | Tỷ lệ request hợp lệ hoàn thành trong thời gian mục tiêu | Khi Zone A lỗi, khách hàng có tiếp tục đặt hàng được không? |
| Recovery Time Objective (RTO) | Thời gian tối đa được chấp nhận để khôi phục sau sự cố | Từ lúc AZ lỗi đến lúc hệ thống phục vụ ổn định mất bao lâu? |
| Recovery Point Objective (RPO) | Mức mất dữ liệu tối đa được chấp nhận | Có thể mất bao nhiêu giao dịch đã ghi trước khi failover? |

RTO và RPO là **mục tiêu nghiệp vụ**, không tự động bằng số liệu SLA của từng sản phẩm cloud. Cần đo thử trên kiến trúc ứng dụng thật.

## 3. Kiến trúc tham chiếu: Java API trên ít nhất hai AZ

Giả sử nền tảng học tập có ứng dụng Spring Boot `learning-api`, dùng MySQL ở ApsaraDB RDS, session/cache qua Tair (Redis OSS-compatible), tệp người dùng ở OSS.

~~~mermaid
flowchart TB
    U["Client / Mobile / Web"] --> D["DNS + HTTPS"]
    D --> LB["Application Load Balancer<br/>Triển khai tại Zone A và Zone B"]
    subgraph VPC["VPC trong một region"]
        subgraph AZA["Availability Zone A"]
            N1["vSwitch App A"]
            A1["Spring Boot Replica A1"]
            A2["Spring Boot Replica A2"]
            N1 --> A1
            N1 --> A2
        end
        subgraph AZB["Availability Zone B"]
            N2["vSwitch App B"]
            B1["Spring Boot Replica B1"]
            B2["Spring Boot Replica B2"]
            N2 --> B1
            N2 --> B2
        end
        DB["ApsaraDB RDS Multi-Zone<br/>Primary + Standby"]
        CACHE["Tair/Redis có kiến trúc HA<br/>và bố trí zone phù hợp"]
    end
    LB --> A1
    LB --> A2
    LB --> B1
    LB --> B2
    A1 --> DB
    A2 --> DB
    B1 --> DB
    B2 --> DB
    A1 --> CACHE
    B1 --> CACHE
    A2 --> CACHE
    B2 --> CACHE
    A1 --> O["OSS dùng chung qua API"]
    B1 --> O
    LB -. "Health và traffic" .-> MON["CloudMonitor / SLS / ARMS"]
    DB -. "Metrics và audit" .-> MON
~~~

Sơ đồ thể hiện **mục tiêu logic**, chưa quy định chi tiết instance/edition, các điểm mạng và bảo mật. Các đường tới RDS/Tair/OSS thực tế cần được kiểm tra qua endpoint private/public phù hợp, RAM/ACL, whitelist, TLS và route. Không suy ra rằng tất cả dịch vụ được vẽ đều tự động đa AZ với mọi phiên bản.

### 3.1. Luồng request bình thường

1. Client gọi hostname công khai của ứng dụng qua HTTPS.
2. DNS trỏ tới ALB; ALB phân phối request tới những backend đã được health check xác nhận khỏe.
3. Một instance Spring Boot ở AZ A hoặc AZ B xử lý request.
4. Ứng dụng truy cập RDS/Tair/OSS theo endpoint ổn định và quyền truy cập phù hợp.
5. Metrics, trace và log được thu thập để đánh giá tỷ lệ thành công theo từng AZ.

### 3.2. Khi Zone A mất khả năng phục vụ

1. Backend ở Zone A có thể ngừng phản hồi; ALB health check xác định chúng unhealthy sau một khoảng thời gian tùy cấu hình.
2. ALB tiếp tục đưa request mới tới backend còn khỏe ở Zone B theo hành vi và chính sách load balancing.
3. Zone B phải có **đủ năng lực** nhận traffic còn lại; nếu quá tải, hệ thống vẫn có thể lỗi dù có replica ở Zone B.
4. Nếu RDS primary cũng ở Zone A, cơ chế HA của RDS có thể failover sang standby ở AZ khác, gây ngắt các kết nối TCP/JDBC hiện hữu.
5. Ứng dụng mở lại connection, retry đúng cách với các thao tác an toàn và kiểm tra transaction không bị xử lý trùng.
6. Nhóm vận hành đo thời gian phục hồi và mức tác động, thay vì chỉ đọc trạng thái ECS/ALB.

## 4. Thiết kế mạng và ALB trải nhiều zone

### 4.1. VPC, vSwitch và security group

Các bước cơ bản:

1. Chọn region có **ít nhất hai AZ đáp ứng tính năng và quota** của ALB, ECS/ACK, RDS và các dependency.
2. Tạo một VPC, ví dụ CIDR `10.40.0.0/16`, cùng ít nhất hai vSwitch ở **hai AZ khác nhau**:
   - `vsw-app-a`: `10.40.10.0/24`, Zone A.
   - `vsw-app-b`: `10.40.20.0/24`, Zone B.
3. Tạo các subnet/vSwitch riêng cho lớp ứng dụng và dữ liệu khi cần phân quyền mạng tách biệt; chú ý mỗi vSwitch chỉ ở một AZ.
4. Không mở cổng 8080 của Spring Boot trực tiếp ra toàn Internet; ưu tiên nhận request từ ALB và nguồn được phê duyệt.
5. Bật logging/monitoring mạng và kiểm soát đường ra cho các dependency quan trọng.

Ví dụ bảng luồng được phép:

| Nguồn | Đích | Giao thức | Kiểm soát |
| --- | --- | --- | --- |
| Client | ALB listener | HTTPS/443 | TLS, WAF nếu phù hợp, ACL |
| ALB | Spring Boot ECS hoặc pod ACK | HTTP/8080 hoặc HTTPS nội bộ | Security group/NetworkPolicy phù hợp, health check |
| Spring Boot | RDS endpoint private | TCP/3306 ví dụ MySQL | RDS whitelist/security group, credential tối thiểu |
| Spring Boot | Tair/Redis endpoint | TCP/TLS theo cấu hình | ACL và auth, mạng riêng |
| Spring Boot | OSS/API gateway | HTTPS/443 | RAM role và endpoint được phép |
| CI/CD | ECS/ACK/SAE control plane | API được cấp quyền | RAM, kube RBAC, approval theo môi trường |

Tính sẵn sàng không được đánh đổi bằng cách mở security group rộng cho mọi nguồn.

### 4.2. Cấu hình ALB multi-zone

Theo tài liệu Alibaba Cloud, **ALB hỗ trợ triển khai đa zone** và khuyến nghị ít nhất hai AZ trong region có nhiều zone để tăng HA. Khi tạo ALB, cần chọn vSwitch tương ứng với các AZ, dự phòng địa chỉ IP và tạo server group có backend ứng dụng ở nhiều AZ. <https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances>

Thiết kế mẫu:

- ALB public cho API ngoài Internet; ALB internal cho service nội bộ.
- HTTPS listener với certificate quản lý an toàn, routing rule theo domain/path.
- Server group chứa các ECS hoặc đích pod/service theo tích hợp ACK đang sử dụng.
- Health check đúng đường `/actuator/health/readiness` hoặc endpoint tương đương.
- Interval, timeout, ngưỡng healthy/unhealthy đặt theo thời gian khởi động và phục hồi thực tế.
- Cấu hình deregistration/connection draining để request đang xử lý có cơ hội hoàn tất khi rút một backend khỏi traffic.
- Theo dõi chỉ số backend healthy theo AZ, HTTP 5xx, độ trễ, active connections.

**Không nhầm số AZ của ALB với số AZ của backend.** ALB ở hai AZ nhưng toàn bộ ECS ở một AZ vẫn là kiến trúc ứng dụng một zone. Ngược lại, ECS ở hai AZ nhưng ALB dùng cấu hình mạng không đúng cũng không đủ tạo HA đầu cuối.

### 4.3. Vấn đề phụ thuộc network một zone

Kiểm tra cả NAT Gateway, VPN Gateway, private endpoint, DNS, firewall và proxy. Một egress path chung đi qua một thiết bị hoặc một vSwitch có thể làm các replica ở AZ còn lại không truy cập được dependency mặc dù chính các replica vẫn Running.

Không luôn giả định một gateway/service thuộc một zone sẽ hỏng theo cùng mô hình với ECS: phải kiểm tra **khả năng đa AZ của từng dịch vụ** và luồng dữ liệu thực tế thay vì suy từ tên sản phẩm.

## 5. Phương án A: ECS + Auto Scaling + ALB

### 5.1. Tạo nhóm ECS đa AZ

Trong **Auto Scaling** của Alibaba Cloud, khi tạo **ECS scaling group**:

1. Chọn đúng VPC và ít nhất hai vSwitch ở các AZ khác nhau.
2. Chọn launch template/scaling configuration đã kiểm thử, chứa image ứng dụng hoặc bootstrap an toàn.
3. Chọn chính sách phân phối tài nguyên qua zone phù hợp với nhu cầu; kiểm tra khả năng mua instance type ở từng AZ.
4. Xác định `minSize`, `desiredCapacity` và `maxSize` theo **công suất khi mất một zone**.
5. Tích hợp với backend load balancer theo tính năng hỗ trợ, bảo đảm instance mới chỉ nhận traffic sau khi ứng dụng ready.
6. Cấu hình scale-out dựa trên traffic/CPU/latency và scale-in protection hoặc lifecycle hook/draining khi được hỗ trợ.

Alibaba Cloud khuyến nghị chọn vSwitch ở nhiều AZ cho scaling group để giảm rủi ro thiếu tồn kho một AZ và có chính sách phân phối qua zone. <https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group>

**Chỉ có Auto Scaling chưa đủ:** nếu Zone A mất, việc tăng số lượng ECS ở B có thể chậm do cấp phát VM, bootstrap, tải image và kết nối dependency. Vì thế cần có **capacity sẵn có** cho thời gian chuyển tiếp, hoặc chấp nhận RTO dựa trên số liệu đo.

### 5.2. Boot và readiness cho Java

Một ECS mới phải trải qua:

~~~mermaid
flowchart LR
    N["Auto Scaling tạo ECS"] --> I["Bootstrap JDK, config, secret"]
    I --> J["Spring Boot startup"]
    J --> H["Readiness + dependency checks"]
    H --> Q{"Healthy?"}
    Q -->|Có| T["ALB bắt đầu gửi request"]
    Q -->|Không| R["Giữ khỏi traffic / thay instance<br/>theo health policy"]
~~~

Spring Boot startup có thể mất hàng chục giây vì JVM, tải cấu hình, kết nối database hoặc migration. Không để một endpoint chỉ trả HTTP 200 từ một reverse proxy trong khi Java application chưa sẵn sàng.

Lưu ý không cho **mọi ECS mới chạy schema migration đồng thời**. Nếu dùng Flyway/Liquibase, cần chiến lược migration phối hợp với pipeline và tương thích ngược. Một deployment chỉ thành công khi các phiên bản cũ/mới có thể cùng chạy trong giai đoạn rollout.

### 5.3. Những gì cần đưa vào custom image hoặc bootstrap

- JDK/runtime và agent observability được kiểm thử.
- Artifact Java immutable, checksum/commit version.
- Systemd service hoặc container runtime cấu hình startup/restart.
- Thiết lập log và metrics thu về SLS/CloudMonitor/ARMS.
- Cấu hình secret lấy qua KMS Secrets Manager hoặc cơ chế an toàn; không bake password vào image.
- Health endpoint, readiness timeout, quy tắc graceful shutdown.
- Tài khoản hệ điều hành có quyền tối thiểu.

Với một service stateless, thay ECS lỗi bằng image đã kiểm thử thường dễ kiểm soát hơn sửa tay trên máy. Tuy vậy phải dự trù quota, IP, license, cấu hình runtime và thời gian warm-up.

## 6. Phương án B: ACK phân bố node và pod giữa AZ

### 6.1. Control plane HA khác data plane HA

**ACK managed cluster** có kiến trúc control plane được Alibaba Cloud quản lý theo edition/region. Tài liệu ACK mô tả các thành phần điều khiển đa replica ở nhiều AZ tại region có nhiều zone. Nhưng điều này **không tự phân tán workload của bạn**: đội ứng dụng vẫn cần đặt node pool trên vSwitch đa AZ và phân bố pod. <https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration>

- Node pool có vSwitch tại AZ A và AZ B; cân nhắc chính sách **Distribution Balancing** nếu được hỗ trợ.
- Node tự mang label `topology.kubernetes.io/zone`.
- Workload có nhiều replicas, `topologySpreadConstraints` hoặc pod anti-affinity.
- Có `PodDisruptionBudget` để giảm rủi ro khi drain trong bảo trì có kế hoạch.
- Đủ quota CPU/memory, IP/pod CIDR, image registry connectivity và capacity ở AZ còn lại.
- Dùng rollout strategy kết hợp readiness, liveness và graceful termination.

### 6.2. Manifest Spring Boot cho phân bố pod

Ví dụ Deployment gồm bốn replicas và Service nội bộ (giả sử namespace `learning-prod` đã được tạo, pod có quyền kéo image ACR):

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-api
  namespace: learning-prod
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: learning-api
  template:
    metadata:
      labels:
        app: learning-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: learning-api
      containers:
        - name: learning-api
          image: registry.example.aliyuncs.com/team/learning-api:release-sha
          ports:
            - containerPort: 8080
              name: http
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
---
apiVersion: v1
kind: Service
metadata:
  name: learning-api
  namespace: learning-prod
spec:
  selector:
    app: learning-api
  type: ClusterIP
  ports:
    - port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-api-pdb
  namespace: learning-prod
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: learning-api
~~~

**Đọc chính sách này đúng cách:**

- `replicas: 4` là mục tiêu mong muốn, không bảo đảm luôn 2 pod mỗi AZ nếu scheduler không có đủ node, quota hoặc IP.
- `topologySpreadConstraints` với `ScheduleAnyway` ưu tiên phân bố đều, nhưng có thể đặt lệch khi một zone mất capacity. Nếu dùng `DoNotSchedule`, pod có thể Pending khi không thể thỏa constraint; chọn theo yêu cầu failover và cách scheduler tính eligible domains.
- PDB `minAvailable: 3` áp dụng cho **voluntary disruptions** qua eviction API như drain node; nó **không ngăn** mất pod đột ngột do một AZ lỗi. Nếu hai pod trong AZ A mất, số pod available có thể giảm xuống 2 và HPA/scheduler cần thời gian phục hồi.
- `maxUnavailable: 1` điều khiển rolling update của Deployment, khác cơ chế PDB.
- Probes cần được **Spring Boot Actuator** bật ở đường tương ứng. Startup probe hạn chế restart JVM khi đang warm-up; liveness không nên phụ thuộc quá chặt vào RDS để tránh cùng lúc restart hàng loạt pod khi DB trục trặc.

### 6.3. Kiểm tra pod phân bố theo zone

~~~bash
# Ví dụ chạy với kubeconfig chỉ có quyền ở cluster/namespace lab.
kubectl -n learning-prod get pods -l app=learning-api -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n learning-prod get pdb learning-api-pdb
kubectl -n learning-prod rollout status deployment/learning-api --timeout=5m
~~~

Đối chiếu node của mỗi pod với label zone. Nếu mọi pod đều nằm Zone A, hệ thống vẫn có điểm lỗi cấp AZ dù manifest đã có constraints. Cần kiểm tra node pool vSwitch, autoscaler, resource requests, taints và node affinity.

### 6.4. HPA, cluster autoscaler và thiếu capacity

Horizontal Pod Autoscaler (HPA) có thể tăng replicas khi tải tăng; cluster autoscaler điều chỉnh node khi thiếu tài nguyên. Nhưng hai autoscaler cần **thời gian phản ứng**, có giới hạn quota, khả năng đặt hàng ECS và mạng. Thiết kế phải biết:

- Số request/s phục vụ được bởi mỗi pod ở mức latency mục tiêu.
- Số pod sống sót khi mất một AZ.
- HPA có thể scale up nhanh tới đâu và có node để chạy không.
- Mỗi AZ còn bao nhiêu địa chỉ IP cho pod.
- Lưu lượng từ ALB/Ingress có thực sự đến pod healthy trên AZ còn lại không.

Nếu mục tiêu là tiếp tục phục vụ **ngay** khi AZ lỗi, phải có headroom đủ lớn trên AZ còn lại, không chỉ dựa vào khả năng scale out tương lai.

## 7. Tầng dữ liệu: RDS, Tair, OSS và thông điệp

### 7.1. RDS Multi-Zone

Với **ApsaraDB RDS MySQL High-availability Edition**, một cấu hình phổ biến dùng **primary + secondary**; standby ở chế độ dự phòng, không phải read replica để ứng dụng đọc. Khi primary lỗi, RDS có thể tự failover; bố trí primary và secondary ở **hai AZ khác nhau** giúp chịu được lỗi một zone. <https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition>

Lưu ý:

- **RDS Basic Edition** không có standby tương đương; không dùng Basic nếu yêu cầu HA database cấp AZ.
- Có thể dùng **RDS High-availability** hoặc **Cluster Edition** theo engine/nhu cầu và các tính năng được hỗ trợ ở region.
- Primary và standby có thể cùng AZ hoặc khác AZ tùy cấu hình; phải chọn **multi-zone deployment** rõ ràng.
- Failover **có thể làm ngắt kết nối hiện hữu**. Ứng dụng cần reconnect bằng endpoint được quản lý, không cố định IP node primary.
- Replication có thể là semi-synchronous hoặc asynchronous theo engine/cấu hình/trạng thái; không tuyên bố RPO luôn bằng 0.
- Backup/PITR và multi-zone HA giải quyết rủi ro khác nhau: HA chống lỗi hạ tầng; backup phục hồi khi xóa nhầm hoặc dữ liệu hỏng.

Tài liệu RDS nêu sự khác biệt giữa **multi-zone trong cùng region** và **cross-region DR**, cùng lưu ý reconnect sau switchover. <https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery>

### 7.2. JDBC connection khi RDS failover

Khi RDS primary/secondary switch, các JDBC connections cũ trong pool có thể bị ngắt. HikariCP phải loại connection hỏng và tạo connection mới. Ứng dụng không được:

- Giữ một `java.sql.Connection` hoặc một transaction mở vô thời hạn trong singleton.
- Pin địa chỉ IP được tra từ DNS trước đó thay vì dùng endpoint RDS.
- Retry vô hạn khi RDS chưa sẵn sàng.
- Retry thao tác ghi không idempotent mà chưa biết transaction đã commit hay chưa.

Một số giao dịch có thể trả lỗi ở phía client **sau khi** thay đổi đã được commit; đây là lý do chỉ retry các thao tác đã được thiết kế idempotent hoặc có cơ chế đối chiếu kết quả.

### 7.3. Redis/Tair multi-zone và session

Nếu ứng dụng dùng in-memory session trên một ECS, khi request chuyển sang ECS khác người dùng có thể bị mất trạng thái. Phương án:

- Ưu tiên **stateless HTTP**, token hoặc session tham chiếu lưu ở kho chung có phân quyền và TTL.
- Nếu cần server-side session, sử dụng **Spring Session** với Tair/Redis hoặc dịch vụ phù hợp có HA và cấu hình cross-zone theo edition.
- Không dùng **sticky session ở ALB** như biện pháp HA duy nhất; sticky route bị phá khi host/zone chết.
- Cache có thể mất dữ liệu; ứng dụng phải phân biệt cache miss với lỗi của hệ thống nguồn và có chiến lược fallback/backpressure.
- Với Redis/Tair, xác minh kiến trúc primary/replica, vị trí AZ, failover và mức RPO/RTO; không mặc định mọi loại instance cache đều nhiều AZ.

### 7.4. OSS, MQ và công việc nền

- **OSS:** phù hợp lưu artifact/object dùng chung thay vì lưu file upload trên local disk của một ECS. Tuy nhiên phải thiết kế quyền bucket, lifecycle, cơ chế retry và đảm bảo API truy cập khi một AZ mất.
- **Message Queue:** producer gửi message với ID có thể truy vết; consumer ở nhiều AZ, xử lý có tính **idempotent** để tránh tác dụng phụ trùng lặp khi retry/redelivery.
- **Scheduled jobs:** nếu nhiều replica cùng chạy cron trong Spring Boot, có thể phát sinh tác vụ trùng. Cần dùng scheduler phân tán, leader election/lock hoặc dịch vụ điều phối phù hợp.
- **Transaction và event:** cân nhắc transactional outbox khi cần đảm bảo thay đổi DB và phát event không bị lệch do lỗi giữa hai bước.

## 8. Cấu hình Java/Spring Boot chịu lỗi chuyển zone

### 8.1. Readiness, liveness và graceful shutdown

Ví dụ cấu hình tham khảo Spring Boot với Actuator và HikariCP:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
  datasource:
    # Dùng endpoint private do RDS quản lý; không hardcode IP primary.
    url: jdbc:mysql://rds-endpoint.example:3306/learning?connectTimeout=3000&socketTimeout=15000
    username: learning_app
    # password cung cấp qua KMS Secrets Manager / secret injection phù hợp
    hikari:
      maximum-pool-size: 15
      minimum-idle: 3
      connection-timeout: 3000
      validation-timeout: 1500
      max-lifetime: 1800000
  application:
    name: learning-api

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

**Đây là cấu hình ví dụ**, cần kiểm tra tương thích giữa Spring Boot, MySQL Connector/J, instance RDS và các dependency. Không copy các timeout/pool limits vào production mà chưa load test. Đặc biệt:

- `connectTimeout` và `socketTimeout` ở JDBC MySQL có đơn vị mili giây; tham số Hikari có đơn vị và giới hạn riêng.
- `maximum-pool-size` phải phù hợp **số replica tối đa**, quota connection RDS và các công việc background.
- `max-lifetime` nên được thiết lập so với timeout kết nối ở tầng database/network, không nhằm ép failover diễn ra nhanh.
- Health probe nên phản ánh khả năng nhận traffic; nếu đưa RDS trực tiếp vào liveness, lỗi DB có thể làm mọi pod cùng bị restart, khiến hệ thống hồi phục chậm hơn.

### 8.2. Tính tổng connection pool

Giả sử production có tối đa 12 pod khi scale out và mỗi pod có pool tối đa 15 connection:

~~~text
Max app DB connections ~= 12 pods x 15 connection = 180
~~~

Con số này chưa bao gồm batch jobs, admin/migration tools và các kết nối khác. Nếu RDS max_connections thấp, scaling API có thể tự tạo cơn bão kết nối làm quá tải DB. Cần ước lượng theo **max replicas khi failover**, để dự phòng một phần connection cho admin/health và kiểm tra giới hạn theo edition database.

### 8.3. Timeout, retry và circuit breaker

Một request Java thường có nhiều tầng timeout:

| Tầng | Vai trò |
| --- | --- |
| Client HTTP/ALB | Giới hạn thời gian chờ đáp ứng request |
| JVM HTTP client | Connect timeout, response/read timeout |
| JDBC driver | Connect timeout, socket timeout |
| HikariCP | Thời gian chờ lấy connection và validation |
| Database | Query/transaction timeout |
| Distributed call | Retry budget, backoff, circuit breaker |

Không thiết kế các timeout độc lập đến mức tổng retry của service vượt deadline của client. Ví dụ client chỉ cho request 2 giây nhưng một downstream timeout 30 giây và retry ba lần sẽ chiếm thread/pool quá lâu, tạo hiệu ứng dây chuyền.

**Retry có giới hạn:** chỉ retry lỗi tạm thời và các thao tác đã được đánh giá **idempotent**, với exponential backoff và jitter. Với POST tạo đơn hàng/thanh toán, dùng **idempotency key** hoặc transaction/outbox trước khi retry. Nếu không biết giao dịch đầu đã commit chưa, phải tra cứu trạng thái nghiệp vụ.

**Circuit breaker/bulkhead:** giới hạn số request đang chờ dependency lỗi; ưu tiên trả lỗi được kiểm soát hoặc fallback có ý nghĩa thay vì chiếm toàn bộ thread/connection pool. Không cố dùng circuit breaker để "che" lỗi dữ liệu ghi cần nhất quán.

### 8.4. Ví dụ mã idempotency khi tạo đơn

Một thiết kế tối giản:

~~~java
// PSEUDOCODE nghiệp vụ, minh họa ý tưởng; không phải lớp hoàn chỉnh.
@Transactional
public OrderReceipt createOrder(CreateOrderCommand command, String requestId) {
    // requestId do client tạo và được ràng buộc với khách hàng/đơn hàng.
    OrderReceipt previous = orderRepository.findReceiptByRequestId(requestId);
    if (previous != null) {
        return previous;
    }

    // Database cần UNIQUE constraint trên requestId;
    // chỉ kiểm tra tồn tại ở application là chưa đủ khi hai request chạy đồng thời.
    Order order = orderRepository.insertWithUniqueRequestId(command, requestId);
    outboxRepository.enqueue("ORDER_CREATED", order.getId(), requestId);
    return OrderReceipt.from(order);
}
~~~

Khi đồng thời có hai request cùng `requestId`, database UNIQUE constraint ngăn ghi trùng; tầng service cần xử lý conflict và trả kết quả của request đã hoàn thành. Transactional outbox đảm bảo event được ghi trong cùng transaction với đơn hàng; consumer cũng phải idempotent khi xử lý message lặp.

**Không ngầm định** rằng transaction JDBC còn sống khi zone thay đổi: network failure có thể khiến kết quả commit trở thành *unknown* từ góc nhìn client. Mẫu idempotency giải quyết rủi ro thử lại gây đơn hàng trùng.

## 9. Capacity planning: surviving zone phải chịu được tải

### 9.1. Công thức tư duy

Gọi `L` là lưu lượng đỉnh cần phục vụ, `C_A` và `C_B` là công suất xử lý bền vững của các replica ở AZ A/B tại SLO mục tiêu. Để chịu được lỗi *một* AZ mà không đợi scale:

~~~text
Nếu Zone A hỏng: C_B >= L
Nếu Zone B hỏng: C_A >= L
~~~

Với hai zone, điều này thường đòi hỏi **mỗi zone đủ sức gánh gần toàn bộ lưu lượng đỉnh** (có headroom theo chính sách), không đơn thuần phân nửa tải bình thường. Cách tính có thể thay đổi nếu cho phép giảm chức năng, request shedding hoặc có cơ chế scale nhanh và RTO chấp nhận được.

Ví dụ tải đỉnh là 1.000 request/s, một replica Spring Boot xử lý bền vững 250 request/s ở p95 mục tiêu. Chỉ có hai replica (mỗi AZ một replica) là không đủ khi mất một AZ. Thiết kế bốn replica **mỗi AZ** là mức toán học tối thiểu trước headroom trong ví dụ; nếu dùng headroom 25%, số replica cần tăng thêm theo phép đo tải thực. Hãy kiểm chứng bằng load test, không dùng throughput một replica suy từ CPU danh nghĩa.

### 9.2. Tính chi phí liên quan

Multi-AZ tăng chi phí ở các thành phần:

- Replica **ECS** hoặc ACK node được duy trì ở nhiều zone.
- Storage/replication tier của RDS/Tair theo edition.
- Cross-zone traffic và khả năng phát sinh phí theo bảng giá dịch vụ.
- ALB, Auto Scaling, NAT/egress và monitoring.
- Backup/retention và diễn tập failover.

**Đánh đổi chi phí với SLO:** dùng cơ chế scale out khi một zone lỗi có thể giảm số replica nhàn rỗi nhưng tăng RTO và rủi ro thiếu quota/capacity. Production quan trọng thường cần một mức capacity nóng (*warm capacity*) ở mỗi AZ.

### 9.3. Cân bằng phân bố và hiệu năng

Tối ưu latency có thể ưu tiên request cùng AZ với cache/DB, nhưng ép mọi request dồn vào AZ của primary DB tạo ra điểm lỗi và tải không đều. Xác minh lựa chọn routing/placement với:

- Latency giữa các AZ và tới DB/cache.
- Chính sách session và vị trí dữ liệu.
- Tác động network charges.
- Mục tiêu khi một zone hỏng và khả năng mở rộng ở zone còn lại.

## 10. Quan sát và đo độ tin cậy đầu cuối

### 10.1. SLI/SLO

Một service có thể đặt SLI availability là:

~~~text
Availability SLI =
    (số request hợp lệ trả kết quả thành công trong latency mục tiêu)
    / (tổng số request hợp lệ nhận được)
~~~

Định nghĩa "thành công" và loại request nào bị loại trừ cần được chuẩn hóa; nếu loại quá nhiều lỗi người dùng sẽ có SLI đẹp nhưng không phản ánh trải nghiệm.

Ví dụ SLO 99,95% trong cửa sổ 30 ngày tương đương **error budget khoảng 21 phút 36 giây** mất hoàn toàn khả năng phục vụ (minh họa, nếu toàn bộ request thất bại trong khoảng đó). Điều này không phải SLA do Alibaba Cloud cam kết cho một kiến trúc cụ thể.

### 10.2. Dashboard tối thiểu

| Lớp | Chỉ số | Mục đích |
| --- | --- | --- |
| ALB | Request rate, 5xx, backend healthy, latency, theo server group | Phát hiện redirect traffic và sự cố AZ |
| ECS/ACK | Replica Ready, node/pod count theo AZ, restart, CPU/memory | Xác minh workload còn đủ sau failover |
| Spring Boot | HTTP error rate, p95, JVM GC, thread pool, queue | Đo tác động tới ứng dụng Java |
| JDBC/RDS | Connection timeout/failure, active/idle pool, failover events | Phát hiện kết nối lỗi sau RDS switch |
| Tair/Redis | Connection errors, cache hit, failover, command latency | Đo ảnh hưởng tới session/cache |
| OSS/MQ | Error rate, retry, queue backlog, age of oldest message | Xác định dependency ảnh hưởng |
| Release/Config | Version chạy theo AZ, deploy change, secret version | Phân biệt sự cố AZ với deploy lỗi |

Dịch vụ trên Alibaba Cloud có thể kết hợp **CloudMonitor**, **Simple Log Service**, **ARMS** và event/metrics riêng của ALB, ECS, ACK, RDS/Tair. Lưu ý service-health metrics không thay thế end-to-end synthetic probe từ vùng mạng độc lập.

### 10.3. Cảnh báo cần hành động

- Số ready replicas của AZ B giảm khi AZ A đã unhealthy.
- Tỷ lệ 5xx tăng hoặc p95 vượt SLO liên tục.
- RDS failover đi kèm cơn bão reconnect/JDBC pool exhaustion.
- Tair lỗi, cache miss tăng đột ngột và DB bị quá tải.
- HPA đã chạm maxReplicas, node pool hết IP/quota.
- ALB target healthy nhưng synthetic transaction vẫn thất bại.
- Workload dồn hết vào một AZ sau một lần scale/rollout.

Khi xảy ra sự cố, ưu tiên kiểm tra **dữ liệu request và đường đi thực tế**, sau đó đối chiếu event ECS/ALB/RDS/ACK và thay đổi từ CI/CD.

## 11. Kế hoạch failover, rollback và khôi phục

### 11.1. Cơ chế được vận hành tự động và phần ứng dụng chịu trách nhiệm

| Tình huống | Cloud service thường làm gì | Ứng dụng/đội vận hành phải làm |
| --- | --- | --- |
| ECS chết | ALB giảm traffic sau health check; Auto Scaling thay ECS theo chính sách | Đủ capacity còn lại, startup/readiness, dữ liệu không nằm local |
| Zone của ECS lỗi | ALB chuyển request tới backend healthy ở zone còn lại | Đảm bảo backend multi-zone, retry và capacity |
| ACK node lỗi | Scheduler/controller có thể tái tạo pod trên node khác | Node pool đủ AZ, spread policy, quota/IP, PDB |
| RDS primary lỗi | RDS HA chuyển primary/standby nếu edition hỗ trợ | JDBC reconnect, transaction/idempotency, đo RTO |
| Redis/Tair lỗi | HA switchover theo edition | Reconnect, session fallback, bảo vệ DB khi cache miss |
| Lỗi deploy ứng dụng | Không tự được sửa bởi multi-AZ nếu cả hai AZ cùng version lỗi | Rollback release, canary, progressive delivery |
| Dữ liệu xóa nhầm | HA có thể sao chép ngay thay đổi xóa nhầm | Backup/PITR và quy trình khôi phục dữ liệu |
| Lỗi toàn region | Multi-AZ cùng region không đủ | Kế hoạch DR đa region và phương án chuyển hướng |

### 11.2. Quy trình sự cố cấp zone

1. Xác nhận phạm vi: một ECS, một AZ, region hay dependency chung.
2. Xem ALB healthy backends theo AZ và SLI request; giữ request khỏi đích lỗi.
3. Xác minh đủ capacity AZ còn lại; nếu thiếu, áp dụng rate limiting, giảm tính năng hoặc scale theo runbook.
4. Theo dõi RDS/Tair failover và connection pool; kiểm tra giao dịch có kết quả không xác định để tránh xử lý trùng.
5. Tạm dừng rollout, migration và thay đổi mạng không khẩn cấp.
6. Ghi incident timeline: phát hiện, ALB chuyển traffic, DB phục hồi, app đạt SLO, dữ liệu cần đối chiếu.
7. Khi AZ phục hồi, đưa tài nguyên vào traffic từng đợt sau khi qua health/smoke, không khôi phục 100% traffic ngay.
8. Rà lại nguyên nhân, error budget, chi phí, capacity và bài học runbook.

Không dùng lệnh xóa/khôi phục dữ liệu như phản xạ khi một AZ mất kết nối. Khôi phục dữ liệu có thể khiến giao dịch gần thời điểm lỗi mất hoặc trùng; cần quyết định theo nguồn sự thật và RPO.

## 12. Bài thực hành: kiểm chứng chịu lỗi một availability zone

### 12.1. Mô hình lab

Chuẩn bị một VPC với vSwitch A/B ở hai AZ được region hỗ trợ; ALB có server group và tối thiểu hai ECS có cùng Spring Boot demo, mỗi ECS tại một AZ. Nếu có điều kiện, thêm RDS MySQL High-availability Edition với primary/standby multi-zone; nếu không, dùng endpoint giả lập hoặc một data service thử nghiệm và ghi rõ giới hạn của lab.

Mục tiêu lab là **giả lập mất backend của một AZ bằng cách ngừng nhận traffic tới nhóm ECS tương ứng**, không gây sự cố hạ tầng thực tế. Không thực hiện thử nghiệm trên production.

### 12.2. Bài kiểm tra ban đầu

1. Xác minh AZ của từng ECS và vSwitch, cấu hình ALB đúng nhiều zone.
2. Kiểm tra security group: app chỉ nhận traffic hợp lệ từ ALB, DB không công khai rộng.
3. Truy cập URL ALB tới `/version` và `/actuator/health/readiness`, lưu timestamp và version instance.
4. Gửi tải ổn định bằng công cụ load test được phép; đo request rate, 5xx, p95, số backend healthy.
5. Xác nhận application session không lệ thuộc local RAM; nếu có state, lưu ở kho chia sẻ được bảo vệ.

### 12.3. Giả lập mất Zone A

1. Chọn ECS ở Zone A trong server group và **ngừng/giảm phân phối traffic** bằng chức năng đã được xác nhận; không tắt toàn AZ thật.
2. Đợi health check/drain theo cấu hình, sau đó tiếp tục tải qua domain ALB.
3. Xác minh những request mới chỉ đi tới các backend còn healthy ở Zone B.
4. Ghi số request thất bại, p95, mức sử dụng CPU/connection của B và thời gian từ lúc bắt đầu giả lập tới khi service đạt lại SLO.
5. Nếu Zone B quá tải, đánh dấu **FAIL về capacity**, dù ALB vẫn có backend healthy; xác định số replica cần tăng.
6. Đưa ECS Zone A về lại server group có kiểm soát, kiểm tra readiness/smoke và phân bố traffic.

### 12.4. Kiểm tra thêm khả năng database failover

Nếu lab có RDS HA phù hợp:

1. Chạy một tác vụ đọc và một tác vụ ghi **idempotent** trên dữ liệu lab.
2. Sử dụng chức năng chuyển primary/standby được RDS hỗ trợ và được cho phép trong môi trường lab, thay vì làm hỏng DB.
3. Đo khoảng gián đoạn JDBC, lỗi lấy connection, thời gian pool phục hồi và trạng thái transaction.
4. Xác minh ứng dụng dùng **RDS endpoint** và không cần chỉnh IP bằng tay sau chuyển vai trò.
5. Xác nhận dữ liệu sau failover theo phương pháp kiểm tra nhất quán của lab; ghi lại mọi write có kết quả không xác định.

**Không thử failover RDS production hoặc xóa database chỉ để làm bài.**

### 12.5. Bảng nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Hai AZ thực sự khác nhau | VPC, vSwitch AZ, ECS hoặc node/pod placement |
| ALB nhiều AZ và healthy backends phân tán | Cấu hình ALB/server group và health metrics |
| App version giống nhau tại hai zone | Commit SHA/artifact digest và `/version` |
| Session không phụ thuộc một host | Điều hướng request qua hai backend vẫn giữ hành vi hợp lệ |
| Giả lập lỗi Zone A | Change/lab log, thời điểm rút backend, số target healthy |
| Dịch vụ tiếp tục phục vụ | Success rate và p95 qua public endpoint |
| Sức chứa AZ B đủ | Load test và resource metrics trong cửa sổ diễn tập |
| RDS reconnect nếu thử | Failover event, pool metrics, kết quả query |
| Phục hồi Zone A | Health checks và traffic phân bố sau khi đưa lại |
| Báo cáo rõ RTO/RPO | Timeline đo được và các giới hạn của phương pháp test |

**Diễn tập rút backend khỏi ALB chỉ mô phỏng một phần lỗi AZ**; nó không kiểm tra mọi failure mode như mất route, NAT, database node, DNS hoặc simultaneous capacity exhaustion. Cần bổ sung fault injection theo độ trưởng thành và môi trường được phép.

## 13. Lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Hai ECS đặt cùng AZ | Lỗi một AZ làm mất cả application tier | Trải ECS qua hai vSwitch/AZ |
| ALB đa AZ nhưng server group chỉ một AZ | Backend vẫn là single point of failure | Phân bố backends theo AZ |
| ACK managed control plane HA nhưng pod trên một node | Mất node dẫn đến mất toàn workload | Node pool đa AZ + spread constraints |
| HPA nhưng AZ còn lại không có headroom | Quá tải trước khi scale out | Warm capacity hoặc chấp nhận RTO và rate limit |
| RDS Basic Edition cho dữ liệu quan trọng | Không có standby multi-zone | Chọn edition/HA deployment phù hợp |
| RDS multi-zone nhưng ứng dụng giữ JDBC connection mãi | Failover kéo dài lỗi | Timeout, reconnect, validation, pool handling |
| HTTP session ở JVM một instance | Mất session khi failover | Stateless hoặc shared session store HA |
| Retry POST không có idempotency key | Có thể ghi trùng sau timeout | Unique key + transaction/lookup theo request ID |
| Liveness gọi DB và restart pod khi DB lỗi | Cascading restart làm phục hồi chậm | Phân biệt liveness và readiness |
| Quá nhiều connection sau autoscale | Cạn max_connections RDS | Tính tổng pool, kiểm tra max replicas |
| PDB được coi là bảo vệ khỏi AZ outage | Pod chết đột ngột vẫn không Available | Đủ replicas/zone capacity và diễn tập |
| Mọi zone cùng rollout lỗi | Multi-AZ không cứu được lỗi cấu hình | Canary, progressive delivery, rollback |
| Chỉ test bằng ping/localhost | Bỏ sót ALB, DNS, TLS và nghiệp vụ | Synthetic request qua đường người dùng |
| Không có backup vì đã có RDS HA | Xóa nhầm dữ liệu được sao chép tới standby | Backup/PITR độc lập |
| Dồn dependency qua một NAT/gateway | Mất đường ra cả ứng dụng | Rà kiến trúc mạng và miền lỗi thực |

## 14. Checklist thiết kế trước production

- [ ] Region có đủ AZ và hỗ trợ các phiên bản ALB, ECS/ACK, RDS, Tair cần dùng.
- [ ] VPC/vSwitch được phân chia đúng AZ; không để backend và dependency có điểm lỗi một AZ.
- [ ] ALB khai báo tối thiểu hai AZ; backend healthy trải trên các AZ.
- [ ] ECS Auto Scaling hoặc ACK node pool thực sự phân bố replica qua AZ.
- [ ] Có capacity budget để chịu mất một AZ, đã xác minh bằng tải thật hoặc load test.
- [ ] Java/Spring Boot có startup/readiness/liveness phù hợp và graceful shutdown.
- [ ] DB multi-zone đã chọn đúng edition, primary/standby zones và backup/PITR.
- [ ] JDBC/client có timeout, cơ chế reconnect và retry chỉ với thao tác an toàn.
- [ ] Session, file upload, job và MQ không phụ thuộc bộ nhớ/disk của một instance.
- [ ] DNS, IAM/RAM, secrets, ingress/egress và các dependency khác được đánh giá common-mode failure.
- [ ] Giám sát hiển thị SLI/SLO, backend healthy theo AZ, DB connection errors và capacity.
- [ ] Có alert, runbook failover/rollback và kế hoạch diễn tập định kỳ.
- [ ] Đã phân biệt khả năng HA trong region với DR sang region khác.

## 15. Câu hỏi tự kiểm tra

1. VPC trải được nhiều AZ, còn vSwitch thì sao? Điều này ảnh hưởng đến thiết kế ECS/ACK như thế nào?
2. ALB đa AZ và hai ECS cùng một AZ đã đủ HA chưa? Vì sao?
3. Khi RDS HA failover sang standby, ứng dụng Java thường phải làm gì với JDBC connection pool?
4. Vì sao không nên dùng liveness probe phụ thuộc hoàn toàn vào RDS?
5. Kubernetes PDB `minAvailable: 3` với bốn pod có bảo đảm không mất quá một pod khi AZ lỗi không?
6. Hai AZ mỗi nơi xử lý một nửa tải bình thường. Vì sao không đủ cho mục tiêu không gián đoạn?
7. Retry một request tạo đơn sau connection timeout có thể gây trùng đơn trong tình huống nào?
8. Vì sao multi-zone RDS không thay thế được backup/PITR?
9. ACK control plane HA có tự bảo đảm các pod ứng dụng phân bố nhiều zone không?
10. Bài lab chỉ rút backend ALB khỏi traffic còn thiếu thử nghiệm failure mode nào?
11. Khi một AZ mất nhưng 5xx không tăng, có cần kiểm tra thêm capacity và backlog không?
12. Một hệ thống multi-AZ có bảo đảm sống sót khi lỗi toàn region không?

**Gợi ý:** (1) VPC ở mức region, vSwitch nằm trong một AZ; cần vSwitch khác nhau. (2) Chưa, app tier vẫn phụ thuộc một zone. (3) Loại connection lỗi, reconnect tới endpoint RDS, xử lý transaction và retry có giới hạn. (4) Lỗi DB chung có thể làm mọi pod bị restart. (5) Không; PDB chỉ cho voluntary eviction. (6) AZ còn lại thiếu công suất. (7) Giao dịch có thể đã commit dù client nhận timeout; cần idempotency. (8) HA có thể sao chép cả dữ liệu bị xóa/sai. (9) Không; data plane cần cấu hình. (10) Mạng, DB, DNS, gateway, quota, failover thực. (11) Có, có thể đang sát giới hạn. (12) Không; cần DR multi-region.

## 16. Tài liệu tham khảo

Các liên kết sau là điểm xuất phát chính thức; luôn kiểm tra region, edition, tính năng, quota và giao diện đang dùng trước khi triển khai thực tế.

1. [Alibaba Cloud — ALB là gì và HA nhiều AZ](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb): cơ chế triển khai và khả năng chịu lỗi zone.
2. [Alibaba Cloud — ALB supported regions and zones](https://www.alibabacloud.com/help/en/slb/application-load-balancer/supported-regions-and-zones): đối chiếu AZ khả dụng theo region.
3. [Alibaba Cloud — Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): chọn nhiều AZ/vSwitch và lưu ý địa chỉ mạng.
4. [Alibaba Cloud — ACK cluster high availability](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration): node pools, workload placement và topology constraints.
5. [Alibaba Cloud — ACK network planning](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning): VPC, vSwitch và nhiều AZ.
6. [Alibaba Cloud — Create ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): cấu hình nhiều vSwitch và scaling policy.
7. [Alibaba Cloud — RDS MySQL High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition): primary/secondary và failover đa AZ.
8. [Alibaba Cloud — RDS instance disaster recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery): khác nhau giữa multi-zone và cross-region, cùng yêu cầu reconnect.
9. [Alibaba Cloud — RDS failover primary/secondary](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances): thay vai trò và xử lý kết nối.
10. [Alibaba Cloud — Tair Standard HA architecture](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances): primary/replica và failover.
11. [Kubernetes — Topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): cách scheduler phân bố pod theo miền lỗi.
12. [Kubernetes — Pod disruption budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): phạm vi bảo vệ với voluntary disruptions.
13. [Spring Boot — Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): startup, readiness, liveness và Actuator.
14. [Spring Boot — Graceful shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): xử lý request khi dừng ứng dụng.
15. [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): timeout và pool sizing.
