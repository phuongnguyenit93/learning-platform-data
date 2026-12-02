# Chẩn đoán cổng trùng, kết nối bị từ chối và kết nối hết thời gian chờ

Một dịch vụ chạy trong Docker có thể báo `port is already allocated` ngay lúc khởi tạo, còn một client khác lại báo `Connection refused` hoặc `Connection timed out` khi cố gọi API. Ba thông báo này **không mô tả cùng một vấn đề**. Chúng xảy ra ở những vị trí khác nhau trong đường đi của kết nối, nên cần các bước kiểm tra và cách sửa khác nhau.

- **Cổng trùng / bind thất bại:** Docker Engine hoặc ứng dụng không chiếm được cổng/IP mà nó muốn lắng nghe.
- **Kết nối bị từ chối:** nỗ lực mở TCP connection đến địa chỉ/cổng đích nhận tín hiệu từ chối nhanh, thường do không có listener hoặc firewall chủ động từ chối.
- **Kết nối hết thời gian chờ:** client không hoàn tất được một giai đoạn kết nối hoặc không nhận đủ phản hồi trong giới hạn thời gian. Cần xác định **timeout ở DNS, TCP connect, TLS hay HTTP response**.

Trong chương **Cổng và kết nối** của module Docker, bài này đưa ra quy trình chẩn đoán có bằng chứng cho Docker Engine, Dockerfile, user-defined bridge, Docker Compose và hệ thống CI/CD, đồng thời liên hệ tới kiểm soát tài nguyên, logging, bảo mật và vận hành. Mục tiêu là tìm được **lớp lỗi đầu tiên** thay vì đổi cổng, mở firewall hoặc chạy container đặc quyền theo suy đoán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **host IP**, **host port**, **container IP**, **container port** và địa chỉ `localhost` theo network namespace.
2. Đọc cú pháp `docker run -p` và Compose `ports:`, kiểm tra published ports bằng `docker ps`, `docker port` và `docker inspect`.
3. Tách lỗi **host port bị chiếm** khỏi lỗi **ứng dụng trong container bind sai địa chỉ/cổng**.
4. Đọc kết quả `curl -v`, `--connect-timeout`, `--max-time` và phân biệt TCP connect timeout với HTTP response timeout.
5. Kiểm tra network, DNS, firewall, port listener và health của ứng dụng theo trình tự không phá hủy dữ liệu.
6. Tái hiện ba tình huống bằng lab độc lập, tránh đổi firewall hoặc gửi traffic tới địa chỉ ngẫu nhiên.
7. Hiểu giới hạn của môi trường Linux, Docker Desktop trên Windows/macOS, remote Docker context và proxy.
8. Đề xuất biện pháp sửa lỗi an toàn cho Compose/production mà không vô tình công bố database, admin API hoặc secret.

## 1. Mô hình kết nối: một request phải đi qua những đâu?

Hãy xét Nginx trong container lắng nghe cổng `80` và được publish thành `127.0.0.1:18090:80` trên host. Đây là **cú pháp minh họa, chưa cần chạy ngay**; Lab A ở phần 6 sẽ tạo đúng container này **một lần** để tránh chiếm port trước bài thực hành:

~~~bash
docker run -d --name ports-lab-first \
  -p 127.0.0.1:18090:80 \
  nginx:alpine
~~~

Trên Bash/zsh, ký hiệu `\` ở cuối dòng nối lệnh; khi dùng PowerShell, hãy nhập lệnh `docker run` thành **một dòng** hoặc dùng cú pháp tiếp dòng riêng của PowerShell.

~~~mermaid
flowchart LR
    H["HTTP client trên host\n127.0.0.1:18090"] --> P["Docker publish / NAT / proxy\nhost port 18090"]
    P --> B["Container IP trên bridge\ncontainer port 80"]
    B --> L["Nginx lắng nghe\n0.0.0.0:80"]
    C["Container khác cùng bridge"] -->|"http://CONTAINER_IP:80\nnếu network policy cho phép"| B
~~~

Trong một request thực tế, đường đi còn có thể gồm DNS, TCP handshake, TLS handshake, reverse proxy, HTTP routing và ứng dụng. **Vị trí lỗi quyết định cách kiểm tra.** Cần tránh kết luận “Docker mạng lỗi” từ một thông báo HTTP bất kỳ.

| Vị trí | Ví dụ | Chức năng |
| --- | --- | --- |
| Địa chỉ host | `127.0.0.1` | Giới hạn kết nối từ host vào loopback theo cấu hình publish |
| Cổng host | `18090` | Cổng TCP được Docker công bố trên host/backend |
| Địa chỉ container | IP thuộc bridge, có thể thay đổi | Đích chuyển tiếp vào container |
| Cổng container | `80` | Cổng ứng dụng thực sự lắng nghe |
| Bind address ứng dụng | `0.0.0.0:80` hoặc `127.0.0.1:80` | Quyết định interface nào trong **container** nhận kết nối |
| Tên DNS nội bộ | `web`/`api` trên user-defined bridge | Giúp container khác tìm endpoint mà không hard-code IP |

### 1.1. Chỉ thị EXPOSE không mở cổng host

Dockerfile có thể chứa:

~~~dockerfile
EXPOSE 8080
~~~

`EXPOSE` chỉ ghi **metadata** về cổng ứng dụng dự kiến sử dụng. Nó không tạo socket, không buộc ứng dụng lắng nghe và không tự publish host port. Muốn host kết nối tới một dịch vụ trên bridge, thường cần `docker run -p` hoặc Compose `ports:`; còn **container cùng user-defined bridge** thường có thể gọi bằng tên service và cổng container mà không cần publish.

Ngược lại, một ứng dụng có thể lắng nghe cổng `8080` dù Dockerfile không có `EXPOSE 8080`. Để kiểm tra cổng đang hoạt động, phải quan sát ứng dụng và kết quả mạng, không chỉ đọc Dockerfile.

### 1.2. Localhost của host khác localhost của container

Mỗi container trên bridge có network namespace riêng:

- `127.0.0.1:8080` **bên trong** container `api` là loopback của `api`.
- `127.0.0.1:8080` **bên trong** container `frontend` là loopback của `frontend`, không tự chuyển tới `api`.
- `127.0.0.1:18090` **trên host** là published endpoint nếu Docker đã publish đúng IP và cổng.
- Từ container `frontend` cùng user-defined bridge, thường dùng `http://api:8080` thay vì host-published port.

Điều này đặc biệt quan trọng khi ứng dụng chỉ bind `127.0.0.1` trong container. Dù Docker đã publish `18090:8080`, request chuyển tới **container IP:8080** vẫn có thể thất bại vì listener chỉ nhận loopback nội bộ.

### 1.3. TCP khác HTTP, TLS và DNS

Một kết nối HTTP/TLS thường trải qua:

~~~mermaid
flowchart TD
    A["Client có hostname URL"] --> B["DNS: tìm IP"]
    B --> C["TCP: SYN / SYN-ACK / ACK"]
    C --> D{"Dùng HTTPS?"}
    D -->|Có| E["TLS handshake, xác minh certificate"]
    D -->|Không| F["Gửi HTTP request"]
    E --> F
    F --> G["Server xử lý và trả HTTP response"]
~~~

**Lỗi DNS** như `Could not resolve host` hoặc `getaddrinfo ENOTFOUND` xảy ra trước khi có TCP connection tới IP mong muốn. **Lỗi TCP connect** như `Connection refused` hoặc `Connection timed out` không phải HTTP `404`/`500`. **Lỗi TLS** như `certificate verify failed` xảy ra sau một phần của kết nối mạng. **HTTP 503** cho thấy bạn đã nhận được response HTTP từ một thành phần nào đó, dù ứng dụng phía sau có thể chưa sẵn sàng.

## 2. Khi Docker báo cổng trùng: lỗi nằm ở host binding

Một thông báo thường gặp khi tạo container:

~~~text
Bind for 0.0.0.0:8080 failed: port is already allocated
~~~

Hoặc:

~~~text
driver failed programming external connectivity ... bind: address already in use
~~~

Đây là các ví dụ thông báo, cách diễn đạt thực tế thay đổi theo phiên bản Docker/network backend. Lỗi thường xuất hiện vì **một process/container khác đã chiếm host IP:port tương ứng**, hoặc có xung đột quy tắc cấp phát host port. Nó không nhất thiết nói rằng cổng **trong container** bị chiếm.

### 2.1. Một host port không tự dùng được cho hai listener giống nhau

Hai container này cùng yêu cầu `127.0.0.1:18090` trên cùng Docker Engine:

~~~bash
docker run -d --name ports-lab-first -p 127.0.0.1:18090:80 nginx:alpine
docker run -d --name ports-lab-conflict -p 127.0.0.1:18090:80 nginx:alpine
~~~

Nếu container đầu đã chiếm cổng và không có cơ chế chia sẻ đặc biệt, lệnh thứ hai dự kiến thất bại. **Đây là thí nghiệm có chủ ý**, không phải hướng dẫn sửa lỗi bằng cách cưỡng bức dừng container đầu tiên.

Nhưng hai container có thể dùng **cổng container giống nhau** và **host ports khác nhau**:

~~~bash
docker run -d --name ports-lab-second -p 127.0.0.1:18091:80 nginx:alpine
~~~

`ports-lab-first` và `ports-lab-second` đều lắng nghe **container port 80** độc lập, vì chúng nằm trong network namespaces khác nhau. Khác biệt quan trọng là `18090` và `18091` ở phía host.

Trên một Engine bình thường, host IP cũng tham gia quyết định xung đột: binding `127.0.0.1:18090` và binding vào một địa chỉ host khác có thể cùng tồn tại **tùy interface, quy tắc publish và cách Docker thực thi**. Nhưng binding wildcard `0.0.0.0:18090` thường xung đột với listener dùng cùng cổng trên một giao diện IPv4 tương ứng. Với IPv6 (`::`), dual-stack và proxy, phải kiểm tra kết quả thực tế thay vì suy đơn giản từ chuỗi IP.

### 2.2. Phân biệt container chiếm port và process host chiếm port

Port host có thể đã được chiếm bởi:

1. Container khác đang publish chính port đó.
2. Một web server/process trực tiếp trên host.
3. Một reverse proxy, service development, IDE, VPN/proxy hoặc ứng dụng khác.
4. Network forwarding/daemon backend có listener chưa được dọn kịp thời hoặc policy riêng.

Đầu tiên tìm mapping Docker:

