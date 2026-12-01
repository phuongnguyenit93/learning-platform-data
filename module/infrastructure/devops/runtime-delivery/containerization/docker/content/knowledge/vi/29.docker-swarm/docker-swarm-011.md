# Giữ quorum manager và giới hạn sẵn sàng của cụm

Một nhóm chạy ứng dụng Java cùng Redis, PostgreSQL và reverse proxy trên Docker Swarm. Cụm có ba manager và một số worker. Khi một manager tắt để bảo trì, dịch vụ vẫn hoạt động. Nhưng sau khi manager thứ hai mất kết nối, người vận hành không thể cập nhật service, tạo secret mới hay mở rộng replicas, dù một số container tiếp tục trả HTTP 200. Nhóm kỹ thuật lầm tưởng rằng “vẫn còn một manager nên Swarm phải tự hoạt động”.

Nguyên nhân cốt lõi là **Docker Swarm manager sử dụng cơ chế đồng thuận Raft**. Những thay đổi trạng thái quản trị của cụm cần được **đa số manager trong thành phần quản lý đã được cấu hình** đồng thuận. Ba manager yêu cầu ít nhất hai manager tham gia; còn một manager không đủ quorum. Mất quorum không đồng nghĩa mọi container dừng ngay lập tức, nhưng có thể khiến các thao tác điều phối và khôi phục dịch vụ không thực hiện được — một giới hạn rất quan trọng khi đánh giá tính sẵn sàng.

Bài nằm trong chương **Docker Swarm** của module Docker, kết nối kiến thức Docker Engine, image/container, network, volume, BuildKit, Compose, kiểm soát tài nguyên và bảo mật triển khai. Chủ đề tập trung vào **giữ quorum manager và hiểu các giới hạn sẵn sàng của cụm**, thay vì chỉ đếm số container đang chạy.

**Sau bài học**, bạn có thể giải thích manager/worker/Raft, tính quorum và số lỗi chịu được cho cụm 1–7 manager, lên kế hoạch phân bố manager theo failure domain, phân biệt control-plane availability và application availability, thực hiện kiểm tra chỉ đọc trước bảo trì, biết khi nào `drain` không giúp quorum, nhận diện rủi ro network partition, lập kế hoạch backup và khôi phục quorum an toàn, và thiết kế runbook phản ứng khi cụm mất quyền điều phối.

> **Nguyên tắc:** Quorum là điều kiện để phần quản lý Swarm tiếp tục đưa ra quyết định nhất quán; nó **không phải bảo đảm** container, mạng, dữ liệu hay SLA ứng dụng vẫn sẵn sàng. Hệ thống có quorum vẫn có thể mất dịch vụ; hệ thống không có quorum có thể vẫn giữ một số tiến trình đang chạy, nhưng không thể tin vào khả năng tái lập trạng thái mong muốn.

## 1. Docker Swarm điều phối những thành phần nào?

### 1.1. Node, manager, worker, service và task

Docker Swarm mode gom nhiều Docker Engines thành một cụm, với hai vai trò chính:

- **Manager node:** duy trì trạng thái mong muốn của cụm, thực hiện các API quản trị và điều phối scheduling; các manager cùng quản lý trạng thái phân tán bằng Raft.
- **Worker node:** nhận nhiệm vụ từ manager và chạy những **task** được gán. Worker không trực tiếp tham gia bỏ phiếu Raft.
- **Service:** khai báo trạng thái mong muốn, ví dụ image, 4 replicas, mạng, tài nguyên và chiến lược update.
- **Task:** đơn vị công việc được scheduler gán cho một node, thường tương ứng một container theo vòng đời task.
- **Stack:** nhóm các service/network/secret/config được triển khai theo mô hình Swarm bằng `docker stack deploy`, khác cách chạy local `docker compose up`.

Một manager cũng có thể chạy task nếu trạng thái availability cho phép. **Manager role** và **task scheduling availability** là hai trục độc lập.

~~~mermaid
flowchart TB
    ADMIN["Docker CLI / CD pipeline"] -->|"Manager API"| LEADER["Manager A<br/>Leader"]
    LEADER <-->|"Raft state / votes"| M2["Manager B<br/>Reachable"]
    LEADER <-->|"Raft state / votes"| M3["Manager C<br/>Reachable"]
    M2 <-->|"Raft communication"| M3
    LEADER -->|"Desired state / task assignment"| W1["Worker 1"]
    LEADER -->|"Desired state / task assignment"| W2["Worker 2"]
    LEADER -->|"Desired state / task assignment"| W3["Worker 3"]
    W1 --> APP1["API task"]
    W2 --> APP2["API task"]
    W3 --> DB["Worker task"]
~~~

**Lưu ý sơ đồ:** giao tiếp quản lý thực tế gồm nhiều luồng TLS/mạng và trạng thái phân tán; không phải mọi API request hoặc task update đều bắt buộc đi qua manager A theo đúng một tuyến dây vật lý. Điểm quan trọng là **chỉ một leader đang được Raft bầu trong thành phần có quorum** có thể điều phối những thay đổi trạng thái yêu cầu đồng thuận.

### 1.2. Điều gì nằm trong trạng thái Swarm manager?

Raft manager duy trì metadata/trạng thái quản lý như:

- Danh sách node, role và thông tin về sự hiện diện của cụm.
- Khai báo service, task desired state, replicas và các đối tượng orchestration.
- Network, config, secret metadata cần cho quản trị Swarm.
- Trạng thái liên quan đến điều phối và thay đổi cấu hình cụm.

Không suy rằng Raft sao chép **toàn bộ dữ liệu ứng dụng**. Ví dụ volume PostgreSQL nằm trên một host không tự được Raft nhân bản sang host khác. **Raft của Swarm không thay thế database replication, distributed storage hoặc backup.**

### 1.3. Vai trò của leader

Các manager duy trì consensus và bầu **leader**; leader phối hợp các quyết định trong cụm. Nếu leader hiện tại hỏng nhưng số manager còn lại vẫn đủ quorum, các manager còn lại có thể **bầu leader mới** và tiếp tục quản lý sau một khoảng gián đoạn.

Nếu không còn đa số, hệ thống **không thể hợp thức hóa một leader có thẩm quyền cho thay đổi mới**. Điều này cố ý tránh để hai phần mạng bị chia cắt cùng tự nhận mình là cụm điều khiển hợp lệ.

## 2. Công thức quorum và mức chịu lỗi

### 2.1. Quorum là đa số tuyệt đối của manager

Với `N` manager là thành viên của cấu hình Raft hiện tại:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Trong đó:

- `N`: tổng số **manager được cấu hình là thành viên** của cụm Raft, không phải chỉ số manager đang online.
- `Q`: số manager tối thiểu phải có khả năng trao đổi/đồng thuận để hình thành đa số.
- `F = N - Q`: số manager lỗi lớn nhất mà cụm có thể chịu trước khi mất quorum, giả sử những manager còn lại kết nối được với nhau và hệ thống không gặp lỗi khác.

~~~text
N = 3 managers
Q = floor(3 / 2) + 1 = 2
F = 3 - 2 = 1
~~~

**Không tính lại N thành 2 chỉ vì một manager của cụm ba node đã tắt.** Thành viên bị mất vẫn nằm trong cấu hình quorum cho tới khi được thay đổi hợp lệ qua cơ chế quản trị có quorum hoặc quy trình khôi phục đặc biệt.

### 2.2. Bảng quorum từ 1 đến 7 manager

| Manager thành viên (N) | Quorum (Q) | Chịu lỗi tối đa (F) | Nhận xét |
|---:|---:|---:|---|
| 1 | 1 | 0 | Phù hợp lab/không có HA manager |
| 2 | 2 | 0 | Không chịu được mất một manager |
| 3 | 2 | 1 | Phổ biến cho HA nhỏ, tiết kiệm tài nguyên |
| 4 | 3 | 1 | Không chịu lỗi hơn 3 managers |
| 5 | 3 | 2 | Có thể chịu mất hai manager nếu còn liên thông |
| 6 | 4 | 2 | Không chịu lỗi hơn 5 managers |
| 7 | 4 | 3 | Tăng chịu lỗi nhưng tăng chi phí Raft |

Docker thường khuyến nghị **số manager lẻ**, điển hình 3 hoặc 5; với Swarm nên tránh mở rộng số manager quá mức (tài liệu Docker thường khuyến nghị tối đa khoảng 7 manager). Các số trong bảng là **mức chịu lỗi manager về mặt quorum**, không phải xác suất uptime hay SLA định lượng.

### 2.3. Vì sao số lẻ hiệu quả hơn số chẵn?

Từ 3 lên 4 manager:

~~~text
3 → quorum 2 → chịu lỗi 1
4 → quorum 3 → chịu lỗi 1
~~~

Thêm một manager nhưng **không tăng số lỗi chịu được**. Từ 4 lên 5:

~~~text
4 → quorum 3 → chịu lỗi 1
5 → quorum 3 → chịu lỗi 2
~~~

Mức chịu lỗi tăng. Vì vậy nếu không có lý do tổ chức cụ thể, **đừng thêm manager chỉ để số lượng trông lớn hơn**.

Một manager đã đủ cho môi trường học nhưng **không có HA control plane**. Hai manager vẫn cần cả hai online cho quorum, nên không phải thiết kế HA tốt hơn theo tiêu chí chịu lỗi manager.

