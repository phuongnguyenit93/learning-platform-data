# So sánh default bridge với user-defined bridge

Docker bridge network kết nối các container trên cùng Docker host thông qua một mạng bridge ảo. Docker có hai cách sử dụng phổ biến: bridge mặc định do Docker tạo sẵn và bridge do người vận hành tự tạo. Cả hai đều cho phép container giao tiếp qua địa chỉ IP và có thể publish cổng ra host, nhưng khác nhau đáng kể về DNS, khả năng cấu hình, quản lý thành viên và mức độ cô lập. Với ứng dụng cần nhiều container giao tiếp ổn định theo tên dịch vụ, user-defined bridge thường là lựa chọn phù hợp hơn.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này đặt hai loại bridge cạnh nhau để giải thích cách Docker nối container vào mạng, cách name resolution hoạt động, cách cấu hình và kiểm tra kết nối, cũng như cách chọn network phù hợp cho môi trường phát triển và triển khai.

## 1. Bridge network hoạt động như thế nào?

Bridge là một mạng lớp 2 ảo trên một Docker host. Trên Linux, Docker thường tạo một Linux bridge trên host, cấp địa chỉ IP cho endpoint của container và thiết lập quy tắc chuyển tiếp/NAT để container có thể giao tiếp ra ngoài. Mỗi container tham gia bridge có network interface trong network namespace riêng.

Mô hình đơn giản:

~~~text
                 Docker host
  +---------------------------------------------+
  |                                             |
  |       Linux bridge                          |
  |       +----------------------+              |
  |       |                      |              |
  |   veth endpoint          veth endpoint       |
  |       |                      |              |
  |   Container A            Container B         |
  |   172.20.0.2              172.20.0.3         |
  |                                             |
  |       NAT / routing / firewall rules        |
  +---------------------|-----------------------+
                        |
                     Host NIC
                        |
                     External network
~~~

Mỗi container có network namespace riêng, gồm interface, địa chỉ IP, bảng định tuyến và các socket riêng. Docker nối các interface của container vào bridge để những endpoint cùng mạng có thể giao tiếp.

Các đặc điểm chung của bridge network:

- Container cùng bridge có thể giao tiếp trực tiếp qua địa chỉ IP và port nếu ứng dụng lắng nghe đúng interface và không có quy tắc chặn.
- Container thường có thể khởi tạo kết nối outbound qua host nhờ NAT hoặc cơ chế routing tương ứng.
- Kết nối từ bên ngoài host đến dịch vụ trong container thường cần publish port hoặc cấu hình routing phù hợp.
- Container thuộc các bridge network khác nhau được tách biệt ở mức mạng theo cấu hình mặc định; muốn giao tiếp cần nối vào mạng chung hoặc cấu hình routing thích hợp.
- Địa chỉ IP container có thể thay đổi khi container được tạo lại; tên và alias trên user-defined bridge giúp tránh phụ thuộc IP cố định.

## 2. Default bridge là gì?

Khi Docker Engine khởi tạo, nó thường tạo sẵn một network có tên **bridge**. Đây là default bridge network. Nếu chạy container mà không chỉ định network, Docker thường gắn container vào mạng mặc định này.

Ví dụ:

~~~bash
docker run -d --name web-default nginx:alpine
~~~

Container web-default được kết nối vào default bridge. Có thể chỉ rõ mạng này:

~~~bash
docker run -d --name web-default-2 \
  --network bridge \
  nginx:alpine
~~~

Kiểm tra các network:

~~~bash
docker network ls
~~~

Inspect default bridge:

~~~bash
docker network inspect bridge
~~~

Default bridge thuận tiện cho thử nghiệm nhanh hoặc workload đơn giản trên một host. Tuy nhiên, nó là mạng dùng chung mặc định của các container không chỉ định network. Điều này làm ranh giới kết nối giữa các ứng dụng khó quản lý hơn khi số lượng container tăng.

## 3. User-defined bridge là gì?

User-defined bridge là mạng bridge do người vận hành tạo bằng Docker CLI hoặc công cụ quản lý như Docker Compose. Mạng này có tên riêng, subnet và gateway do Docker quản lý hoặc do người vận hành chỉ định.

Tạo một mạng:

~~~bash
docker network create app-net
~~~

Tạo container tham gia mạng:

~~~bash
docker run -d --name api \
  --network app-net \
  my-api:1.0

docker run -d --name web \
  --network app-net \
  nginx:alpine
~~~

