# Mạng container, bridge, chuyển tiếp cổng và phân giải tên

## Mạng là một phần của ranh giới container

Container đóng gói tiến trình và các phụ thuộc cần thiết để chạy ứng dụng. Trên Linux, container thường dùng các namespace để tạo góc nhìn riêng về tiến trình, mount, người dùng và mạng; cgroups giới hạn hoặc đo mức sử dụng tài nguyên. Vì vậy, hai container có thể chạy trên cùng kernel nhưng có network stack, interface, route và bảng socket khác nhau.

Mạng container phải giải quyết ba việc:

1. **Kết nối:** container giao tiếp với container khác, host và mạng bên ngoài như thế nào?
2. **Đưa dịch vụ ra ngoài:** một cổng trong container được truy cập từ host hoặc máy khác bằng cách nào?
3. **Tìm dịch vụ:** ứng dụng biết địa chỉ của database, API hoặc service khác bằng tên nào?

Trong bài này, Docker trên Linux được dùng làm ví dụ cụ thể. Các khái niệm network namespace, virtual Ethernet, bridge, routing và NAT cũng áp dụng cho nhiều nền tảng container khác, nhưng lệnh cấu hình, DNS và cách tích hợp firewall có thể khác nhau giữa Docker Engine, Podman, containerd/CNI, Kubernetes và Docker Desktop.

## Network namespace: mỗi container có góc nhìn mạng riêng

Một Linux network namespace có thể sở hữu các network interface, địa chỉ IP, bảng route, neighbor table, firewall rules và socket riêng. Khi tạo container với network namespace riêng, tiến trình trong container nhìn thấy stack mạng của namespace đó.

Container thường có interface loopback `lo` và một hoặc nhiều interface Ethernet ảo. Địa chỉ `127.0.0.1` trong container trỏ về chính network namespace của container. Vì vậy, `localhost` bên trong container A không phải localhost của container B hay của host.

Network namespace không phải một máy ảo có kernel riêng. Các container vẫn dùng kernel host; namespace tạo phạm vi hiển thị và quản lý riêng cho tài nguyên mạng. Điều này giúp container nhẹ, nhưng cũng có nghĩa một lỗi hoặc cấu hình sai ở lớp kernel/network host có thể ảnh hưởng nhiều container.

### Cặp virtual Ethernet (veth)

Một cặp `veth` hoạt động như một dây cáp Ethernet ảo có hai đầu. Packet gửi vào một đầu sẽ xuất hiện ở đầu kia. Khi Docker kết nối container vào bridge, một đầu veth được đặt trong network namespace của container, đầu còn lại ở network namespace host và được nối vào Linux bridge.

Ví dụ minh họa:

- container `web` có interface `eth0` với địa chỉ `172.20.0.2`;
- đầu veth phía host được nối vào bridge `br-app`;
- bridge có địa chỉ gateway `172.20.0.1`;
- route mặc định trong container trỏ đến `172.20.0.1`.

~~~mermaid
flowchart LR
    subgraph C["Network namespace: web"]
      A["eth0<br/>172.20.0.2"]
      L["lo<br/>127.0.0.1"]
    end
    V1["veth peer<br/>host side"] --- V2["Linux bridge port"]
    A --- V1
    V2 --- B["br-app<br/>172.20.0.1"]
    B --- R["Host routing / firewall"]
    R --- N["Mạng bên ngoài"]
~~~

Tên interface và dải IP trong sơ đồ chỉ là ví dụ. Docker có thể đặt tên bridge theo network ID và tên veth không có ý nghĩa ổn định; không nên viết automation phụ thuộc vào các tên ngẫu nhiên đó.

### Linux bridge hoạt động như switch lớp 2

Linux bridge kết nối nhiều interface ở lớp Ethernet. Nó học địa chỉ MAC nguồn, xây dựng forwarding database và chuyển frame đến cổng phù hợp. Nếu chưa biết MAC đích, bridge có thể flood frame trong phạm vi bridge theo quy tắc Ethernet.

Khi nhiều container tham gia cùng một user-defined bridge, mỗi container có một veth endpoint nối vào bridge. Các container có thể trao đổi frame trong mạng bridge đó. Nếu hai container cùng subnet, chúng thường dùng ARP (IPv4) hoặc Neighbor Discovery (IPv6) để tìm MAC của địa chỉ đích, sau đó bridge chuyển frame.

Bridge không tự biến các container thành các máy có kernel riêng. Nó chỉ cung cấp kết nối Ethernet ảo; IP stack, TCP/UDP socket và chính sách firewall vẫn do kernel host xử lý trong các network namespace tương ứng.

## Docker bridge network

Bridge là kiểu network phổ biến cho container trên một host Linux. Docker tạo một bridge ảo ở host và kết nối endpoint container vào bridge qua các cặp veth.

Có hai trường hợp cần phân biệt:

- **Default bridge** thường được Docker tạo sẵn với tên `bridge` và interface host thường là `docker0`.
- **User-defined bridge** do người vận hành tạo, có cấu hình subnet/gateway riêng và cung cấp DNS nội bộ để các container phân giải tên hoặc alias trên cùng network.

User-defined bridge thường là lựa chọn tốt cho các ứng dụng nhiều container trên cùng host vì có DNS service discovery và cho phép tách các nhóm workload thành các mạng riêng.

### Tạo và kiểm tra một bridge network

Tạo một network:

~~~bash
docker network create app-net
~~~

Xem danh sách và chi tiết:

~~~bash
docker network ls
docker network inspect app-net
~~~