~~~bash
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
docker ps -a --filter name=ports-lab
docker port ports-lab-first
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-lab-first
~~~

Nếu port không xuất hiện trong `docker ps`, điều đó **không chứng minh** host port đang trống; một process ngoài Docker vẫn có thể sở hữu nó. Cũng cần phân biệt container đang Running với container Create/Exited sau khi Docker thất bại ở bước network setup.

### 2.3. Kiểm tra process đang listen trên host

Trên Linux có các công cụ tương ứng:

~~~bash
sudo ss -lntp '( sport = :18090 )'
sudo lsof -nP -iTCP:18090 -sTCP:LISTEN
~~~

Không phải host nào cũng có `lsof`, và kết quả `ss` phụ thuộc quyền truy cập. Trên một số cấu hình Docker sử dụng NAT/iptables/nftables, published port có thể không tương ứng với một process `docker-proxy` đang hiện trong output `ss`. Vì vậy kết hợp dữ liệu **Docker inspect** và host socket/firewall, không dựa vào một công cụ.

Trên Windows PowerShell (khi có quyền cần thiết):

~~~powershell
Get-NetTCPConnection -LocalPort 18090 -State Listen -ErrorAction SilentlyContinue
Get-Process -Id 1234
~~~

`1234` là **ví dụ PID**; thay bằng `OwningProcess` thực tế từ `Get-NetTCPConnection`. Windows cũng có `netstat -ano` và công cụ Resource Monitor. Khi Docker Desktop sử dụng VM/backend, kết quả host có thể không hiển thị tất cả network forwarding giống Linux Engine; cần đối chiếu với Docker CLI.

Trên macOS:

~~~bash
lsof -nP -iTCP:18090 -sTCP:LISTEN
~~~

**Không kill process theo PID khi chưa biết nó là gì.** Nếu một service khác đang phục vụ traffic thật, hãy đổi host port, cấu hình reverse proxy hoặc điều phối lại lịch triển khai theo quy trình, thay vì dừng ngẫu nhiên.

### 2.4. Sửa lỗi host port đã dùng

Ba hướng phổ biến:

- **Giữ service hiện tại, đổi host port của service mới:** ví dụ từ `18090:80` sang `18092:80` nếu port mới còn trống.
- **Dùng reverse proxy:** chỉ một proxy publish `80`/`443`, định tuyến theo hostname/path đến các container backend bằng tên service trong network nội bộ.
- **Giải phóng port đúng quy trình:** xác định chủ sở hữu, dừng/thay đổi service cũ khi có quyền và kế hoạch; không làm mất kết nối của dịch vụ khác.

Không cần đổi cổng ứng dụng `80` của Nginx chỉ vì host port `18090` đã dùng. Port mapping cho phép **host port khác container port**.

## 3. Connection refused: bị từ chối ở đâu?

Trong TCP/IP, client gửi SYN để thiết lập kết nối. Nếu đích **chủ động từ chối**, client có thể nhận TCP RST và lập tức báo `Connection refused`/`ECONNREFUSED`. Điều này thường xảy ra khi không có process lắng nghe ở **địa chỉ và cổng đích** hoặc firewall dùng quy tắc reject.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as Địa chỉ/cổng đích
    C->>S: SYN
    S-->>C: RST (không có listener / reject)
    Note over C: ECONNREFUSED / Connection refused
~~~

Đây là mô hình giản lược cho kết nối TCP thông thường. Các cơ chế port-forwarding/proxy có thể trả lỗi theo cách khác nếu Docker chấp nhận kết nối ở host nhưng không nối được tới listener trong container.

### 3.1. Những nguyên nhân thường gặp

| Tình huống | Kết quả có thể thấy | Cách xác minh |
| --- | --- | --- |
| Ứng dụng chưa start hoặc đã crash | Refused ở cổng mục tiêu | `docker ps -a`, `docker logs`, exit code |
| App bind sai cổng | Refused khi gọi cổng cấu hình cũ | Log startup, env `PORT`, socket listener |
| App bind `127.0.0.1` thay vì `0.0.0.0` | Gọi qua container IP từ mạng khác thất bại | Kiểm tra cấu hình listen address bên trong container |
| Host gọi một port chưa publish | Refused hoặc lỗi network khác | `docker port`/`inspect` |
| Từ container dùng `localhost` để gọi container khác | Refused từ chính container client | Xác định network namespace, gọi service name đúng |
| Container đang restart/crash-loop | Kết nối không ổn định, có thể refused | `docker events`, restart count, health/log |
| Firewall chủ động reject | Refused nhanh | Kiểm tra policy và logs từ môi trường có quyền |
| Port forwarding tới container port không có listener | Refused, reset hoặc empty reply tùy backend | Kiểm tra publish mapping **và** listener |

**Không thể kết luận cổng host đang trùng chỉ vì client nhận refused.** Trùng port thường làm **dịch vụ không bind được khi khởi tạo**, còn refused là triệu chứng **một client cố kết nối tới endpoint không nhận**.

### 3.2. Địa chỉ bind của ứng dụng rất quan trọng

Ví dụ ứng dụng Node.js hoặc Python trong container có thể bind:

~~~text
127.0.0.1:3000    # chỉ nhận loopback trong chính container
0.0.0.0:3000      # nhận trên các giao diện IPv4 của container
~~~

Nếu Docker publish `127.0.0.1:18093:3000` trên host, kết nối chuyển vào container IP:3000; ứng dụng chỉ bind loopback của container có thể không nhận. Cần cấu hình ứng dụng bind `0.0.0.0` khi muốn **container khác hoặc published port** truy cập, đồng thời giới hạn **địa chỉ publish ở host**, network membership và authentication để tránh mở rộng bề mặt tấn công.

**Hai lớp bind riêng biệt:** `0.0.0.0` bên trong container giúp app nhận traffic qua bridge; `127.0.0.1` trong `-p 127.0.0.1:18093:3000` giúp giới hạn cách host công bố dịch vụ. Chúng không mâu thuẫn.

### 3.3. Kiểm tra listener, không chỉ EXPOSE

Khi container có công cụ:

~~~bash
docker exec APP_CONTAINER sh -c 'ss -lnt 2>/dev/null || netstat -lnt 2>/dev/null || echo "No listener tool available"'
docker logs --tail 100 APP_CONTAINER
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' APP_CONTAINER
~~~

`APP_CONTAINER` phải được thay bằng tên thật. Không phải image nào cũng có `sh`, `ss` hoặc `netstat`; với `scratch`/distroless, cần log, metrics, health endpoint hoặc debug container được phép thay vì cố cài tool vào production image.

Trong Compose, còn cần kiểm tra `command`, `entrypoint`, biến môi trường `PORT` và config của app. Nhiều framework mặc định listen `127.0.0.1` trong môi trường phát triển, không phù hợp khi chuyển vào container.

## 4. Timeout: phải biết giai đoạn nào đã hết giờ

“Timeout” không phải một mã lỗi duy nhất. Client có thể chờ DNS, TCP handshake, TLS handshake, dữ liệu HTTP đầu tiên hoặc toàn bộ response body. Một application client cũng có thể có timeout riêng cho connection pool, đọc socket, gọi database, xử lý request hoặc health check.

~~~mermaid
flowchart TD
    A["Client bắt đầu request"] --> B["DNS lookup"]
    B --> C["TCP connect"]
    C --> D["TLS handshake nếu HTTPS"]
    D --> E["Gửi request"]
    E --> F["Chờ response headers"]
    F --> G["Đọc response body"]
    B -.-> T1["DNS timeout"]
    C -.-> T2["Connect timeout"]
    D -.-> T3["TLS handshake timeout"]
    F -.-> T4["Response / read timeout"]
    G -.-> T5["Transfer / total timeout"]
~~~

### 4.1. TCP connection timeout

Ở lớp TCP, client gửi SYN mà **không nhận được SYN-ACK hoặc phản hồi kết thúc phù hợp** trước deadline. Ví dụ firewall **DROP** gói, route tới dải IP không tới được, lỗi network path, mất kết nối VPN hoặc security group chưa cho phép. Client thường thử lại SYN theo chính sách TCP, khiến lỗi mất nhiều thời gian hơn lỗi chủ động từ chối.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Đường mạng / firewall DROP
    participant S as TCP server
    C->>N: SYN
    Note over N: Gói bị drop hoặc mất
    C->>N: SYN retransmission
    Note over C: Hết connect deadline
    C--xS: TCP connect không hoàn tất
~~~

Một kết nối TCP bị timeout **không đủ để khẳng định firewall đang chặn**. Có thể host sai IP, routing lỗi, subnet trùng, server tắt, DNS trả địa chỉ không phù hợp hoặc dịch vụ bị quá tải khiến handshake không hoàn tất. Cần kiểm tra DNS/route, TCP và log từ cả hai phía nếu có quyền.

### 4.2. HTTP response timeout

TCP có thể đã kết nối thành công, client đã gửi HTTP request, nhưng ứng dụng **xử lý quá lâu** hoặc reverse proxy không chuyển đủ dữ liệu trước deadline. Khi đó lỗi không phải “cổng chưa mở”, mà là **đường ứng dụng sau khi kết nối**.

Ví dụ:

- Backend chờ truy vấn database bị khóa hoặc truy cập dependency chậm.
- Request bị xếp hàng vì CPU/RAM cạn hoặc thread/connection pool đầy.
- Reverse proxy chờ upstream; timeout của proxy thấp hơn thời gian xử lý.
- Server đã gửi headers nhưng body streaming chậm, client hết thời gian toàn request.
- Client đặt timeout quá thấp so với công việc được phép thực hiện.

Khi tăng timeout, phải đánh giá root cause và giới hạn tài nguyên. Nâng `--max-time` hoặc timeout trong proxy có thể làm request thành công nhưng **không sửa** bottleneck, deadlock hoặc lỗi service.

### 4.3. DNS, TLS, HTTP cũng có lỗi riêng

