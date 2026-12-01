# Phạm vi cách ly mạng và các ràng buộc bảo mật cần bổ sung

Một ứng dụng có hai container `api` và `db` trên cùng Docker network. Vì database không có dòng `ports:` trong Compose, đội phát triển kết luận database đã “an toàn”. Kết luận ấy thiếu một nửa: **database không được publish trực tiếp ra cổng của host** nhưng những container có đường kết nối tới cùng mạng vẫn có thể thử truy cập cổng database. Nếu một container bị xâm nhập, đối tượng tấn công có thể lợi dụng chính đường kết nối nội bộ hợp lệ.

Ngược lại, hai container ở hai mạng bridge khác nhau thường không giao tiếp trực tiếp với nhau theo cấu hình mặc định, nhưng điều đó **không có nghĩa** chúng được bảo vệ khỏi mọi đường đi vòng, một host bị xâm nhập, cổng đã publish, quyền quản trị Docker hoặc lỗi cấu hình ứng dụng.

Bài học thuộc chương **Mạng container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức này nối Docker Engine, image, network namespace, cổng container, Dockerfile, BuildKit, Compose và vận hành container với mục tiêu kiểm soát bề mặt tấn công, chẩn đoán mạng, bảo mật chuỗi cung ứng và triển khai an toàn. Trọng tâm là **xác định Docker cách ly điều gì, không cách ly điều gì và cần bổ sung những kiểm soát nào**.

## 1. Cách ly mạng không phải đồng nghĩa với an toàn mạng

Trong bảo mật, cần tách bốn khái niệm:

| Khái niệm | Câu hỏi chính | Ví dụ trong Docker |
| --- | --- | --- |
| **Cách ly mạng (isolation)** | Hai tiến trình có nhìn thấy cùng interfaces, routes và endpoints không? | Network namespace riêng, các bridge networks khác nhau |
| **Khả năng kết nối (reachability)** | Có đường đi DNS/IP/TCP/UDP từ nguồn đến đích không? | Hai container cùng network có thể gọi cổng nội bộ |
| **Kiểm soát truy cập (authorization)** | Nguồn đó có được phép gọi API hoặc truy cập dữ liệu hay không? | Token, mTLS identities, quyền database |
| **Bảo vệ dữ liệu (confidentiality/integrity)** | Giao tiếp và dữ liệu có được chống nghe lén, giả mạo, sửa đổi không? | TLS, authentication, validation, secrets management |

Một Docker bridge có thể giới hạn đường kết nối trực tiếp giữa các nhóm container, **nhưng không tự biết** người dùng `alice` có được đọc đơn hàng của `bob` hay không. Network policy cũng không tự thay thế mật khẩu database, API authorization hay truy vết audit.

### Tài sản, chủ thể và ranh giới tin cậy

Khi thiết kế Docker networking, cần ghi rõ:

- **Tài sản:** dữ liệu database, credentials, API nội bộ, khóa ký, metadata host, Docker socket.
- **Chủ thể:** browser, reverse proxy, frontend, API, worker, database, operator và CI runner.
- **Ranh giới:** Internet → host published port; container → container cùng network; container → Docker host; container → Internet; một Docker host → host khác.
- **Quyền hợp lệ:** service nào cần gọi cổng nào và theo giao thức gì.
- **Khả năng bị lạm dụng:** SSRF, credential theft, lateral movement, cổng lộ ngoài ý muốn, egress tới điểm không được phép.

Cách ly chỉ có giá trị khi được gắn với **một giả định đe dọa cụ thể**. Một network tách biệt có thể giảm đường đi trực tiếp của container thông thường, nhưng không được coi là hàng rào tuyệt đối chống một đối tượng có quyền điều khiển Docker daemon hoặc kernel host.

## 2. Network namespace cách ly những thành phần nào?

Trên Linux, Docker bridge networking thông thường dùng **network namespace** để tiến trình trong mỗi container có góc nhìn riêng về:

1. Network interfaces và địa chỉ IP.
2. Bảng định tuyến (routing table).
3. Loopback (`127.0.0.1`) và các listening sockets.
4. Các cấu hình mạng gắn với namespace, với những giới hạn do kernel/runtime quản lý.

Ví dụ:

```text
Host:
  127.0.0.1:18080  -> cổng được publish trên host

Container api:
  127.0.0.1:8080   -> API trong chính api container
  eth0: <IP của api trên bridge>

Container db:
  127.0.0.1:5432   -> database trong chính db container
  eth0: <IP của db trên bridge>
```

`localhost` bên trong `api` **không tự trỏ đến** `db`, và `localhost` của host không tự là `localhost` của API. Để `api` gọi `db`, cần có đường kết nối đến endpoint của DB, ví dụ `db:5432` qua DNS trong user-defined network.

```mermaid
flowchart TB
    H["Docker host / kernel"]
    subgraph N1["Namespace container api"]
      A["eth0 + loopback + routes"]
    end
    subgraph N2["Namespace container db"]
      B["eth0 + loopback + routes"]
    end
    H --> V1["veth A"]
    H --> V2["veth B"]
    V1 --> BR["Linux bridge"]
    V2 --> BR
    BR --> A
    BR --> B
```

Đây là sơ đồ khái niệm. Tên interface, cấu hình bridge, cơ chế iptables/nftables, rootless networking hoặc VM của Docker Desktop có thể thay đổi cách thực hiện cụ thể.

### Những gì network namespace **không** tự bảo vệ

Network namespace không đồng nghĩa với một máy ảo hoàn toàn độc lập:

- Container vẫn dùng kernel của môi trường host Linux tương ứng.
- Network namespace không tự ngăn tiến trình đã có quyền hợp lệ gửi request độc hại tới service khác trong network.
- Network namespace không tự bật TLS, xác thực danh tính hoặc kiểm tra phân quyền.
- Container có đặc quyền lớn hoặc Docker socket có thể ảnh hưởng tới network topology và tài nguyên khác.
- Bind mounts/volumes và các kênh IPC khác là những đường truy cập **không thuộc phạm vi cách ly mạng**.
- Lỗ hổng kernel/runtime có thể làm suy giảm các ranh giới; phải cập nhật Engine, kernel và image theo chính sách.

**Nguyên tắc:** network namespace là một lớp nền tảng của cô lập tiến trình, không phải toàn bộ hệ thống bảo mật.

## 3. Mức cô lập giữa các Docker bridge networks

Một Docker Engine Linux thường có default network tên `bridge`. Docker còn cho phép tạo các **user-defined bridge networks** riêng:

```bash
docker network create front-net
docker network create data-net
```

Hai mạng này có endpoint, DNS scope và cơ chế chuyển tiếp riêng. Theo cấu hình Docker bridge thông thường, container **chỉ tham gia `front-net`** không tự truy cập trực tiếp địa chỉ container **chỉ tham gia `data-net`**.

