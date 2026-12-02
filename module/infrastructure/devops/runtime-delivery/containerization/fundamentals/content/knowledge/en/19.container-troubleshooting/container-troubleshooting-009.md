# Lỗi DNS, sai mạng và dùng localhost khi kết nối service khác

## Bối cảnh và mục tiêu

Một ứng dụng trong container thường cần kết nối đến database, cache, message broker hoặc API của một service khác. Lỗi kết nối có thể xuất hiện dưới nhiều dạng: tên service không phân giải được, kết nối bị từ chối, kết nối chờ hết thời gian, ứng dụng gọi nhầm địa chỉ localhost hoặc hai container không nằm trong cùng mạng.

Những lỗi này thường bắt nguồn từ việc nhầm lẫn giữa các phạm vi mạng:

- Network namespace của từng container.
- Mạng bridge hoặc network do người vận hành tạo trong Docker.
- Mạng và DNS service discovery của Docker Compose.
- Pod network trong Kubernetes.
- Địa chỉ loopback của host và địa chỉ loopback bên trong container.
- Port ứng dụng lắng nghe bên trong container và port được publish ra host.

Trong Linux, mỗi network namespace có giao diện mạng, route table, socket và loopback riêng. Vì vậy, localhost bên trong container trỏ về chính network namespace đó. Hai container độc lập thường không thể dùng localhost để gọi nhau. Trong Docker, các container cần cùng một user-defined network để dùng DNS theo tên container hoặc network alias. Trong Compose, các service trên cùng project network có thể tìm nhau bằng service name. Trong Kubernetes, các container thuộc cùng Pod chia sẻ network namespace, còn các Pod khác thường giao tiếp qua Pod IP hoặc Service DNS.

Bài học thuộc chương **Chẩn đoán các lỗi container thường gặp** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích localhost và loopback trong network namespace.
- Phân biệt địa chỉ container, địa chỉ host và địa chỉ service.
- Hiểu Docker bridge network, user-defined network và DNS tích hợp.
- Dùng service name và network alias để kết nối container.
- Nhận diện lỗi do hai container không cùng network.
- Phân biệt container port với host published port.
- Kiểm tra DNS, route, listener và firewall theo thứ tự.
- Hiểu Docker Compose service discovery và các network riêng.
- Phân biệt kết nối giữa container, giữa Pod và từ Pod ra host.
- Dùng Service DNS, namespace và targetPort trong Kubernetes.
- Phân biệt NXDOMAIN, connection refused và timeout.
- Xây dựng quy trình chẩn đoán từ DNS đến TCP và ứng dụng.

## localhost luôn thuộc về network namespace hiện tại

### Loopback là gì?

Địa chỉ loopback thường là 127.0.0.1 cho IPv4 và ::1 cho IPv6. Tên localhost thường được ánh xạ đến các địa chỉ này trong file hosts hoặc cơ chế phân giải tên của hệ điều hành.

Loopback cho phép một tiến trình kết nối đến một socket đang lắng nghe trong cùng network namespace mà không cần đi qua giao diện mạng vật lý. Mỗi network namespace có loopback interface riêng.

Khi chạy một container thông thường, runtime tạo hoặc tham gia một network namespace riêng. Vì vậy:

    Container A:
      localhost -> network namespace A

    Container B:
      localhost -> network namespace B

Nếu ứng dụng trong Container A gọi localhost:5432, nó đang tìm một tiến trình lắng nghe port 5432 trong chính Container A. Nó không tự động tìm PostgreSQL ở Container B.

Đây là nguyên nhân phổ biến khiến cấu hình database host là localhost hoạt động khi ứng dụng chạy trực tiếp trên máy developer nhưng thất bại sau khi ứng dụng được đưa vào container riêng.

### Sơ đồ phạm vi loopback

    Host network namespace
      127.0.0.1
          |
          +-- Docker bridge / veth
                    |
          +---------+---------+
          |                   |
    Container A          Container B
    netns A              netns B
    127.0.0.1            127.0.0.1
    app:8080             db:5432

Loopback của A và B là hai phạm vi độc lập. Kết nối A đến B cần địa chỉ có thể định tuyến trong mạng chung hoặc một endpoint được publish/forward phù hợp.

### Khi nào localhost có thể dùng được?

Có một số trường hợp localhost là đúng:

