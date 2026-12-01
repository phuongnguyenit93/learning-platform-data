# Tạo mạng riêng và kết nối hoặc ngắt kết nối container

## Bối cảnh và mục tiêu

Container thường cần trao đổi dữ liệu với các container khác: web server gọi API, API truy cập database, worker nhận việc từ message broker hoặc một công cụ kiểm thử gọi dịch vụ nội bộ. Nếu tất cả container đều dùng mạng mặc định mà không có cấu trúc rõ ràng, việc phân chia phạm vi giao tiếp, đặt tên dịch vụ và kiểm soát quyền truy cập sẽ khó quản lý.

Docker và Podman cho phép tạo **mạng riêng do người dùng quản lý** (user-defined network), sau đó gắn container vào mạng khi tạo hoặc kết nối/ngắt kết nối một container đang tồn tại. Với Docker user-defined bridge network, các container trong cùng mạng có thể phân giải tên container hoặc network alias qua DNS tích hợp của engine và giao tiếp bằng cổng dịch vụ bên trong container.

Mạng riêng tạo ra ranh giới giao tiếp ở lớp mạng. Container chỉ tham gia những mạng được gắn vào nó; hai container ở hai mạng riêng biệt thường không thể giao tiếp trực tiếp qua các địa chỉ nội bộ của mạng kia nếu không có một đường kết nối được cấu hình. Một container có thể tham gia nhiều mạng, ví dụ API nối với mạng frontend và mạng backend để làm cầu nối giữa web và database.

Bài học thuộc chương **Mạng container, DNS và công bố dịch vụ** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích vai trò của user-defined network và network namespace.
- Tạo, kiểm tra và xóa mạng riêng bằng Docker hoặc Podman.
- Phân biệt default bridge với user-defined bridge network.
- Kết nối container mới vào mạng khi tạo container.
- Kết nối hoặc ngắt kết nối container đang chạy mà không cần tạo lại container.
- Sử dụng container name và network alias để phân giải DNS trong mạng.
- Hiểu subnet, gateway, IPAM, địa chỉ động và địa chỉ tĩnh.
- Phân chia frontend/backend network để giới hạn phạm vi giao tiếp.
- Phân biệt giao tiếp container-to-container với publish port ra host.
- Chẩn đoán lỗi DNS, route, bind address và network membership.

## Mạng riêng và network namespace

### Network namespace là ranh giới mạng của container

Trên Linux, network namespace cung cấp một góc nhìn mạng riêng cho tiến trình. Một network namespace có thể có:

- Network interface riêng, chẳng hạn loopback và interface Ethernet eth0.
- Địa chỉ IPv4/IPv6 và bảng định tuyến riêng.
- Bảng neighbor/ARP và cấu hình mạng riêng.
- Socket và port namespace riêng.
- Quy tắc firewall và một số cấu hình mạng riêng.

Container thường được khởi chạy trong network namespace do runtime chuẩn bị. Các interface của container được kết nối với network driver, ví dụ bridge trên host. Container engine quản lý endpoint và cấu hình địa chỉ để các container tham gia cùng mạng có thể trao đổi dữ liệu.

Mô hình đơn giản:

    Host
    |
    +-- Bridge network: app-net
    |      |
    |      +-- veth <--> eth0 [Container API]
    |      |
    |      +-- veth <--> eth0 [Container Worker]
    |
    +-- Bridge network: data-net
           |
           +-- veth <--> eth0 [Container Database]

Mỗi container có network namespace riêng, nhưng các namespace được kết nối thông qua bridge network do engine quản lý. Việc cùng tham gia một bridge cho phép các endpoint liên lạc theo chính sách và cấu hình của network đó.

### User-defined network là gì?

User-defined network là mạng do người vận hành tạo và đặt tên thay vì chỉ sử dụng mạng mặc định được engine tạo sẵn. Với Docker, driver bridge là lựa chọn phổ biến cho các container chạy trên cùng một Docker host:

    docker network create app-net

