# Container truy cập Internet qua proxy và cấu hình DNS phù hợp

Container cần truy cập Internet để tải package, gọi API bên ngoài, lấy image nền hoặc gửi dữ liệu đến dịch vụ khác. Trong mạng doanh nghiệp, lưu lượng outbound thường phải đi qua HTTP/HTTPS proxy; ở một số môi trường, DNS cũng phải sử dụng resolver nội bộ để phân giải tên miền riêng và tên miền Internet theo chính sách của tổ chức. Cấu hình đúng cần phân biệt proxy của Docker daemon, proxy dành cho lệnh build và proxy của tiến trình đang chạy trong container. DNS cũng có thể được cấu hình ở cấp daemon, từng container hoặc Docker Compose.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này trình bày đường đi của lưu lượng outbound, cách cấu hình proxy và DNS ở đúng lớp, cách giữ credential an toàn, cách kiểm tra resolver và xử lý các lỗi thường gặp khi container không truy cập được Internet.

## 1. Đường đi của một yêu cầu từ container ra Internet

Một ứng dụng trong container có thể truy cập Internet trực tiếp qua gateway/NAT của Docker hoặc gửi request đến proxy được cấu hình. DNS phân giải tên máy chủ cần truy cập; routing và firewall quyết định lưu lượng có thể đi ra ngoài hay không.

Luồng trực tiếp qua bridge network:

~~~text
Ứng dụng trong container
        |
        | DNS lookup
        v
Resolver của container
        |
        | IP đích
        v
Routing trong network namespace
        |
        v
Docker bridge -> host routing/NAT -> firewall
        |
        v
Internet
~~~

Luồng qua HTTP/HTTPS proxy:

~~~text
Ứng dụng trong container
        |
        | HTTP_PROXY / HTTPS_PROXY
        v
Proxy server
        |
        | proxy phân giải và kết nối tới đích
        v
Internet service
~~~

Trong luồng qua proxy, container vẫn phải phân giải được hostname của proxy và kết nối được tới địa chỉ/cổng proxy. Với HTTPS CONNECT, proxy thường thiết lập tunnel đến máy chủ đích; DNS của hostname đích có thể được thực hiện ở phía proxy. Hành vi cụ thể còn tùy giao thức proxy và client.

Proxy và DNS giải quyết hai vấn đề khác nhau:

- **Proxy** điều khiển nơi ứng dụng gửi request outbound, có thể thực hiện xác thực, lọc URL, ghi log và kiểm soát truy cập.
- **DNS** chuyển hostname thành địa chỉ IP và cung cấp khả năng phân giải tên nội bộ.

Chỉ cấu hình proxy không sửa được lỗi không phân giải hostname của chính proxy. Chỉ cấu hình DNS cũng không vượt qua được firewall hoặc chính sách bắt buộc dùng proxy.

## 2. Phân biệt proxy của Docker daemon, build và container runtime

Đây là điểm dễ gây nhầm lẫn nhất. Có ba ngữ cảnh proxy riêng:

| Ngữ cảnh | Dùng khi nào? | Cấu hình thường gặp |
|---|---|---|
| **Docker daemon** | Daemon pull/push image, truy cập registry hoặc tải tài nguyên phục vụ engine | Docker Desktop settings, daemon proxy config hoặc environment của dịch vụ dockerd |
| **Image build** | Lệnh RUN trong Dockerfile tải package hoặc gọi dịch vụ bên ngoài | BuildKit predefined proxy build args hoặc cấu hình proxy của Docker CLI |
| **Tiến trình trong container** | Ứng dụng đang chạy gọi API, tải dữ liệu hoặc kết nối dịch vụ qua proxy | HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY trong environment của container |

Đăng nhập registry và pull image diễn ra thông qua Docker daemon/registry client path. Biến HTTP_PROXY được đặt bên trong một container không tự cấu hình proxy cho daemon. Tương tự, cấu hình proxy của daemon không bảo đảm ứng dụng trong container nhận được biến môi trường proxy.

Hãy xác định thành phần nào đang phát sinh request trước khi chỉnh cấu hình. Ví dụ:

- **docker pull** thất bại khi lấy image: kiểm tra proxy của daemon và DNS của host/daemon.
- **docker build** thất bại ở RUN apt-get hoặc npm install: kiểm tra proxy build và DNS mà build step sử dụng.
- Container chạy rồi nhưng ứng dụng gọi API thất bại: kiểm tra environment proxy, DNS và network của container.

## 3. Cấu hình proxy cho Docker daemon

Docker daemon cần proxy khi chính daemon phải truy cập registry hoặc tài nguyên bên ngoài. Cách cấu hình phụ thuộc nền tảng:

- Docker Desktop: cấu hình proxy trong phần Settings/Resources/Proxies theo phiên bản Desktop đang dùng.
- Docker Engine chạy như dịch vụ Linux: cấu hình proxy cho daemon bằng cấu hình được phiên bản hỗ trợ hoặc environment của service manager.
- Môi trường cài đặt riêng: dùng cơ chế quản lý dịch vụ của hệ điều hành và xác nhận daemon thực sự nhận được biến cấu hình.

Trên Docker Engine hỗ trợ cấu hình proxy trong daemon.json, có thể khai báo:

~~~json
{
  "proxies": {
    "http-proxy": "http://proxy.example.internal:3128",
    "https-proxy": "http://proxy.example.internal:3128",
    "no-proxy": "localhost,127.0.0.1,.example.internal"
  }
}
~~~

Đây là cấu hình cho daemon, không phải environment mặc định của mọi ứng dụng trong container. Kiểm tra tài liệu phiên bản Docker Engine và cấu hình hiện có trước khi sửa daemon.json; file JSON phải hợp lệ và không được ghi đè các trường khác đang sử dụng.

Một cách khác trên Linux là cung cấp environment cho dịch vụ dockerd qua systemd drop-in:

~~~ini
[Service]
Environment="HTTP_PROXY=http://proxy.example.internal:3128"
Environment="HTTPS_PROXY=http://proxy.example.internal:3128"
Environment="NO_PROXY=localhost,127.0.0.1,.example.internal"
~~~

Sau khi thay đổi cấu hình dịch vụ, cần reload systemd và khởi động lại Docker daemon theo quy trình quản trị của host. Việc restart daemon có thể ảnh hưởng workload đang chạy; thực hiện trong maintenance window phù hợp.

Kiểm tra trạng thái daemon:

~~~bash
docker info
~~~

Một số phiên bản hiển thị thông tin proxy trong phần Client hoặc Server của output. Không coi việc biến môi trường có mặt trong shell hiện tại là bằng chứng dockerd đã nhận cấu hình; daemon là một tiến trình/dịch vụ riêng.

## 4. Cấu hình proxy cho lệnh build

Khi Dockerfile có lệnh tải package, ví dụ apt, apk, npm, pip, Maven hoặc Go module, bước RUN cần biết proxy. Docker BuildKit hỗ trợ các predefined proxy build arguments như:

- HTTP_PROXY
- HTTPS_PROXY
- FTP_PROXY
- ALL_PROXY
- NO_PROXY
- http_proxy, https_proxy, ftp_proxy, all_proxy, no_proxy

Có thể truyền giá trị khi build:

~~~bash
docker buildx build \
  --build-arg HTTP_PROXY=http://proxy.example.internal:3128 \
  --build-arg HTTPS_PROXY=http://proxy.example.internal:3128 \
  --build-arg NO_PROXY=localhost,127.0.0.1,.example.internal \
  --progress=plain \
  -t app:1.0 .
~~~

Các predefined proxy args được BuildKit xử lý đặc biệt và mặc định không được đưa vào image history hoặc cache key theo cách thông thường. Tránh khai báo chúng thành ARG trong Dockerfile nếu không có lý do rõ ràng, vì việc đưa proxy args vào build definition có thể làm thay đổi cách chúng xuất hiện trong history/cache và làm lộ thông tin.

Docker CLI cũng hỗ trợ cấu hình proxy trong config.json để tự động cung cấp proxy args cho build. Cấu hình này thuận tiện cho máy phát triển, nhưng cần hiểu rõ phạm vi áp dụng và không nhầm nó với proxy của daemon.

