# Network driver và phạm vi sử dụng của bridge, host, none, overlay

## 1. Bối cảnh và mục tiêu bài học

Khi triển khai ứng dụng bằng Docker, việc container “đã chạy” không đồng nghĩa với “có thể kết nối được”. Một API có thể lắng nghe cổng 8080 bên trong container nhưng người dùng không truy cập được; hai container có thể cùng ở một máy nhưng không phân giải được tên nhau; hoặc dịch vụ chạy trên hai Docker host khác nhau không thể liên lạc bằng mạng bridge cục bộ. Trong những tình huống này, cần xác định **network driver**, network namespace, địa chỉ/cổng, DNS và phạm vi mạng trước khi sửa mã ứng dụng.

Docker hỗ trợ nhiều kiểu mạng; bốn driver thường gặp trong hành trình học Docker Engine và triển khai dịch vụ là:

- **bridge:** mạng riêng của các container trên **một Docker Engine**, thường thông qua Linux bridge và các quy tắc chuyển tiếp/NAT khi áp dụng.
- **host:** container dùng chung **network namespace của host** trong môi trường hỗ trợ, giảm mức cô lập mạng và không cần publish cổng theo kiểu bridge.
- **none:** container có network namespace nhưng **không được Docker cấu hình kết nối mạng thông thường**, chủ yếu còn loopback.
- **overlay:** mạng logic có thể nối container/service **trên nhiều Docker host**, điển hình là các node của một **Docker Swarm**.

Bài thuộc chương **Mạng container** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Mục tiêu của module là nắm Docker Engine, image, container, network, volume, Dockerfile, BuildKit, Compose và vận hành/bảo mật triển khai. Việc chọn network driver vì thế không chỉ là một tham số `docker run`, mà còn liên quan service discovery, quyền truy cập, tài nguyên, khả năng mở rộng và xử lý sự cố.

Sau khi học, bạn có thể:

1. Giải thích network namespace, endpoint, Docker network và cách container kết nối vào một hoặc nhiều network.
2. Chọn giữa **bridge, host, none, overlay** theo phạm vi một host/nhiều host và nhu cầu cô lập.
3. Phân biệt địa chỉ IP của container, địa chỉ host, DNS nội bộ và cổng được publish.
4. Sử dụng user-defined bridge để các container liên lạc bằng tên mà không cần publish cổng nội bộ.
5. Hiểu giới hạn của host networking, sự khác biệt với `-p` và rủi ro xung đột cổng.
6. Dùng none khi ứng dụng không cần kết nối mạng, đồng thời nhận ra giới hạn bảo mật của lựa chọn này.
7. Hiểu điều kiện của overlay/Swarm, service discovery, routing mesh và các cổng giữa node.
8. Tạo các bài lab an toàn, quan sát bằng `docker network inspect` và chẩn đoán lỗi kết nối có hệ thống.

## 2. Nền tảng: container không có một “mạng Docker” duy nhất

### 2.1 Network namespace và endpoint

Trên Linux, **network namespace** tách biệt các đối tượng như network interfaces, bảng định tuyến, địa chỉ IP và cổng TCP/UDP đang lắng nghe. Container chạy với network namespace riêng trong các kiểu mạng cô lập thông thường, nhưng kiểu `host` có thể dùng chung namespace với host.

Khi container được nối vào một Docker network, Engine/driver tạo **network endpoint** và cấu hình kết nối theo cơ chế của loại mạng. Với bridge, hình ảnh khái niệm thường là một cặp virtual Ethernet (`veth`) nối namespace container vào bridge trên host; với overlay, lưu lượng qua nhiều host còn cần cơ chế encapsulation/định tuyến của mạng overlay.

```mermaid
flowchart LR
    CLIENT["Client bên ngoài"] -->|"Host IP : published port"| HOST["Docker host"]
    HOST -->|"NAT / proxy theo cấu hình"| BR["User-defined bridge"]
    BR -->|"veth / endpoint"| API["Container API : 8080"]
    BR -->|"veth / endpoint"| DB["Container DB : 5432"]
    API -->|"DNS tên service + private port"| DB
    HOST --> ENGINE["Docker Engine quản lý network"]
```

Sơ đồ minh họa một trường hợp bridge trên Linux. Không phải mọi platform/rootless/Desktop dùng chính xác cùng datapath, bridge device, firewall backend hoặc cơ chế proxy. Điều quan trọng là nhận biết **đường đi logic**, không ghi cứng tên interface hay iptables chain từ ví dụ vào thiết kế.

### 2.2 Bốn khái niệm thường bị trộn lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Network driver** | Cơ chế kết nối và phạm vi của Docker network | `bridge`, `host`, `none`, `overlay` |
| **Network** | Tập kết nối/định tuyến do Engine quản lý | `project_backend`, `team_app_net` |
| **Container endpoint** | Điểm nối của container vào network được chọn | IP/route của container trong bridge |
| **Published port** | Ánh xạ quyền truy cập từ host tới cổng container trong chế độ hỗ trợ | `-p 127.0.0.1:18080:80` |

Không xem `EXPOSE 8080` trong Dockerfile là lệnh mở cổng ra Internet. `EXPOSE` chủ yếu khai báo cổng dự kiến trong metadata; việc publish cổng thuộc cấu hình tạo container/service, như `docker run -p` hoặc `ports:` trong Compose.

### 2.3 “localhost” là của ai?

Địa chỉ `127.0.0.1` / `localhost` luôn chỉ **loopback của network namespace nơi tiến trình đang chạy**:

- Trong container bridge: `127.0.0.1` là **container đó**, không phải host, không phải container database bên cạnh.
- Trong hai container bridge riêng: mỗi container có loopback riêng.
- Với chế độ host trên Linux: tiến trình dùng network namespace host, nên `127.0.0.1` liên hệ tới namespace host.
- Với overlay: các container ở host khác nhau vẫn có loopback riêng; gọi `localhost` không giúp truy cập service trên node khác.

Nguyên tắc chẩn đoán: muốn container A gọi container B, dùng **tên DNS/service hoặc địa chỉ phù hợp của B trên network chung**, không dùng `localhost` theo thói quen.

## 3. Ma trận so sánh bốn driver

| Tiêu chí | bridge | host | none | overlay |
| --- | --- | --- | --- | --- |
| Phạm vi chính | Một Docker Engine/host | Network namespace host | Một container bị cô lập kết nối mạng thông thường | Nhiều Docker Engine trong Swarm |
| Network namespace | Thường riêng từng container | Chia sẻ namespace host khi hỗ trợ | Riêng, không có endpoint mạng thông thường | Riêng, nối với network ảo qua nhiều host |
| IP container | Thường có IP trong subnet bridge | Không có IP bridge riêng của chế độ host | Không có IP từ network driver, chủ yếu loopback | Có IP trong mạng overlay, phụ thuộc cấu hình |
| Giao tiếp với container khác | Qua network chung; user-defined bridge có DNS tên | Qua cổng/địa chỉ host, không qua DNS bridge theo mặc định | Không có đường kết nối IP thông thường | Qua mạng overlay và cơ chế khám phá dịch vụ |
| Truy cập từ ngoài | Thường dùng `-p` / publish; hoặc định tuyến có chủ đích | Tiến trình bind trực tiếp cổng host | Không nhận lưu lượng IP ngoài qua driver này | Service có thể publish qua Swarm; tùy ingress/host mode |
| NAT / port mapping | Thường có theo cấu hình Linux bridge | `-p` không có tác dụng kiểu bridge | Không có | Overlay vận chuyển giữa nodes; publish service là cơ chế riêng |
| Mức cô lập | Cô lập mạng ở phạm vi network nhưng không thay firewall đầy đủ | Giảm cô lập mạng vì dùng chung stack host | Không có mạng IP thông thường, nhưng vẫn cần biện pháp khác | Phân tách network logic giữa services/nodes |
| Điều kiện đặc biệt | Có trên Docker Engine phổ biến | Phụ thuộc OS/backend, có giới hạn Desktop/rootless | Rất đơn giản, có trên Engine phổ biến | Swarm và kết nối node phù hợp; driver/network có giới hạn |
| Trường hợp chính | Web/API/DB trên cùng host; Compose | Workload gắn chặt stack mạng host, giám sát hoặc hiệu năng đặc thù | Batch offline, xử lý file không cần mạng | Service/task trải nhiều node trong Swarm |