Chạy hai container cùng tham gia network:

~~~bash
docker run -d --name api --network app-net nginx:alpine
docker run --rm -it --name debug --network app-net alpine:3.20 sh
~~~

Trong shell của `debug`, có thể kiểm tra:

~~~sh
ip addr
ip route
getent hosts api
wget -qO- http://api
~~~

Container `debug` có thể tìm `api` bằng tên vì cả hai cùng nằm trên user-defined bridge `app-net` và Docker cung cấp DNS nội bộ cho network đó. Ví dụ này giả định image Alpine có các tiện ích được dùng; nếu thiếu công cụ, cần cài thêm hoặc dùng image debug phù hợp.

Để kết nối một container đang chạy vào network:

~~~bash
docker network connect app-net existing-container
~~~

Để ngắt kết nối:

~~~bash
docker network disconnect app-net existing-container
~~~

Một container có thể có nhiều network interface nếu được kết nối vào nhiều network. Khi đó, route và metric quyết định đường đi cho traffic; không nên giả định mọi request sẽ đi qua interface được tạo đầu tiên.

### Default bridge và user-defined bridge

| Đặc điểm | Default bridge | User-defined bridge |
|---|---|---|
| Khởi tạo | Docker tạo sẵn | Người vận hành tạo |
| Phân giải tên container | Không có DNS tự động theo tên như user-defined bridge; cơ chế `--link` cũ không nên dùng cho thiết kế mới | Có DNS nội bộ theo tên và network alias |
| Cô lập nhóm ứng dụng | Tất cả container tham gia cùng default bridge chia sẻ miền kết nối đó | Có thể tạo nhiều bridge để tách nhóm dịch vụ |
| Cấu hình | Ít tùy chọn gắn trực tiếp vào network mặc định | Có thể đặt subnet, gateway, IP range, MTU và một số tùy chọn driver |
| Khuyến nghị | Tương thích và thử nghiệm đơn giản | Phù hợp hơn cho ứng dụng nhiều container |

Container trên cùng bridge có thể truy cập các cổng mà ứng dụng bên kia đang lắng nghe, ngay cả khi cổng đó không publish ra host. Publish port phục vụ truy cập qua host hoặc từ mạng ngoài; nó không phải điều kiện để hai container cùng network giao tiếp.

### Subnet, gateway và IP tĩnh

Khi tạo bridge, Docker thường cấp subnet và gateway tự động. Có thể chỉ định rõ:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.0.0/24 \
  --gateway 172.30.0.1 \
  app-static-net
~~~

Nếu cần địa chỉ cố định cho một endpoint:

~~~bash
docker run -d \
  --name api \
  --network app-static-net \
  --ip 172.30.0.10 \
  nginx:alpine
~~~

Địa chỉ IP tĩnh chỉ có ý nghĩa trong subnet của network đó và phải nằm trong dải được phép cấp, không trùng địa chỉ đã dùng. Trong nhiều ứng dụng, nên dùng DNS name hoặc alias thay vì gắn cấu hình vào IP container vì container có thể bị tạo lại và nhận địa chỉ khác.

Không nên chọn subnet trùng với LAN, VPN hoặc route đang có trên host. Nếu các dải mạng chồng lấn, route có thể đi sai interface hoặc container không truy cập được đích. Trên máy có nhiều VPN và mạng doanh nghiệp, cần kiểm tra bảng route trước khi tạo subnet.

## Đường đi của packet trong bridge network

Hiểu đường đi packet giúp xác định vấn đề nằm ở ứng dụng, network namespace, bridge, route, NAT hay firewall. Có ba luồng cơ bản: container đến container cùng bridge, container đi ra ngoài và bên ngoài truy cập cổng đã publish.

### Container đến container trên cùng bridge

Giả sử `api` có IP `172.20.0.2` và `db` có IP `172.20.0.3` trên cùng subnet:

1. Ứng dụng trong `api` gửi packet đến `172.20.0.3`.
2. Route trong network namespace cho biết đích nằm cùng subnet, nên container gửi frame đến MAC của `db`.
3. ARP hoặc Neighbor Discovery tìm MAC nếu cache chưa có.
4. Frame đi qua `eth0` của `api`, cặp veth và cổng tương ứng trên Linux bridge.
5. Bridge chuyển frame đến veth của `db`; packet xuất hiện ở interface `eth0` trong network namespace của `db`.
6. TCP/UDP stack của `db` chuyển dữ liệu đến socket đang lắng nghe.

Luồng này không cần publish port trên host. Nếu kết nối thất bại, kiểm tra hai container có thực sự cùng network, DNS trả về địa chỉ nào, ứng dụng có listen đúng interface/port và firewall có chặn traffic hay không.

### Container đi ra mạng bên ngoài

Khi container truy cập một IP ngoài subnet, nó gửi packet đến gateway của bridge:

1. Container tra route và chọn default gateway, ví dụ `172.20.0.1`.
2. Frame đi qua veth đến bridge và được chuyển đến interface gateway trên host.
3. Host thực hiện routing và kiểm tra chính sách firewall/forwarding.
4. Docker thường cấu hình source NAT (SNAT/MASQUERADE) để đổi địa chỉ nguồn private của container thành địa chỉ của host trên interface đi ra.
5. Packet đi ra mạng vật lý hoặc VPN theo route của host.
6. Khi phản hồi quay về, connection tracking nhận diện luồng và thực hiện dịch ngược NAT để chuyển packet về container.

