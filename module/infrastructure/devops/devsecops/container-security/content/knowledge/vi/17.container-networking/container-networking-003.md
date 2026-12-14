# Giới hạn địa chỉ lắng nghe và truy cập từ bên ngoài

Một ứng dụng chỉ cần trả lời request từ reverse proxy nội bộ nhưng lại lắng nghe trên `0.0.0.0:8080` và được Docker publish bằng `-p 8080:8080`. Khi host có địa chỉ mạng công khai, dịch vụ có thể xuất hiện trên nhiều giao diện hơn dự kiến. Một dashboard dùng tài khoản mặc định, cổng debug của ứng dụng hoặc endpoint metrics chưa xác thực có thể bị truy cập từ nơi không được phép. Tình huống ngược lại cũng phổ biến: ứng dụng trong container chỉ bind `127.0.0.1` nên Kubernetes Service không kết nối được tới Pod IP; người vận hành tưởng firewall đang chặn và vội mở rộng quyền mạng sai chỗ.

Bài học **“Giới hạn địa chỉ lắng nghe và truy cập từ bên ngoài”** thuộc chương **Mạng container** của module **DEVSECOPS_CONTAINER_SECURITY**. Trong hành trình bảo vệ container từ image, quét lỗ hổng, SBOM, registry, đặc quyền Linux và secrets tới Pod/Kubernetes, giám sát runtime và ứng phó sự cố, giới hạn **địa chỉ nhận kết nối** và **đường đi từ client tới tiến trình** là một kiểm soát quan trọng để giảm bề mặt tấn công. Đích đến không phải “đóng mọi cổng”, mà là **chỉ cho đúng đối tượng kết nối đúng dịch vụ qua đúng đường được phê duyệt, có bằng chứng kiểm chứng được**.

> **Điểm cần nhớ nhất:** Địa chỉ tiến trình bind **bên trong network namespace của container** không đồng nghĩa địa chỉ host publish; Docker port publishing khác Kubernetes Service/Ingress; và “không có Ingress công khai” không có nghĩa mọi Pod khác trong cluster đều bị chặn. Kiểm soát phải được áp ở những lớp phù hợp: **application listener → container/Pod network → host/node → firewall/Cloud LB → gateway → xác thực/ủy quyền**.

Các địa chỉ RFC 5737 như `192.0.2.10`, `198.51.100.20`, `203.0.113.5` và miền `example.test` trong bài dùng làm ví dụ tài liệu, không chỉ đến hạ tầng thật. Chỉ chạy lệnh Docker/Kubernetes trên máy lab hoặc hệ thống được ủy quyền. Không chủ động dò cổng, quét mạng Internet hoặc kiểm thử endpoint của bên thứ ba khi chưa có phép; các bài lab ưu tiên quan sát cấu hình và kiểm tra kết nối an toàn trên dịch vụ tự tạo.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `127.0.0.1`, `0.0.0.0`, địa chỉ IP cụ thể và `::1`/`::` khi một tiến trình mở TCP/UDP listener trong network namespace.
2. Giải thích vì sao một tiến trình bind loopback **trong container** có thể không truy cập được qua Docker `-p` hoặc Kubernetes Service, dù port mapping đã tạo.
3. Tách biệt metadata Dockerfile `EXPOSE`, Docker `--publish`, Compose `ports`/`expose`, `host network` và kết nối giữa containers trên user-defined network.
4. Thiết kế publish loopback-only cho công cụ developer, internal-only cho dịch vụ nội bộ và truy cập public **chỉ qua reverse proxy/gateway được phê duyệt**.
5. Nhận diện các đường IPv4/IPv6, bridge, NAT, NodePort, LoadBalancer, Ingress/Gateway và hostPort có thể làm dịch vụ phơi lộ ngoài dự kiến.
6. Phân biệt Kubernetes `ClusterIP`, `NodePort`, `LoadBalancer`, Ingress/Gateway và `NetworkPolicy`; viết default-deny/allow policy có selector chính xác.
7. Xem xét tình huống nhiều containers cùng Pod chia sẻ loopback, `kubectl port-forward` mở socket trên máy người vận hành và rủi ro SSRF/lateral movement.
8. Thu thập bằng chứng về **intended exposure** và **effective exposure** bằng `ss`, Docker inspection, Kubernetes objects, firewall rule và test kết nối hợp lệ.
9. Thực hiện bài lab an toàn, phát hiện sai cấu hình, đề xuất policy-as-code, cảnh báo drift và runbook ứng phó khi một endpoint bị phơi lộ.

## 1. Mô hình tư duy: tiến trình lắng nghe ở đâu và ai đi tới được?

### 1.1. Một listener có tối thiểu bốn thông tin

Một TCP/UDP socket được mô tả bằng:

- **Network namespace** chứa socket (host, Docker bridge container, Kubernetes Pod, hostNetwork Pod...).
- **Local address** được bind, ví dụ `127.0.0.1`, `0.0.0.0`, `10.244.2.7`, `::1`.
- **Local port** và **transport protocol** (TCP hay UDP; có thể thêm socket Unix).
- **Application protocol** phía trên (HTTP, HTTPS, gRPC, DNS, debug protocol...), bao gồm authentication, TLS và authorization nếu có.

Hai listener cùng `127.0.0.1:8080` nhưng ở **hai network namespaces khác nhau** không phải cùng một điểm truy cập. Một ứng dụng bind `0.0.0.0` cũng **không tự tạo Internet exposure** nếu không có route/publish/firewall cho người ngoài đi tới namespace đó. Ngược lại, listener bind cụ thể vẫn có thể bị phơi lộ do routing, proxy hoặc một network policy cho phép.

### 1.2. Bảng ý nghĩa địa chỉ IPv4

| Địa chỉ ứng dụng bind | Ý nghĩa trong **namespace đó** | Điều không được suy ra |
| --- | --- | --- |
| `127.0.0.1:8080` | Chỉ nhận kết nối tới IPv4 loopback của namespace | Không có bất cứ proxy/port-forward nào đưa traffic tới app; loopback này không phải host loopback nếu ở container |
| `0.0.0.0:8080` | Wildcard IPv4: listener nhận kết nối qua mọi địa chỉ IPv4 local phù hợp trong namespace | Cổng đã được publish tới Internet |
| `172.18.0.4:8080` | Chỉ bind địa chỉ container cụ thể (nếu có trong namespace) | Địa chỉ đó ổn định qua recreate hoặc mọi client reach được |
| `192.0.2.10:8080` | Bind một địa chỉ cụ thể nếu giao diện/namespace sở hữu địa chỉ đó | Client ngoài mạng có route/firewall để tới được |
| Không có listener TCP/8080 | Không có TCP server mở port đó tại thời điểm quan sát | Không có UDP service, socket Unix hoặc server khởi động sau đó |

**Loopback luôn theo namespace.** `127.0.0.1` trong một container ở Docker bridge thường trỏ về chính container đó, không phải `127.0.0.1` của Docker host. Trong Kubernetes, tất cả containers **trong cùng một Pod** thường chia sẻ network namespace nên có thể dùng Pod-loopback để gọi nhau.

### 1.3. Wildcard không phải IP có thể kết nối từ client

`0.0.0.0` là ký hiệu “mọi địa chỉ IPv4” cho bind phía server; client không nên dùng `http://0.0.0.0:8080` làm địa chỉ đích để chứng minh traffic thực. Hãy test bằng địa chỉ phù hợp từng điểm nhìn: `127.0.0.1` ở chính namespace, container IP, host loopback, host private IP, load balancer DNS hoặc domain công khai.

### 1.4. Một đường truy cập end-to-end

~~~mermaid
flowchart LR
    USER["Client ngoài Internet"]
    DNS["DNS + public endpoint"]
    FW["Cloud firewall / ACL / SG"]
    LB["Load Balancer / Gateway"]
    HOST["Host/node network + NAT/routing"]
    POD["Container/Pod network"]
    APP["Application listener"]
    USER --> DNS --> FW --> LB --> HOST --> POD --> APP
~~~

Sơ đồ là ví dụ, **không phải mọi triển khai đều có từng hop**: Docker local không có LB; managed Kubernetes CNI có đường datapath khác iptables NAT; service mesh đưa thêm sidecar/proxy. Bài đánh giá exposure phải bắt đầu từ **client/actor muốn truy cập** và vẽ đường đến đúng listener, kiểm xác thực và allow/deny ở từng đoạn.

### 1.5. “Có thể mở TCP” khác “được phép gọi API”

Một port có thể reachable ở TCP level nhưng API dùng mTLS, OAuth và RBAC vẫn từ chối các request không hợp lệ. Đây là defense-in-depth hữu ích, nhưng **không nên lấy application authentication thay cho việc hạn chế public exposure** nếu dịch vụ không được thiết kế cho Internet. Ngược lại, một NetworkPolicy chặn kết nối không sửa lỗi authorization trong API nếu attacker đến từ Pod hoặc gateway được phép.

## 2. Network namespace, loopback và địa chỉ lắng nghe

### 2.1. Host namespace và container namespace

Với Docker bridge networking thông thường:

~~~text
Docker host network namespace:
  lo          127.0.0.1
  eth0        192.0.2.10 (ví dụ)
  bridge      172.18.0.1
          |
          | virtual ethernet / bridge / routing
          v
Container network namespace:
  lo          127.0.0.1
  eth0        172.18.0.4

Container app bind:
  127.0.0.1:8080  -> chỉ loopback trong container
  0.0.0.0:8080    -> nhận ở 127.0.0.1 và 172.18.0.4, nếu policy cho phép
~~~

Nếu host publish `127.0.0.1:18080 → 172.18.0.4:8080`, ứng dụng phải nhận được kết nối tại **địa chỉ được chuyển tiếp tới**; bind chỉ `127.0.0.1` của container thường không đủ. Đây là lỗi thường gặp khi đưa một dev server vốn chỉ phục vụ localhost lên Docker/Kubernetes.

### 2.2. Bind address và publish address là hai câu hỏi độc lập

| Câu hỏi | Ví dụ | Nơi cấu hình |
| --- | --- | --- |
| **Process lắng nghe địa chỉ nào?** | App `--host 0.0.0.0 --port 8080` | App/web server framework |
| **Host nhận port được publish trên địa chỉ nào?** | Docker `-p 127.0.0.1:18080:8080` | Docker daemon / CLI |
| **Ai đi tới host?** | Host firewall chỉ cho laptop/VPN | Host firewall / cloud security group |
| **Ai đi tới Pod?** | `NetworkPolicy` chỉ cho gateway | CNI/network policy |
| **Có user identity được kiểm?** | Gateway OAuth/mTLS | Proxy/application layer |

Một lựa chọn phổ biến **đúng cho Docker bridge**: app bind `0.0.0.0:8080` bên trong container để Docker forward tới container IP; host publish **chỉ** `127.0.0.1:18080` cho công cụ dev. Về mặt bảo mật điều này khác hẳn host publish `0.0.0.0:18080`, dù listener trong container giống nhau.

### 2.3. Loopback không phải ranh giới giữa các process cùng namespace

Nếu nhiều processes chạy cùng namespace, tất cả có thể kết nối tới loopback socket; vì thế một debug server bind loopback chỉ giúp giảm **network exposure từ namespace khác**, không cô lập nó khỏi một process độc hại **cùng namespace**.

Trong Kubernetes, sidecar container có thể truy cập listener của application container qua `localhost` trong cùng Pod. Nếu một sidecar không tin cậy bị compromise, “service chỉ bind loopback” không bảo vệ khỏi sidecar đó; cần bổ sung trust partitioning, process isolation và quyền secrets.

### 2.4. Không suy từ source code sang listener thật

Một Dockerfile có `ENV HOST=127.0.0.1` nhưng Kubernetes override `HOST=0.0.0.0`; hoặc code framework có default host khác giữa development và production. Config còn có thể đổi qua flags, sidecar/mesh, systemd socket activation và env injection. Cần xác minh **listener effective** bằng runtime observation và kết nối thử hợp lệ theo từng namespace.

## 3. Docker: `EXPOSE`, `--publish` và port thực sự có thể truy cập

### 3.1. `EXPOSE` trong Dockerfile chỉ là metadata

~~~dockerfile
FROM registry.example.test/base/runtime@sha256:<BASE_DIGEST>
WORKDIR /app
COPY app /app/app
EXPOSE 8080/tcp
USER 10001:10001
ENTRYPOINT ["/app/app"]
~~~

`EXPOSE 8080/tcp` mô tả port mà ứng dụng có thể dùng; nó **không tự bind socket, không publish cổng ra host và không mở firewall**. Nếu binary không lắng nghe, EXPOSE không làm server xuất hiện. Một container có thể lắng nghe port khác hoàn toàn dù Dockerfile chỉ EXPOSE 8080.

### 3.2. Các biến thể `docker run -p`

| Lệnh publish mẫu | Thường có nghĩa với Docker bridge | Rủi ro/điều kiện |
| --- | --- | --- |
| Không `-p` | Không tạo host published port | Containers trên mạng phù hợp vẫn có thể kết nối nhau |
| `-p 18080:8080` | Publish host TCP port 18080 trên **mọi host interfaces** theo cấu hình mặc định thường gặp | Có thể reachable qua host private/public IP, tùy firewall/NAT/daemon |
| `-p 127.0.0.1:18080:8080` | Bind host-published TCP port vào host IPv4 loopback | Phục vụ dev local; cần kiểm Docker version/daemon và IPv6 |
| `-p 192.0.2.10:18080:8080` | Bind vào một IPv4 host address cụ thể, nếu có | IP phải thuộc host; route/firewall vẫn quyết định reachability |
| `-p 18053:53/udp` | Publish UDP (không phải TCP) | DNS-like UDP service có exposure riêng |
| `-P` hoặc `--publish-all` | Publish **các ports được EXPOSE** tới các host ports được chọn tự động | Dễ tạo published ports ngoài dự kiến; không dùng tùy tiện |

Các mẫu trên giả định Docker bridge networking trên Linux và tính năng publish được hỗ trợ. Docker Desktop, rootless networking, daemon `default-address-pools`/port binding, userland proxy, IPv6, direct routing hoặc firewall rules có thể làm chi tiết khác. Luôn kiểm chứng trên runtime/version thực.

### 3.3. Mẫu dev local ưu tiên loopback-only

~~~sh
# CHỈ TRONG LAB, với image thực đã được duyệt.
# App bên trong image phải lắng nghe container IP hoặc 0.0.0.0:8080.
docker run --rm \
  --name api-local-lab \
  -p 127.0.0.1:18080:8080/tcp \
  registry.example.test/lab/api@sha256:<DIGEST>
~~~

Khi thành công, từ chính Docker host có thể dùng `http://127.0.0.1:18080`; từ máy khác không nên tự giả định kết nối được. Nhưng **chưa đủ để khẳng định cách ly tuyệt đối**: phải xét Docker daemon/version và network paths; Docker documentation ghi nhận trên các versions cũ có trường hợp localhost-published port vẫn có thể bị host khác cùng L2 segment truy cập trong một số cấu hình. Vì vậy cần giữ Docker cập nhật và kiểm cả host firewall, không chỉ nhìn text `127.0.0.1`.

### 3.4. Tại sao `-p 18080:8080` dễ bị hiểu sai?

Nhiều người nghĩ lệnh trên chỉ giúp truy cập localhost ở máy chạy Docker. Trong cấu hình phổ biến, host published port không kèm host IP sẽ nghe trên các host interfaces được hỗ trợ, có thể bao gồm IPv6 tùy daemon. Nếu host ở mạng văn phòng hoặc cloud và firewall cho phép, **client khác có thể đến**. Muốn bảo vệ dev tools, chỉ định host IP rõ hoặc tránh publish; đừng dùng wildcard mặc định vì tiện.

### 3.5. Port mapping không bảo vệ đường container-to-container

Trên cùng một user-defined bridge network, container A có thể truy cập port của container B bằng service name/container IP nếu routing/firewall/policy cho phép, **dù B không có `-p`**. Publish là chủ yếu để đưa port ra host; nó không phải firewall giữa containers.

Vì vậy với service database nội bộ, không publish tới host vẫn là một bước tốt, nhưng cần phân tách Docker networks, chỉ kết nối đúng service peers, IAM/database authentication và nếu cần network controls ở host/CNI để hạn chế lateral movement.

## 4. Docker Compose: giới hạn published ports theo môi trường

### 4.1. `ports` khác `expose`

Với Docker Compose:

- `ports` tạo mapping từ host tới container theo cú pháp/driver hỗ trợ.
- `expose` mô tả ports để các services liên quan biết; **không tự publish lên host**, và không phải một cơ chế ACL chặn service khác trên cùng mạng.
- Không khai `ports` thường là lựa chọn đúng cho database/worker mà chỉ service khác trong Docker network cần gọi.
- `networks` quyết định service tham gia những mạng nào; dùng mạng riêng để giảm phạm vi kết nối.

### 4.2. Compose lab: public reverse proxy, backend và DB nội bộ

~~~yaml
# MINH HỌA; image refs và chứng thư chỉ là placeholders.
services:
  gateway:
    image: registry.example.test/lab/gateway@sha256:<GATEWAY_DIGEST>
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - frontend
    depends_on:
      - api

  api:
    image: registry.example.test/lab/api@sha256:<API_DIGEST>
    expose:
      - "8080"
    networks:
      - frontend
      - data
    environment:
      APP_LISTEN_ADDRESS: "0.0.0.0"
      APP_LISTEN_PORT: "8080"

  database:
    image: registry.example.test/lab/database@sha256:<DB_DIGEST>
    expose:
      - "5432"
    networks:
      - data

networks:
  frontend: {}
  data:
    internal: true
~~~

Đây là ví dụ kiến trúc, **không phải stack đầy đủ để chạy ngay**: gateway cần cấu hình forward tới `api:8080`; API và DB cần cấu hình authentication, secrets/volumes, readiness và quyền riêng. Với topology này, `gateway` chỉ ở frontend; `database` chỉ ở data; `api` nối cả hai. `internal: true` ảnh hưởng external connectivity/routing của mạng theo implementation, nhưng **không tạo authentication hay firewall L7 giữa các services cùng network**. Khi container có nhiều network interfaces, hành vi egress/default route và network reachability cần được xác minh trên runtime thực.

