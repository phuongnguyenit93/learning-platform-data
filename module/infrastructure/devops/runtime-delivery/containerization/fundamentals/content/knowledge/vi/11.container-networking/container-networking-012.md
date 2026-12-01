# Kết nối một container với nhiều mạng để tách luồng giao tiếp

## 1. Mục tiêu và phạm vi

Một ứng dụng chạy trong container thường cần giao tiếp với nhiều nhóm hệ thống: người dùng hoặc reverse proxy, dịch vụ nội bộ, cơ sở dữ liệu, message broker, hệ thống giám sát và các dịch vụ bên ngoài. Nếu tất cả container đều nằm trên cùng một mạng, các workload có thể nhìn thấy và kết nối đến nhau rộng hơn mức cần thiết. Khi số lượng dịch vụ tăng, việc quản lý địa chỉ, luồng truy cập và ranh giới tin cậy cũng trở nên khó khăn.

Docker cho phép một container kết nối đồng thời với nhiều network. Mỗi network cung cấp một phạm vi kết nối riêng; container được gắn vào nhiều network sẽ có các network interface tương ứng và có thể giao tiếp với các workload thuộc từng mạng. Cách tổ chức này thường được gọi là multi-homing.

Ví dụ, một API có thể tham gia mạng frontend để nhận request từ reverse proxy và mạng backend để truy cập database. Database chỉ tham gia backend nên không cần xuất hiện trên mạng frontend. Việc chia mạng giúp giới hạn phạm vi kết nối trực tiếp và làm rõ kiến trúc giao tiếp.

Bài học thuộc chương **Mạng container, DNS và công bố dịch vụ** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Kết nối container với nhiều mạng là kỹ thuật quan trọng để tổ chức luồng giao tiếp trong ứng dụng nhiều tầng.

Sau bài học, người học có thể:

- Giải thích cách một container tham gia nhiều Docker network.
- Thiết kế mạng riêng cho frontend, backend và data.
- Kết nối hoặc ngắt một container khỏi network đang chạy.
- Dùng DNS và network alias trong phạm vi từng mạng.
- Phân biệt kết nối nội bộ giữa container với port publishing ra host.
- Nhận diện ảnh hưởng của default route, network driver và ranh giới bảo mật.
- Khai báo nhiều mạng trong Docker Compose và hiểu mô hình tương ứng trong Kubernetes.

## 2. Network và endpoint trong Docker

### 2.1. Network là phạm vi kết nối

Docker network là đối tượng quản lý kết nối giữa các endpoint. Với network driver bridge trên một host Linux, Docker tạo hạ tầng mạng ảo để các container tham gia cùng network có thể giao tiếp. Mỗi container có một network endpoint trên network đó, thường được thể hiện bằng một interface trong network namespace của container.

Một container có thể tham gia nhiều network. Khi được kết nối vào network thứ hai, container nhận thêm endpoint và interface tương ứng. Các interface cùng tồn tại trong một network namespace của container, cùng với bảng định tuyến và cấu hình mạng của namespace đó.

~~~mermaid
flowchart TD
    C["Container API"] --> NS["Network namespace của API"]
    NS --> E1["eth0: endpoint trên frontend"]
    NS --> E2["eth1: endpoint trên backend"]
    E1 --> F["Network frontend"]
    E2 --> B["Network backend"]
    F --> P["Reverse proxy"]
    B --> DB["Database"]
~~~

Sơ đồ minh họa một API có hai interface. Tên interface thực tế phụ thuộc runtime và môi trường; không nên dựa vào tên eth0/eth1 cố định khi viết script. Hãy quan sát địa chỉ và route thực tế trong container.

### 2.2. Kết nối cùng network cho phép giao tiếp trực tiếp

Các container cùng tham gia một user-defined bridge network có thể giao tiếp qua địa chỉ IP nội bộ và thường có thể phân giải tên container hoặc network alias thông qua DNS tích hợp của Docker.