Không chọn driver chỉ bằng cảm giác “cái nào nhanh hơn”. Lựa chọn phụ thuộc **khả năng kết nối bắt buộc, phạm vi hạ tầng, mô hình đe dọa, độ phức tạp và khả năng hỗ trợ của nền tảng**.

### 3.1 Cây quyết định thực dụng

```mermaid
flowchart TD
    A["Workload cần kết nối IP?"] -->|"Không"| NONE["none (khi thật sự không cần mạng)"]
    A -->|"Có"| B{"Các thành phần ở nhiều Docker hosts?"}
    B -->|"Có, dùng Swarm"| O["overlay"]
    B -->|"Không, một host"| C{"Cần dùng trực tiếp network stack host?"}
    C -->|"Có, đã đánh giá quyền/cổng"| H["host"]
    C -->|"Không"| BR["User-defined bridge"]
    B -->|"Có, không dùng Swarm"| OTHER["Xem CNI / mạng của nền tảng điều phối khác; không giả định Docker overlay tự hoạt động"]
```

Khi không có yêu cầu đặc biệt, **user-defined bridge** thường là lựa chọn khởi đầu phù hợp cho nhiều ứng dụng Docker chạy trên một host.

## 4. Bridge driver: mặc định thực dụng trên một Docker Engine

### 4.1 Cách bridge hoạt động

Trên Linux Docker Engine, bridge driver tạo một mạng bridge cục bộ để container có thể kết nối qua endpoint riêng. Container cùng user-defined bridge thường có thể trao đổi bằng cổng nội bộ của nhau, trong khi lưu lượng ra ngoài host có thể được NAT/masquerade theo cấu hình.

```bash
docker network ls
docker network create --driver bridge app-net-002
docker network inspect app-net-002
```

`docker network create` cần quyền tạo đối tượng trên Engine; dùng trong Engine thử nghiệm với tên chưa có. Docker bridge driver có **phạm vi cục bộ**, không tự mở rộng đến container trên một Engine khác chỉ vì hai host cùng subnet vật lý.

### 4.2 Default bridge và user-defined bridge khác nhau

Docker Engine thường có một network tên `bridge` được tạo sẵn. Đây là **default bridge** (legacy) và khác về khả năng sử dụng so với **user-defined bridge** do bạn tự tạo.

| Khả năng | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Chỉ định khi chạy | Mặc định trong một số cấu hình `docker run` không nêu `--network` | `--network app-net-002` |
| DNS phân giải bằng tên container | Không tự có service-name DNS theo cách user-defined bridge; các cơ chế legacy khác có giới hạn | Có phân giải tên container/alias qua embedded DNS |
| Cô lập theo ứng dụng | Nhiều container không chỉ định network có thể cùng nằm trên default bridge | Tách mạng theo project/workload |
| Tùy chỉnh subnet/bridge options | Chủ yếu cấu hình daemon cho default bridge | Tạo network riêng với IPAM/options thích hợp |
| Kết nối/ngắt khi container hoạt động | Tùy giới hạn của default network | Thường hỗ trợ `docker network connect/disconnect` theo tình huống |

**Khuyến nghị:** nếu một ứng dụng có API và database cùng trên một host, tạo **user-defined bridge** hoặc dùng mạng mặc định do Compose tạo. Nhờ DNS tên dịch vụ, API không cần hardcode IP container có thể đổi sau khi recreate.

### 4.3 Container-to-container không cần publish cổng

Giả sử container `api` và `db` cùng user-defined bridge. API có thể truy cập `db:5432` theo tên khi database thực sự lắng nghe cổng đó. Bạn **không cần publish cổng database ra host** chỉ để API kết nối.

```text
API container --(bridge DNS: db -> container IP)--> DB container:5432
                  Không cần -p 5432:5432
```

Lệnh `-p` tạo đường truy cập qua host cho tác nhân nằm ngoài network container, chứ không phải điều kiện để hai container ở cùng bridge nói chuyện. Một ứng dụng chạy ở các network khác nhau cần network chung, gateway/router hợp lệ hoặc một phương án giao tiếp được cấu hình cụ thể.

### 4.4 Publish port và NAT

Ví dụ cho phép người dùng trên **host Docker** truy cập cổng HTTP của container:

```bash
docker run -d --name web-bridge-002 \
  --network app-net-002 \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

Ý nghĩa: ánh xạ `127.0.0.1:18080` ở **host** vào cổng `80` của container theo cơ chế publish được hỗ trợ. Chỉ container có HTTP listener ở cổng 80 thì mapping mới có ích.

- `-p 18080:80` không nêu host IP; thông thường có thể bind rộng trên host tùy mặc định của Docker/network, cần đánh giá firewall/IPv4/IPv6.
- `-p 127.0.0.1:18080:80` nhằm giới hạn truy cập qua loopback host trong môi trường hỗ trợ; vẫn cần kiểm tra hành vi phiên bản Engine, Docker Desktop/remote Engine và firewall thực tế.
- Nếu Docker CLI đang kết nối Engine từ xa, `127.0.0.1` được hiểu ở phía host chạy daemon, **không phải máy tính của người chạy CLI**.
- Network bridge hỗ trợ cơ chế NAT/routing tùy cấu hình; không mặc định mọi đường truy cập đều đi qua một iptables rule giống nhau.

**Bảo mật:** published port có thể mở dịch vụ ngoài ý muốn. Chỉ publish những cổng cần phục vụ người dùng hoặc gateway, dùng host IP/firewall thích hợp và xác thực ở tầng ứng dụng.

### 4.5 DNS trong user-defined bridge

Docker tích hợp một DNS resolver cho các container trên user-defined network theo cách Engine hỗ trợ. Container có thể giải tên nhau bằng **container name**, **network alias** hoặc tên dịch vụ Compose phù hợp.

Ví dụ:

```bash
docker network create --driver bridge lab-bridge-002

docker run -d --name web-lab-002 \
  --network lab-bridge-002 nginx:alpine

docker run --rm --network lab-bridge-002 \
  busybox:1.36 nslookup web-lab-002
```

Lệnh cuối dùng BusyBox trong **một container khác** để tra DNS của `web-lab-002`. IP trả về thuộc network đó, không phải một địa chỉ bất biến cần lưu vào cấu hình ứng dụng. Tên có thể chỉ được phân giải từ các container tham gia network phù hợp.

Resolver DNS giải quyết tên **không chứng minh TCP/HTTP thành công**: còn phải kiểm tra listener, network/firewall, cổng và sức khỏe ứng dụng.

### 4.6 Chế độ internal và phân tách bridge

Có thể tạo bridge dành riêng cho giao tiếp nội bộ:

```bash
docker network create --driver bridge --internal backend-internal-002
```

`--internal` hướng tới hạn chế đường đi ra bên ngoài network theo ngữ nghĩa driver/Engine; nó không thay thế một chính sách firewall/zero-trust đầy đủ. Nếu một container đồng thời nối vào network internal và một network có đường ra ngoài, container vẫn có thể dùng đường đi do các network khác cung cấp.

Muốn tách database khỏi bên ngoài, thường kết hợp **không publish DB port**, chỉ nối backend service tới network phù hợp, cấp credentials tối thiểu và áp dụng chính sách firewall/host access.

### 4.7 Giới hạn và đánh đổi của bridge

- Chỉ bao phủ các container tham gia network cục bộ của **cùng Docker Engine**.
- Container IP có thể đổi khi recreate; không hardcode nếu có DNS tên dịch vụ.
- Publish port cần đánh giá firewall và xung đột host port.
- Có overhead từ virtual networking/NAT tùy workload, nhưng không thể kết luận host mode luôn tốt hơn trên mọi ứng dụng.
- Không coi “khác Docker network” là đảm bảo an ninh tuyệt đối: container/host có đặc quyền, port đã publish hoặc dịch vụ bị tấn công vẫn có thể tạo đường giao tiếp ngoài dự kiến.
- Định tuyến tới subnet khác, IPv6, rootless hoặc Docker Desktop có thể khác mặc định Linux rootful; cần xác minh điều kiện triển khai thực tế.

## 5. Host driver: chia sẻ network stack của host

### 5.1 Host networking có nghĩa gì?

Ở môi trường Linux hỗ trợ `host` networking, container dùng **network namespace của host** thay vì một namespace mạng riêng gắn bridge. Vì vậy tiến trình trong container thấy các interfaces/địa chỉ/cổng của host theo phạm vi đặc quyền và quyền process. Nó không được cấp một địa chỉ IP bridge riêng để publish theo cách thông thường.

```mermaid
flowchart LR
    USER["Client"] --> NIC["Host IP và network stack"]
    NIC --> P1["Ứng dụng host: :9000"]
    NIC --> P2["Tiến trình trong container --network host: :8080"]
    NIC --> D["Các dịch vụ khác trên host"]