```mermaid
flowchart LR
    USER["Client"] --> PROXY["Reverse proxy"]
    subgraph FRONT["front-net"]
       PROXY --> API["API"]
    end
    subgraph DATA["data-net"]
       API --> DB["Database"]
    end
    OTHER["Container lạ chỉ ở front-net"] -. "Không tự nối trực tiếp data-net" .-> DB
```

Tuy nhiên, sự tách biệt này là **điều kiện giảm khả năng kết nối**, chưa phải bằng chứng không có bất kỳ đường đi nào. Cần chú ý:

- Một container attach **cả hai mạng** có thể chủ động giao tiếp với endpoints thuộc hai mạng; nó cũng có thể bị lợi dụng làm trung gian.
- Một service có **host published port** có thể được truy cập qua đường host nếu routing và firewall cho phép, dù hai container không cùng user-defined bridge.
- Host có quyền quản trị có thể quan sát hoặc thay đổi network topology và firewall.
- Các cấu hình routing trực tiếp, gateway mode, ip forwarding hoặc network driver tùy chỉnh có thể tạo thêm đường đi.
- DNS tên container trên user-defined network là thuận tiện cho khám phá dịch vụ, **không phải cơ chế xác thực**.

### Default bridge và user-defined bridge

| Đặc điểm | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Tồn tại | Engine Linux thường tạo sẵn | Tạo thủ công hoặc Compose |
| Phân vùng workload | Nhiều container dùng chung nếu không chỉ định network | Có thể tách ứng dụng hoặc trust zone rõ ràng |
| DNS tên container tự động | Không có mô hình name resolution như user-defined bridge; legacy `--link` không nên dùng | Có embedded DNS để phân giải tên/alias theo mạng |
| Cách ly ứng dụng | Phụ thuộc việc container cùng/khác mạng | Tách mạng theo chức năng có thể giảm reachability |
| Tự có network-level authentication | Không | Không |
| Tự bảo vệ chống Docker administrator/host compromise | Không | Không |

Đặt API, database và công cụ bảo trì cùng **một** user-defined bridge đơn giản là cho phép chúng tìm nhau bằng DNS dễ hơn. Nó không tạo quy tắc “chỉ API được gọi DB”, trừ khi kết hợp phân tách kết nối hoặc firewall/policy bổ sung.

## 4. Ở cùng mạng: không publish port vẫn có thể bị gọi

Một trong những sai lầm phổ biến nhất là hiểu `ports:` như nút bật/tắt mọi giao tiếp tới container.

Giả sử:

```yaml
services:
  api:
    image: example/api:1.0
    networks:
      - app-net
  db:
    image: example/db:1.0
    networks:
      - app-net

networks:
  app-net:
```

Đây là **mẫu minh họa topology**, hai image `example/...` không phải artifact được đảm bảo tồn tại. Nếu DB thực sự lắng nghe trên port 5432 và API thuộc cùng network, API thường có thể gọi `db:5432` dù service `db` không có `ports:` hoặc `expose:`.

| Thành phần | Vai trò |
| --- | --- |
| Port listener `0.0.0.0:5432` bên trong DB | Tiến trình DB đang nhận kết nối từ các giao diện phù hợp trong network namespace |
| DNS name `db` | Tên endpoint để các container cùng network phân giải |
| `expose: ["5432"]` | Metadata/documentation về cổng, **không** phải ACL từ chối cổng khác |
| `ports: ["15432:5432"]` | Publish cổng DB qua địa chỉ/cổng host, tăng thêm đường vào |
| Không có `ports:` | Không publish qua host bằng cơ chế này, **không** cấm container cùng network |
| Authentication và role permissions | Kiểm soát ai có thể truy cập DB và thao tác gì |

Vì vậy, một container chỉ cần attach cùng network, có route tới DB và được DB cho phép về mặt TCP đã có thể **thử** kết nối. Khả năng kết nối không đảm bảo nó đăng nhập thành công nếu DB áp dụng xác thực đúng.

**Đặc biệt:** không được coi `EXPOSE`, Compose `expose` hoặc thiếu `ports` là chính sách bảo mật. Chúng không thay thế database credentials, TLS, role-based access control, audit hoặc secret rotation.

## 5. Publish port tạo thêm ranh giới ingress cần kiểm soát

Với bridge networking, publish port là cách phổ biến để bên ngoài network container truy cập service qua Docker host:

```bash
docker run -d \
  --name web-demo \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

Cổng `80` là cổng bên trong container; `18080` là cổng host; `127.0.0.1` là địa chỉ host mà Docker được yêu cầu lắng nghe trong cấu hình tương ứng.

So sánh:

```bash
-p 127.0.0.1:18080:80
-p 18080:80
-p 0.0.0.0:18080:80
```

Thông thường, bỏ host IP có thể khiến cổng publish trên nhiều interfaces hơn chỉ loopback, tùy Engine/network config và IPv4/IPv6. Điều đó có thể mở đường từ LAN/Internet nếu router, host firewall và cloud security group cho phép.

| Cấu hình | Phạm vi mong đợi | Điều phải kiểm tra |
| --- | --- | --- |
| Bind host `127.0.0.1` | Dùng cho truy cập local trên Docker host | Version Engine, Desktop/VM forwarding, routing và khả năng truy cập ngoài thực tế |
| Bind `0.0.0.0` hoặc bỏ host IP | Có thể lắng nghe trên nhiều interfaces | Firewall, cloud SG, proxy, IPv6 và phạm vi public |
| Chỉ khai báo `EXPOSE 80` | Metadata image, không publish host port | Không được xem như công bố cổng hoặc ACL |
| Không khai báo `ports:` | Không có host mapping do service đó tạo | Container cùng network vẫn có thể truy cập cổng nội bộ |

**Lưu ý bảo mật:** một cấu hình được dự định chỉ local nên được xác minh từ vị trí mạng phù hợp và với phiên bản Docker Engine thực tế. Một số cơ chế forwarding, direct routing và hành vi lịch sử có thể khiến suy luận đơn giản từ chuỗi `127.0.0.1` không đủ trong mọi điều kiện.

### Publish port và firewall host

Docker có thể tạo quy tắc NAT/filtering qua iptables, ip6tables hoặc nftables backend tùy bản phát hành và cấu hình. Trên Linux, Docker thường có các chains riêng cho lưu lượng published port; các quy tắc quản lý thủ công ở host có thể tương tác không như dự kiến.

Đừng mặc định rằng chỉ cấu hình `ufw` hoặc một danh sách cổng của hệ điều hành đã bao quát mọi đường publish do Docker tạo. Cần **kiểm tra kết nối từ bên ngoài**, đọc tài liệu firewall của phiên bản Engine đang dùng và đưa các quy tắc vào hệ thống quản lý cấu hình phù hợp.

Nếu tổ chức áp dụng chính sách mạng ở host, nên thiết kế kiểm soát ở vị trí Docker hỗ trợ, chẳng hạn `DOCKER-USER` với backend iptables thích hợp hoặc cơ chế tương đương trong backend đang chạy. Tránh chỉnh những chains do Docker quản lý trực tiếp khi chưa hiểu hệ quả đến NAT, routing và container traffic.

## 6. `--internal` hạn chế điều gì, không thay thế điều gì?

User-defined network có thể được tạo ở chế độ **internal**:

```bash
docker network create --internal isolated-data
```

Trong một bridge network được cấu hình internal thông dụng, Docker hướng tới **hạn chế kết nối từ network đó ra các mạng bên ngoài**. Tùy driver/gateway mode, các route hoặc quy tắc firewall liên quan được thay đổi để đạt mức cô lập mong muốn.

```text
Container A ---- internal network ---- Container B
       |
       +--- không mặc nhiên có đường egress ra Internet từ mạng này