- Ứng dụng kết nối đến sidecar hoặc proxy trong cùng container.
- Hai tiến trình chạy trong cùng container và cùng network namespace.
- Hai container thuộc cùng một Pod Kubernetes vì các container trong Pod chia sẻ network namespace.
- Container dùng host network, nên network namespace của container gắn với namespace mạng host; khi đó localhost có thể trỏ đến host loopback. Cấu hình này làm giảm mức cô lập mạng và cần được lựa chọn có chủ đích.

Không được suy rộng trường hợp Kubernetes Pod sang Docker Compose. Hai service Compose thường là hai container với network namespace riêng, kể cả khi chúng được định nghĩa trong cùng một file Compose.

### Kiểm tra địa chỉ loopback

Trong container:

    ip addr show lo
    ip route
    cat /etc/hosts

Có thể kiểm tra socket đang lắng nghe:

    ss -lntp

Nếu image không có ip hoặc ss, dùng một image chẩn đoán phù hợp hoặc kiểm tra từ host/runtime. Không cài thêm công cụ vào image production chỉ để chạy thử một lần nếu có thể dùng ephemeral debug container hoặc container toolbox riêng.

## Docker network và phạm vi DNS

### Default bridge và user-defined bridge

Docker Engine thường có network bridge mặc định tên bridge. Container gắn vào default bridge có thể giao tiếp qua địa chỉ IP nếu firewall và cấu hình cho phép. Tuy nhiên, cơ chế phân giải tên container tự động không giống user-defined bridge; liên kết tên trên default bridge có thể cần legacy link hoặc cấu hình khác.

User-defined bridge network cung cấp DNS tích hợp để container trên cùng network có thể tìm nhau bằng tên container hoặc network alias.

Tạo một mạng riêng:

    docker network create app-net

Chạy database:

    docker run -d \
      --name db \
      --network app-net \
      -e POSTGRES_PASSWORD=lab-password \
      postgres:16

Chạy một container khác cùng mạng:

    docker run --rm \
      --network app-net \
      postgres:16 \
      pg_isready -h db -p 5432

Tên db được Docker DNS phân giải trong phạm vi network app-net. Container chỉ tham gia app-net mới sử dụng được tên này qua DNS tích hợp.

### Kiểm tra network membership

Liệt kê mạng:

    docker network ls

Xem chi tiết:

    docker network inspect app-net

Trong output, kiểm tra Containers để biết container nào đang tham gia, IPAddress được gán và các network options.

Xem network của một container:

    docker inspect --format '{{json .NetworkSettings.Networks}}' api

Nếu API và database không cùng network, DNS alias của database có thể không phân giải từ API. Nếu một container gắn nhiều network, nó có thể nhìn thấy các service khác nhau theo từng mạng.

### Kết nối hoặc ngắt kết nối container khỏi network

Kết nối container đang tồn tại:

    docker network connect app-net api

Ngắt kết nối:

    docker network disconnect app-net api

Thay đổi membership có thể làm thay đổi khả năng phân giải tên và đường đi mạng. Khi chẩn đoán, hãy kiểm tra network thực tế thay vì chỉ nhìn file cấu hình dự kiến.

Không nên kết nối mọi container vào một mạng dùng chung nếu không cần. Chia mạng theo trust boundary giúp giảm khả năng một service không liên quan truy cập các endpoint nội bộ khác.

### Network alias

Một container có thể có alias trong phạm vi network:

    docker run -d \
      --name postgres-primary \
      --network app-net \
      --network-alias=db \
      postgres:16

Service khác có thể gọi db nếu cùng app-net. Alias hữu ích khi tên container thay đổi hoặc cần một tên ổn định cho service.

Nếu nhiều container cùng đăng ký một alias, DNS có thể trả về nhiều địa chỉ hoặc hành vi phân phối phụ thuộc runtime. Không dùng alias trùng nhau nếu không chủ động thiết kế nhiều replica và cơ chế load balancing.

## Docker Compose service discovery

### Service name là hostname trong network Compose

Compose thường tạo một network mặc định cho project. Các service được nối vào network đó có thể tìm nhau bằng service name.

Ví dụ:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: db
          DB_PORT: "5432"
        depends_on:
          - db

      db:
        image: postgres:16
        environment:
          POSTGRES_PASSWORD: lab-password

Trong ví dụ, api kết nối database bằng hostname db và port 5432. Không dùng localhost:5432 vì database chạy trong container khác.

