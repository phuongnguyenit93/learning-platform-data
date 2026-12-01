# Localhost của container khác localhost của host và container khác

Trong chương **Mạng container, DNS và công bố dịch vụ**, một lỗi kết nối rất thường gặp là dùng địa chỉ **localhost** ở sai nơi. Một ứng dụng trong container gọi localhost nhưng lại mong kết nối tới dịch vụ trên máy host; hoặc container A gọi localhost để tìm server đang chạy trong container B. Cả hai trường hợp đều thất bại vì localhost luôn trỏ về loopback của network namespace hiện tại.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, hiểu đúng ranh giới mạng giúp đóng gói và vận hành ứng dụng cùng database, cache, message broker và các dịch vụ phụ trợ. Container có thể chia sẻ cùng một máy vật lý nhưng vẫn có network namespace, interface, route và địa chỉ loopback riêng. Muốn các thành phần giao tiếp, cần chọn đúng cơ chế: publish port cho host truy cập container, dùng DNS/service name giữa các container hoặc dùng địa chỉ gateway đặc biệt để container truy cập host.

## 1. Localhost có nghĩa là gì?

**localhost** là tên máy cục bộ, thường được phân giải về địa chỉ loopback. Với IPv4, địa chỉ loopback phổ biến là **127.0.0.1**; với IPv6 là **::1**. Gói tin gửi tới loopback được xử lý bên trong network stack của hệ điều hành mà tiến trình đang sử dụng.

Khi một tiến trình chạy trên máy host gọi:

~~~bash
curl http://localhost:8080
~~~

nó đang kết nối tới cổng 8080 trên loopback của host. Nếu tiến trình chạy trong container gọi cùng lệnh, nó kết nối tới cổng 8080 trên loopback của container.

Hai lệnh có cùng văn bản nhưng có thể đi tới hai network stack khác nhau.

### 1.1. Mỗi network namespace có loopback riêng

Trên Linux, container thường được gắn với một **network namespace** riêng. Namespace này cung cấp góc nhìn mạng riêng, bao gồm:

- Interface mạng.
- Địa chỉ IP gắn trên interface.
- Bảng định tuyến.
- Bảng ARP hoặc neighbor.
- Quy tắc firewall và network stack liên quan.
- Thiết bị loopback và địa chỉ localhost.

Khi container khởi động, runtime cấu hình interface mạng của nó, thường kết nối với một bridge hoặc mạng ảo khác. Loopback trong container vẫn là loopback của namespace đó.

Có thể hình dung:

~~~text
Máy host
+--------------------------------------------------+
| Network namespace của host                       |
|                                                  |
|  localhost / 127.0.0.1                           |
|       |                                          |
|       +----> Dịch vụ chạy trực tiếp trên host    |
+--------------------------------------------------+

Container A
+--------------------------------------------------+
| Network namespace A                              |
|                                                  |
|  localhost / 127.0.0.1                           |
|       |                                          |
|       +----> Tiến trình bên trong container A    |
+--------------------------------------------------+

Container B
+--------------------------------------------------+
| Network namespace B                              |
|                                                  |
|  localhost / 127.0.0.1                           |
|       |                                          |
|       +----> Tiến trình bên trong container B    |
+--------------------------------------------------+
~~~

Ba vùng có loopback riêng. Container A không thể dùng 127.0.0.1 để kết nối tới host hoặc container B theo cấu hình mạng mặc định.

### 1.2. Localhost không phải tên gọi chung cho máy đang chạy Docker

Không nên hiểu localhost là “máy tính hiện tại” theo nghĩa vật lý. Nó là địa chỉ loopback của network namespace mà tiến trình đang sử dụng.

Điều này giải thích vì sao:

- Trình duyệt trên host có thể truy cập localhost:8080.
- Ứng dụng trong container gọi localhost:8080 nhưng không thấy dịch vụ trên host.
- Container A gọi localhost:8080 nhưng không thấy server trong container B.
- Hai container có thể cùng truy cập một dịch vụ nếu dùng địa chỉ IP hoặc DNS của mạng container phù hợp.

## 2. Phân biệt localhost của host và localhost của container

Giả sử host chạy một API ở cổng 9000 và container chạy một web server ở cổng 8080.