Không cần publish port ra host chỉ để một container khác trong cùng network truy cập dịch vụ. Ứng dụng chỉ cần lắng nghe trên interface phù hợp trong container và firewall/policy cho phép luồng giao tiếp.

Nếu hai container không có network chung, chúng thường không thể giao tiếp trực tiếp qua địa chỉ nội bộ của các user-defined network đó. Có thể kết nối một container vào thêm network chung hoặc thiết kế một điểm giao tiếp có kiểm soát.

### 2.3. Một container, nhiều network

Khi kết nối container vào nhiều network:

- Mỗi network tạo một endpoint riêng cho container.
- Container có thể nhận địa chỉ IP riêng trên từng network.
- DNS alias được đăng ký trong phạm vi network tương ứng.
- Container có thể giao tiếp với workload trên từng network mà nó tham gia.
- Bảng định tuyến quyết định đường đi cho lưu lượng IP.
- Việc gắn thêm network không tự động bật IP forwarding giữa các interface.

Container multi-homed có thể trở thành điểm nối giữa các vùng mạng nếu ứng dụng hoạt động như proxy, router hoặc bật forwarding. Vì vậy, thiết kế nhiều network phải đi cùng kiểm soát tiến trình, quyền và chính sách firewall.

## 3. Thiết kế phân tách frontend, backend và data

### 3.1. Mô hình ba vùng

Một mô hình phổ biến gồm:

- **Frontend network:** nơi reverse proxy hoặc gateway nhận kết nối từ phía ngoài và chuyển request đến ứng dụng.
- **Backend network:** nơi API giao tiếp với worker hoặc dịch vụ nghiệp vụ.
- **Data network:** nơi API hoặc worker truy cập database, cache hoặc message broker.

Ví dụ:

~~~mermaid
flowchart LR
    U["Client"] --> H["Host published port"]
    H --> P["Reverse proxy"]
    subgraph F["Frontend network"]
        P
        A["API"]
    end
    subgraph B["Backend network"]
        A
        W["Worker"]
    end
    subgraph D["Data network"]
        A
        DB["Database"]
        Q["Message broker"]
    end
~~~

Trong sơ đồ, API tham gia nhiều mạng để nhận request từ proxy và truy cập dịch vụ dữ liệu. Database chỉ tham gia data network; nó không cần endpoint trên frontend network. Worker có thể tham gia backend và data tùy nhu cầu.

### 3.2. Nguyên tắc phân quyền kết nối

Khi thiết kế, hãy lập ma trận luồng giao tiếp trước khi tạo network:

| Nguồn | Đích | Có cần kết nối? | Lý do |
|---|---|---|---|
| Client | Reverse proxy | Có | Nhận HTTPS hoặc request công khai |
| Reverse proxy | API | Có | Chuyển request vào ứng dụng |
| API | Database | Có | Đọc/ghi dữ liệu nghiệp vụ |
| API | Message broker | Theo nhu cầu | Gửi hoặc nhận message |
| Database | Reverse proxy | Không | Database không phục vụ request người dùng trực tiếp |
| Client | Database | Không | Tránh mở đường truy cập trực tiếp đến data tier |
| Worker | Database | Theo nghiệp vụ | Chỉ khi worker cần dữ liệu |
| Worker | API | Theo nghiệp vụ | Giao tiếp nội bộ có xác thực |

Mỗi container chỉ nên tham gia những network cần thiết cho chức năng của nó. Một dịch vụ có nhiều network không có nghĩa mọi network phải cho phép mọi cổng; ứng dụng vẫn cần xác thực và kiểm soát quyền ở tầng giao thức.

### 3.3. Multi-homing không tự biến container thành router

Docker gắn nhiều interface vào cùng network namespace nhưng không mặc định bật chức năng chuyển tiếp gói tin giữa các interface. Một container API thông thường chỉ nhận request trên một interface và gửi request khác qua interface thích hợp.

