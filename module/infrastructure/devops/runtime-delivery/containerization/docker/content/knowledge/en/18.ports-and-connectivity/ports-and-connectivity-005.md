# Ứng dụng lắng nghe trên loopback so với mọi giao diện trong container

Một lỗi Docker rất phổ biến là: **container đang chạy, ứng dụng trong container trả lời được khi truy cập `127.0.0.1`, lệnh `docker ps` vẫn cho thấy port mapping, nhưng gọi API từ máy host hoặc container khác lại nhận `Connection refused`**. Nguyên nhân có thể không nằm ở Dockerfile, firewall hay DNS mà ở địa chỉ IP **ứng dụng chọn để lắng nghe**.

Trên Linux, ứng dụng TCP/UDP có thể bind socket vào một địa chỉ cụ thể:

- `127.0.0.1`: giao diện loopback **của chính network namespace** đang chạy ứng dụng.
- `0.0.0.0`: **mọi địa chỉ IPv4 cục bộ** trong network namespace ấy (wildcard bind).
- Một địa chỉ cụ thể như `172.x.x.x`: chỉ socket trên địa chỉ đó, nếu địa chỉ tồn tại trong namespace.
- `::1` hoặc `::`: tương ứng với loopback IPv6 hoặc wildcard IPv6; hành vi dual-stack phải được kiểm tra riêng.

**Container trong mạng bridge thường có network namespace riêng.** Do đó, `127.0.0.1` bên trong container **không phải `127.0.0.1` trên host**, và cũng không phải `127.0.0.1` của container hàng xóm. Đặc biệt, khai báo `EXPOSE` hoặc `-p` **không tự thay đổi địa chỉ mà ứng dụng bind**.

Bài thuộc chương **Cổng và kết nối** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nắm chắc địa chỉ lắng nghe giúp viết Dockerfile và cấu hình Compose đúng, kiểm thử dịch vụ trước triển khai, giới hạn phạm vi truy cập, chẩn đoán lỗi bridge networking và tránh mở cổng ngoài ý muốn khi vận hành Docker Engine.

## 1. Ba địa chỉ dễ bị nhầm

Giả sử container `web` có IP `172.18.0.2` trên một user-defined bridge (IP chỉ minh họa) và ứng dụng dùng cổng TCP `8000`.

| Cấu hình bind của ứng dụng | Ý nghĩa trong container | Ai có thể kết nối tới socket đó trong điều kiện mạng bình thường? |
| --- | --- | --- |
| `127.0.0.1:8000` | Chỉ lắng nghe loopback IPv4 của container | Process trong **cùng network namespace**, dùng `127.0.0.1:8000` |
| `0.0.0.0:8000` | Lắng nghe mọi địa chỉ IPv4 cục bộ của container | Cùng namespace, và các máy/container có đường mạng/quyền truy cập tới IP container ở cổng 8000 |
| `172.18.0.2:8000` | Lắng nghe một địa chỉ IPv4 cụ thể của container | Đích `172.18.0.2:8000`; không nhất thiết trả lời qua loopback |
| `::1:8000` | Loopback IPv6 (viết URL thường là `[::1]:8000`) | Process cùng namespace qua IPv6 loopback |
| `[::]:8000` | Wildcard IPv6 | Các địa chỉ IPv6 cục bộ; có nhận IPv4-mapped connections hay không phụ thuộc socket và OS |

**`0.0.0.0` không phải một IP đích để client gọi tới qua mạng.** Nó là ký hiệu wildcard khi server **bind**. Client phải gọi một địa chỉ có thể định tuyến như DNS service, IP container, địa chỉ host được publish hoặc `127.0.0.1` trong đúng namespace.

### 1.1. Loopback thuộc network namespace nào?

~~~mermaid
flowchart LR
    subgraph Host["Docker host"]
        H["Host loopback<br/>127.0.0.1"]
        subgraph NS1["Container web - network namespace A"]
            LA["lo: 127.0.0.1"]
            EA["eth0: 172.18.0.2"]
            APP["Server TCP :8000"]
        end
        subgraph NS2["Container client - network namespace B"]
            LB["lo: 127.0.0.1"]
            EB["eth0: 172.18.0.3"]
        end
    end
    LB -.->|"localhost = chính client"| LB
    EB -->|"web:8000 → 172.18.0.2"| EA
    LA --> APP
    EA -.->|"Chỉ kết nối được nếu server bind địa chỉ này hoặc wildcard"| APP
~~~

Mỗi network namespace có bộ interface, địa chỉ, route và cổng lắng nghe riêng. Vì thế:

- Bên trong container `web`, gọi `http://127.0.0.1:8000` là gọi tới **chính web**.
- Bên trong container `client`, cùng URL `http://127.0.0.1:8000` gọi tới **chính client**, không gọi web.
- Từ host, `http://127.0.0.1:8000` chỉ truy cập cổng 8000 của **host**, trừ khi Docker đã publish/forward tới service ở container theo cấu hình.
- Từ container `client`, `http://web:8000` có thể truy cập service `web` nhờ DNS trong **cùng user-defined Docker network**, nếu server lắng nghe ở địa chỉ mà mạng chuyển tới và các chính sách cho phép.

Network namespace là một cơ chế quan trọng của container; không phải mọi chế độ Docker đều tách namespace theo cùng cách. Mục 10 nói về `host` network và chia sẻ namespace.

### 1.2. Lệnh lắng nghe không giống lệnh kết nối

Trên một server, `bind("0.0.0.0", 8000)` có nghĩa nhận kết nối tới những IPv4 cục bộ phù hợp. Trên một client, URL `http://0.0.0.0:8000` **không phải địa chỉ dịch vụ đáng tin cậy** để sử dụng trong kết nối thực tế; hãy chọn loopback, DNS hoặc IP cụ thể.

Điều này cũng đúng với cấu hình framework:

~~~text
Server listen address = 0.0.0.0
Client destination    = http://web:8000 hoặc http://127.0.0.1:18085
~~~

Hãy đặt riêng hai loại giá trị trong config: **địa chỉ bind** của server và **địa chỉ endpoint** của client.

## 2. Phân biệt địa chỉ bind trong container và địa chỉ publish trên host

