# Phân phối lưu lượng qua routing mesh và cách công bố cổng

## 1. Bài toán: client kết nối vào node không có container ứng dụng vẫn nhận được phản hồi

Giả sử một Docker Swarm có ba máy:

- `node-a`: manager, đang chạy một task của service `web`.
- `node-b`: worker, đang chạy task thứ hai của `web`.
- `node-c`: worker, **không có task nào** của `web`.

Service `web` chạy ứng dụng HTTP trên **cổng 80 bên trong task container**, nhưng được **publish cổng 18085 của Swarm** để client ngoài cluster truy cập. Với chế độ **ingress routing mesh**, kết nối tới `node-c:18085` vẫn có thể được Swarm chuyển đến task trên `node-a` hoặc `node-b`, miễn là đường mạng, firewall và service thực sự hoạt động.

Đây là sự khác biệt đáng kể so với suy nghĩ “container chạy trên host nào thì chỉ host đó mở cổng”. Swarm cung cấp một lớp điều phối dịch vụ: **published port gắn với service và có thể được nhận trên các node của swarm**, không phải chỉ là một `docker run -p` của một container đơn lẻ.

Ngược lại, nếu publish bằng **mode=host**, ingress routing mesh bị bỏ qua cho cổng đó; client phải kết nối **đúng node có task đang lắng nghe** hoặc dùng load balancer ngoài biết node nào có task.

Bài thuộc chương **Docker Swarm** trong module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, gắn với Docker Engine, image/container, overlay networking, Dockerfile, BuildKit, Compose, tài nguyên, bảo mật chuỗi cung ứng và quy trình triển khai vận hành.

Sau bài học, bạn có thể:

1. Phân biệt **target port**, **published port**, **protocol** và **publish mode**.
2. Mô tả đường đi của kết nối qua **routing mesh**, ingress overlay và cơ chế cân bằng ở tầng vận chuyển của Swarm.
3. Hiểu tại sao node không chạy task vẫn có thể nhận request ở published port.
4. So sánh `mode=ingress` và `mode=host`: phạm vi lắng nghe, lịch đặt task, cân bằng tải, khả năng failover và điểm nghẽn.
5. Phân biệt **service VIP/DNS discovery** cho giao tiếp nội bộ với **routing mesh cho traffic bên ngoài**.
6. Viết lệnh `docker service create --publish ...` và khai báo `ports` dài trong Docker Stack file.
7. Biết những cổng quản trị/overlay cần cho phép giữa các node và published ports cần mở cho client.
8. Kết hợp Swarm routing mesh với external load balancer khi cần kiểm soát health, TLS, hostnames hoặc đường vào production.
9. Thực hành ingress và host publishing trên **Swarm lab riêng**, không đụng cluster sản xuất.
10. Chẩn đoán lỗi timeout, cổng không mở, task không chạy, node không join được, ingress overlay hỏng hoặc publish sai protocol.

**Thông điệp trung tâm:** `EXPOSE` trong Dockerfile **không** công bố cổng; `--publish`/`ports` trong Swarm **mới** thiết lập endpoint bên ngoài. Việc các task phân bố trên node nào ảnh hưởng mạnh tới **host mode**, nhưng với **ingress mode**, các node có thể cùng nhận traffic ở cổng đã publish.

## 2. Từ container port tới service published port

### 2.1 Bốn khái niệm thường bị trộn lẫn

| Thuật ngữ | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Process listen port** | HTTP process `0.0.0.0:80` trong container | Ứng dụng thật sự lắng nghe cổng nào |
| **Target port** | `target=80` | Cổng **bên trong service task** được Swarm chuyển traffic tới |
| **Published port** | `published=18085` | Cổng được công bố ở phía node/cluster theo publish mode |
| **Protocol** | `protocol=tcp` hay `udp` | Loại vận chuyển, phải tương thích với ứng dụng |

Một service cũng có **publish mode**:

- `mode=ingress`: sử dụng routing mesh, là chế độ mặc định khi publish service port theo cách thông thường.
- `mode=host`: công bố trực tiếp trên node có task, không sử dụng routing mesh cho kết nối vào cổng đó.

Đừng gọi cả target và published là “port của container” như thể chúng là một thứ. Khi debug lỗi, cần biết **client nối tới cổng nào trên node** và **ứng dụng lắng nghe cổng nào bên trong task**.

### 2.2 Dockerfile `EXPOSE` không mở cổng host

```dockerfile
FROM nginx:stable-alpine
EXPOSE 80
```

`EXPOSE 80` là **metadata** mô tả cổng dự kiến của image; nó không có tác dụng tạo endpoint trên host hoặc thay đổi firewall.

Một service Swarm dùng image có `EXPOSE 80` nhưng **không** cấu hình `--publish` vẫn có thể phục vụ các service khác qua network phù hợp, nhưng không tự trở thành HTTP endpoint công khai ngoài cluster.

Ngược lại, một image **không ghi `EXPOSE`** vẫn có thể được Swarm publish đúng cổng nếu ứng dụng thật lắng nghe ở đó và service được cấu hình đúng.

### 2.3 Process lắng nghe trên `127.0.0.1` cũng là vấn đề

Một server chỉ bind `127.0.0.1:80` **bên trong container** thường không nhận được kết nối tới IP mạng của container/task từ bên ngoài network namespace, dù service đã publish cổng.

Khi cần nhận traffic qua overlay/ingress, ứng dụng thường phải bind một interface có thể truy cập từ mạng container, ví dụ `0.0.0.0:80` trong container, rồi giới hạn **quyền truy cập từ ngoài** bằng network policy, firewall, TLS/auth hoặc proxy đúng chỗ. Bind `0.0.0.0` trong container **không** có nghĩa tự động công bố cổng trên host.

### 2.4 Published port nằm ở đâu?

Trong Swarm, khi một service publish `18085:80` theo ingress, logic công bố thuộc **service endpoint**. Tùy cơ chế của Docker Engine/kernel, các rules/mạng ingress được tạo để traffic tới node có thể đi vào routing mesh và đến các tasks.

Đừng cố tìm một process nginx đang `LISTEN 0.0.0.0:18085` trực tiếp trong host namespace rồi kết luận Swarm không lắng nghe nếu không thấy: routing mesh có thể dùng **packet forwarding/NAT/IPVS**, không nhất thiết có user-space process socket giống ứng dụng host thông thường.

Với host mode, published port gắn gần hơn với node đang đặt task; nhưng cách kernel/network stack triển khai vẫn cần quan sát ở đúng host và theo cơ chế Engine.

## 3. Routing mesh: đường đi của một kết nối

### 3.1 Sơ đồ Swarm ba node

```mermaid
flowchart LR
    C["Client ngoài Swarm"] -->|"TCP node-c:18085"| N3["node-c: published 18085\nkhông có web task"]
    N3 --> MESH["Swarm ingress routing mesh\nIPVS + ingress overlay"]
    MESH --> T1["web task 1\nnode-a, target 80"]
    MESH --> T2["web task 2\nnode-b, target 80"]
    T1 --> R["HTTP response về client"]
    T2 --> R
```

Ở ví dụ này:

- Client không cần biết task nào đang chạy trên node nào.
- `node-c` có thể là điểm vào dù node đó không có task `web`.
- Swarm chuyển tiếp traffic tới một task của service đang có khả năng nhận kết nối.
- Nếu task bị thay thế/được schedule lại, service endpoint tiếp tục đại diện cho tập tasks của service.

Sơ đồ thể hiện **mô hình logic**; đường đi thực tế và địa chỉ IP/iptables/IPVS có thể khác theo Engine, OS, kernel, overlay implementation và network mode.

### 3.2 Các thành phần đóng vai trò khác nhau

**Ingress network:** Swarm tạo một overlay network đặc biệt tên thường là `ingress` để hỗ trợ routing mesh của published ports. Đây không phải cùng khái niệm với tất cả user-defined overlay networks của ứng dụng.

**Routing mesh:** lớp đưa kết nối tới published port của một node vào một task của service, dù task đó ở node khác.

**IPVS và networking rules:** Docker Swarm sử dụng các cơ chế forwarding/load balancing của Linux, thường gồm IPVS và các network rules cần thiết. Không cần tự sửa IPVS/iptables để publish service; Docker Engine điều phối chúng. Việc sửa rules thủ công khi daemon đang hoạt động có thể làm hỏng luồng traffic.

**Task:** đơn vị công việc do Swarm scheduler tạo cho service. Một service 3 replicas có thể có 3 tasks chạy trên 1–3 nodes, tùy placement constraints, capacity, availability và tình trạng cluster.

**VIP (Virtual IP):** mặc định service có thể có VIP trên overlay network để các client nội bộ sử dụng tên service làm endpoint ổn định. VIP cho **service discovery nội bộ** và routing mesh cho **cổng được publish ra ngoài** liên quan đến cùng một service nhưng không được xem là một cơ chế duy nhất.

### 3.3 Mô tả luồng dữ liệu từng bước

1. Người dùng gửi HTTP/TCP tới `node-c:18085`.
2. Firewall/network của node-c cho phép kết nối tới published port, và Swarm ingress handling tiếp nhận gói.
3. Routing mesh chọn đường đi tới một task `web` trên một node phù hợp.
4. Nếu task nằm ở node khác, packet đi qua overlay data path giữa các nodes.
5. Traffic đi tới `target=80` bên trong network namespace/container của task.
6. Ứng dụng xử lý request, trả response qua đường kết nối/NAT liên quan về client.

Điều này làm phát sinh hai điều kiện độc lập: **cổng client → node** phải thông, và **network giữa các Swarm nodes** phải đủ cho ingress overlay. Một service có thể hiển thị replicas `2/2` nhưng client vẫn timeout nếu đường overlay hoặc firewall bị chặn.

### 3.4 “Cân bằng tải” ở đây có nghĩa gì?

Routing mesh cung cấp **phân phối kết nối ở tầng transport/network** đến service tasks. Nó không tự trở thành HTTP reverse proxy đầy đủ:

- Không tự hiểu `Host` header để chọn giữa các websites.
- Không tự áp TLS certificate và terminate HTTPS.
- Không tự thực hiện JWT authentication, cookie-based sticky session, path routing hoặc WAF.
- Không bảo đảm mỗi request HTTP độc lập sẽ đi tới task khác; một TCP connection có thể chứa nhiều HTTP requests.
- Không bảo đảm phân phối mỗi task đúng 50/50 theo số requests, đặc biệt với keep-alive, long-lived connections và các hành vi client khác.