### 2.4. Đừng nhầm lỗi node với phân hoạch mạng

Công thức F giả định những manager sống còn có thể trao đổi với nhau. Nếu 5 manager đều còn chạy nhưng network partition chia thành nhóm 2 và 3:

- Phần có **3/5** có thể có quorum và tiếp tục quản trị.
- Phần có **2/5** không có quorum và không được tự tạo leader hợp lệ cho các thay đổi.
- Nếu partition chia **2–2–1**, không phần nào đạt 3/5 mặc dù không manager nào nhất thiết bị tắt.

Quorum phụ thuộc **khả năng liên lạc và đồng thuận**, không chỉ việc máy vẫn ping được hoặc process `dockerd` còn chạy.

## 3. Manager hỏng: điều gì tiếp tục chạy và điều gì bị chặn?

### 3.1. Khi vẫn còn quorum

Ví dụ cụm 3 manager mất một manager, 2 manager còn lại đủ quorum. Nếu leader hỏng, cụm có thể bầu leader khác. Các thao tác quản trị có thể có gián đoạn trong quá trình phát hiện lỗi/bầu leader, nhưng có khả năng tiếp tục sau khi ổn định.

- Có thể quản lý service, scale/update và điều phối task khi control plane bình thường trở lại.
- Worker tiếp tục chạy những task đang hoạt động.
- Nếu một worker lỗi, scheduler có thể lên kế hoạch khôi phục desired state trên node đủ điều kiện.
- Manager bị hỏng **không tự được thay thế vật lý**; người vận hành vẫn phải sửa/thay node và khôi phục mức chịu lỗi ban đầu.

**Còn quorum không có nghĩa vừa mất manager mà toàn hệ thống không có gián đoạn.** Độ trễ bầu leader, mạng và tài nguyên có thể gây tác động thực tế.

### 3.2. Khi mất quorum

Ví dụ cụm 3 manager còn một manager đủ liên lạc:

- Không thể tin cậy vào khả năng commit thay đổi quản trị mới bằng Raft.
- Các thao tác `docker service update`, `docker service scale`, thay secret/config, thêm node hoặc cập nhật định nghĩa có thể thất bại/không khả dụng.
- Lệnh quản trị như `docker node ls`/`docker service ls` có thể lỗi hoặc không có trạng thái đáng tin cậy nếu control plane không hoạt động.
- **Những task đã chạy trên worker hoặc manager còn hoạt động có thể tiếp tục chạy** và nhận lưu lượng nếu network/storage vẫn hoạt động.
- **Khả năng tự phục hồi khi task/node hỏng không được bảo đảm**, vì scheduling cần control plane.
- Ingress routing, service discovery, overlay network và storage có thể bị ảnh hưởng tùy topology và biến cố đang xảy ra; không suy chúng luôn tiếp tục 100%.

**Tuyệt đối không diễn giải “container vẫn trả 200” thành “Swarm có thể tự khôi phục”.** Dịch vụ có thể còn sống nhưng việc thay thế replica lỗi hoặc cập nhật cấu hình đã bị chặn.

### 3.3. Control plane khác data plane

~~~mermaid
flowchart LR
    subgraph CTRL["Control plane"]
      M1["Manager A"] --- M2["Manager B"]
      M2 --- M3["Manager C"]
      M3 --- M1
    end
    subgraph DATA["Data plane / ứng dụng"]
      W1["Worker: api replica 1"] --- IN["Routing mesh / overlay"]
      W2["Worker: api replica 2"] --- IN
      DB["Stateful database / volume"] --- IN
    end
    CTRL -.->|"Đồng bộ desired state và task assignments"| DATA
    CLIENT["Client"] --> IN
~~~

- **Control-plane availability:** manager Raft có quorum, leader và API quản lý phản hồi đúng.
- **Data-plane availability:** traffic có thể tới container thật, network route còn hoạt động, app và dependencies đáp ứng.
- **Business-service availability:** request nghiệp vụ hoàn tất đúng kết quả và độ trễ/SLO, bao gồm database, secrets, auth và persistence.

Ba điều kiện **liên quan nhưng không đồng nhất**. Mất quorum có thể không làm mọi request dừng tức thì; đủ quorum cũng không cứu một database chỉ có một bản dữ liệu trên disk đã hỏng.

## 4. Những giới hạn sẵn sàng thường bị đánh giá sai

### 4.1. Swarm không tự làm ứng dụng “high availability”

Một service có `replicas: 3` là một desired state, chưa phải bằng chứng HA:

- Scheduler có thể đặt nhiều task trên cùng một node nếu không có placement rule/capacity phù hợp.
- Một số replica có thể cùng phụ thuộc một database duy nhất.
- Cả ba có thể dùng cùng một shared storage lỗi hoặc cấu hình DNS/TLS sai.
- Healthcheck có thể chỉ kiểm localhost, không chứng minh end-to-end.
- Published port/routing mesh có thể không tới được từ client do firewall/ingress.
- Update policy sai có thể làm gián đoạn mọi replica cùng lúc.

Do đó, cần **quorum manager** và **thiết kế HA ứng dụng** riêng.

### 4.2. Mất worker khác mất manager

| Sự cố | Tác động chính | Nếu manager quorum còn |
|---|---|---|
| Một worker xuống | Task trên worker đó có thể mất | Scheduler có thể tái lập task trên node đủ điều kiện |
| Manager không chạy task xuống | Giảm năng lực Raft/management | Cụm có thể vẫn có quorum nếu số còn lại đạt đa số |
| Manager đồng thời chạy task xuống | Vừa mất vote Raft, vừa mất application task | Có thể phải reschedule task và xử lý leader nếu cần |
| Mất quorum manager | Không còn quản trị nhất quán của Swarm | Không thể dựa vào scheduler để tái lập desired state |
| Database volume trên một host hỏng | Dữ liệu nghiệp vụ bị ảnh hưởng | Raft quorum không phục hồi dữ liệu ứng dụng |
| Mạng ingress/load balancer hỏng | Client không tới task dù task chạy | Cần sửa data-plane path; quorum không tự bảo đảm HTTP |

### 4.3. SLA không thể suy ra từ công thức quorum

Quorum Q là thuộc tính đồng thuận, **không phải uptime phần trăm**. Để tính/đo SLA thực tế phải xét:

- Availability, fault domains, MTTR và chất lượng network.
- Tốc độ phát hiện node failure/election/scheduling.
- Số worker và placement của replicas.
- Readiness, graceful shutdown, service update policy.
- Persistence, database replication, backup và khôi phục.
- Khả năng ingress/VIP/load balancer.
- Runbook on-call, giám sát và khả năng triển khai an toàn.

Không ghi “5 managers = 99,99% uptime” nếu không có mô hình rủi ro, số liệu sự cố và kiến trúc ứng dụng hỗ trợ.

## 5. Bố trí manager theo failure domain

### 5.1. Tách manager khỏi một điểm lỗi chung

Failure domain có thể là rack, nguồn điện, hypervisor, availability zone (AZ), switch, subnet, disk/controller hoặc storage backend. **Ba manager trên cùng một máy vật lý/host hypervisor** không tương đương ba manager độc lập khi host đó hỏng.

Ví dụ 3 manager trên 3 AZ:

~~~text
Zone A       Zone B       Zone C
Manager 1    Manager 2    Manager 3
   1            1            1
~~~

Mất một AZ có thể để lại **2/3 manager**, đủ quorum, nếu mạng liên kết giữa hai AZ còn lại hoạt động.

### 5.2. Ví dụ 5 manager trên 3 AZ

~~~text
Zone A       Zone B       Zone C
M1, M2       M3, M4       M5
  2             2          1
~~~

Mất Zone A hoặc B: còn **3/5**, vẫn đạt quorum. Mất Zone C: còn **4/5**, cũng đạt. Nhưng nếu có sự cố **liên vùng kéo dài hoặc đường mạng phân hoạch khác** dẫn đến không thể liên lạc giữa ba manager còn lại, khả năng có quorum vẫn có thể mất.

| Bố trí năm manager | Lỗi AZ nghiêm trọng | Quorum sau lỗi |
|---|---|---|
| 3 + 2 trên hai AZ | Mất AZ chứa 3 manager | 2/5 → **mất quorum** |
| 2 + 2 + 1 trên ba AZ | Mất AZ chứa 2 manager | 3/5 → **còn quorum** |
| 1 + 1 + 1 + 1 + 1 trên năm AZ | Mất một AZ | 4/5 → **còn quorum** |

Không chọn bố trí chỉ theo số AZ: cần xem latency, network reliability, chi phí, quyền truy cập/DR và các phụ thuộc hạ tầng chung.

### 5.3. Manager latency và đường truyền quan trọng

Raft cần các manager trao đổi đủ ổn định. Một thiết kế manager trải khắp những khu vực địa lý có network delay lớn hoặc mạng dễ mất kết nối có thể tạo **độ trễ election/commit và nguy cơ mất quorum**. Không ép manager trải nhiều khu vực chỉ để gọi đó là HA khi inter-region link không phù hợp.

Đối với DR xa địa lý, có thể cần kiến trúc **nhiều cụm độc lập** và chiến lược dữ liệu/traffic chuyển vùng riêng, thay vì kéo một Raft quorum qua network không ổn định.