Xét lệnh:

~~~bash
docker run -d \
  --name web-demo \
  -p 127.0.0.1:18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0 --directory /tmp
~~~

Có **hai cấp cấu hình độc lập**:

1. **Server trong container:** `--bind 0.0.0.0` làm Python lắng nghe mọi IPv4 của **container**, trên cổng `8000`.
2. **Docker trên host:** `-p 127.0.0.1:18085:8000` publish cổng container `8000` qua **host loopback** tại cổng `18085`.

~~~mermaid
flowchart LR
    HC["Client trên Docker host<br/>127.0.0.1:18085"] --> HP["Published host port<br/>127.0.0.1:18085"]
    HP -->|"Docker chuyển tiếp"| IP["Container eth0<br/>172.18.x.x:8000"]
    IP --> APP["Server bind 0.0.0.0:8000"]
    OUT["Máy ngoài host"] -.->|"Không được publish trên host public IP"| HP
~~~

Trong môi trường bridge thông thường, Docker xử lý việc publish port bằng cơ chế NAT/proxy hoặc quy tắc mạng tương ứng. Đường truyền tới container được hướng về **địa chỉ trên interface mạng của container**, không phải tự biến thành một kết nối tới `127.0.0.1` trong namespace của container. Vì vậy, một ứng dụng chỉ bind `127.0.0.1` trong container thường **không nhận được kết nối** đi qua cổng `-p`.

### 2.1. So sánh bốn cấu hình

| Bind của ứng dụng | Publish của Docker | Kết nối host tới published port | Kết nối từ container cùng bridge tới IP/service name |
| --- | --- | --- | --- |
| `127.0.0.1:8000` | `-p 127.0.0.1:18085:8000` | **Thường thất bại** vì app chỉ nghe loopback container | **Thường thất bại** vì đích là IP bridge container |
| `0.0.0.0:8000` | `-p 127.0.0.1:18085:8000` | Có thể thành công từ host loopback | Có thể thành công qua `web:8000` trong cùng mạng |
| `0.0.0.0:8000` | `-p 18085:8000` | Có thể thành công qua các địa chỉ host mà Docker publish | Có thể thành công qua `web:8000` |
| `0.0.0.0:8000` | Không `-p` | Không tự có host published port; một số đường truy cập trực tiếp tới container IP vẫn tùy topology | Có thể thành công trong cùng bridge network nếu chính sách cho phép |

Các bảng nói về **network bridge thông thường**. Firewall, Docker network isolation, rootless networking, IP forwarding, Docker Desktop, IPv6 và cấu hình daemon có thể thay đổi đường đi gói tin. **Server bind `0.0.0.0` không bảo đảm dịch vụ tự có thể truy cập từ Internet**; còn cần đường mạng, published port, chính sách bảo mật và firewall phù hợp.

### 2.2. Vì sao host-side 127.0.0.1 và container-side 127.0.0.1 khác nhau?

~~~text
-p 127.0.0.1:18085:8000       -> host bind address + host port + container port
python ... --bind 0.0.0.0      -> app bind address BÊN TRONG container
~~~

Hai địa chỉ nằm **ở hai network namespaces khác nhau**. Để một web app phục vụ client cùng mạng Docker, thường bind `0.0.0.0` **trong container**, rồi publish cổng trên **host loopback** nếu chỉ cần người dùng trên máy phát triển truy cập.

Đây là mẫu vừa hoạt động vừa giảm phạm vi public exposure khi phát triển:

~~~bash
docker run -p 127.0.0.1:18085:8000 IMAGE \
  SERVER_COMMAND --host 0.0.0.0 --port 8000
~~~

`IMAGE` và `SERVER_COMMAND` chỉ là placeholder. Cú pháp option của server phụ thuộc framework; không phải server nào cũng có `--host`.

### 2.3. -p 18085:8000 có thể mở trên nhiều interface host

Khi bỏ host IP:

~~~bash
docker run -p 18085:8000 IMAGE
~~~

Docker Engine thường publish trên **mọi host interface được cấu hình mặc định** (thường `0.0.0.0`, và có thể liên quan IPv6). Vì vậy người khác trong LAN hoặc Internet có thể tiếp cận nếu route, firewall, security group và network policy cho phép.

Để giới hạn ở host khi phát triển, chỉ rõ:

~~~bash
docker run -p 127.0.0.1:18085:8000 IMAGE
~~~

Đây là biện pháp giảm phạm vi truy cập, nhưng **không thay thế firewall và xác thực**. Tùy phiên bản Docker và cấu hình mạng, chính sách localhost publishing có các trường hợp biên; với môi trường yêu cầu an toàn cao, cần kiểm tra thực tế cả từ máy khác và ở tầng firewall.

## 3. EXPOSE không làm ứng dụng tự lắng nghe

Trong Dockerfile:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "127.0.0.1"]
~~~

Dù image có `EXPOSE 8000`:

- `EXPOSE` là **metadata** chỉ ra cổng/protocol dự kiến của ứng dụng.
- `EXPOSE` không chạy server, không cấu hình socket, không sửa `127.0.0.1` thành `0.0.0.0`.
- `EXPOSE` không tự tạo published port trên host.
- Nếu server chỉ bind loopback container, `-p 18085:8000` không tự khiến dịch vụ reachable từ host.

`docker run -P` có thể publish **những cổng image đã khai báo EXPOSE** tới các host ports được chọn tự động, tùy backend và cấu hình. Nhưng `-P` cũng **không thay đổi địa chỉ bind** bên trong ứng dụng.

### 3.1. Cổng TCP/UDP và đúng protocol

TCP và UDP là hai protocol khác nhau. Mặc định `-p 18085:8000` là TCP. Nếu ứng dụng dùng UDP, cần publish tương ứng:

~~~bash
docker run -p 127.0.0.1:18123:8123/udp IMAGE
~~~

Dòng trên minh họa cú pháp, **không có server UDP cụ thể** trong bài. Đổi protocol publish không sửa sai địa chỉ bind; ứng dụng cũng phải thực sự lắng nghe đúng TCP/UDP và đúng IP version.