Nếu cần phân phối **theo HTTP request, path, hostname, TLS hay session affinity**, đặt một reverse proxy/load balancer tầng 7 phù hợp phía trước hoặc bên trong cụm theo thiết kế.

### 3.5 Điều gì xảy ra khi một task biến mất?

Nếu service có replicas và một task lỗi, Swarm cố duy trì desired state bằng cách lập lịch task thay thế theo khả năng cluster. Routing mesh có thể tiếp tục chuyển kết nối mới tới các tasks khả dụng khi trạng thái service cập nhật.

Nhưng:

- **Kết nối đang mở tới task bị chết** có thể bị ngắt; Swarm không tự phát lại request nghiệp vụ theo cách an toàn.
- Khi không còn task sẵn sàng, published port có thể vẫn tồn tại ở cấp service/node nhưng không có backend phục vụ thành công.
- Việc kiểm tra `running` chưa chắc đủ chứng minh app đã ready theo nhu cầu nghiệp vụ.
- Hành vi retry/backoff và idempotency của client/app cần thiết kế riêng.

Không mô tả routing mesh là giải pháp “không bao giờ mất request”.

## 4. Cách công bố service port bằng CLI

### 4.1 Cú pháp dài, dễ đọc và ít nhầm

Trên một Swarm manager đã được phép, ví dụ:

```bash
docker service create \
  --name example-web \
  --replicas 2 \
  --publish published=18085,target=80,protocol=tcp,mode=ingress \
  nginx:stable-alpine
```

Đây là ví dụ giải thích; chỉ chạy sau khi xác nhận cluster, port và service name trống. Kết quả: Swarm cố tạo hai task từ image, và công bố TCP port `18085` qua ingress đến cổng `80` của tasks.

Các thành phần `--publish`:

```text
published=18085      cổng client kết nối ở node
target=80             cổng app bên trong container task
protocol=tcp          TCP; có thể dùng udp nếu dịch vụ hỗ trợ
mode=ingress          sử dụng routing mesh
```

### 4.2 Cú pháp rút gọn và các giá trị mặc định

Docker Swarm hỗ trợ các dạng publish ngắn trong các trường hợp tương ứng, chẳng hạn:

```bash
docker service create \
  --name example-short \
  --publish 18089:80 \
  nginx:stable-alpine
```

Ý tưởng chung là `published:target`. Nhưng với môi trường production, khuyến nghị dùng **cú pháp dài** để protocol/mode hiển thị rõ trong review và không nhầm với các cú pháp bind host IP của `docker run` hoặc standalone Compose.

Mặc định khi publish service port thường là **TCP và ingress mode** nếu không ghi khác. Đừng suy luận một service UDP sẽ hoạt động chỉ vì target port được khai báo.

### 4.3 Publish UDP

Một service nhận UDP cần khai báo protocol tương ứng:

```bash
docker service create \
  --name example-udp \
  --publish published=15353,target=5353,protocol=udp,mode=ingress \
  <approved-udp-server-image>
```

`<approved-udp-server-image>` là placeholder, không chạy nguyên lệnh này. Docker routing mesh hỗ trợ publish theo protocol được chọn; ứng dụng **phải thật sự lắng nghe UDP** tại target port. TCP và UDP có tính chất connection/state khác nhau, nên phải thử nghiệm theo protocol thật, timeout và workload.

### 4.4 Publish nhiều cổng cho một service

Ví dụ service vừa cung cấp API HTTP vừa có endpoint kiểm soát đã được bảo vệ:

```bash
docker service create \
  --name example-multi-port \
  --publish published=18090,target=8080,protocol=tcp,mode=ingress \
  --publish published=18443,target=8443,protocol=tcp,mode=ingress \
  <approved-api-image>
```

Mỗi `--publish` khai báo một mapping. Các published ports phải được quản lý để tránh xung đột với services khác và host workloads. **Không công bố cổng quản trị chưa có authentication/TLS**, dù lệnh cho phép.

### 4.5 Không cần publish để giao tiếp service-to-service

Hai Swarm services trên cùng một user-defined overlay network có thể giao tiếp qua tên service và **target port nội bộ** mà không phải đưa mọi cổng ra public network.

Ví dụ kiến trúc:

```text
Internet
  -> published 443 của edge proxy
     -> overlay network: orders-api:8080
     -> overlay network: database:5432
```

Trong mô hình đó, API và database thường **không publish** cổng của mình ra mọi Swarm nodes. Chỉ edge proxy được đưa ra ingress theo thiết kế. Cần có network segmentation, quyền credentials và TLS phù hợp, không chỉ dựa vào việc không publish.

## 5. Docker Stack và trường `ports`

### 5.1 Compose local và Swarm stack không giống nhau

Docker Compose ở chế độ standalone dùng `docker compose up` để tạo containers theo model Compose. Docker Swarm dùng `docker service create` hoặc `docker stack deploy` để khai báo services/tasks được scheduler quản lý.

Một số cấu hình Compose phổ biến không được `docker stack deploy` hỗ trợ hoặc có semantics khác (ví dụ `build` không được stack deploy dùng để build image, một số Compose features hiện đại không được legacy stack parser hỗ trợ). **Đừng copy một file Compose local rồi mặc định mọi trường có hiệu lực hệt nhau trên Swarm.**

### 5.2 Cấu hình ingress theo long syntax

Ví dụ file `stack.yml`:

```yaml
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    deploy:
      replicas: 2
    ports:
      - target: 80
        published: 18087
        protocol: tcp
        mode: ingress
```

Lệnh trên manager:

```bash
docker stack deploy -c stack.yml demo-stack
docker stack services demo-stack
docker stack ps demo-stack
```

Service thực thường mang tên có prefix stack, ví dụ `demo-stack_web`. Kết quả routing mesh tương tự publish ở service CLI nếu image/tasks/network đã sẵn sàng.

**Ở multi-node production**, các nodes phải có khả năng pull image từ registry được cho phép; không dựa vào một image chỉ có trong local store của manager. Dùng image digest đã phê duyệt và có bản build cho platform tương ứng.

### 5.3 Short syntax và lý do nên dùng long syntax

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "18087:80"
```

Dạng ngắn thường cho TCP ingress trong Swarm, nhưng không thể hiện trực tiếp `mode` và có thể khiến người đọc nhầm với standalone Compose. Với bài học về routing mesh, dùng long syntax vì:

- Tách bạch `target` và `published`.
- Chỉ rõ `protocol`.
- Chỉ rõ `mode: ingress` hoặc `mode: host`.
- Dễ diff/review khi thay đổi network exposure.

### 5.4 `deploy.replicas` và cổng publish độc lập

Một service có thể tăng `replicas: 2` thành `replicas: 5` mà published port **vẫn là 18087** nếu dùng ingress mode. Đây là một lợi ích chính của routing mesh: published port không cần thay cho mỗi task.

Không được hiểu rằng có năm replicas thì phải publish năm host ports khác nhau. Điều đó chỉ có thể trở thành vấn đề với **host mode + fixed published port** nếu scheduler cố đặt nhiều tasks trên cùng một node.

### 5.5 Cổng public không tự có HTTPS

Nếu YAML publish `18443:443`, chỉ có nghĩa chuyển TCP từ node port 18443 tới task port 443. Swarm ingress **không phát hành certificate và không tự bật TLS**. Ứng dụng/proxy ở backend hoặc load balancer phải xử lý TLS và certificate theo thiết kế.

Cũng không thể dựa riêng vào `ports` của Stack để thực hiện host/path-based routing giữa nhiều services dùng chung cổng 443. Cần reverse proxy/ingress controller có cấu hình routing phù hợp.

## 6. Ingress mode và host mode: hai mô hình rất khác

### 6.1 So sánh nhanh

| Thuộc tính | `mode=ingress` | `mode=host` |
| --- | --- | --- |
| Routing mesh | **Có** | **Không** cho published port đó |
| Node không có task có thể nhận traffic published port? | **Có**, nếu node/network hoạt động | **Không**, không có task lắng nghe thì không có backend port tương ứng |
| Cổng public gắn với | Service endpoint toàn Swarm | Task được đặt trên node |
| Phải biết node đang có task? | Không nhất thiết | Có, hoặc dùng LB/service discovery ngoài |
| Fixed published port khi nhiều replicas cùng node | Có thể hoạt động qua routing mesh | Thường bị xung đột, vì mỗi node/port/protocol chỉ có thể được một listener sử dụng |
| Đường đi có thể qua ingress overlay? | Có | Không qua routing mesh cho cổng đó |
| Lý do dùng | Ingress đơn giản, port ổn định trên mọi node | Direct node entry, external LB biết backend, giảm một số bước forwarding |
| Health/L7 routing tích hợp | Không đầy đủ | Không; cần LB/app riêng nếu muốn |
| Khi node không có task | Vẫn có thể nhận và forward | Không phục vụ service qua cổng host đó |

### 6.2 Ingress mode ở quy mô nhiều replicas

```mermaid
flowchart TD
    LB["Client / External LB"] --> N1["Node A :18085"]
    LB --> N2["Node B :18085"]
    LB --> N3["Node C :18085 (không task)"]
    N1 --> MESH["Routing mesh / ingress"]
    N2 --> MESH
    N3 --> MESH
    MESH --> A["web task A"]
    MESH --> B["web task B"]
```

Nhìn từ ngoài, LB có thể kết nối một node khỏe mà không cần biết cụ thể node đó đang đặt task web hay không, miễn cluster ingress hoạt động và vẫn có backend. Nhưng chọn backend node tốt hơn cần health check thật, vì node có published port mà **không còn task phục vụ tốt** vẫn có thể gây lỗi.

### 6.3 Host mode ở quy mô nhiều replicas

```mermaid
flowchart TD
    LB["Client / External LB"] -->|"node-a:18086"| N1["Node A có web task"]
    LB -->|"node-b:18086"| N2["Node B có web task"]
    LB -.->|"Không dùng node-c nếu không có task"| N3["Node C không có web task"]
    N1 --> T1["web task A, target 80"]
    N2 --> T2["web task B, target 80"]