| Tiến trình gửi kết nối | Địa chỉ được gọi | Nơi kết nối tới |
|---|---|---|
| Tiến trình trên host | localhost:9000 | Cổng 9000 của host |
| Tiến trình trong container | localhost:9000 | Cổng 9000 trong container đó |
| Tiến trình trong container | 127.0.0.1:8080 | Cổng 8080 trong chính container đó |
| Trình duyệt trên host | localhost:8080 | Cổng 8080 của host; có thể được chuyển tiếp vào container nếu đã publish port |
| Container A | localhost:8080 | Cổng 8080 của container A, không phải container B |

Nếu dịch vụ host chỉ lắng nghe trên 127.0.0.1:9000, một container thông thường không thể truy cập dịch vụ đó qua địa chỉ host gateway. Dịch vụ chỉ nhận kết nối tới loopback của host. Muốn container truy cập, cần cấu hình dịch vụ lắng nghe trên interface phù hợp, đồng thời kiểm soát firewall và phạm vi truy cập.

## 3. Host truy cập container bằng cách publish port

Cách phổ biến để host truy cập dịch vụ trong container là **publish port** khi tạo container.

Ví dụ chạy Nginx và ánh xạ cổng host 8080 tới cổng container 80:

~~~bash
docker run -d \
  --name web-demo \
  -p 8080:80 \
  nginx:alpine
~~~

Cú pháp tổng quát:

~~~text
-p HOST_PORT:CONTAINER_PORT
~~~

Khi truy cập:

~~~bash
curl http://localhost:8080
~~~

host kết nối tới cổng 8080 của host. Docker chuyển tiếp kết nối tới cổng 80 của container web-demo.

Đường đi khái quát:

~~~text
Trình duyệt / curl trên host
          |
          v
localhost:8080 trên host
          |
          v
Docker port publishing / forwarding
          |
          v
IP của container :80
          |
          v
Nginx trong container
~~~

Host không trực tiếp dùng loopback của container. Docker thiết lập quy tắc chuyển tiếp hoặc thành phần proxy mạng để kết nối từ cổng host tới địa chỉ và cổng của container.

### 3.1. Phân biệt EXPOSE và publish port

Chỉ thị **EXPOSE** trong Dockerfile ghi nhận cổng mà ứng dụng dự kiến lắng nghe:

~~~dockerfile
EXPOSE 8080
~~~

EXPOSE không tự mở cổng trên host. Để host truy cập qua cổng được ánh xạ, cần dùng tùy chọn -p hoặc -P khi tạo container.

Ví dụ:

~~~bash
docker run -d --name api-demo -p 127.0.0.1:8080:8080 example/api:1.0
~~~

Ở đây:

- 127.0.0.1 là địa chỉ host dùng để bind cổng được publish.
- 8080 đầu tiên là cổng trên host.
- 8080 thứ hai là cổng bên trong container.

Nếu chỉ cần truy cập từ host, bind vào loopback của host thường an toàn và rõ ý định hơn:

~~~bash
docker run -d --name api-local -p 127.0.0.1:8080:8080 example/api:1.0
~~~

Khi dùng -p 8080:8080 mà không chỉ định địa chỉ host, Docker thường publish trên các interface host phù hợp, khiến dịch vụ có thể truy cập từ mạng bên ngoài tùy cấu hình firewall và môi trường. Hãy kiểm tra phạm vi cần thiết trước khi publish.

### 3.2. Ứng dụng trong container phải bind đúng interface

Giả sử API trong container lắng nghe tại 127.0.0.1:8080. Docker đã publish cổng host 8080 tới cổng container 8080, nhưng truy cập vẫn có thể thất bại.

Nguyên nhân là ứng dụng chỉ nhận kết nối đi tới loopback bên trong container. Kết nối được chuyển tiếp tới IP mạng của container, không phải 127.0.0.1 của namespace container.

Với dịch vụ cần nhận kết nối qua mạng container, thường phải bind vào:

~~~text
0.0.0.0:8080
~~~

0.0.0.0 nghĩa là lắng nghe trên tất cả IPv4 interface phù hợp trong namespace hiện tại. Nó không có nghĩa “mọi máy ở mọi nơi”; firewall, route, port publishing và chính sách mạng vẫn quyết định ai có thể kết nối.

Với IPv6, ứng dụng có thể cần bind vào địa chỉ IPv6 phù hợp như ::, tùy cách cấu hình dual-stack của hệ thống.

## 4. Container truy cập dịch vụ trên host

Một ứng dụng trong container đôi khi cần gọi dịch vụ đang chạy trực tiếp trên máy host, ví dụ:

- Backend trong container gọi một mock API trên host.
- Container cần truy cập proxy phát triển đang chạy trên host.
- Một công cụ trong container cần dùng dịch vụ debug cục bộ.
- Ứng dụng kết nối tới database chạy ngoài Docker trên máy phát triển.