### 5.4. Anti-affinity của manager là trách nhiệm hạ tầng

Docker Swarm **không thể tự cứu một manager node nếu toàn bộ VM manager cùng đặt trên một hypervisor hỏng**. Việc phân tán VM, disk và network phải do tầng máy chủ/cloud/hạ tầng bảo đảm. Với service replicas, Swarm placement preferences/constraints bổ sung phân bố workload, nhưng **khác với việc bầu quorum**.

## 6. Số lượng manager khuyến nghị theo quy mô rủi ro

| Loại môi trường | Bố trí cân nhắc | Đánh đổi |
|---|---|---|
| Lab một máy | 1 manager, có thể là node duy nhất | Không có chịu lỗi manager |
| Cụm nhỏ cần HA control plane | 3 managers phân tán failure domains | Chịu 1 lỗi manager, cần ít nhất 2 sống |
| Cụm quan trọng nhiều failure domains | 5 managers khi có năng lực vận hành | Chịu 2 lỗi manager, chi phí/tài nguyên nhiều hơn |
| Cụm cần chịu 3 lỗi manager | 7 managers trong trường hợp đặc biệt | Consensus overhead/tổ chức/quản lý tăng |
| 2 hoặc 4 managers chỉ vì “dễ chia đều” | Nên xem lại topology | Không tăng fault tolerance như kỳ vọng |
| >7 manager trong một Swarm | Thông thường tránh | Quorum/consensus có thêm độ phức tạp và overhead |

**Không cần “mỗi worker là một manager”.** Worker có thể mở rộng số lượng theo workload trong khi manager set giữ gọn và ổn định. Quá nhiều manager không làm app có thêm CPU/RAM hữu ích và có thể làm Raft chậm hơn.

## 7. `drain` manager khác với `demote` manager

### 7.1. Manager role

Một node là **manager** khi nó tham gia manager consensus và điều phối. Nó có thể đồng thời mang trạng thái scheduling:

- `active`: scheduler có thể đặt task lên node.
- `pause`: không nhận task mới, các task đang có thường giữ lại theo semantics quản lý task.
- `drain`: scheduler di chuyển/ngừng những task có thể di dời khỏi node theo desired state.

Cả ba **không tự thay đổi role manager** hoặc số phiếu Raft.

### 7.2. `drain` có tác dụng gì?

~~~bash
# Chỉ là ví dụ cú pháp; phải có quorum và quyền trên cụm lab.
docker node update --availability drain MANAGER_NODE
~~~

Lệnh yêu cầu **không giữ/schedule service tasks** trên node đó, còn node vẫn là manager cho Raft nếu chưa bị demote/remove. Điều này hữu ích để manager tập trung control plane hoặc chuẩn bị bảo trì workload, nhưng:

**`drain` không xóa node khỏi manager quorum, không làm giảm N, không bảo đảm có thể tắt máy manager mà vẫn đủ vote.**

Khi node không có capacity khác cho tasks, drain có thể làm service replicas mất hoặc Pending. Do đó đừng thực hiện trên cluster đang quá tải mà không tính capacity.

### 7.3. `demote` thay role, tác động đến Raft

~~~bash
# MẪU: chỉ làm trong cửa sổ bảo trì sau khi kiểm quorum.
docker node demote MANAGER_NODE
~~~

Demote một manager thành worker làm thay đổi manager membership. Đây là thao tác **control plane quan trọng**, cần cụm có quorum và quản lý số manager sau thay đổi.

Ví dụ cụm 3 manager:

- Demote một manager hợp lệ → còn 2 manager thành viên.
- Với N=2, quorum mới là **2**, không có khả năng chịu lỗi manager.
- Nếu sau đó một trong hai manager còn lại mất, cụm sẽ **mất quorum**.
- Bởi vậy không “demote để giảm quorum” mà không có topology thay thế.

### 7.4. `promote` một worker lên manager không tự bảo đảm HA

~~~bash
# MẪU: chỉ làm khi swarm vẫn đủ quorum, node đủ điều kiện.
docker node promote WORKER_NODE
~~~

Promote cần quyền quản trị trên cluster có quorum và điều kiện network/host/cert phù hợp. Trước khi promote phải kiểm failure domain, disk, resources, network và số manager dự kiến. Thêm một manager 3→4 **không tăng mức chịu lỗi**; kế hoạch thêm manager thứ năm có thể có ý nghĩa hơn nếu cần chịu hai lỗi.

**Manager role không phải công tắc “mở cho node khỏe hơn”**. Chỉ cấp manager role cho node đáng tin cậy, được harden và giám sát.

## 8. Kết nối mạng và bảo mật Raft/overlay

### 8.1. Phân biệt các luồng Swarm

Docker Swarm mode sử dụng một số cổng/lưu lượng quan trọng theo cấu hình phổ biến:

| Cổng/protocol | Vai trò chính | Lưu ý bảo mật |
|---|---|---|
| TCP 2377 | Cluster management/control traffic tới manager | Chỉ cho các node được phép, không phơi public |
| TCP/UDP 7946 | Node discovery và giao tiếp giữa các node | Kiểm kết nối hai chiều theo topology |
| UDP 4789 | VXLAN overlay data-plane traffic | Chỉ mạng node tin cậy; không mở Internet |
| Published service ports | Client ingress vào service | Phụ thuộc load balancer/firewall/port publishing |
| SSH/TLS Engine API từ admin | Quản trị Docker host/cluster | Giới hạn identity, network và audit |

Các số port trên thuộc cấu hình Swarm phổ biến; có thể khác theo flags/daemon/network setup. **Đừng mở toàn bộ nhóm cổng Swarm ra Internet** để “chữa quorum”. Nhất là VXLAN/overlay traffic cần mạng quản trị giữa các node phù hợp và chính sách phân đoạn.

### 8.2. Raft và TLS

Swarm mode có cơ chế nhận dạng node/certificate và bảo vệ giao tiếp quản lý theo Docker Engine. Quản trị viên vẫn phải kiểm:

- Ai có thể lấy join token và quyền join manager.
- Firewall chỉ cho host/node hợp lệ kết nối management/overlay.
- Đồng bộ thời gian và quản lý vòng đời certificate để tránh sự cố xác thực.
- Rotation của credentials, CA và join tokens theo runbook.
- Host hardening, SSH/MFA và quyền Docker socket.

**Join token manager là bí mật quyền cao**; không paste output `docker swarm join-token manager` vào ticket công khai. Không tự cấp manager token cho một host chưa được kiểm định chỉ để có “thêm người vote”.

### 8.3. Mạng lỗi có thể giống manager chết

Một manager `dockerd` vẫn còn chạy nhưng:

- TCP 2377 bị chặn giữa managers.
- NIC/network partition gây gián đoạn Raft traffic.
- DNS/advertise address sai.
- Clock/certificate hoặc routing lỗi.
- CPU/disk quá tải khiến manager không phản hồi kịp.

Từ góc nhìn consensus, manager đó có thể **không đóng góp vào quorum**. Việc xử lý đúng là tìm đường lỗi và khôi phục communication, không tự khởi tạo một cụm khác cạnh cụm cũ.

## 9. Tài nguyên manager và độ bền của Raft state

### 9.1. Manager cần tài nguyên ổn định

Một manager quá tải có thể trở nên chậm dù host không tắt. Các yếu tố nên theo dõi:

- CPU/memory, độ trễ scheduler và process `dockerd`.
- Disk I/O latency, dung lượng trống và trạng thái filesystem lưu Raft.
- Network RTT, packet loss và trạng thái port/route giữa managers.
- Docker Engine version compatibility theo kế hoạch update.
- Thời gian hệ thống, certificates, log và cảnh báo lỗi manager.
- Số services/tasks/nodes và tốc độ thay đổi desired state.

**Quorum về mặt số học không đủ khi manager không thể xử lý Raft log hoặc giao tiếp ổn định.**

### 9.2. Có nên để manager chạy workload ứng dụng?

Docker có thể schedule tasks lên manager khi node ở trạng thái `active`. Tuy nhiên service nặng CPU/RAM/disk có thể cạnh tranh tài nguyên với Raft/control plane.

Với cụm có worker đủ tài nguyên, có thể dùng `drain` trên managers **sau khi đánh giá** để hạn chế đặt app tasks. Điều này giúp quản lý ổn định hơn, nhưng không sửa những lỗi có nguyên nhân ở network/disk/daemon và không tăng quorum.

Đặc biệt **không drain tất cả manager rồi phát hiện service DB quan trọng chỉ được placement trên managers**. Rà soát constraint, capacity và persistent volumes trước.

### 9.3. Raft state không phải image/data backup

Đường dữ liệu Swarm trên Docker Engine Linux thường nằm trong vùng dữ liệu Docker ở thư mục `/var/lib/docker/swarm` hoặc đường tương ứng với cấu hình daemon. Nội dung bao gồm dữ liệu quản lý nhạy cảm; **không sửa/xóa bằng tay** hoặc đồng bộ nửa chừng không nhất quán.

Một bản backup Swarm manager state **không sao chép image store, named volumes và dữ liệu database** của tất cả workers. Kế hoạch DR cần cả **cluster metadata** lẫn **application state** và registry artifacts.

## 10. Bảo trì manager khi cluster vẫn có quorum