### 3.2. Không gộp địa chỉ bind với địa chỉ client gọi tới

Một ứng dụng có thể hiển thị log:

~~~text
Listening on 0.0.0.0:8000
~~~

Điều đó có nghĩa socket wildcard đã được bind, **không có nghĩa người dùng phải nhập `http://0.0.0.0:8000`**. Client trên host có thể gọi `http://127.0.0.1:18085` nếu đã publish, còn container khác gọi `http://web:8000` trên cùng mạng Docker.

## 4. Thực hành: chứng minh loopback chỉ nhận kết nối nội bộ

Thực hành này dùng **Python HTTP server có sẵn trong image**. Không cần viết Dockerfile hay tạo tệp; server chỉ phục vụ thư mục `/tmp` của container. Nó dành cho **học tập**, không phải HTTP server production.

Yêu cầu: Docker Engine đang chạy Linux containers, quyền dùng Docker CLI, image `python:3.13-alpine` và `busybox:1.36`, cổng host TCP `18085` còn trống. Lệnh theo Bash/Linux/macOS/WSL; trên PowerShell có thể cần điều chỉnh quote của câu lệnh `python -c`.

### 4.1. Chuẩn bị mạng riêng cho thí nghiệm

Kiểm tra không có network hoặc container cùng tên thuộc công việc khác:

~~~bash
docker network inspect portbind-lab-005
docker ps -a --filter name=portbind-
~~~

Nếu trùng tên đang được dùng, hãy **đổi tên thí nghiệm nhất quán** thay vì xóa tài nguyên của người khác.

Tạo một user-defined bridge:

~~~bash
docker network create portbind-lab-005
docker network inspect portbind-lab-005
~~~

User-defined bridge cho phép Docker cung cấp DNS nội bộ, nhờ đó container cùng mạng có thể gọi nhau bằng tên container/service khi cấu hình cho phép.

### 4.2. Giai đoạn A: Python chỉ bind 127.0.0.1 trong container

~~~bash
docker run -d \
  --name portbind-loopback-005 \
  --network portbind-lab-005 \
  -p 127.0.0.1:18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1 --directory /tmp
~~~

Thử truy cập từ **chính container** bằng thư viện Python chuẩn:

~~~bash
docker exec portbind-loopback-005 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3).status)'
~~~

Nếu server đã sẵn sàng, đầu ra là:

~~~text
200
~~~

Kết quả `200` xác nhận server đã nhận yêu cầu trên **loopback của container**. Nếu tiến trình vừa mới khởi chạy và chưa sẵn sàng, xem log hoặc thử lại sau khi xác nhận server đã bind; lỗi tức thời tại khởi động không tự chứng minh cấu hình sai.

### 4.3. Cũng lệnh đó nhưng gọi từ host

Trên máy có thể truy cập **host chạy Docker daemon**:

~~~bash
docker ps --filter name=portbind-loopback-005
docker port portbind-loopback-005

curl -v --max-time 3 http://127.0.0.1:18085/
~~~

`docker port` có thể cho biết published port tương tự:

~~~text
8000/tcp -> 127.0.0.1:18085
~~~

Nhưng `curl` từ host **thường thất bại**, do server chỉ lắng nghe `127.0.0.1:8000` bên trong container, trong khi Docker chuyển tiếp tới **IP bridge của container**.

Một số môi trường Docker Desktop, daemon remote hoặc network đặc biệt có cách chuyển tiếp khác; đây là hành vi điển hình cần hiểu và kiểm chứng trên platform thực. Nếu Docker daemon ở máy từ xa, `127.0.0.1` trên laptop chạy CLI **không phải** loopback của host daemon, nên test host cần chạy ở đúng nơi hoặc qua tunnel phù hợp.

**Không kết luận rằng cổng đã hoạt động chỉ vì `docker ps` hiển thị mapping.** Mapping mô tả ý định publish, không chứng minh ứng dụng đang nhận request tại địa chỉ mạng đích.

### 4.4. Thử từ container khác trong cùng bridge

~~~bash
docker run --rm \
  --network portbind-lab-005 \
  busybox:1.36 \
  wget -qO- -T 3 http://portbind-loopback-005:8000/
~~~

Trong user-defined bridge, tên `portbind-loopback-005` được phân giải tới IP interface của container server. Nhưng server không bind IP đó, nên yêu cầu **thường lỗi connection refused hoặc timeout** tùy mạng/firewall.

Không dùng `127.0.0.1:8000` ở container `busybox` để thử gọi web: URL đó chỉ trỏ tới **chính container busybox**, và cũng không đến server mong muốn.

### 4.5. Kiểm tra log và cấu hình

~~~bash
docker logs --tail 20 portbind-loopback-005

docker inspect portbind-loopback-005 \
  --format 'Ports={{json .NetworkSettings.Ports}}'

docker inspect portbind-loopback-005 \
  --format 'NetworkMode={{.HostConfig.NetworkMode}}'
~~~

Thông tin Docker Engine cho thấy port publishing và network mode, nhưng **không phải nguồn duy nhất cho biết server đã bind socket cụ thể**. Cần kết hợp kết quả truy cập tại từng địa chỉ và nếu có công cụ thì kiểm tra socket đang listen bên trong namespace.

Dọn container giai đoạn A trước khi dùng lại host port:

~~~bash
docker rm -f portbind-loopback-005
~~~

## 5. Thực hành tiếp: bind 0.0.0.0 và kiểm chứng từ ba vị trí

Giữ nguyên network `portbind-lab-005` rồi chạy server mới, khác duy nhất ở địa chỉ bind:

~~~bash
docker run -d \
  --name portbind-all-005 \
  --network portbind-lab-005 \
  -p 127.0.0.1:18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0 --directory /tmp
~~~

### 5.1. Từ bên trong container

~~~bash
docker exec portbind-all-005 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3).status)'
~~~

Output mong đợi:

~~~text
200
~~~

Vì wildcard IPv4 bao gồm địa chỉ loopback IPv4 của namespace, lệnh nội bộ tiếp tục hoạt động.

### 5.2. Từ host qua published port

~~~bash
curl -fsS --max-time 5 http://127.0.0.1:18085/
~~~