```

Tuy nhiên:

1. Các container **cùng internal network** vẫn thường liên lạc được với nhau.
2. `--internal` **không bật xác thực** cho API hoặc DB.
3. Nếu một container đồng thời attach vào **mạng khác có egress**, nó có thể vẫn ra ngoài qua mạng đó.
4. Một process có quyền quản trị Docker/host có thể thay đổi network attachment.
5. Đường kết nối host, các network gateway modes và platform khác nhau cần được **kiểm thử thực tế**, không suy luận đây là air gap tuyệt đối.

### Cô lập một thành phần không có nghĩa toàn bộ ứng dụng không có egress

Ví dụ API attach cả `edge-net` và `data-net`, trong đó `data-net` là internal. API vẫn có thể ra ngoài qua `edge-net` nếu mạng đó có đường egress; DB chỉ attach `data-net` thì bị giới hạn hơn.

Điều này có thể hợp lý về kiến trúc, nhưng không được mô tả là “cả hệ thống đã chặn Internet” chỉ vì một mạng được đặt `internal: true`.

**Muốn kiểm soát egress theo đích, cổng, giao thức hoặc danh tính**, cần thêm firewall/network policy, proxy có kiểm soát, dịch vụ egress gateway hoặc cơ chế phù hợp với nền tảng. Network `internal` không phải danh sách ACL theo tên miền và không tự chặn mọi luồng application-level SSRF khi tồn tại những đường ra khác.

## 7. Chế độ `bridge`, `host`, `none`, `overlay`, `macvlan` và `ipvlan`

Không nên áp dụng một mô hình đe dọa duy nhất cho mọi network driver.

| Network mode/driver | Phạm vi và đặc điểm | Rủi ro/kiểm soát bổ sung |
| --- | --- | --- |
| **`bridge`** | Network namespace riêng, các endpoint cùng bridge kết nối theo routing và policy | Same-network reachability, published ports, gateway/NAT, firewall |
| **`host`** | Dùng network namespace của host ở môi trường được hỗ trợ | Mất lớp cô lập network namespace giữa host và container; va chạm cổng; phải harden host |
| **`none`** | Không attach mạng ngoài theo cấu hình thông dụng; có loopback | Không thay thế cô lập filesystem, kernel, UID hoặc process |
| **`overlay`** | Kết nối endpoints giữa Docker Swarm nodes | Control-plane trust, data-plane policy, encryption khi yêu cầu, cluster topology |
| **`macvlan`** | Endpoint container xuất hiện gần như thiết bị riêng trên mạng vật lý | Kiểm soát LAN/switch, VLAN, host reachability, policy ngoài Docker |
| **`ipvlan`** | Kết nối theo các chế độ ipvlan Layer 2/Layer 3 | Routing, IPAM, firewall và quy tắc mạng thực |
| **Rootless / Docker Desktop variants** | Có thể dùng user-mode networking hoặc Linux VM | Hành vi publish, bridge và host interfaces cần kiểm tra thực tế |

### Host network không phải cách sửa mọi lỗi kết nối

```bash
docker run --rm --network host alpine:3.21 \
  sh -c 'echo "host networking requested"'
```

Lệnh này chỉ minh họa lựa chọn mode; trên Linux host networking, container có thể dùng sockets/interfaces của host. Khi dùng host mode, cờ publish `-p` không mang ý nghĩa mapping như bridge và có thể bị bỏ qua/cảnh báo.

Vì thay đổi ranh giới mạng, **không nên bật `--network host`** chỉ vì một kết nối tới `localhost` thất bại. Hãy xác định vấn đề DNS, cổng, listener, firewall hoặc địa chỉ host trước.

### `--network none` có bảo vệ tất cả không?

```bash
docker run --rm --network none alpine:3.21 \
  sh -c 'echo "no external Docker network attached"'
```

Chế độ `none` thường không cấp interface cho giao tiếp bên ngoài qua mạng Docker, nhưng process vẫn có khả năng thao tác với dữ liệu, mount, syscalls hoặc runtime theo quyền của nó. Một image độc hại cũng có thể gây hại qua các đường không thuộc network namespace nếu được trao đặc quyền không phù hợp.

### Overlay/Swarm và mã hóa

Các luồng giữa Swarm nodes cần được bảo vệ bằng cấu hình cluster, quyền join, TLS/control-plane và quy định bảo mật mạng. Việc một overlay network tồn tại **không đồng nghĩa mọi packet dữ liệu ứng dụng đều được mã hóa mặc định** theo yêu cầu của tổ chức. Phải xác minh tính năng data-plane encryption đang thực sự bật và phù hợp chính sách.

## 8. DNS service discovery không phải hệ thống danh tính

Trong user-defined Docker network, embedded DNS giúp các container phân giải tên hoặc network alias, ví dụ `db` thành IP endpoint của database.

```text
api container
  |
  +-- DNS: db -> địa chỉ endpoint trên network chung
  |
  +-- TCP đến db:5432