| Giai đoạn | Dấu hiệu | Bước điều tra |
| --- | --- | --- |
| DNS | `Could not resolve host`, `ENOTFOUND` | Hostname/service name, Docker network, resolver, DNS logs |
| TCP connect | `Connection refused` | Listener, đúng IP:port, bind address, policy reject |
| TCP connect | `Connection timed out` | Route, firewall DROP, network reachability, proxy |
| TLS handshake | `SSL connection timeout` hoặc handshake failure | Certificate/SNI, proxy, TLS termination, thời gian |
| TLS verification | `certificate verify failed`, `x509` | CA trust, SAN, chain, clock; không tắt verify |
| HTTP headers/read | `Operation timed out`, upstream timeout | App logs, CPU/RAM, dependency, reverse proxy, request trace |
| HTTP response | `502 Bad Gateway` | Proxy đã phản hồi; upstream lỗi/kết nối thất bại |
| HTTP response | `504 Gateway Timeout` | Gateway/proxy hết thời gian đợi upstream |
| HTTP response | `503 Service Unavailable` | Service chưa sẵn sàng hoặc quá tải theo logic server |

HTTP `502/503/504` chứng minh **một thành phần HTTP đã tạo response**, không nhất thiết là backend cuối đã nhận request. Phải xác định response do ingress, reverse proxy, API gateway hay ứng dụng phát ra, rồi đọc log/trace tương ứng.

### 4.4. curl --connect-timeout và --max-time

Curl hỗ trợ hai giới hạn dễ dùng để phân biệt:

~~~bash
curl -v --connect-timeout 2 --max-time 8 http://127.0.0.1:18090/
~~~

`--connect-timeout 2` đặt giới hạn cho **giai đoạn kết nối** (bao gồm các bước kết nối mà curl thực hiện, như DNS/TCP và TLS trong những trường hợp liên quan). `--max-time 8` đặt giới hạn cho **toàn bộ transfer**. Không nên mô tả `--connect-timeout` là “chỉ chờ SYN đúng hai giây” trong mọi tình huống.

Khi timeout xảy ra:

- Nếu chưa có dòng `Connected to ...` trong output verbose và client báo connect deadline, ưu tiên xem DNS/TCP/proxy.
- Nếu đã kết nối và gửi HTTP request mà vẫn chờ response, ưu tiên xem ứng dụng, reverse proxy và backend.
- Dòng log của curl chỉ phản ánh kết nối của **client curl cụ thể**; nếu hệ thống dùng service mesh, proxy hoặc load balancer, cần đối chiếu đường đi thật.

Bạn có thể in một số thời gian curl ghi nhận:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 10 http://127.0.0.1:18090/
~~~

Đây là ví dụ Bash/zsh; với PowerShell, nên nhập lệnh trên **một dòng**, dùng `curl.exe` và thay `/dev/null` bằng thiết bị đích phù hợp trên Windows (thường là `NUL`). Với HTTP không dùng TLS, trường `time_appconnect` thường bằng 0; các số là thời gian tính từ đầu request theo định nghĩa của curl, không phải các khoảng độc lập cần cộng lại. Nếu request thất bại trước giai đoạn nào đó, chỉ số tương ứng có thể là 0 hoặc không đầy đủ.

### 4.5. Đừng dùng IP “đen” ngẫu nhiên để tạo connect timeout

Một số hướng dẫn khuyên gửi SYN tới địa chỉ Internet bất kỳ để cố tạo timeout. Kết quả đó không tất định, có thể gây traffic không cần thiết và không phản ánh mạng Docker. Trong bài này, ta **không** thay firewall host và **không** quét IP của bên thứ ba. Thực hành timeout được tái hiện bằng một HTTP server cố ý phản hồi chậm trên loopback: đó là **response timeout**, không phải TCP connect timeout. Với connect timeout thật, nên phân tích từ môi trường test đã được cấp quyền và có network DROP/ACL được kiểm soát.

## 5. Quy trình chẩn đoán theo tầng, không đoán mò

Một trình tự thực tế:

~~~mermaid
flowchart TD
    A["Request thất bại"] --> B{"Docker run/Compose tạo container được?"}
    B -->|Không, bind/port allocated| C["Kiểm tra host IP:port đã được dùng"]
    B -->|Có| D["docker ps -a + logs + inspect"]
    D --> E{"Container running và app ready?"}
    E -->|Không| F["Sửa startup/crash/health/resource"]
    E -->|Có| G["Kiểm tra client gọi đúng endpoint"]
    G --> H{"Có DNS resolution?"}
    H -->|Không| I["Sửa network membership/name/DNS"]
    H -->|Có| J{"TCP connect hoàn tất?"}
    J -->|Refused| K["Kiểm tra listener, bind, port, REJECT"]
    J -->|Timeout| L["Kiểm tra route, DROP, firewall, proxy"]
    J -->|Có| M{"TLS/HTTP thành công?"}
    M -->|TLS lỗi| N["Certificate/CA/SNI/handshake"]
    M -->|HTTP timeout/5xx| O["Ứng dụng, upstream, resource, deadlines"]
    M -->|Thành công| P["Xác nhận đúng chức năng và auth"]
~~~

**Đặt câu hỏi đầu tiên:** lỗi xuất hiện **lúc container start** hay **lúc một client gửi request**? Nếu Docker không bind được host port, hãy kiểm tra port conflict trước. Nếu container đã chạy và có client báo refused, hãy xác minh listener/endpoint. Nếu client báo timeout, xác định giai đoạn và đường truyền.

### 5.1. Xác định Docker context đang thao tác

~~~bash
docker context ls
docker info --format '{{.Name}} {{.OSType}}/{{.Architecture}}'
docker ps -a
~~~

Một lệnh `docker ps` trên laptop có thể đang điều khiển **remote Docker Engine**. Khi đó host port được publish trên **máy có daemon**, không tự xuất hiện ở `localhost` của laptop. Đây là nguyên nhân thường gặp khi CI hoặc developer dùng Docker context từ xa.

### 5.2. Kiểm tra trạng thái container và lỗi lúc khởi động

~~~bash
docker ps -a --filter name=ports-lab
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}' ports-lab-first
docker logs --tail 100 ports-lab-first
~~~

`docker inspect` và `docker logs` cần container **còn tồn tại**. Nếu lệnh `docker run --rm` đã xóa container khi thoát, không thể đọc lại trạng thái bằng ID cũ. Với sự cố chưa hiểu, nên tạm giữ container đã exit và thu thập bằng chứng trước khi dọn.

Lệnh `docker inspect` cho biết `State`, `HostConfig.PortBindings`, `NetworkSettings.Ports`, networks và image config; kiểm tra cả **thời gian start**, **restart policy** và thông báo của ứng dụng. Container ở trạng thái `running` không bảo đảm endpoint đã ready nhận request.

### 5.3. Xác minh port publishing và listener là hai việc riêng

~~~bash
docker port ports-lab-first
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-lab-first
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-lab-first
~~~

`HostConfig.PortBindings` thể hiện **ý định cấu hình**; `NetworkSettings.Ports` thường cho biết port mappings khi container đã được thiết lập. Một container không có published port vẫn có thể nhận request từ container khác **cùng network** nếu app lắng nghe đúng container port.

Kiểm tra port trong container:

~~~bash
docker exec ports-lab-first sh -c 'netstat -lnt 2>/dev/null || echo "No netstat in this image"'
~~~

Nếu image không có `sh`/`netstat`, xem log server, health endpoint hoặc dùng một container debug trên đúng user-defined bridge. Không giả định container production có bộ tiện ích mạng đầy đủ.

### 5.4. Kiểm tra hostname và route từ đúng network namespace

Với user-defined bridge ví dụ `app-net`, service `api` và `db` cùng mạng có thể gọi nhau bằng tên. Nhưng trên default `bridge`, Docker không tự cấp khả năng phân giải tên container tương đương. Khi có lỗi:

~~~bash
docker network ls
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

`app-net` và `api` là **tên minh họa**, phải thay bằng mạng/container thực tế. Nếu container không ở cùng network, sửa Compose/networks hoặc `docker network connect` khi được phép thay vì ghi cứng container IP.

Với DNS nội bộ, có thể dùng một container client cùng mạng:

~~~bash
docker run --rm --network app-net alpine:3.21 nslookup api
~~~

Chỉ chạy sau khi bạn xác nhận `app-net` tồn tại và cho phép container thử nghiệm vào mạng đó. Trong production, kết nối một container debug vào backend network cũng tạo thêm quyền tiếp cận; phải tuân thủ chính sách và xóa ngay sau khi kiểm tra.

### 5.5. Phân biệt chẩn đoán từ host và từ container

| Người gọi | Địa chỉ nên thử khi cấu hình tương ứng | Tránh nhầm |
| --- | --- | --- |
| Browser trên host tới Nginx published `127.0.0.1:18090:80` | `http://127.0.0.1:18090` | Không dùng container IP như giao diện hỗ trợ chung trên Docker Desktop |
| Container `frontend` tới `api` cùng user-defined bridge | `http://api:3000` | `localhost` là frontend |
| Container `api` tới database `db` cùng network | `db:5432` | Không dùng host port chỉ để kết nối nội bộ |
| Client trên máy khác muốn tới dịch vụ được publish | IP/DNS của **Docker host** và host port được cho phép | `127.0.0.1` là loopback máy client, không phải Docker host |
| Host muốn gọi container đang ở remote Engine | Endpoint reachable của **remote daemon host** | Docker context không tự publish cổng lên laptop |
| Container gọi dịch vụ trên chính host | Địa chỉ host có thể truy cập, hoặc `host.docker.internal` khi nền tảng hỗ trợ | Không mặc định `localhost` là host |

Trong một số cấu hình Docker Desktop, host và VM có các đường chuyển tiếp đặc biệt. Cách đáng tin vẫn là kiểm tra **từ đúng client** và đúng địa chỉ được cấu hình, không suy diễn chỉ từ IP của container trong inspect.

## 6. Lab A — Tái hiện xung đột host port một cách an toàn

**Mục đích:** chứng minh hai container có thể cùng chạy Nginx tại **container port 80**, nhưng không thể cùng chiếm một **host binding**. Chỉ sử dụng port host cao và loopback để tránh vô tình công khai Nginx trên LAN.

**Điều kiện:** Docker Engine hoạt động và port `18090`/`18091` của host còn trống. Nếu đang có service khác dùng một trong các port này, **chọn hai port host cao khác** thay vì dừng service đó. Các câu lệnh dưới đây là lệnh một dòng, dùng được với Docker CLI từ Bash, zsh và PowerShell.

### 6.1. Chạy container thứ nhất

~~~bash
docker pull nginx:alpine
docker run -d --name ports-lab-first -p 127.0.0.1:18090:80 nginx:alpine
docker ps --filter name=ports-lab-first
docker port ports-lab-first
~~~

Kết quả `docker port` sẽ cho thấy container `80/tcp` được chuyển tới host binding tương ứng. Kiểm thử trên host:

~~~bash
curl -v --connect-timeout 2 --max-time 8 http://127.0.0.1:18090/
~~~

Khi Nginx đã sẵn sàng, bạn thường nhận `HTTP/1.1 200 OK` và HTML mặc định. Nếu request đầu tiên chạy quá sớm, kiểm tra `docker logs ports-lab-first` rồi thử lại.

### 6.2. Tạo lỗi cổng trùng có chủ ý

~~~bash
docker run -d --name ports-lab-conflict -p 127.0.0.1:18090:80 nginx:alpine
~~~

Trong cấu hình thông thường, lệnh này **dự kiến thất bại** với lỗi `port is already allocated` hoặc `address already in use`. Đây là tình huống cần quan sát; **không** cho rằng cả hai container đã chạy thành công.

Kiểm tra kết quả và dấu vết container tạo dở:

~~~bash
docker ps -a --filter name=ports-lab
docker port ports-lab-first
~~~

Nếu `ports-lab-conflict` có tồn tại ở trạng thái Created/Exited, có thể dùng `docker rm ports-lab-conflict` sau khi xác minh đó là container lab. Không chạy lệnh xóa khi chưa kiểm tra tên.

### 6.3. Đổi host port, giữ nguyên container port

~~~bash
docker run -d --name ports-lab-second -p 127.0.0.1:18091:80 nginx:alpine
curl -v http://127.0.0.1:18091/
docker port ports-lab-second
~~~

Hai Nginx giờ có thể cùng chạy, mỗi container vẫn lắng nghe port `80`, nhưng nhận traffic từ hai **host ports** khác nhau. Như vậy sửa lỗi không đòi hỏi thay Dockerfile hoặc thay cấu hình Nginx.

### 6.4. Thu thập bằng chứng và dọn lab

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-lab-first
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-lab-second
~~~

Sau khi chắc chắn đã xong:

~~~bash
docker stop ports-lab-first ports-lab-second
docker rm ports-lab-first ports-lab-second
~~~

Nếu có container `ports-lab-conflict` tạo dở, hãy dọn **riêng** đúng tên đó. Không xóa mọi Nginx hoặc chạy `docker system prune` trên Docker Engine dùng chung.

**Kết luận Lab A:** cổng trùng xảy ra tại bước **host port binding**. Việc hai image cùng `EXPOSE 80` hoặc hai container cùng nghe `80` trong namespace riêng **không** tạo xung đột host port nếu không publish cùng endpoint.

## 7. Lab B — Tái hiện Connection refused ở cổng container không có listener

**Mục đích:** dùng hai container trong cùng **user-defined bridge** để loại bỏ bớt biến số port publishing. Một Nginx lắng nghe `80` nhưng không lắng nghe `9999`; client gọi bằng tên DNS nội bộ.

### 7.1. Tạo mạng, chạy Nginx và thử kết nối thành công

~~~bash
docker network create --driver bridge ports-lab-net
docker run -d --name ports-lab-nginx --network ports-lab-net nginx:alpine
docker run --rm --network ports-lab-net alpine:3.21 nslookup ports-lab-nginx
docker run --rm --network ports-lab-net alpine:3.21 wget -qO- http://ports-lab-nginx:80/
~~~

Nginx ở đây **không publish host port** nhưng container Alpine cùng network vẫn có thể gọi bằng `ports-lab-nginx:80`. Khi `nslookup` thành công, bạn biết DNS có thể tìm được endpoint Nginx; khi `wget` trả HTML, bạn biết cả TCP và HTTP đã hoạt động.

### 7.2. Gọi vào cổng 9999 không được lắng nghe

~~~bash
docker run --rm --network ports-lab-net alpine:3.21 sh -c 'wget -T 3 -O - http://ports-lab-nginx:9999/ || echo "Expected: no service listening on 9999"'
~~~

Trên setup thông dụng, BusyBox `wget` sẽ báo `Connection refused` khi không có listener tại container IP:9999. Dòng `Expected...` là thông điệp của script sau khi `wget` thất bại; nó **không** tự chứng minh cụ thể errno là ECONNREFUSED. Cần xem nguyên văn stderr của `wget`. Nếu policy firewall bất thường DROP lưu lượng, có thể thấy timeout thay vì refused.

**Hãy phân biệt:** DNS tới `ports-lab-nginx` đã hoạt động, network và container vẫn tồn tại, nhưng **cổng đích sai**. Đổi port thành `80` là cách sửa hợp lý; không cần đổi DNS, thêm `-p` hoặc cấp quyền Docker cao hơn.

### 7.3. Ứng dụng chỉ bind loopback trong container

Ví dụ thứ hai dùng Python HTTP server tích hợp (chỉ dành cho lab, không dùng làm production server). Container chạy server nhưng chỉ bind loopback:

~~~bash
docker run -d --name ports-lab-loopback --network ports-lab-net python:3.13-alpine python -m http.server 8000 --bind 127.0.0.1
docker exec ports-lab-loopback python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3).status)"
~~~

Lệnh `docker exec` gọi từ **chính container server** thường nhận HTTP 200 vì nó dùng loopback **bên trong** container. Nếu server vừa khởi động, chờ nó lắng nghe và thử lại.

Nhưng từ container Alpine **khác**:

~~~bash
docker run --rm --network ports-lab-net alpine:3.21 sh -c 'wget -T 3 -O - http://ports-lab-loopback:8000/ || echo "Expected: loopback-only listener is not reachable over bridge"'
~~~

Kết nối tới `ports-lab-loopback:8000` sử dụng **bridge IP** của Python container, không phải loopback nội bộ, nên thường không kết nối được.

Chuyển thành listener trên mọi interface IPv4 của **container**:

~~~bash
docker stop ports-lab-loopback
docker rm ports-lab-loopback
docker run -d --name ports-lab-loopback --network ports-lab-net python:3.13-alpine python -m http.server 8000 --bind 0.0.0.0
docker run --rm --network ports-lab-net alpine:3.21 wget -qO- http://ports-lab-loopback:8000/
~~~

Khi server ready, client cùng bridge có thể nhận trang directory listing. Bài học: đôi khi **DNS, network và port mapping đều đúng**, nhưng ứng dụng chỉ nghe loopback nên request qua bridge vẫn bị từ chối.

**Bảo mật:** listen `0.0.0.0` trong container không phải lý do để publish ra tất cả interface host. Cần giới hạn `ports:`/`-p` và network membership theo nhu cầu; Python `http.server` là server lab không có authentication.

### 7.4. Dọn Lab B

~~~bash
docker stop ports-lab-loopback ports-lab-nginx
docker rm ports-lab-loopback ports-lab-nginx
docker network rm ports-lab-net
~~~

Chỉ xóa khi không còn container khác tham gia `ports-lab-net`. Nếu báo network có active endpoints, xem `docker network inspect ports-lab-net` thay vì cưỡng bức xóa tài nguyên không thuộc bài lab.

## 8. Lab C — HTTP response timeout khi TCP đã kết nối

**Mục đích:** tạo một HTTP service cố ý chậm trên **host loopback** để thấy curl **kết nối TCP thành công** nhưng **không đợi đủ phản hồi**. Lab này không thay firewall, không làm rớt gói của người khác và **không giả lập TCP connect timeout**.

Tạo một thư mục riêng:

~~~text
ports-timeout-lab/
├── Dockerfile
└── delay_server.py
~~~

### 8.1. HTTP server với hai endpoint

Tạo `delay_server.py`:

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(5)
        elif self.path != "/healthz":
            self.send_error(404, "Not Found")
            return

        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Client đã hết thời gian chờ và đóng socket.
            pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("Listening on 0.0.0.0:8080", flush=True)
    server.serve_forever()
~~~

`/healthz` trả ngay `ok`; `/slow` ngủ **5 giây trước khi gửi HTTP response**. `ThreadingHTTPServer` xử lý nhiều kết nối bằng threads, nên một request chậm không nhất thiết giữ toàn bộ server. Đây là code giảng dạy, không có authentication, rate limiting hoặc shutdown orchestration đầy đủ.

Tạo `Dockerfile`:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY delay_server.py /app/delay_server.py
EXPOSE 8080
CMD ["python", "-u", "/app/delay_server.py"]
~~~

Không có bước cấp quyền root bất thường, secret hoặc phụ thuộc ngoài Python stdlib. Với ứng dụng thật, cần thực hiện hardening image, cấu hình non-root, timeout phù hợp, resource limits và log tập trung.

### 8.2. Build và chạy chỉ trên loopback host

Trong thư mục `ports-timeout-lab`:

~~~bash
docker build -t ports-lab-delay:1 .
docker run -d --name ports-lab-slow -p 127.0.0.1:18096:8080 ports-lab-delay:1
docker logs --tail 20 ports-lab-slow
curl -v --connect-timeout 2 --max-time 8 http://127.0.0.1:18096/healthz
~~~

Kỳ vọng nhận HTTP 200 với `ok` khi server đã ready. Nếu port `18096` đang được sử dụng, đổi **host port** sang một cổng còn trống; không cần đổi `8080` trong Python server.

### 8.3. Gây timeout ở giai đoạn chờ response

~~~bash
curl -v --connect-timeout 2 --max-time 2 http://127.0.0.1:18096/slow
~~~

Thông thường curl báo lỗi dạng:

~~~text
curl: (28) Operation timed out after ... milliseconds with 0 bytes received
~~~

Trong output verbose, bạn có thể thấy curl **đã kết nối và gửi request**; lỗi xảy ra vì `--max-time 2` nhỏ hơn thời gian xử lý 5 giây. Đây là **request/response timeout**, không phải dấu hiệu port đang bị chiếm hay TCP SYN bị firewall DROP.

Thử lại với deadline rộng hơn:

~~~bash
curl -v --connect-timeout 2 --max-time 10 http://127.0.0.1:18096/slow
~~~

Request thường nhận HTTP 200 sau khoảng 5 giây. Không rút ra kết luận rằng “tăng timeout luôn là cách sửa tốt”: ứng dụng thật cần xác định vì sao request chậm, số worker bị giữ, khả năng quá tải và timeout của các proxy/dependency liên quan.

### 8.4. Phân tích log server và thời gian client

~~~bash
docker logs --tail 50 ports-lab-slow
curl -sS -o /dev/null -w 'tcp=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' --max-time 10 http://127.0.0.1:18096/slow
~~~

