# Lắng nghe trên địa chỉ phù hợp để nhận kết nối ngoài container

## Bối cảnh và mục tiêu

Một ứng dụng có thể khởi động thành công bên trong container nhưng vẫn không nhận được kết nối từ máy host hoặc từ container khác. Một nguyên nhân thường gặp là ứng dụng chỉ bind vào địa chỉ loopback, chẳng hạn 127.0.0.1, trong khi lưu lượng được chuyển đến địa chỉ mạng của container. Một nguyên nhân khác là ứng dụng đã lắng nghe đúng địa chỉ nhưng cổng chưa được publish hoặc cấu hình network/firewall chưa cho phép kết nối.

Để ứng dụng nhận được kết nối ngoài container, cần hiểu hai lớp địa chỉ độc lập:

- **Bind address của ứng dụng:** địa chỉ IP mà socket server lắng nghe bên trong network namespace của container.
- **Host address và port mapping:** địa chỉ/cổng trên host mà container engine công bố và chuyển tiếp đến cổng của ứng dụng trong container.

Trong mạng bridge thông thường, ứng dụng thường cần lắng nghe trên địa chỉ wildcard bên trong container, ví dụ 0.0.0.0 cho IPv4. Sau đó engine publish cổng container ra host, ví dụ -p 8080:3000. Chỉ mở cổng ở host mà ứng dụng vẫn bind vào 127.0.0.1 trong container thì kết nối chuyển tiếp có thể không đến được socket đang lắng nghe.

Bài học thuộc chương **Chuẩn bị ứng dụng để chạy đúng trong container** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt loopback, địa chỉ IP cụ thể và địa chỉ wildcard khi bind socket.
- Giải thích vì sao 127.0.0.1 trong container khác 127.0.0.1 trên host.
- Chọn địa chỉ bind phù hợp để nhận kết nối từ host, container khác hoặc mạng bên ngoài.
- Phân biệt bind address của ứng dụng với host IP và port mapping.
- Hiểu vai trò của EXPOSE, -p, -P và network mode.
- Kiểm tra socket đang lắng nghe, port publish, route và firewall khi kết nối thất bại.
- Áp dụng nguyên tắc chỉ công bố dịch vụ trên những interface cần thiết.
- Cấu hình ứng dụng trong Docker, Podman và Kubernetes để nhận traffic đúng đường.

## Ứng dụng lắng nghe trên socket như thế nào?

Một server thường tạo socket, bind socket vào địa chỉ và cổng, rồi gọi listen để chờ kết nối. Địa chỉ bind quyết định interface hoặc nhóm địa chỉ mà socket nhận kết nối.

Có thể hình dung luồng khởi tạo:

    Tạo socket
        |
        v
    bind(address, port)
        |
        v
    listen()
        |
        v
    accept() và xử lý kết nối

Nếu server bind vào 127.0.0.1:3000, socket chỉ nhận kết nối gửi đến loopback IPv4 của network namespace đó. Nếu bind vào 0.0.0.0:3000, socket lắng nghe trên mọi địa chỉ IPv4 cục bộ phù hợp trong namespace. Khi container có interface eth0 với địa chỉ riêng, kết nối đi đến địa chỉ eth0 có thể được socket wildcard nhận.

### Loopback: 127.0.0.1 và localhost

Mỗi network namespace Linux có loopback interface riêng, thường hiển thị là lo. Địa chỉ 127.0.0.1 bên trong container trỏ về chính network namespace của container.

Điều đó có nghĩa:

- Ứng dụng bind 127.0.0.1:3000 trong container có thể nhận request từ một tiến trình khác trong cùng network namespace.
- Tiến trình trên host gọi 127.0.0.1:3000 đang kết nối đến loopback của host, không phải loopback bên trong container.
- Container khác có loopback riêng; 127.0.0.1 trong container B không trỏ đến container A.
- Port publishing không tự biến loopback của container thành loopback của host.