Hai container cùng tham gia app-net. Docker cung cấp DNS nội bộ để container có thể tìm nhau bằng tên hoặc network alias. Ví dụ, ứng dụng web có thể gọi API qua hostname **api** nếu tên đó duy nhất trong phạm vi mạng.

Kiểm tra cấu hình:

~~~bash
docker network inspect app-net
~~~

User-defined bridge cho phép chia mạng theo ứng dụng hoặc nhóm dịch vụ. Mỗi mạng có thể có cấu hình subnet, gateway, driver options và chính sách kết nối riêng phù hợp với nhu cầu.

## 4. So sánh nhanh default bridge và user-defined bridge

| Tiêu chí | Default bridge | User-defined bridge |
|---|---|---|
| Tạo mạng | Docker tạo sẵn | Người vận hành tạo |
| Cách sử dụng mặc định | Container không chỉ định network thường được gắn vào đây | Container phải chỉ định hoặc được công cụ điều phối gắn vào |
| DNS theo tên container | Không có cơ chế DNS tự động theo tên container như user-defined bridge; thường phải dùng IP hoặc legacy link | Có DNS tích hợp, phân giải tên container và network alias trong cùng mạng |
| Alias | Không hỗ trợ cơ chế alias DNS linh hoạt như user-defined bridge | Hỗ trợ network alias |
| Cấu hình subnet/gateway | Chủ yếu chịu cấu hình daemon cho default bridge | Có thể cấu hình riêng khi tạo từng mạng |
| Cô lập ứng dụng | Các container mặc định có thể cùng nằm trên một mạng chung | Có thể tạo mạng riêng cho từng ứng dụng hoặc nhóm dịch vụ |
| Kết nối container đang chạy | Không có cách connect/disconnect linh hoạt như user-defined bridge trong các phiên bản Docker hiện đại | Có thể connect/disconnect container khi container đang chạy |
| Publish port | Hỗ trợ -p và -P | Hỗ trợ -p và -P |
| Phù hợp | Thử nghiệm đơn giản, tương thích workload cũ | Ứng dụng nhiều container, môi trường cần quản lý DNS và network rõ ràng |

Khác biệt quan trọng nhất trong vận hành hàng ngày là DNS tự động theo tên và khả năng quản lý mạng riêng. Default bridge vẫn hoạt động và hỗ trợ giao tiếp IP, nhưng user-defined bridge giảm nhu cầu cấu hình IP thủ công.

## 5. DNS và service discovery

Trên user-defined bridge, Docker cung cấp DNS nhúng cho container. Container có thể tra cứu tên container hoặc alias của container khác trong cùng network. Điều này cho phép ứng dụng dùng tên dịch vụ ổn định thay vì lưu địa chỉ IP có thể thay đổi.

Ví dụ:

~~~bash
docker network create backend-net

docker run -d --name database \
  --network backend-net \
  -e POSTGRES_PASSWORD=example \
  postgres:16

docker run --rm --network backend-net \
  postgres:16 pg_isready -h database
~~~

Lệnh kiểm tra dùng hostname **database**. Docker DNS phân giải tên đó thành địa chỉ endpoint hiện tại trên backend-net.

Có thể khai báo alias riêng:

~~~bash
docker run -d --name postgres-primary \
  --network backend-net \
  --network-alias db \
  postgres:16
~~~

Container khác cùng mạng có thể tra cứu hostname **db**. Alias hữu ích khi tên container không nên trở thành tên dịch vụ mà ứng dụng phụ thuộc.

Trên default bridge, Docker không cung cấp DNS tự động theo tên container tương tự. Container thường phải giao tiếp bằng IP hoặc dùng cơ chế legacy như **--link**. Legacy links là cơ chế cũ và không nên dùng làm nền tảng cho thiết kế mới. Nếu cần service discovery đơn giản trên một host, hãy tạo user-defined bridge.

DNS của user-defined bridge chỉ giải quyết tên trong phạm vi mạng liên quan. Nếu hai container không cùng network và không có cấu hình DNS/routing khác, không thể mặc định rằng tên của container bên kia sẽ được phân giải.

## 6. Cô lập giữa các network

User-defined bridge giúp chia các container thành các nhóm kết nối riêng. Ví dụ ứng dụng ba tầng có thể chia frontend và backend:

~~~text
                  Host / clients
                       |
                 publish 8080
                       |
                 frontend-net
                       |
                    web app
                       |
                  backend-net
                       |
                    api app
                       |
                  database-net
                       |
                    database
~~~