```

Host mode không tự đưa kết nối từ node C sang task ở A/B. Client hoặc LB bên ngoài phải chọn những node thực sự có task, hoặc service được chạy ở mọi node cần phục vụ.

### 6.4 Host mode với service `global`

Swarm có hai scheduling modes phổ biến:

- **Replicated:** cố chạy N tasks tổng cộng trong cluster.
- **Global:** cố chạy một task trên mỗi node đủ điều kiện theo placement policy.

Khi muốn publish một **fixed host port** trên mỗi node phục vụ, global service thường là mô hình hợp lý (ví dụ edge proxy hoặc node-local collector).

Ví dụ minh họa:

```bash
docker service create \
  --name example-edge-global \
  --mode global \
  --publish published=18086,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

**Cảnh báo:** service global ở đây có thể triển khai trên **nhiều nodes** và mở cổng trên từng node, không chỉ ở máy người vận hành. Chỉ chạy trong một Swarm lab hoặc cluster được phê duyệt, kiểm tra port collisions/firewall trước.

### 6.5 Host mode với replicated service và fixed port

Giả sử:

```bash
docker service create \
  --name example-host-replicated \
  --replicas 3 \
  --publish published=18086,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

Nếu có ba nodes đủ điều kiện và chưa ai chiếm port, scheduler có thể đặt một task mỗi node. Nếu chỉ có một node và cổng cố định được dùng bởi task đầu, các tasks tiếp theo có thể **không được schedule** vì port collision.

Không gọi đây là lỗi ngẫu nhiên của Swarm; đó là ràng buộc cần tính trong placement. Các lựa chọn:

- Dùng **ingress mode** nếu muốn nhiều tasks trên cùng node và một published port.
- Dùng **global mode** nếu muốn một task/eligible node với cùng host port.
- Chọn **dynamic published port** (không ấn định một fixed published port) nếu ứng dụng/LB có cách khám phá port động; khi đó không thể giả định mọi node cùng port cố định.
- Thiết kế node labels/placement constraints và external LB biết tập nodes có task.

### 6.6 Khi nào chọn cái nào?

**Chọn ingress mode** khi muốn một published port nhất quán trên các nodes, service là stateless hoặc đã quản lý state/session hợp lý, và sự tiện lợi của routing mesh phù hợp với yêu cầu vận hành.

**Chọn host mode** khi cần đường vào gắn với node có task, đã có external LB/service discovery quản lý endpoints, hoặc muốn kiểm soát traffic path và port scheduling theo topology. Host mode không tự an toàn hơn; nó **chuyển trách nhiệm chọn node và cập nhật backend sang lớp phía trước**.

**Không quyết định chỉ dựa vào throughput giả định.** Đo thực tế với workload, connection pattern, encryption, network MTU, platform và số nodes.

## 7. VIP, DNSRR và routing mesh: ba khái niệm cần tách

### 7.1 Service discovery trong overlay network

Swarm hỗ trợ service discovery nội bộ trên user-defined overlay networks. Hai endpoint modes thường được dùng:

- **VIP (mặc định):** tên service được resolve tới một virtual IP; kết nối đến VIP được phân phối giữa các tasks theo cơ chế của Swarm.
- **DNS round-robin (DNSRR):** tên service được resolve thành nhiều task IPs, để client/LB xử lý việc chọn endpoint theo DNS và chính sách của nó.

Ví dụ kiến trúc:

```text
orders-api -> postgres-service:5432
frontend -> orders-api:8080
```

Trong nội bộ overlay, client dùng service name mà không cần công bố DB/API ports ra host. Điều kiện: các services phải chung network phù hợp và có chính sách kết nối đúng.

### 7.2 VIP và routing mesh không đồng nghĩa

| Tình huống | Endpoint mode / đường đi |
| --- | --- |
| Container A gọi `http://orders-api:8080` qua overlay | Internal service discovery, thường theo VIP |
| Client Internet gọi `node-b:18085` đã publish ingress | Published port → routing mesh → task target port |
| External LB kết nối `node-a:18086` với host mode | Direct node có task, **không qua routing mesh** |
| Internal client dùng DNSRR | DNS trả task IPs; client/LB chịu trách nhiệm chọn/refresh |

Một service có thể có **VIP nội bộ** và đồng thời dùng **ingress published port**. Chúng phục vụ hai đường truy cập khác nhau.

### 7.3 Hạn chế quan trọng: DNSRR và ingress publishing

Trong Docker Swarm, **`endpoint-mode dnsrr` không thể kết hợp trực tiếp với published port `mode=ingress`** theo mô hình service endpoint được hỗ trợ. Khi chọn DNSRR, bạn thường cần tự xây một lớp load balancer ở trước service, hoặc áp dụng host-mode publishing phù hợp.

Ví dụ **không nên kỳ vọng triển khai hợp lệ**:

```bash
# Minh họa cấu hình không tương thích; KHÔNG chạy làm bài lab.
docker service create \
  --name invalid-combination \
  --endpoint-mode dnsrr \
  --publish published=18085,target=80,mode=ingress \
  nginx:stable-alpine
```

Đừng nhầm **DNSRR của Swarm internal discovery** với một external DNS record chỉ liệt kê IP các nodes. Chúng giải quyết những lớp khác nhau và có hành vi health/TTL/connection khác nhau.

### 7.4 DNSRR không tự thay thế health-aware load balancing

DNS có TTL và cache. Client có thể giữ task IP cũ khi task bị xóa/recreate; việc chọn backend và retry phụ thuộc client hoặc LB.

Nếu cần DNSRR, thiết kế phải có:

- Client/LB hỗ trợ cập nhật DNS records và TTL phù hợp.
- Active health checks và xử lý endpoint chết.
- Failover/connection retry có giới hạn, idempotency cho request ghi.
- Bảo vệ tính sẵn sàng khi service scale/rolling update.
- Không expose DNS nội bộ Swarm ra Internet như authoritative DNS công khai một cách máy móc.

## 8. External load balancer đặt ở đâu?

### 8.1 Mô hình A: LB phía trước ingress routing mesh

```mermaid
flowchart LR
    USER["Internet"] --> LB["External LB / edge proxy\nTLS, auth, health checks"]
    LB --> A["Swarm node A:published 18085"]
    LB --> B["Swarm node B:published 18085"]
    LB --> C["Swarm node C:published 18085"]
    A --> MESH["Swarm routing mesh"]
    B --> MESH
    C --> MESH
    MESH --> TASKS["Service tasks"]
```

Ưu điểm:

- LB có thể trỏ tới nhiều Swarm nodes mà không cần luôn cập nhật vị trí tasks.
- Service publish một cổng ổn định trên các nodes.
- LB làm TLS termination, host/path routing, rate limiting, access logs hoặc WAF nếu thiết kế như vậy.

Giới hạn:

- Traffic có thể qua **hai cấp cân bằng**: LB ngoài và ingress routing mesh.
- Có thể có **thêm bước chuyển tiếp** khi node nhận request không đặt task.
- Cần health check toàn đường; một node có thể còn sống nhưng ingress overlay/backend bị lỗi.
- Cần xem vấn đề **client IP**, X-Forwarded-For/PROXY protocol, TLS và trust boundaries; routing/NAT có thể thay đổi source IP quan sát ở app tùy kiến trúc.

### 8.2 Mô hình B: LB tới các nodes có task host-published

```mermaid
flowchart LR
    USER["Internet"] --> LB["External LB\nbackend discovery + health"]
    LB --> A["node-a:18086 (task)"]
    LB --> B["node-b:18086 (task)"]
    LB -.->|"Không đưa vào backend pool"| C["node-c:18086 (không task)"]
```

Ưu điểm:

- Không dùng Swarm ingress routing mesh cho cổng host-published.
- Có thể kiểm soát đường truyền trực tiếp đến node có task, phù hợp với một số network/latency yêu cầu.

Giới hạn:

- LB phải biết **chính xác tập nodes đang có task** và port tương ứng.
- Khi service scale, task reschedule, node drain/fail, backend pool cần cập nhật.
- Fixed port và replicated tasks có ràng buộc placement.
- Cần health checking và chiến lược connection draining ở LB.

### 8.3 Điều gì quyết định chọn mô hình?

Tùy:

- Số nodes và tốc độ thay đổi vị trí tasks.
- Mức yêu cầu sẵn sàng, connection draining và HTTP keep-alive.
- TLS termination, mutual TLS và identity của client.
- HTTP L7 routing theo hostname/path/session.
- Khả năng automation cập nhật backend nodes.
- Network trust, firewall và giới hạn cross-node traffic.
- Performance measurements thực tế.
- Nhu cầu audit, trace ID, observability và compliance.

Không có “ingress luôn tốt hơn” hoặc “host luôn nhanh hơn” cho mọi workload; cần đo và vận hành theo yêu cầu thật.

## 9. Firewall, overlay và các cổng hạ tầng cần hoạt động

### 9.1 Đường client và đường giữa các nodes khác nhau

Một service ingress published qua TCP `18085` cần hai nhóm kết nối:

**Client → node:** cổng TCP `18085` phải được mở từ nguồn client/edge LB tới những nodes được chọn làm ingress endpoints.

**Node ↔ node trong Swarm:** các cổng quản trị/gossip/overlay cần được cho phép **trong mạng Swarm tin cậy**, không mở rộng tùy tiện ra Internet.

Các cổng Swarm thường cần khi thiết lập cluster Linux:

| Cổng | Protocol | Mục đích điển hình | Phạm vi |
| --- | --- | --- | --- |
| `2377` | TCP | Swarm manager control plane / join | Nodes ↔ managers theo topology được phép |
| `7946` | TCP và UDP | Node discovery và gossip | Giữa các Swarm nodes |
| `4789` | UDP | VXLAN overlay datapath, ingress cross-node | Giữa các Swarm nodes |
| `18085` (ví dụ) | TCP | Published app endpoint | Client/LB → nodes được phép |
| `18086` (ví dụ) | TCP | Host-published app port | Client/LB → nodes **có task** |
| Port khác của ứng dụng | TCP/UDP | Theo service configuration | Chỉ trong phạm vi cần thiết |

Các giá trị hạ tầng trên là **quy ước triển khai Swarm phổ biến**, còn published ports là do service quyết định. Môi trường có VPN/underlay, overlay encryption hoặc custom configuration cần kiểm tra thêm các điều kiện tương ứng.

### 9.2 Vì sao cổng `4789/udp` không nên lộ public?

VXLAN overlay mang traffic của container networking giữa các hosts. Đưa VXLAN datapath tới mạng công cộng không tin cậy có thể mở bề mặt tấn công, giả mạo/gửi traffic không mong muốn và vi phạm network isolation.

