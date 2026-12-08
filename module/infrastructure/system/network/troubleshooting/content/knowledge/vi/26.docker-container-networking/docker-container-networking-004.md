# Khoanh vùng DNS nội bộ và phân giải tên dịch vụ giữa container

Một container chạy API báo lỗi `getaddrinfo ENOTFOUND catalog` hoặc `Name or service not known` khi gọi `http://catalog:8080`. Trên host, `curl http://localhost:18080` lại thành công. Người vận hành vội sửa DNS của hệ điều hành, thêm bản ghi công khai cho `catalog` hoặc mở port trên firewall. Nhưng nguyên nhân có thể chỉ là **hai container không cùng Docker network**, client đang dùng sai service name hoặc ứng dụng đang thử `localhost` thay vì tên dịch vụ được công bố trên mạng container.

Docker cung cấp cơ chế khám phá tên trong phạm vi **network namespace và mạng Docker mà container tham gia**. Trên nhiều mạng do người dùng tạo, container sử dụng **embedded DNS resolver** của Docker (thường thấy `127.0.0.11` bên trong `/etc/resolv.conf`) để phân giải container/service names và aliases. Cơ chế này không đồng nghĩa host DNS, không tự xuất hiện trên mọi loại network, và cũng **không chứng minh TCP/TLS/HTTP hoạt động** chỉ vì một tên trả về IP.

Bài thuộc chương **Docker và container** của mô-đun **NETWORK_TROUBLESHOOTING**. Chúng ta rèn quy trình xác định triệu chứng và phạm vi, kiểm tra DNS, IP, routing, TCP, TLS và HTTP bằng công cụ/log/packet capture, khoanh vùng đúng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **Docker embedded DNS**, DNS upstream của host, DNS công khai và phân giải tên trong từng network namespace.
2. Giải thích khác biệt giữa **user-defined bridge**, **default bridge**, **host**, **none**, Docker Compose networks, overlay và các driver khác.
3. Xác định hostname dịch vụ, Compose **service name**, network alias, container name, hostname và ý nghĩa/giới hạn của từng tên.
4. Đọc `/etc/resolv.conf`, `/etc/hosts`, `/etc/nsswitch.conf` (khi có) và chọn đúng `getent`, `nslookup`, `dig` để kiểm chứng.
5. Kiểm tra membership/alias của cả **container nguồn và đích** qua `docker inspect` và `docker network inspect` mà không làm lộ secrets.
6. Tách lỗi **không phân giải tên** khỏi **không route đến IP**, **TCP connection refused/timeout**, **TLS SNI/certificate** và **HTTP/gRPC status**.
7. Hiểu tại sao `localhost` trong container thường **không phải container khác hoặc Docker host**.
8. Chẩn đoán multi-network, Docker Compose project prefix, DNS cache, nhiều A/AAAA, startup race, IPv6 và Docker Desktop.
9. Thực hành một lab Docker Compose có giới hạn, không cần publish host ports và có thể dọn đúng phạm vi.
10. Lập biên bản sự cố DNS container, đề xuất thay đổi hẹp, kiểm tra trước/sau và rollback.

Các tên như `catalog`, `api`, `db`, `catalog-internal` và các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` trong bài mang tính minh họa. Các ví dụ gọi `docker compose up` hoặc `docker run` chỉ dành cho **lab được cấp quyền**, không chạy tự động trên hạ tầng production dùng chung.

## 2. Kiến trúc: DNS trả lời trong phạm vi nào?

### 2.1. Network namespace quyết định điểm nhìn

Một container điển hình có network namespace riêng với các interface, IP, route, loopback và socket namespace. Khi ứng dụng trong container gọi resolver, nó không tự dùng kết quả DNS cache của shell trên host, cũng không nhất thiết thấy hostname mà container ở network khác đăng ký.

~~~mermaid
flowchart LR
    subgraph H["Docker host"]
      subgraph N["User-defined network app_net"]
        API["Container api\nIP riêng"]
        CAT["Container catalog\nIP riêng"]
      end
      DNS["Docker embedded DNS\nthường 127.0.0.11 trong container"]
      UP["Upstream DNS\nexternal names"]
    end
    API -->|"Tra tên catalog"| DNS
    DNS -->|"IP của catalog trong app_net"| API
    API -->|"TCP tới IP:8080"| CAT
    DNS -->|"Query tên ngoài nếu cần"| UP
~~~

Đây là sơ đồ logic. `127.0.0.11` là địa chỉ resolver **nhìn từ namespace container**, không phải một DNS server được công bố công khai trên host hay tên tùy ý có thể dùng từ mọi network. Địa chỉ IP và network ID thực thay đổi giữa các lần tạo container/network.

**Hai câu hỏi phải tách riêng:**

- **Tên trả về địa chỉ gì?** Do resolver, Docker network membership, alias và policy quyết định.
- **Kết nối tới IP/cổng đó có thành công không?** Do IP/route/firewall/listener/ứng dụng, không chỉ DNS.

### 2.2. Tên nội bộ Docker không phải bản ghi DNS public

Ví dụ `catalog` resolve trong container `api` thuộc một network Docker. Không nên thêm bản ghi `catalog` lên DNS public để sửa sự cố nội bộ. Host shell, một container ở network khác và máy khách Internet có thể không biết tên đó. Nếu có external resolver cũng trả `catalog`, cần biết câu trả lời đến từ hệ nào, không đồng nhất với service discovery của Docker.

### 2.3. DNS source, destination và network scope

Một tên có thể được resolve khác nhau từ ba nơi:

| Nơi gọi | Resolver/network context | Điều có thể thấy |
| --- | --- | --- |
| Container `api` thuộc `app_net` | Namespace + Docker embedded DNS | Service/alias trên network chung, cộng tên ngoài qua forwarding |
| Container `worker` chỉ thuộc `jobs_net` | Namespace + embedded DNS trên network khác | Không tự thấy `catalog` chỉ thuộc `app_net` |
| Docker host | Resolver của hệ điều hành host | Không mặc định resolve các service names của Compose |
| Browser ngoài Docker | Resolver theo hệ người dùng/DoH | Chỉ tên được công bố qua DNS tương ứng |
| Container ở network `host` | Network namespace host (tùy nền tảng) | Hành vi DNS theo chế độ host, không giả định embedded DNS riêng |

Vì vậy câu hỏi quan trọng nhất không phải “DNS server Docker sống không?” mà là **“ứng dụng nào, trong container nào, trên network nào, đang hỏi tên nào, tại thời điểm nào?”**

## 3. Các network modes làm thay đổi hành vi DNS

| Mode/driver | Đặc điểm thường gặp | Ngụ ý với service-name DNS |
| --- | --- | --- |
| **User-defined bridge** | Containers có interface/IP trên cùng bridge logic; Docker cung cấp embedded DNS | Có thể resolve container names/aliases của network chung |
| **Default bridge** (network tên `bridge`) | Network mặc định cũ cho container không chỉ định network | Không giả định tự resolve tên container khác như user-defined bridge; legacy links là cơ chế khác |
| **Docker Compose default network** | Compose thường tạo user-defined network riêng cho project | Service names là tên khám phá trong các containers cùng mạng đó |
| **host** | Container dùng network namespace của host trên nền tảng có hỗ trợ | Không xem `127.0.0.11` của user-defined bridge là resolver mặc định |
| **none** | Không nối mạng ngoài loopback theo network mode này | Không mong phân giải/tạo flow đến container khác qua Docker network |
| **overlay/Swarm** | Kết nối nhiều Docker nodes theo service/network scope | Service discovery có VIP/DNSRR và phạm vi overlay; semantics khác Compose bridge |
| **macvlan/ipvlan** | Containers tham gia lớp mạng theo driver/policy tương ứng | Phải xác minh driver, name resolution, route và security; không áp bừa quy tắc bridge |

### 3.1. User-defined bridge và `127.0.0.11`

Với container nối vào user-defined network, Docker Engine thường cấu hình resolver nhúng, khiến `/etc/resolv.conf` hiển thị:

~~~text
nameserver 127.0.0.11
options ndots:0
~~~

Đây là **ví dụ thường gặp**, không phải file cấu hình cố định ở mọi Engine/version/OS. Các tùy chọn như `search`, `ndots` và upstream forwarding có thể thay đổi theo container options và runtime. Đọc file thật trong đúng container thay vì sao chép output mẫu.

Docker embedded resolver có thể trả địa chỉ của các endpoint/tên/aliases đăng ký trên những networks mà container **cùng tham gia**, và forward tên ngoài tới DNS upstream được cấu hình. Nếu `nslookup catalog` trả IP, vẫn phải kiểm tra IP đó thuộc đúng container/service và listener cổng ứng dụng.

### 3.2. Default bridge không giống Compose network

`docker run --name catalog busybox:...` không chỉ định network thường kết nối default `bridge`. Chỉ vì container có tên `catalog` không bảo đảm một container khác cùng default bridge có thể resolve tên bằng Docker DNS như Compose user-defined network. Một số cách liên kết kiểu `--link` là di sản, không nên dùng làm phương án phát triển mới.

Docker Compose thường tạo mạng project riêng (ví dụ `inventory_default`), nơi service name `catalog` có thể dùng làm host trong một container cùng mạng. Đừng gọi “Docker mặc định luôn resolve mọi container name” khi chưa xác định **driver và network cụ thể**.

### 3.3. Mode host hoặc none có ý nghĩa khác

Với `--network host` (phụ thuộc nền tảng và hỗ trợ), container dùng network stack host; không còn lớp bridge/port publishing như bình thường. Với `--network none`, không mong TCP giữa containers qua Docker network. Cũng không suy rằng DNS của host được cấu hình giống nhau trên Docker Desktop, Linux native và môi trường chạy trong VM.

## 4. Compose service name, container name, hostname và alias

### 4.1. Service name là điểm xuất phát để gọi nhau

Trong một Docker Compose project đơn giản:

~~~yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
  catalog:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
~~~

Compose tạo một user-defined default network và gắn cả hai services vào đó, trừ khi có cấu hình networks làm khác. Trong container `api`, tên `catalog` thường resolve tới container endpoint của service `catalog` trên mạng chung.

Tên project có thể tạo network `project_default`, còn các tên như `project-catalog-1` là tên container sinh ra (định dạng cụ thể phụ thuộc Compose/version/project). **Ưu tiên service name `catalog`** trong cấu hình ứng dụng hơn tên container được sinh động theo project, instance hay replica.

### 4.2. `hostname` không tự là global service record

Một thuộc tính `hostname: catalog-node` đặt hostname **bên trong container**. Nó không bảo đảm mọi container ở mọi Docker network có thể tìm `catalog-node` bằng DNS. Để cấp tên khám phá trên một network cụ thể, dùng **network alias** hoặc service name theo cách driver/Compose hỗ trợ.

### 4.3. Alias gắn với network, không với cả Docker daemon

~~~yaml
services:
  catalog:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      backend:
        aliases:
          - catalog-internal
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  backend: {}
~~~

Ở đây `catalog` và `catalog-internal` có thể dùng để tìm endpoint trên network `backend` từ `api`. Alias **không tự công bố** ra Docker host hoặc containers chỉ tham gia một network khác. Nếu nhiều services cùng dùng một alias, đừng dựa vào thứ tự/đích cụ thể được chọn; thiết kế tên duy nhất khi cần xác định chính xác peer.

### 4.4. Multi-network: đúng tên nhưng sai phạm vi

~~~mermaid
flowchart LR
    subgraph FE["frontend network"]
       WEB["web"]
       API1["api: frontend endpoint"]
    end
    subgraph BE["backend network"]
       API2["api: backend endpoint"]
       DB["catalog"]
    end
    WEB -->|"api"| API1
    API2 -->|"catalog"| DB
~~~

Container `api` có thể nối cả frontend và backend; `web` chỉ frontend nên không tự resolve `catalog` nếu catalog chỉ có trên backend. Nếu một process trong `api` resolve `catalog` thành công, điều đó **không chứng minh** process trong `web` cũng resolve được. Tên giống nhau có thể trả địa chỉ khác theo network scope và aliases.

## 5. DNS thành công không có nghĩa TCP/HTTP thành công

### 5.1. Bốn lớp cần tách

~~~mermaid
flowchart TD
    A["Tên catalog có được phân giải?"] -->|Có IP| B["IP có route/ACL từ container nguồn?"]
    A -->|NXDOMAIN / no answer / timeout| E["Điều tra resolver, network, alias, cache"]
    B -->|Có TCP connect| C["Dịch vụ đúng port có lắng nghe?"]
    B -->|Timeout / unreachable| F["Kiểm tra route, bridge, firewall, network policy"]
    C -->|TLS/HTTP response| D["HTTP/gRPC status và nghiệp vụ"]
    C -->|RST / refused / TLS alert| G["Listener, TLS, proxy, health, backend"]
~~~

Việc phân giải trả IP là dữ liệu đầu vào cho kết nối; nó **không** kiểm chứng server listening port, TLS, auth hoặc HTTP response. Docker DNS cũng không tự mở firewall, publish port ra host hay khởi động dịch vụ.

### 5.2. Lỗi thường gặp và lớp nghi vấn

| Triệu chứng trong container nguồn | Lớp ưu tiên | Bằng chứng tiếp |
| --- | --- | --- |
| `Name or service not known`, `getaddrinfo ENOTFOUND` | Name resolution hoặc app resolver | DNS answer, alias, network membership, cache |
| `NXDOMAIN` khi hỏi tên ngắn | Tên không được công bố trong scope đang hỏi | Kiểm tra service/alias/network, search suffix |
| `SERVFAIL` hoặc DNS timeout | Resolver/upstream/forwarding, chứ không luôn là sai tên | `/etc/resolv.conf`, upstream, packet path, logs |
| DNS trả IP nhưng `Network is unreachable` | Route/namespace/interface | `ip route` trong container, gateway, driver |
| DNS trả IP, TCP timeout | Firewall/drop/return path/listener; chưa kết luận | SYN/SYN-ACK, policy, captures hai phía |
| DNS trả IP, TCP `Connection refused` | Port đóng hoặc REJECT/RST | Listener, app port, source của RST |
| TCP connect pass, TLS certificate error | TLS SNI/identity/trust | URL hostname/SNI, cert SAN, edge logs |
| TCP/TLS pass, HTTP 404/503 | L7 Host/path/upstream/backend/health | Proxy/HTTP/app logs, request ID |

### 5.3. `localhost` luôn cần xác định namespace

Trong container `api`, `127.0.0.1`/`localhost` thường chỉ loopback **của chính container api**, không phải Docker host hay container `catalog`. Nếu ứng dụng cấu hình `CATALOG_URL=http://localhost:8080` nhưng catalog ở container khác, DNS không hề được sử dụng để tìm catalog.