Mạng này có tên app-net. Khi tạo container với tùy chọn network app-net, engine gắn endpoint của container vào mạng đó.

User-defined network giúp:

- Nhóm các container thuộc cùng một ứng dụng hoặc môi trường.
- Phân giải tên container và alias bằng DNS tích hợp trên user-defined network.
- Tách các nhóm container khỏi những mạng không cần thiết.
- Quản lý subnet, gateway, IP range và một số tùy chọn mạng.
- Kết nối hoặc ngắt kết nối container theo vòng đời mà không phải tạo lại container.

Network bridge do Docker tạo trên một host thường chỉ có phạm vi trên daemon/host đó. Để kết nối workload qua nhiều Docker host, cần cơ chế khác như overlay network trong Swarm hoặc hệ thống mạng của nền tảng điều phối. Tạo bridge network cùng tên trên hai host không làm chúng tự động trở thành một mạng chung.

## Default bridge và user-defined bridge

Docker thường có mạng bridge mặc định tên bridge. Container không chỉ định network thường được gắn vào mạng mặc định này, tùy cấu hình daemon và cách chạy.

User-defined bridge có một số ưu điểm quan trọng:

| Khả năng | Default bridge | User-defined bridge |
|---|---|---|
| Được tạo sẵn | Có | Người dùng tạo |
| DNS theo tên container | Hạn chế theo cơ chế legacy; thường cần cấu hình bổ sung | Có DNS tích hợp cho tên và alias trên mạng |
| Phân nhóm ứng dụng | Ít linh hoạt hơn | Có thể tạo nhiều mạng theo chức năng |
| Cấu hình subnet/gateway | Dựa vào cấu hình daemon mặc định | Có thể khai báo riêng khi tạo |
| Kết nối container đang chạy | Có thể thao tác với network nếu phù hợp | Hỗ trợ connect/disconnect rõ ràng |
| Cô lập nhóm dịch vụ | Khó quản lý theo từng ứng dụng | Dễ tách frontend, backend và data |

Với ứng dụng nhiều container, nên tạo user-defined network để service discovery theo tên và phân chia phạm vi giao tiếp rõ ràng.

Không nên nhầm default bridge với host network. Bridge tạo mạng ảo riêng và kết nối container qua bridge trên host. Host network cho container dùng network namespace của host trên Linux, làm thay đổi mức cô lập và cách xử lý port.

## Tạo mạng riêng bằng Docker

### Tạo bridge network cơ bản

Cú pháp:

    docker network create [OPTIONS] NETWORK

Tạo mạng:

    docker network create app-net

Nếu không chỉ định driver, Docker thường dùng bridge cho network cục bộ trên Linux. Kiểm tra danh sách:

    docker network ls

Xem chi tiết:

    docker network inspect app-net

Output inspect có thể cho biết driver, scope, subnet, gateway, tùy chọn IPAM và danh sách container endpoint đang tham gia mạng.

### Khai báo subnet và gateway

Có thể chỉ định dải địa chỉ:

    docker network create \
      --driver bridge \
      --subnet 172.28.0.0/16 \
      --gateway 172.28.0.1 \
      app-net

Docker IPAM cấp địa chỉ cho endpoint container từ subnet này. Gateway thường là địa chỉ bridge mà container dùng để gửi traffic ra khỏi subnet, theo cấu hình driver.

Chọn subnet cần tránh trùng với:

- Mạng LAN của host.
- VPN đang kết nối.
- Mạng Docker hoặc Podman khác.
- Dải mạng trong cloud/VPC.
- Mạng của Kubernetes hoặc các môi trường lab khác.

Nếu subnet trùng, route có thể trở nên mơ hồ hoặc lưu lượng đi sai đường. Không sao chép một dải IP ví dụ vào môi trường thật mà chưa kiểm tra route hiện có.

### Giới hạn IP range cấp phát