Tuy nhiên, nếu container chạy phần mềm proxy, router hoặc bật IP forwarding, nó có thể chuyển lưu lượng giữa các mạng. Khi đó, container trở thành điểm nối giữa các vùng tin cậy và cần được quản lý như một gateway: giới hạn port, kiểm soát route, xác thực, logging và quyền hệ thống.

## 4. Tạo các Docker network riêng

### 4.1. Tạo user-defined bridge network

Ví dụ tạo ba mạng trên một Docker host:

~~~bash
docker network create --driver bridge frontend
docker network create --driver bridge --internal backend
docker network create --driver bridge --internal data
~~~

Frontend network cho phép kết nối theo cấu hình bridge thông thường. Backend và data được tạo với tùy chọn internal để hạn chế kết nối ra ngoài qua các mạng này. Network internal vẫn cho phép các endpoint trong cùng network giao tiếp với nhau.

Tùy chọn internal không thay thế firewall của host, chính sách egress ở hạ tầng hoặc xác thực ở ứng dụng. Nếu một container tham gia cả internal network và một network khác có đường ra ngoài, lưu lượng đi ra có thể sử dụng network khác theo bảng định tuyến.

Có thể chỉ định subnet và gateway khi cần:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.10.0/24 \
  --gateway 172.30.10.1 \
  frontend
~~~

Không nên chọn subnet trùng với mạng LAN, VPN, cloud VPC hoặc các network Docker khác. Subnet bị chồng lấn có thể làm route mơ hồ và gây lỗi kết nối khó chẩn đoán.

### 4.2. Kiểm tra network

~~~bash
docker network ls
docker network inspect frontend
docker network inspect backend
docker network inspect data
~~~

docker network inspect hiển thị driver, subnet, gateway, tùy chọn và các container endpoint đang tham gia. Có thể dùng kết quả để xác minh database chỉ xuất hiện trên data network và API xuất hiện trên những mạng được dự kiến.

### 4.3. Chọn driver theo phạm vi triển khai

| Driver | Phạm vi và đặc điểm | Trường hợp thường gặp |
|---|---|---|
| bridge | Mạng ảo trên một Docker host | Tách frontend/backend/data trên một máy |
| overlay | Mạng nhiều host trong Docker Swarm | Kết nối service chạy trên nhiều node Swarm |
| macvlan | Gán địa chỉ MAC riêng để container xuất hiện trực tiếp trên mạng lớp 2 | Tích hợp workload với mạng vật lý có yêu cầu riêng |
| ipvlan | Chia sẻ hoặc quản lý địa chỉ lớp 2/lớp 3 theo chế độ driver | Môi trường cần kiểm soát địa chỉ và tích hợp hạ tầng |
| host | Container dùng network namespace của host | Workload đặc biệt cần mạng host; giảm mức cô lập mạng |

Đối với bài thực hành trên một host, user-defined bridge thường là lựa chọn phù hợp. Overlay yêu cầu môi trường điều phối tương ứng; macvlan/ipvlan cần hiểu thiết kế mạng vật lý và giới hạn của hạ tầng.

## 5. Kết nối một container với nhiều network

### 5.1. Tạo container trên network đầu tiên

Có thể chỉ định network ban đầu khi chạy container:

~~~bash
docker run -d \
  --name api \
  --network frontend \
  --network-alias api \
  registry.example.com/team/api:1.0
~~~

Container api tham gia frontend network và có alias api trong phạm vi network đó. Tùy cấu hình image, ứng dụng cần lắng nghe trên địa chỉ phù hợp, thường là 0.0.0.0 trong container nếu cần nhận kết nối từ endpoint khác.

### 5.2. Kết nối vào network thứ hai

Dùng docker network connect để gắn container đang chạy vào một network khác:

~~~bash
docker network connect --alias api backend api
~~~

Sau lệnh này, container api tham gia cả frontend và backend. Alias api được đăng ký trên backend network. Các container trong backend network có thể phân giải alias đó bằng DNS tích hợp của Docker.