Ví dụ, ứng dụng trong container chỉ lắng nghe trên 127.0.0.1:3000. Engine publish host port 8080 tới container port 3000. Engine chuyển lưu lượng đến địa chỉ mạng của container, thường là địa chỉ interface của container trên bridge. Socket chỉ bind loopback không nhận lưu lượng gửi đến địa chỉ interface đó, nên kết nối từ host có thể thất bại dù mapping trông có vẻ đúng.

Loopback phù hợp cho dịch vụ chỉ cần truy cập từ tiến trình cùng network namespace, chẳng hạn một helper nội bộ. Nó thường không phù hợp với server cần nhận traffic từ host qua bridge hoặc từ container khác.

### Địa chỉ wildcard IPv4: 0.0.0.0

Địa chỉ 0.0.0.0 là địa chỉ wildcard khi bind socket IPv4. Nó có nghĩa là lắng nghe trên tất cả địa chỉ IPv4 cục bộ mà namespace có tại thời điểm phù hợp, không phải một địa chỉ đích mà client nên dùng để kết nối.

Trong container bridge, cấu hình thường gặp:

    server.listen(3000, "0.0.0.0")

Ứng dụng lắng nghe cổng 3000 trên các interface IPv4 trong network namespace. Khi engine chuyển tiếp kết nối đến IP của container và port 3000, socket có thể nhận được.

Không dùng http://0.0.0.0:3000 làm URL client để truy cập server. Client phải kết nối đến địa chỉ thực tế có thể định tuyến, ví dụ http://localhost:8080 từ host sau khi publish port, hoặc http://api:3000 từ container khác trên cùng network.

### Bind vào địa chỉ IP cụ thể

Ứng dụng cũng có thể bind vào một IP cụ thể, ví dụ địa chỉ eth0 của container. Cách này giới hạn socket vào interface đó nhưng thường làm cấu hình dễ vỡ vì địa chỉ container có thể thay đổi khi container được tạo lại hoặc network được cấu hình lại.

Chỉ bind vào IP cụ thể khi có yêu cầu rõ ràng về interface và địa chỉ được quản lý ổn định. Với ứng dụng cần nhận traffic qua bridge, wildcard thường đơn giản và ít phụ thuộc địa chỉ động hơn.

## Network namespace làm thay đổi ý nghĩa của địa chỉ

Container thường có network namespace riêng. Namespace này có interface, route table, địa chỉ IP, socket và loopback riêng. Vì vậy, cùng một địa chỉ như 127.0.0.1 có ý nghĩa khác nhau tùy tiến trình đang ở namespace nào.

Ví dụ minh họa với một host và hai container:

    Host network namespace
    |
    | 127.0.0.1:8080
    |       |
    |       | published port
    |       v
    |   Host forwarding / NAT
    |       |
    +-------+-----------------------+
            |                       |
            v                       v
       Bridge network           Container B
            |                    172.20.0.3
            v
       Container A
       eth0: 172.20.0.2
       lo:   127.0.0.1
       app:  0.0.0.0:3000

Trong ví dụ, ứng dụng ở container A bind 0.0.0.0:3000. Host publish cổng 8080 và chuyển tiếp đến port 3000 của container A. Container B có thể kết nối trực tiếp đến địa chỉ hoặc tên DNS của container A trên cùng user-defined bridge network, nếu network và chính sách cho phép.

Địa chỉ 127.0.0.1 của host, container A và container B là ba loopback độc lập.

## Bind address và port publishing là hai cấu hình khác nhau

### Bind address bên trong container

Bind address do ứng dụng quyết định thông qua cấu hình framework, biến môi trường hoặc tham số khởi chạy. Ví dụ:

    # Ứng dụng Node.js
    server.listen(3000, "0.0.0.0");

    # Ứng dụng Python
    python -m http.server 3000 --bind 0.0.0.0

    # Ứng dụng Go
    http.ListenAndServe(":3000", handler)

Trong Go, địa chỉ :3000 thường biểu thị wildcard address cho cổng đó theo quy tắc của network stack. Hành vi IPv4/IPv6 cụ thể còn phụ thuộc môi trường và cấu hình hệ điều hành.

### Publish port ở host

Với Docker:

    docker run -d --name api -p 8080:3000 my-api:1.0

Cấu trúc cơ bản là:

    -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]