```

DNS giải quyết câu hỏi **đi đâu**, không trả lời **bên kia là ai và có được tin cậy không**.

### Các giới hạn cần hiểu

- Alias/tên có **phạm vi network** và phụ thuộc endpoint attachment.
- Tên DNS không đảm bảo service đã healthy hoặc sẵn sàng nhận TCP.
- Container recreate có thể đổi IP; client cần reconnect và xử lý DNS/caching phù hợp.
- Một network alias có thể tham chiếu nhiều endpoint hoặc bị dùng trong những cấu hình không như mong đợi.
- Nếu service bị chiếm quyền, DNS vẫn có thể phân giải đúng tới service đã bị chiếm.
- Một endpoint cùng mạng có thể dò các cổng lắng nghe mà network topology cho phép; tên DNS không phải một cơ chế ẩn cổng.

**Kiểm soát bổ sung:** TLS/mTLS theo yêu cầu, xác minh certificate identity/hostname, authentication bằng token/workload identity, authorization ở service/database, secret rotation, network allowlist và logging/audit.

### Khi nào nên dùng mTLS?

mTLS giúp hai đầu giao tiếp xác thực lẫn nhau bằng chứng chỉ trong một mô hình tin cậy phù hợp. Nó có thể hữu ích với service-to-service nhạy cảm, nhưng yêu cầu cấp phát/rotate certificate, CA trust, policy mapping identity → quyền và kế hoạch xử lý hết hạn. Không coi “bật TLS” là đủ nếu client bỏ qua certificate verification hoặc chia sẻ cùng một credential cho mọi service.

## 9. Lateral movement: khi một container hợp lệ bị chiếm quyền

Ví dụ hệ thống:

```text
Browser --HTTPS--> reverse-proxy --HTTP/TLS--> api --DB protocol--> db
```

Một container `api` bị khai thác lỗ hổng application-level (ví dụ command injection) có thể:

1. Gửi request qua những kết nối mà chính `api` vốn được phép thực hiện.
2. Thử truy cập những service khác **trên cùng Docker networks** mà API có route tới.
3. Sử dụng credential của API nếu credential bị lộ qua filesystem, env, log hoặc runtime.
4. Gửi dữ liệu ra ngoài nếu container có egress không bị kiểm soát.
5. Lợi dụng host mounts, Docker socket hoặc đặc quyền nếu workload được cấp quá rộng.

Vì vậy, đưa database vào một internal network chỉ giảm một phần khả năng kết nối của các container khác. Nếu `api` cần nói chuyện với `db`, **đường từ API tới DB vẫn tồn tại**; database vẫn cần authentication, role hạn chế, truy vấn an toàn và audit.

### Mô hình phòng vệ nhiều lớp

```mermaid
flowchart TD
    EXT["Internet / người dùng"] --> ING["Firewall / reverse proxy / TLS"]
    ING --> APP["API - least privilege"]
    APP -->|"Đường được phép tới DB"| DB["DB - auth + roles + audit"]
    APP --> EGRESS["Egress policy / proxy"]
    EGRESS --> OUT["External services được phép"]
    APP -. "Không cấp mount socket Docker" .-> HOST["Docker Engine / Host"]
```

Không có lớp duy nhất nào trong sơ đồ bảo đảm hệ thống an toàn tuyệt đối. Một reverse proxy có thể kiểm soát ingress; phân tách network giảm reachability; authorization hạn chế quyền trên dữ liệu; egress policy giảm đường thoát dữ liệu; runtime hardening giảm khả năng leo thang đặc quyền.

## 10. Ranh giới Docker daemon và đặc quyền container

Cách ly mạng thường bị hiểu quá mức khi container đã được cấp quyền vượt ra ngoài phạm vi ứng dụng.

### Docker socket là ranh giới cực kỳ quan trọng

Ví dụ mount thường nguy hiểm:

```text
/var/run/docker.sock:/var/run/docker.sock
```

Một container có khả năng truy cập Docker API với quyền cao có thể yêu cầu Engine tạo container/mount/network khác hoặc quản lý tài nguyên ngoài phạm vi ứng dụng. **Không mount Docker socket vào container không tin cậy chỉ để chạy một lệnh kiểm tra mạng.**

Nếu hệ thống cần automation quản lý Docker, dùng mô hình quyền/API trung gian được kiểm soát, phân tách runner và audit các thao tác nhạy cảm.

### Capabilities và đặc quyền mạng

Một số Linux capabilities ảnh hưởng tới networking:

- `CAP_NET_ADMIN`: có thể cho phép thay đổi nhiều cấu hình mạng trong phạm vi thích hợp (interfaces, routes, firewall...) nếu kernel/runtime cho phép.
- `CAP_NET_RAW`: liên quan tới một số loại raw/packet sockets và khả năng tương tác thấp tầng.
- `--privileged`: mở rộng mạnh đặc quyền và khả năng tiếp cận host; không phải bước khắc phục DNS/port thông thường.

Không tự cấp `NET_ADMIN`, `NET_RAW` hoặc `--privileged` để “sửa mạng” khi chỉ cần HTTP client. Mặc định Linux Docker thường cấp một tập capabilities có giới hạn, nhưng tập cụ thể phụ thuộc runtime/Engine và chính sách.

Nếu ứng dụng không cần raw sockets, có thể cân nhắc hạn chế capabilities phù hợp. Việc giảm `NET_RAW` có thể ảnh hưởng một số tiện ích chẩn đoán như `ping`; cần kiểm thử chức năng trước khi áp dụng.

### Rootless, user namespace và seccomp

Rootless Docker, user namespace remapping, seccomp/AppArmor/SELinux và nguyên tắc chạy user không root giúp giảm một số ảnh hưởng khi workload bị chiếm quyền. Chúng **không phải** cơ chế ngăn tất cả kết nối mạng, và không thay thế network segmentation.

Đồng thời, cấu hình rootless có thể thay đổi cách publish port, địa chỉ host và network forwarding hoạt động. Hãy xác minh trên đúng môi trường thay vì sao chép sơ đồ Linux bridge thông thường sang mọi nền tảng.

## 11. Thiết kế Compose phân tách ingress, API và dữ liệu

Một topology có ích cho hệ thống nhiều service:

```text
Client
  |
  v
gateway ---- edge-net ---- api
                           |
                           | data-net (internal)
                           v
                       private-service
```

Compose minh họa:

```yaml
services:
  gateway:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18086:80"
    networks:
      - edge

  api:
    image: nginx:alpine
    networks:
      - edge
      - data

  private-service:
    image: nginx:alpine
    networks:
      - data

networks:
  edge: {}
  data:
    internal: true