Có thể thêm nhiều network lần lượt:

~~~bash
docker network connect data api
~~~

Nếu cần chỉ định IP tĩnh, network phải được tạo với subnet phù hợp và địa chỉ phải nằm trong dải hợp lệ, không xung đột với endpoint khác:

~~~bash
docker network connect --ip 172.30.30.10 data api
~~~

IP tĩnh làm cấu hình phụ thuộc vào sơ đồ địa chỉ và cần được quản lý tránh trùng lặp. Với phần lớn ứng dụng, dùng DNS service/container name hoặc alias ổn định thường dễ vận hành hơn.

### 5.3. Ngắt kết nối khỏi một network

Khi không còn cần một đường giao tiếp, có thể ngắt container khỏi network:

~~~bash
docker network disconnect frontend api
~~~

Container vẫn chạy nếu còn ít nhất một network được kết nối. Nếu ngắt network cuối cùng hoặc container không còn đường đến dependency cần thiết, ứng dụng có thể mất kết nối. Hãy cập nhật cấu hình ứng dụng và kiểm tra các luồng đang hoạt động trước khi disconnect trong production.

### 5.4. Kiểm tra endpoint và interface

~~~bash
docker network inspect frontend
docker network inspect backend
docker inspect api
~~~

Nếu image có công cụ iproute2, có thể kiểm tra bên trong container:

~~~bash
docker exec api ip address
docker exec api ip route
docker exec api cat /etc/resolv.conf
~~~

Image tối giản có thể không có shell hoặc lệnh ip. Khi đó, dùng docker inspect, docker network inspect, công cụ quan sát từ host hoặc một container chẩn đoán được gắn vào đúng network.

## 6. DNS và alias theo từng network

### 6.1. Phạm vi DNS

Trên user-defined bridge network, Docker cung cấp DNS tích hợp để các container tìm nhau bằng tên hoặc network alias. Việc phân giải chỉ có ý nghĩa trong phạm vi network mà các endpoint cùng tham gia.

Ví dụ, API có alias api trên frontend và backend. Một proxy ở frontend có thể phân giải api; database ở data không nhất thiết phân giải được api nếu không có network chung. Tương tự, API có thể phân giải db nếu database và API cùng tham gia data network và database có tên hoặc alias db trên mạng đó.

Alias có phạm vi theo network. Có thể đặt tên khác nhau cho cùng một container trên các mạng khác nhau để phản ánh vai trò kết nối, nhưng cần tránh tên gây nhầm lẫn.

### 6.2. Ví dụ kiểm tra DNS

Nếu image có công cụ DNS như getent hoặc nslookup:

~~~bash
docker exec proxy getent hosts api
docker exec api getent hosts db
~~~

Các lệnh chỉ thành công nếu proxy và api cùng network có alias api, hoặc api và db cùng network có alias db, và công cụ có trong image. Không nên giả định DNS của Docker hoạt động giống nhau trên default bridge cũ, user-defined bridge, overlay và các môi trường điều phối khác.

### 6.3. Không dùng IP container làm cấu hình lâu dài

Địa chỉ IP của endpoint có thể thay đổi khi container được tạo lại hoặc kết nối lại. Nên dùng tên service hoặc network alias cho kết nối nội bộ. IP tĩnh chỉ nên dùng khi có yêu cầu hạ tầng rõ ràng và có quản lý dải địa chỉ.

Trong ứng dụng, cấu hình hostname database có thể là db hoặc tên service tương ứng. Không nên lưu IP container tạm thời trong source code hoặc file cấu hình phát hành.

## 7. Default route và lưu lượng đi ra

Một container tham gia nhiều network có thể nhận nhiều interface và nhiều route. Bảng định tuyến quyết định interface nào được dùng cho từng đích. Với lưu lượng không có route cụ thể, default route có vai trò quan trọng.

Khi gắn nhiều network, cần kiểm tra:

- Network nào cung cấp default gateway.
- Các subnet có bị chồng lấn hay không.
- Ứng dụng có cần truy cập Internet hoặc dịch vụ ngoài không.
- DNS server nào được sử dụng.
- Có route cụ thể đến mạng riêng hoặc VPN không.
- Network nào được phép nhận traffic từ host hoặc bên ngoài.

Không nên giả định interface đầu tiên luôn là đường ra mong muốn. Docker có cơ chế lựa chọn gateway và có thể cấu hình ưu tiên gateway ở những phiên bản hỗ trợ. Hãy xem docker inspect và bảng route thực tế thay vì dựa vào thứ tự network connect.

Nếu API cần truy cập database trong internal network và gọi dịch vụ ngoài, có thể gắn thêm một network có đường ra được kiểm soát. Khi đó cần xác định rõ egress path và tránh để một network phụ vô tình mở đường truy cập ngoài dự kiến.

## 8. Phân biệt network nội bộ và port publishing

Kết nối container với network chung cho phép các endpoint giao tiếp bằng IP/port nội bộ. Port publishing lại tạo đường từ host đến cổng của container thông qua cơ chế NAT/proxy của Docker.

Ví dụ:

~~~bash
docker run -d \
  --name proxy \
  --network frontend \
  -p 127.0.0.1:8080:80 \
  nginx:1.27-alpine
~~~

Port 8080 trên loopback của host được chuyển đến port 80 của container proxy. Giới hạn bind vào 127.0.0.1 giúp cổng chỉ lắng nghe trên loopback host trong cấu hình này; nếu bind 0.0.0.0, cổng có thể được truy cập từ các interface host khác theo firewall và hạ tầng.

Các điểm cần phân biệt:

- Container cùng network có thể truy cập cổng ứng dụng nội bộ mà không cần publish.
- Publish port không tự làm container tham gia một network mới.
- Chỉ publish cổng cần thiết ra host.
- Không publish database chỉ để API trong cùng data network truy cập nó.
- Docker Compose ports công bố cổng host; expose chỉ mô tả cổng container cho cấu hình Compose và không tạo port mapping ra host.

Port publishing cần được xem như một quyết định mở đường truy cập, không phải bước bắt buộc cho mọi service.

## 9. Ví dụ hoàn chỉnh bằng Docker CLI

Mô hình gồm reverse proxy, API và database:

~~~bash
# Tạo các mạng
docker network create frontend
docker network create --internal backend
docker network create --internal data

# Khởi chạy database chỉ trên data network
docker run -d \
  --name db \
  --network data \
  --network-alias db \
  -e POSTGRES_PASSWORD=change-me \
  postgres:16

# Khởi chạy API trên frontend network trước
docker run -d \
  --name api \
  --network frontend \
  --network-alias api \
  -e DB_HOST=db \
  registry.example.com/team/api:1.0

# Kết nối API vào backend và data
docker network connect backend api
docker network connect data api

# Khởi chạy reverse proxy trên frontend
docker run -d \
  --name proxy \
  --network frontend \
  -p 8080:80 \
  nginx:1.27-alpine
~~~

Trong ví dụ, API tham gia cả frontend, backend và data; database chỉ tham gia data; proxy chỉ tham gia frontend. Có thể điều chỉnh theo kiến trúc thực tế. Ví dụ dùng mật khẩu minh họa để giải thích cấu hình; trong môi trường thật, dùng secret management phù hợp và không ghi credential cố định vào command history hoặc Dockerfile.

Kiểm tra network membership:

~~~bash
docker network inspect frontend
docker network inspect backend
docker network inspect data
docker inspect api
~~~

Dọn dẹp sau thực hành:

~~~bash
docker rm -f proxy api db
docker network rm frontend backend data
~~~

Chỉ xóa network sau khi các container đã rời khỏi mạng. Không chạy lệnh dọn dẹp trên workload thật nếu chưa xác nhận tên tài nguyên và tác động.