Compose có thể tạo network tên theo project, thường có hậu tố _default. Tên thực tế phụ thuộc project name và cấu hình network. DNS service discovery hoạt động giữa các service cùng network.

### Service name khác container name và project name

Service name là khóa trong phần services của Compose. Container name có thể được tạo tự động theo project/service/index hoặc được cố định bằng container_name. Project name dùng để nhóm tài nguyên Compose.

Trong giao tiếp service-to-service, ưu tiên dùng service name hoặc network alias thay vì hard-code container IP. IP container có thể thay đổi khi service được recreate hoặc scale.

Ví dụ:

    services:
      api:
        image: my-api:1.0
        networks:
          - frontend
          - backend

      db:
        image: postgres:16
        networks:
          - backend

      proxy:
        image: nginx:alpine
        networks:
          - frontend

    networks:
      frontend:
      backend:

api có thể tìm db qua backend, còn proxy không tham gia backend nên không thể dùng DNS/network đó để gọi db trực tiếp. Cách chia này thể hiện ranh giới truy cập theo chức năng.

### Compose nhiều project hoặc external network

Mỗi Compose project thường có network mặc định riêng. Hai project khác nhau sẽ không tự động phân giải service name của nhau chỉ vì chúng chạy trên cùng Docker host.

Nếu cần giao tiếp giữa các project, tạo một external network có tên ổn định:

    docker network create shared-services

Trong project A:

    networks:
      shared-services:
        external: true
        name: shared-services

    services:
      api:
        image: my-api:1.0
        networks:
          - shared-services

Trong project B, khai báo cùng external network và gắn service database vào đó. Khi hai container thực sự tham gia cùng mạng, alias/service name được đăng ký trong phạm vi mạng có thể được phân giải.

Không dùng tên network nội bộ do Compose tự sinh như một API ổn định giữa project nếu chưa cấu hình external network rõ ràng.

### depends_on không đảm bảo database đã sẵn sàng

depends_on có thể kiểm soát thứ tự tạo/khởi động service theo cấu hình Compose, nhưng dạng cơ bản không đảm bảo database đã sẵn sàng nhận kết nối.

Ứng dụng cần retry kết nối có backoff, hoặc Compose có thể dùng healthcheck và điều kiện service_healthy khi phù hợp:

    services:
      db:
        image: postgres:16
        healthcheck:
          test: ["CMD-SHELL", "pg_isready -U postgres"]
          interval: 5s
          timeout: 3s
          retries: 10

      api:
        image: my-api:1.0
        depends_on:
          db:
            condition: service_healthy

Healthcheck phải phản ánh readiness thực tế. Ngay cả khi db đã healthy lúc api khởi động, kết nối vẫn có thể bị gián đoạn sau đó; ứng dụng vẫn cần khả năng reconnect.

## Phân biệt container port và host published port

### Container-to-container dùng port bên trong service

Giả sử database lắng nghe TCP port 5432 trong container. API cùng network có thể kết nối:

    db:5432

Không cần publish port database ra host để API trong cùng network truy cập được.

Trong Docker Compose:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: db
          DB_PORT: "5432"

      db:
        image: postgres:16
        ports:
          - "15432:5432"

Ở đây:
- 5432 là port bên trong container database.
- 15432 là port trên host.
- API trong cùng network gọi db:5432.
- Công cụ chạy trên host có thể gọi localhost:15432 nếu port được bind vào loopback host.

Không cấu hình API gọi db:15432 trừ khi API thật sự đi qua host port mapping.

### ports và expose khác nhau

Trong Compose:

    ports:
      - "127.0.0.1:8080:80"

publish port 80 của container lên port 8080 trên loopback host. Binding vào 127.0.0.1 giới hạn truy cập qua host loopback theo cách triển khai Docker.

Thuộc tính expose ghi nhận hoặc tài liệu hóa port mà service cung cấp cho các service khác; nó không tạo host port mapping. Trên cùng network, container có thể kết nối tới port ứng dụng lắng nghe mà không cần khai báo expose.

### Ứng dụng phải bind đúng interface

Một ứng dụng bên trong container nếu chỉ bind vào 127.0.0.1:8080 thì chỉ nhận kết nối đến loopback trong chính container. Kết nối từ container khác qua địa chỉ container hoặc service DNS sẽ không đến được listener đó.

Để nhận kết nối từ interface mạng container, ứng dụng thường cần bind vào 0.0.0.0 cho IPv4 hoặc địa chỉ phù hợp cho IPv6:

    server.listen(8080, "0.0.0.0")