Ví dụ Dockerfile cài package:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
~~~

Lệnh build truyền proxy qua build args. Không cần ghi địa chỉ proxy cố định vào Dockerfile nếu cùng image được build ở nhiều môi trường có proxy khác nhau.

Nếu build chạy trên remote builder, hãy xác nhận builder có thể kết nối đến proxy và proxy hostname được phân giải từ môi trường builder. Proxy trên laptop không tự động bảo đảm remote builder cũng truy cập được địa chỉ đó.

## 5. Cấu hình proxy cho ứng dụng trong container

Ứng dụng thường đọc biến môi trường chuẩn để biết proxy:

- HTTP_PROXY / http_proxy: proxy cho HTTP.
- HTTPS_PROXY / https_proxy: proxy cho HTTPS.
- ALL_PROXY / all_proxy: proxy mặc định cho client hỗ trợ biến này, thường dùng với SOCKS.
- NO_PROXY / no_proxy: danh sách hostname, domain hoặc địa chỉ không đi qua proxy.

Ví dụ chạy container:

~~~bash
docker run -d --name api-client \
  -e HTTP_PROXY=http://proxy.example.internal:3128 \
  -e HTTPS_PROXY=http://proxy.example.internal:3128 \
  -e NO_PROXY=localhost,127.0.0.1,.example.internal \
  my-api:1.0
~~~

Giá trị proxy phải là địa chỉ mà container có thể truy cập. Nếu proxy ở máy host, không mặc định dùng 127.0.0.1:3128: địa chỉ loopback bên trong container trỏ về chính container đó, không phải host.

Với Docker Desktop, hostname **host.docker.internal** thường được cung cấp để container truy cập dịch vụ trên host:

~~~bash
docker run --rm \
  -e HTTPS_PROXY=http://host.docker.internal:3128 \
  curlimages/curl:latest \
  https://example.com
~~~

Trên Docker Engine Linux, có thể cần thêm mapping host gateway:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  -e HTTPS_PROXY=http://host.docker.internal:3128 \
  curlimages/curl:latest \
  https://example.com
~~~

Mapping này chỉ giải quyết tên host gateway; proxy vẫn phải lắng nghe trên interface mà container có thể kết nối. Nếu proxy chỉ bind vào 127.0.0.1 của host, container có thể không truy cập được qua gateway.

## 6. Dùng NO_PROXY đúng cách

NO_PROXY liệt kê các đích mà client không nên gửi qua proxy. Ví dụ:

~~~text
NO_PROXY=localhost,127.0.0.1,.example.internal,10.20.0.0/16
~~~

Danh sách có thể gồm:

- localhost và loopback.
- Domain nội bộ cần truy cập trực tiếp.
- Tên dịch vụ hoặc hostname trong Docker network.
- Địa chỉ IP của dịch vụ nội bộ.
- CIDR subnet nếu client/library hỗ trợ.

Định dạng NO_PROXY không hoàn toàn giống nhau giữa mọi ngôn ngữ và HTTP client. Có client hiểu domain suffix bắt đầu bằng dấu chấm, có client xử lý wildcard hoặc CIDR khác nhau. Hãy kiểm tra tài liệu của thư viện đang dùng và thử một hostname đại diện.

Nếu thiếu NO_PROXY, request đến database nội bộ hoặc service name trong Docker Compose có thể bị gửi tới proxy. Proxy thường không biết tên service chỉ tồn tại trong Docker network, dẫn đến lỗi DNS hoặc kết nối. Nếu NO_PROXY quá rộng, request có thể đi thẳng ra ngoài và bỏ qua chính sách proxy. Cần xác định danh sách nội bộ vừa đủ.

Khi một client nhận cả biến viết hoa và viết thường, quy tắc ưu tiên có thể phụ thuộc implementation. Để tránh xung đột, đặt các biến tương ứng nhất quán và không khai báo hai giá trị khác nhau.

## 7. Lưu proxy trong Docker CLI config.json