Thời gian `time_connect` có thể nhỏ, trong khi `time_starttransfer` lớn vì server chờ 5 giây. Các con số thay đổi theo môi trường và không phải cam kết hiệu năng. Khi client đã đóng kết nối do timeout, server có thể ghi log gửi response sau đó, nhưng không còn client đợi dữ liệu.

### 8.5. Dọn Lab C

~~~bash
docker stop ports-lab-slow
docker rm ports-lab-slow
~~~

Image `ports-lab-delay:1` vẫn có thể tồn tại sau khi xóa container; nếu không còn cần lab, có thể xóa **đúng image thử nghiệm** bằng `docker image rm ports-lab-delay:1` khi không còn container tham chiếu. Không dùng lệnh prune diện rộng.

**Kết luận Lab C:** hai cờ timeout của curl là công cụ giúp **phân biệt lớp lỗi**. Request đã được TCP chấp nhận nhưng server chậm thì cách xử lý tập trung vào application/HTTP deadline, không phải cố mở một host port mới.

## 9. Docker Compose: ports, expose, network và xung đột khi scale

Trong Docker Compose, mỗi service thuộc một hoặc nhiều networks. Nếu không khai báo network riêng, Compose thường tạo **user-defined network mặc định cho project**, nơi các services có thể gọi nhau bằng **service name**. Quy tắc host port vẫn giống Docker CLI: hai service trên cùng Docker host không thể đồng thời publish cùng một host endpoint theo cách thông thường.

### 9.1. Mẫu Compose self-contained với Nginx và client

Tạo một thư mục thí nghiệm riêng với file `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18097:80"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

Chạy:

~~~bash
docker compose -p ports-compose-lab config
docker compose -p ports-compose-lab up -d
docker compose -p ports-compose-lab ps
docker compose -p ports-compose-lab exec client nslookup web
docker compose -p ports-compose-lab exec client wget -qO- http://web:80/
docker compose -p ports-compose-lab port web 80
~~~

Kết quả mong đợi: từ `client`, DNS phân giải service `web` và kết nối tới `web:80` **mà không cần truy cập host port 18097**. `docker compose port web 80` cho biết published host endpoint khi service đã khởi động thành công.

Từ host có thể thử:

~~~bash
curl --connect-timeout 2 --max-time 8 http://127.0.0.1:18097/
~~~

Chỉ chạy khi port `18097` còn trống. Nếu Compose không khởi động được vì cổng trùng, hãy kiểm tra service/process đang sở hữu cổng và đổi host port cho lab này, không dừng một ứng dụng khác chỉ để làm ví dụ.

### 9.2. expose không giống ports

Nếu viết:

~~~yaml
services:
  web:
    image: nginx:alpine
    expose:
      - "80"
~~~

`expose` mô tả cổng nội bộ phục vụ giao tiếp giữa services; **không publish** cổng ra host. Trên user-defined bridge mặc định của Compose, các container cùng network có thể truy cập các port đang được app lắng nghe dù bạn **không** khai báo `expose`. Vì vậy `expose` không phải quy tắc firewall cũng không phải điều kiện để DNS service discovery hoạt động.

Khi cần client từ ngoài Docker Engine kết nối vào web, dùng `ports:` phù hợp. Khi chỉ cần `api` gọi `db` trên backend network, không cần publish database port ra host.

### 9.3. Cấu hình ports dài để đọc rõ IP, protocol và target

Ví dụ:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18097"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Đây là **biến thể thay thế** của service `web` phần 9.1, không thêm cả hai cấu hình `ports` vào cùng một service. Cú pháp dài giúp tách:

- `target`: cổng trong container.
- `published`: cổng host.
- `host_ip`: địa chỉ interface host được yêu cầu bind.
- `protocol`: `tcp` hoặc `udp`.

Không phải mọi engine/driver đều hỗ trợ mọi tùy chọn `host_ip` giống nhau; nếu backend báo unsupported, kiểm tra phiên bản/khả năng triển khai thay vì lặng lẽ bỏ ràng buộc IP và mở cổng lên `0.0.0.0`.

### 9.4. Scale nhiều replica với host port cố định

Giả sử service `web` khai báo:

~~~yaml
ports:
  - "127.0.0.1:18097:80"
~~~

Nếu yêu cầu nhiều replicas trên **cùng Docker Engine**, cả các replica đều muốn chiếm `127.0.0.1:18097` và dễ xảy ra conflict. Muốn scale, có thể dùng reverse proxy/load balancer có một published endpoint, các backend replicas chỉ kết nối qua network nội bộ; hoặc để runtime tự cấp host ports phù hợp khi mục đích cho phép.

**Không** mặc định một lệnh `docker compose up --scale web=3` sẽ hoạt động với fixed host port trên một Docker host. Cũng không dùng `container_name:` cố định cho service cần scale nhiều replicas.

### 9.5. depends_on không bảo đảm app đã sẵn sàng

Compose có thể điều phối thứ tự tạo/start container bằng `depends_on`, và ở các cấu hình phù hợp có thể kết hợp **healthcheck** với điều kiện `service_healthy`. Nhưng một process đã start chưa chắc đã bind port xong, tải schema database xong hoặc sẵn sàng xử lý request.

Ví dụ logic readiness nên kiểm tra **chức năng**:

~~~yaml
services:
  api:
    image: my-api:1
    healthcheck:
      test: ["CMD", "curl", "-f", "http://127.0.0.1:3000/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
~~~

Đây là cấu hình **minh họa**: image `my-api:1` phải tồn tại, có executable `curl` và endpoint `/healthz`. Nếu dùng image tối giản không có curl, phải cung cấp phép kiểm tra khác; không thêm curl vào production image một cách máy móc chỉ để theo mẫu.

Healthcheck có thể báo container unhealthy ngay cả khi port TCP đang mở, chẳng hạn ứng dụng chưa kết nối được database. Phân biệt **liveness**, **readiness** và độ trễ dependency giúp tránh restart vô hạn mà không giải quyết root cause.

### 9.6. Dọn Compose lab

~~~bash
docker compose -p ports-compose-lab down
~~~

Lệnh thường dọn containers/network thuộc project. Không thêm `--volumes` khi chỉ muốn dọn bài mạng: một project thật có thể chứa named volumes dữ liệu bền, và `down -v` có thể xóa dữ liệu.

## 10. Khác biệt môi trường: Linux Engine, Docker Desktop và remote daemon

Một câu trả lời đúng trên Linux host có thể cần điều chỉnh khi Docker hoạt động trong VM hoặc chạy từ xa.

| Môi trường | Vị trí network/port forwarding | Nguyên nhân nhầm phổ biến |
| --- | --- | --- |
| Docker Engine trực tiếp trên Linux | Network namespaces, bridge và firewall ở Linux host | Nhầm host port với container port; firewall forwarding/NAT |
| Docker Desktop trên Windows | Linux containers chạy qua backend Linux/VM với tích hợp Windows networking | `ss` trên Windows không phản ánh mọi trạng thái backend; `localhost` của host khác IP bridge |
| Docker Desktop trên macOS | Linux containers qua backend VM | Không thấy `docker0` trực tiếp trên macOS; không route thẳng container IP |
| Docker Engine remote qua context/SSH | Network được cấu hình tại **remote host** | Từ laptop gọi `localhost:PORT` nhưng port thực publish trên remote host |
| Docker rootless | Cơ chế port forwarding/network có thể khác Docker daemon root | Một số port thấp, quyền bind hoặc đường forwarding có giới hạn riêng |
| CI/buildx builder riêng | Network cho bước build có thể khác network của runtime container | Chẩn đoán lỗi `RUN curl` bằng cấu hình mạng runtime là sai lớp |

### 10.1. Tên host.docker.internal dùng đúng chỗ

Docker Desktop thường cung cấp `host.docker.internal` cho trường hợp **container gọi tới dịch vụ trên host**. Trên Docker Engine Linux có cấu hình phù hợp, có thể thêm mapping `host-gateway`. Nhưng đây **không** phải tên thay thế tùy ý cho service `api` trong cùng Compose network.

Ví dụ:

- Container A gọi container B: ưu tiên `http://service-b:8080` trên user-defined network.
- Container gọi ứng dụng ở host: xác định host endpoint thực và cơ chế `host.docker.internal` khi hỗ trợ.
- Host browser gọi container: ưu tiên published host port, ví dụ `http://127.0.0.1:18097`.

Không đổi mọi URL thành `host.docker.internal` chỉ vì các request ban đầu báo refused; cách đó có thể khiến lưu lượng đi vòng qua host và vô tình mở ranh giới mạng khác.

### 10.2. Cẩn trọng với --network host

Trong host network mode (khi nền tảng hỗ trợ), container chia sẻ network namespace với host theo mô hình tương ứng. Vì vậy cách dùng `-p` không có ý nghĩa như bridge port mapping, và Docker có thể bỏ qua tùy chọn publish cùng cảnh báo.

Không chuyển service từ `bridge` sang `host` chỉ để né xung đột port. Host network còn làm các listener của ứng dụng tranh chấp trực tiếp với socket host, có thể tăng phạm vi truy cập và hạn chế khả năng phân đoạn mạng.

### 10.3. IPv4, IPv6 và wildcard binding

Nếu host lắng nghe `127.0.0.1:PORT`, đó là loopback IPv4; `[::1]:PORT` là loopback IPv6. Binding `0.0.0.0:PORT` là wildcard IPv4, `[::]:PORT` thường là wildcard IPv6; tương tác dual-stack phụ thuộc hệ điều hành/socket options.

Khi `curl localhost` thất bại nhưng `curl 127.0.0.1` thành công (hoặc ngược lại), kiểm tra địa chỉ `localhost` được DNS/hosts giải thành IPv4 hay IPv6 và cổng listener đang bind giao diện nào. Có thể thử `curl -4` hoặc `curl -6` để phân biệt đường đi, nhưng **không** tắt IPv6 trên toàn host chỉ để giải quyết một port binding chưa hiểu.

### 10.4. Proxy và VPN có thể tạo timeout giả như lỗi container

Một HTTP client có proxy settings như `HTTP_PROXY`/`HTTPS_PROXY` có thể gửi request tới **proxy** thay vì kết nối trực tiếp tới service bạn nghĩ là đích. `NO_PROXY` cần cấu hình đúng cho các hostname/IP nội bộ nếu chính sách cho phép. Với VPN, subnet Docker trùng route doanh nghiệp có thể khiến gói tin đi sai đường.