**Trong cùng user-defined network**, cấu hình thường đúng về host là `http://catalog:8080` (giả định service thực sự listen trên 8080 và cần HTTP). Nếu client và server **chạy chung network namespace** (ví dụ chế độ network container hoặc host, theo nền tảng), loopback có nghĩa khác; luôn xác minh mode thực trước khi sửa.



## 6. Thứ tự điều tra: xác định container nguồn trước

### 6.1. Không đo từ host rồi suy kết quả cho container

Sai lầm phổ biến:

~~~text
Host shell:        nslookup catalog -> không tìm thấy
Container api:     nslookup catalog -> trả IP nội bộ
Kết luận sai:      Docker DNS hỏng vì host không resolve catalog
~~~

Host không mặc định tham gia Docker embedded service discovery. Trái lại, có trường hợp host resolve một tên công khai nhưng container `api` mất upstream DNS, nên **host thành công không chứng minh container thành công**.

**Mô tả cần có trong ticket:**

~~~text
Container nguồn: api
Container đích: catalog
Runtime: Docker Engine/Compose/Swarm (không mặc định giống nhau)
Project/Stack: inventory
Network nguồn: inventory_backend
Network đích: inventory_backend
Tên app thực gọi: catalog
URL: http://catalog:8080/api/items
UTC: 2026-12-08T09:00:00Z (ví dụ)
Lỗi: getaddrinfo ENOTFOUND catalog (hoặc lỗi thực)
Ảnh hưởng: một container, một replica hay tất cả?
~~~

Nếu API gọi thông qua proxy/sidecar/service mesh, **container/process thực sự phát DNS lookup** có thể khác container nghiệp vụ. Hãy phân biệt nơi log lỗi xuất hiện với nơi query được thực hiện.

### 6.2. Kiểm tra container đang chạy ở đúng project

Các lệnh chỉ đọc ở Docker host, trong phạm vi project được giao:

~~~bash
# Với Docker Compose plugin và đúng thư mục/Compose project.
docker compose ps
docker compose config --services

# Nếu đã biết tên container chính xác.
docker ps --filter "name=api" --format "table {{.Names}}\t{{.Networks}}\t{{.Status}}"
~~~

`docker compose config --services` cho các **service keys**, không phải bằng chứng tất cả replicas đang healthy. `docker ps --filter name=api` có thể khớp nhiều container tên tương tự; trước khi inspect/restart, phải xác nhận **container ID đầy đủ** và project labels. Không dùng container được tìm chỉ theo substring để thao tác phá hủy.

### 6.3. Kiểm tra network mode và membership bằng inspect có chọn lọc

~~~bash
# Mẫu với tên/ID đã được xác minh, chỉ đọc trường cần thiết.
docker inspect --format '{{.Name}} mode={{.HostConfig.NetworkMode}}' api_container

docker inspect --format \
  '{{range $n, $v := .NetworkSettings.Networks}}{{printf "%s ip=%s aliases=%v\n" $n $v.IPAddress $v.Aliases}}{{end}}' \
  api_container

docker inspect --format \
  '{{range $n, $v := .NetworkSettings.Networks}}{{printf "%s ip=%s aliases=%v\n" $n $v.IPAddress $v.Aliases}}{{end}}' \
  catalog_container
~~~

Trong PowerShell, vẫn dùng **dấu nháy đơn** quanh Go templates để shell không mở rộng `$n`, `$v`. Trên Windows PowerShell có khác biệt quoting khi đi qua native CLI/terminal; nếu mẫu không chạy đúng, kiểm tra lệnh và output thực hoặc dùng biểu diễn được hỗ trợ của Docker CLI, không tự suy network membership từ lỗi quoting.

Đọc tối thiểu ba thông tin ở **cả nguồn và đích**:

1. `NetworkMode` của mỗi container.
2. Tập tên networks có **giao nhau** không.
3. Tên/aliases của service đích có được đăng ký trong network chung không.

Nếu không chung network, Docker embedded DNS **không mặc định cung cấp địa chỉ của service chỉ ở network khác**. Đây là nguyên nhân thường gặp của `ENOTFOUND` hoặc `NXDOMAIN` với tên dịch vụ đúng chính tả.

### 6.4. Network inspect và giới hạn dữ liệu

~~~bash
# Tên network ví dụ; dùng tên thực đã xác minh ở host.
docker network inspect inventory_backend

# Có thể xem cấu trúc network, driver, scope và attached endpoints.
docker network inspect inventory_backend --format \
  'name={{.Name}} driver={{.Driver}} scope={{.Scope}} internal={{.Internal}}'
~~~

`docker network inspect` có thể xuất IP nội bộ, endpoint/container names và thông tin môi trường. Trong ticket chỉ giữ trường cần thiết, redact dữ liệu nhạy cảm. Không đưa nguyên output `docker inspect` tất cả containers lên kênh công khai: metadata/Env/Mounts có thể lộ secrets.

### 6.5. Khác nhau giữa runtime/Compose project

Compose project tên `inventory` thường tạo network `inventory_default` hoặc `inventory_backend`, nhưng tên cụ thể có thể khác vì `name:`, external networks và tùy chọn CLI. Hai lần `docker compose up` từ hai project khác nhau có thể tạo **hai networks đều chứa service tên `db`**, nhưng chúng không nhìn thấy nhau.

Không nhìn vào `service: db` trong hai YAML riêng rồi cho rằng chúng tự có mạng chung. Xác minh network ID/name thực ở host.

## 7. Kiểm tra resolver ngay trong container nguồn

### 7.1. Đọc cấu hình name resolution

Khi container có shell/tool phù hợp:

~~~bash
# Chạy từ Docker host, với container nguồn cụ thể.
docker exec api_container cat /etc/resolv.conf

docker exec api_container cat /etc/hosts

# File này có thể không có trong image tối giản.
docker exec api_container cat /etc/nsswitch.conf
~~~

`/etc/resolv.conf` cho nameserver/search/options mà process thường có thể đọc. Trong user-defined network, nameserver có thể là `127.0.0.11`; **địa chỉ loopback này ở namespace của container**, không phải DNS server ở host public interface.

`/etc/hosts` có thể chứa hostname của chính container và các entries được thêm bằng `--add-host`, Compose `extra_hosts` hoặc cơ chế khác. Một lookup thành công từ `/etc/hosts` **không chứng minh embedded DNS đang trả lời**. `/etc/nsswitch.conf` khi có thể quyết định thứ tự `files`, `dns` cho libc; không phải image nào cũng có file này.

### 7.2. Hỏi tên bằng nhiều lớp công cụ

~~~bash
# Các công cụ sau chỉ hoạt động nếu có sẵn trong image.
docker exec api_container getent hosts catalog

docker exec api_container nslookup catalog

# Khi dig được cài và /etc/resolv.conf cho thấy 127.0.0.11.
docker exec api_container dig @127.0.0.11 catalog A
~~~

**Ý nghĩa khác nhau:**

- `getent hosts` thường đi qua NSS/libc resolver, gần với một số ứng dụng dùng `getaddrinfo()`; có thể trả IPv4/IPv6 theo policy của image/OS.
- `nslookup` thường trực tiếp dùng DNS resolver; có thể bỏ qua `/etc/hosts` hoặc NSS-specific behaviors.
- `dig @127.0.0.11 catalog A` trực tiếp hỏi DNS A của Docker embedded resolver khi đây là resolver thực đang được dùng trong container. Không dán `127.0.0.11` vào một lệnh chạy trên host và coi đó là cùng service.
- `getent ahostsv4 catalog` (nếu có) kiểm tra IPv4-specific address lookup; `dig AAAA` kiểm tra IPv6 records. DNS record tồn tại không bảo đảm kết nối IPv6 hoạt động.