Docker CLI hỗ trợ mục **proxies** trong config.json để cung cấp các biến proxy mặc định cho container và build. Ví dụ:

~~~json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.example.internal:3128",
      "httpsProxy": "http://proxy.example.internal:3128",
      "noProxy": "localhost,127.0.0.1,.example.internal"
    }
  }
}
~~~

Khi tạo container hoặc build bằng cấu hình này, Docker CLI có thể tự cung cấp các biến proxy tương ứng cho workload. Đây là cấu hình client, thường nằm trong thư mục Docker của người dùng, và không cấu hình proxy outbound của Docker daemon.

Lưu ý:

- Cấu hình có thể ảnh hưởng nhiều container/build do cùng người dùng thực hiện.
- Giá trị proxy có username/password sẽ trở thành dữ liệu nhạy cảm trong config.json; bảo vệ file và ưu tiên cơ chế cấp credential an toàn.
- Không commit config.json vào repository.
- Cần kiểm tra Docker CLI đang dùng đúng DOCKER_CONFIG.
- Có thể override proxy theo từng container bằng environment khi cần.

Đối với cấu hình dự án, Docker Compose có thể làm rõ proxy theo từng service thay vì phụ thuộc hoàn toàn vào cấu hình cá nhân của developer.

## 8. Cấu hình proxy trong Docker Compose

Trong Compose, truyền proxy vào environment của service:

~~~yaml
services:
  api:
    image: my-api:1.0
    environment:
      HTTP_PROXY: http://proxy.example.internal:3128
      HTTPS_PROXY: http://proxy.example.internal:3128
      NO_PROXY: localhost,127.0.0.1,db,redis,.example.internal
    depends_on:
      - db
      - redis
  db:
    image: postgres:16
  redis:
    image: redis:7
~~~

Ở đây, API đi qua proxy cho request Internet nhưng bỏ qua proxy khi kết nối các service nội bộ db và redis. Nếu proxy cần thông tin xác thực, không ghi password trực tiếp trong file Compose được commit; dùng secret manager hoặc cơ chế cấp credential phù hợp với ứng dụng và môi trường triển khai.

Compose cũng có thể cấu hình DNS riêng cho một service:

~~~yaml
services:
  api:
    image: my-api:1.0
    dns:
      - 10.20.0.53
      - 10.20.0.54
    dns_search:
      - example.internal
    dns_opt:
      - timeout:2
      - attempts:3
~~~

Các trường proxy environment và DNS network config có mục đích riêng. DNS không phải là biến proxy, và proxy không thay thế DNS resolver của container.

## 9. Cấu hình DNS ở cấp container

Docker cho phép chỉ định resolver cho từng container bằng các tùy chọn:

- **--dns:** địa chỉ DNS server.
- **--dns-search:** domain search suffix.
- **--dns-option:** tùy chọn resolver như timeout hoặc attempts.

Ví dụ:

~~~bash
docker run -d --name internal-client \
  --dns 10.20.0.53 \
  --dns 10.20.0.54 \
  --dns-search example.internal \
  --dns-option timeout:2 \
  --dns-option attempts:3 \
  my-client:1.0
~~~

Địa chỉ DNS phải reachable từ network namespace của container. Nếu DNS server chỉ cho phép truy vấn từ một subnet cụ thể, cần cho phép subnet Docker hoặc cấu hình routing phù hợp.

Kiểm tra resolver file trong container:

~~~bash
docker exec internal-client cat /etc/resolv.conf
~~~

Tệp này cho biết nameserver, search domain và options mà container nhận được. Nội dung có thể do Docker tạo hoặc quản lý theo network mode; không nên sửa trực tiếp bên trong container vì thay đổi có thể bị ghi đè khi container được tạo lại.

Với một số network mode hoặc cấu hình đặc biệt, resolver hoạt động khác nhau. Hãy kiểm tra network mode và file resolv.conf thực tế thay vì giả định mọi container đều dùng cùng một nameserver.

## 10. Cấu hình DNS mặc định cho Docker daemon

Nếu nhiều container cần dùng cùng DNS resolver nội bộ, có thể cấu hình DNS mặc định ở cấp Docker daemon. Trên Docker Engine Linux, cấu hình trong daemon.json có thể gồm:

~~~json
{
  "dns": ["10.20.0.53", "10.20.0.54"],
  "dns-search": ["example.internal"],
  "dns-opts": ["timeout:2", "attempts:3"]
}
~~~

Đây là ví dụ các trường cấu hình daemon. Trước khi áp dụng, kiểm tra daemon.json hiện tại và tài liệu phiên bản Docker Engine. Sau khi thay đổi, cần restart daemon theo quy trình vận hành; container được tạo mới sẽ nhận cấu hình mặc định tương ứng. Tùy chọn --dns của từng container có thể ghi đè cấu hình mặc định.

Trên Docker Desktop, cấu hình mạng và DNS có thể phụ thuộc lớp ảo hóa và cài đặt Desktop. Thay đổi DNS trên host không phải lúc nào cũng lập tức phản ánh giống nhau trong mọi container đang chạy; kiểm tra /etc/resolv.conf bên trong container và thực hiện recreate khi cần.

## 11. DNS embedded trên user-defined network

Container tham gia user-defined bridge thường sử dụng DNS embedded của Docker tại địa chỉ **127.0.0.11** trong network namespace. Resolver này hỗ trợ phân giải tên container và network alias trong phạm vi network, đồng thời chuyển tiếp truy vấn bên ngoài đến upstream DNS phù hợp.

Mô hình:

~~~text
Container app
    |
    | query service name / Internet hostname
    v
127.0.0.11 (Docker embedded DNS)
    |
    +---- tên container/alias trong network -> endpoint IP
    |
    +---- truy vấn bên ngoài -> upstream resolver
~~~

Vì vậy, khi xem /etc/resolv.conf trên user-defined bridge, có thể thấy nameserver 127.0.0.11 thay vì DNS server nội bộ trực tiếp. Đây là hành vi bình thường. Cấu hình upstream DNS ở cấp daemon hoặc per-container vẫn có thể ảnh hưởng cách truy vấn bên ngoài được forward.

Trên default bridge, cơ chế phân giải tên không giống user-defined bridge. Không nên kỳ vọng tên container tự động phân giải như service name trên user-defined bridge.

## 12. DNS trên host dùng systemd-resolved

Một số Linux host dùng systemd-resolved và đặt /etc/resolv.conf trỏ tới stub resolver cục bộ như 127.0.0.53. Địa chỉ loopback đó chỉ có ý nghĩa trong network namespace của host. Nếu container nhận trực tiếp nameserver 127.0.0.53, container có thể truy vấn loopback của chính nó và không tìm thấy resolver đang chạy trên host.

Docker Engine có thể phát hiện một số cấu hình stub và lựa chọn upstream resolver, nhưng hành vi phụ thuộc cách /etc/resolv.conf được liên kết, phiên bản Docker và cấu hình host. Khi container không phân giải được tên:

1. Xem /etc/resolv.conf trên host.
2. Xem /etc/resolv.conf trong container.
3. Xác định nameserver trong container có thể truy cập từ network namespace hay không.
4. Cấu hình DNS server reachable bằng daemon.json hoặc --dns nếu cần.
5. Kiểm tra firewall cho UDP/TCP port 53 và routing đến resolver.

Không sao chép máy móc địa chỉ 127.0.0.53 từ host vào tùy chọn --dns của container.

## 13. DNS search domain và phân giải tên nội bộ

Search domain giúp resolver thử thêm hậu tố khi ứng dụng truy vấn hostname ngắn. Ví dụ:

~~~text
search example.internal
~~~

Nếu ứng dụng truy vấn **artifact**, resolver có thể thử **artifact.example.internal** theo quy tắc search của hệ điều hành.

Có thể cấu hình:

~~~bash
docker run --rm \
  --dns 10.20.0.53 \
  --dns-search example.internal \
  alpine:3.20 \
  cat /etc/resolv.conf
~~~

Search suffix có thể làm tăng số truy vấn hoặc khiến hostname ngắn được phân giải sang một domain ngoài dự kiến. Với dịch vụ quan trọng, dùng FQDN rõ ràng trong cấu hình ứng dụng khi có thể.