Vì vậy trong log `curl -v`, hãy xem dòng cho biết **đang kết nối tới hostname/IP nào** và có dùng proxy hay không. Việc thử `--noproxy` cần tuân thủ chính sách mạng; không tắt proxy bắt buộc hay vô hiệu kiểm tra TLS một cách tùy tiện.

## 11. Firewall và NAT: từ chối khác với thả rơi

Firewall có thể quyết định cho phép, từ chối ngay hoặc thả rơi gói tin. Từ góc nhìn TCP client:

| Hành động trên đường mạng | Tín hiệu thường gặp | Ý nghĩa thực hành |
| --- | --- | --- |
| Không có listener, kernel trả TCP RST | `Connection refused` | Đã tới đích/đường phản hồi phù hợp, nhưng không có socket nhận |
| Firewall dùng `REJECT` (có phản hồi tương ứng) | Refused hoặc network error nhanh | Có chính sách từ chối, không nhất thiết app không chạy |
| Firewall dùng `DROP` | Connect timeout | Gói không được phản hồi trong deadline |
| Network path sai/route mất | Timeout, unreachable hoặc lỗi khác | Không kết luận từ một lỗi duy nhất |
| Proxy nhận request nhưng upstream lỗi | `502`/`504`/reset | Cần xem log proxy và backend |

### 11.1. Docker có thể thay đổi firewall forwarding rules

Trên Linux, Docker Engine thường cấu hình rules cho NAT/forwarding khi publish ports. Một số quy tắc firewall ở host có thể xử lý packet ở các chains/hook khác đường mà bạn dự đoán. Đối với Docker dùng iptables backend, tài liệu Docker thường nhắc đến chain `DOCKER-USER` cho chính sách lọc do người quản trị đặt trước một số rules forwarding. Với nftables backend hoặc môi trường khác, cách triển khai có thể thay đổi.

**Không chỉnh iptables/nftables trong bài lab này.** Với sự cố production, kiểm tra quy tắc từ người có quyền quản trị và ghi lại thay đổi. Tắt toàn bộ firewall hoặc thêm `--privileged` là cách sửa nguy hiểm, có thể làm dịch vụ lộ ra mạng khác mà không giải quyết nguyên nhân cấu hình.

### 11.2. Máy host, reverse proxy và load balancer có thể có nhiều cổng

Ví dụ:

~~~text
Internet client -> LB:443 -> reverse proxy:8443 -> container api:3000
~~~

Có thể phát sinh lỗi ở **một trong ba hop**. Nếu browser báo `504 Gateway Timeout`, có thể LB đã nối TCP tới proxy nhưng proxy không nhận được response từ API, hoặc chính LB hết giờ. Cần đối chiếu timestamp, request ID, upstream address và timeout của từng hop.

Đừng chỉ tăng cổng hoặc đổi `-p` khi lỗi nằm ở backend worker, DNS upstream hoặc truy vấn database. Hãy kiểm tra **đường gọi client thực sự dùng**, thay vì suy luận từ container IP trong `docker inspect`.

### 11.3. TCP và UDP không có cùng kiểu báo lỗi

`docker run -p 18090:80` mặc định publish **TCP**. Khi ứng dụng dùng UDP, phải chỉ định giao thức phù hợp, ví dụ:

~~~bash
docker run -p 127.0.0.1:15353:53/udp SOME_DNS_IMAGE
~~~

Đây là cú pháp minh họa, **không chạy được** nếu chưa thay `SOME_DNS_IMAGE` bằng image DNS server hợp lệ. UDP **không có TCP three-way handshake**, nên không thể dùng `Connection refused`/`SYN timeout` theo cùng nghĩa với TCP để chẩn đoán mọi gói UDP.

Lúc phân tích một dịch vụ UDP (DNS, metrics, game traffic), hãy kiểm tra protocol đúng trong `docker ps`/`docker inspect`, công cụ test UDP, packet capture và ICMP response nếu được phép. Một host port UDP có thể cùng số với TCP port mà không phải luôn xung đột, vì protocol là một phần của socket binding.

## 12. Bằng chứng cần thu thập trước khi sửa cấu hình

Trong vận hành, người điều tra nên ghi lại tối thiểu: **client ở đâu**, **endpoint nào được gọi**, **thời điểm lỗi**, **thông báo gốc**, **Docker Engine/context**, **container image và trạng thái**, **port mapping**, **network**, và **log ứng dụng/proxy**. Chỉ với những thông tin này, phần lớn lỗi có thể được khoanh vùng đúng lớp.

### 12.1. Bộ lệnh kiểm tra nhanh cho Docker CLI

Các lệnh sau dùng tên `APP_CONTAINER` và `APP_NETWORK` làm mẫu; **thay bằng tên thật**, không chạy nguyên giá trị đó:

~~~bash
docker context ls
docker ps -a
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}' APP_CONTAINER
docker inspect --format '{{json .HostConfig.PortBindings}}' APP_CONTAINER
docker inspect --format '{{json .NetworkSettings.Ports}}' APP_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' APP_CONTAINER
docker port APP_CONTAINER
docker network inspect APP_NETWORK
docker logs --timestamps --tail 100 APP_CONTAINER
~~~

Mỗi lệnh trả lời câu hỏi khác nhau:

- `docker ps -a`: container có tồn tại và đang Running/Exited/Restarting không?
- `State.Error`/`ExitCode`: container có bị lỗi setup, ứng dụng có thoát ngay không?
- `PortBindings`: lệnh chạy yêu cầu bind host IP:port nào?
- `NetworkSettings.Ports` và `docker port`: mapping nào được Docker gán trên container đang tồn tại?
- `NetworkSettings.Networks`: endpoint/container thuộc network nào, có DNS aliases nào?
- `docker network inspect`: network, gateway, subnet và thành viên có phù hợp không?
- `docker logs`: app có lỗi startup, listener, dependency hoặc shutdown không?

Container **không còn tồn tại** thì `inspect`/`logs` theo tên cũ không hoạt động; nếu cần điều tra, đừng vội dùng `--rm` hoặc `docker compose down` trước khi thu thập trạng thái.

### 12.2. Phân biệt curl exit codes và HTTP status

`curl` thường dùng các exit codes sau; mã còn có thể bị ảnh hưởng bởi cách gọi, TLS backend, proxy và lỗi khác:

| Curl exit code | Nhóm lỗi thường gặp | Đọc thêm |
| --- | --- | --- |
| `6` | Không phân giải được hostname | DNS/network/service name |
| `7` | Không kết nối được tới host | Refused hoặc connect failure; xem stderr |
| `28` | Timeout | Dựa vào verbose/timing để biết connect hay response |
| `35` | Lỗi SSL/TLS connect | Handshake/protocol/proxy |
| `60` | Không xác minh được certificate | CA trust/SAN/chain |
| `0` | Lệnh curl thành công theo tiêu chí của curl | **Chưa chắc** HTTP status là 2xx nếu không dùng `--fail` |

Một HTTP response `404` **không mặc định làm curl trả exit code khác 0**. Khi cần kiểm tra request thành công ở tầng HTTP, thêm `--fail` hoặc xác minh `HTTP status` được in ra. Ví dụ:

~~~bash
curl -fsS --connect-timeout 2 --max-time 8 http://127.0.0.1:18090/
~~~

Trong CI, ghi cả exit code và HTTP status, đồng thời tránh làm rơi mất lỗi thật khi pipe stdout qua công cụ khác. Với Bash, `set -o pipefail` có thể hữu ích trong shell script đã được kiểm thử; PowerShell sử dụng cơ chế kiểm tra exit code khác.

### 12.3. Xem socket đang LISTEN trong môi trường đúng

Trên Linux host:

~~~bash
ss -lnt
ss -lnu
~~~

`-t` lọc TCP, `-u` lọc UDP, `-l` là socket đang listen/nhận, `-n` tránh phân giải tên. Để biết process PID có thể cần `-p` và quyền cao hơn. Nhưng trong nhiều Docker Desktop/VM hoặc network NAT setups, `ss` của host chính không phản ánh đầy đủ những mapping thuộc Docker daemon backend.

Trong container, công cụ `ss`/`netstat` có thể không được cài. Không dùng kết quả lệnh “command not found” làm bằng chứng app không có listener; hãy đọc log ứng dụng hoặc thử trực tiếp từ client trên cùng network.

### 12.4. Resource pressure cũng tạo ra timeout

Port mở và DNS hợp lệ chưa đủ để HTTP luôn trả lời đúng hạn. Container có thể bị CPU throttling, thiếu RAM, OOM killed, cạn file descriptors hoặc connection pool; database phụ thuộc có thể quá tải.

~~~bash
docker stats --no-stream
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' APP_CONTAINER
docker logs --timestamps --tail 200 APP_CONTAINER
~~~

Các lệnh này không tự chỉ ra chính xác nguyên nhân nhưng giúp loại trừ một số giả thuyết. Nếu `OOMKilled=true`, container có thể thoát và client thấy refused sau đó. Nếu CPU bị giới hạn mạnh, TCP có thể vẫn connect được nhưng HTTP xử lý lâu dẫn tới response timeout.

Đừng chỉ tăng `--memory` hoặc `--cpus` khi chưa biết workload, mức tài nguyên thực và log sự cố. Tăng giới hạn có thể cần nhưng phải kèm đo lường, load testing và cấu hình timeout có chủ đích.

### 12.5. Packet capture là lựa chọn cuối theo quyền

Khi vẫn chưa phân biệt được firewall DROP, RST, routing hay proxy, người có quyền quản trị có thể dùng packet capture/tracing trên **đúng interface và node** để xem SYN, SYN-ACK, RST, retransmissions và handshake TLS. Việc capture có thể ghi thông tin nội bộ, IP, token hoặc dữ liệu ứng dụng nếu không mã hóa; phải có phạm vi, bộ lọc và chính sách lưu/đọc/xóa bằng chứng.

Không yêu cầu mọi developer chạy container `--privileged`, tắt firewall hoặc bắt toàn bộ lưu lượng production để làm bài tập. Phần lớn tình huống có thể chẩn đoán trước bằng `docker inspect`, logs, DNS lookup và request có timeout rõ ràng.

## 13. Bảng chẩn đoán nhanh: biểu hiện → lớp lỗi → cách khắc phục