Hãy giữ các cổng liên node **trong network được kiểm soát**; cấu hình firewall/security groups, VPN/private network và các cơ chế encryption được hỗ trợ theo threat model.

**Ingress overlay không tự đồng nghĩa mọi packet đã được mã hóa end-to-end.** TLS cho ứng dụng, VPN/IPsec/tunnel hoặc overlay encryption là những lớp cần đánh giá riêng. Không coi việc bật Swarm mode là đủ để bảo vệ dữ liệu nhạy cảm trên mọi underlay.

### 9.3 Ingress published port không phải loopback-only Compose port

Standalone Compose có thể dùng cú pháp kiểu:

```yaml
# Ví dụ standalone Compose, không phải Swarm ingress publication:
ports:
  - "127.0.0.1:18085:80"
```

Với **Swarm ingress**, published port được công bố qua routing mesh trên nodes, không nên mặc định có thể giới hạn bằng host-IP binding tương tự `docker run -p 127.0.0.1:...` hoặc standalone Compose. Muốn hạn chế nguồn truy cập, thiết kế **firewall/security group/external LB/private network**, không dựa vào một địa chỉ loopback trong syntax Swarm.

### 9.4 Multi-homed node và địa chỉ advertise

Node có nhiều NIC (private/public) có thể gặp lỗi nếu Swarm advertise/data path chọn địa chỉ không thể reach từ nodes khác. Khi dựng cluster lab, xác định địa chỉ:

- **Control-plane advertise address** các nodes có thể tới.
- **Data path address** overlay packets đi đúng underlay.
- Firewall/VXLAN MTU và routing.
- DNS hoặc IP của managers để join.

Không chạy lệnh thay địa chỉ cluster hoặc re-init/force-leave production khi chỉ muốn sửa một published port. Những thay đổi network của Swarm cần runbook riêng.

### 9.5 MTU và encapsulation

Overlay VXLAN bổ sung overhead, có thể giảm MTU hiệu dụng. Nếu underlay/VPN/encapsulation không xử lý MTU đúng, có thể gặp triệu chứng:

- Kết nối TCP tới published port mở nhưng request/response lớn bị treo.
- Một số HTTP endpoints chạy được, file uploads thất bại.
- Cross-node traffic lỗi trong khi node-local task vẫn ổn.
- Fragmentation/PMTU blackhole dưới một số firewall.

Điều tra theo host/underlay/overlay MTU, packet captures được phép và network monitoring; **không chỉnh ingress MTU trực tiếp trên production** khi chưa có phương án rollback.

## 10. Scale, reschedule và rolling update ảnh hưởng thế nào?

### 10.1 Ingress mode khi tăng replicas

Một ingress service có `published=18085`, `target=80`:

```bash
docker service scale example-web=3
```

Cổng `18085` vẫn được publish cho service theo thiết kế; thêm replicas làm tăng số backend tasks có thể nhận traffic, **không thêm ba cổng ngoài**.

Cần kiểm tra `docker service ps` và `docker service ls` để biết **desired replicas** và **running replicas** có khớp không. Nếu image pull fail, placement constraints quá hẹp hoặc tài nguyên node thiếu, scaling không đồng nghĩa backend đã tăng.

### 10.2 Host mode khi tăng replicas

Với `mode=host,published=18086` và replicated service, mỗi task trên cùng node cần sử dụng một host port giống nhau. Điều đó tạo **port scheduling constraint**. Scheduler có thể để tasks pending nếu không có đủ nodes/ports phù hợp.

Nếu muốn nhiều tasks trên một node:

- Dùng ingress mode, hoặc
- Dùng dynamic host published ports và LB khám phá port tương ứng, hoặc
- Đặt một node-local proxy chia sẻ một host port rồi route tới các backend containers nội bộ.

Không cố ép host mode publish cùng TCP port 18086 cho nhiều tasks trên cùng một node bằng cách bỏ qua cảnh báo.

### 10.3 Swarm manager quorum và published port

Swarm cần managers duy trì quorum để thực hiện nhiều thao tác quản trị, thay đổi service và scheduling. Khi manager quorum bị mất, control plane có thể không áp được các thay đổi desired state, dù data plane hiện có vẫn có thể tiếp tục xử lý traffic trong một số điều kiện.

**Đừng nhầm “không deploy được service mới vì manager quorum” với “routing mesh ngay lập tức không phục vụ mọi kết nối”.** Cần xem riêng control plane và data plane, task/node health, overlay connectivity và thời gian sự cố.

### 10.4 Node không có task vẫn có thể là ingress endpoint

Điều kiện này gây hai lỗi vận hành:

1. Chỉ mở firewall published port trên nodes có tasks hiện tại: khi client chọn node khác qua LB, request thất bại.
2. Kết luận node không có task là “vô dụng”: nó vẫn có thể tham gia routing mesh và là một điểm vào.

Ngược lại, **host mode** yêu cầu LB biết nodes có tasks, nên mở port trên mọi node không có tác dụng biến node trống thành backend.

### 10.5 Rolling update và những kết nối đang mở

Swarm hỗ trợ update policy trong service spec như:

```yaml
deploy:
  update_config:
    parallelism: 1
    delay: 5s
    order: start-first
  rollback_config:
    parallelism: 1
    order: stop-first
```

Đây là ví dụ chính sách rollout, không phải cam kết không downtime. Với host mode + fixed port, **start-first** có thể gặp port collision nếu old task và new task cùng cần publish cổng đó trên một node. Cần chọn scheduling/update strategy phù hợp, ví dụ stop-first hoặc proxy/port design khác.

Với ingress mode, nhiều tasks có thể chia published port, nên chiến lược rollout linh hoạt hơn; nhưng vẫn cần readiness, capacity và connection-draining đúng ở ứng dụng/LB.

### 10.6 Healthchecks và task readiness

Dockerfile/Swarm service healthcheck giúp đánh giá tiến trình/container theo điều kiện kiểm tra. Tuy vậy:

- Task có process running nhưng app chưa load xong dependency.
- HTTP `/health` có thể trả 200 trong khi DB dependency fail.
- Container có thể bị đánh dấu unhealthy/restart; traffic đang mở có thể bị ngắt.
- Routing mesh không thay thế L7 application health routing và graceful shutdown.
- External LB nên kiểm tra endpoint thật và timeout hợp lý.

Để tránh “request đầu tiên vào task vừa start bị lỗi”, thiết kế startup readiness, liveness, rolling update và LB checks theo đặc tính ứng dụng.

## 11. Những lệnh quan sát Swarm trước khi động vào network

### 11.1 Kiểm tra Swarm có active hay không

Trên đúng Docker Engine:

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
docker info --format '{{.Name}}'
```

Giá trị `active` cho biết Engine ở trạng thái tham gia Swarm; nó không tự chứng minh node có quyền manager. `docker node ls` hoặc `docker service ls` thường cần gọi từ manager với quyền được cấp.

### 11.2 Liệt kê services/tasks

Trên manager:

```bash
docker node ls
docker service ls
docker service ps <verified-service-name>
docker service inspect --pretty <verified-service-name>
```

Trường hợp không có task running, đừng chỉ nhìn published port. Xem:

- Replica count, desired vs actual.
- Errors trong `docker service ps --no-trunc`.
- Placement constraints, node availability và drain.
- Image pull/auth hoặc architecture mismatch.
- Resource reservations/limits, overlay network.
- Task restarts và healthchecks.

### 11.3 Xem thông tin published ports

```bash
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  <verified-service-name>
```

Output có thể hiển thị đối tượng chứa `Protocol`, `TargetPort`, `PublishedPort` và `PublishMode` theo API/Engine version.

**Giá trị trên cho biết cấu hình endpoint mà Swarm nhận**, không chứng minh traffic thực tế từ client đi tới task thành công. Cần kiểm tra network, firewall, process và runtime.

### 11.4 Xem networks

```bash
docker network ls
docker network inspect ingress
```

Swarm ingress overlay là cơ sở của ingress routing mesh. Một số thông tin mạng/containers trong `docker network inspect` phụ thuộc node bạn gọi và trạng thái local; không nên suy ra một node phải thấy mọi task trên tất cả nodes giống nhau.

### 11.5 Kiểm tra từ client, không chỉ từ trong container

Với một service HTTP đã publish:

```bash
curl -i --connect-timeout 3 \
  http://<reachable-node-ip>:18085/
```

Dùng IP thật của **node lab** mà client có thể reach. `curl` từ chính manager localhost chỉ kiểm tra một đường đi; có thể bỏ sót firewall bên ngoài hoặc cross-node overlay. Muốn kiểm tra routing mesh đa node, cần test từ client tới **nhiều node IP**, kể cả node không có task, trong môi trường lab được cấp quyền.

### 11.6 Log cần đúng service/task/driver

```bash
docker service ps --no-trunc <verified-service-name>
docker service logs --tail 50 <verified-service-name>
```

`docker service logs` có yêu cầu/hạn chế theo logging driver được hỗ trợ (thường hỗ trợ `json-file` và `journald` trong các cấu hình tương ứng); không phải mọi logging driver hoặc plugin đều hỗ trợ đọc logs bằng lệnh này. Với driver không hỗ trợ, xem logging backend đúng của service.

Đừng gửi log raw chứa token, request headers hoặc dữ liệu cá nhân lên issue công khai. Không chạy `docker system prune` để “làm sạch logs” khi chưa biết nguyên nhân.

## 12. Lab A — Ingress routing mesh trên Swarm riêng một node

**Mục tiêu:** thấy một service có hai replicas nhưng **chỉ một published port** ở host, sau đó quan sát service endpoint/task và chạy HTTP request.

**Giới hạn:** Swarm **một node** chưa chứng minh tính năng node không có task vẫn forward traffic; phần đó cần lab đa node ở mục 14. Lab A giúp hiểu sự khác biệt giữa service published port và container port, tránh phải tạo nhiều VMs.

**Điều kiện:** Linux Docker Engine với Swarm mode được hỗ trợ; CLI có quyền trên **Engine lab riêng**; có thể kéo `nginx:stable-alpine`; cổng TCP `18085` còn trống và **chỉ mở trong môi trường thử nghiệm**; curl trên máy client. Nếu Engine đang thuộc một Swarm production/shared, **không chạy init hoặc service create tự ý**.

### 12.1 Preflight

```bash
docker context show
docker version
docker info --format '{{.Swarm.LocalNodeState}}'
docker info --format '{{.Name}}'
```

Nếu Engine lab chưa tham gia Swarm, trên **host lab được phép**, khởi tạo bằng địa chỉ IP có thể reach của interface cần quảng bá:

```bash
docker swarm init --advertise-addr <lab-manager-ip>
```

`<lab-manager-ip>` là placeholder. Với máy chỉ có một interface thích hợp, Engine có thể tự chọn địa chỉ trong một số trường hợp, nhưng **không chạy `swarm init` trên host đang quản lý workload khác mà chưa có phương án**.

Nếu đã `active` trên một **Swarm lab riêng và bạn là manager**, có thể dùng lại; nếu là cluster không rõ owner, dừng lab. Không chạy `docker swarm leave --force` để reset cluster khi nó có thể chứa state/manager quorum quan trọng.

### 12.2 Xác nhận không trùng tên và cổng

```bash
docker node ls
docker service ls
```

Bảo đảm service `swarm-ingress-lab-005` chưa tồn tại và cổng TCP `18085` không thuộc ứng dụng khác. **Không xóa service có cùng tên nếu nó không phải của bạn**. Với mạng shared, nhờ quản trị viên cấp port/cluster riêng.

### 12.3 Tạo service với ingress mode

```bash
docker service create \
  --name swarm-ingress-lab-005 \
  --replicas 2 \
  --publish published=18085,target=80,protocol=tcp,mode=ingress \
  nginx:stable-alpine