Trong Docker Compose user-defined network, service name được Docker DNS xử lý trong network. Search domain của doanh nghiệp thường phục vụ tên nội bộ ngoài Docker và không thay thế DNS service discovery của Compose.

## 14. DNS, proxy và NO_PROXY phối hợp với nhau

Khi ứng dụng gọi một URL, client thường cần phân tích URL, chọn proxy theo scheme, xác định request có thuộc NO_PROXY không, rồi thực hiện DNS và kết nối theo hành vi của HTTP client.

Ví dụ:

~~~text
HTTPS_PROXY=http://proxy.example.internal:3128
NO_PROXY=localhost,127.0.0.1,db,.example.internal
~~~

- Gọi https://public.example.com: client gửi request qua proxy.
- Gọi https://service.example.internal: client bỏ qua proxy nếu thư viện nhận diện suffix đó trong NO_PROXY.
- Gọi http://db: client kết nối trực tiếp đến service db trong Docker network nếu DNS và network membership cho phép.
- Để dùng proxy, container vẫn cần phân giải và kết nối được proxy.example.internal.

Nếu proxy hostname không phân giải được, kiểm tra DNS trước. Nếu proxy phân giải được nhưng TCP connection timeout, kiểm tra route, firewall và proxy listener. Nếu kết nối proxy thành công nhưng request đích bị từ chối, kiểm tra authentication, policy và allowlist của proxy.

Với SOCKS proxy, một số client phân biệt chế độ phân giải DNS local và remote. URI dạng socks5h thường yêu cầu proxy phân giải hostname đích; socks5 có thể khiến client phân giải ở local. Hãy kiểm tra tài liệu client đang dùng vì hỗ trợ và quy tắc này không giống nhau ở mọi thư viện.

## 15. Proxy có xác thực và chứng chỉ TLS

Proxy có thể yêu cầu username/password hoặc token. URI proxy có thể mang credential:

~~~text
http://username:password@proxy.example.internal:3128
~~~

Đây là định dạng minh họa, không nên ghi URI chứa bí mật trực tiếp vào Dockerfile, file Compose commit vào Git, command line hoặc log. Một số ký tự đặc biệt trong username/password cần URL-encode; tốt hơn là dùng secret manager hoặc cơ chế credential riêng của ứng dụng nếu được hỗ trợ.

Trong môi trường proxy giải mã và kiểm tra TLS, proxy có thể ký lại chứng chỉ bằng CA nội bộ. Container cần trust CA đó nếu ứng dụng phải xác thực chứng chỉ của dịch vụ được proxy kiểm tra.

Có thể cài CA vào trust store của image theo hệ điều hành:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache ca-certificates
COPY company-proxy-ca.crt /usr/local/share/ca-certificates/company-proxy-ca.crt
RUN update-ca-certificates
~~~

Đường dẫn và lệnh cập nhật CA khác nhau giữa Alpine, Debian/Ubuntu, RHEL và các image tối giản. Chỉ đưa CA đã được tổ chức xác minh vào image và cập nhật theo chính sách chứng chỉ.

Không tắt kiểm tra TLS hoặc dùng tùy chọn insecure để che lỗi trust chain trong production. Điều đó làm giảm khả năng xác thực máy chủ và có thể khiến thông tin xác thực bị đánh cắp.

## 16. Cấu hình proxy cho package manager và công cụ phổ biến

Nhiều công cụ đọc các biến proxy chuẩn, nhưng một số cần cấu hình riêng:

| Công cụ | Cách cấu hình thường gặp |
|---|---|
| curl | HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY hoặc tùy chọn proxy |
| wget | http_proxy, https_proxy, no_proxy |
| npm | Biến proxy hoặc cấu hình npm config |
| pip | HTTP_PROXY/HTTPS_PROXY hoặc tùy chọn proxy |
| apt | Cấu hình Acquire::http::Proxy và Acquire::https::Proxy |
| Git | http.proxy hoặc environment proxy |
| Maven | Proxy trong settings.xml |
| Go | HTTP_PROXY/HTTPS_PROXY và NO_PROXY cho module fetch |