```

**Đây là topology lab với các Nginx containers**, không phải reverse proxy thực tế: Nginx `gateway` mặc định chỉ phục vụ trang mặc định và **chưa được cấu hình proxy_pass đến `api`**. Dùng image `nginx:alpine` để quan sát network bằng DNS/TCP mà không cần database thật hoặc credential.

Ý nghĩa của cấu hình:

- `gateway` chỉ tham gia `edge` và có host port được publish trên loopback.
- `api` tham gia `edge` **và** `data`, nên có khả năng kết nối tới những service ở hai mạng khi chúng lắng nghe.
- `private-service` chỉ ở `data`, không publish host port qua Compose.
- `data.internal: true` hướng tới hạn chế kết nối ra mạng ngoài từ các endpoint chỉ dùng `data`.
- `private-service` **vẫn cần authentication/authorization** nếu được thay bằng DB hoặc API nhạy cảm; một container trên `data` có thể thử kết nối tới nó.

### Vì sao `api` vẫn cần kiểm soát egress?

`api` có thêm `edge` network. Do đó đặt `data.internal: true` không đồng nghĩa chặn mọi outbound từ API. Muốn chỉ cho phép API kết nối tới vài external services, cần một cơ chế egress enforcement riêng, phụ thuộc hạ tầng.

### Triển khai thật cần thêm gì?

- Reverse proxy config, HTTPS termination hoặc end-to-end TLS đúng policy.
- Healthchecks và readiness, retries, giới hạn timeout, connection pool.
- Authentication và least-privilege credentials giữa API–DB.
- Secrets management và role permissions.
- Network logging/flow visibility và intrusion detection thích hợp.
- Giới hạn CPU/RAM, cgroup, non-root, capabilities, readonly filesystem khi phù hợp.
- Backup/restore cho named volumes/database, không nhầm network isolation với độ bền dữ liệu.
- Image digest pinning, vulnerability scanning, SBOM và provenance theo chính sách.

## 12. Thực hành A: kiểm chứng hai mạng riêng không tự nhìn thấy nhau

Lab sau tạo **hai user-defined networks riêng**, hai Nginx containers và một client Alpine. Mục tiêu là quan sát DNS/reachability trước và sau khi client được attach thêm network, qua đó thấy rõ **network membership là một quyền kết nối**.

**Điều kiện:** Docker Engine/Docker Desktop chạy Linux containers, CLI có quyền tạo network/container, được phép tải `nginx:alpine`, `alpine:3.21`. Chỉ chạy trên host thử nghiệm. Nếu các tên bên dưới đã tồn tại, chọn tên khác; không thao tác trên tài nguyên của workload khác.

### Bước 1 — Tạo hai networks

```bash
docker network create sec-study-front
docker network create sec-study-data

docker network inspect sec-study-front
docker network inspect sec-study-data
```

Trên Linux Engine thông thường, mạng được tạo bằng driver bridge mặc định. Hãy quan sát trường `Driver`, subnet và options thay vì giả định.

### Bước 2 — Tạo hai service ở hai network tách biệt

```bash
docker run -d \
  --name sec-study-web \
  --network sec-study-front \
  nginx:alpine

docker run -d \
  --name sec-study-private \
  --network sec-study-data \
  nginx:alpine
```

Cả hai service lắng nghe HTTP port 80 nhưng **không publish ra host**. Nginx chỉ làm dịch vụ mẫu để quan sát network; trong production, service `private` có thể là DB hoặc API nội bộ.

### Bước 3 — Kiểm tra kết nối hợp lệ trong từng network

Từ một container tạm ở `sec-study-front`:

```bash
docker run --rm \
  --network sec-study-front \
  alpine:3.21 \
  wget -qO- http://sec-study-web:80/
```

Nếu network và Nginx sẵn sàng, lệnh in HTML mặc định của Nginx. Nó không cần cờ `-p`.

Tương tự, từ `sec-study-data`:

```bash
docker run --rm \
  --network sec-study-data \
  alpine:3.21 \
  wget -qO- http://sec-study-private:80/
```

Lệnh được kỳ vọng thành công. **Network riêng không tự chặn các thành viên của chính nó**.

### Bước 4 — Thử từ network khác

```bash
docker run --rm \
  --network sec-study-front \
  alpine:3.21 \
  wget -T 5 -qO- http://sec-study-private:80/
```

Trong cấu hình mạng mặc định của bài tập, tên `sec-study-private` thường **không được phân giải trong `sec-study-front`**, vì endpoint đó chỉ thuộc `sec-study-data`. Lệnh dự kiến thất bại; thông báo cụ thể phụ thuộc `wget` và DNS.

**Phân biệt kết luận:** thất bại do DNS tên không xuất hiện trong network chưa tự chứng minh mọi kết nối qua IP/host hoặc direct routing đều bị chặn. Muốn đánh giá isolation, còn phải kiểm tra firewall/routing, published ports và network driver.

### Bước 5 — Tạo client chạy lâu và cấp thêm network membership

```bash
docker run -d \
  --name sec-study-client \
  --network sec-study-front \
  alpine:3.21 \
  sleep 3600
```

Trước khi attach thêm network:

```bash
docker exec sec-study-client \
  wget -T 5 -qO- http://sec-study-private:80/
```

Dự kiến thất bại theo mô hình mặc định. Sau đó:

```bash
docker network connect sec-study-data sec-study-client

docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' \
  sec-study-client
```

Client bây giờ tham gia cả hai networks. Thử lại:

```bash
docker exec sec-study-client \
  wget -T 5 -qO- http://sec-study-private:80/
```

Dự kiến nhận HTML từ Nginx. Không hề publish host port hoặc sửa Nginx; chỉ thay đổi **tư cách thành viên network**.

### Diễn giải bảo mật

Thí nghiệm chứng minh hai điều:

1. Phân tách network giúp giảm đường kết nối và phạm vi DNS của các container thông thường.
2. Nếu một container được phép tham gia thêm mạng chứa service nhạy cảm, **đường kết nối tới service đó có thể mở ra**; network isolation không tự xác thực người dùng hoặc request.

Vì vậy một API attach nhiều mạng cần least privilege, authentication và kiểm soát lateral movement. Không cho ứng dụng không tin cậy truy cập Docker socket để tự gắn thêm networks.

### Bước 6 — Dọn đúng tài nguyên thử nghiệm

```bash
docker stop sec-study-client sec-study-web sec-study-private
docker rm sec-study-client sec-study-web sec-study-private
docker network rm sec-study-front sec-study-data
```

Chỉ xóa đối tượng được tạo bởi lab. Nếu `network rm` báo còn endpoint, hãy inspect để tìm container liên quan; không dùng `docker network prune` tùy tiện trên host dùng chung.

## 13. Thực hành B: đối chiếu nội bộ với published port của host

Bài này dùng một Nginx đơn giản và một cổng loopback của host để làm rõ việc **không publish port** khác với **không được kết nối nội bộ**.

### Bước 1 — Tạo network thử nghiệm

```bash
docker network create sec-port-net
```

### Bước 2 — Chạy service nội bộ không publish port

```bash
docker run -d \
  --name sec-port-internal \
  --network sec-port-net \
  nginx:alpine
```

Gọi từ container cùng network:

```bash
docker run --rm \
  --network sec-port-net \
  alpine:3.21 \
  wget -qO- http://sec-port-internal:80/
```

Dự kiến thành công dù service không có published port. Nếu không thành công, kiểm tra DNS, network attachment, cổng listener và log thay vì vội thêm `-p`.

### Bước 3 — Chạy service có published port loopback

```bash
docker run -d \
  --name sec-port-exposed \
  --network sec-port-net \
  -p 127.0.0.1:18087:80 \
  nginx:alpine