Có thể tạo subnet lớn nhưng giới hạn vùng IP dành cho container:

    docker network create \
      --driver bridge \
      --subnet 172.28.0.0/16 \
      --ip-range 172.28.5.0/24 \
      --gateway 172.28.0.1 \
      app-net

IP range là vùng IPAM dùng để cấp phát endpoint theo cấu hình. Việc chỉ định IP tĩnh cho container cần nằm trong subnet hợp lệ và không xung đột với endpoint khác.

### Mạng internal

Có thể tạo mạng internal:

    docker network create --internal backend-net

Tùy chọn internal giới hạn kết nối ra ngoài mạng theo hành vi của driver, phù hợp với một số mạng backend chỉ cần giao tiếp nội bộ. Nó không thay thế firewall, xác thực ở tầng ứng dụng hoặc chính sách bảo mật toàn hệ thống.

Nếu một container cần vừa tham gia mạng internal để truy cập database vừa tham gia mạng khác để nhận traffic từ frontend, có thể gắn container đó vào cả hai mạng. Cần thiết kế đường đi và quyền giao tiếp có chủ đích.

## Kết nối container vào mạng khi tạo

### Chọn network lúc docker run

Tạo API trong mạng riêng:

    docker run -d \
      --name api \
      --network app-net \
      nginx:alpine

Container api được gắn vào app-net ngay khi tạo. Nếu image chạy web server ở cổng 80, container khác trên cùng mạng có thể truy cập http://api:80 nếu server lắng nghe trên địa chỉ phù hợp.

Không cần publish host port chỉ để container khác trong cùng network giao tiếp với API.

### Đặt network alias

Có thể thêm alias cho endpoint:

    docker run -d \
      --name api-v2 \
      --network app-net \
      --network-alias api \
      nginx:alpine

Trong mạng app-net, alias api có thể được dùng để phân giải đến endpoint của container. Alias có phạm vi theo network; một container có thể có alias khác nhau trên các network khác nhau.

Tên container và alias là cơ chế service discovery tiện lợi, nhưng không phải địa chỉ IP cố định. Nếu container được thay thế hoặc endpoint thay đổi, DNS cập nhật theo trạng thái network của engine. Ứng dụng client nên xử lý reconnect và DNS refresh phù hợp, thay vì giả định IP luôn cố định.

### Kết nối container client

Chạy một container client trên cùng mạng:

    docker run --rm \
      --network app-net \
      alpine:3.20 \
      wget -qO- http://api

Lệnh wget gọi service theo tên api. Alpine có BusyBox wget trong image cơ bản; nếu image hoặc phiên bản khác không có công cụ này, dùng một image client có curl/wget phù hợp.

Nếu container client phân giải tên và nhận được response, điều đó xác nhận đường giao tiếp container-to-container trong mạng đang hoạt động ở thời điểm kiểm tra.

## Kết nối container đang chạy bằng docker network connect

Không phải lúc nào cũng cần xóa và tạo lại container để gắn nó vào một network khác. Docker cho phép kết nối endpoint của container hiện có:

    docker network connect NETWORK CONTAINER

Ví dụ:

    docker run -d --name worker alpine:3.20 sleep 3600

Container worker được tạo theo network mặc định của Docker. Sau đó gắn worker vào app-net:

    docker network connect app-net worker

Container worker hiện có thể tham gia app-net đồng thời vẫn giữ kết nối với network trước đó nếu network đó chưa bị ngắt.

Kiểm tra:

    docker network inspect app-net
    docker inspect worker

Trong output inspect của container, phần NetworkSettings.Networks cho biết các network mà container đang tham gia, địa chỉ endpoint và thông tin alias.

### Kết nối với alias

Có thể chỉ định alias khi kết nối:

    docker network connect \
      --alias background-worker \
      app-net \
      worker

Các container khác trong app-net có thể phân giải alias background-worker theo DNS của network. Alias chỉ có ý nghĩa trên network được gắn vào; không tự động xuất hiện trên mọi mạng mà worker tham gia.