Thông thường nhận được trang liệt kê thư mục rỗng/tài nguyên trong `/tmp` với HTTP 200. Đây là **host port 18085**, khác **container port 8000**. Địa chỉ bind `0.0.0.0` trong container không làm host tự có cổng 8000.

### 5.3. Từ container khác trong cùng bridge

~~~bash
docker run --rm \
  --network portbind-lab-005 \
  busybox:1.36 \
  wget -qO- -T 5 http://portbind-all-005:8000/
~~~

Yêu cầu thường thành công vì tên server phân giải tới IP bridge của container đang lắng nghe `0.0.0.0:8000`.

**Mấu chốt:** Container khác gọi **container port 8000**, không gọi published **host port 18085**. Trong mạng bridge dùng chung, trao đổi container-to-container thường không yêu cầu `-p`; cổng publish chủ yếu phục vụ truy cập từ bên ngoài Docker network qua host, với các ngoại lệ về routing/policy tùy cấu hình.

### 5.4. So sánh kết quả

| Phép thử | Bind `127.0.0.1` trong server | Bind `0.0.0.0` trong server |
| --- | --- | --- |
| `docker exec` gọi `127.0.0.1:8000` | Thành công | Thành công |
| Host gọi `127.0.0.1:18085` có publish | Thường thất bại | Thường thành công |
| Container khác gọi `portbind-...:8000` | Thường thất bại | Thường thành công |
| `docker port` báo mapping | Có | Có |
| Server tự có bảo mật/xác thực? | Không, bind loopback là giới hạn reachability | Không, cần auth/policy khi phù hợp |

Kết thúc thực hành:

~~~bash
docker rm -f portbind-all-005
docker network rm portbind-lab-005
~~~

Chỉ xóa tài nguyên do bài thực hành tạo. Nếu Docker từ chối xóa network vì còn endpoints, kiểm tra và dọn đúng container thí nghiệm; không dùng lệnh `docker network prune` trên host chung.

## 6. Docker Compose: truy cập bằng tên service, không phải localhost

Trong Compose, các service cùng default network thường có thể gọi nhau bằng **tên service**. Ví dụ:

~~~yaml
services:
  web:
    image: python:3.13-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    ports:
      - "127.0.0.1:18086:8000"

  probe:
    image: busybox:1.36
    command:
      - wget
      - -qO-
      - http://web:8000/
~~~

**Phân biệt ba địa chỉ:**

- `--bind 0.0.0.0`: Python mở server trên các IPv4 của container `web`.
- `127.0.0.1:18086:8000`: Docker publish host loopback port 18086 đến container port 8000.
- `http://web:8000/`: service `probe` truy cập web **qua Docker DNS và network nội bộ**, không qua host loopback/published port.

Chạy kiểm tra theo thứ tự:

~~~bash
docker compose config
docker compose up -d web
docker compose ps
docker compose run --rm --no-deps probe
~~~

Nếu web chưa sẵn sàng ngay sau `up`, probe có thể lỗi trong lần chạy đầu. Hãy kiểm tra `docker compose logs web` và thử lại sau khi web trả lời, hoặc thêm một cơ chế readiness/healthcheck có kiểm soát. `depends_on` chỉ đặt thứ tự theo điều kiện được cấu hình, không tự bảo đảm mọi dịch vụ sẵn sàng.

Từ Docker host, thử:

~~~bash
curl -fsS http://127.0.0.1:18086/
~~~

Dọn project thí nghiệm bằng `docker compose down`; câu lệnh này chỉ nên dùng từ **đúng project Compose vừa tạo**.

### 6.1. Nếu sửa --bind 127.0.0.1 trong Compose?

Nếu đổi command của service web thành:

~~~yaml
command: ["python", "-m", "http.server", "8000", "--bind", "127.0.0.1", "--directory", "/tmp"]
~~~

`probe` gọi `web:8000` **thường không thành công**: DNS vẫn giải quyết đúng tên, TCP vẫn đi tới IP container, nhưng server chỉ nghe loopback trong namespace `web`. Host port `18086` cũng có thể báo lỗi. Đây là lỗi **bind address**, không phải DNS Compose.

### 6.2. expose không có nghĩa publish port ra host

Compose có thuộc tính:

~~~yaml
services:
  web:
    image: python:3.13-alpine
    expose:
      - "8000"
~~~

`expose` mô tả cổng dự kiến phục vụ cho liên lạc container/network nhưng **không publish host port**. Trong user-defined bridge thông thường, container cùng network có thể truy cập các cổng ứng dụng đang lắng nghe dù không có mục `expose` riêng; điều quyết định là socket server, route và chính sách truy cập.

`expose` **không làm server tự khởi động** và **không đổi loopback thành wildcard**.

### 6.3. Host published port và container service port khác nhau

Giả sử Compose dùng:

~~~yaml
ports:
  - "127.0.0.1:18086:8000"
~~~

Thì:

| Client ở đâu? | URL phù hợp |
| --- | --- |
| Trên Docker host | `http://127.0.0.1:18086` |
| Trong service `probe` cùng Docker network | `http://web:8000` |
| Trong chính container `web` | `http://127.0.0.1:8000` |
| Từ thiết bị ngoài host | Không mặc nhiên truy cập được host-loopback port này |

Nếu Docker Engine chạy remote, địa chỉ loopback từ laptop có thể khác loopback của host daemon. Với Docker Desktop, lớp forwarding của VM có thể giúp truy cập host port từ hệ điều hành desktop, nhưng vẫn phải xác minh địa chỉ/port thực tế.

## 7. Framework thường có tùy chọn host/bind khác nhau

Lỗi cấu hình phổ biến là giữ **development default** của framework trong container, khiến ứng dụng chỉ lắng nghe loopback.