### 10.1. Trước bảo trì, hãy tính lại “ngưỡng an toàn”

Ví dụ cụm 3 manager:

~~~text
Trước bảo trì: 3/3 reachable, Q=2, F=1
Đưa một manager offline: 2/3 reachable, Q=2, F còn lại=0
Bất kỳ manager thứ hai lỗi: 1/3 < Q → mất quorum
~~~

Vì thế **bảo trì tuần tự** từng manager với health checks giữa mỗi bước thường an toàn hơn việc reboot đồng thời nhiều manager. Nếu Swarm đã mất một manager, **không** bảo trì tiếp manager thứ hai mà không khôi phục quorum/failure budget.

### 10.2. Quy trình bảo trì tuần tự ở mức thiết kế

1. Kiểm đúng Docker context/manager cluster identity.
2. Kiểm membership N, quorum Q và số manager `Reachable`.
3. Kiểm leader và manager nào sẽ được bảo trì.
4. Kiểm network, disk, Raft/daemon logs và backup/rollback.
5. Kiểm service tasks trên manager và sức chứa workers; drain nếu được phép và phù hợp.
6. Dùng quy trình OS/Docker update đã duyệt trên **một manager tại một thời điểm**.
7. Đợi manager trở lại `Reachable` hoặc leader ổn định sau election.
8. Xác nhận quorum/cluster control và kiểm business endpoints.
9. Chỉ khi đã phục hồi fault budget mới bảo trì manager tiếp theo.

Không đưa lệnh reboot/force removal vào checklist lab để người học vô tình tác động tới cluster chung.

### 10.3. Thời điểm nguy hiểm với manager leader

Bảo trì leader có thể kích hoạt bầu leader mới. Nếu vẫn còn quorum, Raft có thể phục hồi, nhưng control-plane API có thể bị gián đoạn ngắn. Với automation CI/CD, cần retry/backoff theo loại lỗi, tránh gửi nhiều thay đổi trùng lặp trong lúc leader chuyển giao.

Không cố giữ một leader cố định bằng mọi giá: leader election là cơ chế thiết kế của Raft. Quan trọng là **còn quorum và healthy manager set**.

## 11. Thay một manager bị lỗi: không làm giảm HA vô tình

### 11.1. Thay thế có kế hoạch khi còn quorum

Ví dụ cụm có 3 manager, một manager cũ cần thay. Có thể cân nhắc đưa một worker/host mới khỏe lên làm manager để duy trì số lượng và phân bố fault domain, sau đó demote/remove manager cũ theo quy trình. Nhưng **thứ tự cụ thể** cần xét kỹ sự chuyển tiếp số lượng N.

~~~text
3 managers → add/promote một manager mới → 4 managers
4 managers → demote manager cũ → 3 managers
~~~

Trong giai đoạn 4 managers, quorum là **3**, nghĩa là phải có **ít nhất 3 manager liên thông**. Nếu manager cũ đang unreachable và chỉ hai manager cũ có thể bỏ phiếu, thay đổi 3→4 có thể là kế hoạch nguy hiểm nếu manager mới chưa hoàn thành membership và reachable đúng cách. Không chạy các bước khi chưa xác định tình trạng thực và có runbook phù hợp.

### 11.2. Không remove manager mất kết nối theo phản xạ

`docker node rm --force` hoặc các thao tác remove member có ý nghĩa riêng và có thể thay đổi cluster membership/metadata. Không dùng nó như câu lệnh “sửa lỗi manager down” chung. Cần phân biệt:

- Node không đến được do mạng tạm thời.
- Node hỏng hẳn và đã bị cô lập.
- Cụm còn đủ quorum để thay đổi membership hợp lệ.
- Node có thể quay lại với state/certificate cũ.
- Một manager cũ sau khôi phục có nguy cơ xuất hiện cùng một manager replacement nếu không kiểm soát identity.

**Trước mọi thay đổi manager membership**, kiểm trạng thái Raft, logs, quyền host, nguồn dữ liệu backup và kế hoạch tránh hai nguồn quản trị cùng tồn tại.

### 11.3. Vì sao không đổi tất cả manager đồng thời?

Đổi certificate/Engine/VM trên toàn bộ managers cùng lúc có thể khiến cụm mất quorum, thậm chí khi mỗi thay đổi riêng lẻ đều hoạt động. Với cụm 3, maintenance budget chỉ một manager. Cần **rolling operation**, monitor leader/quorum và rollback.

## 12. Quan sát trạng thái manager bằng CLI (chỉ đọc)

### 12.1. Chạy từ một manager có quyền phù hợp

~~~bash
docker context show
docker info --format 'localNode={{.Swarm.LocalNodeState}} control={{.Swarm.ControlAvailable}} managers={{.Swarm.Managers}} nodes={{.Swarm.Nodes}}'
docker node ls
~~~

`docker node ls` yêu cầu chạy qua một **manager có khả năng đáp ứng Engine API/Swarm control**. Nếu hiện tại bạn đang điều khiển worker, lệnh có thể bị từ chối dù worker vẫn chạy tasks bình thường. Đừng coi điều đó là bằng chứng duy nhất Swarm đã mất quorum.

### 12.2. Đọc output mẫu

~~~text
ID          HOSTNAME   STATUS  AVAILABILITY  MANAGER STATUS
...         manager-a  Ready   Active        Leader
...         manager-b  Ready   Active        Reachable
...         manager-c  Down    Active        Unavailable
...         worker-1   Ready   Active
~~~

Đây là **ví dụ diễn giải**, không phải output thật từ cụm người học. Trong cụm ba manager, manager-c mất nhưng manager-a/b liên thông → **2/3 đạt quorum**. Cột `AVAILABILITY=Active` của manager-c chỉ nói đến scheduling policy, **không có nghĩa manager-c đang có mặt hoặc bỏ phiếu**.

### 12.3. Chi tiết một node

~~~bash
# MẪU chỉ đọc, thay tên bằng node ID/hostname thực.
docker node inspect MANAGER_NODE --pretty
docker node ps MANAGER_NODE
~~~

`docker node ps` giúp xem task assignments trên node đó; không dùng output này để đo quorum. Nếu control plane mất quorum, cả lệnh inspect/list có thể lỗi, cần kết hợp host logs/monitoring hoặc out-of-band access theo runbook.

### 12.4. Kiểm service và tasks

~~~bash
docker service ls
docker service ps SERVICE_NAME --no-trunc
docker info --format 'swarm={{.Swarm.LocalNodeState}}'
~~~

`SERVICE_NAME` là placeholder. Kiểm desired replicas vs running tasks và trạng thái errors. Một service báo `3/3` qua cache/quan sát cũ không thể thay cho end-to-end health và kiểm quorum.

### 12.5. Mẫu thông tin cảnh báo

| Chỉ số/sự kiện | Khi nào cảnh báo? | Tại sao? |
|---|---|---|
| Reachable managers vs quorum | Số reachable ≤ Q hoặc gần ngưỡng Q | Nguy cơ mất control plane |
| Leader thay đổi nhiều lần | Election churn bất thường | Network/disk/CPU hoặc manager instability |
| Manager offline kéo dài | Fault budget không được khôi phục | Lần lỗi tiếp theo có thể mất quorum |
| Disk đầy / I/O cao | Raft log và daemon bị chậm | Có thể không commit state |
| TCP 2377 loss/latency | Manager communication không ổn định | Reachable không còn tương ứng máy “Up” |
| Certificate hết hạn/clock drift | Xác thực node gián đoạn | Manager không tham gia ổn định |
| Service replicas thiếu | Desired ≠ running kéo dài | App HA có thể đã suy giảm |
| External endpoint lỗi | Business SLO fail | Cụm có quorum nhưng dịch vụ có thể down |

**Nếu reachable == quorum**, cluster đang hoạt động nhưng **không còn fault budget cho lỗi manager bổ sung**. Nếu reachable nhỏ hơn quorum, đã mất quorum. Đây là ngưỡng cảnh báo đáng chú ý hơn việc chỉ kiểm toàn bộ node “Ready” hay không.

## 13. Lab A — Xem quorum trên một Swarm lab mà không thay đổi cluster

Lab chỉ dùng lệnh đọc thông tin. **Không khởi tạo, rời cụm, tắt máy, demote/promote manager hoặc cập nhật service**. Nếu không có cụm lab được cấp phép, làm phần tính toán ở Lab B và đọc output mẫu.

### 13.1. Xác nhận đúng Docker Engine trước

~~~bash
docker context show
docker version
docker info --format 'swarm={{.Swarm.LocalNodeState}} control={{.Swarm.ControlAvailable}}'
~~~

Nếu `swarm=inactive`, không tự chạy `docker swarm init` trên Docker host dùng chung. Nếu `control=false`, bạn có thể đang ở worker hoặc một Engine không có quyền quản trị; chuyển sang một manager context **được cấp phép**.

### 13.2. Quan sát members và leader

~~~bash
docker node ls
docker info --format 'managers={{.Swarm.Managers}} nodes={{.Swarm.Nodes}}'
~~~

Ghi N và tính `Q=floor(N/2)+1`. Đối chiếu cột `MANAGER STATUS` để biết leader và những manager reachable. Cẩn trọng nếu output được đọc trong thời điểm election/partition; dùng monitoring/logs bổ sung để đánh giá ổn định.