### Đặt IP tĩnh khi kết nối

Nếu network có subnet phù hợp, có thể yêu cầu IP cụ thể:

    docker network connect \
      --ip 172.28.5.10 \
      app-net \
      worker

Chỉ dùng IP nằm trong subnet và vùng cấp phát phù hợp, chưa được endpoint khác sử dụng. IP tĩnh có thể hữu ích với hệ thống legacy cần địa chỉ ổn định, nhưng thường nên ưu tiên DNS name/alias để tránh phụ thuộc địa chỉ.

### Một container tham gia nhiều network

Ví dụ kiến trúc:

    frontend-net
       |
       +-- web
       |
       +-- api
              |
              +-- backend-net
                       |
                       +-- database

API tham gia cả frontend-net và backend-net. Web chỉ tham gia frontend-net; database chỉ tham gia backend-net. Cách phân chia này giảm phạm vi kết nối trực tiếp: web không cần tham gia mạng database nếu chỉ API truy cập dữ liệu.

Một container có nhiều interface cần được cấu hình route và bind address phù hợp. Không nên mặc định mọi traffic sẽ đi qua interface mà ứng dụng mong muốn; kiểm tra route trong network namespace khi có nhiều mạng.

## Ngắt kết nối container khỏi mạng

### Dùng docker network disconnect

Cú pháp:

    docker network disconnect NETWORK CONTAINER

Ví dụ ngắt worker khỏi app-net:

    docker network disconnect app-net worker

Container vẫn tồn tại và tiến trình bên trong vẫn chạy nếu nó còn một network khác hoặc không phụ thuộc network vừa ngắt. Network endpoint, IP và khả năng phân giải tên trên app-net bị loại bỏ.

Ngắt kết nối khỏi network không giống stop container. Nó không yêu cầu tiến trình chính kết thúc và không xóa filesystem hay container.

Có thể dùng tùy chọn -f để buộc ngắt trong một số trường hợp:

    docker network disconnect -f app-net worker

Chỉ dùng force khi hiểu trạng thái endpoint và lý do thao tác bình thường không thực hiện được.

### Điều gì xảy ra với kết nối đang mở?

Khi endpoint bị ngắt khỏi network, các kết nối mạng qua endpoint đó bị gián đoạn. Ứng dụng có thể nhận lỗi socket, timeout hoặc sự kiện connection reset tùy trạng thái và driver. Các kết nối mới đến endpoint qua network đã ngắt không còn được thiết lập.

Nếu container vẫn tham gia network khác, nó có thể tiếp tục giao tiếp qua các network còn lại. Ứng dụng cần xử lý lỗi kết nối và khôi phục session nếu workload yêu cầu.

### Xóa network sau khi ngắt endpoint

Một network chỉ có thể được xóa khi không còn endpoint container gắn vào. Trình tự thường dùng:

    docker network disconnect app-net api
    docker network disconnect app-net worker
    docker network rm app-net

Nếu endpoint vẫn tồn tại, docker network rm có thể báo network đang được sử dụng. Không cần xóa container chỉ để xóa network; có thể ngắt từng endpoint trước.

docker network prune xóa các network không còn được sử dụng theo điều kiện của engine. Đây là thao tác dọn dẹp diện rộng, nên chỉ dùng khi đã kiểm tra những network sẽ bị xóa.

## DNS và service discovery trong user-defined network

Docker cung cấp DNS tích hợp cho user-defined network. Container có thể dùng tên container hoặc alias để kết nối thay vì lưu IP động.

Ví dụ:

    docker network create app-net

    docker run -d \
      --name database \
      --network app-net \
      --network-alias db \
      postgres:16

    docker run --rm \
      --network app-net \
      alpine:3.20 \
      sh -c 'getent hosts database; getent hosts db'