Trong production, gateway có thể là Ingress Controller hoặc load balancer ngoài host; khi đó không copy nguyên mapping loopback của dev vào mọi môi trường.

### 4.3. Compose long syntax khi muốn host IP rõ ràng

~~~yaml
services:
  gateway:
    image: registry.example.test/lab/gateway@sha256:<DIGEST>
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Long syntax giúp hiển thị rõ host bind. Tính năng `host_ip`/binding support và chuyển đổi sang engine phụ thuộc Compose implementation, phiên bản và network mode; không suy từ việc YAML parse thành công rằng firewall thực tế đã đóng. Kiểm `docker compose config`, `docker compose ps`, `docker port` và host listener/netfilter khi cần.

### 4.4. Anti-pattern: publish database ra mọi host interface

~~~yaml
# KHÔNG KHUYẾN NGHỊ cho database chỉ phục vụ nội bộ.
services:
  database:
    image: registry.example.test/lab/database@sha256:<DIGEST>
    ports:
      - "5432:5432"
~~~

Nhiều người nghĩ không có người biết password DB thì cổng public là an toàn. Thực tế, network exposure mở rộng khả năng brute-force, khai thác lỗ hổng DB, brute protocol parsing hoặc DoS. Giải pháp thường là không publish; chỉ cho API trên mạng data kết nối, với DB user/password/TLS phù hợp và phân quyền tối thiểu.

Nếu quản trị viên thật sự cần truy cập DB từ laptop, ưu tiên **VPN/bastion/SSH tunnel được phê duyệt**, có audit và thời hạn, hoặc publish loopback trong lab. Không mở cổng `0.0.0.0:5432` chỉ để tiện debug.

### 4.5. File override giữa dev/staging/prod

Một mẫu quản trị:

~~~text
compose.yaml              # Services/networks, backend không published
compose.dev.yaml          # Bind gateway debug trên 127.0.0.1 của host
compose.staging.yaml      # Route qua shared gateway/trust network kiểm soát
compose.production.yaml   # Không bật debug port; TLS + reverse proxy
~~~

Khi merge nhiều Compose files, giá trị `ports` có semantics merge/override tùy spec; không giả định thêm một override sẽ tự xóa mọi mapping trong base. Phải kiểm **rendered config** của môi trường cuối cùng và engine state. Nếu file ghi secrets qua env interpolation, tránh in `docker compose config` vào log công khai.

### 4.6. Compose `network_mode: host` thay đổi hoàn toàn mô hình

Ở chế độ host networking (khi runtime/platform hỗ trợ), container chia sẻ network namespace của host; `-p`/`ports` không còn NAT mapping như bridge. Ứng dụng bind `0.0.0.0` có thể lắng nghe trực tiếp host interfaces; bind `127.0.0.1` là host loopback. Đây không phải cách “sửa cho nhanh” khi bridge port forwarding không chạy: cần review firewall, port collisions, privilege, rootless/Desktop capabilities và blast radius.

## 5. Phân tách Docker networks và đường lateral movement

### 5.1. Host publish là một hướng, container-to-container là hướng khác

Hãy vẽ ba actors:

~~~text
External client ---> Docker host published port ---> gateway container
                                                    |
                                                    v
                                               api container
                                                    |
                                                    v
                                               database container

Other container on same Docker network ---?-------> api/database
~~~

Câu hỏi cho mỗi cạnh:

1. Hai containers có ở cùng network hay có route được phép không?
2. Service có thực sự lắng nghe trên interface nhận traffic đó không?
3. Có firewall/iptables/nftables, bridge isolation hoặc network driver policy nào?
4. Application có authentication, TLS/mTLS, authorization và input validation không?
5. Có direct host routing, overlay network hay VPN cung cấp đường khác không?

Không trả lời “an toàn vì không có `-p`” nếu attacker có thể chạy một container khác trong cùng namespace/network hoặc chiếm một service frontend.

### 5.2. User-defined bridge và isolation

Docker user-defined bridge giúp các containers cùng network giao tiếp và có thể resolve tên theo DNS nội bộ. Tách `frontend` và `data` giúp hạn chế containers không được attach vào `data`. Nhưng nếu một container được gắn vào cả hai, nó có thể là đường trung gian nếu ứng dụng/proxy có lỗi. Chỉ attach những service thực sự cần hai phía.

Một tài khoản có quyền điều khiển Docker daemon thường có quyền lớn đối với host/containers và có thể attach containers vào networks hoặc xem data. Network separation **không tạo ranh giới bảo mật trước một adversary đã có quyền quản trị Docker daemon**.

### 5.3. Mạng `internal` không đồng nghĩa “tự động không có đường ra Internet trong mọi trường hợp”

Đối với Docker network drivers hỗ trợ, `internal: true` nhằm cô lập mạng khỏi external routing. Nhưng một container gắn thêm network khác, host network, proxy, sidecar hoặc runtime cấu hình khác vẫn có thể tạo đường ra. Các ứng dụng cần kiểm DNS, egress và routes thực chứ không chỉ xem một flag. Đặc biệt, `internal` không hạn chế L7 requests giữa các services trên mạng đó.

### 5.4. Port publishing khác host firewall

Docker daemon có thể cấu hình NAT/filtering rules khi publish port. Nếu host firewall cấu hình sai hoặc policy không kiểm các Docker-generated forwarding chains, cổng có thể reachable dù quản trị viên tưởng firewall đã đóng. Mặt khác, host firewall có thể chặn một published port mà Docker báo vẫn tồn tại.

Do đó:

- Kiểm Docker effective bindings và daemon behavior.
- Kiểm host firewall/CNI/nftables/iptables policy trên host được phép.
- Kiểm cloud security group/NACL và load balancer rules.
- Thử kết nối **từ vị trí client có thẩm quyền** phù hợp, không dựa chỉ vào dashboard.
- Đảm bảo khi Docker/firewall restart, chính sách còn được áp như mong đợi.

Không dùng `ufw status` hoặc một danh sách rules đơn lẻ để kết luận chắc chắn khi traffic có thể đi qua forwarding/NAT chain khác. Tùy nền tảng, cách Docker tương tác với host firewall thay đổi theo version/backend.

### 5.5. Overlay, Swarm và plugin networking

Với overlay networks hoặc Docker Swarm services, routing mesh và publish semantics khác bridge local; việc publish service port có thể xuất hiện trên nhiều nodes theo loại publish/ingress. Không áp trực tiếp `127.0.0.1:...` của Docker bridge local sang Swarm mà không kiểm host-level routing và mode. Mỗi network driver/plugin cần đánh giá capability, routing, encryption và segmentation riêng.

## 6. IPv6 và dual-stack: không chỉ kiểm `127.0.0.1`

### 6.1. Ba địa chỉ IPv6 quan trọng

| Địa chỉ | Ý nghĩa | Ví dụ kiểm tra |
| --- | --- | --- |
| `::1` | Loopback IPv6 của namespace | `http://[::1]:8080` từ namespace đó |
| `::` | Wildcard IPv6: mọi địa chỉ IPv6 local phù hợp | Một listener `[::]:8080` có thể nhận IPv6 trên nhiều interfaces |
| IPv6 cụ thể | Bind một interface/address đã được gán | Kiểm routes/firewall/Cloud IPv6 reachability |

**Dual-stack nuance:** Một socket IPv6 wildcard `::` có thể nhận IPv4-mapped connections nếu `IPV6_V6ONLY` disabled và ứng dụng/runtime cho phép; một số framework/OS lại đặt v6-only. Không kết luận “chỉ IPv6” hoặc “chỉ IPv4” từ một dòng `[::]:8080` nếu chưa xem socket options và test đúng family.

### 6.2. Host publish IPv4 loopback không tự mô tả IPv6

Khi dùng `-p 127.0.0.1:18080:8080`, mục tiêu là bind host IPv4 loopback. Nhưng nếu có **một published binding hoặc reverse proxy khác** trên `[::]:18080`, IPv6 client có thể có đường đi riêng. Phải kiểm toàn bộ bindings cho port tương ứng; đừng dựa vào kiểm `curl 127.0.0.1` rồi tuyên bố mọi remote paths đều đóng.

Tùy Docker daemon `userland-proxy` và IPv6 bridge settings, một mapping không kèm host IP có thể tạo IPv6 exposure theo semantics riêng. Kiểm kết quả thực trên host và firewall IPv4 **lẫn IPv6**.

### 6.3. Ví dụ IPv4-only loopback và IPv6 loopback

Ở lab, nếu thực sự muốn phục vụ cả hai loopback families, application và container/host publishing phải cấu hình tương ứng. Một số ứng dụng có thể mở hai listeners:

~~~text
127.0.0.1:18080  # host IPv4 loopback
[::1]:18080      # host IPv6 loopback
~~~

Đây là **mục tiêu kiểm tra**, không phải bảo đảm Docker `-p` sẽ tự cấu hình đủ hai sockets cho mọi version. Cần xác minh bằng `ss -lnt`, Docker mappings và truy cập `curl -4`/`curl -6` theo path thực.

### 6.4. Public IPv6 có thể bỏ qua lớp NAT IPv4 vốn được coi là “bảo vệ”

Một workload/host có IPv6 routable có thể được truy cập trực tiếp nếu routing/firewall/cloud policies cho phép, kể cả khi IPv4 chỉ private/NAT. NAT không phải một kiểm soát bảo mật thay stateful firewall; IPv6 yêu cầu chính sách ingress/egress rõ ràng như IPv4. Kế hoạch exposure phải liệt kê các AAAA records, IPv6 load balancer listeners, node IPv6 addresses và dual-stack Services nếu có.

### 6.5. Kiểm listener bằng công cụ phù hợp

~~~sh
# READ-ONLY, chỉ trên host/VM lab hoặc hệ thống bạn quản trị.
ss -lnt
ss -lnu

# Nếu có curl và local service lab được phép:
curl --ipv4 --max-time 3 -I http://127.0.0.1:18080/
curl --ipv6 --max-time 3 -I http://[::1]:18080/
~~~

`ss -lnt` hiển thị local addresses của TCP listeners trên **namespace đang chạy lệnh**; không hiện listener trong network namespace khác trừ khi đi vào namespace đó theo quyền phù hợp. `-I` gửi HTTP HEAD và có thể bị app không hỗ trợ; khi đó HTTP status 405 là tín hiệu ứng dụng có nhận request, không đồng nghĩa port đóng. `curl` còn có thể bị ảnh hưởng bởi proxy environment variables; điều tra cần kiểm no-proxy để không đọc nhầm đường đi.

Không chạy lệnh connect/scan vào public IP không thuộc phạm vi cho phép.

## 7. Host network, hostPort và giao tiếp cùng host

### 7.1. Docker `--network host`

Với host network trên nền tảng hỗ trợ:

~~~sh
# CHỈ MÔ TẢ CÚ PHÁP — KHÔNG CHẠY TRÊN HOST SHARED/PROD.
docker run --rm --network host \
  registry.example.test/lab/server@sha256:<DIGEST>
~~~

Container dùng network namespace của host, không còn bridge NAT mapping. Ứng dụng bind `0.0.0.0:8080` có thể nhận request trên host IPv4 interfaces theo firewall/routing; bind `127.0.0.1:8080` là loopback host. Việc thiếu `-p` không chứng minh không phơi lộ; phải đánh giá chính listener.

Host networking còn làm giảm một lớp network isolation, có thể gây port collisions và tăng tác động nếu service bị compromise. Các nền tảng Docker Desktop/rootless có hỗ trợ và semantics riêng theo version; không mặc định giống Linux native.

### 7.2. Docker host gateway không phải host loopback

Từ container bridge, `localhost` không thường trỏ tới host. Một đường như `host.docker.internal` có thể được môi trường hỗ trợ, hoặc host gateway được cấu hình, nhưng **không phải cơ chế bảo mật**; nó tạo đường để container tới host service khi routing/firewall cho phép. Nếu host đang chạy admin API bind trên gateway IP hoặc wildcard, containers có thể tới được.

Không mở admin database/SSH hoặc Docker daemon API trên host gateway chỉ để container gọi thuận tiện; dùng endpoint có authentication, network ACL và quyền tối thiểu.

### 7.3. Kubernetes `hostNetwork` và `hostPort`

Hai cơ chế:

- `hostNetwork: true`: Pod chia sẻ network namespace của node; listener wildcard có thể trở thành node listener, và `localhost` là loopback node.
- `hostPort`: runtime/CNI có thể cung cấp binding/forwarding cho một port của container tới host port, tùy cluster support và scheduling constraints. Nó là một đường phơi lộ khác Service/Ingress và cần review.

Đừng suy rằng một workload có `ClusterIP` thì không mở host port nếu Pod còn bật `hostNetwork` hoặc `hostPort`.

### 7.4. Mẫu cấu hình cần review trước khi phê duyệt

~~~yaml
# ANTI-PATTERN CHO API THƯỜNG — chỉ dùng để nhận diện rủi ro.
apiVersion: v1
kind: Pod
metadata:
  name: debug-api
  namespace: lab
spec:
  hostNetwork: true
  containers:
    - name: api
      image: registry.example.test/lab/api@sha256:<DIGEST>
      ports:
        - containerPort: 8080
          hostPort: 8080
~~~

Không triển khai manifest này trên production. Nếu host networking thực sự cần cho CNI/monitoring/ingress controller, yêu cầu ngoại lệ, node placement, firewall, process privileges, port conflicts và audit tương ứng. Không dùng hostNetwork như cách sửa probe/Service sai địa chỉ bind.

## 8. Kubernetes: containerPort, Pod IP và Pod network namespace

### 8.1. `containerPort` là thông tin khai báo, không tự mở cổng

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: internal-api
  namespace: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: internal-api
  template:
    metadata:
      labels:
        app: internal-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/lab/api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
~~~

`containerPort: 8080` giúp metadata, named ports và một số tools/controller, nhưng nó **không tự khiến app lắng nghe** và **không tự tạo Service/Ingress/hostPort**. Nếu app chỉ listen `127.0.0.1:8080` trong Pod, một Service forwarding tới Pod IP thường không kết nối được. Cần app bind trên Pod IP tương ứng hoặc `0.0.0.0:8080` trong Pod (đồng thời giới hạn ai đến bằng Service + NetworkPolicy + gateway/auth).

### 8.2. Một Pod có một network namespace dùng chung

~~~text
Kubernetes Pod network namespace:
  lo      127.0.0.1
  eth0    10.244.2.7 (ví dụ)

  app container:
    server -> 127.0.0.1:9000  (chỉ trong Pod namespace)
    server -> 0.0.0.0:8080

  sidecar container:
    can call 127.0.0.1:9000
    can call 127.0.0.1:8080
~~~

**Pod-local loopback là vùng chia sẻ giữa các containers của cùng Pod**, không phải private socket của một container riêng. Một sidecar service mesh/proxy/agent có thể dùng localhost để giao tiếp với ứng dụng; đó là design phổ biến, nhưng phải xem sidecar trust, token/mounts và các listeners nội bộ. Nếu một sidecar bị compromise, localhost không cản nó gọi API debug/metrics của app.

### 8.3. Bind vào Pod IP cụ thể có những nhược điểm

Một số ứng dụng cho phép bind vào địa chỉ `10.244.2.7`, nhưng Pod IP có thể đổi khi Pod recreate, có thể là IPv4/IPv6/dual-stack, hoặc app khởi động trước khi config IP được nạp. Với workload nhận connections qua Service, cách phổ biến là bind wildcard **trong Pod** và dùng policy mạng/admission/gateway bên ngoài để hạn chế nguồn. Một runtime server có thể bind cả IPv4 và IPv6 phù hợp nếu Pod dual-stack.

**Không hiểu “bind wildcard trong Pod” là “mở toàn Internet”** khi Pod không có public route; nhưng cũng đừng coi nó tự an toàn khi cluster có NetworkPolicy default allow hoặc NodePort/Ingress khác.

### 8.4. Probes và local listeners

Một probe `httpGet` thường hướng tới Pod IP của container theo kubelet/probe semantics, không mặc định vào loopback bên trong container như một process cùng Pod. Vì vậy app chỉ bind `127.0.0.1` có thể khiến HTTP readiness/liveness probe thất bại, trong khi `exec` probe có thể kiểm localhost trong container nếu chương trình phù hợp.

**Không dùng `host: 127.0.0.1` trong `httpGet` như một cách sửa phổ quát**: host field trong probe thay địa chỉ đích mà kubelet gọi theo môi trường, có thể trỏ tới loopback node thay vì Pod. Cần hiểu chính xác loại probe và routing trên cluster.

### 8.5. Pod IP không nhất thiết reachable từ Internet

Pod IP thường là địa chỉ nội bộ cluster theo CNI, nhưng topology thay đổi với routed networks, public-addressed nodes hoặc host network. Bảo mật nên dựa trên firewall, CNI policies và cluster design được kiểm chứng, không mặc định mọi Pod CIDR “vô hình với Internet” trong mọi mạng.

## 9. Kubernetes Service: ClusterIP, NodePort, LoadBalancer

### 9.1. Service định tuyến đến Pod endpoint

Kubernetes Service là resource cung cấp một endpoint/service discovery abstraction và cơ chế routing tới selected Pods/endpoints (theo controller, kube-proxy/eBPF hoặc implementation khác). Service tạo đường đi **theo cluster networking**, không tự thêm authentication vào app.

Một `ClusterIP` Service mẫu:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: internal-api
  namespace: lab
spec:
  type: ClusterIP
  selector:
    app: internal-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

`targetPort: http` tham chiếu named container port của endpoints (theo trường hợp phù hợp). Service `port: 80` là cổng dịch vụ, `targetPort` chỉ cổng backend trong Pod. **App phải listen đúng cổng/address trong Pod**; khai báo Service không khởi tạo socket.

### 9.2. So sánh các Service types

| Loại | Đường truy cập thường gặp | Đánh giá bảo mật |
| --- | --- | --- |
| **ClusterIP** | Service IP/DNS nội bộ cluster | Không tự là firewall giữa Pods; nhiều workloads nội bộ có thể gọi nếu NetworkPolicy/authorization cho phép |
| **NodePort** | Node IP + nodePort, thường trong port range được cluster cấu hình | Có thể mở đường truy cập từ networks thấy node; kiểm node firewalls, kube-proxy NodePort addresses và CNI |
| **LoadBalancer** | Cloud/on-prem LB cấp địa chỉ/route đến Service | Có thể tạo public LB nếu không đặt scheme/internal annotation/policy phù hợp; tùy provider |
| **ExternalName** | DNS alias (CNAME) tới tên bên ngoài, không proxy TCP mặc định | Không dùng để kết luận có auth/firewall hay traffic được mã hóa |
| **Headless Service** | DNS/endpoint discovery trực tiếp tới Pod IPs | Không tự chặn connection; clients có thể tới Pod nếu routing/policy cho phép |