Không thể dùng localhost hoặc 127.0.0.1 của container để tới host. Cần sử dụng địa chỉ mà container có thể định tuyến tới host.

### 4.1. host.docker.internal

Docker Desktop cung cấp tên đặc biệt:

~~~text
host.docker.internal
~~~

Tên này được phân giải thành địa chỉ phù hợp để container truy cập dịch vụ trên host. Ví dụ, nếu host chạy API ở cổng 9000 và API lắng nghe trên interface có thể truy cập:

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -qO- http://host.docker.internal:9000'
~~~

Trong ví dụ, tiến trình trong container gọi tên host.docker.internal, không gọi localhost.

Tên này được hỗ trợ trong Docker Desktop trên Windows và macOS. Với Docker Engine trên Linux, khả năng phân giải tên có thể phụ thuộc cấu hình; có thể khai báo host gateway thủ công.

### 4.2. Linux: ánh xạ host-gateway

Trên Docker Engine Linux, có thể thêm ánh xạ:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  sh -c 'wget -qO- http://host.docker.internal:9000'
~~~

Tùy chọn add-host thêm một mục vào file hosts của container. Giá trị host-gateway được Docker thay bằng địa chỉ gateway phù hợp của host đối với mạng container.

Có thể dùng cùng cách trong Compose:

~~~yaml
services:
  app:
    image: example/app:1.0
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

Cần kiểm tra phiên bản Docker Engine hỗ trợ host-gateway và cấu hình mạng của môi trường. Nếu host có nhiều bridge hoặc route tùy chỉnh, địa chỉ gateway được chọn có thể không phải interface mà dịch vụ đang lắng nghe.

### 4.3. Dịch vụ host cần lắng nghe trên địa chỉ phù hợp

Ngay cả khi container phân giải được host.docker.internal, kết nối vẫn thất bại nếu ứng dụng host chỉ bind vào loopback của host.

Ví dụ host service chỉ lắng nghe:

~~~text
127.0.0.1:9000
~~~

container kết nối tới địa chỉ gateway của host, không phải 127.0.0.1 của host. Vì vậy dịch vụ không nhận kết nối đó.

Để cho phép kết nối qua interface mạng, dịch vụ có thể bind vào địa chỉ host phù hợp hoặc 0.0.0.0, nhưng phải giới hạn firewall và quyền truy cập. Trên máy phát triển, chỉ mở cho mạng Docker hoặc mạng riêng cần thiết; tránh vô tình công khai dịch vụ debug ra mạng LAN hoặc Internet.

### 4.4. Kiểm tra firewall và chính sách mạng

Trên Windows, Docker Desktop và firewall của host có thể ảnh hưởng tới kết nối từ container về host. Hãy kiểm tra:

- Ứng dụng host có đang chạy và lắng nghe đúng cổng không.
- Địa chỉ bind có nhận kết nối từ interface mạng cần thiết không.
- host.docker.internal có phân giải được trong container không.
- Firewall có cho phép lưu lượng từ mạng Docker/VM không.
- Proxy hoặc VPN có thay đổi route hay DNS không.

Không nên tắt toàn bộ firewall để thử kết nối. Hãy kiểm tra quy tắc cụ thể và mở phạm vi tối thiểu cần dùng.

## 5. Container A truy cập container B bằng DNS hoặc địa chỉ mạng

Nếu hai container cần giao tiếp, cách thông dụng là đặt chúng vào cùng một user-defined bridge network hoặc cùng một mạng Compose.

Ví dụ tạo mạng và khởi chạy web server:

~~~bash
docker network create app-net

docker run -d \
  --name web \
  --network app-net \
  nginx:alpine
~~~

Khởi chạy container client trong cùng mạng:

~~~bash
docker run --rm \
  --network app-net \
  busybox:1.36 \
  wget -qO- http://web:80
~~~

Trong user-defined bridge network, Docker cung cấp DNS nội bộ để container có thể phân giải tên container hoặc network alias. Client gọi **web:80**, không gọi localhost:80.

Đường đi:

~~~text
Container client
     |
     | DNS query: web
     v
Docker embedded DNS
     |
     v
IP container web trên app-net
     |
     v
Cổng 80 của Nginx
~~~

### 5.1. Dùng service name trong Docker Compose

Compose thường tạo một network mặc định cho các service trong project. Các service trên cùng network có thể truy cập nhau bằng tên service.