Kết quả phân giải phụ thuộc DNS và công cụ có trong image. Một số image tối giản không có getent; có thể kiểm tra bằng nslookup nếu cài công cụ DNS phù hợp hoặc thử kết nối ứng dụng trực tiếp.

Tên DNS trong network không phải cơ chế xác thực. Bất kỳ container nào được phép tham gia network có thể có khả năng kết nối đến các port mà service lắng nghe. Vẫn cần xác thực, TLS, firewall và chính sách truy cập ở tầng ứng dụng khi dữ liệu yêu cầu bảo vệ.

### Alias có phạm vi theo network

Một service có thể có alias api trong frontend-net và alias internal-api trong backend-net. Client chỉ phân giải alias theo network mà nó cùng tham gia.

Nếu nhiều endpoint dùng chung alias trên cùng network, kết quả phân giải có thể trả nhiều địa chỉ hoặc thay đổi theo trạng thái endpoint. Không dùng alias trùng lặp nếu ứng dụng kỳ vọng một địa chỉ duy nhất.

### DNS cache ở client

Client runtime có thể cache DNS theo TTL hoặc theo cách triển khai riêng. Khi container được recreate hoặc endpoint đổi IP, client giữ kết quả cũ có thể tiếp tục kết nối sai địa chỉ. Ứng dụng nên có chính sách DNS refresh, retry có backoff và tái tạo connection pool khi cần.

## Phân biệt network connect với publish port

Kết nối container vào cùng network không tự publish cổng ra host. Hai thao tác giải quyết hai luồng traffic khác nhau.

| Nhu cầu | Cách thực hiện |
|---|---|
| Container A gọi container B cùng user-defined network | Gắn cả hai vào network và gọi bằng tên/alias cùng container port |
| Host gọi service trong container | Publish port bằng -p HOST_PORT:CONTAINER_PORT hoặc cơ chế tương ứng |
| Container chỉ cần truy cập backend nội bộ | Gắn container vào backend network, thường không publish host port |
| Chỉ cho phép host truy cập qua loopback | Publish host port trên 127.0.0.1 |
| Cho phép service ở nhiều network giao tiếp có chủ đích | Gắn endpoint vào nhiều network và cấu hình route/service phù hợp |

Ví dụ, API và database cùng ở backend-net có thể giao tiếp qua database:5432. Nếu chỉ API cần truy cập database, không cần publish 5432 ra host. Việc publish database port có thể mở rộng phạm vi tiếp xúc và cần được cân nhắc theo yêu cầu vận hành.

Ứng dụng phải lắng nghe trên địa chỉ phù hợp bên trong container. Nếu database chỉ bind 127.0.0.1 trong network namespace của nó, API ở container khác không thể kết nối đến socket loopback đó dù hai container cùng network.

## Phân chia mạng để giới hạn giao tiếp

Có thể dùng nhiều network để tách nhóm chức năng:

    Internet / Host
         |
       -p 8080
         |
       frontend-net
         |
         +-- web
         |
         +-- api
                |
             backend-net
                |
                +-- database
                +-- cache

Trong sơ đồ, web và api cùng frontend-net. API và database/cache cùng backend-net. Database không cần tham gia frontend-net nếu không có yêu cầu cụ thể.

Ví dụ tạo hai network:

    docker network create frontend-net
    docker network create --internal backend-net

Tạo database ở backend:

    docker run -d \
      --name database \
      --network backend-net \
      postgres:16

Tạo API tham gia backend trước:

    docker run -d \
      --name api \
      --network backend-net \
      my-api:1.0

Sau đó kết nối API vào frontend:

    docker network connect frontend-net api

Web chỉ tham gia frontend:

    docker run -d \
      --name web \
      --network frontend-net \
      -p 8080:80 \
      nginx:alpine

Mô hình này thể hiện việc API có hai endpoint mạng còn database chỉ có backend endpoint. Cấu hình thật cần bổ sung environment, secret, health check, persistent volume và chính sách truy cập phù hợp cho từng service.

### Network internal