Kubernetes không tự có “private by default” cho mọi loại Service. `LoadBalancer` với annotation internal có tính **provider-specific**, cần xác minh effective cloud LB scheme/subnets/firewall và reachable paths. `NodePort` có thể bị node firewall chặn từ Internet nhưng vẫn reachable từ networks khác.

### 9.3. NodePort: đường vào thường bị quên

NodePort nằm trong range cấu hình ở API server (range mặc định thường gặp là `30000–32767` nhưng có thể khác). Một Service có thể tiếp nhận traffic tới node IP:nodePort; tùy cấu hình kube-proxy/implementation, giới hạn node addresses và firewall quyết định ingress thực. Nếu đã tạo Ingress/Gateway mà còn vô tình mở NodePort ngoài, client có thể **đi vòng qua WAF/auth** để tới backend.

Kiểm tra:

- Service type và `nodePort`, `externalIPs` nếu có.
- Node interfaces/public/private addresses và routing.
- Cloud SG/NACL/firewall, nodePort address restrictions.
- LB health check paths và `externalTrafficPolicy`/SNAT behavior.
- CNI/NetworkPolicy có enforce đối với traffic đi từ node hoặc qua LB không.

### 9.4. `LoadBalancer` không phải một security category

Cloud controller thường tạo LB và listeners theo Service fields/annotations. Một số provider mặc định Internet-facing, một số yêu cầu cấu hình subnet/scheme hoặc chỉ private. Không viết policy chung kiểu “mọi `type: LoadBalancer` đều public” hoặc “có annotation internal là chắc chắn private”; phải kiểm **LB object thực, IP/subnet, network ACL, DNS, routes và cloud audit**.

Ví dụ mẫu Service chỉ để phân tích rủi ro:

~~~yaml
# CẦN REVIEW CLOUD/NETWORK TRƯỚC KHI ÁP.
apiVersion: v1
kind: Service
metadata:
  name: example-edge
  namespace: lab
spec:
  type: LoadBalancer
  selector:
    app: internal-api
  ports:
    - protocol: TCP
      port: 443
      targetPort: 8080
~~~

Nếu API backend không nói TLS mà Service expose TCP/443, số port 443 **không tự tạo TLS termination**. TLS có thể terminate tại LB/Ingress/proxy nếu cấu hình đúng; phải kiểm lớp thực xử lý handshake và đường backend. Cần authentication ở gateway/app.

### 9.5. `loadBalancerSourceRanges` có giới hạn

Một Service có thể khai `loadBalancerSourceRanges` để yêu cầu giới hạn CIDRs theo cơ chế cloud/provider. Đây là một cơ chế hữu ích khi được implement, nhưng:

- Không phải mọi load balancer hoặc CNI xử lý giống nhau.
- Có thể không áp cho đường NodePort/trực tiếp node IP hoặc một số traffic paths.
- Nếu reverse proxy/NAT thay địa chỉ nguồn, CIDR phải xét địa chỉ thực mà LB thấy.
- Không thay application auth, mTLS hoặc NetworkPolicy.

Hãy xác minh bằng cloud network policy và test từ nguồn nằm trong/ngoài allowlist **được tổ chức kiểm soát**, không chỉ đọc field YAML.

### 9.6. `externalTrafficPolicy` không phải firewall

`externalTrafficPolicy: Local` hoặc `Cluster` ảnh hưởng cách chuyển traffic đến endpoints và khả năng preserve source IP/scheduling, tùy dataplane. Không coi `Local` như một ACL “chỉ cho nội bộ” hoặc biện pháp thay NetworkPolicy. Với `Local`, node không có local endpoints có thể xử lý khác; phải kiểm health checks và availability.

## 10. Ingress, Gateway API và reverse proxy: phơi lộ có chủ đích

### 10.1. Một public edge được quản lý tốt hơn hàng chục cổng riêng lẻ

Mẫu thường dùng:

~~~mermaid
flowchart LR
    PUBLIC["External clients"]
    EDGE["Public LB: only TCP 443"]
    GW["Ingress/Gateway: TLS, auth, rate limits"]
    SVC["Internal ClusterIP service"]
    APP["Backend Pod app"]
    PUBLIC --> EDGE --> GW --> SVC --> APP
~~~

Backend app có thể listen `0.0.0.0:8080` trong Pod để nhận kết nối từ gateway; **không cần NodePort public riêng** cho app. NetworkPolicy và ứng dụng auth giới hạn các actor khác. Mục tiêu là giảm số entry points cần audit, không phải giả định gateway có thể thay mọi security control.

### 10.2. Ingress object là cấu hình mong muốn, không tự triển khai controller

Một Kubernetes `Ingress` resource mô tả routes HTTP(S), nhưng cần Ingress controller triển khai và load balancer/network phù hợp. Một cluster có thể dùng nhiều controllers, ingress classes hoặc Gateway API resources; khi đánh giá exposure phải thấy **controller nào thực thi rule, public address nào và TLS/auth policy nào thực sự có hiệu lực**.

Ví dụ cấu hình đường vào **không đầy đủ**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-edge
  namespace: lab
spec:
  ingressClassName: public-gateway
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: internal-api
                port:
                  number: 80
~~~

Manifest này **không cấu hình TLS** trong `spec.tls` và không chứng minh có authentication/rate limiting; không được xem như mẫu production hoàn chỉnh. Cần policy TLS certificates, HSTS, backend protocol, auth, authorization, trusted forwarded headers, WAF và network restrictions theo implementation. Trong Gateway API, listener/route attachment và allowedRoutes/referenceGrants cũng cần xét đúng versions.

### 10.3. Host header/`X-Forwarded-*` không tạo ranh giới mạng

Proxy có thể gửi `X-Forwarded-For`, `X-Forwarded-Proto`, `Host` và tương tự. Nếu backend tin một header do client có thể tự gửi và không giới hạn **trusted proxy hops**, attacker có thể giả địa chỉ nguồn hoặc scheme để vượt qua logic phân quyền/redirect.

Kiểm:

1. Proxy nào được tin và proxy nào strip/rewrite incoming forwarded headers?
2. Có bảo vệ đường backend khỏi direct access bỏ qua proxy không?
3. API có validate Host/Origin, mTLS/JWT/session và tenant authorization không?
4. Logs có ghi được **client identity và proxy hop chain** đáng tin không?
5. Khi dùng source-IP filtering, IP được lọc là client thực hay IP của LB/proxy?

### 10.4. Chỉ public những endpoints thực sự phải public

Những endpoint thường không nên expose trực tiếp Internet:

- Debuggers, profiling/tracing, admin consoles.
- Database, cache, message broker, search index.
- Internal metrics/health dashboards có thông tin nhạy cảm.
- Docker/CRI API, Kubernetes API proxy, kubelet debug API.
- Feature flag/control plane API hoặc development hot-reload service.

Một endpoint health có thể được LB dùng qua private route, không cần public tới client. Dù `/health` không auth, có thể tiết lộ version/config và trở thành DoS target; cân nhắc dữ liệu trả về và rate limiting.

### 10.5. TLS, mTLS và application authentication

Giới hạn network source không tự bảo vệ nội dung request:

- TLS bảo vệ kết nối theo trust chain/termination chính xác.
- mTLS có thể xác thực cả hai bên cho service-to-service hoặc API nhạy cảm.
- OAuth/OIDC/JWT/session xác thực client theo ứng dụng, cần authorization ở từng action.
- Rate limiting, body size/timeouts và WAF là lớp giảm DoS/exploit exposure.
- RBAC/Kubernetes ServiceAccount là cơ chế khác application identity, không tự sinh auth cho HTTP API.

**Defense-in-depth:** chỉ mở endpoint cần thiết trên edge, hạn chế ai gọi backend ở lớp mạng và vẫn thực hiện authentication/authorization ở L7. Nếu gateway bị bypass, backend không nên mặc định tin tất cả requests.

## 11. Kubernetes NetworkPolicy: default-deny và allow theo nguồn thật

### 11.1. Mặc định không có policy thường nghĩa là traffic được phép

Trong Kubernetes, nếu CNI hỗ trợ NetworkPolicy và không có policy lựa chọn Pod để cô lập một hướng traffic, lưu lượng hướng đó thường không bị NetworkPolicy chặn. `ClusterIP` không tự tạo default-deny. Muốn giới hạn traffic cần:

1. Xác định Pods phải được bảo vệ.
2. Bật chính sách deny-by-default theo ingress/egress có chủ đích.
3. Khai nguồn/đích được phép bằng **label selectors và ports đúng**.
4. Xác minh CNI/dataplane thực sự enforce, bao gồm traffic từ host/LB/mesh.
5. Thử kết nối cho allowed và denied paths bằng actors **được ủy quyền**.

**Quan trọng:** Kubernetes NetworkPolicy thường là **allow-list additive**, không có `deny` priority theo thứ tự như firewall ACL truyền thống. Một NetworkPolicy mới cho phép traffic sẽ cộng quyền với policies khác chọn cùng Pod; policy default-deny không thể “ghi đè” một allow khác. Muốn chắc chắn đường bị chặn, phải rà **toàn bộ policies** trong namespace và dataplane.

### 11.2. Default-deny ingress/egress cho namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Khi được CNI hỗ trợ, policy trên chọn mọi Pod trong namespace `lab` và cô lập cả ingress lẫn egress, trừ lưu lượng được các NetworkPolicies khác cho phép hoặc traffic ngoài phạm vi implementation. **Không apply trực tiếp lên production mà chưa biết dependencies**, vì DNS, calls tới DB, metrics, probes và service mesh có thể bị ảnh hưởng. Trước tiên deploy ở lab, ghi baselines, chọn allow rules cần thiết và có rollback.

### 11.3. Chỉ cho gateway từ namespace có label đúng tới API

Giả sử `edge` namespace do platform gắn nhãn `network-role: gateway`, gateway Pods có label `app: ingress-gateway`; API Pods ở `lab` có `app: internal-api`.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-gateway
  namespace: lab
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: gateway
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Ở **cùng một item** dưới `from`, `namespaceSelector` và `podSelector` được kết hợp theo quan hệ **AND**: chọn Pods có label `app=ingress-gateway` nằm trong namespaces có label `network-role=gateway`. Nếu viết thành **hai items riêng** trong list, chúng có thể được hiểu là **OR**, làm phạm vi rộng hơn đáng kể.

Mẫu trên không tạo HTTP authorization hoặc kiểm path `/admin`, chỉ lọc kết nối ở lớp phù hợp. Để chặn user Internet truy cập backend trực tiếp, còn phải kiểm NodePort/LoadBalancer/hostNetwork và routing; nếu có proxy/mesh làm thay đổi source identity, need evaluate actual packet path.

### 11.4. Ví dụ egress cho DNS và database

~~~yaml
# MẪU: pod labels DNS khác nhau theo cluster/CNI/NodeLocal DNS.
# Dùng selectors thật từ cluster lab và kiểm đường mạng trước áp.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-egress-minimal
  namespace: lab
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
~~~

Giải thích:

- Item DNS chọn Pods gắn nhãn `k8s-app=kube-dns` trong namespace `kube-system` — **chỉ khi** nhãn và dataplane thực sự như giả định. Một số clusters dùng CoreDNS labels khác, NodeLocal DNSCache, IPs của host hoặc external resolvers; policy phải được điều chỉnh.
- Item database chỉ chọn Pods `app=database` **trong cùng namespace `lab`** vì không có `namespaceSelector`.
- Các rules cho phép egress tới IP/ports đích tương ứng, nhưng egress của DNS/SNAT hay Service translation có thể cần xem CNI-specific policy handling.
- Nếu API cần cloud metadata, object storage hoặc external API, phải định nghĩa những connections nào thực sự hợp lệ và rủi ro của chúng; không mở `0.0.0.0/0` cho mọi traffic một cách mặc định.

### 11.5. Trả lời: policy có chặn traffic từ host/node không?

**Không có câu trả lời chung cho mọi CNI và network mode.** Kubernetes NetworkPolicy chuẩn có phạm vi Pod traffic và có những trường hợp node-originated/hostNetwork traffic được xử lý đặc biệt. Với một số dataplanes, traffic từ host tới Pod có thể không bị policy chặn giống traffic từ Pod khác; với các CNI cung cấp host-level policies, có thể cấu hình riêng.

Vì vậy, khi đánh giá endpoint external:

- Kiểm cloud firewall/LB/node firewall **và** NetworkPolicy.
- Kiểm packet source sau NAT/proxy và cách policy áp trước/sau translation.
- Kiểm pods `hostNetwork: true`, hostPort và node-level ingress.
- Không dùng NetworkPolicy như hàng rào duy nhất chống traffic từ node/router/host.
- Kiểm khả năng enforce của plugin, cluster version và các CRDs chuyên biệt (nếu dùng).

### 11.6. Service mesh có làm NetworkPolicy không cần thiết?

Không. Service mesh có thể cung cấp mTLS, L7 policies, identity-based authorization và observability nhưng:

- Một số traffic không đi qua mesh (init containers, hostNetwork, bypass ports, direct Pod paths).
- AuthorizationPolicy thường phụ thuộc mesh implementation và mode.
- Sidecar/ambient dataplanes có khác biệt source identities và traffic flows.
- NetworkPolicy/host firewall vẫn giúp chặn những đường chưa được ứng dụng/mesh quản lý.

Phải kiểm cả **mesh config và network path thực**, đặc biệt với ports excluded khỏi interception.

## 12. Kiểm soát egress và SSRF dù bài tập trung đường vào

### 12.1. Tại sao đường ra liên quan exposure?

Một service không public nhưng đọc dữ liệu từ queue/object storage do bên ngoài kiểm soát có thể nhận input độc hại và gọi URL attacker chỉ định, dẫn đến **server-side request forgery (SSRF)**. Nếu egress không giới hạn, attacker có thể khiến ứng dụng gọi internal admin endpoints, metadata services hoặc dịch vụ khác mà client ngoài không truy cập trực tiếp được.

Vì vậy với một listener bị bảo vệ sau proxy, cần hỏi:

- Ai điều khiển input đi tới app qua HTTP/queue/file?
- App có gọi outbound URLs theo input không?
- Nó truy cập host gateway, metadata IP, Kubernetes API hoặc databases nào?
- Egress NetworkPolicy/cloud firewall có hạn chế đích không?
- URL resolution/redirect/DNS rebinding và proxy env có được kiểm soát không?

**Không coi egress allowlist là biện pháp sửa SSRF hoàn chỉnh**: input validation, URL allowlist, chống redirect bất hợp lệ, auth và least-privilege identity vẫn cần thiết.

### 12.2. Default-deny egress phải có exceptions tối thiểu

Chặn egress mà không tính DNS/certificates/time sync/telemetry/DB có thể gây outage. Các dependencies nên được liệt kê trước khi áp policy:

| Dependency | Kênh | Kiểm chứng |
| --- | --- | --- |
| DNS resolver | UDP/TCP 53 hoặc cơ chế khác | DNS config, resolver IP/Pod identity, NodeLocalDNS nếu dùng |
| Internal database | TCP đến namespace/service/backend | NetworkPolicy selects đúng Pods, DB authentication |
| Cloud/object storage | HTTPS tới endpoint cụ thể | VPC endpoint, FQDN policies nếu CNI hỗ trợ, IAM |
| Metrics/telemetry collector | TCP/UDP theo exporter | Tách collector namespace và auth |
| Identity provider | HTTPS/OIDC và JWKS refresh | TLS, scope và retry logic |
| External partner API | HTTPS theo approved route | Egress proxy, DNS/redirect safety, rate limit |

Không phải mọi NetworkPolicy chuẩn đều làm được **FQDN-based allowlisting**; `ipBlock` dựa vào IP CIDR, vốn có thể thay với cloud services. Nếu cần FQDN policies, dùng capability của CNI/egress proxy đã được duyệt và kiểm chứng semantics.

### 12.3. Metadata and management APIs

Một số môi trường cloud có metadata endpoints và workload identities; một SSRF có thể trở nên nghiêm trọng nếu ứng dụng gọi được endpoint nhạy cảm và credential được cấp quyền rộng. Ngay cả khi app chỉ bind `127.0.0.1`, SSRF xảy ra **từ bên trong process** vẫn có thể gọi network nội bộ/loopback. Cần thiết kế cloud identity least privilege, metadata controls, egress policy và xử lý input, không chỉ đóng cổng inbound.

### 12.4. Egress policy không tạo auth cho inbound

NetworkPolicy cho egress không ngăn Internet gọi published NodePort hay public LB. Ngược lại, default-deny ingress không tự ngăn compromised Pod gửi dữ liệu ra ngoài khi egress còn mở. Phải kiểm **hai hướng** độc lập theo threat model.

## 13. Đường truy cập bypass: port-forward, proxy, tunnels và API server

### 13.1. `kubectl port-forward` mở một listener trên máy chạy lệnh

Ví dụ khi được cấp quyền:

~~~sh
# Local-only port-forward từ chính máy người thực hành.
kubectl -n lab port-forward \
  --address 127.0.0.1 \
  svc/internal-api 18080:80
~~~

`kubectl port-forward` thiết lập đường qua Kubernetes API server/kubelet đến Pod/Service target theo implementation. Nó **khác** với việc tạo Service public, nhưng là đường truy cập được kích hoạt bởi một người có RBAC. Một số network dataplanes/NetworkPolicies có thể không quan sát/chặn port-forward giống traffic bình thường giữa Pods. Cần audit quyền `pods/portforward` và truy cập API server.

`--address 127.0.0.1` giới hạn bind trên máy chạy lệnh; nếu dùng `--address 0.0.0.0`, listener local có thể trở nên reachable từ interfaces khác của laptop/host, tùy firewall. Đó là rủi ro lớn nếu người vận hành port-forward tới database/admin console không có auth.

### 13.2. RBAC cho port-forward là quyền nhạy cảm