```

Ý nghĩa:

- Hai nginx tasks được scheduler tạo theo replicas.
- Một published port `18085/tcp` được gắn với service.
- Mỗi task nginx lắng nghe `80/tcp` bên trong container.
- Ingress routing mesh xử lý đường vào published port.
- Cùng một host có thể chạy **hai tasks** mà không cần mỗi task bind host port 18085 riêng.

Dùng image tag chỉ để lab; production cần image digest được kiểm thử/vulnerability scan theo chính sách.

### 12.4 Chờ tasks chạy và xem endpoint

```bash
docker service ls
docker service ps --no-trunc swarm-ingress-lab-005

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  swarm-ingress-lab-005
```

Đợi cột replicas báo `2/2` (nếu đủ resources và image pull thành công). Output port mong đợi về ý nghĩa:

```text
Protocol=tcp
TargetPort=80
PublishedPort=18085
PublishMode=ingress
```

Đây không phải output JSON literal của một phiên bản Engine; hãy đọc cấu trúc thực được trả về.

### 12.5 Thử request từ host lab

```bash
curl -i --connect-timeout 3 http://127.0.0.1:18085/
```

Khi nginx ready và network hợp lệ, response dự kiến là HTTP 200 với trang mặc định nginx. **Một HTTP 200 không chứng minh hai tasks đã được phân phối request đều nhau**, vì nginx mặc định trả nội dung giống nhau. Dùng `docker service ps` để biết số task đang hoạt động; muốn đo phân phối, cần instrument backend với task identity và quan sát nhiều kết nối.

### 12.6 Scale rồi kiểm tra port không đổi

```bash
docker service scale swarm-ingress-lab-005=3
docker service ps swarm-ingress-lab-005
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  swarm-ingress-lab-005
curl -i http://127.0.0.1:18085/
```

Trên one-node lab đủ khả năng, service có thể có ba tasks nginx. **PublishedPort vẫn là 18085**. Điều này minh họa routing mesh chia cổng ở cấp service, không buộc mỗi task có một cổng host riêng.

Nếu replicas chưa đạt `3/3`, xem errors, image pull, placement/resource limits; không nâng mọi giới hạn tài nguyên bừa bãi.

### 12.7 Cleanup riêng service lab

```bash
docker service rm swarm-ingress-lab-005
docker service ls
```

Lệnh xóa service đã chỉ định, Swarm dừng/xóa tasks theo vòng đời của service. Chờ quá trình hoàn tất trước khi kiểm tra port. **Không chạy `docker swarm leave --force` như một bước dọn tự động**: nó ảnh hưởng tư cách thành viên cluster và có thể phá workload khác. Chỉ decommission Swarm lab nếu chính bạn quản lý và đã theo quy trình cleanup riêng.

## 13. Lab B — So sánh host publishing với ingress bằng service riêng

**Mục tiêu:** tạo một service có `mode=host` để quan sát khác biệt về node/task và port. Chỉ dùng **Swarm lab**; chọn cổng mới `18086` để không đè service ingress.

### 13.1 Tạo service host-mode một replica

```bash
docker service create \
  --name swarm-host-lab-005 \
  --replicas 1 \
  --publish published=18086,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

Trên one-node Swarm lab, task được đặt ở node duy nhất và host port `18086` có thể nhận kết nối từ client được phép.

### 13.2 Xem task và published endpoint

```bash
docker service ps --no-trunc swarm-host-lab-005
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  swarm-host-lab-005

curl -i --connect-timeout 3 http://127.0.0.1:18086/
```

Đối chiếu thuộc tính:

```text
PublishMode=host
TargetPort=80
PublishedPort=18086
```

Ở đây kết nối vào cổng host không dùng ingress routing mesh của service.

### 13.3 Nếu tăng replicas trên một node thì sao?

**Chỉ quan sát về nguyên lý**: với một node, không thể đặt hai tasks cùng chiếm fixed host port `18086/tcp` trên cùng node. Nếu thử scale thành hai trong **cluster lab**, task thứ hai có thể bị pending/rejected vì không có node đủ điều kiện/port còn trống.

Không bắt buộc chạy một lệnh làm service mất ổn định để học ý này. Có thể kiểm tra qua sơ đồ placement, hoặc dùng Swarm đa node lab để chạy hai replicas trên hai nodes có cổng trống.

### 13.4 Cleanup

```bash
docker service rm swarm-host-lab-005
```

Chỉ xóa service **của lab**. Không chạy `docker service rm` với tên production hoặc cluster do người khác sở hữu. Nếu host port `18086` vẫn bận, kiểm tra process/service khác trước khi thao tác.

### 13.5 So sánh kết quả hai labs

| Thuộc tính | Lab A ingress | Lab B host |
| --- | --- | --- |
| Service replicas ban đầu | 2 | 1 |
| Published port | `18085` | `18086` |
| Target port | `80` | `80` |
| Publish mode | `ingress` | `host` |
| Có thể cho nhiều tasks cùng node chia cổng cố định? | Có qua routing mesh | Không theo cách publish trực tiếp cùng host port |
| Node không có task vẫn có thể nhận service port? | Có trên Swarm nhiều node, nếu ingress thông | Không |
| Có sẵn HTTP L7 routing/TLS? | Không | Không |
| Cần xác minh từ client + node ngoài? | Có | Có |

## 14. Lab C — Docker Stack và kiểm tra routing mesh đa node (tùy chọn)

**Mục tiêu:** trên Swarm **hai hoặc ba Linux nodes đã được quản lý riêng**, triển khai một Stack với ingress port, một service host port, kiểm tra một node không chạy ingress task vẫn có thể nhận request. **Không thực hành join/drain trên production**.

### 14.1 Điều kiện riêng của multi-node lab

- Cluster lab có managers/workers, network private và quyền thực hiện service/stack operations.
- Control traffic tới managers TCP 2377 và node-to-node TCP/UDP 7946, UDP 4789 được cấu hình an toàn theo tài liệu triển khai.
- Các nodes reach được nhau qua advertise/data path IPs thích hợp.
- Image `nginx:stable-alpine` có thể được pull trên **từng node**.
- Các ports `18087/tcp`, `18088/tcp` không bị chiếm, security groups chỉ cho phép client lab.
- Có ít nhất một node không đặt task của service ingress nếu muốn kiểm tra hành vi “non-task node”.
- Các bước sẽ tạo services trên cluster lab; không tái sử dụng tên `mesh-stack-lab-005` đã có.

Không chép/swarm join tokens vào Git/chat hoặc log công khai. Tokens là credentials tham gia cluster; cần lưu giữ/rotate theo chính sách. Bài học này **không yêu cầu dựng cluster mới từ máy production**.

### 14.2 Stack file dành cho Swarm

Tạo `stack.yml` trong một thư mục lab riêng:

```yaml
version: "3.8"

services:
  ingress_web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18087
        protocol: tcp
        mode: ingress
    deploy:
      replicas: 2
      update_config:
        parallelism: 1
        delay: 5s
        order: start-first
      restart_policy:
        condition: on-failure
    networks:
      - app_net

  host_web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18088
        protocol: tcp
        mode: host
    deploy:
      mode: global
      placement:
        constraints:
          - node.platform.os == linux
      restart_policy:
        condition: on-failure
    networks:
      - app_net

networks:
  app_net:
    driver: overlay
```

Ý nghĩa:

- `ingress_web` có **hai replicas** toàn cluster, nhưng `18087/tcp` có thể được các nodes nhận nhờ routing mesh.
- `host_web` chạy **một task trên mỗi Linux node đủ điều kiện**, công bố `18088/tcp` **trực tiếp trên node có task**.
- `app_net` là user-defined overlay để service-to-service networking; nó **không thay thế ingress network** được Swarm sử dụng cho ingress publishing.
- Không có volumes, secrets hoặc database; lab không tạo dữ liệu bền vững.
- `version: "3.8"` dùng cho cú pháp Stack/legacy Compose V3 mà `docker stack deploy` hỗ trợ trong môi trường thích hợp. Trên một số công cụ Compose mới, trường version có thể bị cảnh báo obsolete khi dùng `docker compose`; điều đó không đồng nghĩa Stack parser hỗ trợ mọi tính năng Compose mới.

### 14.3 Deploy và xem tasks theo nodes

Trên Swarm manager của lab:

```bash
docker stack deploy -c stack.yml mesh-stack-lab-005

docker stack services mesh-stack-lab-005
docker stack ps mesh-stack-lab-005

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  mesh-stack-lab-005_ingress_web

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  mesh-stack-lab-005_host_web
```

Đợi tasks chạy đúng mong đợi. Nếu host ports bị chiếm, tasks host-mode có thể không chạy. Nếu ingress overlay bị chặn, service có thể có running tasks nhưng client cross-node không kết nối ổn định.

### 14.4 Test node không có task của `ingress_web`

Trên manager:

```bash
docker service ps mesh-stack-lab-005_ingress_web
docker node ls
```

Xác định **một node online, đang tham gia cluster nhưng không có task `ingress_web`**. Với hai replicas trên ba nodes, node trống có thể tồn tại nhưng **không được bảo đảm**: scheduler có thể đặt hai tasks trên cùng hoặc nhiều nodes theo chính sách. Nếu chưa có node trống, đừng sửa placement/drain của cluster đang hoạt động chỉ để chứng minh bài học.