```

Ví dụ chạy trên Linux Engine thử nghiệm:

```bash
docker run --rm --network host \
  busybox:1.36 ip addr
```

Output thể hiện interfaces theo network namespace của host ở môi trường hỗ trợ. Thực hành có thể khác trên Docker Desktop/Windows/rootless; không dùng lệnh này để kết luận mọi container ở mọi platform đều thấy nguyên vẹn network stack host.

### 5.2 Tại sao `-p` không còn ý nghĩa?

Khi dùng host networking trên Linux, không cần `-p HOST_PORT:CONTAINER_PORT` vì ứng dụng đã dùng cổng của network namespace host. Docker thường cảnh báo những cờ publish port bị bỏ qua khi container dùng host network.

Ví dụ nếu chương trình trong container bind `0.0.0.0:8080`, nó đang dùng cổng 8080 trên host theo cơ chế host networking. Nếu tiến trình khác đã chiếm cổng đó, container có thể khởi chạy nhưng ứng dụng báo lỗi bind, hoặc container kết thúc tùy cách xử lý.

**Không được nhầm:** chọn `--network host` không tự làm ứng dụng lắng nghe mọi interface. Ứng dụng bind `127.0.0.1` vẫn chỉ nghe loopback; ứng dụng bind `0.0.0.0` thường nghe rộng hơn. Cần xét IPv4/IPv6, firewall và chính sách cấp quyền port.

### 5.3 Khi nào host hợp lý?

Một số trường hợp có thể cân nhắc sau khi đánh giá:

- Công cụ quan sát hoặc giám sát cần nhìn network stack host trong phạm vi nhiệm vụ.
- Workload cần tương tác trực tiếp với các socket/port/interface host và các lựa chọn bridge không đáp ứng.
- Một ứng dụng có yêu cầu đặc biệt về performance, multicast/broadcast hoặc mô hình kết nối, đã đo thử và chấp nhận giảm cô lập.
- Một tác vụ mạng hệ thống được vận hành có kiểm soát trong môi trường riêng.

Không chọn host chỉ vì “không hiểu cách publish port của bridge”. Với nhiều web API/database thông thường, user-defined bridge cho ranh giới vận hành rõ hơn và giảm xung đột cổng.

### 5.4 Đánh đổi bảo mật và phạm vi

- **Cổng chung:** hai container host-mode không thể đồng thời bind cùng host IP/port theo cách thông thường.
- **Giảm cô lập mạng:** tiến trình container có thể thấy/hưởng ảnh hưởng từ network namespace host; cần xem capabilities, user, seccomp và giới hạn khác.
- **Không có DNS theo bridge:** container không tự trở thành thành viên user-defined bridge chỉ vì cùng host.
- **Port publish bỏ qua:** cấu hình Compose `ports:` và host networking không hoạt động như kỳ vọng nếu người dùng quen bridge.
- **Khả năng hỗ trợ khác nhau:** Docker Desktop có những phiên bản hỗ trợ host networking theo chế độ cấu hình riêng; Windows containers, rootless mode hoặc mạng qua VM có giới hạn khác. Không áp một mô tả Linux Engine cho mọi hệ điều hành.
- **Không đồng nghĩa đặc quyền root:** host networking là chia sẻ **mạng**, không tự cung cấp mọi đặc quyền host hay chia sẻ toàn bộ filesystem/process namespace.

Cần kết hợp host firewall, quyền runtime tối thiểu và audit khi dùng host driver.

## 6. None driver: container không có mạng IP thông thường

### 6.1 Cơ chế

`none` tạo một môi trường container không được Docker nối vào bridge, overlay hay một mạng bên ngoài. Trên Linux, container chủ yếu có interface **loopback (`lo`)**, không có Ethernet endpoint do Docker thiết lập, không có đường ra Internet thông qua network driver này.

```bash
docker run --rm --network none \
  busybox:1.36 ip addr
```

Thông thường output sẽ không có interface kiểu `eth0` đã được Docker cấu hình như ở bridge. Cần phân biệt **không có kết nối IP thông thường** với “không thể giao tiếp ra ngoài bằng bất kỳ cơ chế nào”.

### 6.2 Trường hợp phù hợp

- Batch job chỉ xử lý file từ input volume và ghi output trở lại volume.
- Chương trình chạy thử không cần tải package, API ngoài, DNS hoặc kết nối dịch vụ khác.
- Công cụ biến đổi định dạng/tính toán có thể chạy với nguồn dữ liệu được cấp sẵn.
- Bài kiểm tra bảo đảm một ứng dụng **không phụ thuộc** mạng để thực hiện chức năng của nó.

Ví dụ:

```bash
docker run --rm --network none \
  busybox:1.36 sh -c 'printf "offline result\n"'
```

Lệnh chỉ in ra stdout, không cần mạng. Trong công việc thật, nên gắn volume chỉ đọc cho input và volume/thư mục output theo quyền tối thiểu.

### 6.3 Giới hạn cần hiểu đúng

- Một ứng dụng cần kết nối database, DNS, HTTP API hoặc package registry sẽ không hoạt động như trên bridge khi đặt `--network none`.
- `-p` không giúp “mở cổng” cho container none vì không có đường network endpoint thích hợp của driver.
- Các đường giao tiếp khác, như **Unix socket được bind mount**, file chia sẻ hoặc Docker socket có đặc quyền, vẫn có thể tạo tương tác với bên ngoài. Vì vậy none không phải sandbox bảo mật tuyệt đối.
- Image/volume/secret vẫn có thể được chuẩn bị ở bên ngoài network namespace của container theo cơ chế triển khai; none không mã hóa hay xóa dữ liệu.
- Nếu workload buộc cần một external service, phải chọn network driver và chính sách kết nối phù hợp thay vì cố ép none.

**Không dùng `none` như biện pháp an ninh duy nhất** khi chạy code không tin cậy. Cần còn user namespaces, rootless, capabilities, seccomp/AppArmor/SELinux, mount permissions, resource limits và quản trị Docker API tùy mô hình đe dọa.

## 7. Overlay driver: mạng logic xuyên nhiều Docker hosts

### 7.1 Điều kiện sử dụng và sơ đồ

`overlay` thường dùng trong **Docker Swarm**, nơi nhiều Engine cùng tham gia một cluster. Network overlay hỗ trợ các service task ở những node khác nhau giao tiếp trên cùng một mạng logic dù chúng nằm trên các host vật lý riêng.

```mermaid
flowchart LR
    subgraph H1["Docker host A / Swarm node"]
      A1["Service task A1"]
      V1["Overlay endpoint A"]
    end
    subgraph H2["Docker host B / Swarm node"]
      B1["Service task B1"]
      V2["Overlay endpoint B"]
    end
    A1 --> V1
    V1 <-->|"VXLAN / underlay network"| V2
    V2 --> B1
    M["Swarm control / service discovery"] -.-> V1
    M -.-> V2
