# Thiết lập chuỗi proxy tin cậy và kiểm tra giả mạo X-Forwarded-For

## 1. Mục tiêu của bài thực hành

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Khi Nginx đứng sau một hoặc nhiều reverse proxy, địa chỉ peer mà Nginx nhìn thấy thường là địa chỉ của proxy gần nhất, không phải địa chỉ client ban đầu.

Header X-Forwarded-For (XFF) được dùng phổ biến để chuyển danh sách địa chỉ IP qua các proxy HTTP. Tuy nhiên, client có thể tự gửi header này. Nếu hệ thống tin mọi giá trị XFF mà không xác định proxy nào được phép tạo hoặc bổ sung header, client có thể giả mạo địa chỉ IP để vượt allowlist, làm sai log, né rate limit hoặc gây nhầm lẫn khi điều tra sự cố.

Bài thực hành dựng một chuỗi ba tầng:

- **Edge proxy:** nhận kết nối từ client, loại bỏ XFF do client gửi và tạo XFF mới từ địa chỉ peer thực tế.
- **Proxy nội bộ:** nhận request từ edge và nối thêm địa chỉ proxy mà nó trực tiếp nhận kết nối.
- **Origin Nginx:** chỉ tin cậy các proxy đã xác định, phân tích chuỗi XFF và chọn địa chỉ client không thuộc danh sách proxy tin cậy.

Bạn sẽ gửi XFF giả mạo qua edge, truy cập trực tiếp origin trong môi trường lab, thử cấu hình sai và quan sát sự khác nhau giữa địa chỉ client hiệu lực với địa chỉ peer ban đầu.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Giải thích XFF được nối thêm như thế nào qua nhiều proxy.
2. Phân biệt địa chỉ TCP peer với địa chỉ client được khôi phục từ header.
3. Cấu hình set_real_ip_from, real_ip_header và real_ip_recursive.
4. Chọn đúng địa chỉ proxy cần tin cậy trong một chuỗi nhiều hop.
5. Giải thích vì sao edge proxy đầu tiên phải ghi đè XFF do client gửi.
6. Kiểm tra hành vi khi client gửi một hoặc nhiều địa chỉ giả mạo.
7. Chứng minh origin không tin XFF từ kết nối trực tiếp không đáng tin cậy.
8. Nhận biết sai lệch khi real_ip_recursive bị tắt.
9. Ghi log cả địa chỉ client hiệu lực và địa chỉ peer ban đầu.
10. Thiết kế firewall/network policy để client không thể bỏ qua proxy tin cậy.

## 2. XFF là gì và vì sao có thể bị giả mạo?

X-Forwarded-For là HTTP request header thường chứa danh sách địa chỉ IP, phân tách bằng dấu phẩy. Mỗi proxy có thể thêm địa chỉ peer mà nó nhận kết nối vào cuối danh sách.

Ví dụ một request đi qua hai proxy:

~~~text
Client 198.51.100.40
    |
    v
Edge proxy 10.10.0.10
    |
    v
Internal proxy 10.20.0.20
    |
    v
Origin Nginx 10.30.0.30
~~~

Nếu edge ghi đè XFF bằng địa chỉ client và proxy nội bộ nối thêm địa chỉ peer của nó, origin nhận:

~~~text
X-Forwarded-For: 198.51.100.40, 10.10.0.10
~~~

Kết nối TCP trực tiếp tới origin đến từ internal proxy 10.20.0.20. Như vậy:

- TCP peer mà origin nhìn thấy là 10.20.0.20.
- Địa chỉ cuối trong XFF là 10.10.0.10, proxy edge.
- Địa chỉ client ban đầu là 198.51.100.40.

Nếu client tự gửi:

~~~http
X-Forwarded-For: 203.0.113.99
~~~

và edge giữ nguyên header đó, proxy nội bộ có thể nối thêm địa chỉ peer nhưng giá trị giả mạo vẫn còn ở đầu danh sách. Origin cấu hình tin cậy chuỗi proxy có thể chọn nhầm địa chỉ do client kiểm soát.

**Nguyên tắc:** chỉ đọc XFF khi kết nối TCP hiện tại đến từ proxy tin cậy; proxy ở ranh giới Internet phải chuẩn hóa header bằng địa chỉ peer mà nó thực sự quan sát được.

XFF không phải bằng chứng xác thực danh tính. Đây là metadata do các proxy truyền qua HTTP và chỉ có ý nghĩa khi trust boundary được thiết kế đúng.

## 3. Hiểu thứ tự địa chỉ trong chuỗi proxy

Trong lab này, topology và IP được cố định như sau:

~~~text
Front network: 172.30.0.0/24

Client         172.30.0.100
Edge proxy     172.30.0.2
Internal proxy 172.30.0.3

Back network: 172.30.1.0/24

Client         172.30.1.100  (chỉ để thử truy cập thẳng origin)
Internal proxy 172.30.1.12
Origin Nginx   172.30.1.13
~~~

Đường đi hợp lệ:

1. Client 172.30.0.100 kết nối edge 172.30.0.2.
2. Edge ghi đè XFF thành 172.30.0.100.
3. Internal proxy 172.30.0.3 nhận kết nối từ edge 172.30.0.2.
4. Internal proxy nối thêm peer 172.30.0.2 vào cuối XFF.
5. Origin nhận kết nối TCP từ internal proxy 172.30.1.12.

Origin nhận header:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
~~~

Địa chỉ 172.30.0.2 là edge proxy tin cậy. Địa chỉ 172.30.0.100 là client, không phải proxy.

### 3.1. real_ip_recursive hoạt động thế nào?

Nginx Real IP module cung cấp ba directive quan trọng:

- set_real_ip_from: xác định địa chỉ hoặc CIDR của proxy được phép cung cấp địa chỉ thay thế.
- real_ip_header: chọn header chứa địa chỉ client, trong lab là X-Forwarded-For.
- real_ip_recursive: điều khiển cách chọn địa chỉ khi header có nhiều địa chỉ và kết nối đến từ proxy tin cậy.

Khi real_ip_recursive off (mặc định), Nginx dùng địa chỉ cuối cùng trong header XFF. Trong chuỗi lab, kết quả sẽ là địa chỉ edge proxy 172.30.0.2.

Khi real_ip_recursive on, Nginx đi từ phải sang trái, bỏ qua các địa chỉ thuộc danh sách proxy tin cậy và chọn địa chỉ không tin cậy cuối cùng. Với XFF gồm 172.30.0.100, 172.30.0.2, Nginx bỏ qua edge 172.30.0.2 và chọn client 172.30.0.100.

Real IP module chỉ thay địa chỉ khi địa chỉ peer của kết nối hiện tại thuộc phạm vi set_real_ip_from. Nếu client kết nối trực tiếp tới origin từ một địa chỉ không tin cậy, header XFF do client gửi sẽ không được dùng để thay thế remote address.

### 3.2. Hai biến cần phân biệt

| Biến Nginx | Ý nghĩa sau khi Real IP module xử lý |
| --- | --- |
| $remote_addr | Địa chỉ client hiệu lực sau khi Nginx khôi phục từ header tin cậy. |
| $realip_remote_addr | Địa chỉ peer ban đầu của kết nối trước khi địa chỉ được thay thế. |
| $http_x_forwarded_for | Giá trị XFF nhận được trong HTTP request; dùng để quan sát chuỗi header. |
| $remote_port | Port của client hiệu lực sau khi xử lý Real IP, nếu module có thay thế port. |
| $realip_remote_port | Port peer ban đầu trước khi thay thế, nếu có. |

Trong lab, origin sẽ trả các giá trị này trong response header và ghi chúng vào access log để bạn quan sát.

## 4. Chuẩn bị Docker Compose lab

Lab dùng bốn container:

- client: công cụ curl để gửi request và XFF thử nghiệm.
- edge: proxy ở ranh giới client, chịu trách nhiệm ghi đè XFF.
- proxy_b: proxy nội bộ, nối thêm địa chỉ peer của edge.
- origin: Nginx bật Real IP module và ghi log địa chỉ hiệu lực.

Client được gắn vào cả hai network để có thể thử truy cập origin trực tiếp. Đây là chủ ý của bài thực hành; trong production, client không được nằm trên network backend của origin.

### 4.1. Cấu trúc thư mục

Tạo thư mục lab riêng, không đặt file cấu hình này vào thư mục cấu hình production:

~~~text
xff-lab/
├── compose.yaml
├── edge/
│   └── nginx.conf
├── proxy-b/
│   └── nginx.conf
└── origin/
    └── nginx.conf
~~~

### 4.2. Kiểm tra dải mạng trước khi chạy

Ví dụ sử dụng:

- Front: 172.30.0.0/24
- Back: 172.30.1.0/24

Hãy xác nhận hai dải này không trùng với LAN, VPN, Docker network hoặc route hiện có trên máy. Nếu bị trùng, đổi subnet và cập nhật nhất quán tất cả IP trong Compose, set_real_ip_from và expected output.

### 4.3. File compose.yaml

~~~yaml
services:
  client:
    image: curlimages/curl:8.12.1
    entrypoint: ["/bin/sh", "-c"]
    command: ["sleep infinity"]
    networks:
      front:
        ipv4_address: 172.30.0.100
      back:
        ipv4_address: 172.30.1.100

  edge:
    image: nginx:stable-alpine
    ports:
      - "8080:8080"
    volumes:
      - ./edge/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - proxy_b
    networks:
      front:
        ipv4_address: 172.30.0.2

  proxy_b:
    image: nginx:stable-alpine
    volumes:
      - ./proxy-b/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - origin
    networks:
      front:
        ipv4_address: 172.30.0.3
      back:
        ipv4_address: 172.30.1.12

  origin:
    image: nginx:stable-alpine
    volumes:
      - ./origin/nginx.conf:/etc/nginx/nginx.conf:ro
    networks:
      back:
        ipv4_address: 172.30.1.13

networks:
  front:
    ipam:
      config:
        - subnet: 172.30.0.0/24
  back:
    ipam:
      config:
        - subnet: 172.30.1.0/24
~~~