backend-net được tạo với tùy chọn internal, giới hạn kết nối ra ngoài mạng theo cơ chế của driver. Điều này hữu ích cho database hoặc service chỉ cần giao tiếp với các container cùng mạng. Tuy nhiên, cần kiểm tra hành vi cụ thể của engine và host; internal network không phải thay thế cho firewall hoặc xác thực database.

## Quản lý mạng bằng Podman

Podman cung cấp các lệnh tương tự:

    podman network create app-net
    podman network ls
    podman network inspect app-net

Tạo container trên mạng:

    podman run -d \
      --name api \
      --network app-net \
      docker.io/library/nginx:alpine

Kết nối container đang chạy:

    podman network connect app-net worker

Ngắt kết nối:

    podman network disconnect app-net worker

Xóa mạng khi không còn endpoint:

    podman network rm app-net

Podman hỗ trợ nhiều backend và chế độ chạy rootless/rootful. Hành vi bridge, DNS, port forwarding và khả năng gắn mạng có thể khác theo phiên bản, hệ điều hành và network backend như Netavark. Hãy dùng podman network inspect và tài liệu của phiên bản đang cài để xác nhận driver, subnet, DNS và endpoint thực tế.

Trong môi trường rootless, user có thể có network stack và storage riêng. Network do user rootless tạo không nhất thiết giống network do Podman chạy rootful quản lý.

## Docker Compose và khai báo network

Với Docker Compose, có thể khai báo network ở cấp project:

    services:
      web:
        image: nginx:alpine
        ports:
          - "8080:80"
        networks:
          - frontend

      api:
        image: my-api:1.0
        networks:
          - frontend
          - backend

      database:
        image: postgres:16
        networks:
          - backend

    networks:
      frontend:
        driver: bridge
      backend:
        driver: bridge
        internal: true

Compose tạo network theo project và gắn service vào các network được liệt kê. Service có thể phân giải nhau bằng tên service trên network chung. Trong ví dụ, api có mặt ở cả frontend và backend; database chỉ ở backend.

Không cần dùng IP tĩnh trong Compose cho các service thông thường. DNS theo service name cho phép Compose thay container endpoint mà client vẫn dùng tên ổn định.

Khi chạy:

    docker compose up -d
    docker compose ps
    docker compose down

Compose tạo, kiểm tra và dọn các tài nguyên thuộc project theo cấu hình. docker compose down có thể xóa network do Compose tạo nếu network không được cấu hình external và không còn được sử dụng theo quy tắc của Compose. Hãy đọc cấu hình trước khi dọn trong môi trường chia sẻ.

## Các lựa chọn driver và phạm vi mạng

### Bridge

Bridge phù hợp với container trên cùng một Docker host. Nó kết nối các endpoint container qua bridge ảo trên host và có thể cung cấp NAT/port publishing cho traffic ra ngoài hoặc vào từ host theo cấu hình.

User-defined bridge thường là lựa chọn mặc định tốt cho ứng dụng nhiều container chạy trên một host.

### Overlay

Overlay network được dùng cho kết nối container qua nhiều Docker host trong các môi trường hỗ trợ như Swarm. Nó cần cấu hình control plane và data path phù hợp. Tạo bridge network cục bộ trên mỗi host không tạo được kết nối multi-host tương đương.

### Host

Host network cho container dùng network namespace của host trên Linux. Cách này bỏ qua một phần cô lập mạng của container và thường không dùng -p theo cơ chế bridge. Chỉ chọn khi workload có lý do rõ ràng cần host networking.

### None

Network mode none không gắn container vào mạng thông thường; loopback vẫn có thể tồn tại nhưng không có endpoint bridge mặc định. Phù hợp với workload không cần network hoặc cần kiểm soát kết nối ở cách khác.

Việc chọn driver cần dựa trên topology, phạm vi host, yêu cầu bảo mật, khả năng của nền tảng và cách vận hành. Không nên dùng overlay hoặc host chỉ vì tên driver nghe phù hợp; hãy xác định nhu cầu giao tiếp thực tế.