```

Overlay xây trên **mạng vật lý hoặc mạng ảo bên dưới (underlay)** đã kết nối được các node. Nó không thay thế việc thiết lập địa chỉ host, routing, firewall và khả năng giao tiếp giữa các node.

Một mạng bridge trên host A và một mạng bridge cùng tên trên host B **không tự tạo ra overlay**. Swarm cần control plane/membership và driver overlay phù hợp.

### 7.2 Tạo network overlay trong Swarm

Trên **Swarm manager của cụm thử nghiệm đã được cấu hình**, có thể tạo:

```bash
docker info --format '{{.Swarm.LocalNodeState}}'
docker network create --driver overlay --attachable overlay-lab-002
docker network inspect overlay-lab-002
```

- `--driver overlay` chọn kiểu mạng nhiều node.
- `--attachable` cho phép container độc lập tham gia network overlay ngoài các service task, trong phạm vi và điều kiện được hỗ trợ.
- `docker network inspect` giúp xem driver, scope, IPAM, options và các endpoint nhìn thấy từ node/Engine tương ứng.
- Nếu Engine không ở Swarm phù hợp hoặc lệnh chạy trên worker node không có quyền quản lý network, việc tạo overlay có thể thất bại.

**Không tự chạy `docker swarm init` hoặc `docker swarm join` trên hạ tầng đang vận hành chỉ để thử một lệnh:** những thao tác này thay đổi vai trò/membership và network control plane của Engine. Hãy dùng cluster lab riêng đã được cho phép.

### 7.3 Swarm service và container độc lập

Overlay thường được sử dụng với **Swarm services**:

```bash
docker service create \
  --name web-overlay-002 \
  --network overlay-lab-002 \
  --replicas 2 \
  nginx:alpine
```

Lệnh yêu cầu Swarm manager và quyền tạo service. `--replicas 2` chỉ yêu cầu hai task; Swarm có thể đặt cả hai trên cùng node nếu điều kiện/constraint cho phép. Muốn chứng minh overlay **xuyên host**, cần kiểm tra vị trí thực tế từng task:

```bash
docker service ps web-overlay-002
docker network inspect overlay-lab-002
```

Với cluster có ít nhất hai node đủ điều kiện, hãy xác minh task thực sự được phân phối trên nhiều node trước khi kết luận bài thử đã kiểm tra lưu lượng cross-host.

Một container thường chạy bằng `docker run` có thể tham gia network overlay **attachable** theo quyền và điều kiện Swarm/daemon; network không attachable chỉ dành cho service task theo mô hình áp dụng.

### 7.4 Service discovery trong Swarm

Swarm có cơ chế khám phá service qua DNS trên các overlay networks phù hợp. Theo cấu hình endpoint/service, DNS có thể trả về **virtual IP (VIP)** của service, hoặc bản ghi hướng tới từng task khi dùng chế độ **DNS round-robin (DNSRR)**.

| Khái niệm | Vai trò | Lưu ý |
| --- | --- | --- |
| **Service name** | Tên ổn định cho nhóm task | Chỉ phân giải trong phạm vi network/task được cấu hình |
| **VIP** | Địa chỉ ảo đại diện service, phân phối tới các task | Không phải IP cố định của một container |
| **DNSRR** | Phân giải về các địa chỉ task theo chế độ dịch vụ | Client/load balancer phải xử lý nhiều địa chỉ và thay đổi task |
| **Task IP** | IP của một task/endpoint cụ thể | Có thể thay đổi khi reschedule/recreate |
| **Published port** | Đường vào từ ngoài overlay tới service | Tách biệt với giao tiếp nội bộ service-to-service |

Trong mô hình ứng dụng nội bộ, các service cùng overlay có thể liên lạc bằng tên dịch vụ/cổng đích **mà không cần publish tất cả cổng ra Internet**. DNS trả tên phù hợp không bảo đảm ứng dụng sẵn sàng: cần health/readiness, TCP/HTTP test, logs và metric.

### 7.5 Overlay của service và ingress routing mesh không giống nhau

Docker Swarm có mạng `ingress` đặc biệt phục vụ **routing mesh** khi publish cổng service theo kiểu ingress. Một **user-defined overlay** giúp kết nối các task trong mạng ứng dụng; nó không mặc nhiên mở cổng dịch vụ ra host.

Ví dụ service công bố cổng HTTP:

```bash
docker service create \
  --name web-ingress-example \
  --replicas 2 \
  --publish published=18080,target=80 \
  nginx:alpine
```

Trong Swarm hỗ trợ routing mesh, publish mặc định theo ingress có thể cho phép kết nối vào port được công bố trên các Swarm nodes phù hợp, rồi routing tới task thực tế. Điều này khác hoàn toàn `docker run -p` trên một bridge cục bộ.

Nếu cấu hình publish `mode=host` cho service, việc publish có đặc tính node-local khác routing mesh. Đừng nhầm **Swarm service publish mode=host** với việc container chọn **network driver host**; chúng liên quan cổng/định tuyến nhưng không phải cùng một tham số.

Thực thi lệnh publish phải được kiểm soát vì nó có thể mở cổng trên cluster. Dùng cluster lab, kiểm tra cổng rảnh và chỉ cấp quyền mạng thật sự cần.

### 7.6 Các cổng giữa Swarm nodes

Với Docker Swarm/overlay phổ biến, cần xem xét các luồng giữa node:

| Cổng/giao thức | Vai trò phổ biến | Nguyên tắc |
| --- | --- | --- |
| **TCP 2377** | Swarm cluster management/control plane, đặc biệt tới manager | Chỉ mở cho các node/quản trị được phép |
| **TCP và UDP 7946** | Node discovery/gossip/communication | Cho phép giữa các node thuộc cluster, không đưa ra Internet công khai |
| **UDP 4789** | VXLAN overlay data-plane | Cho phép theo mạng hạ tầng đáng tin; hạn chế nguồn truy cập |
| **ESP (IP protocol 50)** khi overlay encryption dùng cơ chế IPsec phù hợp | Vận chuyển dữ liệu overlay mã hóa theo khả năng hỗ trợ | Kiểm tra firewall, platform và cơ chế mã hóa thực tế |

Danh sách có thể thay đổi theo cấu hình `--data-path-port`, platform và topology. Đừng mở rộng tất cả các cổng này ra công khai; phải cấu hình theo **đường đi giữa các node được tin cậy** và tài liệu phiên bản Engine đang vận hành.

Nếu một node thông `2377` nhưng mất UDP `4789`, membership/control plane có thể còn hoạt động trong khi **data plane overlay không thông**. Đây là ví dụ điển hình vì sao “Swarm thấy task running” chưa chứng minh traffic giữa task ổn định.

### 7.7 Overlay encryption và MTU

Overlay có cơ chế hỗ trợ mã hóa dữ liệu giữa nodes với tùy chọn driver khi nền tảng cho phép, ví dụ tạo network với `--opt encrypted`. Mã hóa bổ sung overhead CPU/packet và có giới hạn về tính năng, đặc biệt cần kiểm tra khả năng tương thích của Windows/Linux và các phiên bản Engine.

```bash
# Chỉ là ví dụ cho Swarm thử nghiệm được phép cấu hình.
docker network create \
  --driver overlay \
  --attachable \
  --opt encrypted \
  private-overlay-lab-002
```

Không mặc định mọi overlay tự mã hóa payload end-to-end của ứng dụng. Mã hóa transport của overlay và **TLS ở tầng ứng dụng** giải quyết các phạm vi khác nhau, cần đánh giá độc lập.

Overlay thường dùng encapsulation, chẳng hạn VXLAN, nên có overhead và **MTU hiệu dụng** có thể nhỏ hơn underlay. Triệu chứng có thể là truyền gói nhỏ bình thường nhưng yêu cầu lớn bị treo hoặc mất gói. Phải kiểm tra path MTU, cấu hình mạng và log thay vì chỉ tăng timeout ứng dụng.

### 7.8 Khi nào không nên dùng overlay?

- Chỉ có một Docker Engine, ứng dụng đủ dùng bridge.
- Không vận hành Docker Swarm và không có control plane tương thích.
- Workload yêu cầu mô hình mạng của Kubernetes/CNI hoặc nền tảng khác: Docker overlay Swarm không thay CNI đó.
- Không thể quản lý firewall/nodes, monitoring hoặc kiểm soát tài nguyên cần thiết.
- Có yêu cầu network isolation/performance mà đội vận hành chưa kiểm tra khả năng đáp ứng của overlay trên hạ tầng hiện tại.

Overlay là giải pháp cho **phạm vi nhiều node**, không phải lựa chọn “cao cấp hơn bridge nên luôn phải dùng”.

## 8. Container có nhiều network: DNS và định tuyến cần được hiểu rõ

Một container có thể tham gia nhiều user-defined Docker networks theo điều kiện driver và cấu hình. Ví dụ một web service được nối vào **frontend** để nhận yêu cầu và **backend** để truy cập database, trong khi database chỉ ở backend.

```mermaid
flowchart LR
    CLIENT["Client"] --> FRONT["Published web port / frontend"]
    FRONT --> WEB["Web container"]
    WEB --> BACK["Backend bridge"]
    BACK --> DB["Database container"]