## 10. Khai báo nhiều network bằng Docker Compose

Compose cho phép định nghĩa network ở cấp project và gắn service vào một hoặc nhiều network. Ví dụ:

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    ports:
      - "8080:80"
    networks:
      - frontend

  api:
    image: registry.example.com/team/api:1.0
    environment:
      DB_HOST: db
    networks:
      - frontend
      - backend
      - data

  worker:
    image: registry.example.com/team/worker:1.0
    networks:
      - backend
      - data

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: change-me
    networks:
      - data

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
  data:
    driver: bridge
    internal: true
~~~

Trong ví dụ:

- proxy và api cùng frontend nên proxy có thể phân giải tên api.
- api và worker cùng backend nên có thể giao tiếp trong mạng nghiệp vụ.
- api, worker và db cùng data nên truy cập database qua tên db.
- db không tham gia frontend nên không có kết nối trực tiếp từ proxy qua network này.
- Chỉ proxy publish port 8080 ra host.

Khởi chạy và kiểm tra:

~~~bash
docker compose up -d
docker compose ps
docker network ls
docker compose exec api getent hosts db
~~~

Tên network thực tế thường được Compose tạo theo project name, vì vậy có thể có tiền tố project. Dùng docker compose config và docker network ls để kiểm tra cấu hình đã được phân giải.

Nếu một service cần truy cập Internet, hãy xem xét network egress riêng hoặc chính sách gateway phù hợp. Không nên gỡ internal chỉ để xử lý lỗi DNS hoặc lỗi route khi chưa xác định nguyên nhân.

## 11. Khác biệt giữa Docker networking và Kubernetes

Docker Engine cho phép kết nối trực tiếp một container vào nhiều network bằng docker network connect. Trong Kubernetes, mô hình cơ bản khác: các container trong cùng một Pod chia sẻ network namespace và địa chỉ IP của Pod. Các container trong Pod giao tiếp với nhau qua localhost và cùng dùng một tập interface của Pod.

CNI plugin cung cấp kết nối mạng cho Pod. Theo mô hình thông thường, mỗi Pod có một network attachment chính. Nếu cần nhiều network interface hoặc nhiều network attachment cho một Pod, cluster thường cần giải pháp bổ sung như Multus CNI cùng các network attachment definition và plugin tương ứng.

NetworkPolicy trong Kubernetes kiểm soát luồng ingress/egress ở cấp Pod theo khả năng của CNI plugin. Nó không đồng nghĩa với việc gắn thêm interface. Service cung cấp địa chỉ truy cập ổn định đến các Pod backend; DNS service discovery thường được dùng thay cho IP Pod thay đổi.

| Nhu cầu | Docker Engine | Kubernetes |
|---|---|---|
| Gắn workload vào nhiều mạng | docker network connect | Multi-network CNI, thường qua Multus |
| Phân giải service | DNS tích hợp trên user-defined network | DNS service trong cluster |
| Phân đoạn luồng | Tách Docker networks, firewall và chính sách host | NetworkPolicy và khả năng của CNI |
| Chia sẻ network namespace | Có thể cấu hình theo network mode | Các container trong cùng Pod chia sẻ network namespace |
| Công bố dịch vụ | Publish port hoặc kết nối nội bộ | Service, Ingress/Gateway hoặc host port theo nhu cầu |

Không nên chuyển nguyên cấu hình Docker Compose nhiều network sang Kubernetes và giả định mỗi container trong Pod có network độc lập. Cần thiết kế theo ranh giới Pod, Service, NetworkPolicy và khả năng multi-network của cluster.

## 12. Bảo mật khi dùng container multi-homed

Kết nối nhiều network giúp thu hẹp phạm vi giao tiếp trực tiếp, nhưng container tham gia nhiều vùng cũng trở thành điểm giao nhau giữa các vùng đó. Nếu container bị xâm nhập, kẻ tấn công có thể sử dụng các kết nối mà workload được phép để tiếp cận dịch vụ ở các mạng khác.