| Biểu hiện | Vị trí nghi ngờ | Kiểm tra đầu tiên | Hướng sửa an toàn |
| --- | --- | --- | --- |
| `port is already allocated` lúc `docker run` | Host port binding | `docker ps --format`, `ss`/`lsof` hoặc PowerShell sockets | Đổi host port hoặc điều phối service sở hữu |
| `bind: address already in use` trong app log | Listener **bên trong container** hoặc host network | App listen config, các process trong cùng namespace | Sửa listener/port hoặc tiến trình trùng |
| `Connection refused` từ host | Không có endpoint/listener ở host:port, reject | `docker port`, trạng thái container, host IP | Publish đúng port, start app đúng |
| `Connection refused` từ container khác | App không listen container port, sai bind IP hoặc reject | DNS, container IP:port, app logs | Bind phù hợp, dùng service name và cổng nội bộ |
| `Connection timed out` | Route/firewall DROP/network | DNS đã phân giải chưa, route/proxy, logs | Sửa đường mạng/chính sách theo quyền |
| `Operation timed out` sau khi `Connected to` | TLS/HTTP response/transfer | Curl verbose/timing, app/proxy logs | Phân tích upstream/resource/timeout |
| `Could not resolve host` | DNS | `nslookup` trên cùng network | Sửa service name, aliases, network attachment |
| `SSL certificate problem` | TLS trust/hostname/chain | SAN, CA, hostname, SNI, proxy | Cài CA hợp lệ, sửa certificate; không dùng `-k` |
| `HTTP 404` | HTTP route hoặc resource | URL path, reverse proxy, app logs | Sửa route/resource, không đổi host port khi TCP đã OK |
| `HTTP 401/403` | Authentication/authorization | Token, identity, ACL, logs không chứa secret | Cấp quyền đúng; không mở toàn bộ network |
| `HTTP 502` | Gateway → upstream | Proxy/backend logs, upstream DNS:port | Sửa backend/upstream connection |
| `HTTP 504` | Gateway chờ upstream quá lâu | Timeout chain, app query/resource | Xác định chậm ở hop nào, sửa bottleneck |
| `port is already allocated` khi scale Compose | Fixed host port cho nhiều replicas | Compose `ports` và số replicas | Reverse proxy/định tuyến hoặc host port phù hợp |
| Host truy cập được nhưng container khác lỗi | Namespace, DNS hoặc app bind | Network membership và URL container → container | Dùng service name/container port, bind đúng |
| Container truy cập được nhưng host lỗi | Chưa publish hoặc publish sai host IP | `docker port`/`inspect` và firewall | Publish rõ IP:host port khi cần |
| Chỉ Docker Desktop/CI lỗi | Backend VM/remote Engine/proxy | `docker context ls`, `docker info`, đường request | Sửa cấu hình ở đúng Engine/builder |
| IPv4 chạy nhưng localhost lỗi bất thường | IPv4/IPv6 mismatch | `curl -4`/`curl -6`, socket listener | Cấu hình bind/DNS đúng address family |
| App restart loop, request lúc được lúc không | Crash, OOM, health/restart policy | `docker ps -a`, `OOMKilled`, logs | Sửa startup, dependency, resource |

## 14. Các tình huống vận hành cần quyết định đúng

### 14.1. Hai service development đều muốn dùng 3000 trên host

**Hiện trạng:** một frontend đang publish `127.0.0.1:3000:3000`, một backend khác cũng cần container port `3000`.

**Hướng xử lý:** giữ cổng nội bộ của mỗi service, đổi host port của một dịch vụ:

~~~yaml
services:
  frontend:
    image: frontend-image:dev
    ports:
      - "127.0.0.1:3000:3000"
  backend:
    image: backend-image:dev
    ports:
      - "127.0.0.1:3001:3000"
~~~

Đây là ví dụ **cấu hình**: hai image cần được build/cung cấp trước. Backend chạy trong container vẫn nghe `3000`, còn host dùng `3001`. Nếu frontend container gọi backend trên cùng Compose network, nó dùng `http://backend:3000`, không gọi `localhost:3001`.

Không ép hai host ports cùng số chỉ để giống tài liệu phát triển; cổng public chỉ cần thống nhất tại reverse proxy hoặc cấu hình môi trường bên ngoài.

### 14.2. Database container healthy nhưng ứng dụng báo refused

**Hiện trạng:** database `db` chạy, Docker `ps` ghi Running, application `api` báo refused khi gọi `localhost:5432`.

**Phân tích:** `localhost` trong `api` trỏ về `api`, không phải `db`. Kiểm tra hai service có cùng Docker network hay không, DNS name `db` và cấu hình port database. Đổi connection string thành `db:5432` trong môi trường phù hợp, sau đó xác minh database sẵn sàng accept connection và có authentication đúng.

Không thêm `-p 5432:5432` chỉ để API cùng network truy cập DB. Làm vậy có thể công bố database ra host/LAN mà không giải quyết lỗi dùng sai localhost.

### 14.3. Reverse proxy trả 504 sau một lần deploy

**Hiện trạng:** container reverse proxy nghe `443`, DNS OK, TCP tới proxy OK nhưng một API endpoint bị `504 Gateway Timeout`.

**Phân tích:** cần xem proxy upstream address, request ID, backend logs, timeout settings và độ trễ truy vấn dữ liệu. Nếu proxy chờ `api:3000` nhưng API mới đổi cổng thành `8080`, có thể có connect failure/refused dẫn tới 502/504 tùy proxy. Nếu backend vẫn ở cổng đúng nhưng xử lý 90 giây trong khi proxy timeout 30 giây, đó là vấn đề xử lý hoặc timeout policy.

**Hướng xử lý:** đồng bộ upstream destination với service config, đo thời gian backend, đặt timeout có lý do và kiểm thử tải. Không kết luận `443` “bị chặn” vì browser nhận 504 — proxy đã trả được HTTP response.

### 14.4. Docker Desktop gọi localhost được nhưng đồng đội ở LAN không vào

**Hiện trạng:** container publish `127.0.0.1:18090:80`; browser cùng máy gọi thành công, máy khác trong mạng gọi `HOST_IP:18090` thất bại.

**Phân tích:** cấu hình loopback-only là **chủ đích giới hạn truy cập**, không phải sự cố nếu service chỉ dùng local. Nếu yêu cầu công bố tới LAN, cần thiết kế host bind, firewall, TLS/authentication, allowlist và kiểm tra proxy/VPN; không chỉ bỏ phần `127.0.0.1:` mà quên đánh giá rủi ro.

**Hướng xử lý:** xác định nhu cầu mạng thật, publish trên interface được cấp phép, kiểm tra đường truy cập từ đúng client và ghi rõ chính sách. Với API quản trị hoặc database, ưu tiên reverse proxy hoặc VPN được bảo vệ thay vì mở trực tiếp tất cả interface.

### 14.5. Buildx RUN curl timeout nhưng docker run lại kết nối được

**Hiện trạng:** lệnh `RUN curl` trong Dockerfile không kết nối được package registry, trong khi container runtime trên user-defined bridge vẫn truy cập API bình thường.

**Phân tích:** BuildKit builder có thể dùng driver/network/proxy/CA trust **khác** runtime container. Đây là **lỗi trong môi trường build**, không được giải quyết bằng việc nối container runtime vào mạng mới.

**Hướng xử lý:** kiểm tra `docker buildx ls`, cấu hình builder, proxy/no_proxy, DNS, CA và chính sách egress CI. Khi cần credential, sử dụng BuildKit secret/SSH mount thay vì `ARG` chứa token và tránh in secret vào build log.

### 14.6. Kết nối chập chờn khi container bị thay mới

**Hiện trạng:** service name vẫn `api`, nhưng một số requests tới API thất bại ngay lúc `docker compose up -d` thay container.

**Phân tích:** DNS có thể trỏ tới endpoint mới, trong khi các kết nối cũ bị đóng; ứng dụng có thể cache IP lâu hơn đời container, không retry hoặc bắt đầu phục vụ trước khi ready. Một số request sẽ thấy refused, reset hoặc timeout tùy thời điểm.

**Hướng xử lý:** dùng service name, readiness/healthcheck, dừng mềm, thời gian chờ phù hợp, retries có backoff/jitter cho thao tác idempotent và connection pool xử lý reconnect. Không hard-code IP container và không coi restart policy là thay thế cho quản lý readiness.

## 15. Bảo mật khi sửa lỗi kết nối

Một thao tác “làm cho kết nối chạy” có thể mở thêm rủi ro. Cần giữ nguyên tắc quyền tối thiểu:

- **Không** đổi `127.0.0.1:HOSTPORT:CONTAINERPORT` thành `HOSTPORT:CONTAINERPORT` trên production nếu chưa kiểm tra bề mặt công khai và firewall.
- **Không** dùng `--network host` hoặc `--privileged` để bỏ qua một lỗi bind/DNS chưa hiểu.
- **Không** publish database, Redis, admin API hoặc debug port chỉ để một container khác dùng được chúng; ưu tiên user-defined network và service discovery.
- **Không** tắt TLS verification, proxy security hoặc firewall chỉ để làm curl thành công.
- **Không** paste token, cookie, Authorization header hoặc URL chứa mật khẩu vào ticket/log chẩn đoán. Dùng request IDs và log đã che dữ liệu.
- **Không** tùy tiện chạy network sniffers/container debug có đặc quyền trên host production. Yêu cầu quyền và phạm vi kiểm tra rõ ràng.
- **Có** thu thập lỗi gốc, trạng thái/container logs, publish mapping, cấu hình app bind và đường đi request trước khi sửa.
- **Có** kiểm tra lại từ cả bên trong network lẫn client cần truy cập bên ngoài, vì một phép thử localhost thành công không xác minh được chính sách LAN/Internet.

Một ứng dụng lắng nghe `0.0.0.0` **bên trong** container có thể là cần thiết, nhưng phải kết hợp network segmentation, host binding, authentication và TLS theo mục đích. Một service không publish port ra host vẫn có thể bị container khác **cùng bridge** truy cập; đừng coi `EXPOSE` hoặc việc thiếu `ports:` là firewall.

## 16. Bài thực hành tổng hợp

### Bài A — Phân tích host port conflict

1. Dùng `docker ps` và công cụ socket của host để xác định port `18090` có đang được dùng hay không.
2. Tạo Nginx `ports-lab-first` với publish `127.0.0.1:18090:80`.
3. Thử tạo `ports-lab-conflict` với cùng host binding. Ghi lại **nguyên văn** lỗi và xác nhận container nào thực sự Running.
4. Tạo Nginx khác với host port `18091` nhưng vẫn container port `80`. Vì sao lần này không có conflict?
5. Đối chiếu `HostConfig.PortBindings` và `NetworkSettings.Ports`.
6. Dọn đúng các container lab đã tạo; giải thích vì sao không dùng `docker system prune`.