```

Mô hình phân đoạn hợp lý:

- Web có thể nói chuyện với DB trên backend network qua tên/cổng của DB.
- DB không có `ports:` để mở trực tiếp ra host nếu không có nhu cầu.
- Frontend và backend là các network riêng; service nào không nối vào một network thì không có endpoint trên mạng đó.
- Nếu web tham gia cả một network có đường ra bên ngoài và một network `internal`, đừng suy ra mọi traffic của web đều không thể đi ra ngoài.
- Một container đa network có thể có nhiều IP và đường định tuyến; kiểm tra kết nối theo đúng interface/network đích.

Ví dụ nối thêm một container vào user-defined bridge:

```bash
docker network connect backend-lab-002 some-container
docker network inspect backend-lab-002
```

Đây là cú pháp minh họa; `backend-lab-002` và `some-container` phải tồn tại và được phép thay đổi trước khi chạy. Hành vi nhiều network không áp dụng giống nhau với `host` hoặc `none`; cần xem ràng buộc từng network mode.

### 8.1 Phân biệt Docker DNS và DNS của hệ thống host

Trong user-defined bridge, Docker có thể cung cấp embedded DNS để phân giải tên/alias container, đồng thời xử lý hoặc chuyển tiếp truy vấn tên ngoài theo cấu hình. Docker DNS không biến mọi service trên Internet thành service-name nội bộ.

Nếu container phân giải được `db` nhưng không phân giải được một tên miền public, kiểm tra:

1. Container có network và DNS config đúng không?
2. Có đường ra ngoài và DNS upstream được phép không?
3. Network có `--internal` hoặc firewall chặn egress không?
4. Docker Engine có dùng proxy/VPN/custom DNS không?
5. Ứng dụng có yêu cầu DNS search domain hoặc special resolver behavior không?

Tránh sửa DNS bằng cách hardcode IP container trong application config; địa chỉ đó có thể đổi khi redeploy.

## 9. Docker Compose: mạng mặc định và mạng chỉ định

### 9.1 Compose thường tạo user-defined bridge

Với Compose trên Docker Engine standalone, một dự án có thể tự tạo network mặc định để các service liên lạc bằng **tên service**. Ví dụ:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"

  cache:
    image: redis:7-alpine
```

Ở mô hình mặc định, hai service thuộc cùng project network; một container được phép truy cập service `cache` theo tên trên network. **Nginx mặc định không tự dùng Redis**; đây là ví dụ về quyền kết nối mạng và DNS, không phải cấu hình ứng dụng hoàn chỉnh.

Phân biệt:

- `ports:` của `web` cho phép client trên host truy cập HTTP.
- `cache` không cần `ports:` để web hoặc service khác trên network gọi cổng `6379`.
- Compose `depends_on`, nếu thêm, thường giải quyết thứ tự/điều kiện được cấu hình chứ không thay cơ chế healthcheck/retry của application.
- Tên network thực có thể có prefix từ **Compose project name**. Đọc bằng `docker compose config` và `docker network ls`, không hardcode tên được tạo ngẫu nhiên.

### 9.2 Compose với mạng frontend/backend tách biệt

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    networks:
      - frontend
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

Ví dụ này mô tả một front service tham gia hai network; cache chỉ tham gia backend nội bộ. Tùy chính sách triển khai thực tế, cần thêm authentication, TLS, firewall và cấu hình web proxy phù hợp. Đặt mạng backend `internal` không thay thế bảo mật dịch vụ hoặc bảo vệ Docker host.

Dùng các lệnh đọc cấu hình trong dự án thử nghiệm:

```bash
docker compose config
docker compose up -d
docker compose ps
docker network ls
```

`docker compose up -d` tạo/chạy service và network, nên chỉ sử dụng khi đang ở project và môi trường được phép; đây không phải bước bắt buộc để học lý thuyết.

### 9.3 Compose standalone khác Swarm stack

Mạng `driver: bridge` trong Compose standalone phù hợp một Docker Engine. Nếu muốn nhiều host bằng Swarm, phải dùng dịch vụ/stack và network `overlay` theo mô hình Swarm, chẳng hạn:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    deploy:
      replicas: 3
    networks:
      - shared_overlay

networks:
  shared_overlay:
    driver: overlay
```

Đây là mô hình minh họa, image URL là placeholder. `docker stack deploy` cần Swarm manager và registry mà các node truy cập được. Một số tùy chọn Compose không áp dụng giống nhau trong Stack/Swarm. **Không mặc định `docker compose up` trên một Engine đơn lẻ sẽ biến overlay thành mạng cross-host.**

## 10. Thực hành A: bridge, DNS và publish port

**Mục tiêu:** chứng minh ba điều riêng biệt: (1) container cùng bridge phân giải tên nhau, (2) truy cập nội bộ không cần publish cổng, (3) publish cổng tạo đường vào từ host.

**Điều kiện:** Docker Engine thử nghiệm, có quyền pull `nginx:alpine` và `busybox:1.36`, các tên lab chưa tồn tại, port 18080 host chưa bị chiếm. Khi CLI kết nối Engine từ xa, thử HTTP từ chính host Engine hoặc endpoint được truy cập hợp lệ; **không cho rằng localhost laptop là localhost daemon**.

### Bước 1 — Kiểm tra tên để tránh ghi đè đối tượng có sẵn

```bash
docker context show
docker network ls --filter name=lab-bridge-002
docker ps -a --filter name=web-lab-002
docker ps -a --filter name=web-published-lab-002
```

Nếu network/container cùng tên đã có, hãy chọn tên thí nghiệm riêng và thay đồng nhất trong mọi lệnh. **Không xóa tài nguyên không thuộc bài lab**.

### Bước 2 — Tạo bridge và web container chưa publish

```bash
docker network create --driver bridge lab-bridge-002

docker run -d --name web-lab-002 \
  --network lab-bridge-002 \
  nginx:alpine
```

Container `web-lab-002` đã chạy HTTP trong mạng Docker, nhưng lệnh chưa dùng `-p`. Không nên suy ra người dùng bên ngoài host có thể truy cập HTTP qua host port chỉ vì container chạy cổng 80.

### Bước 3 — Tra DNS và HTTP từ container khác trên cùng bridge

```bash
docker run --rm --network lab-bridge-002 \
  busybox:1.36 nslookup web-lab-002

docker run --rm --network lab-bridge-002 \
  busybox:1.36 wget -qO- http://web-lab-002/
```

Kết quả dự kiến: tên `web-lab-002` được phân giải thành IP nội bộ và BusyBox tải được trang HTTP mặc định của nginx. Thực hành cho thấy **container-to-container** hoạt động không cần publish cổng 80 ra host.

### Bước 4 — Tạo container thứ hai có published port

```bash
docker run -d --name web-published-lab-002 \
  --network lab-bridge-002 \
  -p 127.0.0.1:18080:80 \
  nginx:alpine

docker port web-published-lab-002
docker network inspect lab-bridge-002
```

Trên host chạy Linux Docker Engine thích hợp, có thể thử:

```bash
curl http://127.0.0.1:18080/
```

Nếu CLI ở máy khác, lệnh `curl` trên laptop không tự truy cập được loopback host của daemon. Nếu máy lab không có `curl`, có thể dùng HTTP client khác; không cần cài curl vào container nginx chỉ để thử published port.

### Bước 5 — Quan sát và dọn tài nguyên lab

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' web-lab-002
docker inspect --format '{{json .HostConfig.PortBindings}}' web-published-lab-002
docker rm -f web-lab-002 web-published-lab-002
docker network rm lab-bridge-002
```

Chỉ dọn khi xác nhận đó chính là các đối tượng vừa tạo. Nếu network còn container khác tham gia, Docker có thể từ chối xóa; phải xác định owner trước, không force phá môi trường chung.

**Kết luận lab:** user-defined bridge cung cấp DNS cho container cùng network; publish port chỉ cần khi muốn tạo đường vào từ host/ngoài Docker network, còn container name/IP nội bộ không nên bị hardcode.

## 11. Thực hành B: so sánh none và host trên Linux Engine

**Mục tiêu:** quan sát sự khác nhau giữa việc container không có network endpoint và việc container dùng network namespace host. Bài này không yêu cầu mở cổng public.