Lệnh trên yêu cầu engine công bố host port 8080 và chuyển lưu lượng đến container port 3000. Ứng dụng bên trong container vẫn phải lắng nghe đúng cổng 3000 và bind vào địa chỉ có thể nhận traffic được chuyển đến.

Có thể chỉ định host IP:

    # Chỉ công bố trên loopback của host
    docker run -d --name api-local -p 127.0.0.1:8080:3000 my-api:1.0

    # Công bố trên một địa chỉ IPv4 cụ thể của host
    docker run -d --name api-private -p 192.0.2.10:8080:3000 my-api:1.0

Nếu không chỉ định host IP, Docker thường publish trên các địa chỉ host phù hợp, bao gồm mọi địa chỉ IPv4; hành vi IPv6 còn tùy cấu hình daemon và network. Việc publish trên mọi interface có thể làm dịch vụ tiếp cận được từ mạng ngoài nếu routing và firewall cho phép.

### EXPOSE không mở socket và không publish port

Dockerfile có thể khai báo:

    EXPOSE 3000

EXPOSE là metadata mô tả cổng mà ứng dụng dự kiến sử dụng. Nó không làm ứng dụng tự bind vào cổng, không tự mở firewall và không tự publish cổng ra host.

Muốn publish cổng khi chạy, dùng -p hoặc -P. Với -P, engine publish các cổng được khai báo EXPOSE lên các host port được chọn tự động. Ứng dụng vẫn phải thực sự lắng nghe trong container.

### Bảng phân biệt

| Thành phần | Nơi cấu hình | Tác dụng |
|---|---|---|
| 127.0.0.1:3000 trong ứng dụng | Network namespace container | Chỉ nhận kết nối đến loopback của container |
| 0.0.0.0:3000 trong ứng dụng | Network namespace container | Nhận kết nối IPv4 đến các địa chỉ cục bộ phù hợp |
| EXPOSE 3000 | Dockerfile/image metadata | Tài liệu hóa cổng dự kiến |
| -p 8080:3000 | Lúc tạo container | Publish host port 8080 và chuyển đến container port 3000 |
| -p 127.0.0.1:8080:3000 | Lúc tạo container | Chỉ publish trên loopback IPv4 của host |
| Firewall/security group | Host hoặc hạ tầng mạng | Cho phép hoặc chặn traffic theo chính sách |

Cần cả server socket lắng nghe và đường đi mạng phù hợp. Một cấu hình đúng ở một lớp không tự sửa lỗi ở lớp còn lại.

## Cấu hình ứng dụng theo ngôn ngữ và framework

### Node.js

Một HTTP server Node.js có thể bind rõ ràng vào wildcard IPv4:

    const http = require("node:http");

    const server = http.createServer((req, res) => {
      res.writeHead(200, { "content-type": "text/plain" });
      res.end("hello from container\n");
    });

    server.listen(3000, "0.0.0.0", () => {
      console.log("listening on 0.0.0.0:3000");
    });

Nếu gọi server.listen(3000) mà không chỉ định host, Node.js có quy tắc bind unspecified address; tuy nhiên, nên khai báo rõ địa chỉ khi mục tiêu là nhận traffic qua container interface để cấu hình dễ đọc và kiểm tra.

### Python

Với server HTTP đơn giản:

    python -m http.server 3000 --bind 0.0.0.0

Nếu dùng Flask, cấu hình tương tự:

    flask --app app run --host 0.0.0.0 --port 3000

Server phát triển của framework không nhất thiết phù hợp cho production. Khi triển khai thật, dùng WSGI/ASGI server hoặc server ứng dụng được khuyến nghị và cấu hình bind address tương ứng.

### Java và Spring Boot

Trong cấu hình Spring Boot:

    server.address=0.0.0.0
    server.port=8080

Hoặc đặt biến môi trường tương ứng:

    SERVER_ADDRESS=0.0.0.0
    SERVER_PORT=8080

Khi server.address không được chỉ định, embedded server thường bind vào địa chỉ không xác định theo mặc định của connector; cần kiểm tra cấu hình framework và log startup. Đặt rõ 0.0.0.0 giúp tránh nhầm lẫn trong môi trường container IPv4.