Các nguyên tắc cần áp dụng:

1. **Least connectivity:** chỉ gắn container vào network cần thiết cho chức năng của nó.
2. **Không dùng container làm router ngoài ý muốn:** không bật IP forwarding hoặc chạy proxy tùy tiện.
3. **Kiểm soát cổng ứng dụng:** chỉ lắng nghe và cho phép port thực sự cần.
4. **Giới hạn egress:** kiểm soát đường ra Internet, cloud metadata và hệ thống nội bộ.
5. **Xác thực giữa service:** network membership không thay thế authentication, authorization hoặc TLS.
6. **Không publish cổng dữ liệu:** database và broker chỉ mở trong network cần thiết trừ khi có yêu cầu rõ ràng.
7. **Theo dõi route và DNS:** kiểm tra thay đổi network, alias và default gateway.
8. **Quản lý quyền Docker:** quyền truy cập Docker daemon có thể tương đương quyền rất cao trên host; chỉ cấp cho người và pipeline cần thiết.
9. **Dùng network policy phù hợp:** kết hợp firewall host, chính sách cloud và cơ chế điều phối khi cần kiểm soát sâu hơn.

Một container kết nối frontend và backend có thể truy cập cả hai mạng, nhưng các container chỉ tham gia frontend không tự động được phép truy cập database nếu database chỉ ở backend/data. Đây là một ranh giới kết nối hữu ích, song vẫn cần xác thực và lọc traffic để bảo vệ dữ liệu.

## 13. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| API không truy cập được database | API chưa tham gia data network hoặc DNS alias sai | docker network inspect data, kiểm tra endpoint và DNS |
| Proxy không phân giải được tên API | Hai container không có network chung hoặc alias không tồn tại | Kiểm tra frontend membership và alias |
| Container có IP nhưng không ra Internet | Network internal, thiếu default route hoặc firewall chặn | Xem ip route, network driver và egress policy |
| Kết nối đi qua interface không mong muốn | Nhiều default route hoặc subnet chồng lấn | Xem bảng route và cấu hình gateway |
| Container không thể tham gia network | Network không tồn tại, driver không tương thích hoặc giới hạn endpoint | Xem lỗi docker network connect và inspect network |
| Publish port không truy cập được | Bind sai địa chỉ, firewall hoặc ứng dụng không lắng nghe | Kiểm tra docker port, host firewall và listener |
| Tên service phân giải sai | Alias trùng hoặc client đang ở network khác | Kiểm tra DNS scope và alias từng network |
| Database bị truy cập từ vùng ngoài dự kiến | Database được gắn thêm network hoặc port bị publish | Inspect network membership và port mapping |
| Compose tạo network có tên khác | Project name hoặc external network cấu hình khác | docker compose config và docker network ls |

Quy trình điều tra nên đi từ cấu hình đến đường đi thực tế:

1. Xác nhận container đang chạy và tên đúng.
2. Kiểm tra container tham gia network nào bằng docker inspect.
3. Kiểm tra endpoint, subnet và alias bằng docker network inspect.
4. Kiểm tra IP, route và DNS trong network namespace nếu có công cụ.
5. Kiểm tra ứng dụng đang lắng nghe đúng địa chỉ và port.
6. Kiểm tra firewall, port publishing và chính sách egress.
7. Thử kết nối từ một container chẩn đoán thuộc đúng network.

Không nên giải quyết lỗi kết nối bằng cách gắn mọi container vào mọi network. Cách đó có thể làm mất mục tiêu phân đoạn và khiến phạm vi truy cập rộng hơn.

## 14. Bài thực hành: tách mạng cho ứng dụng ba tầng

### Bước 1: tạo ba network

~~~bash
docker network create frontend
docker network create --internal backend
docker network create --internal data
~~~

### Bước 2: chạy database trên data

~~~bash
docker run -d \
  --name lab-db \
  --network data \
  --network-alias db \
  -e POSTGRES_PASSWORD=lab-password \
  postgres:16