### 13.3. Kiểm service để tách control và application

~~~bash
docker service ls
docker service ps SERVICE_NAME --no-trunc
~~~

Chỉ dùng tên service thực được quyền quan sát. Không dùng `docker service scale` hoặc `docker service update` để “thử xem quorum còn không”: đó là thao tác **ghi trạng thái** có thể tác động workload.

### 13.4. Mẫu phiếu thu thập

~~~text
Cluster / Docker context: [điền]
Ngày giờ đo: [điền]
Manager membership (N): [điền]
Quorum cần (Q): [điền]
Manager reachable: [điền]
Leader observed: [điền]
Fault budget còn: reachable - Q
Workers/tasks healthy?: [điền]
Business endpoint test: [điền]
Kết luận: control plane / data plane / service availability
~~~

**Fault budget còn** tại thời điểm quan sát là số reachable managers có thể mất thêm trước khi xuống dưới Q trong một membership không đổi; không phải F của cấu hình nguyên vẹn nếu đã có lỗi trước đó.

## 14. Lab B — Tính quorum và diễn tập các kịch bản lỗi trên giấy

Lab này **không cần cụm Swarm** và không chạy bất kỳ lệnh nào thay đổi Docker Engine. Mục tiêu là kiểm tra tư duy “N là membership đã cấu hình, không phải số máy còn chạy”.

### 14.1. Tính bằng shell POSIX ở môi trường học

Trong shell có cú pháp POSIX (Linux/macOS, hoặc Bash/WSL trên Windows):

~~~sh
for N in 1 2 3 4 5 6 7; do
  Q=$((N / 2 + 1))
  F=$((N - Q))
  printf 'managers=%s quorum=%s max_failures=%s\n' "$N" "$Q" "$F"
done
~~~

Dự kiến:

~~~text
managers=1 quorum=1 max_failures=0
managers=2 quorum=2 max_failures=0
managers=3 quorum=2 max_failures=1
managers=4 quorum=3 max_failures=1
managers=5 quorum=3 max_failures=2
managers=6 quorum=4 max_failures=2
managers=7 quorum=4 max_failures=3
~~~

**Đây là tính toán thuần túy**, không liên hệ tới cluster đang chạy. Nếu dùng PowerShell, có thể tính thủ công theo công thức hoặc viết expression theo cú pháp PowerShell riêng.

### 14.2. Kịch bản A: ba manager, một manager mất

~~~text
Membership ban đầu: A, B, C   → N=3, Q=2
A=Leader, B=Reachable, C=Down
Reachable: A, B = 2           → có quorum
Fault budget còn: 2 - 2 = 0
~~~

Hỏi: có nên reboot A ngay để thử update Docker Engine không? **Không**. Khi A offline, chỉ B còn vote, xuống dưới quorum. Cần khôi phục C trước hoặc dùng kế hoạch bảo trì được phê duyệt.

### 14.3. Kịch bản B: năm manager, hai manager mất

~~~text
Membership: A, B, C, D, E  → N=5, Q=3
Reachable: A, C, E         → 3/5, còn quorum
Fault budget còn: 3 - 3 = 0
~~~

Cụm còn quản trị được nhưng **sát ngưỡng mất quorum**. Không bảo trì thêm manager; ưu tiên khôi phục redundancy.

### 14.4. Kịch bản C: năm manager bị partition 2–2–1

~~~text
Partition 1: A, B  → 2/5
Partition 2: C, D  → 2/5
Partition 3: E     → 1/5
Quorum cần: 3
~~~

Không phần nào đạt quorum, mặc dù cả năm VM có thể vẫn chạy. Điều tra network trước; không tạo nhiều cluster mới từ những partition.

### 14.5. Kịch bản D: mất một AZ nhưng worker còn chạy

~~~text
5 managers trên 3 AZ: 2 / 2 / 1
Mất AZ chứa 2 manager → còn 3/5 quorum
Worker apps còn nằm trong các AZ khác
~~~

Control plane có thể còn quorum, nhưng **business service không tự bảo đảm HA** nếu load balancer hoặc database primary nằm trong AZ lỗi.

### 14.6. Bảng ghi kết quả

| Kịch bản | N | Q | Reachable cùng partition | Quorum? | Có thể scheduling? | App chắc còn phục vụ? |
|---|---:|---:|---:|---|---|---|
| A: 3 managers, mất 1 | 3 | 2 | 2 | Có | Có thể khi control plane ổn định | Không chắc |
| B: 5 managers, mất 2 | 5 | 3 | 3 | Có | Có thể nếu còn tài nguyên | Không chắc |
| C: 5 managers, 2–2–1 | 5 | 3 | Nhóm lớn nhất 2 | Không | Không nên kỳ vọng | Task có thể còn chạy |
| D: 5 managers mất AZ chứa 2 | 5 | 3 | 3 | Có | Có thể | Còn tùy dependencies |
| E: 3 managers, mất 2 | 3 | 2 | 1 | Không | Không | Task có thể còn chạy |

**“Có thể” không đồng nghĩa chắc chắn.** Ứng dụng còn phụ thuộc worker, overlay, ingress, storage và chính bản thân tiến trình.

## 15. Lab C — Diễn tập bảo trì manager, không tắt node thật

Lab này dùng sơ đồ cụm giả lập **A/B/C**, mỗi manager ở một failure domain. Mọi bước là tabletop exercise. Không chạy `docker node demote`, `docker swarm leave`, `docker node rm` hoặc stop service trên cluster chung.

### 15.1. Trạng thái ban đầu

~~~text
Manager A: Leader,     Ready, reachable
Manager B: Reachable,  Ready
Manager C: Reachable,  Ready
Worker W1/W2/W3: Ready
Quorum: 2/3
Maintenance target: B
~~~

Phiếu chuẩn bị:

~~~text
Change ID: SWARM-MAINT-EXAMPLE
Cluster / owner: [điền]
Target manager: B
Raft N/Q: 3 / 2
Reachable before: 3
Fault budget before: 3 - 2 = 1
Manager roles and scheduling availability: [điền]
Services on B: [điền]
Backup and rollback: [điền]
Approval: [điền]
~~~

Đây là mẫu ghi nhận, không phải bằng chứng đã hoàn thành bảo trì.

### 15.2. Đánh giá khi B cần reboot

| Thời điểm | A | B | C | Quorum và hành động |
|---|---|---|---|---|
| Trước bảo trì | Reachable | Reachable | Reachable | 3/3, fault budget 1 |
| Trong bảo trì B | Reachable | Offline | Reachable | 2/3, đủ quorum nhưng budget 0 |
| Khi B phục hồi | Reachable | Reachable | Reachable | 3/3, có thể xét node khác |
| Nếu A mất lúc B offline | Offline | Offline | Reachable | 1/3, mất quorum; dừng thay đổi |

Nếu trước bảo trì đã thấy C `Unavailable`, **không bắt đầu reboot B**; ưu tiên điều tra C.

### 15.3. `drain` giúp điều gì?

Nếu B đang chạy API tasks, có thể lập kế hoạch drain trước reboot **nếu đủ capacity trên các node còn lại**. Nhưng drain chỉ tác động scheduling tasks, **không loại B khỏi Raft membership**. B vẫn được tính trong N khi tính quorum.

### 15.4. Kiểm chứng sau khi B quay lại

Ở môi trường lab được cấp quyền:

~~~bash
docker node ls
docker info --format 'managers={{.Swarm.Managers}} nodes={{.Swarm.Nodes}}'
docker service ls
~~~

Ngoài các lệnh chỉ đọc, cần theo dõi application endpoints, task replica health, overlay và logs. Chỉ hoàn tất change khi control plane, business service và fault budget đã phục hồi.

### 15.5. Quy tắc dừng ngay

Dừng maintenance nếu:

- Reachable managers đang bằng quorum và thao tác sẽ làm mất một vote.
- Leader election kéo dài hoặc manager status bất ổn.
- Có lỗi certificate, disk I/O hoặc network giữa managers.
- Ứng dụng thiếu replicas/vượt SLO.
- Không còn phương án rollback hoặc backup được xác nhận.

**Lịch bảo trì không cho phép bỏ qua quorum.**

## 16. Khi mất quorum: chẩn đoán trước khi khôi phục

### 16.1. Phân biệt sự cố tạm thời và mất đa số thực sự

Nếu `docker node ls` lỗi, chưa thể kết luận mất quorum. Có thể:

- CLI đang kết nối worker thay vì manager hoặc context sai.
- Manager đang bầu lại leader tạm thời.
- Daemon restart, CPU/disk quá tải hoặc host mất kết nối.
- TCP 2377/route/firewall hỏng giữa managers.
- Certificate/clock/identity làm node không chấp nhận nhau.
- Manager VM hỏng nhưng có node khác vẫn chạy.
- Cả nhóm VM còn hoạt động nhưng network bị phân hoạch.

Đầu tiên kiểm **out-of-band** ở các manager host được cấp quyền: daemon status, disk, CPU/RAM, Raft/network logs, TLS/certificate, network và hạ tầng.

### 16.2. Quy trình ưu tiên