Một container có thể tham gia nhiều network nếu cần đóng vai trò kết nối giữa các nhóm. Ví dụ API có thể nối vào frontend-net và backend-net, trong khi database chỉ nối vào backend-net.

Tạo các mạng:

~~~bash
docker network create frontend-net
docker network create backend-net
~~~

Chạy API trên hai mạng:

~~~bash
docker run -d --name api \
  --network backend-net \
  my-api:1.0

docker network connect frontend-net api
~~~

Chạy database chỉ trên backend:

~~~bash
docker run -d --name db \
  --network backend-net \
  postgres:16
~~~

Container web chỉ cần nối vào frontend-net. Database không được nối trực tiếp vào frontend-net, nên các container chỉ ở frontend-net không có đường kết nối trực tiếp đến database qua mạng Docker đó.

Đây là cách phân chia vùng kết nối, không phải cơ chế firewall ứng dụng hoàn chỉnh. Container có thể được nối thêm vào network khác, host có quyền quản trị mạng và các cổng được publish có thể mở đường truy cập từ bên ngoài. Cần kết hợp network design, quyền quản trị Docker, firewall và xác thực ở cấp ứng dụng.

## 7. Cấu hình subnet, gateway và IPAM

Khi tạo user-defined bridge, Docker tự cấp subnet và địa chỉ IP nếu không chỉ định. Có thể yêu cầu subnet và gateway cụ thể:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.0.0/24 \
  --gateway 172.30.0.1 \
  app-net
~~~

Inspect để xem IPAM:

~~~bash
docker network inspect app-net
~~~

Nếu cần gán IP tĩnh cho container:

~~~bash
docker run -d --name api \
  --network app-net \
  --ip 172.30.0.10 \
  my-api:1.0
~~~

Địa chỉ phải thuộc subnet và chưa được cấp cho endpoint khác. Chỉ dùng IP tĩnh khi có lý do vận hành rõ ràng; DNS theo tên hoặc alias thường linh hoạt hơn khi container được tạo lại.

Chọn subnet không trùng với mạng LAN, VPN, mạng cloud hoặc các Docker network khác. Subnet bị chồng lấn có thể làm routing sai hoặc khiến host không truy cập được một số đích. Trong môi trường nhiều host, cần phối hợp dải IP với nhóm quản trị mạng.

## 8. Kết nối và ngắt kết nối container khỏi user-defined bridge

Một ưu điểm quan trọng của user-defined bridge là có thể gắn hoặc tháo container đang chạy:

~~~bash
docker network connect app-net api
docker network disconnect app-net api
~~~

Lệnh connect tạo endpoint cho container trên network. Docker cấp IP và cập nhật DNS cho tên/alias trong phạm vi mạng. Lệnh disconnect loại bỏ endpoint khỏi network đó.

Xem container đang tham gia network nào:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Xem danh sách endpoint:

~~~bash
docker network inspect app-net
~~~

Một container có thể tham gia nhiều user-defined bridge cùng lúc. Điều này giúp phân tách giao tiếp theo vai trò, nhưng cũng cần kiểm soát để container không vô tình trở thành cầu nối giữa các vùng mạng không nên liên thông.

## 9. Publish port và giao tiếp giữa container

Default bridge và user-defined bridge đều hỗ trợ publish port bằng tùy chọn **-p** hoặc **-P**. EXPOSE trong Dockerfile chỉ là metadata; nó không tự publish cổng host.

Ví dụ publish dịch vụ web trên user-defined bridge:

~~~bash
docker run -d --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
~~~

Host truy cập qua loopback port 8080. Container khác cùng app-net có thể truy cập Nginx qua tên **web** và container port 80 mà không cần đi vòng qua host port đã publish.

Phân biệt hai luồng:

- **Container-to-container:** các container cùng bridge giao tiếp trực tiếp qua IP/port của container; trên user-defined bridge có thể dùng tên hoặc alias.
- **Host/external-to-container:** dùng port mapping, routing hoặc cơ chế mạng khác. Publish port tạo đường vào từ host theo bind address được chọn.

Không cần publish tất cả cổng nội bộ chỉ để các container cùng user-defined bridge giao tiếp. Publish chỉ khi client từ host hoặc mạng ngoài cần truy cập dịch vụ qua host port.

## 10. Các tùy chọn cấu hình riêng của user-defined bridge

Có thể cấu hình một số thuộc tính khi tạo network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.31.0.0/24 \
  --gateway 172.31.0.1 \
  --opt com.docker.network.bridge.name=br-app \
  app-net
~~~