Chỉ edge publish port 8080 ra host. Proxy nội bộ và origin không publish port. Client có hai network attachment chỉ để thực hiện phép thử bypass trong lab.

Image tag trong ví dụ nhằm giúp lab dễ chạy. Khi dùng trong CI hoặc môi trường cần tái lập, hãy pin version cụ thể hoặc image digest.

## 5. Cấu hình edge proxy: ghi đè XFF do client gửi

Tạo file edge/nginx.conf:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream internal_proxy {
        server proxy_b:8080;
    }

    server {
        listen 8080;
        server_name _;

        location / {
            proxy_pass http://internal_proxy;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Directive quan trọng:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

Edge không nối thêm giá trị do client cung cấp. Nó thay toàn bộ XFF đầu vào bằng địa chỉ peer thực tế mà edge nhận được.

Trong lab, client có địa chỉ 172.30.0.100 nên edge tạo:

~~~text
X-Forwarded-For: 172.30.0.100
~~~

Nếu client gửi một hay nhiều địa chỉ XFF giả mạo, chúng bị ghi đè tại ranh giới tin cậy đầu tiên.

### 5.1. Nếu edge đứng sau một load balancer khác

Nếu edge không nhận kết nối trực tiếp từ client mà nhận từ một load balancer đã được xác thực là proxy tin cậy, edge cần:

1. Xác định chính xác IP/CIDR của load balancer.
2. Cấu hình Real IP module tại edge với set_real_ip_from.
3. Chọn đúng header mà load balancer chuẩn hóa.
4. Chỉ sau khi khôi phục được client address đáng tin cậy mới ghi đè XFF gửi vào chuỗi proxy tiếp theo.

Không lấy XFF từ mọi peer. Nếu không có trust boundary rõ ràng, hãy dùng địa chỉ peer trực tiếp mà edge quan sát được.

## 6. Cấu hình proxy nội bộ: nối thêm peer của hop trước

Tạo file proxy-b/nginx.conf:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream origin_backend {
        server origin:8080;
    }

    server {
        listen 8080;
        server_name _;

        location / {
            proxy_pass http://origin_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        }
    }
}
~~~

Ở proxy nội bộ:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

Biến $proxy_add_x_forwarded_for lấy XFF hiện tại và nối thêm $remote_addr của kết nối đang nhận. Trong topology lab, proxy nội bộ nhận kết nối từ edge 172.30.0.2, vì vậy header chuyển tới origin là:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
~~~

Không nhầm $remote_addr của proxy nội bộ với địa chỉ client cuối cùng. Ở proxy này, $remote_addr là edge 172.30.0.2 vì proxy chưa cấu hình Real IP module.

### 6.1. Vì sao proxy nội bộ không tự ghi đè XFF?

Proxy nội bộ nằm trong chuỗi đã được edge chuẩn hóa. Nó có trách nhiệm nối thêm peer mà nó trực tiếp quan sát được để origin có thể nhận diện từng hop.

Nếu proxy nội bộ ghi đè XFF bằng $remote_addr, origin chỉ nhìn thấy edge và mất địa chỉ client đã được edge xác nhận. Nếu proxy nội bộ giữ nguyên header mà không thêm peer, origin vẫn có thể tìm thấy client nhưng mất một phần thông tin chuỗi proxy.

Chỉ thực hiện cách nối thêm này khi upstream trước đó thuộc trust chain và đã chuẩn hóa header.

## 7. Cấu hình origin: chỉ tin cậy đúng các proxy

Tạo file origin/nginx.conf:

~~~nginx
events {
    worker_connections 1024;
}

http {
    set_real_ip_from 172.30.0.2;
    set_real_ip_from 172.30.1.12;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format trust_chain
        '$time_iso8601 '
        'client=$remote_addr '
        'peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        'status=$status';

    access_log /dev/stdout trust_chain;
    error_log /dev/stderr warn;

    server {
        listen 8080;
        server_name _;

        location / {
            default_type text/plain;

            add_header X-Effective-Client $remote_addr always;
            add_header X-Original-Peer $realip_remote_addr always;
            add_header X-Received-XFF $http_x_forwarded_for always;

            return 200 "origin reached";
        }
    }
}
~~~

Hai địa chỉ được tin cậy:

- 172.30.1.12: peer TCP trực tiếp của origin, tức proxy nội bộ.
- 172.30.0.2: edge proxy xuất hiện trong chuỗi XFF và cần được bỏ qua khi tìm client cuối.

Không thêm địa chỉ client 172.30.0.100 vào set_real_ip_from. Client không phải proxy và không được phép tự xác định danh tính IP qua header.

### 7.1. Vai trò của real_ip_recursive on

Origin nhận:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
TCP peer: 172.30.1.12
~~~

Nginx xử lý:

1. TCP peer 172.30.1.12 thuộc set_real_ip_from nên được phép dùng header XFF.
2. real_ip_recursive on duyệt chuỗi từ phải sang trái.
3. 172.30.0.2 là edge proxy tin cậy nên bị bỏ qua.
4. 172.30.0.100 không nằm trong danh sách proxy tin cậy, nên được chọn làm địa chỉ client hiệu lực.
5. $realip_remote_addr vẫn giữ địa chỉ peer ban đầu là 172.30.1.12.

Kết quả mong đợi:

~~~text
$remote_addr = 172.30.0.100
$realip_remote_addr = 172.30.1.12
$http_x_forwarded_for = 172.30.0.100, 172.30.0.2
~~~

## 8. Khởi chạy và kiểm tra cấu hình

Từ thư mục xff-lab:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

Kiểm tra cấu hình Nginx bên trong từng container:

~~~bash
docker compose exec edge nginx -t
docker compose exec proxy_b nginx -t
docker compose exec origin nginx -t
~~~

Xác minh Real IP module có mặt trong origin:

~~~bash
docker compose exec origin nginx -V
~~~

Tìm build option --with-http_realip_module. Nếu module không có, Nginx có thể báo unknown directive cho set_real_ip_from, real_ip_header hoặc real_ip_recursive. Dùng image/package có module phù hợp rồi chạy lại lab.

Xem log:

~~~bash
docker compose logs --tail=50 edge proxy_b origin
~~~

Nếu Nginx báo không phân giải được hostname upstream khi khởi động, kiểm tra service DNS và trạng thái container; sau khi các service đã sẵn sàng, restart proxy liên quan rồi chạy nginx -t lại.

## 9. Test 1: request bình thường qua toàn bộ proxy chain

Gửi request từ client qua edge:

~~~bash
docker compose exec client curl -i http://edge:8080/
~~~

Kết quả dự kiến trong response:

~~~text
HTTP/1.1 200 OK
X-Effective-Client: 172.30.0.100
X-Original-Peer: 172.30.1.12
X-Received-XFF: 172.30.0.100, 172.30.0.2
~~~

Các header có thể có thứ tự khác nhau; hãy kiểm tra giá trị.

Diễn giải:

- X-Effective-Client là địa chỉ client origin đã khôi phục.
- X-Original-Peer là proxy nội bộ kết nối trực tiếp tới origin.
- X-Received-XFF là chuỗi header origin nhận được sau khi các proxy xử lý.

Đọc access log origin:

~~~bash
docker compose logs --tail=20 origin
~~~

Dòng log cần thể hiện client là 172.30.0.100 và peer là 172.30.1.12.

## 10. Test 2: client gửi XFF giả mạo qua edge

Client thử tự khai báo một địa chỉ khác:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  http://edge:8080/
~~~

Kết quả mong đợi:

~~~text
X-Effective-Client: 172.30.0.100
X-Original-Peer: 172.30.1.12
X-Received-XFF: 172.30.0.100, 172.30.0.2
~~~

Giá trị 203.0.113.99 không xuất hiện trong XFF tại origin. Edge đã ghi đè header giả mạo bằng địa chỉ peer thực tế của client.

Thử gửi nhiều địa chỉ:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99, 198.51.100.77' \
  http://edge:8080/
~~~

Kết quả vẫn phải là 172.30.0.100. Điều này chứng minh edge không giữ lại danh sách do client tự khai báo.

## 11. Test 3: truy cập thẳng origin từ client không tin cậy

Trong lab, client được gắn vào back network để thử bypass edge và proxy nội bộ. Gửi trực tiếp tới origin:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  http://origin:8080/
~~~

Kết quả dự kiến:

~~~text
X-Effective-Client: 172.30.1.100
X-Original-Peer: 172.30.1.100
X-Received-XFF: 203.0.113.99
~~~

Origin nhìn thấy TCP peer 172.30.1.100. Địa chỉ này không thuộc set_real_ip_from nên Nginx không sử dụng XFF để thay thế remote address. Giá trị giả mạo vẫn có thể nhìn thấy trong biến header thô, nhưng không trở thành địa chỉ client hiệu lực.

Đây là kiểm thử quan trọng: một client có thể gửi XFF tùy ý, nhưng nếu nó không kết nối từ proxy được tin cậy thì header không được dùng để thay đổi $remote_addr.

Trong production, cần chặn đường truy cập trực tiếp này bằng firewall, security group, Kubernetes NetworkPolicy hoặc mạng riêng. Origin chỉ nên nhận kết nối từ các proxy đã được chỉ định.

## 12. Test 4: mô phỏng edge proxy cấu hình sai

Bây giờ tạo lỗi có chủ đích tại edge. Trong edge/nginx.conf, thay:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

bằng:

~~~nginx
proxy_set_header X-Forwarded-For $http_x_forwarded_for;
~~~

Cấu hình sai này giữ nguyên XFF do client gửi. Proxy nội bộ vẫn nối thêm địa chỉ peer của edge.

Nạp lại edge:

~~~bash
docker compose exec edge nginx -t
docker compose exec edge nginx -s reload
~~~

Gửi request giả mạo:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  http://edge:8080/
~~~

Kết quả nguy hiểm có thể quan sát tại origin:

~~~text
X-Effective-Client: 203.0.113.99
X-Original-Peer: 172.30.1.12
X-Received-XFF: 203.0.113.99, 172.30.0.2
~~~

Origin tin proxy nội bộ và edge theo cấu hình. Khi duyệt từ phải sang trái, nó bỏ qua edge 172.30.0.2 rồi chọn 203.0.113.99 là địa chỉ không thuộc danh sách proxy tin cậy. Nhưng giá trị này do client cung cấp và edge đã không chuẩn hóa.

Kết luận: cấu hình set_real_ip_from chính xác ở origin vẫn không đủ nếu proxy ở ranh giới client giữ lại header giả mạo.

Khôi phục edge/nginx.conf:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

Sau đó kiểm tra và reload:

~~~bash
docker compose exec edge nginx -t
docker compose exec edge nginx -s reload
~~~

Chạy lại test 2 để xác nhận client spoof không còn ảnh hưởng.

## 13. Test 5: tắt real_ip_recursive trong chuỗi nhiều proxy

Trong origin/nginx.conf, đổi:

~~~nginx
real_ip_recursive on;
~~~

thành:

~~~nginx
real_ip_recursive off;
~~~

Kiểm tra và reload origin:

~~~bash
docker compose exec origin nginx -t
docker compose exec origin nginx -s reload
~~~

Gửi request bình thường qua edge. Origin nhận:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
~~~

Khi real_ip_recursive off, Nginx dùng địa chỉ cuối cùng trong XFF là 172.30.0.2. Đây là edge proxy, không phải client.

Kết quả dự kiến:

~~~text
X-Effective-Client: 172.30.0.2
X-Original-Peer: 172.30.1.12
~~~

Khôi phục:

~~~nginx
real_ip_recursive on;
~~~

Reload và xác nhận X-Effective-Client trở lại 172.30.0.100.

Bài học: với một proxy tin cậy duy nhất ghi đè XFF thành client address, recursive off có thể đủ. Với chuỗi nhiều proxy nối thêm địa chỉ, cần hiểu thứ tự và bật recursive phù hợp.

## 14. Test 6: vì sao không được tin cậy toàn bộ mạng

Một cấu hình nguy hiểm là:

~~~nginx
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
~~~

Cấu hình này tuyên bố mọi IPv4 peer đều được phép cung cấp địa chỉ thay thế. Một client kết nối trực tiếp có thể gửi XFF giả và được Nginx tin.

Không dùng cấu hình này trong production. Tương tự, tránh đặt cả subnet dùng chung với client, workload không tin cậy hoặc Internet vào set_real_ip_from chỉ để cấu hình “dễ chạy”.

Chỉ khai báo:

- IP hoặc CIDR của proxy có quyền ghi/chuẩn hóa XFF.
- Địa chỉ peer proxy thực sự kết nối tới Nginx.
- Địa chỉ proxy trước đó xuất hiện trong XFF và cần được bỏ qua khi real_ip_recursive bật.

Không thêm IP client cuối cùng vào danh sách proxy tin cậy.

## 15. Test 7: gửi địa chỉ client đã xác thực tới backend

Nếu origin tiếp tục proxy tới ứng dụng, hãy gửi địa chỉ client đã được Real IP module khôi phục. Không mặc định chuyển nguyên XFF thô do client gửi.

Ví dụ:

~~~nginx
location /app/ {
    proxy_pass http://application;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Ở origin sau khi Real IP module xử lý:

- $remote_addr là địa chỉ client hiệu lực.
- $realip_remote_addr là peer proxy kết nối tới origin.
- X-Forwarded-For được gửi tới backend là địa chỉ đã được xác thực theo trust chain.

Không dùng $proxy_add_x_forwarded_for một cách máy móc ở origin sau khi $remote_addr đã bị thay thế. Biến này nối thêm $remote_addr vào XFF hiện tại; có thể tạo bản ghi trùng hoặc giữ lại các giá trị cũ. Nếu backend chỉ cần địa chỉ client đã xác thực, ghi đè bằng $remote_addr như ví dụ.

Nếu backend cần toàn bộ proxy chain để audit, hãy tạo một trường audit riêng từ các proxy đã chuẩn hóa và xác định rõ nguồn tin cậy. Không dùng chuỗi header thô do client kiểm soát làm cơ sở authorization.

## 16. Xử lý khi có load balancer đứng trước edge

Một triển khai thực tế có thể có thêm load balancer:

~~~text
Client
  |
  v
Cloud Load Balancer
  |
  v
Edge Nginx
  |
  v
Internal proxy
  |
  v
Origin Nginx
~~~

Nếu edge nhận TCP connection từ cloud load balancer, $remote_addr tại edge mặc định là IP của load balancer. Để khôi phục client IP, cần biết chính xác load balancer gửi header nào và có chuẩn hóa header hay không.

Ví dụ minh họa khi load balancer đã được cấu hình ghi header XFF đáng tin:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    set_real_ip_from 198.51.100.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;

        location / {
            proxy_pass http://internal_proxy;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
~~~

Các địa chỉ 198.51.100.10 và 198.51.100.11 chỉ là ví dụ cho hai load balancer. Thay bằng địa chỉ/CIDR chính thức của provider hoặc dải mạng được quản trị.

Nếu provider dùng header khác, chẳng hạn một header client IP chuyên dụng, phải kiểm tra tài liệu và bảo đảm chỉ load balancer được phép gửi header đó. Không cấu hình tin cậy XFF từ tất cả peer.

Nếu load balancer không bảo đảm chuẩn hóa header đầu vào, cần cấu hình nó loại bỏ header do client gửi và tạo lại từ source address thực. Edge không thể suy ra client IP an toàn từ một chuỗi do peer không đáng tin cung cấp.

## 17. Kiểm tra log và đối chiếu từng hop

### 17.1. Log tại origin

Lab đã cấu hình:

~~~nginx
log_format trust_chain
    '$time_iso8601 '
    'client=$remote_addr '
    'peer=$realip_remote_addr '
    'xff="$http_x_forwarded_for" '
    'status=$status';
~~~

Các trường có ý nghĩa:

| Trường | Mục đích |
| --- | --- |
| client | Địa chỉ client hiệu lực sau Real IP module. |
| peer | Địa chỉ kết nối TCP trực tiếp trước khi thay thế. |
| xff | Header XFF mà origin thực sự nhận. |
| status | Kết quả HTTP cuối cùng. |
| time | Thời điểm dùng để đối chiếu log giữa các hop. |

### 17.2. Đối chiếu log

~~~bash
docker compose logs --tail=100 edge
docker compose logs --tail=100 proxy_b
docker compose logs --tail=100 origin
~~~

Tìm cùng request theo thời gian và URI. Trong production nên thêm request ID được tạo tại edge hoặc gateway tin cậy, sau đó truyền qua các hop. Không nhận request ID làm danh tính bảo mật nếu client có thể tự chọn hoặc giả mạo nó.

### 17.3. Không ghi header nhạy cảm một cách tùy tiện

XFF thường là metadata mạng nhưng có thể tiết lộ topology và địa chỉ nội bộ. Giới hạn quyền đọc log và retention. Không ghi toàn bộ request headers, Authorization, Cookie hoặc token chỉ để debug XFF.

## 18. Dùng địa chỉ đã khôi phục cho access control và rate limiting

Sau khi Real IP module được cấu hình đúng, Nginx có thể dùng $remote_addr hoặc $binary_remote_addr cho các cơ chế phụ thuộc client IP.

Ví dụ giới hạn request theo địa chỉ client:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;
            proxy_pass http://application;
        }
    }
}
~~~

Ví dụ allowlist:

~~~nginx
location /internal/ {
    allow 192.0.2.0/24;
    deny all;

    proxy_pass http://internal_application;
}
~~~

Các ví dụ này chỉ an toàn khi:

- Request đi qua proxy tin cậy.
- Real IP module chỉ tin cậy đúng proxy.
- Proxy ở edge chuẩn hóa XFF.
- Client không thể kết nối trực tiếp origin để bỏ qua edge.
- Các subnet allowlist là subnet thực sự được phép.

Nếu trust chain sai, rate limiting có thể bị né bằng cách thay XFF; allow/deny có thể cho phép nhầm client; log cũng có thể ghi sai nguồn.

## 19. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Không cấu hình set_real_ip_from | Nginx không tin peer cung cấp XFF | Khai báo chính xác IP/CIDR proxy. |
| Tin cậy 0.0.0.0/0 | Client bất kỳ có thể giả mạo IP qua header | Thu hẹp trust list tới proxy được quản trị. |
| Edge giữ nguyên XFF do client gửi | Giá trị giả mạo đi vào trust chain | Ghi đè XFF bằng $remote_addr tại ranh giới tin cậy. |
| Proxy nội bộ nối thêm từ peer không tin cậy | Chuỗi có thể chứa dữ liệu không được chuẩn hóa | Chỉ nối thêm sau một hop đã xác thực/chuẩn hóa. |
| real_ip_recursive off trong chuỗi nhiều proxy | Nginx có thể chọn IP proxy gần nhất thay vì client | Bật on khi cần bỏ qua nhiều proxy tin cậy. |
| Thiếu một proxy IP trong trust list | Nginx dừng tại proxy đó và coi nó là client | Bổ sung chính xác địa chỉ proxy xuất hiện trong XFF. |
| Tin subnet quá rộng | Workload không tin cậy trong subnet có thể giả mạo header | Dùng /32 hoặc CIDR nhỏ nhất phù hợp. |
| Origin public/reachable trực tiếp | Client bỏ qua edge và các policy ở phía trước | Firewall/NetworkPolicy chỉ cho phép proxy kết nối. |
| Dùng $proxy_add_x_forwarded_for sau khi Real IP đã đổi $remote_addr | Có thể nối thêm client đã khôi phục vào XFF cũ, tạo bản ghi trùng | Ghi đè XFF bằng $remote_addr nếu backend cần client canonical. |
| Dùng XFF thô cho authorization | Client có thể điều khiển giá trị được tin | Dùng $remote_addr sau trust chain hoặc identity từ auth service. |
| Không kiểm tra module | Nginx báo unknown directive | Kiểm tra nginx -V và package/module phù hợp. |
| Không log peer gốc | Khó xác định proxy trực tiếp và điều tra sai cấu hình | Ghi cả $remote_addr và $realip_remote_addr. |
| Trust edge IP nhưng không giới hạn kết nối tới origin | Một peer khác có thể thử truy cập trực tiếp; header vẫn phải bị từ chối nhưng bề mặt tấn công tăng | Kết hợp set_real_ip_from chặt và network ACL. |

## 20. Checklist triển khai production

### Trust boundary

- [ ] Xác định tất cả proxy thực sự nằm trên đường đi.
- [ ] Biết proxy nào ghi đè XFF và proxy nào nối thêm.
- [ ] Edge đầu tiên loại bỏ XFF không đáng tin do client gửi.
- [ ] Origin chỉ tin cậy IP/CIDR proxy đã xác định.
- [ ] Không trust toàn bộ Internet hoặc subnet có client không tin cậy.
- [ ] Origin không nhận kết nối trực tiếp từ client Internet.

### Nginx Real IP

- [ ] Xác nhận ngx_http_realip_module có trong build/package.
- [ ] Cấu hình set_real_ip_from chính xác.
- [ ] Chọn đúng real_ip_header.
- [ ] Bật/tắt real_ip_recursive theo số hop và thứ tự header.
- [ ] Kiểm tra $remote_addr và $realip_remote_addr.
- [ ] Test cả một proxy và nhiều proxy nếu kiến trúc có cả hai.

### Kiểm thử giả mạo

- [ ] Client gửi một XFF giả qua edge.
- [ ] Client gửi nhiều địa chỉ giả qua edge.
- [ ] Client truy cập trực tiếp origin trong lab với XFF giả.
- [ ] Thử edge giữ nguyên header để quan sát lỗi.
- [ ] Thử real_ip_recursive off để thấy sai lệch trong chuỗi nhiều hop.
- [ ] Khôi phục cấu hình an toàn và chạy lại test thành công.

### Logging và policy

- [ ] Log địa chỉ client hiệu lực và peer ban đầu.
- [ ] Có request ID để đối chiếu các hop.
- [ ] Rate limit và allow/deny dùng địa chỉ đã khôi phục.
- [ ] Backend nhận header canonical đã được proxy xác thực.
- [ ] Không dùng XFF thô làm bằng chứng authorization.
- [ ] Log được bảo vệ và không chứa token/credential.

## 21. Bài tập mở rộng

### Bài 1. Chuỗi bốn proxy

Mở rộng topology thành client → edge → WAF → internal proxy → origin. Ghi rõ XFF sau từng hop, địa chỉ peer tại origin và danh sách set_real_ip_from cần có.

### Bài 2. Thiếu một proxy trong trust list

Bỏ địa chỉ edge khỏi set_real_ip_from nhưng vẫn giữ proxy nội bộ. Dự đoán $remote_addr khi real_ip_recursive on và giải thích vì sao Nginx chọn địa chỉ đó.

### Bài 3. Recursive off

Giữ nguyên XFF gồm client và edge, đặt real_ip_recursive off. Gửi request và giải thích kết quả khác với recursive on.

### Bài 4. Edge không chuẩn hóa

Cho edge chuyển nguyên XFF client gửi, nhưng proxy nội bộ vẫn dùng $proxy_add_x_forwarded_for. Quan sát địa chỉ hiệu lực tại origin và giải thích cách client kiểm soát kết quả.

### Bài 5. Direct-origin access

Thử kết nối origin từ một client không thuộc trust list. Sau đó mô tả firewall rule cần thiết để chỉ proxy nội bộ được kết nối tới origin.

### Bài 6. Rate limit

Cấu hình limit_req theo $binary_remote_addr. Gửi nhiều request từ cùng client qua edge và kiểm tra các request bị giới hạn. Sau đó thử cấu hình sai trust chain và phân tích nguy cơ giả mạo.

### Bài 7. IPv6

Mở rộng lab để client dùng IPv6. Xác định cách khai báo trusted IPv6 address/CIDR và cách kiểm tra XFF có chứa IPv4-mapped IPv6 hay không.

### Bài 8. Nhiều client qua cùng NAT

Hai client đi ra cùng một NAT public IP. Giải thích vì sao origin chỉ thấy cùng một địa chỉ mạng và vì sao XFF không thể thay thế cơ chế xác thực user.

### Bài 9. Header Forwarded

So sánh X-Forwarded-For với header Forwarded chuẩn hóa theo RFC 7239. Nêu lý do phải kiểm tra cách provider tạo header và không giả định Nginx tự động xác thực mọi header forwarded.

Lưu ý khi thực hành: RFC 7239 Forwarded có cú pháp tham số như for=192.0.2.43;proto=https, không phải danh sách địa chỉ thuần giống XFF. Directive real_ip_header không tự biến cú pháp Forwarded thành XFF; nếu cần dùng thông tin từ header này, hãy chuẩn hóa tại proxy tin cậy hoặc xử lý bằng thành phần hiểu đúng cú pháp RFC 7239.

### Bài 10. Audit và truy vết

Thiết kế log có client canonical, original peer, request ID, hostname và upstream. Chỉ ra trường nào là dữ liệu bảo mật và trường nào chỉ phục vụ điều tra.

## 22. Câu hỏi tự kiểm tra

1. X-Forwarded-For dùng để truyền thông tin gì?
2. Vì sao client có thể tự gửi XFF giả mạo?
3. $remote_addr mặc định là địa chỉ nào?
4. set_real_ip_from xác định điều gì?
5. real_ip_header chọn header nào?
6. real_ip_recursive off chọn địa chỉ nào trong XFF?
7. real_ip_recursive on duyệt danh sách theo hướng nào?
8. Vì sao phải tin cậy cả proxy xuất hiện trong chuỗi XFF?
9. $realip_remote_addr khác $remote_addr thế nào?
10. Edge proxy nên ghi đè hay nối thêm XFF do client gửi?
11. Proxy nội bộ dùng $proxy_add_x_forwarded_for trong điều kiện nào?
12. Vì sao set_real_ip_from 0.0.0.0/0 nguy hiểm?
13. Tại sao origin cần chặn truy cập trực tiếp từ client?
14. Nếu thiếu edge trong trust list, Nginx có thể chọn địa chỉ nào?
15. Khi nào recursive off vẫn phù hợp?
16. Vì sao XFF không phải bằng chứng xác thực danh tính?
17. Sau Real IP module, rate limit theo $binary_remote_addr có ý nghĩa gì?
18. Vì sao backend nên nhận XFF canonical từ origin?
19. Khi nào $proxy_add_x_forwarded_for có thể tạo địa chỉ trùng sau khi Real IP thay $remote_addr?
20. Cần kiểm tra gì khi Nginx báo unknown directive set_real_ip_from?

## 23. Kết quả cần nộp sau lab

Ghi lại:

- Sơ đồ proxy chain và địa chỉ từng hop.
- File Compose và ba file cấu hình Nginx.
- Bảng XFF trước/sau mỗi proxy.
- Kết quả test request bình thường.
- Kết quả khi client gửi XFF giả một địa chỉ và nhiều địa chỉ.
- Kết quả khi client truy cập thẳng origin.
- Kết quả khi edge giữ nguyên XFF sai cách.
- Kết quả khi real_ip_recursive off.
- Log chứng minh $remote_addr và $realip_remote_addr.
- Danh sách biện pháp bảo vệ origin trong production.

Một bài lab đạt yêu cầu khi client không thể thay đổi địa chỉ client hiệu lực bằng XFF tự gửi qua edge; origin chỉ tin đúng proxy đã khai báo; log cho thấy cả client canonical và peer gốc; và đường truy cập trực tiếp origin được chặn ở network layer trong kiến trúc production.

## 24. Kiến thức cần ghi nhớ

- XFF là header metadata do proxy truyền; client có thể tự gửi hoặc sửa nó.
- Không dùng XFF làm địa chỉ client đáng tin nếu chưa xác định peer kết nối có phải proxy được tin cậy hay không.
- Edge đầu tiên phải chuẩn hóa XFF từ địa chỉ peer thực tế; không giữ nguyên danh sách do client gửi.
- Proxy nội bộ chỉ nối thêm peer của nó khi upstream trước đó thuộc trust chain.
- set_real_ip_from liệt kê proxy được phép cung cấp địa chỉ thay thế; dùng IP/CIDR nhỏ nhất phù hợp.
- real_ip_header chọn XFF; real_ip_recursive on bỏ qua các proxy tin cậy từ phải sang trái để tìm địa chỉ không tin cậy cuối cùng.
- real_ip_recursive off thường chọn địa chỉ cuối trong XFF; trong chuỗi nhiều proxy có thể chọn proxy thay vì client.
- $remote_addr là địa chỉ client hiệu lực sau Real IP; $realip_remote_addr giữ peer TCP ban đầu.
- Origin phải được bảo vệ để client không thể bỏ qua edge và các policy phía trước.
- Không trust 0.0.0.0/0 hoặc subnet chứa workload/client không tin cậy.
- Sau khi Real IP xử lý, dùng $remote_addr hoặc $binary_remote_addr cho access control/rate limit; backend nên nhận giá trị canonical.
- Không dùng XFF thô cho authorization hoặc làm bằng chứng danh tính; kết hợp authentication/authorization ở ứng dụng.
- Kiểm thử cả request bình thường, header giả mạo, direct-origin và cấu hình sai để chứng minh trust boundary.

### Tài liệu chính thức để đối chiếu

- Nginx — Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Nginx — Proxy module ($proxy_add_x_forwarded_for, proxy_set_header): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — Limit Req module: https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- MDN — X-Forwarded-For: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For
- RFC 7239 — Forwarded HTTP Extension: https://www.rfc-editor.org/rfc/rfc7239
- Docker Compose — Networking: https://docs.docker.com/compose/how-tos/networking/

Địa chỉ IP, subnet, image tag và hostname trong lab chỉ để minh họa. Trước production, xác minh dải IP proxy do nền tảng cung cấp, chuẩn hóa header tại ranh giới tin cậy đầu tiên, giới hạn network path tới origin và chạy lại các test giả mạo sau mỗi thay đổi load balancer hoặc ingress.