Một tài khoản có quyền port-forward tới Pods có thể truy cập network services bên trong Pod dù không có quyền thay Service/Ingress. Không cấp wildcard `pods/portforward` cho mọi developers trong production mà không có business need, audit, MFA/SSO và tách namespace. Tùy lệnh và resource target, RBAC verbs/subresources khác nhau; review effective permissions và kết quả `kubectl auth can-i` trên môi trường được phép.

### 13.3. SSH tunnel, VPN và bastion

Một admin API chỉ bind loopback trên host có thể vẫn được truy cập qua một **SSH local/remote tunnel** do người có quyền mở. Điều này có thể là một phương án truy cập bảo mật hơn việc mở public port nếu tunnel được xác thực, giới hạn nguồn, dùng key management, audit và thời hạn. Tuy nhiên đừng xem loopback là không có người bên ngoài truy cập khi có tunnel/proxy; audit các phương tiện này theo chính sách tổ chức.

### 13.4. Reverse proxies trên cùng host/Pod

App bind `127.0.0.1:9000` và Nginx sidecar/proxy bind `0.0.0.0:443` là mô hình hợp lệ. Nhưng exposure thực nằm ở **proxy**. Nếu proxy forward endpoint `/debug` hoặc route không yêu cầu auth, app loopback không ngăn public client dùng proxy làm cầu nối.

Khi báo cáo exposure, phải liệt kê **public entrypoints và backend targets**. Không chỉ kiểm ứng dụng gốc rồi bỏ qua listeners của gateway, service mesh, monitoring hoặc debug agent.

## 14. Cloud firewall, VPN, NAT và đường đi ở lớp hạ tầng

### 14.1. Security group không thay localhost bind

Trong cloud, network ACL/security group/firewall rules xác định nguồn nào có thể tới instance/LB. Một listener trên host `0.0.0.0:18080` có thể không truy cập được từ Internet vì SG deny, nhưng vẫn reachable từ VPC/peered network/VPN hoặc qua jump host. Nếu SG sau này được mở, exposure lập tức thay đổi.

Muốn admin service chỉ chạy local, **bind loopback trên host** và **giữ SG deny** là hai lớp kiểm soát độc lập. Với production backend, tốt hơn đặt sau private LB/gateway và hạn chế node ingress.

### 14.2. Network source định nghĩa theo actor, không chỉ CIDR

| Actor | Ví dụ đường truy cập | Cần giới hạn |
| --- | --- | --- |
| Internet anonymous | Public IP/LB/Ingress | Chỉ 443 và routes cần public; auth/L7 |
| Employee VPN | Private LB/bastion | Identity MFA, group ACL, time-bound access |
| Cluster gateway Pod | Backend Service/Pod IP | NetworkPolicy selector, mTLS/app auth |
| Compromised namespace khác | Direct Pod IP/ClusterIP | Default-deny NetworkPolicy + egress |
| Node/host admin | Host network, kubelet, port-forward | OS firewall, RBAC, audit, hardening |
| CI runner | Registry/API/integration env | Trusted build identity, private test network, no prod creds |
| Cloud service event | Queue/webhook/object storage | Source identity verification, payload validation, bounded retries |

Địa chỉ IP có thể đổi qua NAT, proxies, mobile networks, mesh và LB. Chỉ dùng source-IP allowlist khi threat model phù hợp và không bỏ qua application identity.

### 14.3. DNS record không tự là đường thông

Một tên miền public trỏ tới IP không có nghĩa một TCP port đã được mở, và ngược lại một public listener có thể reachable qua IP dù không có DNS record. Kiểm **listener + routing + firewall + authorized connectivity**. Khi xóa DNS nhưng để public LB/NodePort tồn tại, attacker vẫn có thể tìm IP bằng các phương pháp khác.

### 14.4. IPv4 NAT không chặn IPv6 mặc định

Host không có public IPv4 trực tiếp vẫn có thể có IPv6 routable; cloud SG thường có rule theo address family. Vì vậy mỗi exposure assessment cần hai cột IPv4/IPv6, trừ khi môi trường thật chỉ hỗ trợ một family và đã xác minh.

### 14.5. Host firewalls và container-managed chains

Docker/CNI có thể thêm rules vào iptables/nftables/eBPF dataplane; có các hook/chain áp cho FORWARD/NAT khác với INPUT. Một policy chỉ block `INPUT` có thể không ngăn container port publishing đi qua DNAT/FORWARD. Tùy Docker backend, `DOCKER-USER` chain có thể là điểm hook quản lý forward filtering trên Linux iptables, nhưng cần hiểu NAT/stateful connection tracking và Docker version trước khi thay.

**Không chỉnh firewall của node production chỉ để thử bài học.** Thực hiện review read-only hoặc nhờ platform team xuất effective policy và thực hiện controlled connectivity tests trên sandbox.

## 15. Quy trình xác minh exposure: từ ý định tới kết nối thực

### 15.1. Đặt câu hỏi có thể kiểm chứng

Thay vì hỏi chung chung “port 8080 có mở không?”, hãy hỏi:

> “Từ client có danh tính **A** tại vị trí mạng **N**, kết nối **TCP/HTTPS** tới endpoint **E** có tới được container/Pod **W** hay không, qua đường **R**, tại thời điểm **T**, và được xác thực/ủy quyền thế nào?”

Một báo cáo tốt tối thiểu phân biệt:

1. **Intended exposure:** kiến trúc mong muốn ai được phép gọi.
2. **Declared exposure:** Docker/Compose/Kubernetes/cloud configs nói gì.
3. **Observed listener:** process thực đang bind địa chỉ/port nào.
4. **Effective routing/ACL:** packets có đường qua host/LB/CNI/firewall không.
5. **Observed reachability:** kiểm thử an toàn từ vantage point hợp lệ.
6. **Application access:** TLS/auth/authorization thực sự enforce.

Nếu chưa có bằng chứng ở một lớp, ghi `UNKNOWN` và chủ sở hữu cần điều tra, không tự gắn `DENY`.

### 15.2. Ma trận vantage points

| Vantage point | Đường mà nó kiểm | Không chứng minh |
| --- | --- | --- |
| **Chính process namespace** | `127.0.0.1` và IPs trong namespace đó | Từ Internet có tới được không |
| **Container khác cùng Docker network** | Peer communication qua container IP/name | Một container ở network khác có bị chặn không |
| **Docker host** | Host `127.0.0.1`, host private IP, published mappings | Remote client qua cloud firewall có reach không |
| **Máy thử nội bộ được phép** | Đường LAN/VPN tới host/private LB | Internet anonymous bị chặn không |
| **Client Internet do tổ chức kiểm soát** | Public DNS/LB/firewall/Ingress path | Pod-to-Pod hoặc node-originated traffic bị chặn không |
| **Pod source được phép** | ClusterIP/Pod IP/NetworkPolicy allow | Source ngoài allowlist có bị deny không |
| **Pod source bị deny được kiểm soát** | NetworkPolicy negative test | Mọi ingress từ host hoặc các protocol khác đều bị deny |
| **Production gateway** | Backend routing, TLS/auth, health | Direct bypass tới NodePort/Pod IP không tồn tại |

Đánh giá cần ít nhất **một positive test** cho đường được phép và **một negative test** cho đường bị cấm khi có môi trường thử được cấp quyền. Không chủ động quét nhiều IP/ports; các tests nên dùng **đích và cổng được biết trước**, với request lành tính.

### 15.3. Bảng inventory cho từng listener

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Asset | Host/Pod/Deployment/container, owner, environment |
| Artifact | Image digest/platform, config revision, deployment timestamp |
| Listener | TCP/UDP, bind IPv4/IPv6 address, port, namespace |
| Publish | Docker host binding hoặc Kubernetes hostPort/Service/Ingress/Gateway |
| Public edge | LB public/private, DNS, IPv4/IPv6, firewall, source CIDRs |
| Internal traffic | Docker networks, Pod selectors, namespaces, CNI NetworkPolicies |
| Auth | TLS/mTLS, OIDC/session, app RBAC, trusted proxies |
| Intended actors | Internet/VPN/cluster/internal/job/admin |
| Effective actors | Ai connect được theo evidence hiện có |
| Monitoring | Access logs, flow records, policy denies, runtime listeners |
| Owner & risk | Change approver, residual exposure, next review trigger |

Các log và dashboard có thể chứa private IPs/internal topology; giữ trong hệ thống có phân quyền, không đăng secrets hoặc tokens.

### 15.4. Đừng chỉ test “TCP connect thành công”

Một SYN/SYN-ACK hoặc HTTP 401 có thể cho thấy network path tới listener; điều đó **không có nghĩa authentication bị bypass**. Một HTTP 200 trên `/health` cũng không khẳng định `/admin` có bị auth chặn hay không. Kết quả phải ghi tách:

~~~text
Network: TCP connect succeeded
TLS: handshake verified with expected certificate/SNI
Auth: anonymous GET /admin returned 401 (expected)
Authorization: low-privilege user denied sensitive action (expected)
Origin: request reached via approved gateway, no direct bypass observed
Scope: this vantage point, endpoint, time and protocol only
~~~

Không dùng mã khai thác, brute-force credentials hay payload phá ứng dụng trong lab exposure.

## 16. Kiểm chứng an toàn trong Docker

### 16.1. Đọc host-published bindings trước

Nếu có quyền Docker read và container thuộc lab:

~~~sh
# Chỉ xem container lab được chọn.
docker ps --filter name=api-local-lab
docker port api-local-lab

# Đọc port mappings, không dump toàn bộ Config.Env.
docker inspect --format '{{json .NetworkSettings.Ports}}' \
  api-local-lab

# Đọc network mode và các networks đã attach.
docker inspect --format \
  'NetworkMode={{.HostConfig.NetworkMode}} Networks={{json .NetworkSettings.Networks}}' \
  api-local-lab
~~~

`docker port` liệt kê mappings Docker biết; nó không chứng minh app đã listen, firewall đã chặn remote traffic hoặc không có proxy khác. `docker inspect` có thể cho metadata nội bộ về container IP/network; không chia sẻ công khai nếu tổ chức cấm.

### 16.2. Xem host listeners theo namespace

~~~sh
# Trên máy Linux lab mà người học có quyền quản trị.
ss -lnt
ss -lnu
~~~

Thêm `-p` để xem process ownership có thể cần quyền và cung cấp thông tin nhạy cảm, nên chỉ dùng theo phạm vi lab. Với Docker NAT forwarding, có môi trường không hiện published port như một process listener trong `ss` vì kernel rules thực hiện NAT; không kết luận “Docker không publish” chỉ từ việc thiếu một dòng trong `ss`.

### 16.3. Xem container listener mà không nới đặc quyền

Nếu image đã có `ss`/`cat` và chính sách cho phép exec:

~~~sh
# Chỉ container lab do bạn quản lý; không tự thêm --privileged.
docker exec api-local-lab ss -lnt
~~~

Nếu image distroless không có `ss` hay shell, ưu tiên telemetry/application logs, runtime inspection hoặc một debug workflow có kiểm soát do platform cung cấp. **Không thay image production hoặc mount host Docker socket** chỉ để chạy `ss`.

### 16.4. Test từ chính host

~~~sh
# Chỉ kết nối tới lab endpoint localhost, không quét máy người khác.
curl --noproxy '*' --max-time 3 -I \
  http://127.0.0.1:18080/
~~~

Kết quả có thể:

- HTTP 200/204: service trả lời HEAD (nếu route hỗ trợ).
- HTTP 401/403: port reachable nhưng auth/authorization ngăn truy cập.
- HTTP 404/405: service hoặc proxy có nhận request nhưng path/method không phù hợp.
- Connection refused: không có listener tại đích/hop đó hoặc có thành phần chủ động từ chối.
- Timeout: có thể do firewall, routing, service treo hoặc lỗi mạng khác.
- TLS error: protocol/certificate/SNI có thể không khớp, không phải bằng chứng port đóng.

**Không suy ra Internet exposure từ một test trên host**. Kiểm từ một client có quyền ở ngoài cùng segment/cloud boundary nếu nhiệm vụ yêu cầu và được tổ chức cho phép.

### 16.5. Kiểm environment proxy

`curl` có thể sử dụng `HTTP_PROXY`/`HTTPS_PROXY` và `NO_PROXY` theo cấu hình. Một request tưởng gửi trực tiếp có thể đi qua proxy. `--noproxy '*'` giúp yêu cầu bỏ proxy cho lệnh test trực tiếp (tùy syntax/shell); nếu công ty bắt buộc dùng proxy cho môi trường đó thì đừng tự bypass chính sách. Ghi rõ đường đi thực trong evidence.

### 16.6. Không dùng `docker inspect` để kết luận host firewall an toàn

Một inspect chỉ cho biết mapping cấu hình. Để khẳng định “remote không truy cập được”, cần so sánh với firewall/NAT, địa chỉ host, daemon versions, IPv6 bindings và **negative test** từ vị trí được quản lý. Nếu Docker dùng direct routing/overlay, traffic có thể có đường khác không qua host published port.

## 17. Kiểm chứng read-only trong Kubernetes

### 17.1. Kiểm Service/Ingress/Gateway inventory trong namespace được cấp

~~~sh
# Chỉ trong namespace có quyền đọc; không thay objects.
kubectl -n lab get deployments
kubectl -n lab get pods -o wide
kubectl -n lab get services -o wide
kubectl -n lab get ingress
kubectl -n lab get networkpolicy
~~~

Nếu cluster cài Gateway API và người học có quyền, có thể kiểm riêng:

~~~sh
# Lệnh này chỉ áp dụng khi CRDs tồn tại và tài khoản được phép đọc.
kubectl -n lab get gateways.gateway.networking.k8s.io
kubectl -n lab get httproutes.gateway.networking.k8s.io
~~~

Một response `NotFound`/`the server doesn't have a resource type` không có nghĩa môi trường không có public access: cluster có thể dùng Ingress controller, cloud LoadBalancer, NodePort, service mesh hoặc cách cấu hình khác.

### 17.2. Kiểm selector và endpoints

~~~sh
kubectl -n lab get service internal-api -o yaml
kubectl -n lab get endpointslices \
  -l kubernetes.io/service-name=internal-api

# Chỉ đọc Pod spec, không lấy Secret values.
kubectl -n lab get pods -l app=internal-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.podIP}{"\t"}{.spec.hostNetwork}{"\t"}{range .spec.containers[*]}{.name}:{.ports}{" "}{end}{"\n"}{end}'
~~~

Service selector có thể không khớp Pod labels, Pods không Ready khiến endpoints bị loại, named targetPort sai hoặc app bind loopback khiến TCP forward fail. `EndpointSlice` cho thấy target addresses/ports được control plane công bố nhưng **không tự chứng minh app đang accept connection**.

### 17.3. Kiểm NetworkPolicies như một **tập hợp**

~~~sh
kubectl -n lab get networkpolicies -o yaml
kubectl -n lab describe networkpolicy default-deny
kubectl -n lab describe networkpolicy api-ingress-from-gateway
~~~

Để kết luận ingress allowed, phải xem tất cả NetworkPolicies chọn target Pod; **allow rules cộng dồn**, selectors có đúng labels không, ports/protocols, CNI enforcement, routes từ host/LB và network mode. Một object `default-deny` có mặt không đủ để kết luận mọi đường bị chặn.

### 17.4. Kiểm labels namespaces và quyền relabel

~~~sh
# Chỉ đọc metadata namespace theo quyền cấp.
kubectl get namespace --show-labels
kubectl -n lab get pods --show-labels
~~~

Trong `namespaceSelector`, label là một phần của trust boundary. Nếu tenant không tin cậy có quyền đổi label namespace thành `network-role=gateway`, policy cấp quyền dựa trên nhãn có thể bị lạm dụng. Vì vậy cần **RBAC/admission kiểm ai được gắn/sửa protected labels**, không chỉ kiểm YAML NetworkPolicy.

### 17.5. Kiểm quyền port-forward

~~~sh
# Chỉ truy vấn RBAC của tài khoản hiện tại, không mở tunnel.
kubectl auth can-i create pods/portforward -n lab
~~~

Đây là một phép kiểm RBAC theo verb/subresource; nó không tự mở cổng. Có thể cần xét `pods/exec`, `pods/proxy`, `services/proxy` và API access permissions khác tùy workflow; tránh cấp broad powers cho người chỉ cần xem logs.

### 17.6. Runtime listener không xuất hiện trực tiếp từ `containerPort`

Kubernetes API object không chứa bản danh sách sockets mà process thực đã mở. Muốn kiểm listener có thể dùng approved runtime telemetry hoặc debug workflow; nếu có shell/tool trong Pod lab và RBAC được cấp, chạy read-only `ss -lnt`. **Đừng dùng `kubectl exec` ở production chỉ vì một tutorial yêu cầu**: một số tổ chức tắt chức năng này, và việc mở shell có thể vi phạm policy. Có thể sử dụng application metrics/startup logs/netflow đã được phê duyệt.

### 17.7. Định nghĩa kết quả kiểm theo chính sách

Ví dụ giả định:

~~~text
Target: lab/internal-api, Pod IP 10.244.2.7:8080
Desired actor:
  edge namespace Pod app=ingress-gateway -> allow
  unrelated namespace Pod -> deny
Evidence:
  NetworkPolicy CNI-supported/enforced; selectors resolved
  positive request from approved gateway returned expected HTTP status
  negative request from controlled unrelated Pod timed out/denied as expected
  TLS/auth tested at public gateway
Scope:
  IPv4/TCP/8080; this cluster and config revision
Not covered:
  direct hostNetwork/NodePort/IPv6 routes until verified
~~~

Ghi rõ những đường **chưa kiểm**, tránh nói “không có cách nào từ Internet đến API” chỉ vì một negative test nội bộ.

## 18. Đưa giới hạn listener và exposure vào CI/CD, admission và audit

### 18.1. Một policy tốt kiểm cả artifact lẫn deployment

Dockerfile `EXPOSE` không đủ làm source of truth cho network exposure vì người deploy có thể publish port khác. Cần hai loại kiểm soát:

- **Build-time checks:** image không chứa debug servers bất ngờ, không bake secrets vào ENV, ứng dụng có cấu hình listener rõ ràng và mặc định an toàn cho mục tiêu.
- **Deploy-time checks:** Docker Compose rendered config, Kubernetes Services/Ingress/Gateway, hostNetwork/hostPort, cloud LB, NetworkPolicy và TLS/auth policies đúng đối tượng; image digest và runtime config được kiểm chứng.