~~~mermaid
flowchart LR
    C["Container<br/>172.20.0.2"] --> V["veth pair"]
    V --> B["Bridge<br/>172.20.0.1"]
    B --> F["Host routing<br/>firewall + conntrack"]
    F --> NAT["SNAT / MASQUERADE"]
    NAT --> E["Host uplink"]
    E --> X["Mạng bên ngoài"]
~~~

Source NAT cho phép nhiều container dùng địa chỉ private nhưng cùng đi ra ngoài qua địa chỉ của host. Thiết bị bên ngoài thường nhìn thấy kết nối đến từ địa chỉ host, không thấy trực tiếp địa chỉ private của container.

### Mạng bên ngoài truy cập container qua cổng publish

Địa chỉ IP bridge của container thường chỉ có thể định tuyến trong host hoặc các mạng đã có route phù hợp. Để người dùng truy cập dịch vụ qua địa chỉ host, Docker có thể cấu hình port publishing.

Ví dụ, container `web` lắng nghe TCP port 80 và publish ra host port 8080. Client truy cập `http://HOST:8080`; host chuyển tiếp kết nối đến `web:80`.

~~~mermaid
flowchart LR
    C["Client<br/>HOST:8080"] --> H["Host interface"]
    H --> D["DNAT / port forwarding"]
    D --> F["Host firewall + routing"]
    F --> B["Docker bridge"]
    B --> V["veth"]
    V --> S["Container<br/>172.20.0.2:80"]
~~~

Ở đường đi điển hình trên Linux, packet đến host port được Docker rule hoặc cơ chế proxy chuyển đến IP và port của container. Với NAT, destination address/port được đổi (DNAT), sau đó host forward packet qua bridge. Connection tracking theo dõi trạng thái để các packet trả về được dịch ngược đúng cách. Chi tiết có thể khác theo phiên bản Docker, backend firewall, cấu hình userland proxy và nền tảng chạy Docker.

Trong chế độ rootless, runtime có thể dùng helper mạng ở user space như RootlessKit, slirp4netns hoặc pasta tùy cấu hình. Đường đi packet và cách publish port khi đó có thể khác bridge NAT của Docker Engine chạy với quyền root. Khi chẩn đoán, cần xác định engine đang chạy rootful hay rootless và backend mạng thực tế.

## Chuyển tiếp cổng (port publishing)

Port publishing ánh xạ một cổng trên host đến một cổng trong container. Đây là cách phổ biến để đưa HTTP API, web server, database hoặc dịch vụ khác ra khỏi bridge network.

### Cú pháp Docker

Cú pháp tổng quát:

~~~text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

Ví dụ:

~~~bash
docker run -d \
  --name web \
  --network app-net \
  -p 8080:80 \
  nginx:alpine
~~~

Client trên host có thể truy cập `http://127.0.0.1:8080` hoặc địa chỉ host phù hợp. Docker chuyển traffic đến port 80 của container `web`.

Nếu không chỉ định `HOST_IP`, Docker thường publish trên mọi địa chỉ host phù hợp (`0.0.0.0` cho IPv4; cấu hình IPv6 có thể khác). Điều này có thể làm dịch vụ truy cập được từ các máy khác trong LAN hoặc từ Internet nếu firewall/router cho phép.

Để chỉ cho phép truy cập qua loopback của host:

~~~bash
docker run -d \
  --name local-api \
  -p 127.0.0.1:9000:9000 \
  my-api:latest
~~~

Lúc này, cổng host được bind vào IPv4 loopback. Client ở máy khác không thể truy cập qua địa chỉ LAN của host bằng mapping này. Nếu cần IPv6 loopback, phải cấu hình binding IPv6 tương ứng và kiểm tra hành vi của nền tảng.

### Một container, nhiều port

Có thể publish nhiều cổng trong cùng lệnh:

~~~bash
docker run -d \
  --name app \
  -p 8080:80/tcp \
  -p 8443:443/tcp \
  -p 5353:5353/udp \
  my-app:latest
~~~

Protocol mặc định thường là TCP nếu không chỉ định. UDP cần khai báo `/udp`; TCP và UDP là hai không gian cổng khác nhau. Một dịch vụ có thể cần publish cả hai nếu giao thức ứng dụng sử dụng chúng.

Có thể yêu cầu Docker chọn host port tự động:

~~~bash
docker run -d -p 80 nginx:alpine
docker port <container_name>
~~~

Khi chỉ khai báo container port, Docker cấp một host port khả dụng theo cơ chế của engine. Không nên đoán port được chọn; hãy xem kết quả bằng `docker port` hoặc `docker inspect`.

### `EXPOSE` khác `-p`

`EXPOSE 80` trong Dockerfile là metadata mô tả cổng mà ứng dụng trong image dự định lắng nghe. Nó không tự tạo NAT rule và không publish cổng ra host.

`-p 8080:80` hoặc trường `ports` trong Compose mới yêu cầu publish cổng. Một số công cụ có thể đọc metadata `EXPOSE` để gợi ý cấu hình, nhưng metadata không thay thế port publishing. Trường `expose` trong Compose cũng không publish cổng ra host; các container cùng network vẫn có thể kết nối trực tiếp đến cổng ứng dụng đang listen mà không cần khai báo `expose`.

### Ứng dụng phải listen trên interface phù hợp

Port publishing chỉ chuyển packet đến network namespace của container. Ứng dụng vẫn phải mở socket ở đúng port và địa chỉ bind.