## Chẩn đoán lỗi kết nối và DNS

### Kiểm tra network tồn tại

    docker network ls
    docker network inspect app-net

Xác nhận network có đúng tên, driver, subnet và endpoint hay không. Nếu network không tồn tại, container có thể được tạo trên network khác hoặc lệnh connect thất bại.

### Kiểm tra container có tham gia network

    docker inspect api
    docker inspect worker

Tìm phần NetworkSettings.Networks và xác nhận cả hai container có endpoint trên cùng network. Một container có thể tham gia nhiều network; kiểm tra đúng network name.

### Kiểm tra DNS

Từ container client cùng network:

    docker exec worker getent hosts api

Nếu image không có getent, dùng công cụ DNS có sẵn hoặc chạy một container debug trên cùng network. Kiểm tra alias, tên container và network membership. DNS tích hợp user-defined bridge không áp dụng giống nhau trên default bridge legacy.

### Kiểm tra port và bind address

DNS phân giải đúng chưa đủ để chứng minh ứng dụng đang lắng nghe. Kiểm tra socket trong container server:

    docker exec api ss -lntp

Xác nhận port, protocol và bind address. Nếu service chỉ bind 127.0.0.1, container khác không thể kết nối đến IP endpoint của service.

### Kiểm tra route và subnet

    docker exec worker ip addr
    docker exec worker ip route

Nếu image không có iproute2, dùng container debug phù hợp hoặc kiểm tra endpoint từ host. Đảm bảo subnet không trùng với route khác và gateway đúng.

### Kiểm tra logs và trạng thái ứng dụng

    docker ps
    docker logs api
    docker inspect api

Container có thể đang chạy nhưng ứng dụng chưa sẵn sàng, đang crash loop hoặc lắng nghe port khác. Kiểm tra log và health status nếu có cấu hình health check.

### Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Container không resolve được tên service | Không cùng user-defined network, sai alias hoặc DNS/backend lỗi | docker network inspect, kiểm tra DNS |
| Resolve được tên nhưng connection refused | Service không lắng nghe, sai port hoặc bind loopback | ss -lntp, log ứng dụng |
| Container A truy cập được B nhưng host không truy cập được | Chưa publish port hoặc host binding/firewall không phù hợp | docker port, docker inspect, firewall |
| Connect báo network không tồn tại | Sai tên network hoặc network chưa được tạo | docker network ls |
| Disconnect báo endpoint không thuộc network | Nhầm container hoặc network | docker inspect, docker network inspect |
| Không xóa được network | Vẫn còn container endpoint đang gắn | Liệt kê endpoint, disconnect hoặc remove container |
| IP container thay đổi sau recreate | IPAM cấp địa chỉ động | Dùng DNS name/alias thay cho IP cố định |
| Hai host không liên lạc qua bridge cùng tên | Bridge network chỉ có phạm vi host/daemon | Dùng overlay hoặc giải pháp multi-host phù hợp |

## Bài thực hành tổng hợp

Mục tiêu là tạo network riêng, chạy API và client, kết nối một container đang chạy vào mạng rồi ngắt kết nối và quan sát thay đổi.

### Bước 1: Tạo mạng riêng

    docker network create \
      --driver bridge \
      --subnet 172.29.0.0/16 \
      --gateway 172.29.0.1 \
      app-lab

Kiểm tra:

    docker network inspect app-lab

Nếu dải 172.29.0.0/16 trùng với mạng đang dùng trong máy, chọn một subnet riêng khác trước khi chạy lab.

### Bước 2: Chạy API trong network riêng

    docker run -d \
      --name api-lab \
      --network app-lab \
      --network-alias api \
      nginx:alpine

API được gắn vào app-lab và có alias api. Nginx lắng nghe cổng 80 trong container.

### Bước 3: Kiểm tra từ client cùng network

    docker run --rm \
      --network app-lab \
      alpine:3.20 \
      wget -qO- http://api