Một release signed/provenance PASS vẫn có thể triển khai sai nếu `type: LoadBalancer` tạo public LB cho admin API. Và một Deployment được NetworkPolicy bảo vệ vẫn có thể chạy vulnerable code cần vá.

### 18.2. Mẫu quy tắc bảo mật theo môi trường

| Môi trường | Đường vào dự kiến | Policy đề xuất |
| --- | --- | --- |
| Developer laptop | Local browser tới tool dev | Docker publish `127.0.0.1`; không public wildcard, kiểm IPv6 |
| PR CI test | Runner/test clients được cấp | Ephemeral network; không publish public ports; TTL ngắn |
| Integration/staging | QA/VPN/gateway có auth | Private ingress/LB, allowlist và logging |
| Production API public | Internet chỉ qua gateway chính | TLS/identity/L7 controls tại edge; backend ClusterIP + NetworkPolicy |
| Production admin UI | Staff VPN/bastion/identity proxy | Không có public Service/NodePort; MFA/audit và time-bound access |
| Production DB/cache | Chỉ ứng dụng được cấp quyền | Không publish host/public LB; pod/network segmentation và DB auth |
| Metrics/debug endpoints | Monitoring/ops actors cụ thể | Private network/localhost trong phạm vi đúng, auth hoặc approved port-forward |
| Kubernetes control plane | Platform admins/cluster components | Provider/network ACL, RBAC, TLS/audit; không expose debug APIs |

Không ép mọi service production dùng cùng mẫu public gateway; một service gRPC internal hay worker queue có attack surface khác. Policy phải căn cứ **actors và ứng dụng thật**.

### 18.3. Policy-as-code: những điều máy kiểm được

CI/admission có thể đánh dấu hoặc chặn khi:

1. Compose `ports` thiếu `host_ip` ở profile local-only hoặc dùng wildcard cho DB/admin.
2. Kubernetes Pod bật `hostNetwork`/`hostPort` mà không có ngoại lệ.
3. Service không được phê duyệt có `type: NodePort`/`LoadBalancer` hoặc `externalIPs`.
4. Ingress/Gateway public thiếu policy TLS/auth/rate limit theo chuẩn tổ chức.
5. Namespace production không có baseline NetworkPolicies phù hợp, hoặc gateway selectors dùng labels không được bảo vệ.
6. Pod app/sidecar mở debug/metrics listeners trên wildcard không qua network protection.
7. Public endpoint không có owner/asset inventory/exception expiry.
8. Image/manifest đưa secrets vào exposed admin service hoặc cloud metadata access quá rộng.

Một số rules không thể kiểm chính xác chỉ bằng YAML (CNI enforcement, cloud LB public/private scheme, runtime listener, IPv6 routes). Vì vậy cần **runtime audit + cloud policy validation + controlled connectivity tests** chứ không chỉ linter.

### 18.4. Pseudocode kiểm tra exposure

~~~text
INPUT:
  asset_id, environment, owner
  Docker/Compose/Kubernetes desired manifests
  runtime listener inventory
  host/node/cloud firewall and LB configuration
  network policy and gateway policy
  allowed actor/source matrix

require asset has owner and approved exposure purpose
enumerate all protocol families: IPv4, IPv6; TCP, UDP if relevant
enumerate all app/sidecar/mesh/hostNetwork listeners

for each listener:
  resolve effective network namespace and bind address/port
  discover Docker host publishing OR Kubernetes Service/hostPort paths
  resolve external DNS/LB/Ingress/Gateway/NodePort/direct routing
  identify actual source identities after NAT/proxy
  verify authentication, TLS and app authorization requirements
  compare each reachable actor with approved actor matrix

  if unapproved public/debug/admin path:
      fail deployment or require time-limited approved exception
  if path evidence incomplete:
      mark UNKNOWN with owner and review deadline

record exact image digest, config revisions and test vantage points
re-evaluate when listener, Service, Ingress, firewall or CNI changes
~~~

Không dùng `UNKNOWN` như `PASS`. Tuy nhiên một fail-closed policy cần kế hoạch thay đổi/rollback để không làm outage do missing telemetry hoặc một CNI feature không hỗ trợ. Policy adoption có thể theo phases: audit → warn → enforce cho các lớp chắc chắn đo được.

### 18.5. Admission rules và ngoại lệ

Các controllers như Pod Security Admission, Kyverno, Gatekeeper hoặc admission webhooks khác có thể hạn chế hostNetwork/hostPort, unsafe capabilities, registry source và networking resource patterns tùy capabilities. Nhưng:

- `audit`/`warn` không bằng `enforce`.
- Admission cho resource tạo mới không tự thay các objects cũ.
- Resource-specific policy cần xét quyền bypass của cluster admins và các webhook khác.
- Policy chỉ chọn namespace theo label cần kiểm quyền người dùng sửa label.
- Ingress auth/TLS annotations và Gateway policies là implementation-specific.

Khi cần exception cho ingress controller hoặc monitoring daemon, scope nó **theo principal/namespace/resource/port/digest và expiry**, không bật wildcard exception cho mọi workloads.

### 18.6. Theo dõi drift sau release

Một exposure được duyệt có thể mất hiệu lực khi:

- App thay bind từ `127.0.0.1` sang `0.0.0.0` hoặc `::`.
- Compose override thêm `ports`/`-P`.
- Service đổi từ ClusterIP sang NodePort/LoadBalancer.
- Cloud LB scheme, security group hoặc DNS record đổi.
- Ingress/Gateway route mới forward tới debug/admin endpoint.
- NetworkPolicy bị xóa, chọn sai Pod labels hoặc CNI không enforce.
- Namespace labels/roles thay làm allow source rộng hơn.
- Mesh/sidecar thay intercept/exclude ports hoặc app thêm gRPC port mới.
- Operator mở `kubectl port-forward --address 0.0.0.0` trong thời gian debug.

Giám sát nên so sánh **desired vs actual** và đặt alert theo actor/port được phép. Không đồng nhất “không có thay đổi Git” với “không có thay đổi effective exposure”: cloud console, runtime commands và platform controllers cũng có thể thay hạ tầng.

## 19. Chín kịch bản sai cấu hình: cùng port, rủi ro khác nhau

Các ví dụ đều giả định và chỉ nhằm đánh giá phòng thủ; không có yêu cầu exploit hoặc dò cổng hệ thống không được phép.

### 19.1. Kịch bản A — Developer web server vô tình public từ host

**Bối cảnh:** dev chạy `docker run -p 3000:3000` trên VM có public IP; app bind `0.0.0.0:3000` và framework chạy debug mode.

**Nguy cơ:** Docker có thể publish tới tất cả host interfaces; nếu cloud firewall cho phép, external clients có thể gọi debug server có nhiều tính năng không được harden cho public use.

**Xử lý:** đổi thành `-p 127.0.0.1:3000:3000` cho lab local hoặc không publish; tắt debug, dùng gateway có auth nếu thực sự cần remote. Kiểm IPv6, daemon version và host firewall; không tuyên bố chắc chắn an toàn chỉ vì host loopback text.

### 19.2. Kịch bản B — Container app bind loopback, Kubernetes Service liên tục timeout

**Bối cảnh:** Pod IP `10.244.2.7`, app chỉ bind `127.0.0.1:8080`, Service `targetPort: 8080`. Curl từ trong app container tới localhost thành công nhưng từ Service tới Pod timeout/refused.

**Nguyên nhân:** Service thường forward tới Pod IP, không tới loopback của Pod. Listener không accept địa chỉ đó.

**Xử lý:** bind app `0.0.0.0:8080` hoặc IP phù hợp trong Pod; đồng thời tạo NetworkPolicy chỉ cho gateway/required peers, giữ Service ClusterIP và auth. Không sửa bằng `hostNetwork: true` hoặc public NodePort nếu không có nhu cầu.

### 19.3. Kịch bản C — Admin API chỉ có ClusterIP nhưng bị Pod khác gọi

**Bối cảnh:** Service `admin-api` có type ClusterIP, không public Ingress. NetworkPolicy namespace vẫn default allow; một workload khác trong cluster bị compromise và có route tới admin-api.

**Nguy cơ:** Internal lateral movement đến endpoint; nếu API thiếu auth vì “tin cluster”, có thể lộ dữ liệu.

**Xử lý:** default-deny ingress, allow đúng source namespaces/Pods, mTLS và app authorization, scope ServiceAccount. Không coi ClusterIP là boundary xác thực.

### 19.4. Kịch bản D — Public Ingress đã có WAF nhưng NodePort bypass

**Bối cảnh:** Ingress public dùng gateway auth/rate limiting; backend Service vẫn có NodePort mở tới node private/public interfaces mà một VPC/VPN actor truy cập trực tiếp.

**Nguy cơ:** Bypass gateway controls bằng kết nối tới nodePort, tùy routing/firewall/backend app.

**Xử lý:** chuyển backend Service thành ClusterIP nếu không cần NodePort, chặn node ingress không phù hợp, ràng buộc NetworkPolicy và backend auth. Kiểm NodePort reachability từ authorized client, không chỉ quét URL Ingress.

### 19.5. Kịch bản E — IPv4 loopback được kiểm, IPv6 wildcard còn mở

**Bối cảnh:** host monitoring cho thấy port IPv4 `127.0.0.1:9100`, nhưng một process khác hoặc cùng app cũng bind `[::]:9100`. Cloud có IPv6 route/firewall mở.

**Nguy cơ:** Remote IPv6 client có thể connect dù IPv4 remote bị deny.

**Xử lý:** inventory cả IPv4/IPv6 listeners, `IPV6_V6ONLY`/app bind configs, host/cloud firewalls, AAAA records, positive/negative tests ở IPv6 từ authorized source. Không dùng `curl -4` làm kiểm chứng cho cả hai families.

### 19.6. Kịch bản F — `kubectl port-forward` mở admin UI trên máy làm việc

**Bối cảnh:** kỹ sư chạy `kubectl port-forward --address 0.0.0.0 svc/admin-api 18080:80` trên laptop kết nối nhiều mạng để debug; service không có auth vì vốn chỉ phục vụ internal tooling.

**Nguy cơ:** host listener có thể reachable bởi những máy ở LAN/VPN segment khác; network policy ở cluster có thể không áp như Pod-to-Pod traffic.

**Xử lý:** dừng port-forward không cần, bind `127.0.0.1`, dùng admin auth/VPN/bastion được duyệt, bảo vệ `pods/portforward` RBAC và audit. Không coi port-forward là đường truy cập vô hại.

### 19.7. Kịch bản G — Selector NetworkPolicy sai làm mở quyền cho cả namespace

**Bối cảnh:** policy muốn cho Pods gateway được gắn label `app=ingress-gateway` trong namespace `edge`, nhưng viết hai phần tử `from` riêng: một `namespaceSelector` cho `edge`, một `podSelector` cho `app=ingress-gateway`.

**Nguy cơ:** Vì các entries là OR, policy có thể cho **mọi Pods trong edge namespace** hoặc **Pod match label trong namespace hiện tại**, thay vì yêu cầu đồng thời namespace và Pod. Nếu attacker có quyền sửa labels, rủi ro còn tăng.

**Xử lý:** đặt hai selectors trong **cùng một `from` item**, bảo vệ namespace labels qua RBAC/admission, test allowed/denied sources và rà mọi policies cộng dồn.

### 19.8. Kịch bản H — Production service dùng hostNetwork không có kiểm soát host firewall

**Bối cảnh:** một đội chuyển Pod qua `hostNetwork: true` để “chữa lỗi latency”, trong khi application bind `0.0.0.0:7070` và node có public/private interfaces.

**Nguy cơ:** Port có thể xuất hiện trực tiếp trên node; Service/NetworkPolicy assumptions trước đây không còn đúng. Cần xét port collisions, access tới host services và node-level firewall.

**Xử lý:** rollback về Pod networking nếu không có yêu cầu chính đáng, hoặc xây exception có node pool, host firewall, runtime policy, labels/taints và audit. Không hạ risk chỉ vì Service vẫn là ClusterIP.

### 19.9. Kịch bản I — Reverse proxy tin `X-Forwarded-For` từ bất kỳ client

**Bối cảnh:** API dựa vào `X-Forwarded-For` để kiểm cho phép dải IP quản trị. Gateway không strip incoming header trước khi forward, backend còn có một direct path bypass gateway.

**Nguy cơ:** Client có thể cung cấp header giả (và direct route bỏ qua proxy) để khiến application logic dựa trên IP sai; auth bypass có thể xảy ra nếu application trust cấu hình không đúng.

**Xử lý:** cấu hình trusted proxies và header rewrite, chặn direct backend ingress, dùng application identity/authorization cho admin APIs và audit đường đi. Không dùng header không tin cậy làm chứng cứ vị trí client.

### 19.10. Bài học từ các kịch bản

| Kịch bản | Lớp bị nhầm | Cần kiểm chứng |
| --- | --- | --- |
| A | Docker publish vs host firewall | Host bindings, IPv4/IPv6, firewall |
| B | Pod loopback vs Pod IP | App listen address và Service target |
| C | ClusterIP vs Pod-to-Pod isolation | CNI NetworkPolicy + app auth |
| D | Gateway WAF vs NodePort direct path | All NodePort/LB/node routes |
| E | IPv4 vs IPv6 exposure | Dual-stack listeners + firewalls |
| F | Operator laptop port-forward vs cluster exposure | Local bind, host security, RBAC |
| G | Selector semantics vs intended identity | AND/OR, label integrity, allowed/denied tests |
| H | Host network vs Pod network | Host listeners/ACL and namespace |
| I | Proxy headers vs trusted identity | Header normalization and direct-path protection |

Một “policy tốt” cần đúng **đường đi thực**. Trên sơ đồ, hai hệ thống đều có port 8080; nhưng app bind, host publishing, CNI, LB, IPv6, identity và namespace có thể tạo rủi ro hoàn toàn khác.

## 20. Bài lab A — Docker: bind container loopback khác host loopback

### 20.1. Mục tiêu và điều kiện an toàn

Bạn sẽ chứng minh hai điều **trong một Docker lab riêng**:

1. Ứng dụng bind `127.0.0.1` **trong container** thường không nhận kết nối host được forward tới container IP.
2. Ứng dụng bind `0.0.0.0` trong container có thể phục vụ qua Docker port mapping, trong khi host-published address `127.0.0.1` giới hạn kênh local trên Docker host theo semantics runtime.

Yêu cầu: Docker Linux lab hoặc Docker Desktop dev machine được phép, không dùng host production, không attach vào network của tổ chức. Có một image Python đã được tổ chức kiểm duyệt/pin digest; ví dụ biến `LAB_IMAGE` được cấp sẵn bởi giảng viên:

~~~sh
# Bước chuẩn bị của lab; không chạy với giá trị placeholder.
LAB_IMAGE="registry.example.test/lab/python@sha256:<APPROVED_DIGEST>"
~~~

Nếu không có lab Docker được cấp quyền, dùng bảng dự đoán ở phần 20.5 và mô tả cách kiểm chứng, **không thử nghiệm trên hạ tầng thật**.

### 20.2. Tạo network lab riêng

~~~sh
# Chỉ tạo network trong Docker lab của chính bạn.
docker network create training-bind-net
~~~

Network này tách tên để tránh nhầm container khác, nhưng **không phải một sandbox chống mọi loại tấn công**: Docker daemon vẫn có quyền trên host, vì vậy chỉ dùng image và code lab đã được duyệt.

### 20.3. Trường hợp 1: ứng dụng chỉ bind container loopback

~~~sh
# Server vô hại chỉ phục vụ file index/test trong image lab.
docker run -d --rm \
  --name training-loopback \
  --network training-bind-net \
  -p 127.0.0.1:18081:8080/tcp \
  "$LAB_IMAGE" \
  python3 -m http.server 8080 --bind 127.0.0.1

# Chỉ thử kết nối từ chính Docker host lab.
curl --noproxy '*' --max-time 3 -I \
  http://127.0.0.1:18081/
~~~

**Dự đoán thông thường trên Docker bridge:** Docker forward tới container network IP, nhưng app chỉ listen container loopback; yêu cầu từ host-published port có thể thất bại. Điều này không chứng minh host firewall sai. Kiểm `docker logs training-loopback` và listener trong container để xác nhận server đã khởi động.

Nếu môi trường có userland proxy/desktop networking khác, hãy **ghi kết quả và runtime version**, không buộc kết quả giống dự đoán. Không thay `-p` thành `0.0.0.0` để “thử Internet”; giữ lab loopback-only.

### 20.4. Trường hợp 2: app bind wildcard trong container, host vẫn loopback-only

~~~sh
docker run -d --rm \
  --name training-wildcard \
  --network training-bind-net \
  -p 127.0.0.1:18082:8080/tcp \
  "$LAB_IMAGE" \
  python3 -m http.server 8080 --bind 0.0.0.0

# Từ chính Docker host lab.
curl --noproxy '*' --max-time 3 -I \
  http://127.0.0.1:18082/

# Xác minh Docker mô tả host binding nào.
docker port training-wildcard
docker inspect --format '{{json .NetworkSettings.Ports}}' \
  training-wildcard
~~~

**Dự đoán:** host localhost nhận được response (nếu server start thành công và port không bị chiếm). Container vẫn listen wildcard **trong namespace của nó**, không có nghĩa public Internet tự reach. Để đánh giá remote reachability, cần review host IPv4/IPv6, firewall và test có thẩm quyền từ một client thuộc lab; không quét địa chỉ không được phép.

### 20.5. Bảng ghi kết quả

| Kiểm tra | `training-loopback` | `training-wildcard` |
| --- | --- | --- |
| App bind trong container | `127.0.0.1:8080` | `0.0.0.0:8080` |
| Host publish | `127.0.0.1:18081 → 8080` | `127.0.0.1:18082 → 8080` |
| Host localhost curl | Thường thất bại với bridge forwarding | Thường thành công |
| Docker `port` | Có mapping | Có mapping |
| Đã chứng minh remote Internet bị chặn? | **Chưa** | **Chưa** |
| Cần dữ liệu gì thêm? | Daemon/network mode, actual listener, IPv6 | Firewall, daemon, remote lab test |