- Nếu ứng dụng bind `0.0.0.0:8080` bên trong container, nó lắng nghe trên mọi IPv4 interface trong namespace.
- Nếu ứng dụng chỉ bind `127.0.0.1:8080` bên trong container, kết nối đến `eth0` của container có thể không được socket nhận. Publish host port không thay đổi địa chỉ bind của ứng dụng.
- Nếu ứng dụng chỉ listen IPv6, khả năng nhận IPv4 phụ thuộc socket option và cấu hình hệ thống.

Đây là nguyên nhân phổ biến khi mapping port đúng nhưng client vẫn nhận connection refused hoặc timeout. Hãy kiểm tra log ứng dụng và socket listener bên trong container.

### Kiểm tra port publishing

~~~bash
docker ps
docker port web
docker inspect web
~~~

Từ host, kiểm tra endpoint:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

Nếu cần phân biệt vấn đề ứng dụng với vấn đề network, kiểm tra listener trong container bằng công cụ có sẵn như `ss -lntup`, đọc log container và thử kết nối từ một container debug cùng network.

### Publish port và truy cập giữa container

Các container trên cùng user-defined bridge có thể gọi nhau bằng tên service và container port. Ví dụ, `api` gọi `http://web:80` nếu `web` đang ở cùng `app-net`. Không cần publish `80` ra host chỉ để `api` truy cập `web`.

Publish port có ý nghĩa khi traffic cần đi qua địa chỉ host, ví dụ từ trình duyệt trên máy host, từ máy khác trong LAN hoặc từ load balancer bên ngoài. Nếu publish một database port rộng ra host mà không cần thiết, bề mặt tấn công sẽ tăng.

### Host port collision

Một host IP/port/protocol chỉ có thể được một mapping chiếm tại một thời điểm theo cách bind thông thường. Nếu host port 8080 đã được tiến trình khác hoặc container khác sử dụng, lệnh publish có thể thất bại với lỗi port allocation/bind.

Có thể chọn host port khác, bind vào một địa chỉ host cụ thể khác hoặc dừng dịch vụ đang chiếm cổng nếu đó là quyết định vận hành phù hợp. Dùng port tự động giúp tránh xung đột trong môi trường thử nghiệm, nhưng ứng dụng gọi dịch vụ vẫn cần biết port được cấp.

## Phân giải tên và service discovery

IP của container có thể thay đổi khi container bị xóa, tạo lại hoặc kết nối vào network khác. Vì vậy, ứng dụng nên tìm dịch vụ bằng tên ổn định thay vì lưu IP động vào cấu hình.

Trên user-defined bridge, Docker cung cấp DNS nội bộ. Container có thể phân giải tên container hoặc network alias của endpoint trên cùng network. DNS resolver nội bộ của Docker thường xuất hiện trong `/etc/resolv.conf` dưới địa chỉ `127.0.0.11`. Resolver này xử lý tên nội bộ và chuyển tiếp truy vấn DNS bên ngoài theo cấu hình của engine.

### Tên container và network alias

Ví dụ `api-demo` và `db-demo` cùng ở `dns-demo-net`:

~~~bash
docker network create dns-demo-net
docker run -d --name db-demo --network dns-demo-net postgres:16
docker run -d --name api-demo --network dns-demo-net my-api:latest
~~~

Trong `api-demo`, ứng dụng có thể kết nối đến hostname `db-demo` trên cổng mặc định của PostgreSQL là 5432:

~~~text
postgresql://user:password@db-demo:5432/app
~~~

Tên `db-demo` được DNS nội bộ phân giải thành địa chỉ endpoint của container `db-demo` trên network chung. Khi container database được tạo lại và IP thay đổi, tên vẫn giữ nguyên; resolver trả về địa chỉ endpoint hiện tại khi được truy vấn lại.

Có thể gán alias theo network:

~~~bash
docker network connect --alias database dns-demo-net existing-db
~~~

Các container cùng network có thể sử dụng alias `database`. Alias chỉ có phạm vi trong network được gán; một container có thể có alias khác nhau trên các network khác nhau.

Không nên giả định hostname của container trên một network có thể được phân giải từ mọi network. Đây là một phần của phân đoạn mạng: service chỉ được khám phá từ các network mà nó tham gia, trừ khi có DNS hoặc cơ chế định tuyến khác được cấu hình.

### Default bridge không giống user-defined bridge

Default bridge không cung cấp DNS tự động theo tên container giống user-defined bridge. Cơ chế `--link` từng được dùng để chia sẻ thông tin kết nối, nhưng đã lỗi thời cho thiết kế mới. Nếu cần container-to-container discovery, hãy tạo user-defined bridge và kết nối các container vào đó.

### Kiểm tra DNS trong container

Các lệnh sau giúp kiểm tra resolver và kết quả phân giải:

~~~bash
cat /etc/resolv.conf
getent hosts db
nslookup db
~~~

Không phải image nào cũng có sẵn `getent` hoặc `nslookup`; có thể dùng container debug có công cụ DNS. `getent hosts` thường hữu ích vì đi qua cơ chế name service của hệ thống, có thể bao gồm `/etc/hosts` và DNS theo cấu hình NSS.

Kiểm tra DNS trả về IP nào và container có route đến IP đó không. Phân giải tên thành công chỉ xác nhận bước discovery; nó không chứng minh dịch vụ đang listen, port mở hoặc ứng dụng có thể xác thực.

### DNS bên ngoài và cấu hình resolver

Container cần phân giải tên Internet như `registry.example.com` hoặc `api.example.net`. Docker DNS nội bộ có thể chuyển tiếp truy vấn ngoài đến resolver được cấu hình cho host/engine. Tùy môi trường, `/etc/resolv.conf` trong container có thể được tạo, bind mount hoặc quản lý bởi runtime.