Tùy chọn driver có thể điều khiển tên Linux bridge và một số hành vi mạng khác. Những tùy chọn khả dụng phụ thuộc Docker Engine, nền tảng và bridge driver.

Một số cấu hình thường được quan tâm:

| Thuộc tính | Mục đích |
|---|---|
| **subnet/gateway** | Chọn dải địa chỉ và gateway của network |
| **--ip-range** | Giới hạn dải IP cấp cho endpoint |
| **--aux-address** | Dành riêng một số địa chỉ khỏi cấp phát tự động |
| **--internal** | Tạo network nội bộ, hạn chế kết nối ra ngoài theo hành vi của Docker |
| **--ipv6** | Bật IPv6 cho network khi host được cấu hình hỗ trợ |
| **--opt** | Truyền tùy chọn cho bridge driver |
| **--label** | Gắn metadata để quản lý network |

Ví dụ tạo network internal:

~~~bash
docker network create --driver bridge --internal backend-isolated
~~~

Network internal phù hợp với nhóm dịch vụ chỉ cần giao tiếp nội bộ. Cần kiểm tra yêu cầu DNS, routing, truy cập host và hành vi thực tế theo nền tảng trước khi áp dụng. Không nên coi internal là thay thế hoàn toàn firewall hoặc chính sách bảo mật.

## 11. Cấu hình default bridge khác với user-defined bridge

Default bridge được quản lý ở cấp Docker daemon. Một số thiết lập như bridge interface, subnet, gateway hoặc các tùy chọn bridge mặc định được cấu hình qua daemon configuration. Thay đổi có thể ảnh hưởng đến tất cả container dùng default bridge và thường cần khởi động lại daemon theo quy trình quản trị.

Ngược lại, user-defined bridge được cấu hình khi tạo từng network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.28.0.0/24 \
  --gateway 172.28.0.1 \
  project-a

docker network create \
  --driver bridge \
  --subnet 172.29.0.0/24 \
  --gateway 172.29.0.1 \
  project-b
~~~

Hai dự án có thể có network settings riêng. Việc thay đổi một network không yêu cầu sửa cấu hình default bridge của daemon. Điều này giúp phân tách môi trường và giảm nguy cơ ảnh hưởng các ứng dụng khác.

Không nên chỉnh trực tiếp bridge interface hoặc quy tắc iptables/nftables do Docker quản lý khi chưa hiểu cơ chế của daemon. Thay đổi thủ công có thể bị Docker ghi đè hoặc làm đứt kết nối container.

## 12. Docker Compose và user-defined bridge

Docker Compose thường tự tạo một user-defined bridge network cho project nếu file Compose không chỉ định network khác. Các service trong cùng project có thể tìm nhau bằng service name qua DNS.

Ví dụ:

~~~yaml
services:
  api:
    image: my-api:1.0
    networks:
      - backend
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: example
    networks:
      - backend
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    networks:
      - backend

networks:
  backend:
    driver: bridge
~~~

Service web có thể gọi api bằng hostname **api** và API có thể kết nối database bằng hostname **db** trong mạng backend. Compose quản lý tên network và endpoint theo vòng đời project.

Không cần đặt IP tĩnh cho service chỉ để các service khác tìm được nó. Khi container được thay thế trong quá trình cập nhật, DNS service name tiếp tục trỏ đến endpoint hiện hành.

## 13. Khi nào nên chọn loại bridge nào?

| Tình huống | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Chạy một container thử nghiệm đơn giản | Default bridge có thể đủ | Không cần tạo network riêng |
| Chạy nhiều container cần gọi nhau theo tên | User-defined bridge | Có DNS service discovery |
| Chia mạng frontend và backend | Nhiều user-defined bridge | Tách vùng kết nối theo vai trò |
| Cần subnet/gateway riêng cho dự án | User-defined bridge | Cấu hình network độc lập |
| Cần kết nối/ngắt kết nối container khi đang chạy | User-defined bridge | Hỗ trợ network connect/disconnect linh hoạt |
| Duy trì workload cũ dựa trên default bridge | Default bridge trong giai đoạn chuyển đổi | Tránh thay đổi đột ngột; nên lập kế hoạch chuyển sang user-defined bridge |
| Chạy stack nhiều service bằng Compose | User-defined bridge do Compose quản lý | DNS theo service name và vòng đời network theo project |

Trong ứng dụng mới, user-defined bridge thường là lựa chọn mặc định hợp lý cho giao tiếp giữa container trên cùng host. Default bridge vẫn hữu ích cho thử nghiệm nhanh và tương thích, nhưng không thuận tiện khi cần service discovery hoặc phân vùng mạng rõ ràng.