Giải thích: từ `docker port` không thể biết app thực lắng nghe; từ `curl localhost` không thể kết luận Internet exposure. **Một kiểm chứng cần nhiều lớp.**

### 20.6. Dọn lab

~~~sh
# Chỉ dọn đúng hai containers và network do bạn vừa tạo.
docker rm -f training-loopback training-wildcard
docker network rm training-bind-net
~~~

**Cảnh báo:** `docker rm -f` dừng container và có thể mất log/trạng thái. Chỉ dùng trên training containers của mình, sau khi đã ghi bằng chứng. Nếu lab network còn containers của người khác, không xóa; yêu cầu owner dọn theo quy trình.

### 20.7. Câu hỏi suy luận

1. Vì sao app bind container loopback mà `-p` vẫn xuất hiện trong Docker inspect?
2. Vì sao cách sửa đúng là thay app listener hoặc đường proxy, **không nhất thiết đổi host publish**?
3. Khi host mở thêm IPv6 listener, bạn phải kiểm gì ngoài `curl -4`?
4. Nếu server dùng `--network host`, ý nghĩa `127.0.0.1` thay đổi thế nào?
5. Nếu container khác attach cùng bridge network, nó có thể gọi `training-wildcard:8080` dù không biết host mapping không?
6. Vì sao một response HTTP 401 chứng minh port reachable nhưng không chứng minh auth bypass?

## 21. Bài lab B — Compose: chỉ publish gateway, không publish backend/DB

### 21.1. Mục tiêu

Thiết kế stack mô phỏng có:

- Gateway là **đầu vào duy nhất** từ Docker host, bind `127.0.0.1:18080`.
- API ở `frontend` và `data` networks, lắng nghe `0.0.0.0:8080` **trong container**.
- Database chỉ ở `data` network, **không có `ports` mapping ra host**.
- Không dùng privileged containers, không đưa database credentials thật trong Compose file.

### 21.2. Mẫu Compose đã có `ports` và `expose`

Sử dụng mẫu `gateway`/`api`/`database` ở phần 4.2, thay image digests bằng image lab và cấu hình gateway/API thật. Khi dựng lab, bổ sung readiness, data volume và credentials **giả** phù hợp (không commit secret vào repo).

Đọc và kiểm cấu hình:

~~~sh
# Trong thư mục Compose lab được cấp, không phải production.
docker compose -f compose.yaml config

# Chỉ khi có quyền tạo Docker resources và image đã kiểm.
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
~~~

`docker compose config` có thể hiển thị interpolated variables, kể cả dữ liệu nhạy cảm; không copy raw output lên ticket công khai. `docker compose up` tạo resources và có thể pull images, chỉ chạy khi được phép.

### 21.3. Kiểm tra intended vs actual

| Actor/đường đi | Dự kiến | Bằng chứng |
| --- | --- | --- |
| Docker host → `127.0.0.1:18080` | Allowed tới gateway | `docker compose ps`, host curl |
| Docker host → `127.0.0.1:5432` | Không có published DB mapping | `docker port`, inspect và listener check |
| Gateway → API nội bộ | Allowed trên frontend | Proxy config, service DNS và lab request |
| API → Database | Allowed trên data | App connectivity với credentials test |
| Gateway → Database | Không có shared network trực tiếp | Compose effective networks, routing verification |
| Unknown container trên default bridge → DB | Không được tự quyền attach/connect | Network attachments, Docker access controls |
| Internet → gateway/DB | Không phải mục tiêu của lab | Host/cloud firewall và authorized external vantage test nếu cần |

**Quan trọng:** không có `ports` cho DB **không chứng minh** host không có đường vào container IP trong mọi chế độ routing; đây là một phần giảm exposure, kết hợp network isolation và host policy.

### 21.4. Ba lỗi cần phát hiện khi review YAML

1. `ports: ["5432:5432"]` bất ngờ xuất hiện trong DB service: công khai host mapping theo default binding.
2. `network_mode: host` được thêm cho API: phá assumptions của bridge isolation/port mapping.
3. Compose override cho production thêm `ports` vào API nhưng không ai kiểm rendered config.

Với mỗi lỗi, ghi actor mới có thể truy cập, tác động, policy prevent và cách xác minh bằng readback/CI.

### 21.5. Cleanup và điều kiện PASS

~~~sh
# Chỉ trong thư mục lab; không dùng --volumes/-v nếu chưa phê duyệt xóa data.
docker compose -f compose.yaml down
~~~

PASS khi có bằng chứng gateway được publish đúng host loopback, backend/DB không publish, networks đúng thiết kế và test kết nối hợp lệ thành công, trong khi các đường không được phép đã được kiểm theo phạm vi lab. Không PASS chỉ vì file YAML có `expose`.

## 22. Bài lab C — Kubernetes: default-deny và nguồn ingress được phép

### 22.1. Bối cảnh

Trong cluster sandbox được cấp, có:

- Namespace `lab` chứa Pod app `internal-api` với listener `0.0.0.0:8080`.
- Namespace `edge-lab` chứa gateway Pod gắn `app=ingress-gateway`.
- Một namespace `outsider-lab` chứa client thử **do tổ chức quản lý**.
- CNI hỗ trợ và thực sự enforce Kubernetes NetworkPolicy.
- Không có hostNetwork/hostPort, NodePort public hoặc LB public trong sandbox cho API này.

Tất cả names/images/labels trong bài là mô tả thiết kế. Không tạo namespaces hoặc thay policies nếu thiếu RBAC/phê duyệt.

### 22.2. Nhiệm vụ chính

1. Thiết kế `default-deny` cho namespace `lab`.
2. Dùng một NetworkPolicy cho phép ingress TCP/8080 từ **chỉ gateway Pod** trong namespace `edge-lab` có trusted namespace label.
3. Xác định policy egress cần cho DNS và database nếu API sử dụng.
4. Kiểm Service `type: ClusterIP` và `targetPort` khớp app port.
5. Thiết kế positive test từ gateway và negative test từ outsider client.
6. Kiểm vì sao nếu app chỉ bind `127.0.0.1` thì test từ gateway có thể thất bại dù NetworkPolicy cho phép.
7. Kiểm quyền sửa namespace labels và NetworkPolicy để tránh privilege escalation.

### 22.3. NetworkPolicy minh họa cho lab

Gắn label `network-role=edge-lab` cho `edge-lab` theo quyền platform. Sau đó mẫu policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-edge-lab-to-api
  namespace: lab
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: edge-lab
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Policy trên phải được **kết hợp** với default-deny của phần 11.2 và không có allow policies khác mở rộng nguồn. Nhớ hai selectors trong cùng một list item có nghĩa AND, khác với viết hai items là OR.

### 22.4. Xác minh cấu hình không thay đổi cluster

~~~sh
# Read-only, chỉ namespace được cấp.
kubectl -n lab get service internal-api -o yaml
kubectl -n lab get networkpolicy
kubectl -n lab describe networkpolicy only-edge-lab-to-api
kubectl get namespaces --show-labels
kubectl -n edge-lab get pods --show-labels
kubectl -n outsider-lab get pods --show-labels
~~~

Khi có quyền và lab clients đã được platform tạo, thực hiện **request lành tính** đến Service từ gateway client và outsider client; không dùng port scans hoặc exploit payloads. Đường được phép dự kiến trả HTTP status phù hợp với app (có thể 200/401/404), còn đường bị cấm không được thiết lập kết nối theo test methodology. Cần ghi lại test source Pod, namespace labels, CNI version, dest port, thời gian và kết quả.

### 22.5. Mẫu bảng kết quả

| Test | Kết quả mong muốn | Nếu khác thì điều tra |
| --- | --- | --- |
| Gateway Pod → API TCP/8080 | Allowed | Labels, selectors, Service endpoints, app bind, CNI |
| Outsider Pod → API TCP/8080 | Denied | Other allow policies, label spoofing, CNI enforcement |
| App trong cùng Pod → localhost:8080 | Allowed nếu app bind wildcard | App startup, port, network namespace |
| Gateway → Service khi app bind loopback-only | Thường fail dù allow | Listener không nhận Pod IP, không phải tự chứng minh deny |
| Client Internet → API | Không có public path theo lab thiết kế | Kiểm cloud/LB/NodePort/hostNetwork; không tự suy từ ClusterIP |

### 22.6. Negative testing không đủ nếu CNI không enforce

Nếu test denied bất ngờ thành công, kiểm NetworkPolicy thật được CNI hỗ trợ, policies khác có allow, labels đúng không, có host traffic exception hoặc CNI-specific semantics không. Không “sửa” bằng việc mở thêm allow rules. Nếu CNI **không hỗ trợ NetworkPolicy**, objects có thể tồn tại nhưng không enforce; cần thay dataplane/policy solution phù hợp, không đánh dấu PASS.

### 22.7. Rubric bài C

| Tiêu chí | Điểm |
| --- | ---: |
| Nắm đúng Pod IP vs loopback/Service target | 2 |
| Default-deny và allow đúng source/port | 3 |
| Selector AND/OR, protected namespace labels | 2 |
| CNI enforcement + positive/negative tests | 2 |
| Nêu rõ giới hạn host/NodePort/IPv6 chưa đo | 1 |
| **Tổng** | **10** |

## 23. Bài lab D — Tabletop: tìm mọi đường vào một dịch vụ “nội bộ”

### 23.1. Mô hình và dữ liệu giả định

Một tổ chức chạy `report-api` trong Kubernetes production:

~~~text
Internet
  |
  v
Public LB: TCP 443
  |
  v
Ingress/Gateway: JWT auth + rate limit
  |
  v
Service report-api ClusterIP:80 -> Pod:8080
  |
  v
report-api Pod (10.244.4.9)
  app:       0.0.0.0:8080
  metrics:   127.0.0.1:9100

Additionally (được phát hiện khi audit):
  Service report-api-admin: NodePort 31080 -> Pod:8080
  Node private IPv4: 10.20.0.7
  Node global IPv6: 2001:db8:abcd::7  # documentation-only
  Cloud SG: allow TCP 31080 from corporate VPN CIDR
  NetworkPolicy: default allow trong namespace
  One operator has access to pods/portforward
~~~

Đây là dữ liệu giả định, không tương ứng hệ thống nào thật. Nó được thiết kế để học viên thấy nhiều đường đến một Pod mà sơ đồ Ingress chính không thể hiện hết.

### 23.2. Vai trò và bài toán

Chia nhóm: Application owner, SRE/platform, cloud network engineer và security reviewer.

Hãy trả lời:

1. Internet anonymous client có đường đi chính nào tới `report-api`? Gateway có xác thực không?
2. Corporate VPN user có thể bypass gateway qua NodePort không? Cần chứng cứ nào thay vì kết luận chắc chắn?
3. Một Pod khác trong cluster có thể gọi ClusterIP/Pod IP không khi NetworkPolicy default allow?
4. Listener metrics `127.0.0.1:9100` có reachable từ sidecar cùng Pod không? Từ NodePort target 8080 có tự mở metrics không?
5. Nếu Pod dùng `hostNetwork: true`, phân tích exposure khác thế nào?
6. Nếu firewall IPv4 block NodePort nhưng IPv6 có route khác, phải kiểm gì?
7. Nếu kỹ sư chạy `kubectl port-forward --address 0.0.0.0` tới report-api, công ty có một đường vào mới ở đâu?
8. Phân biệt network reachability với JWT auth: đường NodePort có thực hiện cùng JWT middleware hay chỉ gateway kiểm JWT?
9. Làm sao giới hạn metrics/admin API mà vẫn giữ health check và telemetry hợp lệ?
10. Nếu cloud SG bị sửa, owner và trigger nào phải đánh giá lại exposure?

### 23.3. Mẫu risk register

| Đường vào | Actor giả định | Lớp hiện kiểm soát | Unknown cần xác minh | Quyết định |
| --- | --- | --- | --- | --- |
| Public LB → Gateway → API | Internet clients | TLS/JWT/rate limit | Auth effective, gateway routes | Giữ đường được phê duyệt |
| VPN → NodePort → API | VPN members | SG/NodePort/Backend auth? | Node routing, app JWT | Xem loại bỏ NodePort hoặc chặn |
| Peer Pod → ClusterIP | Cluster workloads | Default allow | App auth, labels | NetworkPolicy + auth |
| Same Pod sidecar → metrics loopback | Sidecar process | Pod-local namespace | Sidecar trust, endpoint contents | Bảo vệ metric data |
| Operator laptop → port-forward | Người có RBAC | Kubernetes API RBAC, laptop bind | Scope/audit/host firewall | Hạn chế và log |
| IPv6 direct path | Authorized client nguồn thử | IPv6 firewall/routing | Network and node listeners | Kiểm chứng trước kết luận |

### 23.4. Đáp án định hướng

Gateway là một **đường vào** nhưng không phải duy nhất. NodePort có thể cho VPN clients gọi backend trực tiếp nếu routing/SG/kube-proxy cho phép; cần loại bỏ không cần thiết hoặc hạn chế, đồng thời bảo đảm backend không phụ thuộc duy nhất gateway authentication. Default allow giữa Pods cho phép lateral connectivity theo CNI routing; phải dùng NetworkPolicy và app auth. Metrics loopback được share trong Pod nhưng không tự reachable qua NodePort 8080. Port-forward mở socket trên máy operator và cần RBAC/audit. IPv6 phải kiểm độc lập. Tất cả kết luận phải gắn bằng chứng và phạm vi.

### 23.5. Điều kiện PASS

Người học không chỉ nói “đổi ClusterIP là xong” mà liệt kê được **mọi ingress paths**, đề xuất host/cloud/network/application controls đúng lớp, ghi unknown và cách thử an toàn, có owner và thứ tự khắc phục.

## 24. Bảng chẩn đoán: khi endpoint không truy cập được hoặc mở quá rộng

### 24.1. Triệu chứng, nguyên nhân khả dĩ và bước tiếp

| Triệu chứng | Nguyên nhân thường gặp | Bước xác minh an toàn |
| --- | --- | --- |
| Host curl localhost published port thất bại | Container app chỉ bind 127.0.0.1, app chưa start, mapping sai | Docker port/inspect, app logs, container listener |
| App curl localhost trong Pod thành công, Service timeout | App chỉ bind loopback; endpoints/targetPort hoặc policy sai | Pod IP listener, Service/EndpointSlice, NetworkPolicy |
| `kubectl port-forward` thành công nhưng ClusterIP không | Port-forward dùng đường riêng, có thể bypass một số dataplane checks | Service endpoints, NetworkPolicy, app bind, CNI |
| ClusterIP hoạt động, external Ingress 404 | Wrong host/path/IngressClass/route config | Controller status, Host header, TLS/SNI và Gateway matches |
| Public LB trả 502/503 | Backend endpoints không Ready, protocol/TLS mismatch, auth/probe lỗi | Gateway logs, readiness, targetPort, backend reachability |
| NodePort reachable dù “chỉ cho gateway” | Node firewall/NetworkPolicy/host routing không như giả định | Service type, SG, direct connectivity controlled test |
| App local IPv4 chỉ localhost, IPv6 public vẫn mở | Wildcard IPv6 listener/other proxy, SG v6 allow | `ss` families, IPv6 firewall và authorized test |
| Pod A được gọi, Pod B deny bất thường | NetworkPolicy selectors, label drift, CNI routing, readiness | Compare effective labels/policies/endpoints |
| NetworkPolicy default-deny nhưng traffic vẫn chạy | Other allow policies, host exceptions, CNI không enforce | Đọc tất cả policies, verify CNI and packet source |
| NetworkPolicy mới làm DNS timeout | Egress policy không allow DNS path | Resolver IP/NodeLocal DNS, UDP/TCP 53, CNI behavior |
| HTTP 401/403 sau khi mở route | App/gateway auth hoạt động, sai credential hoặc user permissions | Identity/claims và auth policy, không mở public firewall |
| Port publish `127.0.0.1` mà laptop khác tới được | Docker runtime/version, L2/forwarding, tunnel/proxy khác | Verify daemon, IPv6, firewall, exact packet path |
| App chạy `hostNetwork` đụng port | Node listener đang dùng port, bind conflict | Node `ss`/process inventory và Pod scheduling |
| Cổng không thấy trong `ss` host nhưng Docker báo publish | NAT/kernel forwarding thay process listener | Docker inspect/port, netfilter rules, controlled request |
| Mở `EXPOSE 8080` nhưng không có port ngoài | `EXPOSE` là metadata, không publish | Xem Docker `-p` hoặc Kubernetes Service/Ingress |
| Only private DNS, service vẫn reachable theo IP | DNS không phải firewall | Kiểm public/private IP, route và SG |
| WAF logs không thấy request tới API | Có bypass route NodePort/hostPort hoặc logging gap | Trace LB/NodePort paths, backend access logs, audit |

### 24.2. Thứ tự chẩn đoán “từ trong ra ngoài”

1. **Application:** process đang chạy? socket TCP/UDP nào listen? bind đúng IPv4/IPv6?
2. **Container/Pod namespace:** có local/cross-container route? target port/protocol đúng?
3. **Bridge/CNI:** container/POD IP reach được từ peer được phép? policies đang enforce?
4. **Host/node:** Docker publishing, host network/port, NAT, firewall/IPv6.
5. **Service/edge:** Service selectors/endpoints, NodePort/LB, Ingress/Gateway route và TLS.
6. **External network:** DNS, public/private IP, cloud SG, VPN, ISP routes, WAF.
7. **Application identity:** authentication, authorization, client certs, forwarded headers.
8. **Operations:** config revisions, audit logs, runtime inventory, change approvals.

Đánh giá từ trong ra ngoài tránh sửa sai lớp: ví dụ không mở cloud SG khi lỗi là app bind Pod loopback; không thay app bind khi vấn đề là TLS SNI của gateway.

### 24.3. Khi một test connection fail, diễn đạt đúng

Ví dụ:

> “Từ Pod `outsider-lab/client`, kết nối TCP tới Service `lab/internal-api:80` timeout lúc 10:15 UTC. NetworkPolicy `default-deny` và `only-edge-lab-to-api` đang có hiệu lực theo CNI xác nhận. Đây là bằng chứng đường **vantage point/protocol/port** này bị chặn tại thời điểm test; chưa kiểm chứng NodePort, hostNetwork, IPv6 hoặc port-forward.”