Có thể chỉ định DNS server khi chạy container:

~~~bash
docker run --dns 1.1.1.1 --dns 8.8.8.8 alpine:3.20
~~~

Chỉ dùng DNS resolver phù hợp với chính sách mạng. DNS công cộng có thể không phân giải tên nội bộ của doanh nghiệp; nếu ứng dụng cần split-horizon DNS, VPN hoặc private zone, phải dùng resolver được phép truy cập các zone đó.

Các tùy chọn `--dns-search` và `--dns-option` điều chỉnh search domain và resolver options. Search domain có thể khiến tên ngắn được thử dưới nhiều suffix; điều này tiện trong một số môi trường nhưng có thể tạo truy vấn không mong muốn hoặc làm chậm phân giải khi cấu hình sai.

### `/etc/hosts` và `extra_hosts`

Có thể thêm một ánh xạ tĩnh vào `/etc/hosts` của container bằng `--add-host`:

~~~bash
docker run --add-host=legacy-db:192.0.2.25 my-app:latest
~~~

Trong Docker Compose, dùng `extra_hosts`. Cách này phù hợp cho một số endpoint cố định hoặc môi trường thử nghiệm. Không nên dùng IP động của container làm ánh xạ tĩnh vì file hosts không tự cập nhật khi endpoint đổi địa chỉ.

### Hostname của host và `host.docker.internal`

`localhost` trong container luôn trỏ về chính container. Muốn container gọi một dịch vụ đang chạy trên host, cần dùng địa chỉ có thể định tuyến đến host từ container.

Docker Desktop cung cấp tên `host.docker.internal` trong nhiều cấu hình. Trên Docker Engine Linux, có thể cần thêm ánh xạ `host-gateway`:

~~~bash
docker run --add-host=host.docker.internal:host-gateway my-app:latest
~~~

Hành vi phụ thuộc nền tảng và phiên bản Docker. Dịch vụ trên host cũng phải listen trên interface mà container truy cập được và firewall host phải cho phép kết nối. Nếu dịch vụ chỉ bind vào `127.0.0.1` của host, container thường không thể truy cập nó qua interface bridge.

## Ví dụ ứng dụng nhiều dịch vụ với Docker Compose

Docker Compose tạo network cho project và kết nối các service vào network đó. Trong cấu hình mặc định, các service trong cùng project thường có thể tìm nhau bằng service name. Điều này giúp cấu hình ứng dụng dùng hostname ổn định như `db` hoặc `api`.

Ví dụ một web service gọi API, API gọi database:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    depends_on:
      - api
    networks:
      - frontend

  api:
    image: example/api:1.0
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"
    depends_on:
      - db
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: app
      POSTGRES_PASSWORD: change-me
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true

volumes:
  db-data:
~~~

Trong ví dụ:

- `web` và `api` cùng ở `frontend`, nên `web` có thể gọi hostname `api`.
- `api` và `db` cùng ở `backend`, nên `api` có thể kết nối đến `db:5432`.
- `web` không tham gia `backend`, nên không có kết nối trực tiếp qua bridge backend đến `db`.
- Chỉ `web` publish cổng 8080 ra loopback của host. `api` và `db` không publish port.
- `db-data` lưu dữ liệu bền vững qua vòng đời container.

`internal: true` tạo network không có đường ra ngoài theo cách thông thường qua gateway external của network đó. Nó giúp phân đoạn backend, nhưng không thay thế firewall host, quyền truy cập volume hoặc kiểm soát quyền trong database. Nếu backend cần truy cập một dịch vụ bên ngoài, phải thiết kế thêm đường mạng phù hợp.

Compose có thể tự tạo network mặc định nếu không khai báo network riêng. Service name là DNS name trong phạm vi network Compose tương ứng. Khi scale một service thành nhiều replica, DNS có thể trả về nhiều endpoint; ứng dụng cần có chiến lược retry, timeout và xử lý kết nối khi một replica bị thay thế.

### `depends_on` không đồng nghĩa service đã sẵn sàng

`depends_on` điều khiển thứ tự khởi tạo hoặc một số điều kiện phụ thuộc tùy cấu hình Compose. Nó không mặc nhiên bảo đảm database đã sẵn sàng nhận query ngay khi container bắt đầu chạy. Ứng dụng cần retry có backoff, timeout và health/readiness check phù hợp; database cũng cần thời gian phục hồi hoặc chạy migration.

Một container có thể đã có DNS record trước khi ứng dụng bên trong listen. Do đó, phân giải `db` thành công không phải bằng chứng database đã sẵn sàng.

## Các network driver và chế độ mạng khác

Bridge không phải lựa chọn duy nhất. Docker có nhiều network driver để phù hợp với phạm vi kết nối và cách tích hợp hạ tầng.

| Driver / mode | Phạm vi và cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| `bridge` | Mạng ảo lớp 2 trên một Docker host; container nối qua veth | Ứng dụng nhiều container trên cùng host |
| `host` | Container dùng network namespace của host, không có IP riêng theo kiểu bridge | Workload cần tích hợp trực tiếp với stack mạng host hoặc giảm lớp NAT |
| `none` | Không kết nối vào network ngoài; thường chỉ có loopback | Xử lý cô lập, tác vụ không cần mạng |
| `overlay` | Mạng phủ nối endpoint trên nhiều Docker host; thường dùng VXLAN và control plane của Swarm | Service phân tán trên nhiều node trong Docker Swarm |
| `macvlan` | Mỗi endpoint có MAC riêng và xuất hiện như thiết bị trên LAN | Tích hợp với mạng vật lý hoặc thiết bị cần địa chỉ lớp 2 riêng |
| `ipvlan` | Endpoint có địa chỉ IP riêng nhưng chia sẻ MAC theo chế độ cấu hình | Mạng có giới hạn số MAC hoặc cần kiểm soát L2/L3 |

