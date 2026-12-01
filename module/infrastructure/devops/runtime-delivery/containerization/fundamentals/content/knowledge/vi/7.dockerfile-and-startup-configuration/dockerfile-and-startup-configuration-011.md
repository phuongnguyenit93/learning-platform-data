# EXPOSE là metadata và không tự công bố cổng trên host

Khi viết Dockerfile, chỉ thị **EXPOSE** thường được dùng để khai báo cổng mà ứng dụng trong container dự kiến lắng nghe. Tuy nhiên, khai báo này không tự mở cổng trên máy host, không tạo ánh xạ cổng và không thay đổi firewall. Để truy cập dịch vụ từ bên ngoài container qua cổng của host, người vận hành cần cấu hình publish port khi tạo container, ví dụ bằng tùy chọn **-p** hoặc **-P** của Docker.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này giải thích vai trò của EXPOSE trong Dockerfile, phân biệt cổng bên trong container với cổng trên host, thực hành publish bằng Docker CLI và kiểm tra từng lớp khi dịch vụ không truy cập được.

## 1. EXPOSE khai báo điều gì?

Chỉ thị EXPOSE ghi nhận cổng mà ứng dụng dự kiến sử dụng bên trong container. Ví dụ:

~~~dockerfile
FROM nginx:alpine
EXPOSE 80
~~~

Image được build từ Dockerfile này có metadata cho biết dịch vụ dự kiến sử dụng TCP port 80 trong container. EXPOSE giúp người đọc Dockerfile và công cụ quản lý hiểu ý định của image.

Có thể khai báo nhiều cổng và chỉ rõ giao thức:

~~~dockerfile
EXPOSE 80/tcp
EXPOSE 443/tcp
EXPOSE 53/udp
~~~

Nếu không ghi giao thức, TCP là mặc định. Vì vậy, **EXPOSE 8080** tương đương khai báo cổng TCP 8080. Nếu ứng dụng sử dụng cả TCP và UDP trên cùng số cổng, cần khai báo rõ từng giao thức.

EXPOSE là metadata của image. Chỉ thị này không:

- Mở socket hoặc khiến ứng dụng bắt đầu lắng nghe cổng.
- Thay đổi cấu hình bind address của ứng dụng.
- Tạo ánh xạ từ cổng host sang cổng container.
- Tự mở firewall của host, router hoặc cloud security group.
- Bảo đảm cổng có thể truy cập từ máy khác.

Ứng dụng vẫn phải tự mở socket và lắng nghe đúng địa chỉ, cổng, giao thức. Việc công bố cổng ra host là cấu hình mạng ở thời điểm tạo container.

## 2. Phân biệt container port và host port

Một dịch vụ trong container thường có cổng lắng nghe riêng trong network namespace của container. Khi dùng bridge network, container có địa chỉ IP riêng và port riêng. Host có thể chuyển tiếp lưu lượng từ một cổng của mình đến cổng trong container.

Hai cổng này có thể khác nhau:

~~~text
Client
  |
  | kết nối host:8080
  v
Máy host
  |
  | publish: 8080 -> 80
  v
Container network namespace
  |
  | ứng dụng listen trên 0.0.0.0:80
  v
Ứng dụng web
~~~

Ví dụ, ứng dụng lắng nghe TCP port 80 trong container. Docker publish host port 8080 đến container port 80. Client truy cập địa chỉ host ở cổng 8080, còn ứng dụng vẫn lắng nghe cổng 80.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Container port | **80/tcp** | Cổng ứng dụng lắng nghe trong network namespace của container |
| Host port | **8080** | Cổng trên địa chỉ host được publish cho client |
| Port mapping | **8080:80** | Chuyển lưu lượng host port 8080 đến container port 80 |
| Protocol | **tcp** hoặc **udp** | Giao thức truyền tải được ánh xạ |
| Bind address | **127.0.0.1** hoặc **0.0.0.0** | Địa chỉ host mà cổng publish nhận kết nối |

Container port không nhất thiết bằng host port. Có thể chạy nhiều container cùng lắng nghe port 80 bên trong từng network namespace riêng, sau đó publish chúng ra các host port khác nhau.

## 3. Publish cổng bằng docker run -p

Tùy chọn **-p** hoặc **--publish** tạo ánh xạ cổng khi tạo container. Cú pháp cơ bản:

~~~text
-p HOST_PORT:CONTAINER_PORT
~~~

Ví dụ chạy Nginx và publish host port 8080 đến container port 80:

~~~bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
~~~

Sau khi chạy, client trên máy host có thể truy cập:

~~~bash
curl http://localhost:8080
~~~

Trong ví dụ:

- Nginx lắng nghe port 80 trong container.
- Docker publish host port 8080.
- Request đến host port 8080 được chuyển đến port 80 của container.
- Image có thể khai báo EXPOSE 80 để mô tả cổng dự kiến, nhưng ánh xạ thực tế được tạo bởi tùy chọn -p.

Có thể publish cùng số cổng ở hai phía:

~~~bash
docker run -d --name web-same-port -p 80:80 nginx:alpine
~~~

Hoặc dùng host port khác:

~~~bash
docker run -d --name web-alt-port -p 8081:80 nginx:alpine
~~~

Nếu host port đã được một tiến trình hoặc container khác sử dụng, Docker không thể tạo ánh xạ đó và lệnh chạy container sẽ báo lỗi bind port. Khi đó, chọn host port khác hoặc giải phóng cổng đang bị chiếm.

## 4. Giới hạn địa chỉ host khi publish

Nếu chỉ định dạng **-p HOST_PORT:CONTAINER_PORT**, Docker thường publish trên các địa chỉ host phù hợp, có thể khiến dịch vụ nhận kết nối từ các interface mạng bên ngoài. Nếu chỉ muốn truy cập từ chính host, hãy chỉ rõ loopback:

~~~bash
docker run -d --name local-web \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
~~~

Trong trường hợp này, cổng 8080 chỉ được bind trên địa chỉ loopback IPv4 của host. Client từ máy khác không thể truy cập trực tiếp qua địa chỉ mạng LAN của host bằng ánh xạ này.

Có thể chỉ định một địa chỉ host cụ thể:

~~~bash
docker run -d --name lan-web \
  -p 192.0.2.10:8080:80 \
  nginx:alpine
~~~

Địa chỉ 192.0.2.10 thuộc dải dành cho tài liệu; ví dụ thực tế cần thay bằng địa chỉ được cấu hình trên host. Địa chỉ bind phải tồn tại hoặc được hỗ trợ bởi hệ điều hành và cấu hình mạng của host.

Khi publish ra mọi interface, cần đánh giá firewall và phạm vi người dùng được phép truy cập. Publish port có thể làm dịch vụ trở nên reachable từ các mạng mà host kết nối, tùy routing và firewall. Không nên mặc định rằng chỉ khai báo EXPOSE hoặc dùng -p là đã có kiểm soát truy cập phù hợp.

## 5. Publish các giao thức TCP và UDP

Nếu không chỉ định giao thức trong tùy chọn publish, Docker mặc định sử dụng TCP. Có thể chỉ rõ giao thức:

~~~bash
docker run -d --name dns-demo \
  -p 5353:53/udp \
  dns-image:1.0
~~~

Nếu cần cả TCP và UDP, khai báo hai ánh xạ:

~~~bash
docker run -d --name dns-service \
  -p 5353:53/tcp \
  -p 5353:53/udp \
  dns-image:1.0
~~~

EXPOSE cũng nên ghi giao thức tương ứng trong Dockerfile:

~~~dockerfile
EXPOSE 53/tcp
EXPOSE 53/udp
~~~

Khai báo giao thức giúp metadata mô tả đúng ý định. Việc publish vẫn cần cấu hình riêng khi chạy container.

## 6. Publish tất cả cổng được khai báo bằng -P

Tùy chọn **-P** hoặc **--publish-all** yêu cầu Docker publish các cổng được image khai báo là exposed. Docker tự chọn host port khả dụng, thường trong dải ephemeral port được hệ thống cấp phát:

~~~bash
docker run -d --name web-random-port -P nginx:alpine
~~~

Vì image Nginx khai báo cổng 80, Docker tạo ánh xạ từ một host port được chọn tự động đến container port 80. Xem ánh xạ:

~~~bash
docker port web-random-port
~~~

Kết quả có thể cho biết container port 80/tcp được publish trên một host port như 32768. Giá trị cụ thể phụ thuộc môi trường và không nên hardcode trong script.

Điểm cần nhớ:

- **-P** sử dụng metadata exposed port để quyết định cổng nào được publish.
- **-p** cho phép chỉ định chính xác host port và container port.
- **EXPOSE** không tự publish; nó chỉ cung cấp metadata mà -P có thể sử dụng.
- Nếu image không khai báo cổng exposed, -P không tự đoán cổng ứng dụng đang lắng nghe.

Đối với dịch vụ cần endpoint ổn định, thường dùng -p với host port được chọn rõ ràng hoặc cấu hình qua nền tảng triển khai.

## 7. Có thể publish cổng không khai báo bằng EXPOSE không?

Có. EXPOSE không phải điều kiện bắt buộc để dùng -p. Docker có thể publish cổng container được chỉ định dù Dockerfile không có chỉ thị EXPOSE:

~~~dockerfile
FROM nginx:alpine
# Không khai báo EXPOSE
~~~

Build image và chạy:

~~~bash
docker build -t web-no-expose .
docker run -d --name web-no-expose -p 8080:80 web-no-expose
~~~

Ánh xạ vẫn được tạo vì **-p 8080:80** chỉ rõ cổng cần chuyển tiếp. EXPOSE hữu ích để tài liệu hóa và để -P tìm các cổng cần publish, nhưng không phải điều kiện để Docker chấp nhận một ánh xạ tường minh.

Ngược lại, nếu Dockerfile có EXPOSE 80 nhưng chạy container không có -p hoặc -P, Docker không tự tạo host port mapping:

~~~bash
docker run -d --name web-private nginx:alpine
~~~

Container có thể vẫn chạy Nginx trên port 80. Các container cùng mạng Docker có thể truy cập dịch vụ qua địa chỉ container và port phù hợp, nhưng host port không tự được publish ra bên ngoài.

## 8. EXPOSE không làm ứng dụng tự lắng nghe

Một image có thể khai báo EXPOSE 8080 nhưng tiến trình bên trong không mở cổng đó. Khi ấy, publish port cũng không làm dịch vụ hoạt động. EXPOSE không thay thế cấu hình ứng dụng.

Ví dụ, một web server trong container chỉ bind vào **127.0.0.1:8080**. Trong network namespace của container, địa chỉ loopback chỉ cho phép truy cập từ chính namespace đó. Lưu lượng được chuyển tiếp từ host đến địa chỉ mạng của container sẽ không được socket chỉ bind loopback nhận.

Với dịch vụ cần nhận kết nối qua bridge network, ứng dụng thường cần bind vào địa chỉ phù hợp như **0.0.0.0** cho IPv4 hoặc địa chỉ IPv6 tương ứng, tùy framework và yêu cầu bảo mật.

Ví dụ cấu hình server:

~~~text
Listen address: 0.0.0.0
Listen port:    8080
Protocol:       TCP
~~~

Khi đó Docker có thể publish:

~~~bash
docker run -d --name app-web -p 8080:8080 app-image:1.0
~~~

Nếu ứng dụng chỉ bind localhost bên trong container, cần sửa cấu hình ứng dụng hoặc tham số khởi chạy để lắng nghe trên interface phù hợp. Việc thêm EXPOSE vào Dockerfile không sửa được vấn đề bind address.

## 9. Kiểm tra metadata và port mapping

Có thể xem image khai báo cổng nào bằng:

~~~bash
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  nginx:alpine
~~~

Kết quả thể hiện metadata exposed ports, ví dụ object có khóa **80/tcp**. Đây là thông tin ở cấp image.

Xem cấu hình publish của container:

~~~bash
docker container inspect \
  --format '{{json .NetworkSettings.Ports}}' \
  web-demo
~~~

Trường NetworkSettings.Ports cho biết ánh xạ giữa container port và host binding mà Docker ghi nhận cho container đó.

Lệnh ngắn gọn hơn:

~~~bash
docker port web-demo
~~~

Ba góc nhìn cần phân biệt:

| Lệnh hoặc trường | Cho biết |
|---|---|
| **docker image inspect .Config.ExposedPorts** | Cổng image khai báo bằng EXPOSE hoặc metadata tương ứng |
| **docker container inspect .NetworkSettings.Ports** | Cấu hình ánh xạ cổng của container |
| **docker port CONTAINER** | Cổng host đang được publish cho container |

Không nên dùng kết quả inspect image để kết luận host port nào đang mở. Muốn biết ánh xạ thực tế, hãy kiểm tra container đã được tạo.