Ví dụ:

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    depends_on:
      - database

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: dev-password
~~~

API dùng hostname **database** để kết nối tới PostgreSQL:

~~~text
database:5432
~~~

Không dùng localhost:5432 vì localhost trong container API là chính container API. Compose DNS cho phép service name trỏ tới địa chỉ IP của container database trên network chung.

Trong ví dụ production, password nên được cấp qua secret mechanism phù hợp thay vì ghi trực tiếp trong file Compose được commit vào repository.

### 5.2. Dùng cổng container, không dùng host port giữa các service

Giả sử Compose khai báo:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "8080:8080"

  database:
    image: postgres:17
    ports:
      - "15432:5432"
~~~

API kết nối database qua:

~~~text
database:5432
~~~

không phải localhost:15432 hoặc database:15432. Cổng 15432 là cổng host được publish để client bên ngoài Docker truy cập. Các container trên cùng network giao tiếp trực tiếp tới cổng container 5432.

Nếu không cần host truy cập database, có thể bỏ publish port của database. Việc không publish giúp giảm bề mặt truy cập từ host và mạng bên ngoài.

### 5.3. Network alias

Một container có thể có alias trên network:

~~~bash
docker run -d \
  --name catalog-db \
  --network app-net \
  --network-alias database \
  postgres:17
~~~

Các container khác trên app-net có thể sử dụng tên alias **database** để tìm dịch vụ. Alias hữu ích khi tên container cụ thể thay đổi nhưng ứng dụng cần một tên dịch vụ ổn định.

DNS có thể trả nhiều địa chỉ khi một tên được gắn với nhiều endpoint. Ứng dụng client cần xử lý kết nối, timeout và retry phù hợp, không nên giả định mọi lần phân giải chỉ có một IP cố định.

## 6. Vì sao localhost của container A không tới container B?

Giả sử container A chạy API ở cổng 8080 và container B chạy database ở cổng 5432.

Nếu A gọi:

~~~text
localhost:5432
~~~

kết nối được gửi tới loopback của A. Nếu A không có server ở cổng 5432, kết nối sẽ bị từ chối hoặc timeout. Database trong B không nhận được gói tin này.

Muốn A truy cập B, cần một trong các cơ chế:

- Đặt A và B vào cùng user-defined network rồi dùng tên B hoặc alias.
- Dùng địa chỉ IP của B trong network chung, dù service name thường ổn định và dễ quản lý hơn.
- Thiết kế network/routing phù hợp nếu hai container thuộc các mạng khác nhau.
- Chia sẻ network namespace có chủ đích trong trường hợp sidecar cần dùng chung loopback.

Không nên hard-code IP container vào cấu hình ứng dụng vì IP có thể thay đổi khi container được tạo lại hoặc network được cấu hình lại.

### 6.1. Container có thể chia sẻ network namespace trong trường hợp đặc biệt

Docker hỗ trợ chạy container dùng network namespace của container khác:

~~~bash
docker run -d --name app-main nginx:alpine

docker run --rm \
  --network container:app-main \
  busybox:1.36 \
  sh -c 'wget -qO- http://127.0.0.1:80'
~~~

Container thứ hai dùng chung network namespace với app-main. Khi đó, localhost của hai tiến trình cùng trỏ vào một loopback vì chúng thực sự dùng chung namespace mạng.

Cách này có thể hữu ích cho sidecar như proxy hoặc agent giám sát cần truy cập cổng loopback của ứng dụng. Tuy nhiên, hai container cũng chia sẻ interface, IP và network stack; chúng không còn có ranh giới mạng độc lập.

Không dùng chế độ này chỉ để tránh cấu hình DNS hoặc port. Cần cân nhắc vòng đời, quyền truy cập, xung đột cổng và mức cô lập mong muốn.

## 7. Host network mode và những khác biệt cần lưu ý

Docker có chế độ network host:

~~~bash
docker run --rm --network host nginx:alpine
~~~

Trên Linux Docker Engine, container dùng network namespace của host thay vì namespace mạng riêng thông thường. Vì vậy, loopback trong container gắn với loopback của host và các cổng được bind trực tiếp trên host network stack. Không dùng -p theo cách thông thường trong host mode vì container không có network namespace bridge riêng để Docker chuyển tiếp port.

Host network mode làm giảm mức cô lập mạng và có thể gây xung đột cổng với dịch vụ host hoặc container khác.