Nó chính xác hơn “API không thể bị truy cập từ bên ngoài”. Nếu test từ máy có proxy env hoặc VPN route khác, ghi thông tin đó vào hồ sơ.

## 25. Runbook khi phát hiện container service bị phơi lộ ngoài dự kiến

### 25.1. Tình huống kích hoạt

- Security scanner/asset discovery được ủy quyền phát hiện admin/debug port reachable ngoài intended actor scope.
- Registry/deploy change thêm Compose `ports` hoặc Kubernetes NodePort/LoadBalancer.
- Cloud firewall/Ingress/Gateway mở route không có change approval.
- NetworkPolicy bị xóa hoặc CNI enforce fail.
- Operator laptop có port-forward wildcard tới service nhạy cảm.
- Runtime listener mới xuất hiện mà không có corresponding app release/change.
- Security telemetry cho thấy request vào backend bỏ qua gateway.

### 25.2. Giai đoạn 1 — Xác nhận phạm vi, không vội kết luận compromise

1. Xác nhận asset/workload owner, environment, image digest và process listener.
2. Ghi host/node/Pod/namespace, IPv4/IPv6, transport, port và đường publishing.
3. Tìm actor/source nào có thể đến được theo logs/firewall/routes; tách đã thử thành công và còn giả thuyết.
4. Đối chiếu application auth/TLS, presence of debug endpoints, secrets/service accounts và data classification.
5. Xem gần nhất thay đổi Docker/Compose/Helm/Service/Ingress/NetworkPolicy/cloud SG hoặc port-forward.
6. Kiểm time window mà route có thể đã bị mở.
7. Escalate security incident khi có dấu hiệu thực sự bị lạm dụng, không suy từ một port open đơn lẻ.

### 25.3. Giai đoạn 2 — Khoanh vùng exposure với tác động thấp nhất

Tùy asset và tình huống:

| Exposure | Biện pháp containment có kiểm soát |
| --- | --- |
| Dev server host-published wildcard | Dừng workload dev hoặc chuyển host publish sang loopback; khóa host firewall |
| Unnecessary NodePort | Đổi Service thành ClusterIP qua change pipeline, verify backend paths |
| Public LoadBalancer ngoài dự kiến | Thay LB scheme/source rules, chặn SG, chuyển private LB nếu phù hợp |
| Direct backend bypass Gateway | Firewall/CNI policy chặn đường direct, bắt auth tại backend |
| NetworkPolicy default allow | Apply tested default-deny + precise allows, tránh cắt dependencies |
| IPv6 ingress ngoài scope | Bổ sung v6 firewall/listener constraints, test dual-stack |
| Port-forward wildcard trên laptop | Dừng tunnel, dùng localhost-only bind và thu hẹp RBAC |
| HostNetwork/hostPort ngoài chính sách | Rollback qua protected deployment; review node firewall |
| Suspicious runtime listener | Bảo toàn evidence, kiểm image/process identity, cô lập theo IR policy |

**Không thực hiện các lệnh xóa/tắt hàng loạt trên production khi chưa có owner và rollback plan.** Một thay đổi đột ngột có thể cắt health check, monitoring, webhook hoặc data synchronization đang hợp lệ. Nếu service bị tấn công đang diễn ra, incident commander cân bằng containment với availability/evidence.

### 25.4. Giai đoạn 3 — Bảo toàn chứng cứ và phân tích hậu quả

- Registry image digest/source/provenance và deployment config revision.
- Docker events/port mappings hoặc Kubernetes objects/events/Gateway policies.
- Cloud SG/LB/firewall/audit logs, network flow logs và ingress access logs.
- Runtime process/listener metadata, authentication failures/successes, relevant HTTP paths.
- API credentials/workload identity scope, mounted secrets và volumes nếu endpoint có thể thực thi code/đọc dữ liệu.
- Thời điểm public endpoint được tạo và các actor sử dụng trong thời gian đó.

Không copy Secret values hay raw private data sang báo cáo; dùng evidence IDs và kho lưu giữ có quyền. Nếu nghi credentials bị truy cập, phối hợp rotate/revoke và điều tra theo chính sách.

### 25.5. Giai đoạn 4 — Fix nguyên nhân

| Root cause | Cải thiện lâu dài |
| --- | --- |
| Dev `-p` không host IP | Compose/Docker lint requiring explicit loopback for local tools |
| Kubernetes app bind loopback sai | App config tests, correct pod listener + CNI isolation |
| ClusterIP bị hiểu là firewall | Baseline NetworkPolicy + app auth và network inventory |
| NodePort bypass | Restrict Service types/hostPort bằng admission, node/firewall controls |
| IPv6 bị quên | Dual-stack listener/SG audits, v4+v6 test cases |
| Broad namespace selectors | Review policy AND/OR, protect labels, negative tests |
| Port-forward RBAC quá rộng | Least-privilege access, temporary approval, audit and local bind |
| Public LB không có owner | IaC ownership, approval, cloud config drift monitoring |
| Debug endpoint production | Disable at build/runtime or protect with trusted gateway/mTLS |
| Reverse proxy header spoofing | Trusted proxies/header normalization, backend direct-route block |

### 25.6. Điều kiện đóng và review

Một issue chỉ nên xem là khắc phục về mặt kỹ thuật khi:

1. Đã xác định đường phơi lộ và actor ngoài scope.
2. Config đã đổi qua controlled pipeline, audit đầy đủ.
3. Positive test tới đường **được phép** vẫn PASS.
4. Negative test từ nguồn **không được phép** PASS (bị chặn) trong phạm vi và thời gian cụ thể.
5. Kiểm IPv4/IPv6, TCP/UDP nếu liên quan, NodePort/hostPort/port-forward và direct backend paths.
6. Application TLS/auth/authorization vẫn đúng, không có bypass mới.
7. Runtime listeners/Services/Ingress/NetworkPolicies/firewall phù hợp target design.
8. Credential/data impact được đánh giá nếu endpoint từng public và có access logs đáng chú ý.
9. Owner, exception expiry (nếu có), CI/admission drift alerts và review triggers đã ghi.

**Không coi “đã xóa DNS” hoặc “đã đặt tên service thành internal” là đủ để đóng issue**. Đường IP trực tiếp, IPv6, port-forward hoặc route khác có thể vẫn tồn tại.

## 26. Những ngộ nhận cần tránh khi giới hạn địa chỉ lắng nghe

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`127.0.0.1` luôn là localhost của máy vật lý.” | Loopback thuộc **network namespace**: container bridge, Pod và host có thể khác nhau. |
| “App bind `127.0.0.1` trong container thì host `-p` sẽ luôn truy cập được.” | Docker bridge thường forward tới container IP, không phải loopback của container. |
| “App bind `0.0.0.0` nghĩa service đã public trên Internet.” | Bind wildcard trong namespace không tự tạo host publishing, route, LB hay firewall allow. |
| “Dockerfile `EXPOSE 8080` là mở firewall và publish port.” | EXPOSE là metadata, không tự tạo listener hay host mapping. |
| “`-p 8080:8080` chỉ mở localhost trên Docker host.” | Với bridge default thông thường, có thể publish trên nhiều host interfaces; chỉ rõ host IP nếu cần. |
| “`-p 127.0.0.1:8080:8080` luôn tuyệt đối không reachable từ máy khác.” | Cần xét Docker daemon/version, historic L2 corner cases, IPv6, routing/tunnel và host firewall. |
| “Không khai `-p` thì container không thể nhận traffic nào.” | Peers trên network phù hợp vẫn có thể gọi trực tiếp container IP/port nếu đường cho phép. |
| “Compose `expose` là firewall chặn containers khác.” | Nó không tạo ACL/segmentation; cần networks, auth và policies. |
| “Compose `ports` chỉ cần viết số, host binding không quan trọng.” | Host IP, protocol và runtime mapping quyết định phạm vi; default có thể rộng. |
| “Dùng `network_mode: host` là cách sửa an toàn cho port forwarding fail.” | Nó bỏ một lớp network namespace isolation, có thể làm service bind trực tiếp host interfaces. |
| “`localhost` trong container bridge trỏ tới Docker host.” | Nó thường trỏ container loopback; host gateway là đường khác và cần bảo vệ. |
| “Docker `internal: true` tự ngăn mọi đường Internet trong mọi mô hình.” | Nếu container có network khác/proxy hoặc driver khác, vẫn cần kiểm route và egress. |
| “User-defined bridge tách mọi container ngay cả khi chúng cùng network.” | Các peers cùng network thường có thể giao tiếp nếu không bị policy khác chặn. |
| “Docker daemon admin không thể vượt Docker network isolation.” | Quyền điều khiển daemon là đặc quyền host lớn, có thể thao tác containers/networks. |
| “`::` chỉ là wildcard IPv6 và chắc chắn không nhận IPv4.” | Tùy `IPV6_V6ONLY`, framework và kernel, IPv4-mapped traffic có thể được xử lý. |
| “Chỉ cần test IPv4, IPv6 mặc nhiên tương tự.” | IPv4/IPv6 có sockets, routes, firewalls và LB rules riêng. |
| “Host không có public IPv4 thì port không thể public.” | Host có thể có routable IPv6 hoặc được LB/reverse proxy publish. |
| “Không có public DNS thì không có public endpoint.” | Endpoint vẫn có thể reachable qua IP trực tiếp. |
| “`containerPort: 8080` trong Pod tự mở port.” | Chỉ là khai báo metadata, app phải listen và cần Service/route nếu muốn tới từ nơi khác. |
| “Trong cùng Pod, mỗi container có localhost riêng.” | Các containers thông thường chia sẻ Pod network namespace/loopback. |
| “Kubernetes Service tự tạo listener bên trong app.” | Nó định tuyến tới endpoints; app phải lắng nghe đúng Pod address/port. |
| “ClusterIP Service nghĩa chỉ application owner mới truy cập được.” | ClusterIP không tự làm auth hay deny-by-default giữa Pods. |
| “NodePort luôn an toàn vì node đặt trong VPC.” | VPN/peering/LB/direct routes và node firewall có thể cho actor khác đến. |
| “Mọi LoadBalancer Service đều Internet-facing.” | Có internal LBs, provider-specific scheme, firewall và subnet configuration; cần kiểm thực. |
| “`loadBalancerSourceRanges` luôn chặn cả NodePort mọi provider.” | Enforcement có thể khác theo provider/dataplane; phải kiểm các đường khác. |
| “`externalTrafficPolicy: Local` là source-IP firewall.” | Nó điều chỉnh traffic routing/source IP preservation theo mode, không phải ACL. |
| “Ingress YAML tồn tại là controller đã expose route.” | Phải có controller/Gateway, LB, class và policy đang thực thi. |
| “Gateway dùng TLS thì backend không cần auth.” | Backend direct paths hoặc compromised internal clients vẫn cần authorization và mTLS phù hợp. |
| “Số port 443 đồng nghĩa TLS được terminate đúng.” | TLS cần cấu hình thực tại LB/gateway/app; port number là quy ước. |
| “`X-Forwarded-For` luôn phản ánh địa chỉ client thật.” | Header do client gửi có thể bị giả nếu proxy chain/normalization sai. |
| “Một NetworkPolicy object đảm bảo CNI đã chặn.” | Cần plugin hỗ trợ/enforce và kiểm allowed/denied paths. |
| “Không có NetworkPolicy là default-deny.” | Với đa số semantics Kubernetes, không được chọn bởi policy thì traffic được phép. |
| “Các NetworkPolicies sau sẽ override policy trước.” | NetworkPolicy allow rules thường **additive**, không hoạt động theo thứ tự deny/allow ACL. |
| “Hai items `from` có namespaceSelector và podSelector tương đương một item có cả hai.” | Hai items là OR; cùng item là AND, khác rộng/hẹp rất lớn. |
| “Namespace label dùng làm security identity không cần bảo vệ.” | Actor có quyền relabel có thể ảnh hưởng chính sách; cần RBAC/admission. |
| “Ingress NetworkPolicy thay được HTTP path/role authorization.” | NetworkPolicy chủ yếu ở L3/L4, không hiểu tenant JWT hoặc path semantics chuẩn. |
| “Default-deny ingress cũng chặn mọi egress.” | Hai directions phải định nghĩa và kiểm độc lập. |
| “NetworkPolicy luôn áp với traffic từ host, hostNetwork và NodePort như Pod-to-Pod.” | Dataplane/NAT/host traffic semantics khác; cần host/cloud firewall và CNI-specific verification. |
| “Một lần negative test chứng minh không còn đường nào.” | Test có vantage point, family, port, time và scope cụ thể; còn bypass paths phải kiểm. |
| “`kubectl port-forward` không mở cổng ở máy operator.” | Nó mở listener trên máy gọi, default/local address có thể được thay bằng wildcard. |
| “Port-forward luôn bị NetworkPolicy chặn như Pod-to-Pod.” | Nó có đường qua API server/kubelet, có thể khác dataplane; RBAC/audit cần thiết. |
| “Chặn cổng inbound giải quyết mọi SSRF.” | SSRF được thực hiện từ trong process qua egress; cần input, egress và identity controls. |
| “Service không public nghĩa queue/file inputs đều đáng tin.” | External actors có thể đưa dữ liệu qua API, queue, object storage hoặc compromised peer. |
| “Một response 401 nghĩa cổng không reachable.” | HTTP 401 cho thấy L7 đã trả lời và auth từ chối; network path đã thông tới một endpoint. |
| “`curl` localhost thành công có nghĩa remote clients tới được.” | Local test không kiểm host/cloud firewall hay LB routes. |
| “`ss` host không hiển thị port nghĩa Docker không publish.” | NAT/filter rules có thể forward không cần userland listener process. |
| “Chỉ cần đóng DNS public là đóng endpoint.” | IP/NodePort/direct routing vẫn tồn tại nếu không sửa network path. |
| “Đổi Service sang ClusterIP tự sửa code listener và auth.” | Nó thay một đường routing, không sửa listener/authorization/other paths. |
| “Lộ debug endpoint thì xóa logs ngay để tránh rủi ro.” | Phải bảo toàn evidence theo IR policy trước khi cleanup, cân bằng containment. |

## 27. Câu hỏi ôn tập và gợi ý giải thích

**Câu 1. Địa chỉ `127.0.0.1` trong Docker bridge container trỏ về đâu?**  
Về loopback của network namespace container đó, không mặc định là Docker host. Host forwarding tới container IP thường không kết nối được nếu server chỉ listen loopback trong container.

**Câu 2. `0.0.0.0` trên server có nghĩa là một địa chỉ client nên kết nối không?**  
Không. Đây là wildcard bind phía server trong IPv4 namespace; client phải dùng địa chỉ cụ thể có route hợp lệ.

**Câu 3. Một ứng dụng trong container bind `0.0.0.0:8080` có mặc nhiên public Internet không?**  
Không. Cần đường host publish/CNI/LB/routing và firewall. Tuy vậy nó có thể reachable bởi peers trong network nếu chính sách cho phép.

**Câu 4. Tại sao `EXPOSE 8080` chưa đủ để truy cập ứng dụng?**  
Nó chỉ khai báo metadata; ứng dụng cần listen và phải có đường mạng/publish tương ứng.

**Câu 5. Hai lệnh `-p 8080:8080` và `-p 127.0.0.1:8080:8080` khác nhau ở đâu?**  
Lệnh đầu thường publish trên host interfaces mặc định; lệnh sau yêu cầu IPv4 host-loopback only. Cần kiểm runtime/version/IPv6/firewall để xác nhận.

**Câu 6. Vì sao Docker port mapping có thể tồn tại nhưng curl vẫn failed?**  
App chưa start, listener chỉ bind container loopback, target port sai, protocol mismatch hoặc firewall/network runtime có vấn đề. Port mapping không tạo app listener.

**Câu 7. Không khai `ports` cho database trong Compose có ngăn API container gọi DB không?**  
Không. Nếu API và DB ở network chung, có routing và DB listener/auth phù hợp, API có thể kết nối qua container name/IP.

**Câu 8. `expose` trong Compose có dùng làm ACL không?**  
Không. Nó không thay network separation, DB authentication hay firewall policies.

**Câu 9. `internal: true` trong Docker network bảo vệ điều gì?**  
Nó yêu cầu network internal isolation theo driver/runtime, giúp hạn chế external routing, nhưng không phải authentication, không chặn peers cùng mạng hoặc đường từ network thứ hai.

**Câu 10. Docker host networking làm `127.0.0.1` khác thế nào?**  
Container chia sẻ namespace host khi hỗ trợ, nên loopback là host loopback; wildcard listener có thể lắng trên host interfaces và `-p` bridge mapping không còn ý nghĩa tương tự.

**Câu 11. `::1` và `::` là gì?**  
`::1` là IPv6 loopback; `::` là IPv6 wildcard. Cần kiểm `IPV6_V6ONLY` để biết liệu IPv4-mapped connections có được chấp nhận không.

**Câu 12. Vì sao test `curl -4` không đủ cho dual-stack?**  
Vì IPv6 sockets, routes, firewall và LB rules có thể độc lập; phải kiểm cả `-6` và IPv6 public/loopback paths trong phạm vi cho phép.

**Câu 13. `containerPort` trong Deployment có phải firewall rule không?**  
Không. Nó là khai báo cổng để metadata/controller sử dụng, không tự mở socket hay expose dịch vụ.

**Câu 14. Vì sao Service đến Pod IP không tới app chỉ bind Pod loopback?**  
Service thường forward tới địa chỉ Pod IP; listener `127.0.0.1` chỉ nhận local traffic trong Pod namespace. Bind Pod IP/wildcard phù hợp và dùng NetworkPolicy để giới hạn.

**Câu 15. Hai containers cùng một Pod có thể gọi nhau qua localhost không?**  
Thông thường có, vì chúng chia sẻ Pod network namespace. Đó không phải boundary giữa sidecar và app.

**Câu 16. ClusterIP có chặn mọi Pod khác truy cập Service không?**  
Không. Nếu có route và không bị NetworkPolicy/app auth chặn, peers nội bộ cluster có thể tới.

**Câu 17. NodePort có thể bypass public gateway không?**  
Có khả năng nếu nodePort reachable và backend không áp cùng auth; phải kiểm firewall, routing, policy và app auth, không suy từ Service type đơn lẻ.

**Câu 18. LoadBalancer có luôn public không?**  
Không. Provider có internal schemes/subnets, nhưng phải xác nhận effective LB address/firewall/route thay vì tin annotation.