1. **Ngừng thay đổi cụm** và dừng rolling maintenance.
2. Xác nhận cluster identity và manager membership từ inventory/log trước lỗi.
3. Tính quorum trên **membership trước sự cố**, không chỉ số host reachable.
4. Xác định manager sống và kết nối thực sự giữa chúng.
5. Ưu tiên khôi phục network/firewall/route hoặc manager tạm dừng.
6. Bảo vệ các task/dữ liệu còn chạy, kiểm business health.
7. **Không demote/remove/promote ngẫu nhiên** khi Raft không commit được.
8. Nếu không thể phục hồi đa số cũ, dùng quy trình DR được phê duyệt.
9. Sau khôi phục, xây lại manager redundancy và kiểm app/volumes/ingress.

### 16.3. Partition: nguy cơ tạo hai nguồn quản lý

Khi mạng bị phân hoạch, nhóm có **đa số** nếu tồn tại là nhóm có thể tiếp tục theo Raft. **Không tạo cụm mới từ phía thiểu số khi phía đa số còn hoạt động**.

Nếu khởi tạo khẩn cấp từ phần thiểu số mà không cô lập phần còn lại, có nguy cơ hai nguồn control plane cùng thao tác những workload/volumes, gây trạng thái không nhất quán và ảnh hưởng dữ liệu. Recovery đòi hỏi **một nguồn thẩm quyền duy nhất**.

## 17. `--force-new-cluster`: chỉ là phương án DR cuối cùng

### 17.1. Lệnh có ý nghĩa gì?

Docker hỗ trợ phục hồi Swarm từ **manager survivor** trong kịch bản mất quorum không thể sửa bằng cách khôi phục managers cũ. Một cú pháp được Docker tài liệu hóa là:

~~~bash
# CHỈ MINH HỌA LỆNH QUẢN TRỊ NGUY HIỂM — KHÔNG CHẠY TRONG LAB.
docker swarm init --force-new-cluster
~~~

Tùy cấu hình, admin có thể cần truyền advertise address đúng. Lệnh đặt lại membership/quorum management dựa trên state của manager còn sống, **không phục hồi database volume, không tự sửa app và không chứng minh cluster mới nhất quán với nguồn cũ**.

### 17.2. Điều kiện trước khi cân nhắc

- Quorum cũ đã mất thực sự và **không thể khôi phục đúng hạn** qua sửa network/managers.
- Survivor còn state phù hợp, đã kiểm khả năng bảo toàn/backup dữ liệu.
- **Không có nhóm managers khác vẫn giữ quorum/leader hợp lệ**.
- Các manager cũ được cô lập, tránh trở lại gây hai hướng quản trị.
- Có inventory service, secrets, configs, images, certificates và dữ liệu ứng dụng.
- Có incident/change approval, người ra quyết định và runbook từng bước.
- Có kế hoạch **khôi phục 3/5 managers** và xác minh nghiệp vụ sau DR.

### 17.3. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| “Force-new-cluster chỉ restart Docker” | Là thao tác DR thay đổi manager membership/quorum |
| “Một manager đủ HA lâu dài” | Một manager chịu lỗi 0 |
| “Cứ partition là force” | Có thể tạo hai nguồn quản trị nếu cluster cũ còn chạy |
| “Worker đã có toàn bộ dữ liệu” | Volumes/database cần cơ chế riêng |
| “Raft replicated thì không cần backup” | Replication không thay backup/DR |
| “Chạy trên worker bất kỳ” | Cần manager survivor có state phù hợp |
| “Sau recovery mọi service sẽ khỏe” | Phải test tasks, ingress, secrets, DB và storage |

### 17.4. Sơ đồ trình tự DR

~~~mermaid
flowchart TD
    NOQ["Phát hiện mất quorum"] --> CHECK["Xác minh membership, network và survivor"]
    CHECK --> RESTORE{"Có thể phục hồi đa số cũ an toàn?"}
    RESTORE -->|"Có"| REPAIR["Sửa mạng hoặc manager, xác minh quorum"]
    RESTORE -->|"Không"| APPROVAL["Duyệt DR, bảo toàn state, cô lập manager cũ"]
    APPROVAL --> RECOVER["Khôi phục trên survivor<br/>theo runbook"]
    RECOVER --> TEST["Đối chiếu services, tasks, secrets, network và DB"]
    TEST --> REDUNDANCY["Khôi phục manager redundancy"]
    REDUNDANCY --> BUSINESS["Kiểm SLO, ingress, backup và alerts"]
~~~

Sơ đồ là **khung ra quyết định**, không phải checklist được phép thực thi trên production bằng cách copy trực tiếp.

## 18. Sao lưu, autolock và Raft state

### 18.1. Hai loại dữ liệu phải bảo vệ riêng

**Control-plane state:** thông tin Swarm/Raft manager tại vùng dữ liệu Docker (trên Linux thường liên quan `/var/lib/docker/swarm`), gồm metadata quản lý và vật liệu mật mã nhạy cảm.

**Application data:** named volumes, bind mounts, PostgreSQL/Redis state, artifacts/registry, cấu hình ứng dụng và secrets trong các hệ thống khác.

Chỉ backup Raft directory mà không backup PostgreSQL **không thể khôi phục toàn bộ ứng dụng**.

### 18.2. Cần bản backup nhất quán

Tài liệu Docker hướng dẫn backup Swarm manager state, thường yêu cầu tạo bản sao **nhất quán** bằng cách dừng Docker Engine trên **một manager được chọn** trong kế hoạch phù hợp, tùy phiên bản và storage setup.

Với cluster ba managers, dừng một manager để backup giảm còn **2/3 reachable** và fault budget bằng 0. Không tiến hành thêm maintenance manager trong cùng cửa sổ.

**Không copy tùy tiện Raft state khi daemon đang ghi rồi gọi là backup an toàn.** Cần kiểm consistency, encryption/key handling và thực hành restore trên cụm cách ly.

### 18.3. Autolock và unlock key

Swarm hỗ trợ **autolock** nhằm yêu cầu unlock key khi restart manager, giảm rủi ro khóa quản lý được dùng tự động sau khi máy khởi động. Cần lưu unlock key bằng secret management/escrow đúng chính sách và có phương án người được ủy quyền lấy lại khi khẩn cấp.

Những công cụ như `docker swarm unlock-key` có thể **hiển thị giá trị rất nhạy cảm**; không đưa output lên CI logs, ticket công khai, image, chat hoặc source. Thao tác bật autolock như `docker swarm update --autolock=true` cũng làm thay đổi chính sách cụm, cần runbook và approval riêng.

Nếu autolock đã bật mà mất unlock key, phục hồi có thể khó khăn ngay cả khi ổ đĩa còn nguyên.

### 18.4. Diễn tập restore cô lập

Một backup chỉ có giá trị khi có thể restore:

- Lên môi trường DR độc lập, không nối nhầm production cluster.
- Bằng phiên bản Engine/storage và keys tương thích.
- Đúng service/secret/config/node membership theo hồ sơ cần khôi phục.
- Có image digests và bản sao data volumes riêng.
- Có kế hoạch cấp lại node identity/cert và xử lý node cũ.
- Đo được RTO/RPO và ghi kết quả tập diễn tập.

**Không restore Raft state cũ đè lên manager production đang chạy** chỉ để kiểm backup.

## 19. Quorum manager và service high availability

### 19.1. Replicas là desired state, chưa phải chứng nhận HA

~~~yaml
# MẪU Docker Swarm stack; không chạy nếu image/topology chưa được phê duyệt.
version: "3.8"
services:
  api:
    image: registry.example.com/team/api:2.7.0
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
      update_config:
        parallelism: 1
        delay: 10s
        failure_action: rollback
        order: start-first
      placement:
        preferences:
          - spread: node.labels.zone
    ports:
      - target: 8080
        published: 18088
        protocol: tcp
        mode: ingress
~~~

Giải thích:

- `replicas: 3` yêu cầu scheduler duy trì ba tasks khi control plane có quorum và các nodes đủ điều kiện.
- `spread: node.labels.zone` là placement **preference** theo nhãn zone đã gán, **không bảo đảm** mỗi replica ở AZ khác nhau.
- `parallelism: 1` kiểm số tasks được update cùng lúc theo cơ chế Swarm.
- `failure_action: rollback` có thể rollback nếu Swarm phát hiện update failure theo policy/monitoring; **không thay readiness test end-to-end**.
- `order: start-first` có thể tăng task count tạm thời, nên cần capacity dư và phù hợp published-port/placement constraints.
- `mode: ingress` dùng Swarm ingress routing mesh theo network và firewall, **không tự bảo đảm client ingress hay app healthy**.

Image reference trong mẫu không phải artifact đã kiểm duyệt; production cần pin digest, scanning/signatures, user/secret/capability controls và thử trên phiên bản Engine thật.

### 19.2. `docker stack deploy` khác `docker compose up`

~~~bash
# MẪU THAO TÁC GHI — KHÔNG CHẠY TRONG LAB QUORUM.
docker stack deploy -c stack.yaml appstack
~~~

`docker stack deploy` khai báo Swarm services bằng một tập tính năng Compose mà stack hỗ trợ; `docker compose up` quản lý project containers trên một Engine và không tự là Swarm deployment. Stack deploy **không tự build images từ Dockerfile**: nên build bằng CI/BuildKit, scan/sign/push registry đã duyệt, rồi deploy artifact đúng digest.

### 19.3. Nếu mất quorum giữa rolling update