Trong một số framework, bind mặc định có thể là localhost. Hãy kiểm tra cấu hình host/listen address và socket thực tế:

    ss -lntp

Nếu output chỉ có 127.0.0.1:8080, service có thể không nhận kết nối từ container khác. Nếu lắng nghe 0.0.0.0:8080, nó nhận kết nối trên mọi IPv4 interface của network namespace, tùy firewall và policy.

## Kết nối từ container đến host

### Host loopback không phải container loopback

Từ bên trong container, localhost là container. Nếu cần gọi một service đang chạy trên host, localhost thường không đúng.

Trên Docker Desktop, tên host.docker.internal thường được cung cấp để container kết nối tới host. Trên Docker Engine Linux, khả năng phân giải tên này phụ thuộc phiên bản/cấu hình; có thể khai báo host-gateway:

    docker run --add-host=host.docker.internal:host-gateway ...

Sau đó container có thể dùng host.docker.internal cùng port mà service host đang lắng nghe trên interface có thể truy cập từ container.

Service host chỉ bind vào 127.0.0.1 trên host có thể không nhận kết nối từ địa chỉ gateway của container. Cần kiểm tra listener và firewall, đồng thời chỉ mở interface cần thiết.

### Container dùng host network

Với host networking trên Linux, container chia sẻ network namespace của host. Khi đó localhost trong container chính là loopback của host và container không có network namespace độc lập theo cách bridge thông thường.

Host network làm thay đổi mô hình cô lập, port binding và cách publish port. Không bật host network chỉ để né lỗi DNS hoặc localhost khi chưa hiểu tác động bảo mật và xung đột port.

## DNS bên trong container hoạt động ra sao?

### Docker embedded DNS

Trên user-defined network, Docker thường cung cấp embedded DNS resolver trong container, thường thấy ở địa chỉ 127.0.0.11 trong /etc/resolv.conf. Resolver này xử lý tên container và alias trong network, đồng thời chuyển tiếp truy vấn bên ngoài theo cấu hình DNS của Docker/host.

Kiểm tra:

    cat /etc/resolv.conf
    cat /etc/hosts

Địa chỉ 127.0.0.11 là resolver đặc biệt trong network namespace của container Docker. Không thay thế nó bằng DNS công cộng tùy tiện nếu container cần phân giải service name nội bộ.

### DNS search domain và tên đầy đủ

Trong Docker network, service name hoặc network alias thường đủ để tìm service cùng mạng. Trong Kubernetes, DNS có search domains cho namespace và cluster domain, cho phép dùng tên ngắn như db trong cùng namespace.

Một hostname đầy đủ của Kubernetes Service thường có dạng:

    service-name.namespace.svc.cluster.local

Tên cluster domain có thể được cấu hình khác, vì vậy cluster.local là mặc định phổ biến chứ không phải hằng số bắt buộc.

### NXDOMAIN, SERVFAIL và lỗi phân giải

Các dạng lỗi DNS thường gặp:

- NXDOMAIN: resolver trả lời tên không tồn tại trong vùng DNS mà nó truy vấn.
- SERVFAIL: resolver không thể hoàn tất truy vấn, có thể do upstream DNS hoặc cấu hình.
- Timeout: client không nhận phản hồi trong thời gian chờ.
- Kết quả IP sai: tên phân giải được nhưng trả về endpoint không mong muốn hoặc record cũ.

Không phải mọi lỗi kết nối đều là DNS. Nếu hostname phân giải thành IP nhưng TCP connection bị refused hoặc timeout, cần chuyển sang kiểm tra listener, route, firewall và port.

### Công cụ kiểm tra DNS

Nếu image có sẵn:

    getent hosts db
    nslookup db
    dig db

getent sử dụng cơ chế phân giải tên của hệ điều hành, gần với cách nhiều ứng dụng gọi resolver. nslookup và dig giúp quan sát câu trả lời DNS cụ thể.

Image tối giản có thể không cài các công cụ này. Có thể chạy container chẩn đoán cùng network:

    docker run --rm -it \
      --network app-net \
      nicolaka/netshoot \
      sh

Trong container chẩn đoán:

    getent hosts db
    dig db
    cat /etc/resolv.conf
    ip route

Chọn image chẩn đoán từ nguồn tin cậy và chỉ dùng trong môi trường được phép. Không cần thêm toolbox vào image ứng dụng production.