**Quan trọng:** “`sh: getent: not found`” hoặc “`nslookup: not found`” chỉ chứng minh **công cụ thiếu trong image**, không chứng minh DNS hỏng. Đừng apt-install/debug-tools vào production container không có quyền; ưu tiên công cụ sẵn có hoặc debug image/sidecar đã được tổ chức phê duyệt.

### 7.3. Phân biệt câu trả lời và timeout

| Output nhìn thấy | Cách hiểu ưu tiên | Bước tiếp |
| --- | --- | --- |
| `catalog -> 172.x.x.x` | Name resolution trả IP tại thời điểm test | Xác minh endpoint/network và TCP đúng port |
| `NXDOMAIN` | DNS cho biết tên không tồn tại trong scope nó biết | So service name/alias/network/short name |
| `NOERROR` nhưng không có A | Có thể tên tồn tại nhưng không có A phù hợp | Thử AAAA, kiểm driver/IP family |
| `SERVFAIL` | Resolver không trả lời hợp lệ theo backend/forwarding | Đọc DNS logs/upstream, repeat probe |
| DNS query timeout | Không nhận phản hồi trong cửa sổ thử | Resolver context, local DNS plumbing, iptables/network |
| `getent` được IP nhưng `dig` không | Có thể `/etc/hosts`/NSS khác raw DNS | Kiểm tra hosts/NSS/app resolver |
| `dig` trả IP nhưng app vẫn ENOTFOUND | Cache, search domain, language resolver hoặc khác namespace | Kiểm tra process thực, TTL/cache, app logs |
| `A` trả IP, `AAAA` trống | Có thể dịch vụ chỉ có IPv4 | Test IPv4 transport, đừng suy IPv6 khỏe |

Một lần `SERVFAIL`/timeout không nên lập tức gắn nhãn lỗi mạng vĩnh viễn. Ghi timestamp, query name/type, resolver server, số lần thử, container source, latency và kết quả đối chứng.

### 7.4. Test ứng dụng nên gần ngữ nghĩa ứng dụng thật

Giả sử ứng dụng Node.js dùng `dns.lookup()` hoặc Python dùng `socket.getaddrinfo()`. Kết quả của `nslookup` không luôn phản ánh chính xác NSS/app caching và search policy của runtime. Với một môi trường test được phép, có thể kiểm tra bằng **cùng thư viện resolver**:

~~~python
# Chạy bên trong môi trường ứng dụng có Python; chỉ đọc DNS.
import socket
for result in socket.getaddrinfo("catalog", 8080, type=socket.SOCK_STREAM):
    print(result[0], result[4])
~~~

Khi image distroless hoặc chỉ có một binary, không tự sửa image production để thêm Python. Có thể chạy cùng probe ở staging build với network settings tương ứng, sau đó so kết quả ứng dụng và Docker DNS logs/network metadata.

## 8. `search`, `ndots`, hosts file và cache

### 8.1. Tên ngắn so với fully qualified name

`catalog` là tên ngắn tiện dùng trong một Compose network. `catalog.internal.example` có thể đi qua search domains theo `/etc/resolv.conf`, resolver policy hoặc external DNS. Một tên có dấu chấm không luôn được xử lý giống nhau khi `ndots` và search suffix khác.

Docker embedded resolver thường có các options riêng như `ndots:0` trong một số cấu hình; **không xem mẫu đó là bảo đảm toàn bộ containers đều có cùng search strategy**. Nếu log ghi `lookup catalog.company.local` trong khi app config chỉ ghi `catalog`, cần kiểm tra search suffix/NSS/runtime trước khi thêm A record ở external DNS.

### 8.2. `/etc/hosts` có thể che cấu hình DNS

Compose `extra_hosts` hoặc Docker `--add-host` có thể tạo entries tĩnh. Khi đổi container IP hoặc scale replicas, IP được hardcode có thể lỗi trong khi DNS service name động vẫn đúng. Việc `getent hosts catalog` trả IP từ hosts file có thể khiến người vận hành tưởng Docker DNS hoạt động.

Trong sự cố nghi hosts override, đọc file trong **source container**, đối chiếu `nslookup` và `getent`, rồi tìm lý do cấu hình tĩnh được thêm. Không xóa hosts entry của production mà chưa đánh giá dependency/rollback.

### 8.3. Caching theo ngôn ngữ và connection reuse

Một số runtime, framework hoặc thư viện kết nối có thể cache DNS positive/negative answers theo policy, giữ socket TCP/gRPC/HTTP/2 cũ hoặc connection pools sau khi service replica được tạo lại. Vì vậy:

- `nslookup catalog` trả IP mới nhưng application vẫn kết nối IP cũ có thể do cache/socket pool;
- Một lỗi `NXDOMAIN` trước khi service xuất hiện có thể được negative-cache và còn ảnh hưởng sau khi DNS đã sửa;
- Không phải mọi request đều tạo DNS lookup; sửa DNS không lập tức đổi IP của kết nối đang mở;
- TTL, cache duration và retry behavior **phụ thuộc runtime/app**, không có một TTL Docker cố định áp mọi client.

Trước khi restart mọi containers hay flush cache diện rộng, hãy chứng minh app còn dùng IP nào qua socket/trace/logs. Nếu cần canary app instance mới, chỉ đổi một replica theo quy trình, đo đúng request/endpoint và rollback.

## 9. Port nội bộ và published host port là hai chuyện khác nhau

### 9.1. Trong cùng Docker network, dùng container port

Giả sử service `catalog` lắng nghe `0.0.0.0:8080` bên trong container, còn Compose cấu hình:

~~~yaml
services:
  catalog:
    image: your-approved-image
    ports:
      - "18080:8080"
  api:
    image: your-approved-client-image
~~~

Trong cùng network, `api` thường gọi **`http://catalog:8080`**, không phải `catalog:18080`. Port 18080 là host-published port dành cho chặng **host/external client → container:8080** theo publish/bind policy. **Không cần publish host ports để hai containers cùng network kết nối trực tiếp tới service port.**

### 9.2. Publish port không làm tên trở thành global DNS

`-p 18080:8080` có thể làm dịch vụ truy cập qua host address/port (tùy bind/firewall/Docker Desktop), nhưng không tự công bố `catalog` ở public DNS. Một container ở network khác cũng không tự resolve `catalog` chỉ vì host đã publish port. Nếu có requirement cross-network, thiết kế ingress/reverse proxy hoặc shared network có phạm vi và security review rõ, không dựa vào accidental hairpin/NAT.

### 9.3. Bind localhost trong container khiến peer không vào được

Nếu service chỉ listen trên `127.0.0.1:8080` **trong container catalog**, một container `api` cùng network có thể resolve `catalog` ra IP bridge chính xác nhưng TCP tới IP đó bị từ chối. Cần listener bind vào interface/container IP phù hợp hoặc `0.0.0.0` trong container theo security policy, sau đó giới hạn exposure qua network/firewall. Không thay DNS để chữa một listener chỉ bind loopback.

### 9.4. TCP/UDP và TLS/HTTP

Nếu `nslookup catalog` thành công mà `wget http://catalog:8080` trả HTTP 503, resolver đã trả IP cho một endpoint nhưng application không khỏe. Nếu catalog thật sự dùng gRPC/TLS, HTTP GET plain đến cổng đó có thể fail do **sai protocol**, không phải DNS. Ghi đúng destination port và protocol thực.

## 10. Lab Docker Compose: phân giải theo tên dịch vụ không cần publish port

### 10.1. Phạm vi và yêu cầu

Lab minh họa bằng **hai BusyBox containers**, một `catalog` chạy HTTP test trên cổng 8080 và một `client` thực hiện name lookup + HTTP GET. Chỉ chạy trên Docker Engine/Compose **được phép**, trong project thử nghiệm riêng, bảo đảm không trùng tên/port/project production. Image có thể phải pull từ registry nên cần được cho phép theo chính sách mạng và image supply-chain; nếu image/test command khác giữa version, kiểm tra lại theo build lab.

Tệp Compose mẫu để người học tự tạo **trong môi trường lab của họ**:

~~~yaml
services:
  catalog:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        mkdir -p /www
        printf 'ready\n' > /www/index.html
        exec httpd -f -p 8080 -h /www
    networks:
      backend:
        aliases:
          - catalog-internal

  client:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  backend: {}
~~~

Compose project nên dùng tên cố định riêng cho lab như `dns-lab004`, không đè dự án đang chạy. **Không có mục `ports`**: client nối trực tiếp nội bộ tới `catalog:8080` qua network `backend`.

### 10.2. Các bước triển khai giới hạn

~~~bash
# Ở thư mục lab có tệp compose.yaml nói trên.
docker compose -p dns-lab004 -f compose.yaml up -d

# Chỉ đọc service status.
docker compose -p dns-lab004 -f compose.yaml ps

# Đọc resolver của chính container client.
docker compose -p dns-lab004 -f compose.yaml exec -T client cat /etc/resolv.conf

# BusyBox thường có nslookup; thử cả service name lẫn alias.
docker compose -p dns-lab004 -f compose.yaml exec -T client nslookup catalog
docker compose -p dns-lab004 -f compose.yaml exec -T client nslookup catalog-internal

# Thử HTTP để phân biệt DNS success khỏi TCP/app success.
docker compose -p dns-lab004 -f compose.yaml exec -T client wget -qO- http://catalog:8080/
~~~

**Kỳ vọng:** `catalog` và `catalog-internal` resolve tới endpoint trên network chung; `wget` trả nội dung `ready` nếu HTTP service đã start. Chạy `nslookup` trước rồi `wget` giúp phân biệt DNS với listener/app. Nếu container HTTP chưa sẵn sàng, `wget` có thể fail vì startup timing, không được quy ngay DNS.

### 10.3. Kiểm tra mạng và cleanup chỉ đúng lab

~~~bash
# Chỉ tra network có tên tương ứng project đã tạo.
docker network inspect dns-lab004_backend

# Chỉ dừng và loại bỏ resources của project lab này.
docker compose -p dns-lab004 -f compose.yaml down
~~~

`down` loại bỏ containers/networks do **project đó** quản lý theo Compose semantics; không chạy trên project production, không thêm `-v` khi chưa xác minh volumes/data scope. Không dùng `docker network prune` hoặc restart Docker daemon trên máy dùng chung để “dọn” một lab nhỏ.

### 10.4. Bài đối chứng mạng khác

Trong lab riêng có thể tạo thêm một client chỉ thuộc network khác và quan sát nó không tự resolve `catalog`, rồi kết nối nó tới `backend` bằng Compose config **có kiểm soát** để quan sát sự thay đổi. Cần bảo đảm tách biệt khỏi hệ thật; đừng chạy `docker network connect` trên production container chỉ để chứng minh giả thuyết khi chưa được phê duyệt.



## 11. Docker Desktop, Linux host và tên `host.docker.internal`

### 11.1. Kết nối container → host không phải container → container

Trên **Docker Desktop** dành cho môi trường được hỗ trợ, tên đặc biệt `host.docker.internal` thường được cung cấp để container tìm một địa chỉ dùng kết nối tới host. Nó **không phải** service name Compose và không thay thế `catalog` trong giao tiếp giữa hai services cùng network.