| Công cụ/runtime | Ví dụ chạy cho mạng container | Lưu ý |
| --- | --- | --- |
| Python HTTP server | `python -m http.server 8000 --bind 0.0.0.0` | Chỉ phù hợp demo; Python `http.server` không dành cho production |
| Flask development server | `flask run --host=0.0.0.0 --port=5000` | Không dùng development server cho production |
| Uvicorn | `uvicorn main:app --host 0.0.0.0 --port 8000` | Cần cài Uvicorn và module ASGI `main:app` thực tế |
| Node.js | `server.listen(3000, "0.0.0.0")` | Cú pháp JS trong ứng dụng, phải có biến `server` |
| Vite dev server | `vite --host 0.0.0.0` | Dev-only; cẩn thận mở công cụ dev ra mạng |
| Django development server | `python manage.py runserver 0.0.0.0:8000` | Không dành cho production |
| Java/Spring Boot | `server.address=0.0.0.0` nếu framework/config yêu cầu | Cần phân biệt server HTTP với management/actuator port |
| Go `net/http` | `http.ListenAndServe(":8080", handler)` | Địa chỉ rỗng trước dấu `:` thường có nghĩa wildcard theo Go/OS |
| Nginx | `listen 80;` hoặc cấu hình cụ thể | Tùy địa chỉ/protocol trên directive `listen` |

**Không áp dụng máy móc tùy chọn của framework này sang framework khác.** Hãy tìm **địa chỉ bind thực tế** trong cấu hình ứng dụng và xem startup log, socket đang listen hoặc kiểm tra kết nối từ đúng namespace.

Nếu server có nhiều listener (API, metrics, admin, debug), **mỗi listener phải được đánh giá riêng**. Ví dụ: API public bind `0.0.0.0` và management endpoint chỉ bind `127.0.0.1` là một thiết kế có chủ đích; không nên đổi mọi endpoint sang wildcard chỉ vì một cổng bị lỗi.

## 8. IPv4 wildcard 0.0.0.0 không đồng nghĩa IPv6 wildcard ::

Những địa chỉ sau là hai nhóm khác nhau:

~~~text
127.0.0.1    loopback IPv4
0.0.0.0      wildcard IPv4
::1          loopback IPv6
::           wildcard IPv6
~~~

Khi ứng dụng bind `0.0.0.0:8000`, nó lắng nghe **IPv4**. Điều đó **không tự chứng minh** ứng dụng đang nhận yêu cầu trên IPv6.

Với IPv6:

~~~text
http://[::1]:8000/
http://[2001:db8::10]:8000/
~~~

Dấu ngoặc vuông là cú pháp URL cần dùng để phân biệt địa chỉ IPv6 với dấu hai chấm ngăn cổng.

Một socket bind vào `::` có thể hỗ trợ IPv6 và tùy cấu hình kernel/socket `IPV6_V6ONLY` có thể hoặc không tiếp nhận các kết nối IPv4-mapped. **Không nên dựa vào dual-stack ngầm định** khi triển khai nhiều môi trường.

### 8.1. Kiểm tra IPv4 và IPv6 riêng

Từ nơi có thể truy cập đúng endpoint:

~~~bash
curl -4 -v http://127.0.0.1:18085/
curl -6 -v http://[::1]:18085/
~~~

Hai lệnh chỉ là phép thử **nếu dịch vụ thật sự được publish/cấu hình tương ứng cho IPv4 và IPv6**. Kết quả khác nhau không nhất thiết do Docker hỏng: có thể vì server chỉ bind IPv4, host chỉ publish IPv4, Docker IPv6 networking chưa bật hoặc firewall khác nhau.

### 8.2. Đừng nhầm kết quả DNS localhost

Trên một số hệ điều hành, `localhost` có cả `127.0.0.1` và `::1`. Một client có thể thử IPv6 trước. Nếu server chỉ nghe IPv4, kết nối tới `::1` thất bại trong khi `127.0.0.1` thành công.

Trong bước chẩn đoán, dùng **IP literal và `curl -4/-6`** để tách vấn đề IPv4/IPv6 trước khi kết luận ứng dụng lỗi.

## 9. Healthcheck qua 127.0.0.1 có thể “khỏe” nhưng không reachable

Một container có thể có healthcheck như sau:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s \
  CMD wget -qO- http://127.0.0.1:8000/healthz || exit 1
~~~

Nếu image có `wget` và ứng dụng thực sự cung cấp `/healthz`, healthcheck này kiểm tra **server từ bên trong cùng container**.

Điểm mạnh: nó xác minh tiến trình có trả lời trên loopback. Nhưng hạn chế là **server chỉ bind `127.0.0.1` vẫn vượt qua phép thử**, trong khi host/container khác không kết nối được qua mạng bridge.

Do đó:

- **Liveness check nội bộ:** server có hoạt động ở loopback không?
- **Readiness/connectivity check:** client ở network khác có thực sự gọi được endpoint dự kiến không?
- **External verification:** published port, ingress/load balancer, firewall, TLS, auth có hoạt động không?

Đây là **những câu hỏi khác nhau**. Không dùng một healthcheck nội bộ duy nhất làm bằng chứng ứng dụng sẵn sàng phục vụ người dùng bên ngoài.

### 9.1. Khi cần mô phỏng client thật

Trong CI, có thể tạo một helper container **trên cùng Docker network** để gọi `http://service:PORT/healthz`, hoặc kiểm tra từ host qua published port. Bài thực hành phần 4–5 minh họa điều đó.

Một kiểm tra đáng tin cậy cần xác định:

1. Client được chạy ở network namespace nào?
2. Địa chỉ nào được dùng để kết nối (loopback, DNS service, host)?
3. Đích thực tế đi vào địa chỉ IP và port nào?
4. Server đang bind địa chỉ đó hay wildcard tương thích không?
5. Firewall/network policy/authorization có cho phép lưu lượng không?

## 10. Các chế độ network đặc biệt thay đổi ý nghĩa localhost

Các phần trên giả định container dùng **bridge network với namespace riêng**. Có những trường hợp ngoại lệ quan trọng.

### 10.1. --network host

Trên Linux Docker Engine khi dùng host networking:

~~~bash
docker run --rm --network host \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1 --directory /tmp
~~~

Container **chia sẻ network namespace của host**, nên `127.0.0.1` trong container có thể chính là loopback của host. Không dùng `-p` như với bridge; published ports không có ý nghĩa tương tự khi dùng host networking. Đây là hành vi khác hẳn bảng bridge networking.