## Kubernetes: Pod network và Service DNS

### Các container trong cùng Pod chia sẻ network namespace

Kubernetes cấp một network namespace cho Pod. Các container trong cùng Pod chia sẻ IP và port space của Pod, nên có thể giao tiếp qua localhost.

Ví dụ:

    Pod api
      shared network namespace
        127.0.0.1
          |
          +-- app container :8080
          |
          +-- sidecar proxy :15000

App có thể gọi sidecar qua localhost:15000 nếu hai container cùng Pod và sidecar lắng nghe trên port đó.

Nếu hai container trong hai Pod khác nhau, localhost không thể kết nối qua lại. Chúng cần Pod IP hoặc Service DNS.

### Service cung cấp tên ổn định

Pod IP có thể thay đổi khi Pod được tạo lại. Kubernetes Service cung cấp địa chỉ ổn định và DNS name cho một nhóm endpoint.

Ví dụ Service:

    apiVersion: v1
    kind: Service
    metadata:
      name: database
      namespace: production
    spec:
      selector:
        app: database
      ports:
        - name: postgres
          port: 5432
          targetPort: 5432

Pod trong namespace production có thể kết nối:

    database:5432

Pod ở namespace khác có thể dùng:

    database.production:5432

Tên đầy đủ thường là:

    database.production.svc.cluster.local

Service DNS trỏ tới ClusterIP của Service (với ClusterIP service thông thường). Data plane của cluster chuyển tiếp kết nối tới một endpoint phù hợp.

### Kiểm tra EndpointSlice

Nếu DNS phân giải Service nhưng không kết nối được, kiểm tra Service có endpoint:

    kubectl get svc database -n production
    kubectl get endpointslice -n production \
      -l kubernetes.io/service-name=database

EndpointSlice rỗng có thể do selector không khớp Pod labels, Pod chưa Ready hoặc controller chưa cập nhật endpoint.

Kiểm tra:

    kubectl get pods -n production --show-labels
    kubectl describe svc database -n production

Đừng kết luận DNS hỏng nếu Service không có backend endpoint. Tên vẫn có thể phân giải đúng ClusterIP nhưng không có Pod nào nhận traffic.

### Port và targetPort trong Kubernetes

Trong Service:
- port là port mà client dùng để truy cập Service.
- targetPort là port trên Pod/container endpoint.
- nodePort, nếu có, mở port trên node để truy cập Service theo kiểu NodePort.

Ví dụ:

    ports:
      - port: 80
        targetPort: 8080

Client gọi database/api service qua port 80; backend Pod phải lắng nghe port 8080. Nếu targetPort sai, DNS vẫn phân giải nhưng kết nối có thể bị refused hoặc timeout.

### NetworkPolicy

Nếu DNS thành công nhưng kết nối bị timeout, NetworkPolicy có thể chặn ingress hoặc egress. Kiểm tra policy trong namespace:

    kubectl get networkpolicy -A
    kubectl describe networkpolicy POLICY_NAME -n production

NetworkPolicy enforcement phụ thuộc CNI plugin. Một số cluster không enforce NetworkPolicy nếu CNI không hỗ trợ hoặc chưa bật tính năng đó.

Chính sách có thể chặn:
- Egress từ Pod client tới Pod/Service đích.
- Ingress vào Pod backend.
- Truy cập DNS resolver nếu egress UDP/TCP port 53 không được cho phép.

Nếu policy default-deny egress, cần cho phép DNS và destination traffic theo yêu cầu. Không mở toàn bộ egress để xử lý tạm nếu có thể viết rule hẹp hơn.

## Phân loại lỗi theo triệu chứng

| Triệu chứng | Khả năng cần kiểm tra đầu tiên | Lệnh hoặc bằng chứng |
|---|---|---|
| Could not resolve host / NXDOMAIN | DNS name, network membership, search domain | getent, nslookup, dig, resolv.conf |
| Connection refused | Không có listener, bind sai interface, port sai | ss -lntp, curl/nc, inspect |
| Connection timed out | Route, firewall, NetworkPolicy, endpoint hoặc backend không phản hồi | ip route, network inspect, NetworkPolicy |
| Kết nối được IP nhưng không được hostname | DNS resolver, alias, namespace/search path | getent hosts, dig |
| Host gọi được service nhưng container không gọi được | Container route, DNS, network membership, bind host interface | ip route, host gateway, firewall |
| Container gọi localhost thành công nhưng service khác không gọi được | Ứng dụng chỉ bind loopback | ss -lntp, cấu hình listen address |
| Compose service gọi nhau không được | Service không cùng network, dùng sai tên/port | docker compose config, network inspect |
| Kubernetes Service DNS có IP nhưng không có traffic | EndpointSlice, selector, targetPort, policy | kubectl get svc/endpointslice |
| Chỉ một node hoặc một Pod gặp lỗi | Node-specific DNS, CNI, route, local firewall | Pod/node events, agent metrics |