## 10. Kiểm tra ứng dụng có thực sự lắng nghe cổng

Sau khi xác nhận port mapping, cần kiểm tra tiến trình bên trong container. Một số image tối giản không có sẵn công cụ như **ss** hoặc **netstat**. Có thể dùng công cụ đã có trong image, hoặc chạy một container chẩn đoán trong cùng network namespace khi cần.

Ví dụ kiểm tra log và trạng thái:

~~~bash
docker ps --filter name=web-demo
docker logs --tail 100 web-demo
docker inspect --format '{{.State.Status}}' web-demo
~~~

Nếu image có lệnh ss:

~~~bash
docker exec web-demo ss -lntup
~~~

Kiểm tra từ host:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

Nếu kết nối thất bại, kiểm tra theo thứ tự:

1. Container có đang running không?
2. Tiến trình chính có khởi động thành công không?
3. Ứng dụng có bind đúng container port không?
4. Ứng dụng bind vào địa chỉ nào: loopback hay interface mạng?
5. Container có được publish đúng host port và giao thức không?
6. Host port có bị tiến trình khác chiếm không?
7. Firewall trên host, router hoặc cloud có cho phép lưu lượng không?
8. Client có truy cập đúng địa chỉ host và port không?

Lệnh curl từ host chỉ kiểm tra đường truy cập đó. Nếu client ở máy khác không kết nối được, tiếp tục kiểm tra routing, firewall, security group và bind address của host.

## 11. Ảnh hưởng của network mode

Ý nghĩa của publish port còn phụ thuộc network mode mà container sử dụng:

| Network mode | Cách hoạt động | Vai trò của EXPOSE và publish |
|---|---|---|
| **bridge** | Container có network namespace riêng và kết nối vào bridge | Dùng -p/-P để publish cổng từ host; EXPOSE vẫn chỉ là metadata |
| **host** | Container chia sẻ network namespace của host trên nền tảng hỗ trợ | Không cần ánh xạ cổng qua -p; tiến trình bind trực tiếp cổng host |
| **none** | Container có network namespace riêng nhưng không được nối mạng ngoài | EXPOSE không tạo kết nối; -p không tạo đường mạng hữu ích nếu không có cấu hình bổ sung |
| **overlay** | Kết nối container qua mạng phủ nhiều host | Khả năng truy cập phụ thuộc overlay, routing và cấu hình publish/service của nền tảng |

Ví dụ bridge network:

~~~bash
docker run -d --name bridge-web \
  --network bridge \
  -p 8080:80 \
  nginx:alpine
~~~

Ví dụ host network trên Linux:

~~~bash
docker run -d --name host-web \
  --network host \
  nginx:alpine
~~~

Với host network, container dùng network stack của host. Ứng dụng bind port 80 thì chiếm port 80 của host trực tiếp; tùy chọn publish port không có tác dụng theo cách của bridge mode và có thể bị bỏ qua hoặc cảnh báo tùy phiên bản engine. Hai tiến trình không thể cùng bind một địa chỉ và cổng nếu không có cơ chế socket phù hợp.

## 12. EXPOSE trong Compose và nền tảng điều phối

Trong Docker Compose, phần **expose** và **ports** có vai trò khác nhau:

- **expose** khai báo cổng nội bộ mà dịch vụ cung cấp cho các container trong mạng Compose. Nó không publish cổng lên host.
- **ports** tạo ánh xạ từ host port sang container port, tương tự tùy chọn -p.

Ví dụ:

~~~yaml
services:
  api:
    image: my-api:1.0
    expose:
      - "8080"
  web:
    image: nginx:alpine
    ports:
      - "8081:80"
~~~

Trong ví dụ, dịch vụ api khai báo cổng 8080 cho giao tiếp nội bộ trong mạng Compose. Dịch vụ web publish host port 8081 đến container port 80. Nếu muốn client trên host truy cập api, cần cấu hình ports cho api.

Các nền tảng điều phối khác có khái niệm khai báo container port, service port, targetPort, node port hoặc ingress. Những trường này có ý nghĩa theo API của nền tảng và không nên đồng nhất với chỉ thị EXPOSE trong Dockerfile. EXPOSE vẫn là metadata trong image; tài nguyên service/ingress hoặc cấu hình publish mới quyết định cách lưu lượng đi từ bên ngoài đến workload.