Docker Desktop chạy Linux container thông qua môi trường Linux VM/WSL2 và lớp mạng do Docker Desktop quản lý. Host networking trên Docker Desktop có hỗ trợ và giới hạn phụ thuộc phiên bản/cấu hình; hành vi không nên được giả định giống hoàn toàn Linux Engine cài trực tiếp. Với ứng dụng phát triển thông thường, publish port và host.docker.internal thường dễ dự đoán hơn.

Không nhầm host network mode với việc publish port. Publish port vẫn giữ network namespace container riêng và tạo đường chuyển tiếp; host mode chia sẻ network namespace của host theo cơ chế nền tảng hỗ trợ.

## 8. Docker Desktop trên Windows và WSL 2

Trên Windows, Docker Desktop thường chạy Linux container trong môi trường Linux được quản lý bởi Docker Desktop, có tích hợp WSL 2 tùy cấu hình. Tiến trình Windows, distro WSL của người dùng và container không nhất thiết cùng một network namespace.

Vì vậy, địa chỉ localhost phải được hiểu theo vị trí tiến trình:

| Tiến trình | localhost trỏ tới |
|---|---|
| Ứng dụng Windows | Loopback của Windows |
| Shell trong WSL distro | Loopback của network namespace WSL |
| Tiến trình trong Linux container | Loopback của container |
| Container khác | Loopback của container đó, trừ khi chia sẻ namespace mạng |

WSL 2 có cơ chế mạng riêng và khả năng tích hợp localhost forwarding tùy chế độ mạng và cấu hình. Không nên dựa vào một giả định chung rằng localhost của Windows, WSL và container luôn là cùng một endpoint.

Với container cần gọi dịch vụ Windows host, ưu tiên tên **host.docker.internal** do Docker Desktop cung cấp. Với Windows host cần gọi container, publish port và truy cập qua localhost của Windows là mẫu phổ biến:

~~~bash
docker run -d --name web -p 127.0.0.1:8080:80 nginx:alpine
~~~

Sau đó trên Windows host:

~~~powershell
curl http://localhost:8080
~~~

Với container cần gọi container khác, đặt chúng vào cùng Docker network hoặc cùng Compose project và dùng service name.

### 8.1. Dịch vụ chạy trong WSL distro

Nếu một dịch vụ chạy trong distro WSL, container có thể cần truy cập dịch vụ đó qua địa chỉ mạng mà môi trường Docker Desktop định tuyến được. Tùy cấu hình WSL networking và Docker Desktop, đường đi có thể khác với một dịch vụ chạy trực tiếp trên Windows host.

Khi kết nối thất bại:

1. Xác định tiến trình server chạy trên Windows, WSL distro hay container.
2. Kiểm tra địa chỉ và cổng mà server đang bind.
3. Từ đúng môi trường client, kiểm tra DNS và route.
4. Kiểm tra firewall, VPN và chính sách mạng.
5. Dùng hostname hoặc địa chỉ gateway được hỗ trợ cho đúng môi trường.
6. Tránh dùng địa chỉ IP WSL cố định trong cấu hình lâu dài vì nó có thể thay đổi sau khi WSL khởi động lại.

Nếu ứng dụng có thể được đóng gói thành container, đưa các service vào cùng Compose network thường giúp địa chỉ và phụ thuộc dễ quản lý hơn.

## 9. Binding address: 127.0.0.1, 0.0.0.0 và địa chỉ container

Địa chỉ bind quyết định interface nào nhận kết nối tới server.

| Địa chỉ bind | Ý nghĩa trong network namespace |
|---|---|
| 127.0.0.1 | Chỉ nhận kết nối qua IPv4 loopback của namespace đó |
| ::1 | Chỉ nhận kết nối qua IPv6 loopback |
| 0.0.0.0 | Nhận kết nối trên tất cả IPv4 interface phù hợp |
| IP cụ thể của container | Nhận kết nối tới interface/địa chỉ đó |
| :: | Bind IPv6 wildcard; hành vi dual-stack tùy cấu hình hệ điều hành |

Ví dụ ứng dụng Node.js:

~~~javascript
server.listen(8080, "127.0.0.1");
~~~

Chỉ tiến trình trong cùng network namespace có thể kết nối tới loopback đó.

Để nhận kết nối từ container khác hoặc từ cổng được publish:

~~~javascript
server.listen(8080, "0.0.0.0");
~~~

Ứng dụng lúc này lắng nghe trên các interface IPv4 của container. Cần kết hợp firewall và network policy để kiểm soát nguồn kết nối.

### 9.1. Lỗi IPv4 và IPv6