### Bước 1 — Quan sát none

```bash
docker run --rm --network none busybox:1.36 ip addr
```

Kiểm tra những interfaces được liệt kê. Trên Linux Engine thông thường sẽ chủ yếu thấy `lo`; không có địa chỉ `eth0` của user-defined bridge.

Không dùng việc một file `/etc/resolv.conf` tồn tại làm bằng chứng DNS có thể kết nối: tên máy chủ có thể được cấu hình trên đĩa dù network path không có.

### Bước 2 — Quan sát host (chỉ khi nền tảng hỗ trợ)

```bash
docker run --rm --network host busybox:1.36 ip addr
```

Trên Linux Engine hỗ trợ host networking, kết quả phản ánh interfaces trong namespace host, khác rõ với none. Khi dùng Docker Desktop có chế độ host networking riêng hoặc môi trường rootless/Windows, kết quả có thể khác. Nếu lệnh bị từ chối vì không được hỗ trợ, **ghi nhận giới hạn platform** thay vì bật thêm đặc quyền không cần thiết.

### Bước 3 — So sánh hành vi publish

Trong một network bridge, container cần `-p` để tạo ánh xạ host-to-container thông thường. Với host networking, `-p` không áp dụng theo cách đó vì tiến trình đã dùng network stack host. Với none, `-p` cũng không tạo ra endpoint IP mà container không có.

Không cần chạy container host-mode mở port thật để chứng minh điểm này; chỉ cần giải thích khác biệt namespace và kiểm tra tài liệu/lệnh help của Engine. Nếu thử một HTTP server host-mode, hãy dùng port chưa có ứng dụng khác sử dụng và chỉ thực hiện trên host lab.

### Bước 4 — Trả lời

1. Vì sao `none` không giúp công cụ xử lý file tải dependency từ Internet? Vì nó không có kết nối IP thông thường.
2. Vì sao host mode dễ đụng cổng? Vì tiến trình trong container và tiến trình host chia sẻ namespace/cổng.
3. Vì sao ứng dụng trong bridge gọi `localhost:5432` thường không tới DB ở container khác? Vì loopback thuộc namespace riêng.
4. Có thể dùng none như biện pháp ngăn mọi truy cập tài nguyên host không? Không; file/socket mounts và quyền Docker API vẫn phải được kiểm soát.

## 12. Thực hành C: overlay trên Swarm thử nghiệm

**Mục tiêu:** nhận diện network overlay, service tasks và phạm vi nhiều host mà không tạo thay đổi trên production.

**Chỉ thực hiện khi có Swarm lab** đã cấu hình và được cho phép. Không tự init/join production Engine, không mở cổng liên node ra Internet, không sử dụng tag/image chưa được phê duyệt trong cluster chung.

### Bước 1 — Kiểm tra Swarm

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
docker node ls
docker network ls
```

`docker node ls` cần quyền Swarm manager; nếu không có manager, dừng phần tạo service/network. Không nên chỉnh cluster membership để “chạy cho đủ bài”.

### Bước 2 — Tạo overlay attachable

```bash
docker network create --driver overlay --attachable overlay-lab-002
docker network inspect overlay-lab-002
```

Kiểm tra `Driver` là `overlay`, `Scope` thích hợp và network không trùng với network đang dùng. Khi cần dữ liệu truyền giữa nodes được mã hóa theo cơ chế overlay, phải thiết kế network encryption từ đầu và xác minh platform/performance; không đổi vội tùy chọn trên cluster đang có dịch vụ.

### Bước 3 — Tạo service có hai replica

```bash
docker service create \
  --name web-overlay-lab-002 \
  --network overlay-lab-002 \
  --replicas 2 \
  nginx:alpine

docker service ps web-overlay-lab-002
docker service inspect web-overlay-lab-002
```

Các task có thể nằm trên cùng một node. Nếu bài lab có nhiều node và yêu cầu thử liên lạc **xuyên host**, kiểm tra node đặt task, routing/firewall và thử từ client phù hợp trên overlay. Không khẳng định kiểm thử multi-host đã đạt chỉ từ `Replicas: 2/2`.

### Bước 4 — Kiểm tra DNS trong overlay attachable (tùy chọn)

```bash
docker run --rm --network overlay-lab-002 \
  busybox:1.36 nslookup web-overlay-lab-002
```

Nếu môi trường hỗ trợ container độc lập trên overlay attachable, DNS có thể phân giải service theo cơ chế Swarm. Cần thêm phép thử HTTP có ý nghĩa nếu muốn xác minh data plane, vì DNS và task trạng thái running chưa chứng minh ứng dụng giao tiếp ổn định.

### Bước 5 — Dọn sau lab

```bash
docker service rm web-overlay-lab-002
docker network rm overlay-lab-002
```

Nếu network còn được tham chiếu hoặc service đang trong quá trình gỡ task, network removal có thể bị từ chối; hãy kiểm tra lại trạng thái, **không xóa nhầm network của service khác**. Không dùng `docker swarm leave --force` hoặc reset cluster để dọn riêng bài lab này.

**Bài học:** overlay làm việc trong phạm vi các node được cấu hình và có kết nối underlay đúng; service discovery, published ports và khả năng chạy giữa nodes cần kiểm tra riêng.

## 13. Quan sát và chẩn đoán network driver bằng Docker CLI

### 13.1 Các lệnh đọc thông tin

```bash
docker context show
docker version
docker network ls
docker network inspect lab-bridge-002
docker inspect --format '{{json .NetworkSettings.Networks}}' my-container
docker inspect --format '{{json .HostConfig.NetworkMode}}' my-container
docker port my-container
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Thay `lab-bridge-002` và `my-container` bằng đối tượng thực. Không phải mọi container đều có port mapping hoặc `NetworkSettings.Networks` giống bridge; host và none có hình thức khác.

- `docker context show` xác định Docker Engine đích.
- `docker network ls/inspect` cho biết network hiện có, driver, scope, IPAM và attached endpoints trong phạm vi quan sát.
- `HostConfig.NetworkMode` cho biết network mode/container configuration.
- `NetworkSettings.Networks` cho biết endpoint trên những network được gắn, tùy loại/mode.
- `docker port` cho biết published port bindings của container khi có.
- `docker ps` giúp đối chiếu cổng, nhưng không thay thế firewall/traffic test.

### 13.2 Kiểm tra từ phía container

Trong image có công cụ phù hợp:

```bash
docker exec my-container ip addr
docker exec my-container ip route
docker exec my-container cat /etc/resolv.conf
```

Các lệnh phụ thuộc tool có sẵn. Image distroless, `scratch` hoặc nhiều runtime image tối giản **không có `ip`, `sh`, `cat`**; không kết luận container lỗi chỉ vì lệnh debug không tồn tại.

Có thể dùng container debug riêng trên network phù hợp nếu được phép, hoặc công cụ observability ở host, mà không buộc thêm tool vào image production. Không gắn Docker socket hoặc chạy `--privileged` chỉ để xem một tên DNS.

### 13.3 Theo dõi sự kiện network

```bash
docker events --filter 'type=network'
```

Sự kiện có thể bao gồm network `create`, `connect`, `disconnect` và `destroy` tùy thao tác. Event cho biết Engine đã ghi nhận một thay đổi, **không phải bằng chứng ứng dụng giao tiếp HTTP thành công**. Hãy đối chiếu container logs, network inspect, healthcheck và metric.

### 13.4 Chẩn đoán bằng bốn lớp

1. **Đúng network?** Kiểm tra network driver, scope, Engine context, endpoint và aliases.
2. **Đúng tên/IP?** Dùng DNS trong cùng network, kiểm tra target và địa chỉ thay vì hardcode.
3. **Đúng port và listener?** App có lắng nghe cổng container, địa chỉ bind phù hợp? Có port publish cần thiết không?
4. **Đúng đường đi và chính sách?** NAT/routing, firewall, DNS, overlay underlay, host ACL, MTU và các chính sách bảo mật khác.

Ví dụ “connection refused” thường nghiêng về không có listener ở đích hoặc reject, trong khi “timeout” có thể liên quan route/firewall/mất gói hoặc ứng dụng không đáp ứng. Hai hiện tượng không thể kết luận tuyệt đối nếu chưa xem dữ liệu thực.