**Không chạy lệnh ví dụ trên trên host sản xuất/máy dùng chung khi chưa có quyền**, vì nó lắng nghe port host thực và có thể xung đột dịch vụ. Docker Desktop có hỗ trợ host networking với điều kiện/phiên bản và cấu hình riêng; không tự suy từ Linux Engine thuần sang mọi Desktop.

Host networking cũng giảm cách ly mạng của container, nên cần đánh giá quyền/port/firewall theo mô hình host.

### 10.2. Chia sẻ network namespace giữa hai container

Docker cho phép một container dùng network namespace của container khác thông qua chế độ như:

~~~bash
docker run --rm \
  --network container:TEN_CONTAINER_DICH \
  busybox:1.36 \
  wget -qO- http://127.0.0.1:8000/
~~~

Nếu container đích đang chạy server chỉ bind `127.0.0.1:8000`, helper dùng **cùng namespace** nên có thể gọi được loopback đó. Đây là ngoại lệ hữu ích cho debug hoặc mô hình sidecar có chủ đích; không chứng minh hai container ở **hai namespaces riêng** cũng truy cập được.

Trong Compose, có mô hình `network_mode: "service:web"` để chia sẻ namespace khi được hỗ trợ, nhưng không phù hợp với tất cả cách publish ports/mạng. Không dùng một container helper chia sẻ namespace làm phép thử duy nhất khi mục tiêu là kiểm tra truy cập từ **client bên ngoài namespace**.

### 10.3. Docker rootless, Desktop và proxy

Docker rootless hoặc Docker Desktop có thể thêm lớp port forwarding/virtualization ngoài mạng bridge truyền thống. Câu hỏi chẩn đoán vẫn giống nhau: **ứng dụng bind ở đâu, port forwarding hướng đến đâu và client xuất phát từ namespace nào?**

Khi gặp hành vi khác với ví dụ, kiểm tra Docker context, network driver, mode rootless, proxy/VM và phiên bản công cụ thay vì lập tức kết luận ý nghĩa của `127.0.0.1` đã thay đổi trên mọi container.

## 11. Bảo mật: làm sao để vừa reachable vừa không mở quá rộng?

**Bind `0.0.0.0` trong container** thường cần cho service nhận traffic từ container khác/qua published port, nhưng không đồng nghĩa phải mở dịch vụ ra Internet.

Các lớp kiểm soát có mục đích khác nhau:

| Lớp | Ví dụ | Tác dụng |
| --- | --- | --- |
| App bind address | `0.0.0.0:8000` trong container | Cho phép server nhận gói tới interface IPv4 của container |
| Host port binding | `-p 127.0.0.1:18085:8000` | Giới hạn host-published endpoint vào host loopback |
| Docker network isolation | User-defined bridge riêng cho các service | Thu hẹp container nào có đường mạng trực tiếp tới service |
| Firewall/security group | Luật trên host, cloud hoặc router | Lọc traffic tới host/port |
| Authentication/authorization | Token/session/mTLS theo ứng dụng | Kiểm soát ai được sử dụng API |
| TLS/proxy/ingress | Reverse proxy termination và routing | Bảo vệ transport, routing và policy ở ingress |
| Runtime policy | User non-root, cap drop, network policy, resource limits | Hạn chế tác động khi ứng dụng bị khai thác |

### 11.1. Không dùng 127.0.0.1 để thay thế xác thực

Chỉ bind loopback **giới hạn reachability theo namespace**, không tự xác thực ai đang kết nối. Trong cùng network namespace có thể có nhiều tiến trình, và người có đủ đặc quyền host/container vẫn có thể truy cập.

Một service admin/debug chỉ dành cho operator có thể được bind loopback và truy cập qua tunnel được kiểm soát, nhưng vẫn nên có **authorization, audit và bảo vệ dữ liệu** nếu rủi ro đòi hỏi.

### 11.2. Không để dev server public chỉ vì cần test

Các framework dev server thường có debugger, stack trace, auto-reload hoặc endpoint bổ sung. Đổi bind thành `0.0.0.0` và publish mọi host interface **có thể lộ các khả năng không dành cho production**.

Khi phát triển, một cấu hình thực dụng là:

~~~text
Ứng dụng trong container: 0.0.0.0:8000
Docker host publish:      127.0.0.1:18085 -> 8000
Client trên host:         http://127.0.0.1:18085
Client cùng bridge:       http://web:8000
~~~

Nếu ứng dụng dành cho production, dùng server runtime phù hợp, TLS/ingress, giới hạn mạng và các cơ chế xác thực cần thiết; không dùng Python `http.server` trong bài thực hành như production server.

### 11.3. Firewall Docker và cloud cần được kiểm tra thực tế

Docker có thể quản lý các quy tắc packet filtering/NAT để triển khai published ports. Trên một số hệ thống, rule Docker tương tác với firewall frontend của host theo cách không hiển nhiên. Do đó **không xem giao diện firewall đang “đóng” là bằng chứng duy nhất rằng published port không reachable**.

Nếu yêu cầu chỉ host truy cập, hãy bind host loopback, kiểm tra từ một máy khác/namespace độc lập và áp dụng firewall/policy theo tài liệu Docker của chính môi trường đó.