Client phân giải api bằng DNS của user-defined network và gửi request đến cổng 80 của Nginx. Không cần publish host port để thực hiện phép thử này.

### Bước 4: Tạo worker trên network mặc định

    docker run -d \
      --name worker-lab \
      alpine:3.20 \
      sleep 3600

Worker được tạo mà không chỉ định app-lab nên ban đầu dùng network mặc định theo cấu hình Docker.

Kiểm tra network:

    docker inspect worker-lab

### Bước 5: Kết nối worker vào app-lab

    docker network connect \
      --alias worker \
      app-lab \
      worker-lab

Kiểm tra endpoint:

    docker network inspect app-lab
    docker inspect worker-lab

Thử truy cập API từ worker:

    docker exec worker-lab wget -qO- http://api

Worker hiện có thể phân giải api và kết nối đến Nginx qua app-lab.

### Bước 6: Ngắt worker khỏi app-lab

    docker network disconnect app-lab worker-lab

Kiểm tra lại:

    docker inspect worker-lab
    docker network inspect app-lab

Worker vẫn chạy, nhưng endpoint trên app-lab đã bị loại bỏ. Nó không còn dùng DNS và đường kết nối của app-lab. Nếu worker vẫn tham gia network khác, nó tiếp tục có kết nối qua network đó.

### Bước 7: Dọn dẹp

    docker rm -f worker-lab
    docker rm -f api-lab
    docker network rm app-lab

Xóa container trước để giải phóng endpoint, sau đó mới xóa network. Nếu network vẫn được sử dụng, engine sẽ từ chối xóa.

## Nguyên tắc thiết kế mạng container

- Tạo user-defined network riêng cho từng ứng dụng hoặc nhóm dịch vụ có cùng nhu cầu giao tiếp.
- Chỉ gắn container vào network mà nó cần.
- Dùng tên service hoặc network alias thay cho IP động.
- Chỉ dùng IP tĩnh khi có yêu cầu rõ ràng và đã quản lý IPAM.
- Không publish port chỉ để container trong cùng network giao tiếp với nhau.
- Giới hạn host binding và firewall theo phạm vi truy cập cần thiết.
- Tách frontend, backend và data network khi cần giảm phạm vi giao tiếp.
- Không coi DNS name là cơ chế xác thực; vẫn cần authentication và TLS.
- Kiểm tra subnet để tránh xung đột với LAN, VPN, cloud và các network khác.
- Dùng overlay hoặc giải pháp multi-host khi cần kết nối qua nhiều host.
- Khi ngắt endpoint, bảo đảm ứng dụng có retry/reconnect phù hợp.
- Trước khi xóa network, xác nhận endpoint và workload không còn phụ thuộc vào nó.

## Ghi nhớ

User-defined network tạo phạm vi giao tiếp có tên và cấu hình rõ ràng cho các container. Trên Docker user-defined bridge, DNS tích hợp cho phép container trong cùng mạng dùng tên hoặc alias để kết nối. Một container có thể được gắn vào network ngay khi tạo bằng tùy chọn network hoặc được thêm vào mạng đang tồn tại bằng docker network connect.

docker network disconnect loại bỏ endpoint khỏi network nhưng không dừng container. Network chỉ xóa được khi không còn endpoint sử dụng. Một container tham gia nhiều network có thể kết nối các nhóm dịch vụ theo kiến trúc frontend/backend, vì vậy cần kiểm soát membership để giảm phạm vi giao tiếp.

Kết nối container-to-container dùng tên/alias và container port; publish port bằng -p là nhu cầu riêng để host hoặc client bên ngoài truy cập. Khi chẩn đoán, kiểm tra network, endpoint, DNS, bind address, port, route và trạng thái ứng dụng. Thiết kế mạng theo nguyên tắc chỉ kết nối những service cần thiết và không dựa vào IP động khi DNS name có thể đáp ứng.