Trên **Docker Engine Linux native**, khả năng dùng `host.docker.internal` phụ thuộc version và cấu hình; ở một số thiết lập người quản trị phải ánh xạ tên này tới host gateway bằng `--add-host host.docker.internal:host-gateway` hoặc cấu hình Compose tương ứng. Không mặc định đây là hostname được đăng ký giống nhau trên mọi host.

Ba câu hỏi cần tách:

| Ý định | Tên/địa chỉ thường hợp lý | Điều cần xác minh |
| --- | --- | --- |
| `api` container gọi `catalog` container cùng Compose network | `catalog:container_port` | Có network chung, đúng service alias và listener |
| Container gọi service chạy trực tiếp trên Docker host | Docker Desktop `host.docker.internal` hoặc host gateway cấu hình phù hợp | Nền tảng, version, firewall host, host listener |
| Máy bên ngoài gọi container service | Host IP/DNS + published port hoặc ingress/LB | Bind address, port publishing, firewall, TLS |

Không sửa URL thành `host.docker.internal` chỉ vì `catalog` không resolve: điều đó thay đổi **đích logic và security boundary**. Có thể làm kết nối đi vòng qua host-published port/NAT, tạo kết quả lab pass nhưng không phải kiến trúc đúng.

### 11.2. Docker Desktop có VM/network abstraction

Docker Desktop thường chạy Engine trong môi trường ảo hóa; IP bridge của container không nhất thiết route trực tiếp từ host Windows/macOS giống Linux native. Không so `ping 172.x` từ Windows host rồi kết luận bridge DNS sai nếu Docker Desktop không công bố host routing như Linux. Test từ container nguồn hoặc endpoint được nền tảng hỗ trợ và ghi rõ Desktop version, engine context, VPN/proxy.

### 11.3. Đúng Docker context trước khi điều tra

~~~bash
docker context show
docker version
docker compose version
~~~

Các lệnh này chỉ đọc context/phiên bản. Một CLI đang trỏ tới remote Docker daemon có thể inspect **một host khác** với host bạn đang ping. Nếu nhiều contexts được dùng trong công ty, xác minh đúng context và quyền trước khi chạy `docker compose` hoặc `docker network inspect`; không chuyển context tùy tiện trong môi trường chia sẻ.

## 12. Multi-network, aliases trùng và nhiều replicas

### 12.1. Một service có thể nối nhiều network

Ví dụ application gateway nối `frontend` và `backend`, còn database chỉ `backend`:

~~~yaml
services:
  gateway:
    image: your-approved-image
    networks:
      - frontend
      - backend
  catalog:
    image: your-approved-image
    networks:
      backend:
        aliases:
          - inventory-db
  website:
    image: your-approved-image
    networks:
      - frontend

networks:
  frontend: {}
  backend: {}
~~~

`gateway` có thể resolve `catalog`/`inventory-db` trong network chung `backend`. `website` ở `frontend` không tự biết `catalog` trong `backend`. Cách sửa hợp lệ tùy architecture: đặt gateway làm cầu L7, hoặc cấp network membership **được phê duyệt** theo nguyên tắc phân tách; không gắn trực tiếp mọi container vào backend DB network để “cho DNS pass”.

### 12.2. Cùng alias trong cùng network gây kết quả không ổn định

Nếu hai services cùng đăng ký alias `api`, Docker có thể trả một hoặc nhiều endpoint theo semantics driver/runtime. Không giả sử trả đúng một IP cố định hoặc có round-robin/health checking phù hợp nghiệp vụ trong mọi hoàn cảnh. Hãy dùng alias riêng và thiết kế service discovery rõ ràng; nếu một tên phục vụ nhiều replicas, ứng dụng cần hỗ trợ retry/failover và health checks theo hành vi thực.

### 12.3. Scaling làm thay đổi endpoint

Khi scale một Compose service, một tên service có thể tham chiếu nhiều endpoint; IP cụ thể thay đổi theo container recreation. Docker DNS **không bảo đảm request đến một replica đang ready chỉ nhờ phân giải tên**. Một client cache địa chỉ lâu có thể gọi IP cũ và fail trong khi `nslookup` mới trả IP hợp lệ.

**Không** hardcode IP của container trong application config hoặc external DNS như cách sửa dài hạn. Cần service name/alias ổn định trong đúng network, readiness protocol và chiến lược reconnect/re-resolve phù hợp.

### 12.4. Swarm overlay khác Compose bridge

Trong Docker Swarm/overlay, service discovery có thể dùng **virtual IP (VIP)** hoặc DNS round-robin (DNSRR) tùy endpoint mode/service definition. Một tên trả VIP khác việc trả IP của từng task, và `tasks.<service>` có semantics riêng khi được hỗ trợ. Không lấy trace Compose bridge để suy mọi Swarm service phải resolve thẳng container IP.

Khi điều tra Swarm, xác định service, overlay network, task placement, endpoint mode, name scope và service-level routing trước. Nếu client cùng overlay vẫn TCP fail, có thể lỗi dataplane/VXLAN, host firewall, routing mesh/ingress hoặc service health, không nhất thiết embedded DNS.

## 13. Startup order, readiness và DNS: ba trạng thái khác nhau

### 13.1. Container running không bảo đảm service ready

Giả sử `api` khởi động ngay và gọi `catalog`:

~~~text
T0: Compose tạo network, container catalog đang STARTING
T1: catalog có endpoint/network name
T2: api lookup "catalog" -> trả IP
T3: api TCP connect catalog:8080 -> connection refused
T4: catalog HTTP listener bắt đầu lắng nghe
T5: api retry -> HTTP 200
~~~

Đây là mô hình timing; tên có thể xuất hiện ở thời điểm cụ thể theo Engine/endpoint lifecycle. **DNS resolve thành công không chứng minh service đã sẵn sàng nhận request**. Một lần TCP refused lúc startup không đủ để sửa DNS.

### 13.2. Compose depends_on và healthcheck

`depends_on` ở dạng đơn giản thường điều khiển **thứ tự start**, không bảo đảm database/API thực sự ready để phục vụ nghiệp vụ. Khi kiến trúc và Compose version cho phép, một service có healthcheck phù hợp và dependency sử dụng `condition: service_healthy` giúp điều phối startup tốt hơn.

Ví dụ ý tưởng cấu hình trong lab:

~~~yaml
services:
  catalog:
    image: your-approved-http-image
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/health"]
      interval: 5s
      timeout: 2s
      retries: 5
  api:
    image: your-approved-api-image
    depends_on:
      catalog:
        condition: service_healthy
~~~

**Điều kiện:** image `catalog` phải có `wget` (hoặc thay test command bằng công cụ thật có sẵn), endpoint health phải đúng và Compose phiên bản chạy hỗ trợ cấu hình. Healthcheck có thể báo healthy trong khi một thao tác business khác vẫn lỗi; ứng dụng vẫn cần retry/backoff có giới hạn và idempotency.

### 13.3. DNS cache âm và lỗi khởi động sớm

Nếu `api` query tên trước lúc container đích đăng ký endpoint, nó có thể nhận lỗi name resolution. Sau khi `catalog` start, DNS trong container test đã trả IP nhưng **ứng dụng đang giữ negative DNS cache** hoặc không retry. Cần so resolver runtime/cache/app logs trước khi đổi Docker daemon DNS. Một restart canary có thể loại trừ cached state, nhưng phải có owner, rollback và không làm trên toàn production.

## 14. Container image tối giản và chiến lược debug an toàn

### 14.1. Thiếu công cụ không phải DNS fail

Image `scratch`/distroless có thể không có `sh`, `cat`, `nslookup`, `curl`, `ping` hoặc `getent`. Các lỗi:

~~~text
OCI runtime exec failed: exec: "sh": executable file not found
nslookup: not found
getent: not found
~~~

chỉ nói thiếu executable; **không mô tả hoạt động của resolver**.

### 14.2. Ba lựa chọn theo mức tương đồng phép đo

1. **Ưu tiên telemetry trong process đang lỗi**: app log hostname, DNS error code, resolver address, IP đã chọn, thời gian, retry và target port. Đây là nguồn gần nhất với behavior thật.
2. **Exec công cụ sẵn có trong đúng container**: `getent`, `nslookup`, `cat /etc/resolv.conf` nếu có; không tự sửa image/entrypoint khi production.
3. **Container debug image đã được phê duyệt**: nối vào cùng user-defined network, chạy queries và HTTP tests. Lưu ý nó **không nhất thiết có cùng `/etc/resolv.conf`, `/etc/hosts`, runtime DNS cache, mounts và identity** như source container. Vì vậy nó là **đối chứng trong cùng network**, không thay thế evidence của process thật.

Nếu cần chia sẻ đúng network namespace của container nguồn bằng cơ chế được tổ chức hỗ trợ, phải xét quyền, network mode, DNS file/mount namespace và sự khác biệt security identity; không mặc định một debug container có mọi thông số giống source chỉ nhờ tham gia cùng bridge.

### 14.3. Những hành động cần tránh

Không chạy container với `--privileged`, thêm `NET_ADMIN`, mount Docker socket, tắt firewall hoặc thay iptables trên host chỉ để thử DNS khi chưa có approval. Không restart Docker daemon hoặc `docker network prune` để “reset DNS” trên host dùng chung. Điều này có thể phá network/connection của nhiều services không liên quan.

## 15. DNS upstream: tên ngoài khác tên nội bộ

### 15.1. Hai luồng lookup có thể độc lập

Trong một container user-defined network:

~~~text
nslookup catalog                 -> thành công (tên nội bộ Docker)
nslookup api.partner.example     -> timeout (DNS upstream/proxy path)
~~~

Trường hợp này gợi ý embedded resolver có khả năng trả tên nội bộ nhưng forwarding/tên ngoài đang lỗi, hoặc policy DNS external bị chặn. Ngược lại:

~~~text
nslookup example.com             -> thành công (external DNS)
nslookup catalog                 -> NXDOMAIN (không chung network/alias)
~~~

External DNS hoạt động **không chứng minh** Docker internal service name đúng.

### 15.2. Kiểm tra các cấu hình làm thay đổi upstream resolver

Nguồn cấu hình có thể gồm Docker daemon DNS, container `--dns`, Compose `dns`/`dns_search`/`dns_opt`, DNS của host, VPN/split DNS, DNS forwarding và resolver cache. Trên user-defined networks, Docker có thể vẫn hiện embedded resolver trong `/etc/resolv.conf` và forward tới upstream được cấu hình; đừng mặc định thêm `dns: 8.8.8.8` là cách sửa tên service nội bộ.

**Cảnh báo:** DNS công khai không biết private internal zones của doanh nghiệp, và dùng public resolver có thể gây DNS leak hoặc bỏ qua split-horizon. Chỉ đổi upstream DNS khi chứng minh external name forwarding lỗi và theo security policy; không thay đổi toàn Docker daemon để chữa một alias sai.

### 15.3. Internal network và external reachability

Docker network có chế độ `internal` hoặc firewall policy có thể giới hạn egress ra ngoài mà vẫn cho phép tên/connection nội bộ trong phạm vi network. Nếu `catalog` resolve và HTTP nội bộ pass nhưng `example.com` không thể kết nối, điều đó **có thể đúng chủ đích cách ly mạng**. Cần xem network `Internal`, route, policy và yêu cầu kiến trúc; không tự mở egress chỉ để lệnh DNS/HTTP external thành công.