### Host network

Khi dùng `--network host`, container chia sẻ network namespace của host trên nền tảng hỗ trợ. Container không có IP bridge riêng và ứng dụng bind cổng trực tiếp trên host. Port publishing bằng `-p` không có tác dụng theo cách bridge vì không có mapping host-to-container cần tạo.

Ví dụ:

~~~bash
docker run --network host my-metrics-agent:latest
~~~

Ứng dụng bên trong có thể listen trên `0.0.0.0:9100`; cổng đó chính là cổng host. Cần tránh xung đột với dịch vụ khác và xem xét quyền truy cập mạng vì mức cô lập giảm. Docker Desktop có cách triển khai host networking phụ thuộc phiên bản và cấu hình; không nên suy luận hành vi trên Linux native áp dụng nguyên vẹn cho Desktop.

### None network

`--network none` tạo container không tham gia mạng bên ngoài. Container thường chỉ có loopback. Đây là lựa chọn hữu ích cho tác vụ offline hoặc khi muốn tự thiết lập network interface bằng một quy trình riêng.

~~~bash
docker run --rm --network none alpine:3.20 ip addr
~~~

### Overlay network

Overlay tạo mạng logic trải qua nhiều Docker host. Trong Docker Swarm, overlay driver dùng thông tin control plane để phân phối endpoint và thường đóng gói traffic qua VXLAN giữa các node. Các node cần cho phép những cổng và giao thức mạng mà Swarm yêu cầu; firewall hoặc routing sai có thể làm endpoint ở node khác không liên lạc được.

~~~bash
docker swarm init
docker network create --driver overlay --attachable app-overlay
~~~

Container hoặc service được kết nối vào overlay có thể giao tiếp qua nhiều node theo chính sách của network. Overlay không chỉ là một bridge lớn; nó cần cơ chế encapsulation, phân phối trạng thái và xử lý MTU. Header VXLAN làm giảm MTU hữu dụng nếu đường truyền không được cấu hình phù hợp.

### Macvlan và ipvlan

`macvlan` tạo interface ảo với MAC riêng cho mỗi endpoint. Container có thể xuất hiện trên cùng broadcast domain như thiết bị vật lý và nhận IP từ dải LAN nếu cấu hình phù hợp. Điều này hữu ích khi tích hợp với thiết bị cũ hoặc hệ thống yêu cầu mỗi endpoint có địa chỉ MAC riêng.

Một giới hạn thường gặp là host và endpoint macvlan trên cùng host không tự động giao tiếp trực tiếp theo đường mặc định. Có thể cần tạo thêm macvlan interface ở host hoặc dùng một đường mạng khác. Switch vật lý cũng phải chấp nhận nhiều MAC phía sau một cổng.

`ipvlan` cho phép nhiều endpoint dùng chung MAC trong khi vẫn có IP riêng. Chế độ L2 tham gia broadcast domain; chế độ L3 dựa trên routing giữa các subnet. Lựa chọn macvlan hay ipvlan phụ thuộc khả năng của switch, thiết kế IP và yêu cầu tích hợp.

## Phân đoạn mạng và nguyên tắc bảo mật

Một network bridge user-defined tạo miền kết nối cho các endpoint tham gia. Nếu mọi container của một ứng dụng đều ở cùng bridge, chúng thường có thể truy cập cổng đang listen của nhau. Vì vậy, phân đoạn network là cách giảm số đường giao tiếp cần thiết.

Ví dụ, kiến trúc ba tầng có thể dùng:

- `frontend`: reverse proxy và web service;
- `backend`: API và database;
- `monitoring`: metrics collector và agent được phép quan sát các dịch vụ cần thiết.

Chỉ kết nối một service vào những network mà nó cần. Một API có thể tham gia cả `frontend` và `backend`; database chỉ tham gia `backend`. Điều này giảm khả năng một thành phần ở frontend truy cập trực tiếp database.

### Publish port là mở thêm đường vào

Khi publish `0.0.0.0:8080:80`, dịch vụ có thể được truy cập qua các interface host phù hợp. Firewall router, cloud security group và host policy quyết định traffic từ xa có đến được host hay không; việc publish không tự động có nghĩa Internet chắc chắn truy cập được.

Ngược lại, không publish không đồng nghĩa dịch vụ hoàn toàn riêng tư. Container cùng network, container có quyền cao trên host hoặc tiến trình host có route đến bridge vẫn có thể truy cập endpoint. Cần kết hợp network segmentation, firewall, authentication, TLS và least privilege.

### Những nguyên tắc thực hành

- Chỉ publish các cổng cần cho client bên ngoài.
- Khi chỉ cần truy cập local, bind host port vào `127.0.0.1` hoặc địa chỉ interface cụ thể.
- Không đưa database hoặc control plane ra mọi interface nếu không có yêu cầu.
- Tách frontend, backend và data tier theo network phù hợp.
- Dùng DNS service name thay cho IP container hard-code.
- Giới hạn quyền quản trị Docker socket; quyền điều khiển Docker Engine có thể tương đương quyền cao trên host.
- Dùng firewall host và cloud security group để giới hạn nguồn truy cập.
- Không coi `internal: true`, bridge riêng hoặc container network namespace là thay thế cho xác thực và phân quyền ứng dụng.
- Quản lý secret ngoài image và tránh đưa mật khẩu thật vào file Compose được commit.
- Theo dõi log, connection, DNS query và thay đổi network configuration.