~~~

### Bước 3: chạy API trên frontend rồi kết nối thêm backend và data

~~~bash
docker run -d \
  --name lab-api \
  --network frontend \
  --network-alias api \
  registry.example.com/team/api:1.0

docker network connect backend lab-api
docker network connect data lab-api
~~~

### Bước 4: chạy reverse proxy trên frontend

~~~bash
docker run -d \
  --name lab-proxy \
  --network frontend \
  -p 127.0.0.1:8080:80 \
  nginx:1.27-alpine
~~~

### Bước 5: quan sát membership

~~~bash
docker network inspect frontend
docker network inspect backend
docker network inspect data
docker inspect lab-api
~~~

Kết quả mong đợi: proxy chỉ tham gia frontend; database chỉ tham gia data; API tham gia cả ba mạng. Nếu image API không có công cụ DNS, dùng container chẩn đoán có công cụ phù hợp và kết nối nó vào network cần kiểm tra.

### Bước 6: kiểm tra và dọn dẹp

Xác nhận API có thể phân giải tên database trong data network và proxy có thể phân giải API trong frontend network. Xác nhận proxy không có endpoint trực tiếp trên data network. Sau khi hoàn tất:

~~~bash
docker rm -f lab-proxy lab-api lab-db
docker network rm frontend backend data
~~~

Bài thực hành sử dụng image minh họa; cần thay bằng image ứng dụng phù hợp nếu muốn kiểm tra kết nối ở tầng giao thức thực tế. Không dùng mật khẩu mẫu trong môi trường thật.

## 15. Checklist thiết kế nhiều network

Trước khi triển khai, hãy xác nhận:

- Đã lập danh sách luồng giao tiếp hợp lệ giữa các service.
- Mỗi network có mục đích và phạm vi tin cậy rõ ràng.
- Container chỉ tham gia những network cần thiết.
- Database và broker không bị gắn vào frontend nếu không cần.
- Alias DNS được định nghĩa rõ và không trùng gây nhầm lẫn.
- Subnet không chồng lấn với LAN, VPN, VPC hoặc Docker network khác.
- Default route và egress path đã được kiểm tra.
- Port publishing chỉ mở các cổng cần thiết.
- Network internal được dùng đúng mục đích và không bị xem như firewall toàn diện.
- Container multi-homed không vô tình hoạt động như router.
- Ứng dụng có authentication, authorization và TLS phù hợp.
- Compose hoặc CNI/NetworkPolicy phản ánh đúng kiến trúc khi triển khai.
- Có log, metrics và quy trình kiểm tra DNS, route, endpoint khi xảy ra sự cố.

## 16. Kết luận

Một container có thể tham gia nhiều Docker network để giao tiếp với các nhóm workload khác nhau. Mỗi network tạo endpoint và phạm vi kết nối riêng; container multi-homed có thể truy cập các network mà nó tham gia. Cách tổ chức frontend, backend và data giúp database hoặc dịch vụ nhạy cảm không cần xuất hiện trên mạng dành cho request công khai.

Docker network connect và disconnect cho phép thay đổi membership trong vòng đời container; network alias cung cấp tên phân giải trong phạm vi mạng chung. Port publishing là cơ chế đưa cổng container ra host và không cần thiết cho giao tiếp nội bộ giữa các container cùng network. Bảng định tuyến, default gateway, DNS và network driver quyết định đường đi thực tế.

Nhiều network tạo ranh giới kết nối hữu ích nhưng không tự thay thế firewall, xác thực hoặc chính sách egress. Một container tham gia nhiều vùng phải được quản lý cẩn thận vì nó có thể trở thành điểm giao giữa các vùng tin cậy. Thiết kế tốt bắt đầu từ ma trận luồng giao tiếp, giới hạn network membership, kiểm tra route/DNS và xác minh hành vi trong môi trường triển khai thực tế.