Ví dụ cấu hình Git trong một bước build:

~~~bash
git config --global http.proxy "$HTTP_PROXY"
~~~

Chỉ thêm cấu hình riêng khi công cụ không tự đọc environment hoặc có yêu cầu đặc thù. Tránh lưu proxy có credential trong file cấu hình được COPY vào image cuối.

Với apt, có thể dùng file cấu hình tạm trong build stage rồi xóa sau khi cài package. Nếu thông tin proxy chứa bí mật, dùng secret mount và bảo đảm command không ghi secret vào layer hoặc log.

## 17. Chẩn đoán proxy và DNS theo từng lớp

Khi container không truy cập được Internet, tránh thay đổi proxy và DNS cùng lúc. Kiểm tra theo trình tự để xác định lớp gây lỗi:

### Bước 1: Kiểm tra environment của ứng dụng

~~~bash
docker exec app env | grep -i proxy
~~~

Không dùng lệnh này để xuất log công khai nếu proxy URI chứa username/password. Có thể chỉ in tên biến hoặc che giá trị khi chia sẻ kết quả.

### Bước 2: Kiểm tra resolver

~~~bash
docker exec app cat /etc/resolv.conf
~~~

Xác nhận nameserver và search domain hợp lý. Trên user-defined bridge, 127.0.0.11 có thể là DNS embedded bình thường.

### Bước 3: Kiểm tra phân giải hostname

Nếu image có getent:

~~~bash
docker exec app getent hosts proxy.example.internal
~~~

Nếu không có công cụ, chạy container chẩn đoán trên cùng network với một image có công cụ DNS phù hợp. Không cài tiện ích chẩn đoán vĩnh viễn vào production image chỉ để kiểm tra một lần.

### Bước 4: Kiểm tra kết nối TCP tới proxy

~~~bash
docker exec app sh -c 'nc -vz proxy.example.internal 3128'
~~~

Lệnh cần công cụ nc trong image. Nếu DNS thành công nhưng TCP thất bại, kiểm tra địa chỉ proxy, listener, routing và firewall.

### Bước 5: Kiểm tra request HTTP/HTTPS qua proxy

~~~bash
docker exec app curl -v https://example.com
~~~

Đọc phần verbose để phân biệt lỗi resolve proxy, kết nối TCP, proxy authentication, CONNECT tunnel và TLS certificate. Che thông tin nhạy cảm trước khi chia sẻ output.

### Bước 6: So sánh với request không qua proxy

Chỉ thử bypass proxy khi chính sách mạng cho phép và đích thử nghiệm an toàn:

~~~bash
docker exec app curl --noproxy '*' -v https://example.com
~~~

Nếu request trực tiếp thành công nhưng qua proxy thất bại, tập trung vào proxy URL, authentication, NO_PROXY và policy. Nếu cả hai thất bại, kiểm tra DNS, routing, firewall hoặc kết nối outbound của host.

## 18. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Could not resolve proxy | DNS không phân giải được hostname proxy | Kiểm tra resolver và hostname proxy |
| Connection timed out tới proxy | Sai IP/port, firewall hoặc route không cho phép | Kiểm tra TCP reachability và network policy |
| Connection refused | Proxy host reachable nhưng không có listener ở port đó | Kiểm tra proxy service và port |
| 407 Proxy Authentication Required | Thiếu hoặc sai credential | Kiểm tra token/user/password và cơ chế xác thực |
| Certificate signed by unknown authority | Container thiếu CA của proxy hoặc CA chain sai | Cài CA đã xác minh vào trust store |
| Tên service nội bộ bị gửi qua proxy | NO_PROXY thiếu hostname/service domain | Thêm tên service/domain nội bộ phù hợp |
| Docker pull không dùng proxy đã đặt trong container | Proxy được cấu hình sai lớp | Cấu hình proxy của Docker daemon |
| Build RUN không truy cập Internet | Build step không nhận proxy hoặc builder không tới được proxy | Truyền build args, kiểm tra BuildKit builder và DNS |
| Host phân giải được nhưng container không | Container nhận resolver không reachable hoặc network bị chặn | Kiểm tra resolv.conf trong container, --dns và firewall |
| DNS query timeout | UDP/TCP 53 bị chặn hoặc resolver không phản hồi | Kiểm tra route, firewall và resolver |
| Chỉ một số domain phân giải sai | Search suffix hoặc split DNS không phù hợp | Dùng FQDN và kiểm tra upstream DNS policy |