## 16. IPv4/IPv6, A/AAAA và địa chỉ nguồn trong Docker

### 16.1. Không mặc định IPv6 bật trên mọi Docker bridge

Một user-defined bridge có thể chỉ có IPv4 hoặc được cấu hình dual-stack tùy Engine/network options. `dig catalog AAAA` không có record không nhất thiết DNS bị lỗi nếu thiết kế chỉ cấp IPv4. Ngược lại một AAAA có thể tồn tại nhưng container nguồn không có usable IPv6 route hoặc service chỉ listen IPv4.

~~~bash
# Trong container có tool ip, chỉ đọc interface/route.
ip addr
ip -4 route
ip -6 route

# Trong container có dig khi cần so A/AAAA.
dig catalog A
dig catalog AAAA
~~~

Với nhiều địa chỉ đích, app resolver/source address selection và Happy Eyeballs/fallback có thể làm kết quả khác lệnh `nslookup`. Test từng IP/family đúng network, giữ tên service khi thử TLS SNI. Không bật/tắt IPv6 toàn Docker host vì một app đang chọn nhầm address family mà chưa xác minh root cause.

### 16.2. Loopback và IPv6 link-local không phải địa chỉ peer bất kỳ

`::1` giống `127.0.0.1` về mặt loopback trong namespace hiện tại, không phải container khác. IPv6 link-local `fe80::/10` có zone/interface scope; không đặt một địa chỉ link-local thiếu scope thành URL cross-container rồi mong resolver/route tự xử lý.

### 16.3. Cùng tên, nhiều network endpoint

Một service có thể có IPv4 trên network backend và IPv4/IPv6 trên network frontend. Kết quả DNS từ container nguồn phụ thuộc scope endpoint mà nó có thể nhìn thấy. Nếu log thấy IP đích thuộc subnet khác mong đợi, kiểm tra aliases và network membership thay vì sửa DNS public.

## 17. Phân biệt DNS, route, TCP, TLS và HTTP bằng phép thử tăng dần

### 17.1. Một chuỗi kiểm tra khớp với endpoint

Trong **container nguồn thật** nếu image có tools:

~~~bash
# 1. Xem resolver đang dùng.
cat /etc/resolv.conf

# 2. Kiểm tra tên (nếu nslookup có sẵn).
nslookup catalog

# 3. Kiểm tra route tới IP nhận được (nếu ip có sẵn).
ip route get 172.20.0.5

# 4. HTTP app probe khi đúng service thật là HTTP/8080.
wget -qO- http://catalog:8080/health
~~~

Địa chỉ `172.20.0.5` là ví dụ nội bộ thường thấy; **không lấy nó làm IP chuẩn** cho Docker mọi máy. Đọc IP thực từ output bước 2 và `docker inspect`.

### 17.2. Dấu hiệu từ transport

- `Temporary failure in name resolution`: name resolution chưa hoàn tất; kiểm resolver/name/scope.
- `Network is unreachable`: route/IP-family issue trong namespace, không phải DNS nếu đã có IP đích.
- `Connection refused`: có phản hồi từ peer/middlebox báo không chấp nhận TCP; xem port/listener/RST.
- `Connection timed out`: kết nối không hoàn tất trong deadline; cần captures/flow logs để phân biệt drop trên đường đi/về hoặc peer không phản hồi.
- HTTP `404/503`: một HTTP responder đã trả status, cần Host/path/backend/health; không là NXDOMAIN.
- TLS certificate mismatch: TCP connect có thể pass, lỗi nằm ở TLS identity/đích được chọn.

Một lớp thành công **không tự bảo đảm lớp sau**. Nếu DNS trả IP đúng nhưng TLS fail, không đổi embedded resolver trước khi xem SNI/cert/URL. Nếu container chỉ gọi HTTP qua một L7 proxy, proxy có thể là nơi thực hiện DNS cho origin; kiểm tra thực tế đường client→proxy→origin.

### 17.3. Không dùng ping làm bằng chứng dịch vụ

Một container có thể không có `ping` hoặc ICMP Echo bị firewall chặn. Ping thành công cũng không chứng minh TCP listener. Nếu `catalog` resolve thành IP và `ping catalog` fail, hãy thử **đúng port/protocol ứng dụng** với công cụ phù hợp, không mở ICMP toàn bridge chỉ để có Echo Reply.

## 18. Packet capture và log: DNS query xuất phát từ đâu?

### 18.1. Quan sát resolver loopback đúng interface

Nếu `/etc/resolv.conf` trong container ghi `nameserver 127.0.0.11`, DNS query tới embedded resolver xảy ra qua **loopback trong network namespace** và Docker có thể dùng các cơ chế NAT/forwarding nội bộ. Capture chỉ trên `eth0` của container có thể **không thấy query tới `127.0.0.11`** dù resolver vẫn hoạt động.

Trong lab được phép có công cụ và capture capabilities:

~~~bash
# Chỉ là ví dụ ở namespace container có tcpdump và quyền đủ.
tcpdump -ni lo 'udp port 53 or tcp port 53'

# Với một DNS upstream query, capture có thể cần vantage khác.
tcpdump -ni eth0 'udp port 53 or tcp port 53'
~~~

Không mặc định mọi packets external DNS đều xuất hiện ở `eth0` container vì Docker embedded DNS forwarding có thể dùng namespace/đường riêng. Chọn vantage theo **loại query và chặng**: source process → 127.0.0.11, Docker embedded resolver → upstream, client TCP → destination IP.

### 18.2. DNS query và TCP connection có tuple khác nhau

~~~text
DNS: client -> resolver UDP/53 hoặc TCP/53, query "catalog" A/AAAA
Response: A=IP đích (nếu có)
TCP: client source_port -> catalog_IP:8080, SYN/SYN-ACK/ACK
HTTP: GET /health Host: catalog:8080 (nếu plain HTTP)
~~~

Nếu packet DNS có response IP nhưng không thấy TCP SYN, app có thể không gọi ngay, đang cache connection khác, chính sách chặn, hoặc capture thiếu; không suy động cơ của ứng dụng từ một packet. Nếu thấy SYN rời client nhưng không tới server, điều tra route/firewall/network driver; DNS đã xong cho flow đó.

### 18.3. Logs cần ghép đúng thời gian

| Nguồn | Dữ liệu cần | Giới hạn |
| --- | --- | --- |
| App client logs | hostname nguyên văn, resolver error, retry, selected IP, URL/port, UTC | Có thể cache hoặc mask exception |
| Docker metadata | network mode, attached networks, aliases, container ID | Không phải live packet path |
| Resolver output | `/etc/resolv.conf`, DNS RCODE, A/AAAA, duration | Không bảo đảm app dùng cùng resolver |
| Host firewall/conntrack | src/dst IP:port sau NAT, verdict, timestamps | Không phải lớp HTTP |
| Server listener | bind address/port, startup/readiness | Không bảo đảm TCP reachability từ client |
| HTTP/TLS/proxy logs | SNI, Host, status, upstream target, trace ID | Một số metadata mã hóa hoặc có policy privacy |
| PCAP | DNS query/response, TCP SYN/RST/ACK, timing | Có thể thiếu/vantage/offload |

Ghi timestamps UTC; nếu capture hai hosts, xác minh clock offset trước khi tính one-way delay. Không đăng toàn bộ `docker inspect`/`docker logs` lên ticket công khai: environment variables, labels, commands và application traces có thể lộ credentials.

## 19. Quy trình khoanh vùng sự cố DNS Docker chín bước

1. **Cố định triệu chứng:** lỗi nguyên văn, app hostname/URL/port, container nguồn ID, Compose project, UTC, phạm vi (một replica hay toàn service).
2. **Xác định network mode:** user-defined bridge, default bridge, host, none, overlay hay driver khác; không áp logic của Compose lên mọi mode.
3. **Đọc network membership:** inspect **cả client và server**; tên networks, aliases và có network chung hay không.
4. **Đọc resolver từ nguồn:** `/etc/resolv.conf`, `/etc/hosts`, NSS/runtime-specific resolver/cache; xác nhận query tới resolver nào.
5. **So các lookup:** `getent`/`nslookup`/`dig` (nếu có) từ đúng container; phân biệt NXDOMAIN/NODATA/SERVFAIL/timeout và kết quả A/AAAA.
6. **Xác định IP/route:** so IP nhận được với endpoint thực, IP family, route/interface, internal/egress policy và NAT nếu có.
7. **Kiểm tra đúng TCP/TLS/HTTP:** service listener/bind, container port, connect timeout/refused, TLS SNI và HTTP/gRPC status. Không nhầm published host port với service port.
8. **Đối chiếu thay đổi/ready/cache:** container recreation, startup ordering, alias collision, DNS negative cache, Docker Desktop/VPN/Swarm semantics, proxy actual resolver.
9. **Sửa hẹp và nghiệm thu:** thay đúng service URL/alias/network membership/health/retry/policy; canary, rollback, test per-source/per-service và bảo đảm không mở rộng network access ngoài yêu cầu.

Mỗi bước cần có output hoặc log **từ cùng một sự cố**, không chắp nối kết quả từ host/containers khác nhau rồi suy rằng cùng network.

## 20. Ma trận triệu chứng và hướng điều tra nhanh

| Triệu chứng | Khả năng ưu tiên | Phép đối chứng |
| --- | --- | --- |
| Host resolve `example.com`, container không resolve tên ngoài | Upstream/forwarding, Docker DNS config, VPN/split DNS | Container `resolv.conf`, DNS RCODE/upstream, egress policy |
| Container resolve tên ngoài, không resolve `catalog` | Sai service/alias hoặc không chung network | Inspect hai containers, user-defined network, Compose service key |
| `nslookup catalog` fail trên default bridge | Không có user-defined service discovery như kỳ vọng | Driver/network mode; lab user-defined bridge |
| `nslookup catalog` pass, `getent hosts` trả IP cũ | `/etc/hosts`/NSS/runtime/cache | Hosts file, actual app DNS calls |
| `getent catalog` pass, app còn ENOTFOUND | App resolver/cache/namespace khác | App logs, container PID/context, restart canary |
| DNS pass, `catalog:8080` refused | Listener chưa start hoặc bind loopback/sai port | Server listener/health, port mapping |
| DNS pass, TCP timeout | Route/firewall/driver path/return route | SYN capture hai phía, flow logs |
| `localhost:8080` fail, `catalog:8080` pass | Nhầm loopback namespace | App URL config và network mode |
| Service ở network backend, caller chỉ frontend | Không chung name/service scope | Network memberships, thiết kế gateway |
| Nhiều replicas, một IP cũ liên tục fail | Cache/stale connection/replica unhealthy | App selected IP, endpoint list, retry/cache |
| DNS resolve ngay sau up, HTTP refused | Startup/readiness race | Healthcheck, app startup logs, retry |
| Docker Desktop host không ping bridge IP | Desktop VM abstraction | Probe từ container, supported published/host address |
| IPv4 pass, IPv6 fail | IP family, route/listener/ACL khác | A/AAAA, IPv4/IPv6 source, TCP per family |
| Internal DNS pass, external DNS fail | Upstream egress hoặc internal network policy | Network Internal, DNS forwarding, firewall |
| `catalog` pass trên laptop admin? | Có thể laptop dùng DNS khác | Luôn thử từ container app đang lỗi |
| HTTP 502/503 sau DNS pass | Proxy/upstream/service health | Trace ID, backend logs, đúng TCP leg |