### IPv4, IPv6 và MTU

Nhiều ví dụ Docker bridge mặc định dùng IPv4. Nếu bật IPv6, cần cấu hình subnet IPv6, gateway, forwarding và chính sách firewall tương ứng. Không nên giả định một port mapping IPv4 tự động thể hiện đúng hành vi IPv6; hãy kiểm tra địa chỉ bind và route trên cả hai stack.

MTU là kích thước payload tối đa của frame ở một liên kết. Overlay, VPN hoặc encapsulation có thể làm giảm MTU hiệu dụng. Nếu packet lớn bị drop hoặc kết nối treo ở một số kích thước, hãy kiểm tra MTU, Path MTU Discovery và ICMP cần thiết cho việc phát hiện đường truyền.

## Chẩn đoán mạng container theo từng lớp

Khi một ứng dụng không kết nối được, hãy kiểm tra từ lớp thấp đến cao. Điều này giúp tránh thay đổi ngẫu nhiên nhiều cấu hình cùng lúc.

### 1. Kiểm tra trạng thái network và endpoint

~~~bash
docker network ls
docker network inspect app-net
docker inspect api
docker inspect db
~~~

Xác nhận cả hai container đang chạy, có endpoint trong đúng network, có IP và alias dự kiến. Nếu container bị recreate, IP có thể đã đổi.

### 2. Kiểm tra interface và route trong container

~~~bash
docker exec api ip addr
docker exec api ip route
docker exec api cat /etc/resolv.conf
~~~

Nếu image không có `ip`, `ss` hoặc công cụ debug, có thể chạy container chẩn đoán trên cùng network. Kiểm tra interface có trạng thái UP, địa chỉ có thuộc subnet và default route có gateway hợp lệ.

### 3. Kiểm tra phân giải tên

~~~bash
docker exec api getent hosts db
~~~

Nếu tên không phân giải:

- xác nhận `api` và `db` cùng user-defined network;
- kiểm tra alias và tên service;
- kiểm tra `/etc/resolv.conf`;
- kiểm tra DNS server nội bộ và các tùy chọn DNS;
- xác nhận ứng dụng không dùng cache DNS cũ quá lâu.

Nếu DNS trả IP nhưng kết nối thất bại, tiếp tục kiểm tra route, port listener và firewall. DNS không kiểm tra sức khỏe dịch vụ.

### 4. Kiểm tra listener và giao thức

~~~bash
docker exec db ss -lntup
docker logs db
~~~

Xác nhận ứng dụng listen trên đúng port và interface. Kiểm tra TCP hay UDP, địa chỉ bind, readiness và log lỗi. Với database, kiểm tra thêm cấu hình chỉ cho phép local connection hoặc yêu cầu TLS/authentication.

### 5. Kiểm tra kết nối từ đúng network

Có thể dùng một container debug tham gia network:

~~~bash
docker run --rm -it --network app-net nicolaka/netshoot
~~~

Trong container debug, dùng `getent`, `dig`, `nc`, `curl`, `ip route` hoặc `tcpdump` nếu image có công cụ tương ứng. Thử từ một endpoint cùng network giúp phân biệt lỗi container-to-container với lỗi publish port trên host.

### 6. Kiểm tra host port và firewall

~~~bash
docker port web
docker ps
~~~

Trên Linux host, có thể kiểm tra socket và firewall bằng công cụ phù hợp như `ss`, `nft`, `iptables` hoặc `ip route`. Docker có thể tạo rule NAT/filter tự động; chỉnh sửa rule trực tiếp mà không hiểu chuỗi xử lý có thể làm hỏng kết nối container. Backend iptables/nftables và cách Docker tích hợp thay đổi theo phiên bản/cấu hình.

Nếu host local truy cập được nhưng máy khác không truy cập được, kiểm tra host binding, firewall, cloud security group, router/NAT và đường đi từ mạng client. Nếu host cũng không truy cập được, kiểm tra mapping, listener trong container và rule forwarding trước.

### 7. Quan sát packet

`tcpdump` có thể giúp xác định packet biến mất ở đâu. Có thể bắt trên interface bridge, veth hoặc interface uplink tùy quyền và công cụ:

~~~bash
sudo tcpdump -ni any host 172.20.0.2
~~~

Cần nhớ interface veth có thể được đặt tên động. Khi bắt packet, kiểm tra cả request và response, địa chỉ nguồn/đích, port, SYN/SYN-ACK/RST đối với TCP và ICMP báo lỗi. Không nên suy luận rằng không thấy packet trên một interface nghĩa là packet chưa đến host; NAT, offload và vị trí capture có thể ảnh hưởng những gì quan sát được.