```

Kiểm tra:

```bash
docker port sec-port-exposed
docker container inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  sec-port-exposed
```

Trong cấu hình thông dụng, host bind address là `127.0.0.1`, host port `18087`, container port `80/tcp`.

Từ **chính host chạy Docker Engine** (hoặc cơ chế forwarding Docker Desktop được hỗ trợ):

```bash
curl --fail --show-error http://127.0.0.1:18087/
```

Nếu Docker CLI đang kết nối remote daemon, loopback của laptop không phải loopback của daemon host; cần kiểm tra từ đúng host hoặc thông qua một đường truy cập an toàn được phê duyệt.

### Bước 4 — So sánh với kết nối cùng Docker network

```bash
docker run --rm \
  --network sec-port-net \
  alpine:3.21 \
  wget -qO- http://sec-port-exposed:80/
```

Container cùng network dùng **container port 80**, không phải host port 18087. Nó có thể gọi service trong khi không có quyền truy cập host loopback.

**Kết luận:** `-p` thêm một đường truy cập từ phía host, chứ không phải “cho phép các container cùng network nói chuyện lần đầu”. Khi bảo vệ service nội bộ, chỉ bỏ `ports` là chưa đủ; phải kiểm soát cả membership và application credentials.

### Bước 5 — Dọn

```bash
docker stop sec-port-internal sec-port-exposed
docker rm sec-port-internal sec-port-exposed
docker network rm sec-port-net
```

Không dùng cổng 18087 nếu đang bị một workload khác sử dụng. Không tự mở cổng ra tất cả interfaces để “thử nhanh” trên host công khai.

## 14. Thực hành C: kiểm tra `internal` network và giới hạn của phép thử

Có thể tạo một internal network để quan sát cơ chế egress isolation trong lab:

```bash
docker network create --internal sec-egress-lab

docker run -d \
  --name sec-egress-client \
  --network sec-egress-lab \
  alpine:3.21 \
  sleep 3600
```

Kiểm tra network và endpoint:

```bash
docker network inspect sec-egress-lab

docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' \
  sec-egress-client
```

Thử outbound tới một endpoint ngoài mạng khi chính sách môi trường cho phép:

```bash
docker exec sec-egress-client \
  wget -T 5 -qO- https://example.com/
```

Trong một internal bridge network thông dụng, request này **không được kỳ vọng có đường egress Internet**. Tuy nhiên thất bại của một lần `wget` **không tự chứng minh** chính sách đã đúng: có thể do DNS, proxy, CA certificate, server bên ngoài hoặc môi trường lab vốn không có Internet.

### Cách kiểm chứng phù hợp hơn

1. Quan sát network options và routing của Engine/container.
2. Có một đối chứng: container thử nghiệm ở network thông thường gọi cùng endpoint, với cùng thời điểm/chính sách.
3. Ghi nhận lỗi ở lớp DNS, route, TCP hay TLS.
4. Kiểm tra các nguồn đi vòng: container có attach network khác không, có host networking, proxy hoặc published port không.
5. Nếu môi trường cần bảo đảm egress theo policy, kiểm tra từ một điểm quan sát mạng bên ngoài thay vì chỉ dựa vào log ứng dụng.

Thêm `sec-egress-client` vào một mạng có outbound có thể khiến nó truy cập Internet qua mạng mới; khi ấy **không thể coi `--internal` của mạng cũ là chính sách egress toàn container**.

Dọn đúng đối tượng lab:

```bash
docker stop sec-egress-client
docker rm sec-egress-client
docker network rm sec-egress-lab
```

## 15. Các kiểm soát bổ sung cần đi kèm network isolation

| Kiểm soát | Rủi ro xử lý | Điều cần xác minh |
| --- | --- | --- |
| **Network segmentation** | Lateral movement giữa service không liên quan | Container chỉ attach mạng thực sự cần |
| **Ingress allowlist/firewall** | Cổng không chủ ý lộ ra LAN/Internet | Địa chỉ bind, host/cloud firewall, proxy, IPv6 |
| **Egress restrictions** | SSRF, rò rỉ dữ liệu, kết nối tới đích không được phép | Firewall/proxy/policy theo đích và workload |
| **Service authentication** | Container cùng network giả làm client được phép | Workload identity, token/certificate hợp lệ |
| **Authorization** | Client hợp lệ nhưng đọc/sửa dữ liệu vượt quyền | DB roles, API scopes, object-level checks |
| **TLS/mTLS và certificate validation** | Nghe lén, giả mạo hoặc sửa đổi giao tiếp | CA, hostname identity, certificate rotation |
| **Secrets management** | Credentials lộ qua image, env/log/mount | Quyền truy cập, rotation, tránh hardcode |
| **Least privilege runtime** | Leo thang đặc quyền sau khi container bị chiếm | Non-root, capability drops, seccomp/LSM, read-only rootfs |
| **Docker API protection** | Tự thay network/mount/container trên host | Không mount socket tùy tiện, giới hạn quyền daemon |
| **Image and host patching** | Khai thác lỗ hổng OS, runtime, native libraries | Digest, scan, SBOM, provenance, patch cadence |
| **Telemetry, audit, alerts** | Không phát hiện truy cập trái phép hoặc thay network | Log app/proxy, network events, audit trail |
| **Availability controls** | DoS qua connections/bandwidth/resources | Rate limits, timeouts, connection pool, cgroup limits |
| **Data protection** | Rò rỉ dữ liệu qua volume/bind mount dù network riêng | ACL, encryption, backups, mount scope |
| **Regression tests** | Cấu hình mạng trôi khi redeploy | Kiểm tra end-to-end reachability và deny cases |

### Ví dụ về nguyên tắc “chỉ đúng dịch vụ được phép”

Một chính sách mong muốn:

```text
Internet -> gateway:443
gateway  -> api:8080
api      -> db:5432
db       -> Không có outbound không cần thiết
```

Docker Compose networks giúp **định hình** các đường kết nối. Tuy nhiên, để thực thi chặt chẽ chính sách “gateway chỉ được tới api:8080, không được tới cổng khác của api”, có thể cần firewall/network policy theo port và source, hoặc kiểm soát ở service. Đặt `gateway` và `api` trong cùng network không tự tạo ACL ở mức service-to-service.

Tương tự, không phải mọi kết nối từ Internet đều đi qua published port của chính service. Những đường khác như load balancer, proxy, direct routing và host-level forwarding cần được đưa vào threat model.

## 16. Bảo vệ ingress: chỉ publish những điểm cần thiết

Một cấu hình triển khai có thể dùng reverse proxy được publish, còn API/database là service nội bộ:

```text
External client
    |
    | HTTPS / authentication / rate limit
    v
Reverse proxy (published :443)
    |
    v
API (private endpoint)
    |
    v