## 21. Thay đổi có kiểm soát và nghiệm thu đúng ranh giới mạng

Trước khi thay Docker network hoặc DNS, cần phát biểu rõ **lớp nào đã hỏng**, bằng chứng, ai phê duyệt, phạm vi, negative controls và rollback.

| Bằng chứng | Hành động có thể phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Ứng dụng gọi sai service name trong URL | Sửa hostname theo service key/alias đúng network | Không thay đích thành service không được phép |
| Client và server không chung network | Thiết kế shared network hoặc L7 gateway theo security policy | Không phá network segmentation giữa các teams |
| Alias trùng hoặc name khác project | Dùng alias riêng và cấu hình đúng project/network | Đổi tên có thể ảnh hưởng các consumers cũ |
| Default bridge không có discovery như mong đợi | Chuyển workload có kiểm soát sang user-defined network | Route, firewall, IPAM, rollback |
| App gọi `localhost` hoặc host port sai | Dùng service name và container port | Không làm host service public ngoài yêu cầu |
| DNS trả IP, service bind localhost | Sửa listener bind đúng interface theo thiết kế | Giữ firewall/service exposure phù hợp |
| Startup race | Healthcheck/ready gate và retry/backoff giới hạn | Tránh retry storm, duplicate side effects |
| `/etc/hosts` chứa IP cũ | Sửa hosts override có approval | Cache/restart impact và phụ thuộc khác |
| Internal names OK, external names fail | Sửa upstream DNS/egress theo split-DNS policy | Không chuyển internal queries tới public resolver |
| App vẫn dial IP cũ dù DNS mới | Điều chỉnh cache/resolution/reconnect của đúng app | Không restart toàn bộ production vô cớ |

Không chạy `docker network prune`, `docker system prune`, restart Docker daemon, tắt iptables/firewall, gắn mọi containers vào backend network hoặc áp `dns: 8.8.8.8` toàn hệ khi chưa xác minh root cause.

**Nghiệm thu:** từ đúng container nguồn, service name trả IP đúng scope; TCP/TLS/HTTP hoặc gRPC nghiệp vụ thành công; external/internal DNS theo policy vẫn hoạt động; những containers **không được cấp quyền** không tự truy cập network nhạy cảm sau thay đổi. Kiểm thử dưới startup/recreate, có canary và rollback.

## 22. Tình huống A — Hai Docker Compose projects không chung network

**Bối cảnh giả định:** service `api` nằm trong project `frontend`, service `catalog` nằm trong project `backend` trên cùng Docker host. Container `api` báo `getaddrinfo ENOTFOUND catalog`.

~~~text
Inspect api:
  Networks: frontend_default
  Resolver: 127.0.0.11

Inspect catalog:
  Networks: backend_default
  Resolver: 127.0.0.11

Inside api:
  nslookup catalog -> NXDOMAIN / no such name
  nslookup example.com -> thành công (nếu upstream egress cho phép)
~~~

**Phân tích:** cùng thấy DNS `127.0.0.11` không có nghĩa tên được công bố trên mọi Docker networks. Resolver phân giải tên nội bộ theo network mà nguồn nhìn thấy; `frontend_default` và `backend_default` không có membership chung.

**Bước kiểm chứng:** `docker inspect` hai containers, network name/ID/aliases, URL thực app gọi, đối chiếu một client trong backend network. **Sửa hẹp:** thiết kế gateway hoặc network chung có phê duyệt, tuân thủ access segmentation; không publish bridge IP vào DNS công khai.

**Nghiệm thu:** caller được phép resolve và kết nối đến service đúng port, caller không được phép vẫn không vượt qua cách ly network.

## 23. Tình huống B — Default bridge không giống service discovery của Compose

**Bối cảnh giả định:** người học chạy hai containers dùng Docker network `bridge` mặc định:

~~~bash
# Chỉ trong lab cá nhân được cấp quyền.
docker run -d --name catalog busybox:1.36 sh -c 'sleep 3600'
docker run -d --name client busybox:1.36 sh -c 'sleep 3600'
~~~

Sau đó `docker exec client nslookup catalog` không giải được tên. Người học cho rằng Docker DNS hỏng vì trước đây cùng tên này hoạt động trong Compose.

**Phân tích:** trên **default bridge** không nên mặc định có automatic container-name resolution như user-defined bridge. Compose tạo user-defined project network với service discovery theo tên service. Cần kiểm tra network mode/driver và `/etc/resolv.conf` trước khi so hai kết quả.

**Sửa đúng ở lab:** dùng user-defined bridge hoặc Compose network được quản lý theo dự án, kết nối các services cần giao tiếp theo least privilege. Không khôi phục `--link` legacy làm giải pháp kiến trúc mới.

**Nghiệm thu:** tên resolve đúng trên network chung, có thể TCP/HTTP tới service thật; không mở port ra Internet chỉ để làm DNS hoạt động.

## 24. Tình huống C — `localhost` và published host port bị nhầm

**Bối cảnh giả định:** `catalog` lắng nghe `0.0.0.0:8080` trong container, mapping `18080:8080` ra host. Trong container `api`, app lại cấu hình:

~~~text
CATALOG_URL=http://localhost:18080
~~~

**Phân tích:** `localhost` của `api` là chính container `api`; còn 18080 là cổng publish trên host, không phải container port catalog. `nslookup catalog` vẫn có thể trả IP hoàn toàn chính xác.

~~~text
Từ container api:
  nslookup catalog               -> IP backend
  GET http://localhost:18080/    -> refused (trong ví dụ)
  GET http://catalog:8080/       -> HTTP 200

Từ host (nếu publish/bind hợp lệ):
  GET http://localhost:18080/    -> HTTP 200
~~~

**Sửa:** cấu hình client dùng `http://catalog:8080` nếu hai services cùng network và HTTP/8080 đúng hợp đồng. **Nghiệm thu:** traffic container→container chạy trực tiếp theo network policy; không vô tình mở host port public.

## 25. Tình huống D — DNS đã trả IP, ứng dụng đích chưa ready

**Bối cảnh giả định:** `catalog` cần 30 giây khởi động dữ liệu, còn `api` gọi ngay khi network đã có endpoint.

~~~text
t=0s:  Docker tạo network và catalog container
t=3s:  api nslookup catalog -> A record có IP
t=4s:  api TCP connect catalog:8080 -> connection refused
t=35s: catalog log: listening on 0.0.0.0:8080
t=36s: api retry -> HTTP 200
~~~

**Phân tích:** name resolution đã thành công; **readiness/listener** mới là lớp lỗi. Docker DNS không chờ application HTTP sẵn sàng. Chỉ vì có `depends_on` đơn giản cũng không có nghĩa backend đã xử lý request được.

**Sửa có kiểm soát:** healthcheck phù hợp với ứng dụng, dependency condition được Compose version hỗ trợ, retry/backoff có giới hạn và deadline. Nếu request có side effects, bảo đảm idempotency. **Nghiệm thu:** cold-start/recreate nhiều lần không còn fail vì dependency chưa ready và không sinh retry storm.



## 26. Tình huống E — IP đã đổi, application còn cache địa chỉ cũ

**Bối cảnh giả định:** `catalog` được recreate, endpoint IP thay từ `172.20.0.5` sang `172.20.0.9`. `nslookup catalog` trong `api` trả IP mới, nhưng application log liên tục báo timeout khi kết nối IP cũ.

~~~text
Trước recreate:
  catalog IP = 172.20.0.5
Sau recreate:
  catalog IP = 172.20.0.9

Trong api tại t+60s:
  nslookup catalog -> 172.20.0.9

Application log:
  dial 172.20.0.5:8080: connection timed out
~~~

**Phân tích:** Docker DNS trả endpoint mới ở phép thử; app còn dùng **DNS cache, stale connection pool hoặc IP hardcode**. Không kết luận embedded resolver bị lỗi chỉ vì ứng dụng chưa đổi IP. Cần biết runtime/resolver thực, DNS caching policy, connection reuse, negative caching và app retry.

**Thay đổi:** chỉnh app re-resolution/reconnect policy hoặc rollout canary để đo lại, không restart tất cả production containers ngay. **Nghiệm thu:** khi recreate replicas, ứng dụng phục hồi kết nối tới endpoint mới và không tạo duplicate requests hoặc reconnect storm.

## 27. Tình huống F — `extra_hosts` che embedded DNS

**Bối cảnh giả định:** trong Compose `api` có entry tĩnh:

~~~yaml
services:
  api:
    image: your-approved-app-image
    extra_hosts:
      - "catalog:172.20.0.5"
~~~

Trong khi Docker DNS sau deploy trả IP mới `172.20.0.9`:

~~~text
/etc/hosts:
  172.20.0.5 catalog

getent hosts catalog -> 172.20.0.5
nslookup catalog     -> 172.20.0.9
App dial             -> 172.20.0.5
~~~

**Phân tích:** `getent` thường đi qua NSS và có thể ưu tiên `/etc/hosts`; `nslookup` hỏi DNS, nên chúng phản ánh **hai nguồn dữ liệu khác nhau**. Docker DNS có thể hoạt động bình thường. Nếu có aliases trùng trên network, cần kiểm tra thêm tên thực được phân giải.

**Thay đổi:** chỉ sau review, bỏ/sửa `extra_hosts` không còn phù hợp, dùng tên service/alias trong scope, kiểm cache ở app. **Nghiệm thu:** NSS và application chọn endpoint hợp lệ, những hosts overrides cần cho bảo mật/hạ tầng khác không bị mất.

## 28. Tình huống G — DNS nội bộ khỏe nhưng tên ngoài fail do upstream

**Bối cảnh giả định:** container `api` thuộc user-defined bridge gọi `catalog` bình thường, còn lookup `partner.internal.example` timeout sau thay VPN split-DNS policy.

~~~text
Container api /etc/resolv.conf:
  nameserver 127.0.0.11

nslookup catalog -> IP nội bộ
GET http://catalog:8080/ -> 200
nslookup partner.internal.example -> timeout

Upstream:
  Resolver doanh nghiệp cho private zone đổi sau VPN update
~~~

**Phân tích:** Docker embedded DNS có thể phục vụ tên nội bộ nhưng forwarding đến upstream hoặc egress DNS bị lỗi. Một public DNS resolver không hiểu private zone, nên đặt `dns: 8.8.8.8` để “chữa nhanh” có thể làm lộ private queries và làm split DNS tệ hơn.

**Điều tra:** upstream resolver thật, Docker daemon/container DNS options, VPN route, firewall UDP/TCP 53 hoặc transport thực, query name/type, timeout/retry. **Nghiệm thu:** external/private-zone names và internal service names đều hoạt động đúng policy; không làm rò dữ liệu ra resolver ngoài.

## 29. Tình huống H — Docker Desktop container gọi nhầm host thay vì service