Update là chuỗi thay đổi task desired state. Nếu mất quorum khi đang update, một số tasks đã chuyển version có thể còn chạy, còn các bước chưa schedule không hoàn thành. **Không giả định rollback sẽ tự chạy trọn vẹn** khi control plane bị gián đoạn.

Cần khôi phục quorum, sau đó xem **actual task versions, replicas, ingress và application health**; chỉ reconcile tiếp dưới runbook.

### 19.4. Placement theo failure domains

Có ba API replicas nhưng tất cả trên cùng worker/hypervisor/storage không tạo HA. Cần:

- Đặt worker labels/placement phù hợp fault domains.
- Có spare capacity/reservations cho rescheduling.
- Thiết kế ingress/load balancer và kiểm readiness.
- CPU/memory/PIDs limits phù hợp (limits không cấp riêng tài nguyên vật lý).
- Graceful shutdown và connection drain khi update.
- Quy trình secrets/config changes, rollback image/schema.
- Data storage và replication riêng nếu stateful.

**Quorum giữ khả năng điều phối; deployment topology và dependencies quyết định tính sẵn sàng nghiệp vụ.**

## 20. Stateful workload: Raft không tự làm PostgreSQL hay Redis HA

### 20.1. Swarm Raft metadata khác database replication

PostgreSQL container gắn named volume cục bộ trên worker W1 **không tự có bản sao dữ liệu** khi Swarm đặt task lên worker W2. Khi PostgreSQL được reschedule:

- Volume cùng tên ở W2 có thể là **một volume khác**.
- App có thể không tìm thấy dữ liệu hoặc tạo một database trống nếu cấu hình không bảo vệ.
- PostgreSQL promotion/failover cần cơ chế replication và storage riêng.
- Kể cả manager quorum 5/5, điều đó **không bảo đảm RPO bằng 0**.

~~~mermaid
flowchart LR
    CLIENT["Client"] --> IN["Ingress / reverse proxy"]
    IN --> API1["API replica 1"]
    IN --> API2["API replica 2"]
    IN --> API3["API replica 3"]
    API1 --> DB["Primary database"]
    API2 --> DB
    API3 --> DB
    DB --> DISK["Một volume / storage domain"]
    M["Swarm manager Raft quorum"] -.->|"Schedules tasks"| API1
    M -.-> API2
    M -.-> API3
~~~

Nếu database hoặc storage domain hỏng, tất cả API replicas có thể trả 500/timeout. Kết quả `docker service ls` báo `3/3` vẫn không đủ chứng minh nghiệp vụ đạt SLO.

### 20.2. Những biện pháp bổ sung

- Database replication/failover phù hợp yêu cầu consistency/RPO.
- Volume placement, node identity, storage driver/plugin được tổ chức hỗ trợ.
- Backup và **restore test**, không chỉ backup job thành công.
- Phân vùng network và secrets đúng vai trò.
- Graceful shutdown và schema migration tương thích với rollback.
- Kiểm ứng dụng thật qua request nghiệp vụ, không chỉ số task đang chạy.

Đừng sửa vấn đề DB bằng cách thêm manager. **Manager HA và data HA là hai bài toán khác nhau.**

## 21. Quorum, bảo mật và khả năng phục hồi là những lớp khác nhau

| Lớp | Mục tiêu | Không suy ra |
|---|---|---|
| Manager Raft quorum | Control plane đồng thuận trạng thái | Business SLA |
| Scheduler/replicas | Duy trì desired tasks | Replication dữ liệu |
| Overlay/routing mesh | Định tuyến network giữa tasks | Cloud firewall/ingress đúng |
| Image provenance/signature | Có bằng chứng nguồn artifact | Mã không có lỗi |
| UID/capabilities/seccomp | Giới hạn hành động process | Database HA |
| Secrets/certificates | Xác thực và bảo vệ credentials | Không mất manager |
| Cgroup CPU/memory/PIDs | Hạn chế tiêu thụ tài nguyên | Có capacity dự phòng |
| Backup/DR | Khôi phục sau lỗi lớn | Không cần quorum khi bình thường |

### 21.1. Quorum tốt không cho phép nới quyền bảo mật

Manager có quyền điều khiển Docker Engine là thành phần nhạy cảm. Không:

- Cấp SSH hoặc Docker socket cho mọi ứng dụng vì cụm “có HA”.
- Đưa join-token manager hoặc Swarm unlock key vào image/Compose environment.
- Mở TCP 2377 hoặc UDP VXLAN ra Internet.
- Dùng Docker Engine API plaintext và token quản trị không rotate.
- Đặt mọi manager cùng hypervisor hoặc shared disk không có fault isolation.
- Thêm manager node từ image/host chưa được harden và kiểm duyệt.

Cần IAM, giới hạn network, bảo vệ certificate/key lifecycle, audit, separation of duties và backup an toàn.

### 21.2. Multi-cluster DR không phải nhân manager vô hạn

Đối với hệ thống rất quan trọng hoặc cần disaster recovery ở vùng địa lý khác, có thể cân nhắc **nhiều Swarm clusters độc lập** thay vì trải một Raft quorum qua đường mạng xa có latency/partition lớn. Kiến trúc nhiều cụm cần quản lý:

- Promotion image digest, config và secrets giữa cụm.
- Data replication và conflict resolution khi cùng truy cập state.
- DNS/load balancer failover và health checking.
- Mô hình single-writer/fencing để tránh ghi dữ liệu song song khi partition.
- Runbook chuyển lưu lượng, kiểm RTO/RPO và rollback.

Đó là thiết kế hệ thống cấp cao, không chỉ thay đổi giá trị N.

## 22. Bảng sự cố thường gặp: triệu chứng và cách xử lý

| Triệu chứng | Giải thích có thể | Nên kiểm tra | Không làm ngay |
|---|---|---|---|
| `docker node ls` lỗi | CLI gọi worker, manager unreachable hoặc quorum issue | Context, role, logs, membership | Force-new-cluster |
| Manager ping được nhưng `Unavailable` | Raft/TLS/network/disk/daemon bất ổn | TCP 2377, cert, clock, CPU/disk | Mở toàn bộ firewall |
| 3 managers, 1 Down | 2/3 vẫn có quorum; budget 0 | Leader và remaining reachable | Reboot manager tiếp |
| 3 managers, 2 Down | Mất quorum | Network/host restoration trước | Scale/promote ngẫu nhiên |
| 5 managers chia 2–2–1 | Không có nhóm đạt 3/5 | Network partition | Khởi tạo nhiều cluster |
| Còn quorum nhưng API lỗi | Worker/app/network/database/ingress | Service tasks, logs và business probes | Thêm manager vô điều kiện |
| Service 3/3, DB unavailable | Stateful dependency lỗi | Volume, DB health/replication | Tin Raft đã copy database |
| Drain manager làm thiếu replicas | Tasks bị constraint hoặc thiếu capacity | Placement, reservations, worker health | Demote manager |
| `docker service update` đứng | Raft/election hoặc update constraints | Quorum, task states, rollout health | Restart đồng loạt nodes |
| Leader thay liên tục | Network/CPU/disk/cert instability | Raft/daemon logs và hạ tầng | Cố chỉ định leader thủ công |
| Disk Raft đầy/chậm | Manager không commit ổn định | Disk space/latency, engine logs | Xóa `/var/lib/docker/swarm` |
| Sau DR chỉ còn 1 manager | Control phục hồi nhưng mất HA | Tái dựng 3/5 managers | Duy trì một node mãi |
| Key/backup bị mất | Autolock/state recovery có vấn đề | Key escrow/restore test | Vô hiệu hóa bảo mật tùy tiện |
| Stack deploy không build image | `docker stack deploy` không tự build | CI/registry và image reference | Nghĩ `build:` chạy như Compose local |
| Mất quorum giữa update | Update có thể dở dang | Quorum và versions tasks thực | Tin rollback tự hoàn tất |

## 23. Runbook vận hành quorum và phản ứng sự cố

### 23.1. Trong trạng thái bình thường

1. Có 3 hoặc 5 managers theo mục tiêu chịu lỗi, phân bố failure domains.
2. Monitor leader election, reachable managers, disk, certificate và network.
3. Bảo vệ manager join tokens, Swarm unlock key và các bản backup.
4. Test application endpoints, dữ liệu dependencies và worker capacity.
5. Ghi N/Q/failure budget và ownership của cụm.
6. Kiểm backup/restore và bài diễn tập thay manager định kỳ.
7. Giữ maintenance tuần tự; không thay đổi nhiều managers vượt fault budget.

### 23.2. Checklist trước bảo trì

~~~text
[ ] Xác nhận Swarm/context/host và change ID
[ ] Kiểm N, Q, reachable, leader và fault budget
[ ] Kiểm failure domains, manager network và Docker daemon
[ ] Rà soát services trên manager, worker capacity, cần drain không?
[ ] Có backup/restore và out-of-band access đã kiểm
[ ] Có stop conditions, rollback và người chịu trách nhiệm
[ ] Có approval và giám sát business SLO
~~~

Nếu reachable == Q, **không còn budget để bảo trì thêm một manager**. Đây là một cảnh báo vận hành thực tế, ngay cả khi CLI báo cluster vẫn còn quorum.

### 23.3. Khi mất manager nhưng còn quorum