**Câu hỏi cần trả lời:** tại sao một process trên host có thể gây xung đột ngay cả khi `docker ps` không liệt kê container publish port đó? Khi nào `127.0.0.1:18090` và `0.0.0.0:18090` có thể xung đột?

### Bài B — Chẩn đoán Connection refused

1. Tạo mạng `ports-lab-net` và Nginx không publish host port như phần 7.
2. Dùng `nslookup` từ Alpine để chứng minh tên `ports-lab-nginx` phân giải được.
3. Thử `http://ports-lab-nginx:80/` và `http://ports-lab-nginx:9999/`. Ghi nhận lỗi khác nhau.
4. Chạy Python HTTP server bind `127.0.0.1:8000` trong container. So sánh request từ **chính container đó** với request từ **container khác**.
5. Chuyển server sang bind `0.0.0.0:8000`; kiểm tra lại.
6. Giải thích vì sao thêm `-p` không phải cách sửa cốt lõi khi hai container cùng bridge nhưng app chỉ bind loopback.

**Câu hỏi cần trả lời:** `Connection refused` có tự chứng minh client đã kết nối tới đúng ứng dụng không? Nếu firewall dùng REJECT, tại sao cũng có thể thấy lỗi bị từ chối?

### Bài C — Phân biệt hai loại timeout

1. Tạo `delay_server.py` và Dockerfile như phần 8.
2. Chạy `/healthz` với `--connect-timeout 2 --max-time 8` để kiểm tra TCP và HTTP đều hoạt động.
3. Chạy `/slow` với `--max-time 2`; ghi nhận thông báo, exit code và dòng `Connected to` trong curl verbose.
4. Chạy lại `/slow` với `--max-time 10`; so sánh `time_connect`, `time_starttransfer` và `time_total`.
5. Nêu vì sao đây **không** phải TCP connect timeout, dù curl dùng cùng từ `timed out`.
6. Đề xuất cách chẩn đoán khi một proxy HTTP trả `504` cho backend này.

**Câu hỏi cần trả lời:** nếu client nhận response timeout, tăng timeout lên 60 giây có thể giúp trong tình huống nào, và có nguy cơ che giấu lỗi nào?

### Bài D — Docker Compose service discovery

1. Tạo `compose.yaml` ở phần 9 với `web` và `client`.
2. Dùng `docker compose config` kiểm tra published host port và service names.
3. Dùng `docker compose exec client` để gọi `http://web:80/` không đi qua host port.
4. Kiểm tra `docker compose port web 80` và từ host gọi `http://127.0.0.1:18097/`.
5. Mô tả điều gì xảy ra nếu nhiều replicas cùng khai báo host port `18097`.
6. Giải thích vì sao `expose: ["80"]` không thay thế `ports:` để host browser truy cập.

**Câu hỏi cần trả lời:** service name có thay đổi khi container được recreate không? Vì sao client vẫn cần retry/reconnect dù DNS service name đúng?

### Bài E — Quy trình ứng phó sự cố trên môi trường thực tế

Giả sử một service triển khai bằng Docker Compose có các dấu hiệu:

~~~text
frontend: GET http://api:3000/orders -> Connection refused
api logs: Listening on 127.0.0.1:3000
docker compose ps: api = running
~~~

Hãy trình bày **thứ tự**:

1. Xác minh frontend và API cùng network, tên `api` phân giải ra endpoint nào.
2. Xem cấu hình listen address và chứng minh vì sao chỉ `127.0.0.1` làm frontend không kết nối được.
3. Sửa API bind `0.0.0.0:3000` theo cách an toàn, không publish API port ra host nếu không cần.
4. Đánh giá readiness/healthcheck và retries khi API được recreate.
5. Đề xuất ba phép kiểm tra sau sửa: DNS từ frontend, TCP/HTTP nội bộ và chức năng endpoint có xác thực.

Tiếp theo, phân tích tình huống **khác**:

~~~text
browser -> https://app.example.com/report -> 504 Gateway Timeout
proxy logs: upstream response timeout
api logs: report query took 75 seconds
proxy response deadline: 30 seconds
~~~

Chỉ ra tại sao đây **không** phải host port conflict, và lập phương án xác định bottleneck ở API/database, timeout phù hợp và phương án chạy tác vụ lâu theo kiểu async/job nếu nghiệp vụ cho phép.

### Bài F — Kiểm tra bảo mật khi sửa port

Với service PostgreSQL chỉ được API nội bộ truy cập, nhận xét các cấu hình:

~~~yaml
# A: Công bố trên mọi interface của host
ports:
  - "5432:5432"
~~~

~~~yaml
# B: Công bố trên loopback host
ports:
  - "127.0.0.1:5432:5432"
~~~

~~~yaml
# C: Không publish; cùng backend network với API
networks:
  - backend
~~~

Đây là **ba đoạn cấu hình thay thế**, không phải file Compose hoàn chỉnh để chạy nguyên. Với yêu cầu “chỉ API cùng Docker network truy cập database”, C thường là lựa chọn phù hợp nhất; vẫn cần authentication, quyền dữ liệu và các chính sách mạng cần thiết. A có thể khiến PostgreSQL lộ trên các host interfaces; B giới hạn host-local nhưng **vẫn không phải điều kiện** cho kết nối API cùng bridge.

### Tiêu chí hoàn thành

Bài thực hành đạt khi bạn:

- Phân biệt được lỗi **không bind được host port** và lỗi **client không mở TCP connection**.
- Dùng `docker ps`, `docker port`, `docker inspect` và log để xác nhận cấu hình thay vì đoán theo `EXPOSE`.
- Chứng minh được `Connection refused` khi gọi cổng không có listener và khi app chỉ bind loopback.
- Chứng minh được **HTTP response timeout** sau khi TCP đã kết nối và nêu vì sao nó khác TCP connect timeout.
- Chọn đúng URL để kết nối **host → container**, **container → container** và **container → host**.
- Đọc được Compose `ports`/`expose`, phân tích vấn đề khi scale với host port cố định.
- Sửa lỗi mà không tự động mở database/admin port ra LAN, tắt firewall hoặc vô hiệu TLS verification.

## 17. Checklist chẩn đoán nhanh trước khi mở ticket

Khi báo cáo một lỗi ports/connectivity, hãy ghi những thông tin **không nhạy cảm** sau:

1. **Nguồn gọi:** host local, container/service nào, CI runner, remote host, browser hay proxy.
2. **Đích:** hostname/IP, protocol TCP/UDP, scheme HTTP/HTTPS, host port hay container port.
3. **Triệu chứng nguyên văn:** bind failure, DNS error, refused, reset, timeout giai đoạn nào, TLS error hoặc HTTP status.
4. **Thời điểm và phạm vi:** mới deploy, chỉ một node/architecture, xảy ra ngẫu nhiên hay luôn luôn.
5. **Docker Engine/context:** local/Desktop/remote, network mode, Compose project.
6. **Container:** image tag/digest, trạng thái, exit code, restart/OOM status, ứng dụng bind địa chỉ nào.
7. **Port và network:** `PortBindings`, `NetworkSettings.Ports`, DNS aliases, network membership.
8. **Kết quả test tối thiểu:** DNS, TCP/HTTP, `curl -v` có timeout phù hợp từ đúng client, log và request ID đã được che token.
9. **Những gì đã thử:** cổng nào đổi, container nào recreate, cấu hình nào thay; không che giấu thao tác đã thực hiện.
10. **Mức tác động và yêu cầu bảo mật:** service cần truy cập từ đâu, ai có quyền, có database/admin endpoint hay dữ liệu khách hàng không.

Trên production, ưu tiên hành động **chỉ đọc và có thể quan sát** trước. Một lần `docker rm`, `docker compose down -v` hoặc sửa iptables không có kế hoạch có thể khiến điều tra khó hơn và làm ảnh hưởng dữ liệu; không dùng các lệnh đó như bước đầu chẩn đoán một HTTP timeout.

## 18. Tóm tắt bản chất ba nhóm lỗi

| Câu hỏi | Cổng trùng | Connection refused | Timeout |
| --- | --- | --- | --- |
| Xảy ra khi nào? | Thường lúc **bind/listen/publish** | Khi **client kết nối TCP** | Khi một giai đoạn vượt deadline |
| Dấu hiệu tiêu biểu | `port is already allocated` | `ECONNREFUSED` | `ETIMEDOUT`, curl 28, HTTP 504 |
| Vị trí ưu tiên xem | Host IP:port, process/Docker mappings | Địa chỉ/cổng đích, listener, reject | DNS/route/firewall hoặc ứng dụng/proxy theo giai đoạn |
| Kiểm tra nhanh | `docker ps`, `ss`/PowerShell sockets | `docker inspect`, logs, TCP probe | `curl -v`, timing, proxy/app logs |
| Giải pháp thường gặp | Đổi host port hoặc điều phối listener | Sửa bind, startup, port, network name | Sửa route/policy hoặc latency/deadline/resource |
| Điều **không** nên làm | Kill process không rõ chủ | Mở tất cả ports khi chưa rõ | Tăng timeout vô hạn hoặc tắt firewall |

**Ghi nhớ:** Docker quản lý nhiều lớp mạng, nhưng một kết nối thất bại chỉ ra **một điểm lỗi trong chuỗi**. Chẩn đoán hiệu quả là tìm được điểm đó bằng dữ liệu: **container có chạy không → publish đúng không → DNS đúng không → TCP có connect được không → TLS/HTTP có trả lời đúng hạn không**. Đây là cách ổn định nhất để xử lý lỗi trong phát triển, kiểm thử, Docker Compose và triển khai dịch vụ thực tế.

### Tài liệu tham khảo chính thức

- [Docker: Networking overview](https://docs.docker.com/engine/network/)
- [Docker: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Publishing container ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/)
- [Docker: Port publishing and firewall behavior](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker container port](https://docs.docker.com/reference/cli/docker/container/port/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker Compose: Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose file: services, ports, expose, healthcheck](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose CLI: docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Desktop: Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker: BuildKit configuration](https://docs.docker.com/build/buildkit/configure/)
- [curl: Connection timeout and transfer timeout](https://everything.curl.dev/usingcurl/timeouts.html)
- [curl: Exit codes](https://everything.curl.dev/cmdline/exitcode.html)