### Go

Ví dụ:

    package main

    import (
        "net/http"
    )

    func main() {
        http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
            w.Write([]byte("hello from container\n"))
        })

        http.ListenAndServe(":3000", nil)
    }

Địa chỉ :3000 yêu cầu Go lắng nghe trên unspecified address cho cổng 3000. Nếu cần giới hạn vào một interface hoặc họ địa chỉ cụ thể, cấu hình địa chỉ phù hợp và kiểm tra kết quả bằng công cụ socket.

## IPv4 và IPv6

### Wildcard IPv4 và IPv6

Hai wildcard address thường gặp:

- 0.0.0.0: mọi địa chỉ IPv4 cục bộ.
- :: là địa chỉ unspecified IPv6, thường dùng để lắng nghe trên các địa chỉ IPv6 cục bộ.

Không nên giả định bind :: luôn nhận cả IPv4. Trên hệ thống dual-stack, việc socket IPv6 wildcard có nhận IPv4-mapped connections hay không phụ thuộc thiết lập như IPV6_V6ONLY và chính sách hệ thống. Nếu cần hỗ trợ rõ cả hai họ địa chỉ, hãy cấu hình và kiểm tra riêng theo runtime/framework.

### Kiểm tra địa chỉ đang lắng nghe

Dùng ss trong container:

    ss -lnt
    ss -lntp

Ví dụ kết quả có thể thể hiện:

    LISTEN 0 4096 0.0.0.0:3000 0.0.0.0:*

Điều này cho biết socket TCP đang lắng nghe trên wildcard IPv4 ở cổng 3000. Nếu kết quả là 127.0.0.1:3000, socket chỉ bind loopback IPv4.

Nếu image không có ss, có thể cài công cụ trong image debug hoặc quan sát từ host bằng công cụ phù hợp. Không nên thêm package chẩn đoán vào image production chỉ để kiểm tra tạm thời.

## Kết nối từ các vị trí khác nhau

### Từ tiến trình cùng container

Nếu server bind 127.0.0.1:3000, một tiến trình trong cùng network namespace có thể gọi:

    curl http://127.0.0.1:3000

Đây là trường hợp loopback phù hợp.

### Từ host qua port publishing

Giả sử server bind 0.0.0.0:3000 và container được chạy:

    docker run -d --name api -p 8080:3000 my-api:1.0

Từ host, gọi:

    curl http://127.0.0.1:8080

Host kết nối tới loopback của host ở cổng 8080; engine chuyển traffic đến cổng 3000 của container. Hai địa chỉ loopback trong luồng này không phải cùng một interface.

Nếu server chỉ bind 127.0.0.1 trong container, port mapping vẫn có thể được tạo nhưng server không nhận lưu lượng đến IP interface của container. Hãy sửa bind address của ứng dụng rồi tạo lại container hoặc áp dụng cấu hình mới theo cách phù hợp.

### Từ container khác trên cùng network

Tạo user-defined bridge network:

    docker network create app-net

Chạy API:

    docker run -d --name api --network app-net my-api:1.0

Chạy client cùng network:

    docker run --rm --network app-net curlimages/curl:latest http://api:3000/health

Trên user-defined bridge network, Docker cung cấp DNS để container khác có thể tìm service theo tên container hoặc network alias. Client gọi tên api và container port 3000. Không cần publish host port chỉ để container khác trong cùng network kết nối đến API.

Ứng dụng vẫn cần bind vào địa chỉ có thể nhận traffic từ interface container, thường là 0.0.0.0 cho IPv4. Nếu chỉ bind loopback, DNS có thể phân giải đúng IP nhưng kết nối vẫn thất bại.

### Từ máy khác trong mạng

Để máy khác truy cập, thường cần:

1. Ứng dụng bind vào địa chỉ phù hợp bên trong container.
2. Container port được publish trên host, ví dụ -p 8080:3000.
3. Host có địa chỉ mạng mà client có thể định tuyến đến.
4. Firewall trên host cho phép traffic đến host port.
5. Firewall hoặc security group ở lớp cloud/network cho phép traffic nếu có.
6. Ứng dụng và container vẫn đang chạy, health check thành công.