### Connection refused khác timeout

Connection refused thường có nghĩa kết nối TCP đã đến đích nhưng không có listener chấp nhận trên địa chỉ/port đó hoặc có thiết bị chủ động từ chối. Nguyên nhân thường là sai port, app chưa start hoặc chỉ bind 127.0.0.1.

Timeout có thể xảy ra khi gói tin bị drop, route không đúng, firewall/NetworkPolicy chặn, endpoint không phản hồi hoặc network path gặp sự cố.

NXDOMAIN là lỗi phân giải tên. Nếu dùng IP trực tiếp mà kết nối vẫn timeout, DNS không phải nguyên nhân duy nhất.

## Quy trình chẩn đoán từ DNS đến ứng dụng

Không nên đổi DNS server hoặc mở toàn bộ port ngay khi thấy lỗi. Thực hiện theo các bước có thứ tự để xác định lớp nào gây lỗi.

### Bước 1: Xác định vị trí client và server

Ghi rõ:
- Client chạy trên host, container, Pod hay cùng Pod với server.
- Server là host process, container, Pod hay Service.
- Hai bên thuộc network nào và namespace nào.
- Hostname, port và protocol dự kiến.
- Lỗi xảy ra từ môi trường nào và bắt đầu khi nào.

Điều này ngăn nhầm localhost hoặc dùng địa chỉ chỉ có hiệu lực trong một namespace.

### Bước 2: Kiểm tra server có lắng nghe

Trong container/Pod server:

    ss -lntp

Xác nhận đúng port và interface. Nếu ứng dụng chỉ bind 127.0.0.1, client ở network namespace khác sẽ không thể kết nối qua IP container/Pod.

Nếu image không có ss, dùng công cụ chẩn đoán tương đương hoặc kiểm tra process/app config.

### Bước 3: Kiểm tra network membership và địa chỉ

Docker:

    docker network ls
    docker network inspect app-net
    docker inspect --format '{{json .NetworkSettings.Networks}}' api

Kubernetes:

    kubectl get pod -o wide -n production
    kubectl get svc -n production

Xác nhận client và server có đường mạng phù hợp. Với Docker, kiểm tra hai container có cùng user-defined network hay không. Với Kubernetes, kiểm tra Pod/Service và CNI policy.

### Bước 4: Kiểm tra DNS từ phía client

Trong chính container hoặc Pod client:

    cat /etc/resolv.conf
    getent hosts db
    nslookup db

Nếu không phân giải:
- Xác minh tên service hoặc alias có đúng không.
- Xác minh client và server có cùng Docker network không.
- Với Kubernetes, xác minh namespace và Service name.
- Kiểm tra DNS egress, CoreDNS/kube-dns và resolver config.
- Kiểm tra search domain và FQDN.

Không dùng kết quả DNS từ host để kết luận container có cùng kết quả. Mỗi network namespace có thể có resolv.conf và DNS path khác nhau.

### Bước 5: Thử kết nối bằng IP và port

Khi đã có IP hợp lệ:

    nc -vz 10.0.0.12 5432

Hoặc:

    curl -v http://10.0.0.12:8080/health

Nếu kết nối bằng IP được nhưng hostname không được, tập trung vào DNS. Nếu cả IP và hostname đều không kết nối, kiểm tra listener, port, route, firewall và policy.

Không dùng ping như bằng chứng duy nhất. ICMP có thể bị chặn trong khi TCP hoạt động; ngược lại ping thành công không chứng minh ứng dụng đang lắng nghe đúng port.

### Bước 6: Kiểm tra port mapping và host access

Nếu client chạy trên host, kiểm tra published port:

    docker port api
    docker inspect --format '{{json .HostConfig.PortBindings}}' api

Nếu client là container cùng network, dùng service name và container port. Không dùng host port mapping nếu không cần đi qua host.

Nếu container cần gọi host service, kiểm tra host.docker.internal hoặc gateway address và listener trên host. Không giả định localhost của container là localhost host.