## 14. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Driver/bối cảnh liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Container API chạy nhưng host không truy cập được | bridge | App bind cổng nào? Có `-p` đúng host IP/port không? Firewall/remote Engine? |
| Hai container cùng host không phân giải được tên nhau | default bridge hoặc khác network | Tạo user-defined bridge, nối cả hai và dùng tên/alias đúng |
| API gọi `localhost:5432` nhưng DB ở container khác | bridge/overlay | Dùng DNS tên DB trên network chung, không dùng loopback của API |
| Thêm `EXPOSE 8080` nhưng port vẫn không truy cập từ host | bridge | `EXPOSE` không publish; cấu hình `-p`/Compose `ports:` và xác minh app listen |
| Cổng published bị chiếm | bridge/host | Xem host port đang dùng; đổi host port hoặc thiết kế gateway |
| `-p` không có hiệu lực | host hoặc none | Hiểu network mode; host dùng trực tiếp port host, none không có IP endpoint |
| Host networking hoạt động trên Linux nhưng không giống trên Desktop | host | Xem phiên bản, chế độ opt-in/backend và giới hạn nền tảng |
| Container none không gọi được DNS/API | none | Đúng hành vi; chỉ dùng none cho job không cần mạng hoặc chọn driver khác |
| DB bị lộ cổng ra ngoài | bridge/Compose | Bỏ `ports:` của DB nếu không cần, phân mạng, firewall và xác thực |
| Container ở host khác không nói chuyện dù network cùng tên | bridge | Bridge chỉ local; cần overlay Swarm hoặc giải pháp networking khác |
| `docker network create -d overlay` lỗi | overlay | Chưa có Swarm phù hợp, không ở manager hoặc thiếu quyền |
| Service Swarm running nhưng liên lạc cross-node timeout | overlay | Kiểm tra UDP 4789, TCP/UDP 7946, routing/firewall và MTU |
| Swarm join được nhưng overlay data-plane lỗi | overlay | Control plane khác data plane; kiểm tra VXLAN và đường liên node |
| Overlay có hai replicas nhưng chưa chứng minh cross-host | overlay | Xem `docker service ps` và node placement, thử traffic giữa nodes |
| `no such network` hoặc nhầm network tên project | Compose | `docker compose config`, `docker network ls`, project name và context |
| DNS trả IP cũ sau recreate | bridge/overlay | Kiểm tra TTL/client caching, tên/alias, endpoint hiện tại và retry logic |
| Một service có nhiều network nhưng không đi ra Internet | bridge/internal | Kiểm tra default route, network internal, DNS và firewall trên mỗi đường |
| Ứng dụng bind `127.0.0.1` nên không truy cập được từ container khác | bridge/overlay | Bind địa chỉ phù hợp trong container và giới hạn truy cập qua network/policy |
| HTTP gói nhỏ chạy nhưng upload lớn treo | overlay | Kiểm tra MTU, encapsulation, fragmentation, proxy và packet loss |
| Hiệu năng overlay chậm hơn kỳ vọng | overlay/encrypted | Đo CPU, throughput, latency, MTU, encryption và native runner/underlay |
| Chạy image distroless không có `ping`/`ip` | mọi driver | Dùng debug image/host observability thay vì kết luận container mất mạng |
| Port 80 mở trên Docker host dù tưởng chỉ nội bộ | bridge/host | Kiểm tra `-p`/`ports:`, binding host IP, firewall, Docker context |
| Client bên ngoài không truy cập service Swarm published port | overlay/ingress | Kiểm tra `--publish`, ingress/host publish mode, các node, firewall |
| Rootless Docker có hành vi network khác lab Linux rootful | bridge/host | Kiểm tra backend/rootless limitations; không suy diễn từ host rootful |

### 14.1 Bốn câu hỏi trước khi sửa cấu hình

- **Container nào gọi container nào?** Đúng tên, đúng network chung và đúng cổng hay chưa?
- **Giao tiếp nội bộ hay truy cập từ ngoài?** Nội bộ trên bridge/overlay thường không cần publish.
- **Một Docker Engine hay nhiều node?** Bridge không xuyên host; overlay phụ thuộc Swarm/underlay.
- **Giới hạn bảo mật nào cần giữ?** Đừng mở cổng public, chuyển sang host networking hoặc cấp `--privileged` chỉ để xử lý lỗi DNS.

## 15. Bảo mật, tài nguyên và kiểm soát phạm vi mạng

### 15.1 Network driver không thay thế authorization

Một user-defined bridge tạo ranh giới kết nối tốt hơn để tổ chức ứng dụng, nhưng container vẫn cần:

- Xác thực và phân quyền ở API/database.
- TLS khi dữ liệu nhạy cảm hoặc đường truyền cần bảo vệ.
- Giới hạn published ports và firewall/ACL thích hợp.
- Runtime user không đặc quyền, capabilities tối thiểu, seccomp/AppArmor/SELinux và giới hạn mount.
- Quản lý secrets an toàn, không truyền mật khẩu trong image hoặc Dockerfile.
- Theo dõi network events, DNS, traffic và dữ liệu từ application logs.

Đặc biệt, **host network giảm cô lập của network namespace**; dùng nó phải có lý do và đánh giá tác động đến host. Ngược lại, **none không chặn** mọi kênh giao tiếp nếu vẫn mount các socket/quyền hệ thống nhạy cảm.

### 15.2 Overlay cần bảo vệ cả control plane và data plane

- Không mở Swarm/overlay ports ra Internet nếu không có yêu cầu và kiểm soát chặt.
- Hạn chế các node đủ quyền join và quản trị Swarm.
- Đánh giá encryption data-path và chứng thực dịch vụ ở lớp ứng dụng.
- Quản lý MTU, CPU và network bandwidth vì encapsulation/encryption tiêu thụ tài nguyên.
- Giới hạn các service có thể tham gia cùng overlay; không dùng một mạng phẳng cho mọi nhóm có mức tin cậy khác nhau.
- Ghi nhận node placement, network topology và phiên bản Engine để chẩn đoán sự cố.

### 15.3 CPU, memory và port exhaustion

Network driver ảnh hưởng cách traffic đi qua host và network, nhưng giới hạn tài nguyên vẫn thuộc cgroups/host/service. Một container quá tải CPU có thể làm HTTP timeout giống lỗi mạng. Một gateway có hàng chục nghìn kết nối đồng thời có thể gặp cạn ephemeral ports/conntrack, không phải chỉ do “bridge kém”.

Khi đo hiệu năng, cần tách:

| Chỉ số | Nguồn kiểm tra | Vì sao hữu ích |
| --- | --- | --- |
| Latency, error rate, request timeout | Application metrics/traces | Phân biệt lỗi ứng dụng với đường truyền |
| CPU/memory | `docker stats`, host metrics | Phát hiện tài nguyên cạn dẫn đến chậm |
| TCP retransmit/packet loss | Host/network observability | Khoanh vùng vấn đề tầng mạng |
| Network bandwidth và connection count | Host/interface metrics | Đánh giá bottleneck hoặc conntrack |
| DNS query latency/failures | Resolver/app logs | Khoanh vùng name resolution |
| MTU/fragmentation | Network diagnostics theo quyền | Phát hiện overhead overlay/VXLAN |
| Service task placement | `docker service ps` | Xác minh lưu lượng có đi qua nhiều node |

Đừng mặc định chọn host networking là “tối ưu” nếu chưa có benchmark với cùng workload và chính sách bảo mật tương đương.

## 16. Tình huống thiết kế và lựa chọn driver

### 16.1 Web API + PostgreSQL trên một máy

**Phương án thường hợp lý:** user-defined bridge hoặc mạng Compose mặc định, chỉ publish cổng web/gateway. PostgreSQL chỉ nằm trên backend network, API gọi database theo tên service.

Tránh dùng host cho cả API và DB khi không cần; rủi ro xung đột port và giảm khả năng kiểm soát bề mặt truy cập.

### 16.2 Job xử lý tài liệu offline

**Phương án có thể dùng:** `none` với input/output volumes theo quyền phù hợp. Job không cần DB, API hay package download ở runtime.

Vẫn phải xem quyền mounts và cách xử lý dữ liệu, bởi không có mạng không đồng nghĩa không thể đọc/ghi tệp nhạy cảm.