Từ máy client khác, dùng địa chỉ host có thể truy cập:

    curl http://192.0.2.10:8080/health

Địa chỉ 192.0.2.10 chỉ là ví dụ minh họa. Dùng IP hoặc DNS thực tế của host trong môi trường triển khai.

## Chỉ công bố dịch vụ ở phạm vi cần thiết

Bind 0.0.0.0 trong container thường cần thiết để nhận traffic qua interface mạng container. Tuy nhiên, điều đó không có nghĩa phải công bố cổng trên mọi interface của host.

Có thể giới hạn host binding:

    docker run -d --name admin-api -p 127.0.0.1:9000:9000 admin-api:1.0

Cấu hình này cho phép tiến trình trên host truy cập qua loopback host. Dịch vụ không được publish trực tiếp trên địa chỉ mạng LAN của host theo mapping này. Một reverse proxy chạy trên host có thể kết nối đến dịch vụ qua localhost và công bố endpoint theo chính sách riêng.

Với dịch vụ chỉ dành cho container khác, có thể không publish host port. Đặt các container trên cùng user-defined network và chỉ cho những service cần thiết tham gia network đó.

Không nên bind ứng dụng vào một IP public cụ thể bên trong container nếu không có lý do đặc biệt. IP của container thường thuộc bridge/private network và có thể thay đổi; host port publishing cùng firewall là lớp phù hợp hơn để kiểm soát phạm vi công bố.

## Network mode ảnh hưởng đến bind address

### Bridge network

Bridge là network mode phổ biến. Container có network namespace và địa chỉ IP riêng. Để nhận traffic từ host qua published port hoặc từ container khác, server thường bind vào 0.0.0.0 trong container.

Ví dụ:

    docker run -d --network bridge -p 8080:3000 --name api my-api:1.0

### Host network

Với host network mode trên Linux:

    docker run --network host my-api:1.0

Container dùng network namespace của host thay vì network namespace riêng theo kiểu bridge. Port mapping -p không có ý nghĩa như trong bridge mode và thường bị bỏ qua/cảnh báo. Ứng dụng bind vào 127.0.0.1 sẽ lắng nghe loopback của host; bind vào 0.0.0.0 sẽ lắng nghe trên các địa chỉ IPv4 cục bộ của host.

Host networking làm thay đổi phạm vi tiếp xúc của ứng dụng và giảm mức cô lập network. Cần cân nhắc xung đột port và chính sách bảo mật. Hành vi host networking trên Docker Desktop có thể khác Linux native do kiến trúc VM/networking của nền tảng.

### Container dùng chung network namespace

Một số container có thể chia sẻ network namespace. Khi đó, chúng dùng chung interface, IP và loopback. Hai tiến trình trong cùng namespace có thể giao tiếp qua 127.0.0.1 nếu chúng bind vào loopback, nhưng cần tránh xung đột cổng. Đây là khác biệt với hai container độc lập trên hai network namespace riêng.

## Kubernetes và bind address của Pod

Trong Kubernetes, các container trong cùng một Pod chia sẻ network namespace và có thể giao tiếp qua localhost. Tuy nhiên, traffic từ Service thường được chuyển đến Pod IP và targetPort. Vì vậy, ứng dụng cần bind vào địa chỉ phù hợp, thường là 0.0.0.0, để nhận kết nối từ Pod network.

Ví dụ cấu hình container:

    ports:
      - name: http
        containerPort: 8080
        protocol: TCP

containerPort là metadata mô tả cổng container mà workload sử dụng; nó không tự làm ứng dụng bind và cũng không tự tạo Service.

Service có thể chuyển traffic đến targetPort của Pod:

    ports:
      - port: 80
        targetPort: 8080
        protocol: TCP

Nếu ứng dụng chỉ bind 127.0.0.1:8080 trong Pod, tiến trình sidecar cùng Pod có thể gọi localhost, nhưng Service gửi đến Pod IP thường không thể kết nối socket loopback đó. Hãy bind ứng dụng vào 0.0.0.0:8080 nếu cần nhận traffic qua Pod IP.