## Các lỗi thường gặp và cách suy luận

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| `Could not resolve host` | Khác network, sai service name/alias, DNS resolver lỗi | `docker network inspect`, `/etc/resolv.conf`, `getent hosts` |
| `Connection refused` | Không có listener, sai port, ứng dụng bind loopback trong container | `ss -lntup`, log ứng dụng, port cấu hình |
| Kết nối bị timeout | Firewall drop, route sai, container không cùng network, dependency không phản hồi | `ip route`, firewall, thử từ container debug |
| Container gọi `localhost` nhưng không thấy service khác | `localhost` trỏ về chính container | Dùng service name hoặc hostname/IP có thể định tuyến |
| Host truy cập được nhưng máy khác không vào được | Publish chỉ bind loopback, firewall hoặc router chặn | `docker port`, host IP binding, firewall |
| Mapping port đúng nhưng vẫn lỗi | Sai container port, ứng dụng chỉ listen `127.0.0.1`, sai protocol | Listener, TCP/UDP và log |
| Tên service phân giải sang IP cũ | Client cache DNS hoặc kết nối giữ lâu; endpoint đã thay thế | Query lại DNS, reconnect, kiểm tra endpoint |
| Container không ra Internet | DNS, default route, IP forwarding, NAT hoặc firewall host | `ip route`, resolver, forwarding và NAT |
| Chỉ lỗi với packet lớn | MTU hoặc Path MTU Discovery | MTU interface, ICMP và capture packet |
| Service khởi động cùng lúc bị lỗi kết nối | Dependency chưa sẵn sàng dù DNS đã có | Health check, readiness, retry/backoff |

### Ví dụ điều tra: API không kết nối được database

Giả sử API dùng `DATABASE_HOST=db`, `DATABASE_PORT=5432` nhưng log báo timeout.

Một trình tự kiểm tra hợp lý:

1. Dùng `docker network inspect backend` để xác nhận `api` và `db` cùng tham gia network `backend`.
2. Từ `api`, dùng `getent hosts db` để xác nhận tên phân giải được.
3. Dùng `ip route` để kiểm tra subnet và route.
4. Trong `db`, dùng `ss -lntup` để xác nhận PostgreSQL listen trên port 5432 và không chỉ bind vào loopback.
5. Dùng container debug trên `backend` để thử kết nối TCP đến `db:5432`.
6. Kiểm tra log database, firewall host và chính sách network.
7. Nếu database mới khởi động, kiểm tra readiness và thêm retry có backoff ở client.

Nếu `getent` không tìm thấy `db`, vấn đề nằm ở discovery hoặc network membership. Nếu tên phân giải được nhưng TCP bị từ chối, tập trung vào listener và port. Nếu TCP bắt tay được nhưng login thất bại, network đã hoạt động; tiếp tục kiểm tra credential, database name, TLS và quyền truy cập.

## Những hiểu lầm thường gặp

- **“Container nào cũng có thể gọi nhau bằng IP.”** Chỉ khi có đường mạng và chính sách cho phép; IP cũng có thể thay đổi khi container được tạo lại.
- **“Mọi bridge đều có DNS theo tên container.”** DNS nội bộ theo tên là đặc điểm của user-defined bridge; default bridge có hành vi khác.
- **“Phải publish port để container khác truy cập.”** Container cùng network thường gọi trực tiếp container port mà không cần host publishing.
- **“EXPOSE mở cổng trên host.”** EXPOSE là metadata; `-p` hoặc Compose `ports` mới publish.
- **“Port mapping sẽ sửa địa chỉ bind của ứng dụng.”** Mapping không thay đổi socket listener; ứng dụng phải listen trên interface có thể nhận traffic.
- **“localhost trong container là host.”** Nó trỏ về loopback của chính container.
- **“Không publish nghĩa là không thể truy cập.”** Container cùng network và host có route vẫn có thể truy cập dịch vụ.
- **“Tên service luôn có cùng một IP.”** DNS name ổn định hơn IP; endpoint IP có thể đổi sau khi recreate.
- **“depends_on bảo đảm database sẵn sàng.”** Thứ tự khởi tạo không thay thế readiness check và retry.
- **“Host network chỉ là bridge nhanh hơn.”** Host mode chia sẻ network namespace của host và làm giảm mức cô lập mạng.
- **“Network namespace là ranh giới bảo mật hoàn chỉnh.”** Namespace hỗ trợ cô lập nhưng cần kết hợp capability, seccomp, firewall, cgroup và quyền host.
- **“NAT và firewall luôn được cấu hình giống nhau.”** Chi tiết phụ thuộc runtime, phiên bản, backend firewall và nền tảng.

## Ghi nhớ

Mạng container trên Linux dựa trên network namespace để tạo network stack riêng, cặp veth để nối endpoint và Linux bridge để chuyển frame giữa các container trên cùng host. Container cùng user-defined bridge có thể giao tiếp bằng IP hoặc tên; Docker DNS nội bộ giúp dùng service name ổn định dù IP endpoint thay đổi.

Bridge thường dùng routing và SNAT/MASQUERADE để container đi ra ngoài. Port publishing dùng mapping host port đến container port, thường qua DNAT/forwarding hoặc proxy tùy cấu hình. `EXPOSE` chỉ mô tả metadata; `-p` và Compose `ports` mới yêu cầu publish. Ứng dụng phải listen trên địa chỉ và port phù hợp bên trong container.

DNS service discovery, network alias và Compose service name giúp các thành phần tìm nhau mà không hard-code IP. Tách frontend/backend bằng các network riêng giảm đường giao tiếp cần thiết. Host, none, overlay, macvlan và ipvlan giải quyết các yêu cầu khác nhau về cô lập, phạm vi kết nối và tích hợp hạ tầng.

Khi chẩn đoán, đi theo thứ tự: network membership và endpoint, interface/route, DNS, listener, kết nối từ cùng network, port publishing, firewall/NAT và packet capture. Kết hợp network segmentation, publish tối thiểu, firewall, xác thực, TLS và least privilege để vận hành mạng container an toàn.