**Bối cảnh giả định:** trên một máy Docker Desktop, có HTTP mock chạy **trực tiếp trên host** ở port 9000, còn ứng dụng trong container lại gọi `http://127.0.0.1:9000` và thất bại. Người vận hành thay thử `http://catalog:9000`, nhưng không có container `catalog`.

**Phân tích:** `127.0.0.1` trong container thường trỏ chính container. Trong môi trường Docker Desktop được hỗ trợ, `host.docker.internal` là cách tìm host gateway; còn `catalog` chỉ hợp lý cho một service/container đã được đăng ký trên network chung.

~~~text
Trong container (mode có namespace riêng):
  127.0.0.1:9000             -> chính container
  host.docker.internal:9000  -> host theo Docker Desktop/gateway setup
  catalog:8080               -> service catalog trên Docker network chung

Ba đích khác nhau; không thể thay tùy ý.
~~~

**Điều tra:** process thực chạy trên host hay container, host bind address, host firewall, Docker Desktop/Engine version, VPN/proxy và DNS scope. Linux native có thể cần cấu hình `host.docker.internal:host-gateway` phù hợp; không mặc định tên đặc biệt luôn có mặt.

**Sửa:** chọn đúng endpoint theo kiến trúc, hạn chế access và không dùng `--network host` hoặc publish port `0.0.0.0` diện rộng để che lỗi địa chỉ. **Nghiệm thu:** đúng source container truy cập đúng host hoặc service peer, TLS/HTTP đúng và không mở public exposure ngoài phạm vi.



## 30. Bài tập tự kiểm tra và đáp án

### Bài 1 — Resolver ở đâu?

Container `api` nằm trên user-defined bridge, `/etc/resolv.conf` có `nameserver 127.0.0.11`. Đây có phải public DNS server trên host mà mọi máy Internet đều truy vấn được không?

**Đáp án:** Không. `127.0.0.11` là địa chỉ Docker embedded DNS nhìn từ network namespace của container trong cách cấu hình đó. Không được dùng địa chỉ loopback này từ host hoặc container khác như một DNS public endpoint.

### Bài 2 — Tên service không tự là tên public

Một container resolve `catalog` thành IP nội bộ; laptop host chạy `nslookup catalog` không thấy. Có đủ kết luận Docker DNS lỗi không?

**Đáp án:** Không. Service name thường có phạm vi network Docker; host không mặc định tham gia embedded service discovery. Phải đo từ container nguồn của ứng dụng.

### Bài 3 — Compose service name và generated container name

Vì sao trong cấu hình ứng dụng nên dùng `http://catalog:8080` thay cho tên generated như `inventory-catalog-1`?

**Đáp án:** `catalog` là service name được Compose dùng làm tên khám phá trong network chung; generated container name có thể thay khi project/version/replica đổi. Service name ổn định hơn về mặt logic, nhưng vẫn phải có shared network và đúng listener.

### Bài 4 — Mạng bridge mặc định

Hai containers chạy `docker run` không khai báo network, cùng default `bridge`, không resolve được tên lẫn nhau. Điều gì cần kiểm tra?

**Đáp án:** Network mode/driver và sự khác nhau giữa default bridge với user-defined bridge. Không mặc định auto DNS container-name trên default bridge như Compose; dùng user-defined network được phê duyệt khi thiết kế yêu cầu service-name resolution.

### Bài 5 — Hai Compose projects

Project A có container `api` ở `a_default`, project B có `catalog` ở `b_default`. Cùng host có nghĩa client tự resolve được `catalog` không?

**Đáp án:** Không. Hai mạng khác scope; cần thiết kế network/gateway chung được duyệt, không dựa vào chỉ cùng Docker daemon/host.

### Bài 6 — Alias là global không?

Service catalog được alias `catalog-internal` chỉ trên `backend`. Container ở `frontend` không tham gia backend có thể dùng alias đó không?

**Đáp án:** Không mặc định. Alias gắn với endpoint/network scope, không xuất bản global DNS. Cần kiểm membership và security boundary.

### Bài 7 — `hostname` có tự là DNS record không?

Container `catalog` đặt `hostname: catalog-node`. Có chắc một container trên mọi network resolve `catalog-node` không?

**Đáp án:** Không. Hostname trong container không tự là một global service discovery entry. Dùng service name/network alias theo driver và kiểm đúng network.

### Bài 8 — Tại sao `localhost` không tìm container khác?

Ứng dụng trong `api` gọi `http://127.0.0.1:8080`, còn service ở `catalog`. Vì sao fail?

**Đáp án:** Loopback thường trỏ network namespace của `api`, không phải `catalog`. Trong user-defined shared network, dùng `catalog:8080` nếu đó là port/service đúng. Ngoại lệ là network modes chia sẻ namespace, nên kiểm `NetworkMode`.

### Bài 9 — Host port vs container port

Compose publish `18080:8080` cho catalog. Từ container api cùng network nên gọi `catalog:18080` hay `catalog:8080`?

**Đáp án:** `catalog:8080` vì 8080 là port service trong container. 18080 là published host port cho chặng host/external→container; không cần publish để internal peers liên lạc.

### Bài 10 — Ping được nhưng HTTP refused

`nslookup catalog` trả IP, `ping catalog` thành công nhưng `wget http://catalog:8080/` bị connection refused. Có nên sửa DNS?

**Đáp án:** Chưa. Name resolution và ICMP có thể bình thường, còn TCP refused có thể do listener chưa chạy, bind localhost, sai port hoặc firewall REJECT. Kiểm server listener và TCP/RST evidence.

### Bài 11 — Docker DNS trả IP nhưng HTTP 503

Nếu `wget http://catalog:8080/health` trả HTTP 503, có chắc service-name DNS lỗi không?

**Đáp án:** Không. Một HTTP responder đã trả status. Kiểm app/health/upstream/proxy logs, không sửa DNS nếu resolver đã đưa tới endpoint mong đợi.

### Bài 12 — NXDOMAIN

Trong `api`, `nslookup catalog` trả NXDOMAIN. Liệt kê ba nguyên nhân phù hợp.

**Đáp án:** Sai tên service/alias, không có network chung, hỏi resolver/namespace khác, hoặc endpoint chưa được đăng ký; còn phải xét search suffix/negative cache. Không tự khẳng định Docker daemon hỏng.

### Bài 13 — DNS timeout khác NXDOMAIN

Vì sao một query timeout không nên được ghi thành NXDOMAIN trong ticket?

**Đáp án:** NXDOMAIN là DNS negative answer xác định tên không tồn tại trong scope hỏi; timeout nghĩa không nhận phản hồi trong thời hạn. Chúng dẫn tới giả thuyết và kiểm tra khác nhau (scope/name so với resolver/network path).

### Bài 14 — `getent` thành công, `nslookup` thất bại

`getent hosts catalog` trả IP còn `nslookup catalog` không. Kiểm tra gì?

**Đáp án:** `/etc/hosts`, `/etc/nsswitch.conf`/NSS và app resolver policy. `getent` có thể dùng hosts file, `nslookup` thường hỏi DNS trực tiếp; hai công cụ không đồng nghĩa.

### Bài 15 — Ứng dụng thấy IP cũ sau recreate

`nslookup catalog` trả 172.20.0.9, app vẫn dial 172.20.0.5. Nên sửa gì trước?

**Đáp án:** Kiểm app DNS cache, connection pooling, hosts override và actual selected IP; không hardcode IP mới hoặc restart Docker daemon chỉ vì app chưa cập nhật.

### Bài 16 — Image không có `nslookup`

`docker exec api nslookup catalog` báo executable not found. Có thể kết luận DNS fail không?

**Đáp án:** Không. Lệnh chỉ cho thấy thiếu binary; dùng app telemetry, công cụ có sẵn hoặc debug image đã được duyệt và giải thích khác biệt resolver/config.

### Bài 17 — Debug container có tương đương hoàn toàn nguồn không?

Chạy một debug container gắn cùng Docker bridge với api và resolve thành công. Điều này đã chứng minh process api thật dùng cùng `/etc/hosts`, DNS cache và environment không?

**Đáp án:** Chưa. Debug container có namespace/hosts/resolv.conf/runtime cache khác; nó là phép đối chứng cùng network, không thay thế probe trong process/container thật.

### Bài 18 — Startup race

`catalog` DNS trả IP ở t=2 giây nhưng HTTP listener chỉ start ở t=30 giây. Tại t=3 giây TCP refused. Root cause ưu tiên?

**Đáp án:** Readiness/startup ordering và retry behavior, không phải DNS. Dùng healthcheck/ready gate và retry/backoff có giới hạn khi phù hợp.

### Bài 19 — `depends_on` đã đủ chưa?

Nếu Compose chỉ khai báo `depends_on: [catalog]`, có bảo đảm catalog API đã xử lý request được không?

**Đáp án:** Không. Điều đó thường liên quan start order; phải có healthcheck/`service_healthy` khi được hỗ trợ và app readiness/retry đúng hợp đồng.

### Bài 20 — Internal DNS OK nhưng external DNS fail

`nslookup catalog` pass, `nslookup partner.internal.example` timeout. Nên đổi nameserver cả hệ sang public DNS không?

**Đáp án:** Không. Kiểm Docker embedded DNS upstream forwarding, VPN split DNS/private zone, firewall egress và policy. Public resolver có thể không biết private zone, làm rò queries.

### Bài 21 — External DNS OK, internal name fail

`nslookup example.com` pass, `nslookup catalog` NXDOMAIN trong API. Đây có chứng minh internal name đúng và network bình thường không?

**Đáp án:** Không. External DNS success không đồng nghĩa service alias/network membership đúng. Inspect cả source/destination networks và alias.

### Bài 22 — IPv6 và AAAA

`dig catalog AAAA` không có đáp án nhưng `dig catalog A` trả IPv4. Có nhất thiết DNS lỗi không?

**Đáp án:** Không. Mạng/service có thể chỉ dùng IPv4. Cần thiết kế IPv6 của network và app requirements; đừng bật IPv6 toàn host không có căn cứ.

### Bài 23 — Docker Desktop host service

Từ container Docker Desktop, muốn gọi service chạy trực tiếp trên host. Có thể dùng `127.0.0.1` hay service name của container khác thay thế không?

**Đáp án:** Không mặc định. Trong Docker Desktop môi trường được hỗ trợ, `host.docker.internal` thường là tên chuyên cho host gateway; phải kiểm host listener/firewall. Container-to-container vẫn dùng service name/network chung.

### Bài 24 — Host Linux và `host.docker.internal`

Một container trên Linux Engine không resolve được `host.docker.internal`. Có phải Docker embedded DNS hỏng?

**Đáp án:** Không mặc định. Host gateway special name có thể cần explicit `--add-host ...:host-gateway` hoặc Compose config tùy version; nó không phải service name. Xác minh nền tảng và mục tiêu truy cập.

### Bài 25 — Một network alias được hai services dùng

Hai services đăng ký chung alias `api` trong một network. Có thể tin rằng request luôn tới một service cụ thể không?

**Đáp án:** Không. Cần thiết kế alias rõ và có cơ chế cân bằng/health/routing được xác minh; không phụ thuộc thứ tự DNS answers không bảo đảm.

### Bài 26 — Một service nhiều replicas