Khi dùng readiness/liveness probe qua HTTP, cần kiểm tra probe được thực hiện từ đâu và dùng địa chỉ nào. Probe cấu hình HTTP thường gửi đến Pod IP và container port; bind loopback có thể làm probe thất bại.

## Chẩn đoán kết nối thất bại theo từng lớp

Khi client không truy cập được ứng dụng, kiểm tra theo thứ tự từ trong ra ngoài.

### 1. Tiến trình có đang chạy không?

    docker ps
    docker logs api
    docker inspect --format '{{.State.Status}}' api

Nếu container exited hoặc ứng dụng crash, kiểm tra log và exit code trước khi điều tra port.

### 2. Ứng dụng có lắng nghe đúng port không?

    docker exec api ss -lntp

Xác nhận server lắng nghe đúng cổng, đúng giao thức và địa chỉ phù hợp. Nếu chỉ thấy 127.0.0.1:3000 trong khi cần nhận traffic qua bridge, sửa cấu hình bind.

### 3. Thử request từ trong container

    docker exec api wget -qO- http://127.0.0.1:3000/health

Nếu loopback trong container không phản hồi, ứng dụng có thể chưa sẵn sàng, sai port hoặc endpoint không đúng. Nếu loopback hoạt động nhưng truy cập qua IP container thất bại, kiểm tra bind address.

### 4. Kiểm tra địa chỉ và port mapping

    docker port api
    docker inspect api

Xác nhận host port được map đến đúng container port và protocol. Lưu ý EXPOSE trong Dockerfile không chứng minh port đã được publish.

### 5. Kiểm tra từ host

    curl -v http://127.0.0.1:8080/health

Nếu host không truy cập được nhưng container lắng nghe đúng, kiểm tra port mapping, network driver, firewall và xung đột port.

### 6. Kiểm tra từ máy khác

Thử đến host IP hoặc DNS, không dùng 127.0.0.1 của máy client để đại diện cho host từ xa. Kiểm tra firewall host, cloud security group, router và chính sách mạng.

### Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Curl localhost trong container được, host không truy cập được | App chỉ bind loopback hoặc port chưa publish | Kiểm tra ss -lntp, docker port |
| Host truy cập được, container khác không truy cập được | Container khác network hoặc gọi sai địa chỉ | Kiểm tra user-defined network, DNS và bind address |
| Container khác phân giải tên được nhưng connection refused | App không lắng nghe trên IP container hoặc sai port | Kiểm tra socket bind và port ứng dụng |
| Host truy cập localhost được, máy khác không truy cập được | Host port chỉ bind loopback hoặc firewall chặn | Kiểm tra -p HOST_IP và firewall |
| EXPOSE có trong Dockerfile nhưng host không kết nối được | EXPOSE không publish port | Tạo container với -p hoặc -P |
| Kết nối TCP được nhưng ứng dụng trả lỗi | Lỗi HTTP/application, TLS hoặc route | Xem log và kiểm tra endpoint |
| IPv4 hoạt động nhưng IPv6 thất bại | App chưa bind IPv6, port mapping hoặc firewall IPv6 khác | Kiểm tra socket IPv6 và cấu hình network |

## Bài thực hành tổng hợp

Mục tiêu là chứng minh sự khác nhau giữa bind loopback và wildcard trong container, sau đó publish port ra host.

### Bước 1: Tạo server chỉ bind loopback

Tạo file server.py:

    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"hello from container\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    HTTPServer(("127.0.0.1", 3000), Handler).serve_forever()

Tạo Dockerfile:

    FROM python:3.12-alpine
    WORKDIR /app
    COPY server.py .
    EXPOSE 3000
    CMD ["python", "server.py"]

Build và chạy:

    docker build -t bind-lab:local .
    docker run -d --name bind-loopback -p 8080:3000 bind-lab:local

Thử từ host:

    curl -v http://127.0.0.1:8080

Trong bridge mode thông thường, kết nối có thể thất bại vì server chỉ bind loopback bên trong container trong khi traffic được chuyển đến địa chỉ interface container.

### Bước 2: Sửa ứng dụng bind wildcard