### Bước 7: Kiểm tra policy và route

Docker:
- Network driver và subnet.
- Network membership.
- Firewall trên host.
- DNS options và daemon configuration.

Kubernetes:
- Service selector và EndpointSlice.
- NetworkPolicy ingress/egress.
- CNI health và route.
- CoreDNS logs/metrics và kube-dns Service.
- Node-specific firewall hoặc routing.

### Bước 8: Kiểm tra readiness và retry

DNS có thể phân giải trước khi backend sẵn sàng. Container có thể start trước database, Pod có thể được tạo trước khi endpoint Ready. Ứng dụng cần timeout và retry có backoff, tránh retry vòng lặp dồn dập.

Trong Compose, healthcheck có thể giúp kiểm soát dependency startup. Trong Kubernetes, readinessProbe điều khiển endpoint eligibility, còn ứng dụng vẫn cần xử lý lỗi kết nối tạm thời trong suốt vòng đời.

### Bước 9: Ghi lại bằng chứng

Lưu:
- Timestamp và timezone.
- Container ID hoặc Pod UID.
- Network name, namespace và IP.
- DNS query và câu trả lời.
- Listener address/port.
- Kết quả TCP test.
- NetworkPolicy/firewall liên quan.
- Log ứng dụng và runtime.

Không chỉ lưu kết luận "DNS lỗi". Ghi rõ tên nào không phân giải, từ namespace nào, resolver nào trả lời và kết nối tới IP/port ra sao.

## Ví dụ thực tế

### Tình huống A: API dùng localhost để gọi database container

Compose:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: localhost
          DB_PORT: "5432"

      db:
        image: postgres:16

API báo connection refused ở localhost:5432.

Nguyên nhân: localhost trong api là chính container api, không phải container db.

Sửa:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: db
          DB_PORT: "5432"

      db:
        image: postgres:16

Hai service cùng default Compose network nên api có thể phân giải db và kết nối port 5432.

### Tình huống B: Hai container không cùng network

Container api nằm trên app-net, database nằm trên db-net. getent hosts db từ api không trả kết quả.

Kiểm tra:

    docker network inspect app-net
    docker network inspect db-net

Nếu kiến trúc yêu cầu hai service giao tiếp, nối chúng vào một network chung có chủ đích:

    docker network connect app-net db

Sau đó thử DNS và TCP lại. Nếu hai network được tách để cô lập, hãy xem xét yêu cầu truy cập và policy trước khi nối chung.

### Tình huống C: Ứng dụng chỉ bind 127.0.0.1

Container web có port 8080 nhưng client khác không kết nối được. Inspect cho thấy container cùng network và DNS trả IP đúng. Trong web container:

    ss -lntp

Output chỉ có:

    LISTEN 0 128 127.0.0.1:8080

Ứng dụng chỉ lắng nghe loopback. Cấu hình app bind 0.0.0.0:8080, recreate container và thử lại. Publish port không sửa được lỗi bind interface bên trong container.

### Tình huống D: Kubernetes dùng sai namespace

Pod trong namespace payments gọi database bằng hostname db nhưng Service thực tế nằm trong namespace data.

Tên db được tìm trong namespace hiện tại nên không có kết quả. Dùng:

    db.data
    db.data.svc.cluster.local

Kiểm tra Service và EndpointSlice trong namespace data. Nếu hostname đầy đủ phân giải được nhưng kết nối timeout, tiếp tục kiểm tra endpoint, targetPort và NetworkPolicy.

### Tình huống E: DNS đúng nhưng port sai

Compose service db lắng nghe 5432. API gọi db:15432 vì nhầm host port đã publish 15432:5432.

DNS trả IP đúng, nhưng TCP tới port 15432 bị refused. Sửa client thành db:5432. Host port 15432 chỉ dành cho client đi qua host mapping.

## Công cụ chẩn đoán hữu ích