Database (separate data network)
```

Các kiểm soát nên đánh giá:

1. Host bind address và published port đúng ý định.
2. Host firewall và cloud security groups cùng cho phép đúng nguồn/cổng.
3. TLS termination và chứng chỉ được quản lý; nếu cần end-to-end TLS, bảo vệ cả hop nội bộ.
4. Authentication/authorization ở API, không chỉ ở proxy.
5. Thời gian timeout, max request size, connection limits và rate limiting để chống lạm dụng.
6. Không public admin/debug endpoints, database hoặc Docker daemon API.
7. Xác nhận IPv4 **và IPv6** nếu hệ thống hỗ trợ cả hai.
8. Quan sát từ **nguồn bên ngoài host**, không chỉ `curl localhost`, để kiểm tra bề mặt truy cập thực tế.

**Không nên** dùng `-p 0.0.0.0:5432:5432` chỉ để một developer kết nối DB nếu có thể dùng SSH tunnel, VPN, access proxy hoặc thao tác quản trị được kiểm soát tốt hơn.

## 17. Bảo vệ egress: khác với ẩn cổng inbound

Một container không publish cổng vẫn có thể chủ động gửi request ra ngoài theo đường mạng cho phép. Điều này tạo rủi ro khi ứng dụng có SSRF, dependency gửi telemetry không mong muốn hoặc mã độc cố gắng rò rỉ dữ liệu.

### Tại sao chỉ `internal` không đủ?

- API cần gọi external payment provider có thể có một mạng có Internet.
- Egress có thể đi qua HTTP proxy, NAT, gateway hoặc host.
- DNS resolution và kết nối tới IP là hai bước khác nhau; lọc DNS đơn lẻ không tự giới hạn mọi IP.
- Workload multi-homed có thể sử dụng mạng khác không bị đánh dấu internal.
- Rootless/VM/network drivers có cách xử lý route và firewall khác nhau.

### Các lựa chọn thực thi

- **Host/cluster firewall policy** giới hạn egress theo source, destination, protocol và port.
- **Controlled egress proxy/gateway** cho những dịch vụ cần ra Internet, với xác thực và log.
- **DNS policy kết hợp enforcement khác** khi cần cho phép danh sách domain; riêng DNS không đủ chống mọi đường kết nối trực tiếp bằng IP.
- **Application allowlist** cho URL/host được phép, xử lý redirect và resolve lại DNS an toàn để giảm nguy cơ SSRF.
- **Network separation** sao cho service không cần Internet không có egress path tương ứng.
- **Secrets least privilege** để hạn chế thiệt hại nếu dữ liệu bị gửi ra ngoài.

Khi triển khai, không tắt toàn bộ egress trước khi kiểm tra nhu cầu DNS, NTP, certificate validation, dependency downloads hoặc cloud service endpoints. Hãy xây ma trận luồng thực, kiểm tra deny/allow và giám sát những ngoại lệ.

## 18. Chẩn đoán khi tưởng đã “cách ly” nhưng vẫn thấy kết nối

### Bộ lệnh quan sát cơ bản

```bash
docker context show
docker version
docker ps -a

docker network ls
docker network inspect NETWORK_NAME

docker container inspect --format \
  '{{.HostConfig.NetworkMode}}' CONTAINER_NAME

docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' CONTAINER_NAME

docker container inspect --format \
  '{{json .NetworkSettings.Ports}}' CONTAINER_NAME