Đổi dòng cuối của server.py:

    HTTPServer(("0.0.0.0", 3000), Handler).serve_forever()

Build lại image và tạo container mới:

    docker rm -f bind-loopback
    docker build -t bind-lab:local .
    docker run -d --name bind-wildcard -p 8080:3000 bind-lab:local

Thử lại:

    curl -v http://127.0.0.1:8080

Server hiện lắng nghe trên các địa chỉ IPv4 cục bộ trong container, nên traffic được chuyển đến IP container có thể được nhận.

### Bước 3: Kiểm tra socket và port mapping

    docker exec bind-wildcard ss -lnt
    docker port bind-wildcard
    docker inspect bind-wildcard

Quan sát địa chỉ lắng nghe là 0.0.0.0:3000 và mapping host 8080 đến container 3000. Image Python Alpine có thể không cài sẵn ss; nếu vậy, dùng image debug hoặc cài công cụ trong môi trường lab.

### Bước 4: Giới hạn phạm vi công bố trên host

Tạo container mới chỉ publish trên loopback host:

    docker rm -f bind-wildcard
    docker run -d --name bind-local-host -p 127.0.0.1:8080:3000 bind-lab:local

Từ host, curl localhost:8080 vẫn hoạt động. Từ máy khác trong LAN, host port này không được publish trên địa chỉ LAN theo mapping đã chọn.

### Bước 5: Dọn dẹp

    docker rm -f bind-local-host
    docker image rm bind-lab:local

Bài lab minh họa rằng bind wildcard trong container và publish port trên host giải quyết hai vấn đề riêng. Có thể bind rộng bên trong namespace nhưng giới hạn host address để kiểm soát phạm vi truy cập.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| 127.0.0.1 trong container là localhost của host | Mỗi network namespace có loopback riêng |
| Publish port tự làm ứng dụng lắng nghe trên mọi interface | -p tạo đường chuyển tiếp; ứng dụng vẫn phải bind đúng địa chỉ và port |
| 0.0.0.0 là địa chỉ client nên truy cập | Đây là wildcard bind address; client dùng IP hoặc DNS có thể định tuyến |
| EXPOSE mở port ra Internet | EXPOSE là metadata; publish bằng -p và kiểm soát firewall |
| Container khác gọi 127.0.0.1 để đến service | Loopback của container gọi là chính nó; dùng DNS/tên service hoặc IP trên network chung |
| App bind đúng port là host tự truy cập được | Còn cần port mapping, route và firewall phù hợp |
| Bind 0.0.0.0 đồng nghĩa phải công bố mọi interface host | Có thể giới hạn host binding bằng -p 127.0.0.1:HOST:CONTAINER hoặc địa chỉ cụ thể |
| Host network giống bridge có publish port | Host mode chia sẻ network stack của host; -p không hoạt động theo cùng cơ chế |
| containerPort trong Kubernetes tự mở socket | Ứng dụng phải bind; Service và containerPort là cấu hình mạng/metadata riêng |

## Ghi nhớ

Địa chỉ bind thuộc network namespace của ứng dụng. 127.0.0.1 chỉ là loopback của namespace hiện tại; trong container bridge, server chỉ bind loopback thường không nhận được traffic được chuyển đến IP interface của container. 0.0.0.0 là wildcard IPv4, thường phù hợp cho server cần nhận kết nối qua container network.

Port publishing là lớp riêng. -p 8080:3000 chuyển host port 8080 đến container port 3000; EXPOSE chỉ mô tả cổng dự kiến. Container khác trên cùng network thường kết nối bằng tên service/container và container port, không cần publish host port. Với Kubernetes, Service chuyển traffic đến Pod IP và targetPort nên ứng dụng cũng cần bind địa chỉ phù hợp.

Khi cần giới hạn phạm vi tiếp xúc, bind ứng dụng vào địa chỉ phù hợp bên trong container rồi giới hạn host binding, firewall và network policy ở lớp công bố. Khi chẩn đoán, kiểm tra tiến trình, socket listen, bind address, port mapping, route và firewall theo từng lớp để tìm đúng điểm gây lỗi.