## 13. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| EXPOSE đã có nhưng host không truy cập được | Chưa publish bằng -p/-P | Kiểm tra docker port và NetworkSettings.Ports |
| Có port mapping nhưng connection refused | Ứng dụng chưa listen hoặc bind sai địa chỉ | Đọc log, kiểm tra socket và bind address trong container |
| Host truy cập được nhưng máy khác không truy cập được | Publish chỉ trên loopback hoặc firewall/routing chặn | Kiểm tra host binding, firewall và security group |
| docker run báo port is already allocated | Host port đang được sử dụng | Chọn host port khác hoặc xác định tiến trình đang chiếm cổng |
| Dùng -P nhưng không có cổng được publish | Image không có exposed port phù hợp | Kiểm tra Config.ExposedPorts và dùng -p tường minh |
| Publish TCP nhưng ứng dụng dùng UDP | Sai protocol | Khai báo /udp trong EXPOSE và -p |
| Container chạy nhưng dịch vụ không phản hồi | Tiến trình lỗi, sai container port hoặc cấu hình ứng dụng | Kiểm tra trạng thái, logs, listener và port mapping |
| Dịch vụ hoạt động trong bridge nhưng xung đột ở host mode | Các tiến trình dùng chung network namespace và cổng host | Chọn cổng khác hoặc dùng network mode phù hợp |

## 14. Quy trình thực hành phân biệt EXPOSE và publish

### Bước 1: Tạo Dockerfile

~~~dockerfile
FROM nginx:alpine
EXPOSE 80/tcp
~~~

Build image:

~~~bash
docker build -t expose-demo:1.0 .
~~~

### Bước 2: Xem metadata của image

~~~bash
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  expose-demo:1.0
~~~

Kết quả cho biết image khai báo 80/tcp.

### Bước 3: Chạy không publish

~~~bash
docker run -d --name expose-only expose-demo:1.0
docker port expose-only
~~~

Container chạy Nginx, nhưng không có host port mapping được tạo chỉ nhờ EXPOSE. Các container cùng mạng vẫn có thể giao tiếp với container theo địa chỉ và cổng nội bộ phù hợp.

### Bước 4: Tạo container khác có publish

~~~bash
docker run -d --name expose-published \
  -p 8080:80 \
  expose-demo:1.0

docker port expose-published
curl http://127.0.0.1:8080/
~~~

Lần này Docker tạo ánh xạ host 8080 đến container 80. Request từ host có thể tới Nginx qua cổng đã publish.

### Bước 5: Dọn dẹp

~~~bash
docker rm -f expose-only expose-published
~~~

## 15. Checklist trước khi công bố dịch vụ

Trước khi cho client truy cập ứng dụng container, hãy xác nhận:

- EXPOSE mô tả đúng container port và protocol mà ứng dụng dự kiến dùng.
- Ứng dụng thực sự bind và listen trên đúng cổng bên trong container.
- Bind address phù hợp với network mode và đường truy cập dự kiến.
- Đã cấu hình -p hoặc -P nếu cần publish từ host trong bridge mode.
- Host port chưa bị chiếm và ánh xạ đúng container port/protocol.
- Đã chọn bind address của host phù hợp, đặc biệt nếu chỉ cho phép truy cập cục bộ.
- Firewall, routing và cloud security group cho phép đúng nguồn lưu lượng.
- Đã kiểm tra port mapping bằng docker port hoặc container inspect.
- Đã kiểm tra ứng dụng bằng công cụ phù hợp như curl hoặc client thực tế.
- Không công bố cổng quản trị hoặc dịch vụ nhạy cảm ra mạng rộng hơn yêu cầu.

## Kết luận

**EXPOSE** trong Dockerfile là metadata mô tả cổng và giao thức mà image dự kiến sử dụng. Nó không làm ứng dụng lắng nghe, không mở cổng host và không tạo port mapping. Với bridge network, dùng **-p** để chỉ định host port và container port, hoặc **-P** để publish các cổng được khai báo với host port tự động. Để dịch vụ thực sự truy cập được, ứng dụng phải listen trên địa chỉ và cổng phù hợp, container phải có ánh xạ mạng đúng, còn firewall và routing phải cho phép lưu lượng. Phân biệt các lớp này giúp cấu hình Dockerfile rõ ràng và chẩn đoán chính xác lỗi kết nối.