docker port CONTAINER_NAME
docker logs CONTAINER_NAME
```

Thay `NETWORK_NAME`, `CONTAINER_NAME` bằng đối tượng thật; các lệnh chỉ đọc phù hợp để xác minh network mode, membership và published ports. Lưu ý Docker context có thể trỏ tới daemon từ xa; firewall và cổng host thuộc máy chạy Engine.

### Những câu hỏi cần trả lời theo thứ tự

1. **Nguồn gọi là ai?** Container, Docker host, LAN client hay một reverse proxy?
2. **Nguồn và đích thuộc những networks nào?** Có container attach nhiều networks không?
3. **Đường đích nào được dùng?** DNS name, container IP, host published port hay external IP?
4. **Dịch vụ lắng nghe ở cổng/giao diện nào?** `127.0.0.1`, `0.0.0.0`, IPv4/IPv6, TCP hay UDP?
5. **Các quy tắc routing, NAT, proxy, firewall nào đang áp dụng?** Tránh dựa trên chỉ một công cụ.
6. **Có authentication/authorization ở ứng dụng không?** TCP reachable chưa có nghĩa người dùng được phép.
7. **Có privileged container, host mode hoặc Docker socket mount không?** Những thứ này có thể phá vỡ kỳ vọng isolation.
8. **Điều kiện nào thay đổi khi deploy?** Compose project, network aliases, image/config, Engine version hay host policy?

### Bảng tình huống

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| DB không publish port nhưng API container vẫn gọi được | Hai service cùng Docker network | Đây là kết nối nội bộ bình thường; bật DB auth và least privilege |
| Container khác project vẫn gọi được service qua host | Service có published port hoặc routing/proxy phù hợp | Kiểm tra host bind, firewall và nguồn truy cập |
| Hai bridge networks tách biệt nhưng vẫn có lưu lượng | Multi-homed container, host published port, routing đặc thù | Inspect network attachments, port bindings và host routes |
| `internal` network nhưng API vẫn ra Internet | API attach mạng khác có egress hoặc có proxy/routing | Kiểm tra tất cả interfaces và default routes |
| Gọi tên `db` thất bại | Endpoint khác network, sai alias hoặc DNS scope | Inspect network và service DNS |
| DNS thành công nhưng TCP bị từ chối | Dịch vụ chưa listen, sai port hoặc firewall | Kiểm tra process, logs và listener |
| Chỉ host gọi được service, client ngoài không gọi được | Bind loopback, firewall, router hoặc cloud SG | Xem host IP/published port và luồng ingress |
| Client ngoài gọi được service dù tưởng chỉ nội bộ | Publish bind rộng, IPv6 hoặc direct routing/forwarding | Kiểm tra bề mặt thực từ mạng ngoài |
| Container dùng `--network host` thấy host services | Chia sẻ host network namespace | Xem lại yêu cầu mode và rủi ro |
| `--network none` vẫn đọc được dữ liệu nhạy cảm | Dữ liệu được mount vào container | Kiểm soát filesystem, quyền và secrets |
| Service được “bảo vệ bằng DNS” nhưng vẫn bị truy cập sai quyền | DNS không thực hiện authentication | Bổ sung authn/authz và audit |
| Docker Desktop cho kết quả khác Linux native | VM/user-mode networking, forwarding hoặc firewall khác | Xác minh Engine/platform và test thực |
| CI test trên daemon không mong đợi | Docker context/DOCKER_HOST/CLI override | Ghi log endpoint trước khi thao tác |
| Bỏ quyền `NET_RAW` khiến `ping` thất bại | Công cụ diagnostic cần raw sockets | Kiểm tra bằng TCP/HTTP/DNS phù hợp trước khi nới quyền |
| App bị rate-limit/OOM do request nội bộ | Không có connection/resource controls | Bổ sung timeouts, limits và observability |
| Docker container recreate làm thay đổi IP | Địa chỉ endpoint không ổn định | Dùng DNS service name và reconnect |
| Firewall rule thay đổi sau khi restart Docker | Quy tắc do Engine quản lý và host firewall chưa phối hợp | Quản lý policy nhất quán, kiểm thử khi restart/redeploy |

### Không biến debug thành một đường tấn công

Nếu image production không có shell hoặc công cụ mạng, có thể dùng một **container debug riêng trên network được phép** hoặc quan sát qua Docker inspect/logs. Không tự mount Docker socket, không dùng `--privileged` và không attach debug container vào mọi network production khi không cần.

## 19. Checklist thiết kế và kiểm thử trước production

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Các trust zones đã được xác định? | Sơ đồ Internet, gateway, API, DB, quản trị, CI |
| Container chỉ attach network cần thiết? | Compose config, `docker network inspect` |
| Có tài nguyên nào dùng default bridge chung ngoài ý muốn? | Inventory networks và container attachments |
| Các service nội bộ có published ports? | `docker port`, HostConfig.PortBindings và firewall |
| Đã kiểm tra cả IPv4/IPv6 và mọi host interface? | Reachability tests từ các mạng ngoài phù hợp |
| Tên DNS, IP và routing có ổn định qua recreate? | Test restart/recreate và service discovery |
| Internal networks thực sự giới hạn egress như dự định? | Route + deny tests, kiểm tra multi-homed service |
| Same-network service có authentication? | Test có/không có credentials, DB roles |
| Authorization có ngăn vượt quyền? | Negative tests, API scopes và data access |
| TLS/mTLS phù hợp policy? | Certificate validation, rotation và trust policy |
| Service có egress không cần thiết? | Flow inventory và firewall/proxy rules |
| Các container có quyền runtime tối thiểu? | Non-root, capability drop, seccomp/LSM |
| Có container nào mount Docker socket? | Inspect mounts, security review |
| Network modes/driver được xác minh trên host đích? | Engine version, `NetworkMode`, driver, Desktop/rootless notes |
| Có kiểm soát rate/connection/timeouts? | Load tests, resource limits, monitoring |
| Có bảo vệ dữ liệu khi network không còn là ranh giới? | Encryption, access policy, volumes và backups |
| Artifact và host được cập nhật? | Image scanning, digest/provenance, patch policy |
| Có runbook điều tra khả năng kết nối? | Lệnh inspect, luồng DNS/TCP/TLS, log/audit |
| Có kiểm thử cả allow và deny cases? | CI/network validation sau mỗi thay đổi triển khai |

**Tiêu chí đánh giá:** không chỉ xác nhận “dịch vụ hoạt động”. Cần xác nhận **dịch vụ không được phép thì không kết nối được hoặc không được cấp quyền truy cập**, và hành vi đó còn đúng sau khi recreate, rollout hoặc thay đổi host/network driver.

## 20. Câu hỏi tự kiểm tra

1. Network namespace giúp tách những thành phần mạng nào giữa các container?
2. Tại sao network namespace không tự ngăn một container gửi request không hợp lệ tới service trên cùng mạng?
3. Default `bridge` và user-defined bridge khác nhau thế nào về tổ chức workload và DNS?
4. Hai container ở hai bridge networks có tuyệt đối không thể giao tiếp qua bất kỳ đường nào không? Vì sao?
5. Một container attach cả `front-net` và `data-net` tạo ra lợi ích và rủi ro gì?
6. Vì sao database không có `ports:` vẫn có thể được API cùng network truy cập?
7. Compose `expose:` có thay thế network ACL hoặc database authentication không?
8. `-p 127.0.0.1:18080:80` và `-p 18080:80` khác nhau ở điểm nào về phạm vi ingress?
9. Tại sao phải kiểm tra Docker Engine version, IPv6 và host firewall khi đánh giá published ports?
10. Vì sao chỉ bật host firewall theo một quy tắc đơn giản có thể chưa bao quát đường đi của Docker published ports?
11. `--internal` có tự chặn Internet cho container attach hai networks không?
12. Nếu service `api` và `db` ở cùng internal network, ai cần chịu trách nhiệm xác thực request tới DB?
13. `--network host` đánh đổi điều gì về network namespace và host ports?
14. `--network none` có ngăn ứng dụng đọc bind-mounted secrets không?
15. Khác biệt bảo mật nào cần xét giữa bridge, overlay, macvlan và ipvlan?
16. Docker DNS service name bảo đảm được những gì, và không bảo đảm điều gì?
17. mTLS cung cấp điều gì ngoài reachability, và tại sao vẫn cần authorization?
18. Nếu API bị chiếm quyền, network segmentation có còn giúp giảm lateral movement không? Giới hạn ở đâu?
19. Vì sao mount Docker socket vào container làm suy yếu giả định network isolation?
20. `NET_ADMIN`, `NET_RAW` và `--privileged` liên quan đến rủi ro networking như thế nào?
21. Những kiểm soát nào cần để chỉ cho phép API gọi vài external services được phê duyệt?
22. Trong lab hai bridge networks, vì sao attach client vào network dữ liệu làm thay đổi khả năng kết nối?
23. Một lần `wget` tới Internet thất bại có đủ chứng minh egress policy hiệu lực không?
24. Nếu chỉ có kết quả `docker network inspect`, vì sao chưa thể khẳng định service không lộ ra Internet?
25. Những phép thử âm tính (negative tests) nào nên có trong CI để phát hiện lộ cổng hoặc vượt quyền?
26. Vì sao bảo mật network, bảo mật image, bảo mật host và bảo mật dữ liệu phải được thiết kế cùng nhau?

**Ghi nhớ:** Docker network namespace và bridge networks chủ yếu tạo **ranh giới về giao diện và khả năng kết nối**, không tự cung cấp **xác thực, phân quyền, mã hóa hay bảo vệ tuyệt đối trước host/daemon compromise**. Các container **cùng network** thường có thể thử liên hệ nhau trên cổng nội bộ; `ports:` tạo thêm đường ingress; `internal: true` giúp giới hạn một số đường egress nhưng không vô hiệu hóa các network attachment khác. Hãy bổ sung **network segmentation, firewall/ingress/egress policy, TLS hoặc mTLS, authentication/authorization, quản lý secrets, least-privilege runtime, kiểm soát Docker API và quan sát/audit**; cuối cùng kiểm thử cả những đường kết nối **được phép** lẫn **không được phép** trên chính hạ tầng triển khai.