| Công cụ | Mục đích | Lưu ý |
|---|---|---|
| getent hosts | Phân giải tên qua libc/NSS | Gần với resolver path của ứng dụng |
| nslookup | Kiểm tra DNS query và answer | Không phản ánh đầy đủ mọi NSS rule |
| dig | Quan sát DNS record, server và response code | Cần chỉ định resolver khi muốn so sánh |
| ip addr | Xem interface và IP | Có thể thiếu trong image tối giản |
| ip route | Xem route table | Không chứng minh firewall cho phép traffic |
| ss -lntp | Xem TCP listener | Có thể cần quyền để xem process detail |
| nc -vz | Thử TCP connect | Không kiểm tra protocol ở tầng ứng dụng |
| curl -v | Kiểm tra HTTP/TLS và response | Cần đúng URL, Host header và certificate |
| docker network inspect | Xem network membership và IP | Chỉ xem network được chỉ định |
| kubectl get svc/endpointslice | Kiểm tra Service và backend endpoints | DNS đúng không bảo đảm endpoint Ready |
| kubectl describe pod/node | Xem events và condition | Event có retention giới hạn |

### Container debug chuyên dụng

Khi image ứng dụng tối giản không có shell hoặc công cụ mạng, có thể chạy một container chẩn đoán trong cùng Docker network:

    docker run --rm -it \
      --network app-net \
      nicolaka/netshoot \
      sh

Trong Kubernetes, có thể dùng ephemeral debug container nếu cluster cho phép:

    kubectl debug -it POD_NAME \
      --image=nicolaka/netshoot \
      --target=CONTAINER_NAME

Cú pháp và quyền debug phụ thuộc phiên bản Kubernetes, runtime và policy cluster. Debug container trong Pod chia sẻ network namespace của Pod, vì vậy nó có thể kiểm tra localhost và interface của Pod. Một debug Pod độc lập không tự động chia sẻ network namespace với Pod mục tiêu.

Chỉ dùng image debug được tổ chức tin cậy và tuân thủ policy registry/security.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| localhost trong container là host | localhost thuộc network namespace hiện tại |
| Hai container trong cùng Compose file dùng localhost gọi nhau | Chúng thường có network namespace riêng; dùng service name trên network chung |
| Publish port là bắt buộc cho container-to-container | Service cùng network dùng container port trực tiếp |
| expose mở port ra host | expose không tạo host port mapping |
| DNS phân giải được nghĩa là service hoạt động | Cần kiểm tra endpoint, listener, port, route và policy |
| Ping thất bại nghĩa TCP không dùng được | ICMP có thể bị chặn trong khi TCP vẫn hoạt động |
| Docker default bridge luôn phân giải tên như user-defined bridge | DNS name discovery của user-defined bridge rõ ràng hơn; default bridge có hành vi khác |
| Compose service name dùng được giữa mọi project | Mỗi project thường có network riêng; cần external network chung |
| depends_on bảo đảm database sẵn sàng | Thứ tự start không đồng nghĩa readiness nếu không cấu hình health condition |
| Kubernetes container trong hai Pod dùng localhost được | Chỉ container trong cùng Pod chia sẻ network namespace |
| Kubernetes Service DNS trỏ trực tiếp một Pod cố định | Service cung cấp endpoint ổn định và phân phối tới backend phù hợp |
| Connection refused là lỗi DNS | Thường là kết nối đến IP được nhưng không có listener hoặc bị từ chối |
| Timeout luôn là firewall | Có thể do route, endpoint, policy, backend treo hoặc packet drop |
| DNS host đúng thì DNS container cũng đúng | Container có resolver config và network path riêng |

## Ghi nhớ

localhost luôn trỏ về loopback của network namespace hiện tại. Hai container Docker độc lập không dùng localhost để gọi nhau; chúng cần chung user-defined network và dùng service name hoặc network alias. Compose tạo network cho project và cho phép các service cùng network tìm nhau bằng service name. Các project khác nhau cần external network được cấu hình rõ nếu muốn giao tiếp.

Container-to-container thường dùng port ứng dụng bên trong container, không dùng host published port. Ứng dụng phải bind vào interface có thể nhận traffic từ network, thường là 0.0.0.0 thay vì chỉ 127.0.0.1. Muốn container gọi host, dùng địa chỉ host gateway hoặc host.docker.internal phù hợp nền tảng; không dùng localhost của container.

Trong Kubernetes, các container trong cùng Pod chia sẻ network namespace và có thể gọi nhau qua localhost. Pod khác giao tiếp qua Pod IP hoặc Service DNS; kiểm tra namespace, Service, EndpointSlice, targetPort và NetworkPolicy. Chẩn đoán theo thứ tự: xác định client/server và namespace, kiểm tra listener, network membership, DNS, TCP port, route và policy, rồi mới xem readiness và retry. Phân biệt NXDOMAIN, refused và timeout để xử lý đúng lớp lỗi.