Một số hệ thống phân giải localhost thành cả ::1 và 127.0.0.1. Nếu ứng dụng chỉ bind IPv4 nhưng client thử IPv6 trước, kết nối có thể thất bại dù server đang chạy.

Khi điều tra, hãy kiểm tra cả:

~~~bash
getent hosts localhost
ss -lnt
~~~

Không phải image nào cũng có getent hoặc ss. Có thể dùng công cụ tương đương đã có trong môi trường. Để kiểm tra một endpoint IPv4 cụ thể, thử 127.0.0.1 thay vì localhost; để kiểm tra IPv6, dùng ::1 nếu server có bind IPv6.

## 10. Các lệnh kiểm tra đường đi mạng

Khi gặp lỗi localhost, hãy xác định nơi tiến trình chạy trước khi thay đổi cấu hình.

### 10.1. Kiểm tra container và port mapping

~~~bash
docker ps
docker port web-demo
docker inspect --format '{{json .NetworkSettings.Networks}}' web-demo
~~~

Các lệnh này cho biết container có đang chạy, cổng nào được publish và container đang kết nối với network nào.

### 10.2. Kiểm tra tiến trình lắng nghe trong container

~~~bash
docker exec web-demo sh -c 'cat /proc/net/tcp'
~~~

Nếu image có công cụ ss:

~~~bash
docker exec web-demo ss -lnt
~~~

Kiểm tra server bind vào 127.0.0.1, 0.0.0.0 hay địa chỉ cụ thể. Với image tối giản, công cụ chẩn đoán có thể không được cài; không nên thêm hàng loạt công cụ debug vào image production chỉ để kiểm tra tạm thời.

### 10.3. Kiểm tra DNS và kết nối container-to-container

~~~bash
docker network inspect app-net
~~~

Có thể chạy một container client tạm trong cùng network:

~~~bash
docker run --rm --network app-net busybox:1.36 nslookup web
docker run --rm --network app-net busybox:1.36 wget -qO- http://web:80
~~~

Nếu DNS không phân giải, kiểm tra hai container có cùng user-defined network hay không và tên service/container/alias có đúng không.

### 10.4. Kiểm tra container-to-host

Trong container:

~~~bash
docker run --rm alpine:3.20 sh -c 'getent hosts host.docker.internal'
~~~

Nếu image không có getent, có thể dùng nslookup hoặc công cụ DNS phù hợp. Sau đó thử kết nối đúng cổng host.

Trên host, kiểm tra dịch vụ có đang lắng nghe:

~~~powershell
netstat -ano | findstr :9000
~~~

Trên Linux host:

~~~bash
ss -lntp
~~~

Kiểm tra địa chỉ bind, firewall và route. Nếu server chỉ bind vào loopback, container sẽ không truy cập được qua gateway.

## 11. Ví dụ tổng hợp: API, database và dịch vụ host

Giả sử môi trường phát triển có ba thành phần:

- API chạy trong container.
- PostgreSQL chạy trong container khác.
- Mock payment service chạy trực tiếp trên host ở cổng 9000.

Thiết kế mạng:

~~~text
Windows host
+------------------------------------------------------+
| localhost:8080                                       |
|       |                                              |
|       +-- Published port --> API container:8080       |
|                                                      |
| Mock payment service:9000                            |
|       ^                                              |
|       | host.docker.internal:9000                    |
+-------|----------------------------------------------+
        |
        v
Docker network: dev-net
+-----------------------------+
| API container               |
| localhost = API container   |
| DB_HOST=database            |
| PAYMENT_URL=host.docker...  |
+-------------+---------------+
              |
              | database:5432
              v
+-----------------------------+
| PostgreSQL container        |
| localhost = DB container    |
| Port 5432                   |
+-----------------------------+
~~~

Compose minh họa:

~~~yaml
services:
  api:
    image: example/catalog-api:dev
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      DB_HOST: database
      DB_PORT: "5432"
      PAYMENT_URL: http://host.docker.internal:9000
    extra_hosts:
      - "host.docker.internal:host-gateway"
    depends_on:
      - database

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: dev-password
~~~

Trong Docker Desktop, host.docker.internal thường đã được cung cấp; extra_hosts với host-gateway hữu ích cho Docker Engine Linux. Cấu hình cần điều chỉnh theo nền tảng thực tế.

API sử dụng:

- localhost:8080 để kiểm tra chính API từ bên trong API container.
- database:5432 để kết nối PostgreSQL.
- host.docker.internal:9000 để gọi mock payment service trên host.