`nslookup catalog` trả nhiều IP. Có chứng minh toàn bộ replicas đều healthy và mọi HTTP request sẽ pass không?

**Đáp án:** Không. DNS discovery không thay application readiness/healthcheck. Phải thử đúng endpoint/route và có retry/circuit breaking phù hợp.

### Bài 27 — Swarm DNS khác Compose

Trong Swarm, tên service resolve về VIP thay vì task IP. Có nhất thiết là lỗi DNS không?

**Đáp án:** Không. Tùy endpoint mode và service/network configuration, VIP hoặc DNSRR là hành vi hợp lệ. Kiểm service mode/overlay, không áp kỳ vọng Compose bridge vào Swarm.

### Bài 28 — Capture tới `127.0.0.11`

`/etc/resolv.conf` trong container dùng `127.0.0.11`. Capture `tcpdump -ni eth0 port 53` không thấy query. Có chứng minh không có DNS request không?

**Đáp án:** Không. Query tới loopback resolver có thể đi qua `lo` trong namespace; capture ở eth0 không nhất thiết thấy. Kiểm vantage/driver/NAT và app query timing.

### Bài 29 — Docker host DNS khác container DNS

Host `dig catalog` trả NXDOMAIN; container `api` trả IP. Có cần sửa public DNS không?

**Đáp án:** Không. Container service names có scope mạng nội bộ Docker. Không public hóa một tên chỉ cần dùng giữa services.

### Bài 30 — Chính sách chỉnh sửa tối thiểu

Một alias sai ở một service đã được xác minh. Có nên restart Docker daemon, prune toàn bộ networks rồi cập nhật mọi containers không?

**Đáp án:** Không. Sửa đúng service/alias/Compose project với owner/canary/rollback, giữ network separation và test cả positive/negative controls, sau đó quan sát app kết nối thành công.



## 31. Mẫu biên bản điều tra phân giải tên giữa Docker containers

Dùng mẫu sau để ghi **bằng chứng theo từng lớp và từng namespace**, không chỉ ghi một kết quả `ping` hoặc `nslookup` từ host.

~~~text
INCIDENT:
Ticket / owner / UTC bắt đầu và cửa sổ tái hiện:
Triệu chứng từ ứng dụng (lỗi nguyên văn, retry, tỷ lệ):
Hostname/URL/port/protocol app đang sử dụng:
Docker Engine/Compose/Swarm/Desktop, OS, version/context:
Source service + container ID + image/runtime:
Destination service + container ID/replica/target:
Project/stack và environment (dev/staging/prod):
Có proxy/sidecar/service mesh hoặc mTLS không?

DNS FROM SOURCE:
Source network namespace và network mode:
Container /etc/resolv.conf (nameservers/search/ndots):
Container /etc/hosts / nsswitch.conf nếu có:
App DNS API/runtime, cache TTL/negative cache:
Query hostname nguyên văn, loại A hay AAAA:
getent/nslookup/dig output + UTC + RCODE + latency:
DNS server nào thực sự được hỏi?
Host DNS result (chỉ đối chứng, không thay source):
Có multiple answers, stale IP hoặc resolver mismatch không?

DOCKER NETWORK TOPOLOGY:
Source .NetworkSettings.Networks / network aliases:
Destination .NetworkSettings.Networks / network aliases:
Network chung nào? Driver/Scope/Internal flag:
Default bridge hay user-defined/Compose/overlay?
Compose project name và network name thực:
Service name/hostname/container_name/alias:
Có alias trùng hoặc nhiều replicas không?
Có network cross-project được phép hay L7 gateway?
NAT/bridge/veth, source và destination IP thực:
IPv4/IPv6 address family và routing nếu liên quan:

TRANSPORT / APPLICATION:
Actual IP được app chọn và selected TCP target port:
Source socket 5-tuple hoặc SNAT mapping:
Container port so với host-published port:
Listener bind (127.0.0.1, 0.0.0.0, :: hoặc IP cụ thể):
DNS pass? Route? TCP refused/timeout/connected?
PCAP DNS query/response, TCP SYN/SYN-ACK/RST:
TLS SNI/certificate/ALPN nếu cần:
HTTP Host/path/status hoặc gRPC status/trailers:
Service readiness/healthcheck/startup timeline:
Proxy/edge/selected backend logs và request ID:
Có image tool thiếu khiến test sai ngữ nghĩa không?

HYPOTHESIS:
Lớp lỗi đầu tiên có bằng chứng:
Điều chưa chứng minh và thiếu vantage:
Cách loại trừ vấn đề DNS vs route vs TCP vs app:
Ảnh hưởng một service/replica/IP/region hay toàn network?
Recent changes: deploy/recreate/scale/alias/DNS/VPN:
Những kết quả từ host khác kết quả trong container thế nào?

CHANGE / VALIDATION:
Thay đổi phạm vi hẹp đã phê duyệt và owner:
Ảnh hưởng network segmentation/firewall/security:
Canary, rollback, expected traffic behavior:
Positive test từ đúng source container/endpoint:
Negative controls ngoài source/network được phép:
Internal DNS, external/split DNS không regression:
TCP/TLS/HTTP hoặc gRPC nghiệp vụ thành công:
Startup/recreate, cache/retry và multi-replica tests:
Error rate/latency và thời gian theo dõi hậu kiểm:
Kết luận cuối và các giới hạn còn lại:
~~~

### 31.1. Ví dụ kết luận có bằng chứng

“09:00 UTC, container `api` thuộc Compose project `frontend` gọi `catalog:8080` và nhận `getaddrinfo ENOTFOUND catalog`. Container `api` có embedded resolver `127.0.0.11`, chỉ thuộc `frontend_default`; container `catalog` chỉ thuộc `backend_default`. Kiểm tra nội bộ từ `api` cho kết quả NXDOMAIN đối với `catalog`, trong khi tra external name vẫn thành công. Hai containers không có network chung, nên Docker service discovery không công bố `catalog` trong scope `frontend_default`. Chưa có cơ sở quy lỗi upstream DNS hoặc port 8080. Cần owner/security duyệt cách giao tiếp giữa projects qua L7 gateway hoặc network chung giới hạn, sau đó test DNS, TCP, HTTP và negative controls.”

### 31.2. Ví dụ kết luận có DNS pass nhưng service fail

“09:10 UTC, container `api` resolve `catalog` ra endpoint IP hợp lệ trên `inventory_backend`. TCP connect `catalog:8080` trả Connection refused trong 25 giây đầu sau deploy. Log container `catalog` chỉ bắt đầu listen `0.0.0.0:8080` tại t+30 s; từ t+32 s kết nối HTTP thành công. Dữ liệu ủng hộ readiness/startup race, **không phải lỗi DNS**. Phương án: healthcheck và retry có backoff, canary cold-start/recreate rồi xác minh p95/error rate.”

## 32. Checklist nghiệm thu

- [ ] Tiêu đề, phạm vi chương **Docker và container** và mục tiêu `NETWORK_TROUBLESHOOTING` đã được thể hiện.
- [ ] Ghi rõ **container nguồn thật** đang lookup, không chỉ host/Docker Desktop shell.
- [ ] Biết source container/process, project, namespace, hostname/port và UTC của lỗi.
- [ ] Xác định đúng network mode: user-defined bridge, default bridge, host, none, overlay hoặc driver khác.
- [ ] Đã kiểm tra membership và alias của **cả container nguồn lẫn đích**, tìm network giao nhau.
- [ ] Không dùng container names được Compose tạo động thay service name/alias ổn định.
- [ ] Phân biệt service name, hostname của container, network alias và DNS public record.
- [ ] Đã đọc `/etc/resolv.conf` từ container nguồn và hiểu `127.0.0.11` là resolver trong namespace tương ứng.
- [ ] Đã phân biệt `/etc/hosts`/NSS với raw DNS khi `getent` khác `nslookup`.
- [ ] Không xem lỗi `nslookup: not found` trong minimal image là DNS failure.
- [ ] Đã ghi query name, A/AAAA type, RCODE, DNS server, latency và kết quả ở cùng thời điểm.
- [ ] Phân biệt NXDOMAIN, NODATA, SERVFAIL và timeout; không gộp chúng thành “DNS down”.
- [ ] Có kiểm internal service DNS và external/upstream DNS **riêng** nếu phù hợp.
- [ ] Kiểm source route, network egress/internal flag, NAT/bridge/firewall khi DNS có IP nhưng TCP vẫn fail.
- [ ] Không nhầm container `localhost` với Docker host hoặc peer container.
- [ ] Đã so container port với host-published port; inter-container traffic không đòi publish host port.
- [ ] Xem listener/bind address và service readiness/healthcheck khi DNS pass nhưng TCP refused.
- [ ] Đã phân biệt DNS pass, TCP connect, TLS handshake và HTTP/gRPC status theo từng lớp.
- [ ] Nếu container có nhiều networks/replicas/aliases, đã kiểm các địa chỉ được trả và selected endpoint.
- [ ] Xem app cache/connection pooling/re-resolve khi endpoint mới nhưng ứng dụng còn dùng IP cũ.
- [ ] Không đồng nhất Docker Desktop host gateway với service-to-service DNS hoặc Linux native behavior.
- [ ] Với Swarm, kiểm endpoint VIP/DNSRR/overlay scope thay vì áp mặc định Compose bridge.
- [ ] Đã xem image minimal tools, debug container khác resolver/hosts/cache và quyền capture.
- [ ] Nếu dùng packet capture, chọn đúng namespace/interface; loopback DNS `127.0.0.11` có thể không hiện ở eth0.
- [ ] Bảo vệ Docker inspect/log/PCAP khỏi lộ IP nội bộ, environment secrets và dữ liệu nhạy cảm.
- [ ] Không restart toàn Docker daemon, prune network, tắt firewall hoặc thay DNS public diện rộng để thử một lỗi service alias.
- [ ] Các thay đổi có owner, approval, scope tối thiểu, canary, rollback và hậu kiểm.
- [ ] Positive tests ở đúng container pass, negative controls vẫn giữ cách ly mạng như thiết kế.
- [ ] Kiểm tra cả startup/cold-start, recreate, cache cũ, multi-replica nếu tình huống liên quan.
- [ ] Biên bản ghi rõ bằng chứng, giả thuyết chưa chứng minh và kết quả HTTP/gRPC nghiệp vụ chứ không dừng ở DNS answer.

**Nguyên tắc cốt lõi:** **DNS nội bộ Docker gắn với network scope và góc nhìn của container gọi, không phải một hệ thống tên toàn cục.** Muốn biết vì sao `api` không tìm thấy `catalog`, hãy kiểm **đúng container nguồn → resolver và hosts/NSS → network membership và alias → IP/route → TCP listener → TLS/HTTP**. Khi một tên resolve được nhưng kết nối không thành công, hãy chuyển sang dataplane/readiness/ứng dụng thay vì đổi DNS theo phỏng đoán. Khi tên không resolve, hãy tìm **đúng network, đúng service name và đúng resolver** trước khi chạm vào daemon, firewall hay DNS upstream. Mọi kết luận phải khớp thời điểm, container/network và endpoint đã quan sát, có hậu kiểm ứng dụng và giữ nguyên ranh giới bảo mật.