### 16.3 Công cụ thu thập network metrics của host

**Phương án có thể cân nhắc:** host networking trên Linux Engine được phép, kết hợp capabilities/quyền tối thiểu và tài liệu vận hành. Công cụ có thể cần nhìn interfaces hoặc socket host, nhưng không phải mọi metric collector đều bắt buộc dùng host mode.

Nếu chỉ cần scrape một endpoint trên host, bridge + địa chỉ truy cập thích hợp đôi khi đủ; phải chọn theo nhu cầu thật.

### 16.4 API nhiều replica trên hai Swarm nodes

**Phương án thường hợp lý:** user-defined overlay cho giao tiếp nội bộ task/service, thêm published port ingress hoặc load balancer bên ngoài theo kiến trúc. Kiểm soát UDP 4789, TCP/UDP 7946, manager plane, DNS và MTU.

Khi không dùng Docker Swarm, không mặc định có thể thay mạng orchestrator bằng một tên overlay. Cần tuân thủ mô hình mạng của nền tảng thực tế.

### 16.5 Công cụ build ứng dụng bằng Dockerfile/BuildKit

Network của **container runtime** và network được sử dụng trong **quá trình build** không phải một. BuildKit có tùy chọn/quy tắc network cho các bước `RUN` khi build; image cuối có thể được triển khai trên bridge/host/none/overlay độc lập với cách builder đã tải dependency.

Không chèn token vào build args hay cố cấp host network cho build chỉ để giải quyết truy cập package registry mà chưa xem proxy, secret mount và chính sách mạng builder. Hãy xác minh bước nào cần kết nối mạng và chỉ cấp phạm vi phù hợp.

## 17. Checklist trước khi đưa mạng container vào vận hành

### Thiết kế

- [ ] Đã xác định đúng số Docker hosts và có/không Docker Swarm.
- [ ] Có sơ đồ những service cần gọi nhau và những dịch vụ cần tiếp nhận traffic từ ngoài.
- [ ] Chọn **bridge** cho ứng dụng một host khi không có yêu cầu đặc biệt.
- [ ] Chỉ chọn **host** khi cần chia sẻ stack mạng và chấp nhận rủi ro/cổng chung.
- [ ] Chọn **none** cho job thật sự không cần mạng, không coi đây là sandbox tuyệt đối.
- [ ] Chỉ chọn **overlay** khi có hạ tầng Swarm/underlay đáp ứng và đã bảo vệ các cổng liên node.
- [ ] Cấu hình DNS/service name/alias thay vì IP container cứng.
- [ ] Chỉ publish port cần thiết, chọn host IP và firewall hợp lý.
- [ ] Xem giới hạn OS, Docker Desktop, rootless và image platform.
- [ ] Đảm bảo image/service có healthcheck/logging/metrics phù hợp.

### Nghiệm thu

- [ ] `docker network inspect` xác nhận đúng driver, scope và endpoints.
- [ ] Tra DNS từ **đúng container/network** thành công.
- [ ] Thử TCP/HTTP tới **đúng port và listener** thành công.
- [ ] Kiểm tra host-to-container chỉ hoạt động ở các cổng dự kiến.
- [ ] Xác nhận network isolation hợp lý: database không bị publish không cần thiết.
- [ ] Với overlay, kiểm tra vị trí task thực và traffic xuyên node, không chỉ task running.
- [ ] Đo latency, packet loss, MTU và tài nguyên theo nhu cầu.
- [ ] Kiểm tra khả năng phục hồi khi container/task recreate, DNS/IP đổi và node lỗi.
- [ ] Ghi lại cấu hình, phương án rollback và giới hạn được chấp nhận.

## 18. Câu hỏi tự kiểm tra

1. **Bridge driver thường dùng trong phạm vi nào?** Các container trên cùng một Docker Engine/host.
2. **Vì sao nên dùng user-defined bridge thay vì default bridge cho ứng dụng nhiều container?** Có DNS tên/alias thuận tiện và ranh giới network theo workload.
3. **Hai container cùng bridge có cần `-p` để gọi nhau không?** Thường không; chúng gọi cổng nội bộ qua tên/IP phù hợp trên network chung.
4. **`EXPOSE 8080` có tự publish HTTP ra host không?** Không. Cần cấu hình publish ở container/service nếu muốn đường vào đó.
5. **Tại sao API container gọi `localhost` không tới DB container khác?** Vì loopback của API nằm trong network namespace riêng.
6. **Host networking khác bridge về địa chỉ và port thế nào?** Tiến trình dùng network stack host; `-p` không áp dụng như bridge và có thể xung đột cổng host.
7. **Host network có tự cấp root/đặc quyền toàn host không?** Không; nó liên quan network namespace, nhưng giảm cô lập mạng và cần đánh giá quyền runtime.
8. **None có interface mạng nào?** Thường chỉ loopback trong namespace, không có endpoint IP ngoài do Docker cấu hình.
9. **None có ngăn container truy cập Unix socket được mount không?** Không; cần chính sách mount/permission riêng.
10. **Overlay được dùng chủ yếu ở đâu?** Swarm nhiều Docker nodes và các service/task cần một mạng logic xuyên host.
11. **Hai host có bridge cùng tên đã tạo một overlay chưa?** Chưa; tên trùng không thiết lập kết nối xuyên host.
12. **`--attachable` có ý nghĩa gì ở overlay?** Cho phép container độc lập tham gia network overlay khi Swarm/Engine hỗ trợ.
13. **Vì sao hai replicas Swarm không chắc nằm trên hai host?** Scheduler có thể đặt nhiều task trên cùng node tùy tài nguyên và constraint.
14. **Swarm ingress khác overlay ứng dụng thế nào?** Ingress phục vụ routing mesh khi publish service port; overlay ứng dụng dùng cho giao tiếp giữa các task/service.
15. **Cổng/giao thức nào thường quan trọng cho overlay data plane?** UDP 4789 cho VXLAN; còn có giao tiếp cluster TCP/UDP 7946 theo cấu hình phổ biến.
16. **Chỉ mở TCP 2377 có đủ để overlay data plane hoạt động không?** Không. Cần kiểm tra đường dữ liệu và firewall node-to-node.
17. **Overlay encryption có tự thay thế TLS ứng dụng không?** Không. Chúng bảo vệ những phạm vi khác nhau.
18. **Vì sao overlay có thể gặp vấn đề MTU?** Encapsulation thêm overhead, làm MTU hiệu dụng nhỏ hơn đường mạng bên dưới.
19. **Compose standalone thường tạo network gì?** Một user-defined network theo project, thường dùng bridge trên Engine độc lập.
20. **Container có thể tham gia nhiều bridge networks không?** Có trong điều kiện hỗ trợ; cần hiểu các endpoint/route và phân tách truy cập.
21. **Khi DNS phân giải tên dịch vụ đúng nhưng HTTP vẫn lỗi, kiểm tra gì?** Cổng/lắng nghe, endpoint, firewall/route, sức khỏe ứng dụng và logs.
22. **Docker context có quan trọng với xử lý lỗi port không?** Có, vì published port và host network thuộc Docker Engine đích, có thể ở máy từ xa.
23. **Chọn host có chắc tăng hiệu năng mọi workload không?** Không; phải benchmark và tính cả rủi ro vận hành/bảo mật.
24. **Một container dùng none có thể chạy job cần đọc/ghi volume không?** Có, nếu đã cấp mounts/permissions thích hợp và không cần mạng.
25. **Docker network driver có tự bảo vệ ứng dụng khỏi truy cập trái phép không?** Không; phải thêm authentication, TLS, firewall, policy và runtime security.

**Ghi nhớ:** **bridge** phù hợp các service trên một Docker Engine và cung cấp DNS trên user-defined networks; **host** dùng chung network stack host, đánh đổi cô lập và bỏ cơ chế publish cổng kiểu bridge; **none** loại bỏ kết nối IP thông thường nhưng không thay mọi biện pháp sandbox; **overlay** phục vụ service trên nhiều Docker hosts trong Swarm và phụ thuộc control plane, data plane, DNS, firewall/MTU. Hãy chọn driver từ **phạm vi kết nối cần thiết**, sau đó nghiệm thu bằng network inspect, DNS, TCP/HTTP test và quan sát thực tế thay vì chỉ nhìn trạng thái container running.