## 14. Chẩn đoán kết nối giữa container

Khi hai container không giao tiếp được, kiểm tra theo thứ tự:

1. Xác nhận cả hai container đang chạy.
2. Kiểm tra chúng có cùng network hay có routing phù hợp.
3. Inspect network để xác nhận endpoint và IP.
4. Với user-defined bridge, kiểm tra DNS name hoặc alias.
5. Xác nhận ứng dụng lắng nghe đúng container port và bind address.
6. Kiểm tra firewall, network options và chính sách bảo mật trên host.
7. Thử kết nối bằng hostname và port, sau đó thử bằng IP để tách lỗi DNS khỏi lỗi đường truyền.

Các lệnh hữu ích:

~~~bash
docker ps
docker network ls
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' api
docker logs api
~~~

Nếu image không có công cụ như ping, curl hoặc nc, có thể chạy một container chẩn đoán tạm thời trên cùng network:

~~~bash
docker run --rm --network app-net alpine:3.20 \
  sh -c 'getent hosts api'
~~~

Nếu tên được phân giải nhưng kết nối TCP thất bại, tập trung kiểm tra listener, port, bind address và firewall. Nếu IP kết nối được nhưng tên không phân giải, kiểm tra network membership, alias và DNS nội bộ.

## 15. Chuyển container từ default bridge sang user-defined bridge

Với container đang dùng default bridge, có thể tạo user-defined bridge rồi kết nối container vào mạng mới:

~~~bash
docker network create app-net
docker network connect app-net web-default
~~~

Sau khi kiểm tra ứng dụng giao tiếp được qua app-net, có thể ngắt default bridge nếu container vẫn còn kết nối vào đó:

~~~bash
docker network disconnect bridge web-default
~~~

Thực hiện chuyển đổi theo từng bước và kiểm tra phụ thuộc IP, port mapping, firewall và cấu hình ứng dụng. Nếu container được tạo bởi Compose hoặc một nền tảng quản lý khác, nên cập nhật cấu hình nguồn rồi triển khai lại để trạng thái mong muốn được lưu bền vững.

Không xóa hoặc thay đổi default bridge chỉ để chuyển một ứng dụng. Đây là network mặc định do Docker quản lý và được nhiều workload có thể đang sử dụng.

## 16. Dọn dẹp network sau khi thực hành

Liệt kê network:

~~~bash
docker network ls
~~~

Xem network còn container nào kết nối:

~~~bash
docker network inspect app-net
~~~

Ngắt kết nối hoặc xóa container thử nghiệm trước khi xóa network:

~~~bash
docker rm -f web api db
docker network rm app-net
~~~

Docker không xóa một network còn endpoint đang sử dụng. Nếu network thuộc project Compose, dùng lệnh down của project để dọn tài nguyên theo cấu hình Compose.

## 17. Checklist thiết kế bridge network

Khi thiết kế mạng container trên một Docker host, hãy xác nhận:

- Đã chọn default bridge hay user-defined bridge theo nhu cầu service discovery.
- Các container cần giao tiếp được gắn vào cùng network phù hợp.
- Ứng dụng dùng hostname/service alias thay vì phụ thuộc IP có thể thay đổi.
- Subnet không chồng lấn với LAN, VPN, cloud hoặc network Docker khác.
- Chỉ publish host port khi client bên ngoài network cần truy cập.
- Bind address của host giới hạn đúng phạm vi truy cập.
- Frontend, backend và database được phân vùng theo nhu cầu.
- Container nhiều mạng không vô tình trở thành cầu nối ngoài dự kiến.
- Firewall và quyền quản trị Docker được kiểm soát.
- Network được tạo và quản lý qua cấu hình có thể tái lập, chẳng hạn Compose.
- Có thể inspect, chẩn đoán và dọn dẹp network sau khi workload kết thúc.

## Kết luận

Default bridge là mạng Docker tạo sẵn cho container không chỉ định network. Nó hỗ trợ giao tiếp qua IP và publish port, nhưng không cung cấp DNS tự động theo tên container như user-defined bridge. User-defined bridge có DNS tích hợp, alias, cấu hình subnet/gateway riêng và khả năng connect/disconnect linh hoạt, nên phù hợp hơn với ứng dụng nhiều container. Khi thiết kế mạng, hãy chia network theo vai trò, dùng tên dịch vụ thay cho IP, chỉ publish cổng cần thiết và kết hợp kiểm soát mạng với firewall cùng xác thực ở cấp ứng dụng.