Từ client trong mạng lab được phép:

```bash
curl -i --connect-timeout 3 \
  http://<node-without-ingress-task-ip>:18087/
```

Nếu routing mesh và firewalls đúng, request **có thể nhận HTTP 200** từ nginx task trên node khác. Điều này là trọng tâm của bài: published ingress port có thể nhận traffic trên một node **không chứa backend task**.

Khi test host mode, chọn một node không có `host_web` task nếu cấu hình placement tạo ra node như vậy. Trong file này service host là **global trên các Linux nodes đủ điều kiện**, nên hầu hết nodes Linux healthy đều có task host. Nếu muốn test host-mode node trống, cần **một replicated service host mode 1 task** hoặc placement constraint lab riêng, **không thể** dùng chính global service để mặc định chứng minh node trống.

### 14.5 Quan sát từ nhiều điểm thay vì suy đoán

Thử `curl` tới node-a, node-b và node-c trên `18087`; ghi:

- Node nào client đã kết nối.
- HTTP status/latency và timeout.
- Task đang chạy ở node nào.
- Kết quả `docker service inspect`.
- Node và overlay network trạng thái.
- Có tương quan lỗi với node nào hay không.

Nginx default page giống nhau trên mọi task, nên **không chứng minh thuật toán phân phối chính xác**. Để chứng minh traffic vào từng task, cần instrument app/task ID hoặc đo logs/metrics theo backend, không chỉ đếm HTTP 200.

### 14.6 Cleanup Stack lab

```bash
docker stack rm mesh-stack-lab-005
docker stack services mesh-stack-lab-005
```

`docker stack rm` kích hoạt xóa services/networks theo vòng đời bất đồng bộ; lệnh kiểm tra ngay sau đó có thể thấy tài nguyên chưa biến mất hoàn toàn. Đợi cleanup hoàn tất và xác minh đúng project; **không chạy `docker swarm leave --force` trên nodes thuộc cluster không chỉ phục vụ lab**.

## 15. An toàn: routing mesh có thể mở rộng bề mặt truy cập

### 15.1 Published port thường đáng được coi là endpoint công khai

Khi publish service qua ingress, **nhiều nodes** có thể trở thành điểm vào. Nếu admin API thiếu authentication, việc tưởng chỉ một node chạy task và chỉ node đó có thể nhận traffic là sai.

Trước khi publish:

- Xác định audience: Internet, internal LB, VPN, private subnet hay host-local.
- Giới hạn nguồn truy cập bằng firewall/security groups.
- Áp TLS, authentication và authorization đúng endpoint.
- Không publish database, Docker Engine API, metrics/admin dashboards không được bảo vệ.
- Đặt policies cho ingress/edge proxy và application overlay networks.
- Kiểm tra port scans/attack surface chỉ trong phạm vi được phép.

### 15.2 Ingress overlay và ứng dụng có các ranh giới tin cậy riêng

Swarm routing mesh giúp **định tuyến**, không tự cung cấp:

- Mã hóa nội dung HTTP.
- Identity xác thực của end-user.
- Chống tấn công layer 7.
- Dữ liệu session shared giữa các replicas.
- Phân vùng quyền ứng dụng/dữ liệu theo tenant.
- Network ACL chi tiết trên mọi backend.

Dùng HTTPS/mTLS, auth, secrets, least privilege, rootless/non-root container theo khả năng và security monitoring riêng. Đồng thời **bảo vệ Swarm manager** và Docker Engine API; người có quyền điều khiển Engine có mức quyền rất mạnh đối với workload và secrets.

### 15.3 Client IP và audit logs

Khi request đi qua external LB, NAT hoặc routing mesh, ứng dụng có thể không thấy source IP gốc ở socket theo cách bạn tưởng. Các headers như `X-Forwarded-For` chỉ đáng tin khi:

- Reverse proxy được đặt đúng trust boundary.
- Ứng dụng biết **chỉ chấp nhận forwarded headers từ proxy được tin cậy**.
- LB/edge ghi đè hoặc chuẩn hóa headers thay vì tin dữ liệu do client tự gửi.
- Có correlation/request IDs để trace từ edge tới backend.

Không dùng trực tiếp `X-Forwarded-For` client tự cung cấp để quyết định auth hoặc rate limit mà không kiểm tra.

### 15.4 Port của manager khác port của ứng dụng

Cổng `2377/tcp` dùng cho Swarm control plane **không** phải cổng web app. Cổng Docker daemon API như `2375/tcp` khi không có TLS/auth cũng là bề mặt đặc biệt nguy hiểm và **không nên mở công khai**. Đừng nhầm những cổng quản trị với published app ports.

`7946` và `4789` cần kết nối giữa các nodes theo topology nhưng không nên mở cho Internet. Published app ports cần inbound rule riêng đúng audience.

### 15.5 Docker secrets không nên xuất qua environment/log để debug network

Khi service không kết nối được, đừng chạy `docker inspect` đầy đủ hoặc `printenv` rồi upload logs. Swarm secrets, service env vars, registry auth hoặc overlay network details có thể nhạy cảm. Chỉ lấy trường cần thiết như Endpoint.Ports, task state, network names, error code và timeout.

## 16. Lỗi kết nối thường gặp: xác minh đúng tầng trước khi đổi cấu hình

| Triệu chứng | Nguyên nhân có thể | Chứng cứ đầu tiên | Hướng xử lý |
| --- | --- | --- | --- |
| Client `connection refused` ở node published port | Service chưa publish đúng port/protocol, daemon không active, firewall REJECT | `service inspect .Endpoint.Ports`, `node ls`, firewall | Kiểm tra đúng publish spec và inbound rule |
| Client timeout tới node không chạy task | Ingress overlay bị chặn, VXLAN/7946 lỗi, firewall client-to-node | Test từng node, overlay reachability | Sửa underlay/security groups, không xóa network bừa |
| Local curl được nhưng remote curl timeout | Host inbound firewall, cloud security group, NAT/LB | Curl từ client ở mạng ngoài | Mở đúng published port cho nguồn được phép |
| `docker service ls` có port nhưng `0/2` replicas | Task image pull/placement/resource/health fail | `docker service ps --no-trunc` | Sửa scheduling/runtime trước |
| Ingress mode vẫn không thấy `ss -ltn` bind cổng | Forwarding/NAT không nhất thiết user-space listen socket | `service inspect` và curl | Không coi `ss` là chứng cứ duy nhất |
| Host mode chỉ node có task kết nối được | Đây là hành vi mặc định | `service ps` và mode=host | LB trỏ đúng task nodes hoặc dùng ingress |
| Host mode scale 3 trên 1 node pending | Fixed published port collision | `service ps --no-trunc` | Dùng ingress, global hoặc nhiều nodes/port động |
| Task nghe `127.0.0.1:80` | Process chỉ bind loopback container | App config, test từ task network | Bind đúng container network address |
| Publish `protocol=udp` nhưng app TCP | Protocol mismatch | `Endpoint.Ports`, app listen | Sửa protocol, test đúng client |
| Published port sai | Target/published bị đảo | Service inspect, container process listen | Chỉnh spec theo release plan |
| `EXPOSE 80` nhưng ngoài không kết nối được | Chưa `--publish` | Service ports empty | Công bố cổng nếu thật sự cần |
| Firewall mở 18085 nhưng cross-node lỗi | UDP 4789 hoặc TCP/UDP 7946 bị chặn | Network diagnostics liên node | Sửa overlay firewall/private network |
| Service có tasks nhưng L7 trả 502 | Upstream app chưa ready hoặc proxy target sai | LB logs, app health, service ps | Sửa readiness/proxy, không chỉ Swarm |
| Một số request lớn treo | Overlay/VPN MTU hoặc PMTU blackhole | So request size, packet captures | Chỉnh MTU/network theo runbook |
| Traffic lệch, không 50/50 | Keep-alive, long-lived connections, task capacity | LB/task metrics theo kết nối | Đo phân phối thật, không ép “mỗi request một task” |
| Client IP không đúng | LB/NAT/routing mesh làm đổi source IP | Edge logs vs app logs | Tin forwarded headers từ proxy đúng chuẩn |
| Hostname/path routing không hoạt động | Swarm ingress chỉ L4 | LB config, HTTP Host/path | Thêm L7 reverse proxy |
| HTTPS lỗi certificate | Chưa có TLS termination hoặc cert sai | Edge/backend TLS handshake | Cấu hình cert/SNI/trust đúng nơi |
| DNSRR service không publish ingress được | `endpoint-mode dnsrr` không tương thích `mode=ingress` | Service create error / spec | Chọn VIP+ingress hoặc DNSRR+LB/host mode |
| Node mới không nhận published traffic | Node chưa join đúng, firewall hoặc routing | `node ls`, overlay diagnostics | Kiểm tra advertise/data path và node health |
| Manager không apply service update | Quorum/control-plane issue | Manager status, raft/quorum | Khôi phục quản trị theo runbook, không force leave |
| Rolling update host mode không start-first được | Cổng host đang do old task chiếm | Task scheduling error | Chọn stop-first/placement/port model |
| Deploy stack service không có image | `stack deploy` không build image, worker pull fail | Task error “No such image”/auth | Push image digest đã duyệt tới registry |
| `docker service logs` trống/báo unsupported | Logging driver không hỗ trợ service logs | LogConfig driver | Xem logging backend đúng |
| Service kết nối DB qua published port không ổn | Lấy public ingress thay vì internal service network | Overlay service DNS, topology | Dùng private overlay và service name |
| Swarm ingress đang hoạt động nhưng app trả 500 | Lỗi nghiệp vụ/downstream, không phải routing mesh | App logs, traces, DB metrics | Điều tra ứng dụng, không reset ingress network |
| Port 18085 bị service khác chiếm | Published port conflict | `service ls`, endpoint inventory | Đổi port, review exposure |
| Multiple nodes dùng Docker Desktop local | Thực tế khác Docker Engine Linux multi-node | Engine topology, VM networking | Test bằng lab Linux cluster phù hợp |

### 16.1 Phân tầng chẩn đoán

Một lỗi “không kết nối được” nên chia thành:

1. **Control plane:** service có tồn tại/manager có quorum?
2. **Scheduling:** tasks có running trên nodes phù hợp?
3. **Service endpoint:** `TargetPort`, `PublishedPort`, `PublishMode`, `Protocol` đúng?
4. **Process:** ứng dụng có listen đúng target port/interface?
5. **Node ingress:** client có tới node:published-port qua firewall?
6. **Overlay:** nodes có reach qua UDP 4789 và gossip ports?
7. **Application:** health, TLS, Host header, auth, dependencies có ổn?
8. **LB/proxy:** backend pool, health checks, timeout, headers, TLS trust đúng?

Không bắt đầu bằng việc xóa toàn Swarm/ingress network. Đó là thao tác tác động rộng, có thể làm mất dịch vụ và cần quy trình riêng.

## 17. Runbook điều tra một published port không hoạt động

### 17.1 Thu bằng chứng trước khi thay đổi

Trên **manager của cluster đã xác minh**:

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'

docker node ls
docker service ls
docker service ps --no-trunc <verified-service-name>
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  <verified-service-name>
```

Ghi rõ service, stack, task IDs, node names, mode, target/published ports, timestamp và lỗi observed. Không copy credential, private node IPs hoặc raw inspect output lên kênh không kiểm soát.

### 17.2 Khoanh vùng bằng ma trận client × node

Tạo bảng thử nghiệm:

| Node | Có task? | Ingress port từ client? | Host port từ client? |
| --- | --- | --- | --- |
| A | Có | Kỳ vọng có nếu backend healthy | Có nếu task host-mode lắng nghe |
| B | Có | Kỳ vọng có | Có nếu task host-mode lắng nghe |
| C | Không | **Vẫn có thể nhận ingress** | **Không** do không có host task |
| D | Node down | Không thể kết nối | Không thể kết nối |

Đây là **mẫu kỳ vọng logic**; kết quả thực còn phụ thuộc inbound/outbound firewall, Swarm node state, overlay và ứng dụng.

Nếu A/B ingress OK nhưng C timeout, tập trung vào **node C inbound networking hoặc ingress overlay**, không kết luận task C “bị mất” vì ingress không cần task địa phương.

### 17.3 Chẩn đoán host mode scheduling

Khi mode=host và `docker service ps` báo pending:

- Kiểm tra fixed published port đang bị chiếm trên node.
- Có bao nhiêu nodes đủ điều kiện?
- `deploy.placement.constraints` có loại quá nhiều nodes không?
- Nodes có `availability=drain` không?
- Service mode là replicated hay global?
- Update policy `start-first` có gặp port collision không?

Không đổi thành ingress mode chỉ để task chạy lên nếu external LB đang phụ thuộc vào **direct host path**. Thay mode là thay đổi kiến trúc traffic, cần review.

### 17.4 Sửa đổi có phạm vi và rollback

Nếu cần đổi published port:

1. Kiểm tra client/LB đang dùng port cũ.
2. Chuẩn bị firewall/security-group rules cho port mới.
3. Xác định khả năng chạy song song port cũ và mới theo service spec.
4. Cập nhật service/Stack bằng quy trình release; ghi cấu hình và owner.
5. Test từ client qua các nodes liên quan, không chỉ localhost.
6. Chuyển traffic/LB với health checks.
7. Chỉ đóng port cũ sau khi qua cửa sổ chuyển đổi.
8. Ghi thay đổi và có phương án rollback tới endpoint trước đó nếu hợp lệ.

Không dùng `docker service rm`/`docker swarm leave --force` để “đặt lại cổng” trong production.

## 18. Thiết kế hiệu năng và observability cho routing mesh

### 18.1 Ba cấp đo khác nhau

**External LB:** số connections, HTTP requests, active backend nodes, TLS handshake, error rate và latency.

**Swarm networking:** published endpoint reachability, overlay traffic, packet loss/retransmissions, host kernel/network saturation.

**Service tasks:** throughput, processing latency, CPU/RAM, application errors và downstream dependencies.

Nếu hệ thống chỉ có `docker service ls` báo replicas `3/3` mà không theo dõi L7 errors hoặc connection latency, bạn chưa biết routing mesh có hoạt động tốt với users thật không.

### 18.2 Long-lived connections và session affinity

WebSocket, gRPC streaming hoặc HTTP keep-alive có thể giữ một connection tới một task trong thời gian dài. Tăng replicas không nhất thiết phân phối lại các connections đang mở. Khi task restart, các connections ấy có thể bị ngắt.

Để xử lý:

- Thiết kế client reconnect/backoff và idempotency.
- Nếu cần session state, lưu ngoài container hoặc dùng cơ chế affinity do L7 proxy cung cấp.
- Giảm phụ thuộc vào local in-memory session của một replica.
- Đặt graceful shutdown/connection draining và rollout hợp lý.
- Đo active connections theo task, không chỉ số HTTP requests.

### 18.3 Khi xuất hiện latency tăng do cross-node hops

Routing mesh có thể chuyển traffic từ node nhận request tới node có task khác. Chi phí phụ thuộc topology, VXLAN overhead, underlay latency, CPU/network capacity và packet paths.

Không tự khẳng định routing mesh luôn gây một con số latency cố định. So test cùng workload với:

- Ingress mode + external LB.
- Host mode + external LB hướng đúng task nodes.
- Node-local vs cross-node traffic.
- TLS termination ở edge/backend.
- Request nhỏ/lớn, keep-alive và streaming.

Đánh giá cả **khả năng vận hành/HA**, không chỉ throughput cao nhất trong một benchmark.

### 18.4 Những chỉ số nên giám sát

| Tín hiệu | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| Desired/running tasks | Số backend thực | Xem service ps và scheduling |
| Task failures/restarts | App/host/image lỗi | Logs, healthchecks, capacity |
| Published port connection success | Ingress/host reachability | Test node/client matrix |
| LB backend health | Node path và app health | Chỉnh pools, health checks |
| Request 4xx/5xx | Auth/routing/app downstream | Phân tích HTTP traces |
| p95/p99 latency | Chậm ở edge, overlay hay backend | Phân tầng metrics |
| TCP retransmissions/packet loss | Network path vấn đề | Underlay/MTU/firewall diagnostics |
| Overlay throughput | Cross-node data path | Capacity/encapsulation tuning |
| Node CPU/RAM/network | Congestion/host resource limits | Scale/rebalance theo policy |
| DNS/service lookup failures | Service discovery | Kiểm tra overlay/DNSRR/VIP |
| TLS errors | Certificate/terminator trust | Kiểm tra TLS config |
| Node availability/manager quorum | Control plane | Swarm runbook |

### 18.5 Đừng biến một cổng publish thành lời giải cho mọi networking

Routing mesh giúp public service port, nhưng không thay:

- Service-to-service network segmentation.
- Quản lý secrets/TLS.
- DNS công khai và certificate lifecycle.
- API gateway/ingress proxy.
- Persistent sessions/data consistency.
- Backups/database HA.
- Host patching và supply-chain security.
- Capacity planning và multi-site disaster recovery.

## 19. Những sai lầm thiết kế phổ biến

### 19.1 Dùng `docker run -p` rồi suy ra Swarm hoạt động giống hệt

`docker run -p 18085:80` là publish của **một container trên một Engine**; Swarm `docker service create --publish ...` là publish ở **service endpoint** theo ingress/host mode. Trình quản lý service quyết định tasks/placement; routing mesh có thể nhận traffic trên node không chạy container đó.

### 19.2 Publish tất cả service ports “để dễ debug”

Việc publish trực tiếp cổng DB, Redis, admin console hoặc metrics có thể tăng attack surface. Debug qua private overlay, jump host/proxy được bảo vệ, logs/metrics và controls thích hợp. Không đưa mọi internal service ra ingress chỉ vì có nhu cầu kết nối từ laptop.

### 19.3 Trông chờ Swarm cân bằng theo HTTP path hoặc cookie

Swarm ingress là service-level transport routing, không phải HTTP gateway. Nếu cần `/api` và `/admin` vào hai services trên cùng public port, phải dùng một L7 proxy/gateway nhận cổng đó rồi route.

### 19.4 Dùng `mode=host` nhưng LB gửi tới tất cả nodes

Node không có task host-published sẽ không chuyển request tới node khác; LB phải cập nhật pool hoặc dùng global service/placement thích hợp. Lỗi thường chỉ xuất hiện khi scale/reschedule sau một thời gian hệ thống chạy ổn.

### 19.5 Dùng `mode=ingress` nhưng chỉ mở port trên nodes có task

Routing mesh cho phép client tới node không có task, **nếu inbound rules cho phép**. LB trỏ tất cả nodes nhưng firewall chỉ cho phép một số nodes sẽ làm lỗi không ổn định theo node được chọn.

### 19.6 Dùng DNSRR và ingress publishing trong cùng service

Đây là cấu hình không tương thích với cơ chế endpoint tương ứng; phải chọn kiến trúc phù hợp: VIP + ingress, hoặc DNSRR + load balancer/host publication được thiết kế rõ.

### 19.7 Không tính tới fixed host port khi rolling update

Với host-published port và task cũ còn giữ port, `start-first` có thể không đặt được task mới cùng node. Cần chọn update strategy hoặc tách edge proxy port ra khỏi backend task lifecycle.

### 19.8 Chỉ đo HTTP 200 từ localhost

Localhost curl kiểm tra một node/đường đi. Trong Swarm multi-node, cần ma trận test từ **client ngoài cluster tới từng node phù hợp**, kết hợp kiểm tra service tasks và overlay. Một node nhận 200 không chứng minh node khác hay path cross-node khỏe.

### 19.9 Bỏ qua user sessions khi tăng replicas

Không thể kỳ vọng sessions lưu trong RAM của từng task vẫn nhất quán khi request được route sang task khác. Thiết kế stateless API hoặc external session store/idempotency/affinity có kiểm soát.

### 19.10 Đổi cấu hình production để thí nghiệm

Các thao tác như `docker swarm init`, `docker swarm leave --force`, `docker node update --availability drain`, sửa ingress network hay firewall của managers có phạm vi ảnh hưởng lớn. Chỉ làm trong **lab được cô lập** hoặc change window có approval/rollback.

## 20. Checklist trước khi công bố cổng Swarm

### Thiết kế

- [ ] Biết ứng dụng thực sự lắng nghe **target port** và interface nào.
- [ ] Đã chọn rõ `published`, `target`, `protocol` và `mode`.
- [ ] Biết service có cần public endpoint không hay chỉ internal overlay.
- [ ] Đã chọn ingress vs host dựa trên node placement/LB/latency/availability.
- [ ] Với host mode fixed port, đã xét số tasks tối đa trên mỗi node.
- [ ] Với ingress mode, đã hiểu node không có task vẫn có thể nhận request.
- [ ] Đã xác định L7 proxy/TLS/auth/headers/rate limit cần đặt ở đâu.
- [ ] Đã đánh giá session/long-lived connection behavior và graceful shutdown.
- [ ] Có port inventory tránh xung đột và phơi nhiễm admin/DB endpoints.
- [ ] Có image digest/platform đã duyệt, không chỉ tag trôi.

### Mạng và bảo mật

- [ ] Nodes dùng advertise/data path IPs reach được.
- [ ] Manager control-plane TCP 2377 được bảo vệ trong mạng phù hợp.
- [ ] Node discovery TCP/UDP 7946 và overlay UDP 4789 chỉ mở trong underlay tin cậy.
- [ ] Published app ports chỉ mở tới client/LB được phép.
- [ ] Không dựa vào localhost-binding standalone Compose để giới hạn Swarm ingress.
- [ ] TLS/certificates/secrets được quản lý ở edge/backend phù hợp.
- [ ] Không coi ingress overlay mặc định tự mã hóa mọi app data.
- [ ] Docker Engine API và join tokens được bảo vệ.
- [ ] Monitoring/logs không làm lộ credentials hoặc private topology không cần thiết.
- [ ] Không publish dịch vụ nội bộ chỉ để debug nhanh.

### Triển khai

- [ ] Thực thi từ **đúng Swarm manager/context**.
- [ ] Stack file dùng syntax được `docker stack deploy` hỗ trợ; image đã push nếu multi-node.
- [ ] `docker service ls`/`ps` đạt desired replicas, không chỉ service tồn tại.
- [ ] `docker service inspect .Endpoint.Ports` cho đúng port/protocol/mode.
- [ ] External LB backend pool có health checks và cập nhật theo placement strategy.
- [ ] Thử từ client ngoài cluster trên các nodes cần nhận ingress.
- [ ] Với host mode, chỉ đưa nodes có tasks vào LB.
- [ ] Đã kiểm thử task/node failover và rolling update trong staging/lab.
- [ ] Đã đo request errors, latency và long-lived connections.
- [ ] Có rollback plan khi đổi published port hoặc publish mode.

### Xử lý sự cố

- [ ] Phân biệt lỗi control plane, scheduling, node port, overlay và app.
- [ ] Không dùng `ss`/`netstat` đơn lẻ để kết luận ingress published port không hoạt động.
- [ ] Kiểm tra process listen ở container target port.
- [ ] Kiểm tra firewall ingress từ client và overlay giữa nodes.
- [ ] Xem `docker service ps --no-trunc` để tìm placement/image/health errors.
- [ ] Không xóa/recreate toàn Swarm hoặc ingress network khi chưa rõ nguyên nhân.
- [ ] Không đổi Docker host-mode sang ingress một cách bí mật nếu LB phụ thuộc direct path.
- [ ] Xác minh ứng dụng và metrics sau mọi thay đổi.
- [ ] Ghi lại endpoint, owner, source, tests và incident timeline.

## 21. Câu hỏi tự kiểm tra

1. **Routing mesh trong Swarm để làm gì?** Đưa kết nối tới published port trên một Swarm node tới task của service, kể cả khi task nằm ở node khác.
2. **Node không có task có thể nhận traffic ingress không?** Có, nếu node và network hoạt động, published port mở và vẫn có backend hợp lệ.
3. **`target=80` chỉ gì?** Cổng mà ứng dụng trong service task lắng nghe.
4. **`published=18085` chỉ gì?** Cổng mà client kết nối tới trên node theo publish mode.
5. **`EXPOSE 80` có mở cổng host không?** Không; đó là metadata image.
6. **Cách mặc định khi publish service port thường là ingress hay host?** Ingress nếu không cấu hình khác trong trường hợp tương ứng.
7. **Muốn UDP phải làm gì?** Publish `protocol=udp` và có server thật nghe UDP ở target.
8. **Swarm ingress có tự terminate TLS không?** Không; cần app/proxy/LB.
9. **Routing mesh có HTTP path routing theo Host header không?** Không; đó là công việc của L7 proxy.
10. **Ingress mode có cần một cổng host riêng cho mỗi replica không?** Không, service dùng published port chung qua routing mesh.
11. **Host mode có routing mesh forwarding tới task node khác không?** Không cho published port đó.
12. **Host mode với fixed published port có chạy hai tasks trên cùng node cùng port không?** Không theo cách bind thông thường; dễ collision.
13. **Vì sao global service hợp với host-published fixed port?** Một task trên mỗi eligible node, giảm conflict giữa replicas trên cùng node.
14. **Client có cần biết task đang ở đâu khi dùng ingress không?** Không nhất thiết; có thể vào một Swarm node reachable.
15. **Client/LB cần biết gì với host mode?** Nodes thực sự đang có tasks và published port tương ứng.
16. **VIP nội bộ khác routing mesh ra sao?** VIP phục vụ internal service discovery/load balancing trên overlay; routing mesh nhận published traffic ngoài vào service.
17. **DNSRR trả về gì?** Nhiều task IPs cho internal service discovery, client/LB chọn backend.
18. **DNSRR có kết hợp trực tiếp với `mode=ingress` published port không?** Không trong mô hình Swarm endpoint được hỗ trợ.
19. **`docker service inspect .Endpoint.Ports` cho biết gì?** Published/target/protocol/mode được cấu hình; không tự chứng minh đường network thông.
20. **Cần firewall port nào giữa Swarm nodes cho overlay?** Thường TCP/UDP 7946 và UDP 4789, cùng TCP 2377 cho manager control plane theo topology.
21. **Tại sao không mở UDP 4789 công khai ra Internet?** Nó mang VXLAN overlay traffic và tạo bề mặt tấn công đáng kể.
22. **Published port của ingress có phải luôn bind loopback-only được như standalone Compose không?** Không nên giả định; giới hạn truy cập bằng firewall/LB/network.
23. **`docker service ps` giúp gì?** Cho biết tasks, nodes, trạng thái và lỗi scheduling.
24. **Replicas `0/3` nhưng port đã publish có nghĩa HTTP phục vụ được không?** Không; không có backend tasks sẵn sàng.
25. **Vì sao curl localhost thành công không đủ?** Chưa kiểm tra client external, node khác và overlay cross-node.
26. **HTTP keep-alive có được cân bằng lại cho từng request không?** Không nhất thiết; nhiều requests có thể đi cùng một connection.
27. **Routing mesh có bảo đảm sticky session không?** Không như một tính năng L7 session affinity hoàn chỉnh.
28. **Một task mất thì các TCP connections đang mở có luôn được giữ nguyên không?** Không; thường có thể bị ngắt.
29. **`docker stack deploy` có tự build image từ Dockerfile không?** Không như Compose local; phải cung cấp image từ registry phù hợp.
30. **Tại sao image chỉ nằm trong manager có thể làm task ở worker fail?** Worker cần pull image có thể truy cập hoặc artifact tương ứng ở node đó.
31. **`docker service logs` có đọc được mọi logging driver không?** Không; phụ thuộc driver được hỗ trợ.
32. **Nếu host mode task pending khi scale, nên kiểm tra gì?** Host port collision, node availability, placement constraints, capacity.
33. **Ingress port trên node không có task timeout, nhưng node có task OK: nghi ngờ gì?** Firewall/overlay/underlay của node trống hoặc routing mesh path.
34. **Vì sao VIP/DNSRR không nên coi là external DNS?** Chúng phục vụ service discovery nội bộ, không tự công bố public records.
35. **Chọn ingress hay host có thể chỉ dựa vào benchmark throughput không?** Không; còn availability, LB automation, security, MTU và vận hành.
36. **Manager quorum mất có nghĩa mọi data plane request lập tức chết?** Không nhất thiết; control-plane thay đổi và data-plane đang hoạt động là hai trạng thái cần kiểm tra riêng.
37. **Vì sao node scale-up không yêu cầu thêm published port ở ingress?** Service giữ cổng cấp endpoint, chỉ số backend tasks thay đổi.
38. **Vì sao update `start-first` có thể khó ở host mode?** Old/new tasks cùng node có thể tranh fixed published port.
39. **Cách xử lý client IP khi qua proxy/routing mesh?** Thiết kế log/forwarded headers có trust boundary rõ, không tin headers client tùy ý.
40. **Điều kiện quan trọng để routing mesh hoạt động trên nhiều node?** Service có running tasks, đúng published/target/protocol, inbound firewall và các đường overlay giữa nodes khỏe.
41. **Lab một node chứng minh điều gì và chưa chứng minh điều gì?** Chứng minh service publish/scale chia cổng; chưa chứng minh cross-node forwarding.
42. **Tại sao không chạy `docker swarm leave --force` để dọn một service lab?** Nó thay đổi membership/quorum và ảnh hưởng workload khác.
43. **Khi nào cần external L7 LB?** Khi cần TLS termination, host/path routing, WAF, sticky sessions, auth, health checks hoặc kiểm soát traffic chi tiết.
44. **Một service nội bộ không cần client ngoài có nên publish port không?** Thông thường không; dùng user-defined overlay và service discovery.
45. **Thông điệp quan trọng nhất?** **Ingress công bố cổng cho service trên các Swarm nodes và có routing mesh; host chỉ nhận traffic trên node có task, nên placement và LB cần biết rõ.**

**Ghi nhớ:** **`target` là cổng ứng dụng bên trong task; `published` là cổng client nhìn thấy; `mode` quyết định đường đi.** Với **`mode=ingress`**, routing mesh trên các Swarm nodes có thể nhận request rồi chuyển qua ingress overlay đến task, kể cả node nhận request không chạy task. Với **`mode=host`**, cổng được phục vụ trên node có task và không có routing mesh forwarding, nên phải thiết kế placement/port collisions/external LB phù hợp. Tách bạch **VIP/DNSRR nội bộ** với **published ingress**, bảo vệ TCP 2377, TCP/UDP 7946, UDP 4789 trong network tin cậy, mở published ports chỉ cho đối tượng cần thiết và dùng L7 proxy khi cần TLS/hostname/path/session routing. Khi lỗi, **xác minh đúng Engine → service/task → endpoint spec → firewall → overlay → ứng dụng**, không xóa cluster hoặc tự sửa networking internals theo phỏng đoán.