## 12. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/khắc phục |
| --- | --- | --- |
| Trong container curl `127.0.0.1` được, trên host không được | App chỉ bind loopback container | Kiểm tra app config/socket; bind `0.0.0.0` nếu cần traffic qua bridge |
| `docker ps` hiện `0.0.0.0:8080->8000/tcp` nhưng request lỗi | Docker đã publish nhưng server không nghe đúng địa chỉ/port | Kiểm tra log, socket, curl nội bộ và IP container |
| Container B gọi `localhost:8000` không thấy A | `localhost` của B là B | Dùng tên service/container trên user-defined network |
| Container B gọi `web:8000` báo DNS không tìm thấy | Không chung user-defined network hoặc sai tên DNS/service | `docker network inspect`, Compose service name |
| DNS `web` resolve được nhưng `Connection refused` | Socket không nghe ở IP bridge/port | Xem bind address, ứng dụng đang chạy, container port |
| `curl` từ host tới `127.0.0.1:18085` lỗi | Không publish, bind loopback container, remote daemon hoặc app chưa sẵn sàng | `docker port`, `docker context show`, logs |
| Không cần `-p` mà container cùng bridge vẫn gọi được | Docker network cho phép container-to-container trực tiếp | Bình thường; `-p` chủ yếu dành cho host/external |
| Dùng `EXPOSE` nhưng không có host port | EXPOSE chỉ là metadata | Dùng `-p` hoặc Compose `ports` khi cần |
| Host port đã bị chiếm | Một process/container khác đã bind cùng IP/port | Đổi host port, kiểm tra listener hoặc `docker ps` |
| `localhost` lỗi còn `127.0.0.1` được | Client chọn IPv6 `::1`, server chỉ nghe IPv4 | Kiểm tra `curl -4/-6`, socket IPv6 |
| `0.0.0.0` vẫn không truy cập được từ Internet | Chưa publish đúng, firewall/router/cloud chặn hoặc NAT khác | Kiểm tra từ host → LAN → external theo từng lớp |
| Publish `127.0.0.1` nhưng thiết bị LAN không vào được | Host port chỉ bind loopback | Đúng nếu chỉ muốn host local; cân nhắc ingress đã xác thực nếu cần LAN |
| Healthcheck healthy nhưng host nhận lỗi | Healthcheck chỉ gọi loopback nội bộ | Thêm connectivity/readiness test từ client cùng network/host |
| `--network host` có hành vi localhost lạ so với bridge | Container chia sẻ namespace của host | Kiểm tra `.HostConfig.NetworkMode`, không áp dụng bảng bridge |
| `--network container:...` gọi loopback container kia được | Helper dùng chung network namespace | Bình thường; đừng nhầm với container khác namespace |
| Compose sửa `command --bind` mà kết quả chưa đổi | Container cũ chưa được cập nhật/tái tạo | `docker compose config`, `up` phù hợp, inspect container thực |
| App nghe `::` nhưng IPv4 lỗi | IPv6 socket có chế độ v6-only hoặc publish khác | Kiểm tra socket, `IPV6_V6ONLY`, network IPv4/IPv6 |
| Remote Docker context, laptop `127.0.0.1` không thấy container | Published port nằm trên host daemon remote | Gọi đúng host hoặc dùng tunnel có kiểm soát |

### 12.1. Quy trình kiểm tra theo thứ tự

~~~bash
# 1. Đúng Docker daemon?
docker context show
docker version

# 2. Container có đang chạy? Host publish port nào?
docker ps -a
docker port TEN_CONTAINER

# 3. Xem cấu hình image/container và port bindings
docker inspect TEN_CONTAINER \
  --format 'NetworkMode={{.HostConfig.NetworkMode}}'

docker inspect TEN_CONTAINER \
  --format 'Ports={{json .NetworkSettings.Ports}}'

# 4. Xem container thuộc network nào
docker inspect TEN_CONTAINER \
  --format 'Networks={{json .NetworkSettings.Networks}}'

# 5. Đọc log startup, lỗi bind và crash
docker logs --tail 100 TEN_CONTAINER

# 6. Trên host daemon (và đúng IP/port đã publish)
curl -v --max-time 5 http://127.0.0.1:HOST_PORT/
~~~

`TEN_CONTAINER` và `HOST_PORT` là placeholder cần thay bằng tên/port thật. Nếu image có `ss` hoặc `netstat`, lệnh kiểm tra socket bên trong container có thể hữu ích:

~~~bash
docker exec TEN_CONTAINER ss -ltn
~~~

**Không mặc định image tối giản có `ss`, `netstat` hoặc shell.** Với image `scratch`/distroless, dùng công cụ ứng dụng cung cấp, log và quan sát từ Docker Engine; không thêm đặc quyền hoặc sửa image production chỉ để chạy lệnh chẩn đoán.

### 12.2. Phân biệt các loại lỗi từ client

| Lỗi | Điều nó gợi ý | Không nên suy ra ngay |
| --- | --- | --- |
| `Could not resolve host` | DNS/service name/network sai | Server chắc chắn không chạy |
| `Connection refused` | Đã tới endpoint có phản hồi từ chối, không có listener phù hợp hoặc có rule reject | Luôn là firewall |
| `Connection timed out` | Gói tin bị drop, route/filtering hoặc endpoint không trả lời | Chắc chắn app chưa start |
| HTTP `404` | TCP/HTTP kết nối đã thành công, endpoint path không tồn tại | Cổng Docker bị chặn |
| HTTP `502/503` từ reverse proxy | Proxy đã nhận request nhưng upstream chưa sẵn sàng/kết nối lỗi | App chắc chắn bind loopback |
| TLS handshake error | TCP có thể đã kết nối; TLS/certificate/protocol bất tương thích | Đổi `0.0.0.0` sẽ sửa được |
| `Address already in use` trong log ứng dụng | Một listener khác trong cùng namespace chiếm IP/port | Cổng host publish là nguyên nhân duy nhất |

Đi từ **DNS → route → TCP/UDP listener → protocol/application → auth** sẽ giúp xác định lỗi đúng lớp thay vì thay nhiều cấu hình cùng lúc.

## 13. Kịch bản áp dụng thực tế

### 13.1. Backend API và database trong Compose

Backend gọi database qua service DNS như `db:5432`, không qua `localhost:5432` trừ khi chúng dùng chung network namespace. Database **không nhất thiết phải publish cổng ra host** để backend truy cập trên cùng Docker network.

Địa chỉ bind của database phải tương thích với interface mà backend sẽ kết nối, nhưng phải kết hợp xác thực DB, chỉ các service cần thiết trên network, hạn chế quyền và storage an toàn. Không đổi bind của database thành wildcard rồi public host port chỉ để “sửa lỗi connection refused”.

### 13.2. Metrics/admin endpoint chỉ phục vụ nội bộ

Một app có thể có:

~~~text
Public API:       0.0.0.0:8080
Admin endpoint:   127.0.0.1:9090
~~~