**Câu 19. `externalTrafficPolicy: Local` có ngăn Internet không?**  
Không. Đây là routing policy cho external traffic, không phải ACL/auth rule.

**Câu 20. Ingress resource có cần controller không?**  
Có. Resource mô tả intent; controller/Gateway và LB thực thi phải có và đúng class/rules.

**Câu 21. Vì sao gateway TLS không đủ cho endpoint admin?**  
Direct backend paths hoặc internal attackers có thể bypass gateway; admin vẫn cần authorization, least-privilege identity và network restriction.

**Câu 22. Tại sao `X-Forwarded-For` không được tin mù quáng?**  
Header có thể do client tạo; phải giới hạn trusted proxy hops và strip/rewrite incoming headers ở edge.

**Câu 23. Không khai NetworkPolicy trong namespace thì mặc định có bị deny?**  
Thường không. Khi CNI hỗ trợ, Pod chưa được chọn bởi policy cô lập hướng đó thường được phép traffic.

**Câu 24. Policy `podSelector: {}` và `policyTypes: [Ingress, Egress]` không có rules có ý nghĩa gì?**  
Trong namespace của policy, nó yêu cầu cô lập cả ingress và egress cho mọi Pods được chọn, trừ traffic được các allow policies khác hoặc ngoại lệ dataplane cho phép.

**Câu 25. Tại sao các NetworkPolicies có allow rules không được xem theo thứ tự priority?**  
Kubernetes NetworkPolicy allow semantics là cộng dồn; không có deny precedence chuẩn để policy sau ghi đè policy trước.

**Câu 26. Hai selectors trong cùng một `from` list item có nghĩa gì?**  
`namespaceSelector` và `podSelector` trong cùng item được kết hợp AND; hai list items khác nhau tạo tập OR rộng hơn.

**Câu 27. Vì sao label của namespace gateway cần được bảo vệ?**  
Một actor đổi namespace label thành giá trị trusted có thể làm Pod của họ khớp allow policy. Cần RBAC/admission quản lý protected labels.

**Câu 28. NetworkPolicy có bảo vệ mọi traffic từ node không?**  
Không mặc định. HostNetwork/node-originated/NAT semantics phụ thuộc dataplane; cần host/cloud firewall và CNI-specific validation.

**Câu 29. NetworkPolicy có thay JWT/role authorization không?**  
Không. Nó chủ yếu lọc L3/L4 theo IP/selectors/ports, không xác nhận user/tenant hay HTTP action.

**Câu 30. `kubectl port-forward --address 0.0.0.0` có rủi ro gì?**  
Nó có thể bind port-forward trên mọi IPv4 interfaces của máy operator, tạo đường truy cập cho máy khác tùy firewall; quyền RBAC/audit của port-forward cũng quan trọng.

**Câu 31. Vì sao có thể port-forward thành công nhưng Pod-to-Pod bị NetworkPolicy chặn?**  
Port-forward dùng đường API server/kubelet theo implementation, có thể không đi qua dataplane như Pod-to-Pod connection; đó không phải chứng cứ NetworkPolicy sai.

**Câu 32. Vì sao chặn ingress không tự ngăn SSRF?**  
SSRF khiến application tự tạo outbound request tới internal/metadata endpoints, nên cần giới hạn input, egress, cloud IAM và target validation.

**Câu 33. Trong lab, HTTP 401/403 là “port đóng” hay “đã có HTTP response”?**  
Nó cho biết một HTTP server/gateway trả lời và auth/authorization từ chối, không phải port không reachable.

**Câu 34. Vì sao `ss -lnt` trên host không thấy container listener?**  
Vì socket nằm trong container namespace và Docker forwarding có thể dùng NAT thay process host listener.

**Câu 35. Kiểm `docker port` có đủ để kết luận một server public không?**  
Không. Nó cho mapping intent/runtime; cần host/IPv6/firewall/routes, app listener và client vantage point.

**Câu 36. Nếu DNS record bị xóa, public NodePort có tự đóng không?**  
Không. Direct IP/routing vẫn có thể tồn tại. Phải thay đúng Service/firewall/LB path.

**Câu 37. Vì sao chỉ test một negative Pod không chứng minh toàn bộ cluster cô lập?**  
Nó chỉ kiểm một source/namespace/protocol/time; host traffic, other policies, IPv6 và các paths khác có thể vẫn được phép.

**Câu 38. Khi Pod Service timeout, nên kiểm lớp nào trước khi mở security group?**  
App listener trên Pod IP/port, EndpointSlice, readiness, Service targetPort, NetworkPolicy và CNI. Mở SG không sửa việc app bind Pod loopback.

**Câu 39. Có thể public metrics/debug endpoints nếu có password không?**  
Chỉ theo risk assessment và policy chặt. Tốt hơn giữ private và giới hạn truy cập qua VPN/gateway/mTLS; password không thay mạng, audit và rate limiting.

**Câu 40. Điểm khác giữa “network reachable” và “authorized access” là gì?**  
Network reachable chứng minh có đường đến listener; authorized access cần identity, authentication và application authorization để thực hiện hành động.

**Câu 41. Vì sao host firewall `INPUT` chưa chắc chặn Docker published port?**  
Published traffic có thể đi qua DNAT/FORWARD chains hoặc eBPF dataplane, tùy implementation. Cần xem effective packet path, không chỉ một chain.

**Câu 42. Nếu Kubernetes hostNetwork Pod bind wildcard, điều gì thay đổi?**  
Listener dùng node namespace và có thể reachable trên node interfaces; Service/NetworkPolicy assumptions của Pod network thường không đủ.

**Câu 43. Khi nào kết luận “đã giới hạn địa chỉ lắng nghe” có thể bị vô hiệu?**  
Khi app listener/config, Docker binding, Service type, Ingress/Gateway, firewall, IPv6, CNI, namespace labels, operator tunnel hoặc image revision đổi.

**Câu 44. Phương pháp tối thiểu để đóng một exposure finding là gì?**  
Gắn asset/owner, xác định effective path, khắc phục qua policy, positive test cho allowed path, negative test cho denied path từ vantage point hợp lệ, kiểm dual-stack/bypass và lưu evidence.

**Câu 45. Vì sao image đã ký và không có CVE Critical vẫn có thể bị phơi lộ sai?**  
Artifact trust khác deployment network exposure. Một image tốt vẫn có thể chạy debug route public qua NodePort hoặc sai proxy config; cần kiểm cả supply chain và runtime network.

## 28. Checklist triển khai và kiểm chứng giới hạn địa chỉ lắng nghe

### 28.1. Ứng dụng và container listeners

- [ ] Có inventory đầy đủ các listeners ứng dụng, sidecar, metrics, debug và admin, gồm TCP/UDP.
- [ ] Ghi rõ socket thuộc **host, Docker container hay Kubernetes Pod network namespace**.
- [ ] Mỗi listener có owner, business purpose, intended actors và authentication policy.
- [ ] Listener không cần remote access bind loopback **đúng namespace**; không nhầm container loopback với host loopback.
- [ ] Backend cần nhận từ Service/proxy bind đúng Pod/container interface, dùng firewall/NetworkPolicy giới hạn nguồn.
- [ ] Không giả định `EXPOSE`, `containerPort` hoặc một label “internal” tự mở/đóng mạng.
- [ ] IPv4 `127.0.0.1`/`0.0.0.0` và IPv6 `::1`/`::` đã được xét độc lập.
- [ ] Kiểm `IPV6_V6ONLY` và IPv4-mapped connections nếu có IPv6 wildcard.
- [ ] Debuggers, profilers, metrics/admin APIs có authentication/trusted access channel hoặc bị disable ở production.
- [ ] Application Host/Origin, trusted proxy headers, TLS/mTLS và authorization được cấu hình phù hợp.
- [ ] Secret values không được in ra endpoint metrics/debug và không nằm trong exposed logs.
- [ ] Image digest/config revision/runtime listener evidence được ghi để tái đánh giá sau release.

### 28.2. Docker, Compose và host

- [ ] Docker `-p` mappings liệt kê rõ host IP, port và protocol; tránh wildcard mặc định với dev/admin tools.
- [ ] `-P`/`--publish-all` bị hạn chế hoặc có review nếu có thể mở ports ngoài ý muốn.
- [ ] Compose `ports` khác `expose` được hiểu đúng; database/cache/worker thường không cần host publishing.
- [ ] Compose final rendered config đã được kiểm, không chỉ từng override file.
- [ ] Dev/local-only ports publish trên host loopback với Docker/daemon version được kiểm chứng.
- [ ] Docker bridge peers/network attachments đã review, không chỉ nhìn published ports.
- [ ] Services được tách frontend/data networks và chỉ attach đúng mạng cần dùng.
- [ ] `internal: true` được verify theo driver, không coi là auth hay tuyệt đối chặn mọi egress.
- [ ] Không có `--network host` ngoài phạm vi được duyệt; nếu có, đã kiểm host listeners/firewall.
- [ ] Host gateway/`host.docker.internal`/direct routing không tạo đường tới admin APIs vô tình.
- [ ] Host IPv4/IPv6 interfaces, firewall/NAT forwarding và Docker-generated rules được kiểm hiệu lực.
- [ ] Docker rootless/Desktop/Swarm/overlay network differences được xem theo runtime thật.
- [ ] Docker daemon/socket không cấp cho container không tin cậy để vượt network segmentation.

### 28.3. Kubernetes Pod và Service

- [ ] Pod app listener có thể nhận kết nối trên Pod IP đúng protocol/port.
- [ ] Sidecar cùng Pod được coi là một actor có quyền truy cập Pod-local loopback.
- [ ] `containerPort`, Service `port`, `targetPort` và EndpointSlices match đúng.
- [ ] `ClusterIP` không được coi là authentication hoặc Pod-to-Pod firewall.
- [ ] `NodePort`/`LoadBalancer`/`externalIPs` được inventory, owner và approval rõ.
- [ ] Backend không có direct NodePort/LB bypass nếu chỉ định vào qua gateway.
- [ ] `hostNetwork` và `hostPort` bị cấm theo baseline hoặc có ngoại lệ hẹp.
- [ ] Cloud LB thực sự internal/public đúng yêu cầu; provider-specific annotations được kiểm chứng.
- [ ] `loadBalancerSourceRanges`/cloud security groups/node firewalls được kiểm với traffic thực.
- [ ] NodePort address ranges, node interfaces, IPv4/IPv6 routes và firewall đã được kiểm.
- [ ] Có Ingress/Gateway controller thực thi routes, không chỉ resource YAML.
- [ ] Chứng thư TLS/SNI, backend protocol và auth policy của edge được verify.
- [ ] Không tin `X-Forwarded-*` do client tự gửi ngoài trusted proxy chain.
- [ ] Health/metrics endpoints chỉ reachable bởi những actors cần thiết.

### 28.4. NetworkPolicy và trust boundaries

- [ ] CNI hỗ trợ/enforce NetworkPolicy và version/dataplane đã được ghi.
- [ ] Có default-deny ingress/egress theo scope policy, các dependencies được allow có chủ đích.
- [ ] Các NetworkPolicies được xem như **tập hợp allow rules cộng dồn**.
- [ ] `namespaceSelector` + `podSelector` trong cùng peer item đúng logic AND; list peers không mở rộng vô ý.
- [ ] Labels namespace/Pods được dùng làm trust boundary có quyền gắn/sửa được kiểm qua RBAC/admission.
- [ ] DNS/NodeLocal DNS, cloud endpoints, telemetry và DB egress đã được xét theo architecture.
- [ ] Ingress từ host, hostNetwork, NodePort/LB và CNI-specific exceptions được đánh giá riêng.
- [ ] Đã kiểm positive path từ gateway/approved Pod và negative path từ controlled outsider Pod.
- [ ] Có kiểm source identity sau NAT/proxy; không assume NetworkPolicy thấy client source IP gốc.
- [ ] NetworkPolicy không thay application authentication, tenant authorization hoặc mTLS cần thiết.
- [ ] Service mesh bypass/excluded ports và sidecar behavior đã được review nếu triển khai.
- [ ] Egress SSRF paths tới metadata/internal APIs được giới hạn bằng network + input + IAM.

### 28.5. Tunneling, kiểm thử và giám sát

- [ ] `pods/portforward`, `pods/exec` và proxy subresource RBAC được giới hạn, audit hoạt động.
- [ ] `kubectl port-forward` mặc định/local-only; wildcard host bind cần lý do và thời hạn.
- [ ] SSH tunnel/VPN/bastion có identity, MFA, approval, logging và scope phù hợp.
- [ ] Kết quả `ss`, Docker mappings, Kubernetes Service/NetworkPolicy và cloud firewall được đối chiếu, không dùng một nguồn riêng.
- [ ] Kiểm IPv4/IPv6, TCP/UDP theo ports thực tế; không suy từ một test duy nhất.
- [ ] Positive test cho allowed actor và negative test cho denied actor được thực hiện trên mục tiêu/vantage được ủy quyền.
- [ ] Đã phân biệt TCP reachability, TLS, HTTP status và app authorization.
- [ ] Logs/flow records/Ingress metrics có thể map request tới đúng listener/workload.
- [ ] Drift alerts được bật cho app listeners, Docker port mappings, Service types, LB/SG, Ingress/Gateway, NetworkPolicies và labels.
- [ ] Incident response có owner, evidence preservation, credential rotation và rollback plan.
- [ ] Exceptions có đúng asset/actor/port/protocol/time scope và ngày hết hạn.
- [ ] Không còn unknown exposure critical mà thiếu owner hoặc deadline.

### 28.6. Mẫu phiếu kiểm exposure có thể sao chép

~~~text
NETWORK EXPOSURE ASSESSMENT
Assessment ID / UTC timestamp:
Service / owner / environment:
Image digest / deployment revision:
Host / node / namespace / Pod / container:

Application listeners:
  TCP/UDP and protocol:
  Network namespace:
  IPv4 bind address + port:
  IPv6 bind address + port:
  Runtime listener evidence ID:

Docker or Kubernetes publishing:
  Docker -p / Compose rendered ports (if applicable):
  Docker networks / network_mode / host gateway:
  Pod hostNetwork / hostPort:
  Service type / ports / EndpointSlices:
  Ingress / Gateway / LB / DNS:
  Public/private IPv4 and IPv6 paths:

Network controls:
  Host or node firewall and cloud SG/NACL:
  Namespace / Pod labels and NetworkPolicies:
  CNI and enforcement mode:
  Auth / TLS / mTLS / L7 authorization:
  Egress and SSRF restrictions:
  Operator tunnels and port-forward RBAC:

Intended actors:
  Allowed source identities / addresses:
  Denied actors / addresses:

Verification:
  Positive test source / destination / time / result:
  Negative test source / destination / time / result:
  IPv4/IPv6 and TCP/UDP coverage:
  Direct backend bypass checked?:
  Limitations / unverified paths:

Decision:
  PASS / FAIL / UNKNOWN:
  Reason and supporting evidence:
  Remediation / owner / approver / deadline:
  Exception scope and expiry, if any:
  Re-review triggers and monitoring:
~~~

Đừng đưa passwords, private keys, Secret values, personal data hay raw sensitive payloads vào phiếu. Ghi references tới nguồn audit/telemetry được phân quyền.

### 28.7. Điều kiện PASS phải có phạm vi

Ví dụ một tuyên bố chấp nhận được:

> “Trong cluster sandbox X, config revision R và image digest D, backend API listen TCP/8080 trên Pod IPv4, được chọn bởi ClusterIP Service. CNI policy đã được kiểm: gateway Pod từ namespace được bảo vệ có thể gọi tới API; controlled outsider Pod không thiết lập được kết nối. Ingress public chỉ expose HTTPS/443 qua gateway với auth; không phát hiện NodePort/hostPort/hostNetwork cho API trong phạm vi đã kiểm. **Chưa xác nhận direct IPv6 paths và operator tunnels**, nên hai mục này vẫn UNKNOWN, có owner và thời hạn.”

Một tuyên bố không đạt:

> “Ứng dụng lắng nghe 0.0.0.0 nhưng chắc chắn an toàn vì có ClusterIP và chúng tôi đã test localhost.”

Vấn đề của tuyên bố thứ hai: nó không xem Pod-to-Pod traffic, CNI policy, public gateway, NodePort, firewall, IPv6 hay TLS/auth. Bảo mật cần **bằng chứng theo đường đi**, không phải một thuộc tính lẻ.

## 29. Kết luận: đóng đúng đường không cần thiết, giữ đúng đường được phép

Giới hạn địa chỉ lắng nghe không đơn giản là chuyển mọi listener thành `127.0.0.1`. Trong Docker bridge, server cần nhận trên container IP hoặc wildcard để host port forwarding hoạt động; khi đó host publish nên giới hạn ở `127.0.0.1` với công cụ local. Trong Kubernetes, backend thường cần listen Pod IP/wildcard để Service tới được; đường bên ngoài được kiểm bởi **Service type, NetworkPolicy/CNI, node/cloud firewall, Ingress/Gateway và application authentication**. Pod-local loopback chia sẻ giữa containers của Pod, và IPv6/hostNetwork/port-forward có thể tạo những đường riêng dễ bị quên.

Phương pháp vững nhất là đi từ **actor → network path → listener → auth/authorization → tài sản**; ghi intended exposure, đọc effective config, quan sát runtime và kiểm cả positive/negative connections từ những vantage points có thẩm quyền. Dùng policy-as-code/admission để ngăn cấu hình mở quá rộng; giám sát drift và có runbook khi endpoint bất ngờ public. Đặc biệt, **không xem ClusterIP, EXPOSE, tag “internal”, thiếu DNS hay một lần curl localhost là bằng chứng cô lập**.

Trong DevSecOps container security, quản trị bề mặt mạng là một lớp phòng thủ đi cùng **image provenance, vulnerability scanning, secrets, Linux least privilege, runtime monitoring và incident response**. Một endpoint ít phơi lộ hơn thường giảm khả năng bị tấn công, nhưng lỗ hổng trong code vẫn cần vá và các actors được phép vẫn cần xác thực, ủy quyền, giám sát. Mục tiêu cuối cùng là **đúng dịch vụ, đúng người truy cập, đúng cổng và đúng ranh giới — với kiểm chứng có thể lặp lại khi môi trường thay đổi**.