~~~text
1. Ghi incident và manager/failure domain bị lỗi
2. Xác minh reachable >= Q, leader ổn định
3. Dừng các bảo trì manager còn lại
4. Kiểm host, network, disk, certificate và daemon
5. Khôi phục manager cũ hoặc thay thế theo runbook
6. Đảm bảo membership và fault-domain balance trở lại đúng mức
7. Kiểm task replicas, ingress, volume và business requests
8. Đóng incident với before/after evidence
~~~

### 23.4. Khi mất quorum

~~~text
1. Đóng băng deployment và membership changes
2. Giữ workload/data còn chạy, không prune hoặc xóa volume
3. Xác minh cluster membership, network partition và survivors
4. Ưu tiên phục hồi kết nối/manager cũ an toàn
5. Nếu không thể, yêu cầu approval DR trên manager survivor
6. Cô lập managers cũ theo runbook, tránh hai authority
7. Khôi phục control plane từ state/backup được duyệt
8. Kiểm desired state vs actual tasks, secrets, ingress, DB
9. Tái lập 3/5 manager và kiểm failure-domain independence
10. Kiểm alerts, backup, SLO, cập nhật nguyên nhân gốc
~~~

Không thực hiện DR chỉ bằng cách copy một lệnh từ bài học lên production khi chưa có bằng chứng và phê duyệt.

## 24. Bài tập tình huống tổng hợp

**Bối cảnh:** công ty có Swarm 5 managers và 10 workers. Managers phân bố tại ba AZ theo mô hình 2–2–1. Workers chạy Spring Boot API 4 replicas, Redis và PostgreSQL. PostgreSQL dùng một named volume cục bộ trên worker. Ingress công bố HTTPS qua reverse proxy. Hai managers cùng một AZ được lên lịch nâng cấp Docker Engine; trước đó một manager thuộc AZ khác đã mất liên lạc 20 phút nhưng API vẫn trả HTTP 200. Developer cần `docker service update` để triển khai bản vá bảo mật; một người đề xuất tắt tiếp hai managers rồi dùng `--force-new-cluster` nếu CLI lỗi.

### 24.1. Phân tích quorum và quyết định

~~~text
Membership: 5 managers
Quorum Q: 3
Fault tolerance F: 2
Hiện mất một manager → reachable = 4
Fault budget còn: 4 - 3 = 1
Nếu bảo trì đồng thời hai managers nữa → reachable = 2 < 3 → mất quorum
~~~

**Quyết định:** không bảo trì đồng thời hai managers khi fault budget chỉ còn 1. Ưu tiên phục hồi manager mất liên lạc, sau đó thực hiện maintenance từng node với kiểm quorum/health. Không lấy API HTTP 200 làm bằng chứng cụm có thể chịu thêm sự cố quản trị.

### 24.2. Nhiệm vụ người học

| Bước | Minh chứng cần nộp | Câu hỏi |
|---|---|---|
| 1 | Sơ đồ manager/worker/AZ và Raft | Node nào có vote? |
| 2 | Tính N/Q/F và current fault budget | Còn mất được bao nhiêu managers? |
| 3 | Phân biệt control/data plane | Vì sao API còn chạy khi manager lỗi? |
| 4 | Danh sách read-only commands | `docker node ls` cần quyền manager không? |
| 5 | Kế hoạch bảo trì tuần tự | Stop conditions là gì? |
| 6 | Chẩn đoán partition | Có thể mọi VM Up mà vẫn mất quorum không? |
| 7 | Phân tích `drain`, `demote`, `promote` | Tác động scheduling/membership khác nhau ra sao? |
| 8 | Phân tích worker capacity | Khi worker hỏng, tasks có được reschedule không? |
| 9 | Phân tích DB local volume | Raft có tạo replica PostgreSQL không? |
| 10 | Thiết kế policy các port 2377/7946/4789 | Có nên mở Internet không? |
| 11 | Runbook mất quorum và DR | Khi nào `force-new-cluster` mới hợp lệ? |
| 12 | Backup/restore test | Có những lớp dữ liệu nào? |
| 13 | Đề xuất alert và business probes | Quorum ≠ uptime như thế nào? |
| 14 | Kế hoạch release patch an toàn | Giữ đúng image digest và rollback ra sao? |

### 24.3. Bài tập mở rộng: ba managers trên hai AZ

~~~text
Zone A: 2 managers
Zone B: 1 manager
~~~

Mất Zone A chỉ còn **1/3**, mất quorum. Dù có đúng ba managers, bố trí **2–1** trên hai AZ không chịu được sự cố của AZ có hai nodes. Hãy so sánh mô hình 1–1–1 trên ba AZ độc lập nếu network/latency và vận hành cho phép; nếu chỉ có hai AZ, cần thừa nhận giới hạn đó trong thiết kế thay vì coi cụm là AZ-failure tolerant.

### 24.4. Câu hỏi tự đánh giá

- **Worker có bỏ phiếu Raft không?** Không; chỉ manager.
- **Quorum của 3/5/7 manager lần lượt là bao nhiêu?** 2/3/4.
- **3/5/7 managers chịu tối đa bao nhiêu lỗi manager?** 1/2/3 khi phần còn lại liên thông.
- **Hai managers có chịu mất một manager không?** Không.
- **Bốn managers chịu nhiều lỗi hơn ba không?** Không; cả hai chịu lỗi một manager.
- **Mất một manager trong cụm ba có làm N giảm ngay còn 2 không?** Không; N là membership hiện tại.
- **Manager VM đều chạy có đảm bảo còn quorum không?** Không; network partition có thể làm không có đa số liên thông.
- **Nếu leader mất nhưng còn quorum, có thể bầu leader mới không?** Có.
- **API HTTP 200 có chứng minh control plane khỏe không?** Không.
- **Mất quorum có lập tức dừng mọi container không?** Không nhất thiết.
- **Khi mất quorum, scheduler có thể tự khôi phục như bình thường không?** Không nên kỳ vọng.
- **`drain` manager có giảm số phiếu Raft không?** Không.
- **`demote` có đổi manager membership không?** Có.
- **Thêm manager từ 3 lên 4 có tăng fault tolerance không?** Không.
- **Ba managers trên cùng hypervisor có HA trước lỗi hypervisor không?** Không.
- **Có nên mở TCP 2377 ra Internet?** Không.
- **Raft có nhân bản named volume PostgreSQL không?** Không.
- **`docker compose up` và `docker stack deploy` có giống nhau không?** Không; Stack deploy dùng Swarm services.
- **`docker stack deploy` có tự build Dockerfile không?** Không; cần image đã build/push.
- **Mất quorum khi update có thể khiến rollout dở dang không?** Có.
- **Khi nào cân nhắc `--force-new-cluster`?** Chỉ khi DR đã phê duyệt, không thể phục hồi quorum cũ, survivor và authority cũ được kiểm soát.
- **Backup Swarm manager có thay database backup không?** Không.
- **Autolock đặt ra yêu cầu gì?** Lưu và bảo vệ unlock key để phục hồi manager.
- **Theo dõi gì để biết cụm thật sự sẵn sàng?** Quorum, tasks, worker/network, ingress, dữ liệu dependencies và request nghiệp vụ.

**Kết luận:** **Giữ quorum manager trong Docker Swarm là bảo đảm có đa số Raft để cụm tiếp tục quản lý trạng thái nhất quán.** Cụm 3/5/7 managers lần lượt chịu lỗi 1/2/3 manager khi các member còn lại liên thông; failure domains và bảo trì tuần tự quan trọng không kém số lượng. `drain` không giảm quorum, còn `demote`/`promote` thay đổi membership cần kế hoạch. Khi mất quorum, ưu tiên khôi phục network/managers cũ và chỉ cân nhắc `--force-new-cluster` trong DR có phê duyệt, cô lập authority cũ và bảo toàn state. Đồng thời **đủ quorum không đồng nghĩa dịch vụ đạt HA**: ứng dụng, ingress, worker, volumes/database, backups và business SLO đều cần thiết kế riêng.

## Tài liệu tham khảo chính thức

- [Docker Docs — Administer and maintain a swarm of Docker Engines](https://docs.docker.com/engine/swarm/admin_guide/): quorum, redundancy, maintenance, recovery và backup/restore.
- [Docker Docs — Raft consensus in swarm mode](https://docs.docker.com/engine/swarm/raft/): đồng thuận Raft và số lượng managers.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): manager, worker, availability và scheduler.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): desired state, tasks, scheduling và replicas.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): rolling updates, task health và placement.
- [Docker Docs — Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): manager role, drain/pause và node management.
- [Docker Docs — Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): network giữa các node, giao thức và giới hạn an toàn.
- [Docker Docs — Lock your swarm to protect encryption keys](https://docs.docker.com/engine/swarm/swarm_manager_locking/): autolock/unlock key.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): Stack deploy khác Compose local.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): Docker Engine management/host trust boundaries.

Hành vi leader election, commands, service task restart, routing mesh, firewall và khôi phục phụ thuộc Docker Engine version, cluster topology, network, storage và policy tổ chức. Khi triển khai thực tế, **đối chiếu tài liệu phù hợp phiên bản đang chạy, xác minh Raft membership thực và diễn tập DR trong hạ tầng cách ly**; không dùng lệnh thay đổi quorum trong bài học như thử nghiệm trực tiếp trên production.