Trình duyệt Windows sử dụng localhost:8080 để gọi API đã publish. Database không cần publish cổng nếu chỉ API truy cập nó trong network riêng.

Mock payment service trên host phải bind vào địa chỉ có thể nhận kết nối từ Docker network và firewall phải cho phép đường kết nối đó. Nếu chỉ bind 127.0.0.1 trên host, URL host.docker.internal có thể phân giải đúng nhưng kết nối vẫn bị từ chối.

## 12. Bảo mật khi publish port và truy cập host

Mở cổng làm thay đổi bề mặt truy cập của dịch vụ. Cần xác định ai thực sự cần kết nối.

Một số nguyên tắc:

- Chỉ publish port khi cần client ngoài container truy cập.
- Bind vào 127.0.0.1 của host nếu chỉ cần truy cập cục bộ.
- Không publish database, cache hoặc admin port ra mạng ngoài nếu không cần.
- Dùng firewall để giới hạn nguồn truy cập.
- Không coi host.docker.internal là cơ chế xác thực; dịch vụ host vẫn cần authentication và authorization phù hợp.
- Không bind mọi dịch vụ debug vào 0.0.0.0 mà không xem xét firewall.
- Dùng network riêng để giới hạn các container có thể giao tiếp.
- Không hard-code IP container thay đổi theo vòng đời.
- Kiểm tra cả IPv4 và IPv6 khi cấu hình bind và firewall.

Port mapping chỉ tạo đường kết nối. Nó không bảo vệ ứng dụng khỏi truy cập trái phép và không thay thế kiểm soát danh tính.

## 13. Những nhầm lẫn thường gặp

**Dùng localhost trong container để gọi host.** Localhost trỏ tới network namespace của container. Trên Docker Desktop, dùng host.docker.internal cho kết nối tới host.

**Container A gọi localhost để tới container B.** Mỗi container có loopback riêng. Dùng service name hoặc network alias trong mạng chung.

**Nghĩ rằng EXPOSE tự publish port.** EXPOSE là metadata trong image. Dùng -p hoặc -P để publish port.

**Publish port rồi ứng dụng vẫn không truy cập được.** Ứng dụng có thể chỉ bind vào 127.0.0.1 bên trong container. Kiểm tra và bind vào interface phù hợp như 0.0.0.0 khi cần.

**Dùng host port giữa hai container.** Container trên cùng network thường kết nối trực tiếp tới service name và container port, ví dụ database:5432.

**Dịch vụ host chỉ bind 127.0.0.1 nhưng container gọi host gateway.** Host gateway không phải loopback của host. Dịch vụ cần lắng nghe trên interface mà container có thể truy cập.

**Cho rằng Windows, WSL 2 và container dùng chung localhost.** Chúng có thể nằm trong các network namespace và lớp mạng khác nhau. Xác định vị trí server và client trước khi chọn địa chỉ.

**Dùng host network mode như thể giống port publishing.** Host mode chia sẻ network namespace theo khả năng nền tảng; publish port tạo chuyển tiếp vào container có namespace riêng.

**Hard-code IP container.** IP có thể thay đổi khi container được tạo lại. Dùng DNS service name trên user-defined network hoặc Compose.

## 14. Quy trình xử lý lỗi kết nối localhost

Khi một request không tới được dịch vụ, thực hiện lần lượt:

1. **Xác định client:** lệnh được chạy từ Windows host, WSL, container A hay container B?
2. **Xác định server:** dịch vụ đích chạy trên host, container nào hay môi trường WSL?
3. **Xác định namespace:** localhost của client thuộc network namespace nào?
4. **Kiểm tra bind address:** server lắng nghe trên loopback hay interface mạng?
5. **Chọn địa chỉ đúng:** host publish port, host.docker.internal hoặc service name/container port.
6. **Kiểm tra DNS và route:** tên có phân giải và có đường tới địa chỉ đích không?
7. **Kiểm tra port và firewall:** server có lắng nghe đúng cổng, firewall có cho phép không?
8. **Kiểm tra log:** xác định lỗi là connection refused, timeout, DNS failure hay lỗi ứng dụng.
9. **Kiểm tra lại sau khi container được tạo lại:** bảo đảm cấu hình dùng tên dịch vụ ổn định thay vì IP tạm thời.

Phân biệt các lỗi thường gặp:

| Lỗi | Khả năng nguyên nhân |
|---|---|
| Connection refused | Địa chỉ tới được nhưng không có server lắng nghe hoặc firewall chủ động từ chối |
| Timeout | Route, firewall, server quá tải hoặc gói tin không nhận được phản hồi |
| Name resolution failure | DNS hoặc hostname không tồn tại trong network hiện tại |
| HTTP 404/500 | Kết nối TCP đã tới ứng dụng; vấn đề nằm ở route hoặc xử lý ứng dụng |
| Chỉ host truy cập được | Container chưa publish/định tuyến đúng hoặc server bind sai interface |
| Chỉ một container truy cập được | Các container không cùng network hoặc DNS/alias khác nhau |

## 15. Bài thực hành: xác định localhost thuộc về ai

Bài thực hành sử dụng hai container và một dịch vụ trên host để quan sát ranh giới mạng. Cần có Docker Engine hoặc Docker Desktop đang chạy.

### 15.1. Chạy server trong container

~~~bash
docker run -d --name web-one -p 127.0.0.1:8080:80 nginx:alpine
~~~

Trên host, truy cập:

~~~bash
curl http://127.0.0.1:8080
~~~

Kết quả mong đợi là trang phản hồi từ Nginx. Đây là kết nối tới loopback host, sau đó Docker chuyển tiếp tới container.

### 15.2. Gọi localhost từ container khác

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -T 2 -qO- http://127.0.0.1:8080'
~~~

Lệnh này không truy cập web-one. Nó gọi loopback của container tạm và thường thất bại vì không có server ở cổng đó.

### 15.3. Tạo network và dùng DNS service

~~~bash
docker network create lab-net

docker run -d \
  --name web-two \
  --network lab-net \
  nginx:alpine

docker run --rm \
  --network lab-net \
  busybox:1.36 \
  wget -qO- http://web-two:80
~~~

Client truy cập được Nginx qua tên web-two vì hai container cùng user-defined network.

### 15.4. Gọi dịch vụ host

Khởi chạy một HTTP server trên host ở cổng 9000, bảo đảm server bind vào interface có thể truy cập từ Docker. Sau đó chạy:

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -T 3 -qO- http://host.docker.internal:9000'
~~~

Nếu dùng Docker Engine Linux và tên chưa được phân giải:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  sh -c 'wget -T 3 -qO- http://host.docker.internal:9000'
~~~

Quan sát khác biệt giữa địa chỉ localhost và host.docker.internal.

### 15.5. Dọn tài nguyên thử nghiệm

~~~bash
docker rm -f web-one web-two
docker network rm lab-net
~~~

## 16. Checklist lựa chọn địa chỉ

- [ ] Đã xác định tiến trình client chạy trên host, WSL hay container.
- [ ] Đã xác định tiến trình server nằm ở đâu.
- [ ] Không dùng localhost của container để gọi dịch vụ host.
- [ ] Không dùng localhost của container A để gọi container B.
- [ ] Host truy cập container qua port đã publish.
- [ ] Container truy cập host qua host.docker.internal hoặc gateway phù hợp.
- [ ] Container-to-container dùng service name hoặc network alias.
- [ ] Các service cần giao tiếp đã tham gia cùng user-defined network hoặc Compose network.
- [ ] Server bind vào interface phù hợp, không chỉ loopback khi cần nhận kết nối bên ngoài namespace.
- [ ] Cổng được chọn đúng: host port cho client host, container port cho client cùng network.
- [ ] Firewall và phạm vi publish port đã được kiểm tra.
- [ ] Cấu hình không phụ thuộc IP container tạm thời.
- [ ] Đã kiểm tra riêng hành vi trên Windows, WSL 2 và Docker Desktop nếu môi trường sử dụng các lớp này.

## 17. Kết luận

Localhost luôn trỏ tới loopback của network namespace hiện tại. Host, mỗi container và môi trường WSL có thể có loopback riêng, vì vậy cùng một địa chỉ 127.0.0.1 không nhất thiết dẫn tới cùng một dịch vụ. Đây là nguyên nhân cốt lõi của nhiều lỗi kết nối khi phát triển ứng dụng container.

Hãy chọn địa chỉ theo vị trí của client và server: host truy cập container qua port publishing; container truy cập host qua host.docker.internal hoặc gateway phù hợp; các container giao tiếp qua service name trên network chung. Kiểm tra thêm bind address, cổng, DNS, route và firewall. Khi nắm được các ranh giới này, nhóm có thể thiết kế mạng container rõ ràng, giảm lỗi cấu hình và giới hạn bề mặt truy cập trong môi trường phát triển lẫn triển khai.