## 19. Ví dụ triển khai Compose với proxy và DNS nội bộ

Ví dụ một ứng dụng API cần gọi Internet qua proxy, đồng thời kết nối database bằng tên service:

~~~yaml
services:
  api:
    image: my-api:1.0
    environment:
      HTTP_PROXY: http://proxy.example.internal:3128
      HTTPS_PROXY: http://proxy.example.internal:3128
      NO_PROXY: localhost,127.0.0.1,db,.example.internal
    dns:
      - 10.20.0.53
    dns_search:
      - example.internal
    networks:
      - app-net
    depends_on:
      - db
  db:
    image: postgres:16
    networks:
      - app-net
  proxy:
    image: company-proxy:1.0
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
~~~

Trong môi trường thực tế, nếu proxy là service trong cùng Compose network, API có thể dùng hostname **proxy** thay cho hostname bên ngoài. Khi đó cần bảo đảm proxy service thực sự lắng nghe đúng port và có khả năng forward request ra ngoài. Nếu proxy là hạ tầng doanh nghiệp bên ngoài, dùng hostname/IP được cấp và DNS resolver có thể phân giải tên đó.

Nếu proxy yêu cầu credential, cấp chúng qua secret manager hoặc cơ chế secret phù hợp; không ghi trực tiếp password trong file Compose được quản lý bằng source control. Cấu hình DNS ở service api chỉ có tác dụng khi resolver 10.20.0.53 reachable từ network của container.

## 20. Checklist trước khi triển khai container trong mạng có proxy

Trước khi build hoặc chạy ứng dụng, xác nhận:

- Đã xác định request phát sinh từ Docker daemon, build step hay tiến trình runtime.
- Proxy server hostname và port có thể truy cập từ đúng môi trường phát sinh request.
- Daemon proxy được cấu hình riêng nếu cần pull/push image qua proxy.
- BuildKit nhận proxy args phù hợp khi RUN tải dependency.
- Container runtime nhận HTTP_PROXY/HTTPS_PROXY/ALL_PROXY nếu ứng dụng cần proxy.
- NO_PROXY bao gồm loopback và các service/domain nội bộ cần truy cập trực tiếp.
- DNS resolver của container reachable và phân giải được proxy hostname.
- DNS search domain không làm thay đổi ngoài ý muốn cách phân giải tên.
- Docker embedded DNS trên user-defined network hoạt động cho service discovery.
- Firewall cho phép lưu lượng tới proxy và DNS resolver.
- CA nội bộ được xác minh và cài đúng trust store nếu proxy kiểm tra TLS.
- Credential proxy được cấp qua secret manager và không xuất hiện trong image, source hoặc log.
- Đã kiểm tra request qua proxy, request nội bộ bypass proxy và log lỗi theo từng lớp.

## Kết luận

Container truy cập Internet có thể đi trực tiếp qua bridge/NAT hoặc gửi request qua proxy. Cần cấu hình đúng nơi phát sinh lưu lượng: Docker daemon cho pull/push image, BuildKit cho các bước build và environment của container cho ứng dụng runtime. DNS phải phân giải được proxy hostname, tên dịch vụ nội bộ và các domain cần thiết; trên user-defined bridge, Docker embedded DNS thường xuất hiện tại 127.0.0.11. Dùng NO_PROXY để giữ lưu lượng nội bộ đi đúng đường, bảo vệ credential, cài CA nội bộ đã xác minh khi cần và chẩn đoán lần lượt environment, resolver, kết nối TCP, proxy authentication cùng TLS. Phân tách các lớp này giúp xử lý lỗi mạng có hệ thống và giữ chính sách outbound nhất quán.