Nếu metrics collector chạy **container riêng** trên cùng bridge, nó **không thể mặc nhiên gọi** `app:9090` tới socket chỉ bind loopback. Có thể chọn một thiết kế phù hợp: bind metrics vào interface nội bộ rồi kiểm soát network/auth, dùng sidecar chia sẻ namespace có chủ đích hoặc giải pháp proxy phù hợp. Không tự public admin endpoint cho toàn mạng.

### 13.3. Local development với hot reload

Dev server bind `127.0.0.1` trong container có thể hoạt động khi developer chạy `docker exec curl localhost`, nhưng truy cập từ trình duyệt trên host thất bại. Cách sửa thường là:

1. Đặt server bind `0.0.0.0` trong container.
2. Publish host port trên `127.0.0.1` để hạn chế phạm vi.
3. Giữ debugger/admin endpoint riêng và bảo vệ chúng.
4. Kiểm tra từ host bằng đúng published port và xem log startup.

Điều này sửa **reachability**; nó không tự khắc phục các vấn đề HMR/WebSocket, origin, CORS hoặc TLS, vốn cần kiểm tra riêng ở tầng ứng dụng.

## 14. Câu hỏi tự kiểm tra

1. **`127.0.0.1` bên trong container bridge là localhost của ai?** Của chính network namespace container đó.
2. **`0.0.0.0` khi server bind có nghĩa server lắng nghe những địa chỉ nào?** Mọi địa chỉ IPv4 cục bộ phù hợp trong namespace.
3. **Vì sao `docker ps` hiện port mapping nhưng host không kết nối được?** App có thể chỉ bind loopback container hoặc không nghe đúng port, chưa sẵn sàng, bị chặn ở lớp khác.
4. **`-p 127.0.0.1:18085:8000` có làm app trong container bind loopback không?** Không; nó chọn host address/port để publish và container port đích.
5. **Bind `0.0.0.0` trong container có tự public dịch vụ ra Internet không?** Không; còn cần routing, publish/ingress, firewall và policy.
6. **`EXPOSE 8000` có bật server và publish cổng không?** Không, đó là metadata.
7. **Container B muốn gọi container A trong cùng Compose network thì thường dùng URL nào?** `http://TEN_SERVICE:PORT_NOI_BO`.
8. **Vì sao `http://localhost:8000` trong B không tới A?** Mỗi container bridge có loopback riêng.
9. **Gọi container-to-container trong user-defined bridge có luôn cần `ports:` không?** Không; thường dùng service name và container port trực tiếp.
10. **Host publish `-p 18085:8000` và `-p 127.0.0.1:18085:8000` khác nhau ở đâu?** Cấu hình địa chỉ host nhận kết nối; dạng đầu thường mở trên nhiều host interfaces theo mặc định.
11. **Server bind `127.0.0.1` có chắc an toàn trước mọi actor không?** Không; chỉ giới hạn reachability theo namespace, không thay thế auth và kiểm soát host.
12. **`0.0.0.0` có đồng nghĩa `::` không?** Không; chúng thuộc IPv4 và IPv6, dual-stack còn phụ thuộc socket/kernel.
13. **Healthcheck gọi loopback thành công có chứng minh peer containers truy cập được không?** Không.
14. **`--network host` khác bridge như thế nào về loopback?** Container dùng chung network namespace host trên môi trường hỗ trợ.
15. **Helper dùng `--network container:APP` có gọi loopback của APP được không?** Có, vì nó chia sẻ network namespace.
16. **Khi `web:8000` được DNS resolve nhưng TCP bị refused, kiểm tra gì đầu tiên?** Server có chạy và bind IP/port đúng interface bridge không.
17. **`curl -4` thành công nhưng `curl -6` lỗi chứng minh gì?** Có khác biệt IPv4/IPv6 cần kiểm tra, không nhất thiết Docker Engine hỏng.
18. **Nếu Docker daemon remote, `127.0.0.1` trên laptop có phải loopback remote host không?** Không.
19. **Vì sao không nên mở dev server qua `-p 0.0.0.0:...` tùy tiện?** Có thể lộ debugger, stack trace và endpoint không dành cho production.
20. **Thứ tự điều tra kết nối hợp lý là gì?** Chọn đúng Docker context, kiểm tra process/socket bind, container network, port publishing, DNS/route/firewall rồi mới tới HTTP/TLS/auth.

## Tài liệu tham khảo

- [Docker Docs – Networking overview](https://docs.docker.com/engine/network/): network namespace, drivers và kết nối container.
- [Docker Docs – Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): cách Docker publish host port và các lưu ý an toàn.
- [Docker Docs – Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): giao tiếp giữa các container và user-defined bridge DNS.
- [Docker Docs – Host network driver](https://docs.docker.com/engine/network/drivers/host/): container dùng network namespace host.
- [Docker Docs – Dockerfile EXPOSE](https://docs.docker.com/reference/dockerfile/#expose): metadata về cổng dự kiến và khác biệt với runtime publish.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn `--publish`, `--network` và runtime.
- [Docker Docs – Compose services ports](https://docs.docker.com/reference/compose-file/services/#ports): cú pháp publish port trong Compose.
- [Docker Docs – Compose services expose](https://docs.docker.com/reference/compose-file/services/#expose): mô tả cổng nội bộ không publish host.
- [Docker Docs – IPv6 networking](https://docs.docker.com/engine/network/ipv6/): khả năng và cấu hình IPv6.
- [Docker Docs – Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): tương tác giữa Docker port publishing với firewall.
- [Python Docs – http.server](https://docs.python.org/3/library/http.server.html): `--bind`, `--directory` và cảnh báo không dùng development server trong production.

**Mô hình ghi nhớ:** Trong một container bridge, **`127.0.0.1` là loopback riêng của container**; **`0.0.0.0` là wildcard IPv4 của container**. Khi cần host hoặc container khác truy cập, ứng dụng phải nghe trên interface nhận traffic (thường `0.0.0.0`) **và** đường mạng/published port phải đúng. **`-p 127.0.0.1:HOST:CONTAINER` giới hạn host-side binding, không sửa app bind trong container**. Luôn phân biệt `EXPOSE`, server socket, Docker network, host port, DNS service và IPv4/IPv6; kiểm thử từ **đúng vị trí của client thật** thay vì chỉ gọi loopback bên trong container.
