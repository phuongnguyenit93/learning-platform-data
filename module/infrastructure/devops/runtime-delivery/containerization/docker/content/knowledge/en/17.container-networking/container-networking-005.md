# Gắn hoặc tách container khỏi mạng

Trong một hệ thống nhiều container, ứng dụng web có thể cần truy cập mạng phía người dùng và một mạng nội bộ chứa database. Một container công cụ cần được gắn tạm vào mạng backend để chẩn đoán, rồi phải được tách ra khi công việc hoàn tất. Những thao tác đó không nhất thiết yêu cầu build lại Docker image: Docker có thể **gắn (connect) hoặc tách (disconnect) một container đang chạy khỏi user-defined network**.

Hai lệnh trọng tâm là `docker network connect NETWORK CONTAINER` và `docker network disconnect NETWORK CONTAINER`. Chúng thay đổi **network endpoint của container**, không thay nội dung image, không tự thêm quyền xác thực ứng dụng và cũng không tự tạo ánh xạ cổng từ container ra host.

Bài thuộc chương **Mạng container** của module Docker, liên hệ với Docker Engine, bridge driver, network namespace, DNS nội bộ, Compose, network isolation, bảo mật và vận hành. Người học sẽ thấy trực tiếp cách kết nối đến một dịch vụ **xuất hiện hoặc biến mất** khi thay đổi tư cách thành viên mạng, cũng như cách xác minh hiện trạng thay vì dựa vào giả định.

> **Môi trường:** Ví dụ dùng Linux container trên Docker Engine/Docker Desktop và hai user-defined bridge network trên **cùng Docker daemon**. Các lệnh chạy với Docker CLI, không yêu cầu chỉnh firewall host hoặc quyền quản trị mạng bên ngoài. Chỉ tạo/xóa những đối tượng có tiền tố `net-lab-`; không thực hiện các thao tác tách mạng trên workload production.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **network** với **endpoint**, **IP theo từng mạng**, **DNS alias** và **host port publishing**.
2. Dùng `docker network create`, `docker network connect` và `docker network disconnect` đúng thứ tự.
3. Quan sát một container tham gia **nhiều mạng đồng thời**, mỗi mạng có IP và tên phân giải trong phạm vi riêng.
4. Kiểm tra trạng thái kết nối bằng `docker network inspect`, `docker inspect`, DNS và HTTP.
5. Biết khi nào cần `--alias`, `--ip` hay `--gw-priority`, đồng thời hiểu các rủi ro cấu hình tĩnh.
6. Khai báo topology ổn định bằng Docker Compose thay vì dựa vào thao tác CLI tạm thời có thể bị mất khi service được tạo lại.
7. Tránh tách nhầm container khỏi mạng duy nhất mà nó cần, gây gián đoạn kết nối đang hoạt động.

## 2. Network membership thực sự là gì?

Mỗi Docker network có một driver và cấu hình riêng như subnet, gateway, DNS hoặc các option dành cho driver. Một container có thể có **nhiều kết nối mạng**, giống như một máy có nhiều network interface. Mỗi lần gắn vào một mạng thích hợp, Docker thiết lập endpoint của container trên mạng đó và cấp IP tương ứng theo cơ chế IPAM.

```mermaid
flowchart LR
    U["Người dùng hoặc proxy"] --> FRONT["Network front<br/>user-defined bridge"]
    FRONT --> WEB["Container web<br/>endpoint front: IP A"]
    WEB -->|"endpoint back: IP B"| BACK["Network back<br/>user-defined bridge"]
    BACK --> DB["Container db<br/>endpoint back: IP C"]
    DEBUG["Container debug"] -. "docker network connect back debug" .-> BACK
    DEBUG -. "docker network disconnect back debug" .-> OUT["Không còn endpoint back"]
```

Trong ví dụ:

- Container `web` nằm trên cả hai mạng, có thể gọi frontend và backend trong phạm vi policy tương ứng.
- Container `db` chỉ nằm trên backend network, **không cần publish cổng database ra host** để web truy cập.
- Container debug chỉ được kết nối backend khi có nhu cầu; tách mạng sẽ làm mất đường trực tiếp và tên DNS của backend qua mạng đó.
- Việc cùng tham gia network giúp container có khả năng truyền gói tin phù hợp nhưng **không thay thế xác thực, mã hóa hoặc quyền truy cập ở tầng ứng dụng**.

### 2.1. Một container, nhiều endpoint

Khi gắn container `web` vào mạng khác, Docker **không tạo container thứ hai** và không rebuild image. Container cũ được bổ sung endpoint mạng và đường đi tương ứng.

| Thành phần | Ví dụ | Có thay đổi khi connect/disconnect? |
| --- | --- | --- |
| Image | `busybox:1.36` | Không |
| Container ID và process | `net-lab-client` đang chạy `sleep` | Không tạo lại container; process thường vẫn chạy |
| Network membership | `net-lab-front`, `net-lab-back` | **Có** |
| IP của container theo mạng | Một IP riêng trên mỗi bridge network | **Có thể thêm/xóa/đổi** |
| DNS alias trong network | `diagnostic-client` | Xuất hiện hoặc biến mất theo endpoint |
| Docker volume/bind mount | `/data` | Không thay đổi bởi hai lệnh network |
| Host port mapping | `-p 127.0.0.1:8080:80` | Không được tự tạo bởi network connect |

Địa chỉ IP cấp phát động **không nên hardcode** trong cấu hình ứng dụng: khi container ngắt và kết nối lại, bị recreate hoặc endpoint được cấp lại, IP có thể khác. Ưu tiên tên service/container hoặc alias trên user-defined network khi phù hợp.

## 3. Điều kiện tiên quyết: chọn đúng loại network

Docker có các network driver và network mode khác nhau. Với bài lab và nhiều ứng dụng trên **một Docker daemon**, user-defined `bridge` là lựa chọn đơn giản:

| Mạng / driver | Đặc điểm liên quan đến attach/detach |
| --- | --- |
| **User-defined bridge** | Docker quản lý endpoint, DNS nội bộ theo tên/alias và hỗ trợ gắn/tách container đang chạy |
| Default `bridge` | Bridge mặc định khi không chỉ rõ network; không có tự động phân giải tên container như user-defined bridge (ngoại lệ `--link` legacy); thao tác tách khỏi default bridge khác biệt, thường phải recreate với cấu hình khác |
| `overlay` | Phục vụ multi-host trong chế độ/cấu hình phù hợp; gắn container standalone có yêu cầu network `attachable` nếu áp dụng |
| `host` | Container dùng network namespace của host trong môi trường hỗ trợ; **không** phải một bridge thông thường có endpoint riêng để thêm/tách như lab |
| `none` | Không cấp kết nối mạng thông thường; không dùng như bridge trao đổi service |
| `macvlan`, `ipvlan` và plugin | Cấu trúc L2/L3, địa chỉ và quy tắc riêng; cần thiết kế subnet/routing/driver cụ thể |

**Không dùng `--link` làm cơ chế khám phá dịch vụ mới**. Với user-defined bridge, Docker cung cấp DNS tự động để các container trên cùng mạng phân giải tên/alias. `docker network connect` hữu ích vì user-defined bridge hỗ trợ thêm hoặc bớt endpoint của container đang chạy, không cần xóa container đó.

### 3.1. Network connect khác port publishing

`docker network connect net-lab-back net-lab-client` kết nối **mạng nội bộ Docker**, không tương đương:

```bash
docker run -p 8080:80 image-name
```

`-p` yêu cầu Docker publish cổng container ra địa chỉ/cổng của **host**. Một container khác thuộc cùng user-defined network thường gọi dịch vụ bằng `http://service:CONTAINER_PORT` mà **không cần -p**. Ngược lại, có `EXPOSE 80` trong Dockerfile cũng không tự gắn network mới hay publish cổng ra host.

## 4. Cú pháp CLI để gắn và tách

```bash
# Gắn một container vào network đã tồn tại.
docker network connect [OPTIONS] NETWORK CONTAINER

# Tách container đang chạy khỏi network.
docker network disconnect [OPTIONS] NETWORK CONTAINER
```

Trong hai lệnh, `NETWORK` có thể là tên/ID network và `CONTAINER` có thể là tên/ID container. **Thứ tự là NETWORK rồi CONTAINER**, không phải ngược lại.

### 4.1. Các tùy chọn chính của network connect

| Tùy chọn | Chức năng | Lưu ý |
| --- | --- | --- |
| `--alias NAME` | Thêm tên DNS thay thế **trong network này** | Không phải hostname công khai; cùng alias có thể được nhiều container dùng |
| `--ip IPV4` | Chọn IPv4 trên network đích | Cần subnet/IPAM phù hợp, IP khả dụng; kiểm soát xung đột |
| `--ip6 IPV6` | Chọn IPv6 | Network phải có IPv6 được cấu hình |
| `--gw-priority N` | Đặt độ ưu tiên gateway của endpoint; gateway có ưu tiên cao nhất được chọn làm default | Không dùng `eth0` hay thứ tự attach để suy default route |
| `--driver-opt KEY=VALUE` | Cấu hình option cho endpoint tùy driver | Chỉ dùng khi hiểu hỗ trợ của driver và phiên bản Engine |
| `--link` | Cơ chế liên kết legacy | Không khuyến nghị cho thiết kế mới |

Lệnh `docker network disconnect` có tùy chọn `-f`/`--force`. Chỉ cân nhắc khi endpoint không thể được tách bình thường và bạn đã kiểm tra container/network/các kết nối. **Không dùng --force làm thao tác mặc định trên hệ thống đang chạy thật.**

Theo Docker CLI, **container cần đang chạy để disconnect** khỏi network; nếu đã stop, bạn cần lựa chọn đúng quy trình thay cấu hình/tạo lại container thay vì cho rằng mọi thao tác tách nóng luôn hợp lệ. Khi stop và start lại, Docker gắn container với các network đã cấu hình và có thể cấp lại IP theo tình trạng hiện tại.

### 4.2. Những lệnh xem network

```bash
docker network ls
docker network inspect net-lab-back
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker network inspect --format '{{json .Containers}}' net-lab-back
```

Đây là các lệnh **ví dụ**; chỉ chạy sau khi đã tạo các đối tượng trong bài lab. `docker network inspect` cho biết subnet/gateway/containers đang tham gia; `docker inspect` trên container cho biết endpoint, IP, gateway, aliases và thông tin theo từng network. Phân biệt **mạng tồn tại** với **container thực sự đã được gắn vào mạng**.

## 5. Thực hành 1 — Tạo hai mạng cô lập và quan sát trước khi connect

Bài này không mở cổng ra host. Ta tạo:

- `net-lab-front`: mạng frontend cho một container client.
- `net-lab-back`: mạng backend có HTTP service.
- `net-lab-db`: container BusyBox chạy HTTP server trên cổng 8080 **bên trong backend network**.
- `net-lab-client`: container client ban đầu **chỉ ở frontend network**.

### 5.1. Tạo hai user-defined bridge networks

```bash
docker network create --driver bridge net-lab-front
docker network create --driver bridge net-lab-back

docker network ls
docker network inspect --format '{{json .IPAM.Config}}' net-lab-front
docker network inspect --format '{{json .IPAM.Config}}' net-lab-back
```

Docker thường tự cấp subnet phù hợp cho từng network từ các dải cấu hình. **Không lấy IP minh họa rồi hardcode**: hãy đọc IPAM và endpoint thực tế trên máy của bạn.

### 5.2. Chạy backend HTTP server

```bash
docker run -d --name net-lab-db \
  --network net-lab-back \
  busybox:1.36 \
  sh -c 'mkdir -p /www && printf "backend-ok\n" > /www/index.html && exec httpd -f -p 8080 -h /www'

docker ps --filter name=net-lab-db
docker logs net-lab-db
docker port net-lab-db
```

`httpd` là HTTP server applet của BusyBox; nó phục vụ file `/www/index.html` trên cổng 8080. **Không có `-p`** trong lệnh nên `docker port net-lab-db` không liệt kê host mapping. Nếu phiên bản/biến thể BusyBox của bạn không bao gồm `httpd`, cần chọn một image HTTP server được kiểm tra trước hoặc thay bằng service nội bộ khác; đừng coi lỗi applet là lỗi Docker network.

### 5.3. Chạy client trên frontend network

```bash
docker run -d --name net-lab-client \
  --network net-lab-front \
  busybox:1.36 sleep 3600

docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-db
```

Trước khi connect, hai container **không chia sẻ** user-defined bridge network. Kiểm tra DNS từ phía client bằng một lệnh có xử lý lỗi như sau:

```bash
docker exec net-lab-client sh -c \
  'if nslookup net-lab-db >/dev/null 2>&1; then echo "unexpected-name-resolution"; else echo "backend-not-on-client-network"; fi'
```

Kết quả mong đợi trong lab không có cấu hình DNS tùy biến là `backend-not-on-client-network`. Không nên dùng mỗi lệnh `ping` để khẳng định kết nối ứng dụng vì ICMP có thể bị chặn trong một số môi trường, trong khi TCP vẫn hoạt động.

> **Điểm cốt lõi:** Không cùng user-defined bridge thì tên container backend chưa được Docker DNS công bố cho client ở frontend. Trên host có các chính sách routing/published ports khác vẫn có thể tồn tại đường đi khác; đây là bài lab với hai bridge riêng và không publish port.

## 6. Thực hành 2 — Gắn container đang chạy vào mạng thứ hai

Giữ `net-lab-client` đang chạy và thực hiện:

```bash
docker network connect net-lab-back net-lab-client

# Xem client đang có endpoint trên cả front và back.
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker network inspect --format '{{json .Containers}}' net-lab-back

# Kiểm tra Docker DNS và HTTP service trên mạng back.
docker exec net-lab-client nslookup net-lab-db
docker exec net-lab-client wget -qO- http://net-lab-db:8080/
```

Nội dung HTTP mong đợi:

```text
backend-ok
```

**Vì sao hoạt động?**

1. Lệnh `network connect` tạo endpoint mới cho `net-lab-client` trên `net-lab-back`.
2. Client vẫn có endpoint ở `net-lab-front`, không phải chuyển hẳn từ front sang back.
3. Docker DNS của user-defined bridge cho phép container trên mạng chung phân giải tên `net-lab-db`.
4. HTTP server thực sự lắng nghe cổng 8080 **trong container**, nên client gọi `http://net-lab-db:8080`.
5. Không có lệnh `docker run -p`; cổng này **không cần** được publish ra host.

```mermaid
flowchart TD
    F["net-lab-front"] --- C["net-lab-client"]
    C --- B["net-lab-back"]
    B --- D["net-lab-db<br/>HTTP :8080"]
    C -->|"wget http://net-lab-db:8080/"| D
    X["Docker host"] -.->|"Không có -p<br/>không có host mapping trong lab"| D
```

### 6.1. Đọc đúng thông tin endpoint

Trong kết quả `docker inspect`, `.NetworkSettings.Networks` là một object có khóa theo **tên network**, ví dụ `net-lab-front` và `net-lab-back`, mỗi phần tử chứa `IPAddress`, `Gateway`, `Aliases` và dữ liệu liên quan tùy phiên bản Engine.

Một container **không có một IP duy nhất chung cho mọi mạng**. Khi ứng dụng gửi gói tin tới backend, routing sẽ dựa vào địa chỉ đích và các network mà container kết nối. Cổng tiến trình `8080` vẫn là cổng của service bên trong container, không biến thành host port 8080 do connect.

## 7. Thực hành 3 — DNS alias theo phạm vi network

Lệnh `docker network connect --alias` có thể thêm một tên DNS phụ trong mạng mới. Để làm rõ, trước hết tách client khỏi backend (client vẫn còn frontend):

```bash
docker network disconnect net-lab-back net-lab-client
docker network connect --alias diagnostic-client net-lab-back net-lab-client
```

Từ container backend, kiểm tra alias của client:

```bash
docker exec net-lab-db nslookup diagnostic-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
```

Alias `diagnostic-client` chỉ được đăng ký **trong mạng `net-lab-back`**. Container chỉ thuộc `net-lab-front` sẽ không có quyền dùng DNS của back để phân giải alias này theo cơ chế service discovery mặc định.

| Tên | Phạm vi và ý nghĩa |
| --- | --- |
| `net-lab-client` | Tên container có thể được phân giải bởi container chia sẻ user-defined network phù hợp |
| `diagnostic-client` | Alias cấp lúc attach vào `net-lab-back` |
| `localhost` | Loopback của **chính container đang chạy**, không trỏ tới container bên cạnh |
| IP `172.x.x.x` | IP được cấp trong một mạng; có thể thay đổi, không nên dùng làm định danh ổn định |
| Host published port | Cơ chế truy cập qua địa chỉ/cổng của host, khác DNS nội bộ Docker |

Nếu hai container dùng cùng network alias, DNS có thể trả kết quả không duy nhất hoặc chọn container không như kỳ vọng. Không coi `--alias` là cơ chế cân bằng tải có bảo đảm hay bảo mật. Với service Compose, **tên service** thường là định danh ổn định hơn tên container cụ thể.

## 8. Thực hành 4 — Tách container khỏi backend network

Để tách mạng khi client đang chạy:

```bash
docker network disconnect net-lab-back net-lab-client

# Client vẫn tồn tại và vẫn gắn vào frontend.
docker ps --filter name=net-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client

# Backend không còn xuất hiện trong DNS của client trên front.
docker exec net-lab-client sh -c \
  'if nslookup net-lab-db >/dev/null 2>&1; then echo "unexpected-name-resolution"; else echo "backend-detached"; fi'
```

Kết quả mong đợi là `backend-detached`. Cũng có thể nhìn `docker network inspect net-lab-back` để xác nhận không còn endpoint của `net-lab-client`, trong khi endpoint của `net-lab-db` vẫn có.

Lệnh disconnect **không dừng hoặc xóa container**; container client vẫn tiếp tục chạy `sleep` và có thể sử dụng network front. Nhưng mọi kết nối TCP đang sử dụng endpoint back có thể bị gián đoạn ngay lúc tách. Một số ứng dụng cache kết quả DNS hoặc giữ connection pool nên có thể tiếp tục báo lỗi đến khi thiết lập lại kết nối.

> **Không tách mạng tùy tiện trên production:** Nếu container đang kết nối database hoặc message broker qua back network, disconnect có thể làm request đang xử lý thất bại. Hãy đánh giá luồng lưu lượng, chuyển hướng hoặc drain connections trước và chuẩn bị phương án khôi phục.

### 8.1. Nếu lỡ tách nhầm thì khôi phục ra sao?

Nếu container **vẫn chạy** và network còn tồn tại:

```bash
docker network connect net-lab-back net-lab-client
docker exec net-lab-client nslookup net-lab-db
docker exec net-lab-client wget -qO- http://net-lab-db:8080/
```

Lệnh connect lại **có thể cấp IP khác**, nên ứng dụng dùng hardcoded IP/connection pool cũ phải tự tái kết nối và phân giải DNS lại. Nếu trước đó có `--alias` hoặc `--ip`, khi tạo endpoint mới cần khai báo lại những thuộc tính mong muốn; không mặc định chúng được khôi phục nguyên trạng.

## 9. IP tĩnh, IPv6 và gateway khi có nhiều mạng

Với workload cần kiểm soát địa chỉ, Docker hỗ trợ `--ip` và `--ip6` khi `docker network connect`. **Không nên sử dụng IP tĩnh chỉ để tránh học DNS**; đổi container hoặc network có thể khiến IP bị trùng hoặc không còn thuộc subnet.

### 9.1. Ví dụ IP tĩnh (tùy chọn)

Chỉ chạy thí nghiệm riêng khi subnet `172.30.70.0/24` **không xung đột** mạng Docker, VPN hay hạ tầng hiện có:

```bash
# Tạo network thử nghiệm với subnet do bạn đã kiểm tra là khả dụng.
docker network create --driver bridge \
  --subnet 172.30.70.0/24 net-lab-static

# Container client vẫn có thể giữ mạng front/back tùy bước lab.
docker network connect --ip 172.30.70.20 net-lab-static net-lab-client

docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client

docker network disconnect net-lab-static net-lab-client
docker network rm net-lab-static
```

Điều kiện: IP phải thuộc subnet của network, chưa bị dùng và được driver hỗ trợ. Khi container stop rồi start lại, Docker cố khôi phục địa chỉ tĩnh đã chỉ định; nếu IP đó không còn khả dụng, container có thể không khởi động như mong muốn. Có thể thiết kế `--ip-range` để phân tách vùng IP cấp phát động khỏi những địa chỉ tĩnh được quản trị.

`--ip6` chỉ có ý nghĩa khi IPv6 được bật và cấu hình đúng trên network. Trên Docker Desktop, Linux host hoặc môi trường mạng doanh nghiệp, khả năng route IPv6 ra ngoài khác nhau; cần kiểm tra khả năng thực tế chứ không suy từ một địa chỉ IPv6 nội bộ.

### 9.2. Default gateway có thể thay đổi

Một container gắn nhiều mạng có nhiều interface, nhiều route liên quan. **Default gateway** dành cho các đích không thuộc mạng kết nối trực tiếp có thể thay đổi khi gắn/tách mạng. Docker hỗ trợ chỉ định **gateway priority**:

```bash
# Ví dụ cú pháp khi gắn endpoint mới ở Docker phiên bản hỗ trợ.
docker network connect --gw-priority 1 net-lab-back net-lab-client
```

**Không chạy lệnh trên nếu client đã ở net-lab-back**: Docker sẽ báo đã kết nối. Đây là cú pháp minh họa cho **lần connect mới**, không phải lệnh chỉnh priority của endpoint đã có. Giá trị `--gw-priority` mặc định thường là 0; network có ưu tiên gateway cao hơn được chọn làm default. Nếu cần một default gateway ổn định, cần thiết kế rõ từ lúc tạo container hoặc khi thêm endpoint.

Đừng dựa vào giả định `eth0` là mạng mặc định hay mạng được connect đầu tiên luôn mang default route. Kiểm tra bảng route thực tế trong container nếu image có công cụ `ip route` hoặc dùng một image debug được quản lý quyền.

### 9.3. Multi-network không đồng nghĩa Docker tự làm router xuyên mạng

Một container nằm trên mạng front và back có thể nói chuyện với hai mạng, nhưng điều đó **không tự biến mọi container trên front thành thành viên back**. Muốn frontend truy cập backend thường cần **một ứng dụng trung gian** có chức năng proxy/gateway hoặc kết nối tới service phù hợp.

Container có nhiều kết nối mạng vẫn là một điểm nhạy cảm về bảo mật: một service bị chiếm quyền có thể sử dụng các đường mạng mà nó được cấp. Phân quyền network theo nhu cầu tối thiểu, kiểm tra service authentication và không biến việc connect thêm mạng thành thao tác debug vô điều kiện.

## 10. Compose: khai báo mạng thay cho thao tác thủ công

`docker network connect` phù hợp để kiểm tra nhanh hoặc thay đổi network membership của một container được quản lý thủ công. Với **Docker Compose**, nên mô tả network ngay trong `compose.yaml` để hệ thống có thể recreate nhất quán.

Ví dụ với hai mạng `front` và `back`, cùng một service web sử dụng cả hai:

```yaml
services:
  frontend:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - front

  web:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - front
      - back

  db:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      back:
        aliases:
          - internal-db

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

Chạy trong **thư mục dự án riêng** có file `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose exec web nslookup internal-db

# Frontend không nằm trên back nên không phân giải internal-db theo DNS mặc định.
docker compose exec frontend sh -c \
  'if nslookup internal-db >/dev/null 2>&1; then echo "unexpected-resolution"; else echo "not-on-back-network"; fi'

# Dọn project Compose, không dùng -v ở đây.
docker compose down
```

Đây là ví dụ topology DNS; `db` chỉ chạy `sleep`, **không chạy database thật**. `internal: true` trên mạng back hạn chế đường ra bên ngoài từ mạng đó; service `web` còn nối vào mạng front nên vẫn có thể có các đường kết nối khác qua front theo cấu hình.

**Trong Compose, `networks` là cấu hình mong muốn.** Nếu bạn tự chạy `docker network connect` trên một container do Compose quản lý, thay đổi đó **không tự ghi ngược vào compose.yaml**. Khi Compose recreate container hoặc triển khai lại project, endpoint ngoài cấu hình có thể biến mất. Hãy sửa khai báo service `networks` rồi để Compose cập nhật/tạo lại container khi muốn thay đổi lâu dài.

### 10.1. Network thuộc dự án và external network

Docker Compose thường tạo network với tên có tiền tố project. Nếu muốn nhiều dự án dùng chung một network được quản lý bên ngoài, có thể dùng:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: approved-shared-network
```

Network `approved-shared-network` **phải có sẵn**; Compose không tự tạo external network không tồn tại. Khi cần, quản trị viên có thể tạo nó riêng với driver và policy đã duyệt. Đừng nối tùy tiện hai ứng dụng nhạy cảm qua cùng một external network chỉ vì tiện phân giải tên.

### 10.2. Port mapping và service discovery trong Compose

Hai service cùng network gọi nhau bằng **tên service và container port** (ví dụ `http://db:8080` nếu db chạy HTTP ở 8080). Compose `ports` phục vụ **publish qua Docker host**, không phải điều kiện cho các service cùng network giao tiếp. Service chỉ xuất hiện trong cùng network, nhưng vẫn cần chương trình đang lắng nghe đúng IP/cổng.

## 11. Chẩn đoán khi connect/disconnect không như mong đợi

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `network ... not found` | Sai tên/ID, network chưa tạo hoặc Docker context trỏ daemon khác | `docker network ls`, `docker context show`, kiểm tra nguồn |
| `No such container` | Sai tên/ID hoặc container không tồn tại trên daemon hiện tại | `docker ps -a`, xác nhận container |
| `endpoint ... already exists` | Container đã được connect vào network đó | Xem `.NetworkSettings.Networks`, không connect lại không cần thiết |
| Disconnect báo container phải đang chạy | Container đang stopped; không thể tách nóng như ví dụ | Xem `docker ps -a`, lập kế hoạch start/recreate phù hợp |
| Container ở hai mạng nhưng không resolve được tên backend | Không thực sự chia sẻ user-defined network; alias sai; DNS client cache; dịch vụ DNS tùy biến | `docker network inspect`, `docker exec ... nslookup`, kiểm tra name/alias |
| DNS resolve đúng nhưng `wget` bị từ chối | Ứng dụng không chạy, không nghe đúng IP/cổng hoặc bị policy chặn | Kiểm tra logs/backend listener và port 8080 trong container |
| Ping được nhưng HTTP lỗi | ICMP và TCP là hai kiểm tra khác nhau | Test chính giao thức TCP/HTTP và log ứng dụng |
| Không kết nối được từ host dù cùng Docker network | Chưa publish cổng hoặc routing/firewall không cho phép | Cân nhắc `-p` hoặc proxy theo thiết kế; `connect` không publish |
| Connect với `--ip` báo IP không khả dụng | IP ngoài subnet, trùng endpoint hoặc network IPAM không phù hợp | Kiểm tra `docker network inspect`, chọn subnet/IP hợp lệ |
| Sau connect, dịch vụ ngoài network mất kết nối | Default route/gateway đổi hoặc network policy thay đổi | Kiểm tra gateways, `--gw-priority`, routing thực tế |
| Network không xóa được vì `has active endpoints` | Còn container đang dùng network | `docker network inspect`, tách/loại đúng endpoints trước khi xóa |
| Compose service mất network attach thủ công sau redeploy | Thay đổi CLI không có trong Compose config | Chỉnh `services.<name>.networks`, recreate có kiểm soát |
| Container bị ngắt kết nối khi dùng `disconnect` | Endpoint bị loại khỏi đường mạng đang phục vụ traffic | Reconnect nếu cần, xử lý retry và connection pool |

### 11.1. Quy trình kiểm tra theo tầng

```mermaid
flowchart TD
    A["Không gọi được container đích"] --> B{"Container còn chạy?"}
    B -->|"Không"| C["docker ps -a, docker logs, kiểm tra process"]
    B -->|"Có"| D{"Hai container chia sẻ network?"}
    D -->|"Không"| E["docker network inspect, connect đúng network"]
    D -->|"Có"| F{"Tên/alias phân giải được?"}
    F -->|"Không"| G["User-defined DNS, alias, network membership"]
    F -->|"Có"| H{"TCP/HTTP đúng cổng?"}
    H -->|"Không"| I["Ứng dụng bind, firewall/policy, logs"]
    H -->|"Có"| J["Kiểm tra application auth và giao thức"]
```

Các lệnh chẩn đoán hữu ích:

```bash
docker network ls
docker network inspect net-lab-back
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-db
docker logs --tail 30 net-lab-db
docker exec net-lab-client nslookup net-lab-db
docker exec net-lab-client wget -qO- http://net-lab-db:8080/
```

Các câu lệnh DNS/HTTP ở hai dòng cuối chỉ được kỳ vọng thành công **sau khi client đang gắn vào back network và backend đang phục vụ HTTP**. Không coi lỗi có chủ đích ở bài lab trước/sau disconnect là một lỗi môi trường cần “sửa bằng quyền root”.

## 12. Bảo mật và lưu ý vận hành

**Mạng chung không có nghĩa ứng dụng đã được cấp quyền.** Bất kỳ container nào được phép nối vào network chung có thể tiếp cận những port đang lắng nghe trên network đó, tùy network driver và chính sách hệ thống. Vì vậy network isolation chỉ là một **lớp bảo vệ**, cần thêm xác thực, TLS, phân quyền ứng dụng, quản lý secrets và logging.

- **Least privilege:** chỉ nối service với network mà nó cần. Debug container chỉ nên được connect tạm, dùng image có nguồn tin cậy và tách khi hoàn tất.
- **Không công bố database ra host nếu không cần:** các container cùng user-defined bridge gọi nhau trực tiếp bằng service name/port. Publish host port tăng phạm vi tiếp cận và cần firewall/auth phù hợp.
- **Tránh network trung gian quá rộng:** nếu web vừa gắn frontend vừa backend, ứng dụng bị compromise có thể tiếp cận tài nguyên cả hai mạng. Không coi việc tách mạng của client khác là chính sách bảo vệ tuyệt đối.
- **Kiểm tra khi tách live:** disconnect có thể cắt kết nối đang hoạt động; lên lịch thay đổi, quan sát application retry, kiểm tra log, sẵn sàng rollback.
- **Quản lý network thay đổi theo code:** với Compose, coi `compose.yaml` là nguồn sự thật về topology. Thay đổi nóng bằng CLI có thể hữu ích khi xử lý sự cố nhưng phải được phản ánh lại vào manifest nếu cần lâu dài.
- **Docker socket là quyền nhạy cảm:** người có quyền thao tác Docker Engine có thể thay đổi membership và kiểm soát container; không cấp Docker socket cho container chỉ để nó tự connect vào mạng khác.
- **Driver, platform và phiên bản khác nhau:** kết nối overlay, macvlan, rootless hoặc môi trường multi-host có giới hạn khác bridge local. Không áp nguyên bài lab bridge cho mọi kiến trúc mạng.
- **Không dùng --force vô thức:** khi không disconnect được, kiểm tra trạng thái endpoint và container trước; tùy chọn `--force` không thay cho quy trình bảo đảm nhất quán của ứng dụng.

## 13. Tổng kết lệnh thực hành và dọn dẹp

Sau các bước thực hành chính, client có thể đang ở back network nếu đã thực hiện phần khôi phục ở mục 8. Trước khi xóa mạng, xóa **đúng container bài lab**:

```bash
# Chỉ dùng khi chắc chắn đây là container của bài thực hành.
docker rm -f net-lab-client net-lab-db

# Các network lab sẽ không còn endpoint do những container trên tạo.
docker network rm net-lab-front net-lab-back
```

Nếu bạn chưa tạo một đối tượng hoặc đã xóa nó ở bước trước, Docker có thể báo không tồn tại; không cần dọn thêm các container/network ngoài phạm vi lab. Nếu làm bài IP tĩnh ở mục 9, xóa riêng `net-lab-static` **sau khi bảo đảm không có endpoint khác**.

Đừng dùng `docker network prune` để dọn nhanh trên host dùng chung: lệnh đó có thể loại những network không được dùng khác mà bạn không sở hữu.

## 14. Câu hỏi tự đánh giá và bài tập mở rộng

### 14.1. Câu hỏi

1. `docker network connect BACK CONTAINER` có tạo thêm container hoặc thay đổi Docker image không? Nó bổ sung điều gì?
2. `docker run --network NAME` khác `docker network connect NAME CONTAINER` ở thời điểm áp dụng như thế nào?
3. Vì sao một container đang ở front network không phân giải được tên backend trên back network trong bài lab?
4. Khi connect client vào back, vì sao `wget http://net-lab-db:8080/` hoạt động dù backend không dùng `-p`?
5. Một container có thể có bao nhiêu IP khi nối nhiều network? Vì sao không nên lưu cố định IP của container khác?
6. DNS alias được khai báo bằng `--alias` có tác dụng trên mọi Docker network hoặc trên Internet không?
7. Vì sao lệnh disconnect có thể gây lỗi application dù process container vẫn đang chạy?
8. Docker CLI hiện hành yêu cầu container ở trạng thái nào khi `docker network disconnect`?
9. Trường hợp nào `--ip` có thể gây khó khởi động lại container? Cách giảm rủi ro cấp trùng IP?
10. Khi một container kết nối hai mạng, vì sao không nên dựa vào tên interface `eth0` để suy default gateway? Vai trò `--gw-priority` là gì?
11. Vì sao cấu hình `services.web.networks` trong Compose đáng tin cậy hơn `docker network connect` thủ công cho môi trường cần recreate?
12. Gắn một container debug vào backend network là bước có rủi ro gì về bảo mật, và nên áp dụng những kiểm soát nào?

### 14.2. Bài tập thực hành mở rộng

1. Tạo `net-lab-front` và `net-lab-back`, chạy client và backend ở hai mạng khác nhau; chứng minh chưa phân giải được DNS.
2. Dùng `docker network connect` để thêm client vào back; kiểm tra `docker inspect` và gọi HTTP bằng tên `net-lab-db`.
3. Ngắt client khỏi back, kết nối lại với `--alias diagnostic-client` và giải thích phạm vi DNS alias.
4. Dùng `docker network disconnect`, ghi nhận tên backend không còn phân giải từ client nhưng container vẫn chạy.
5. Khôi phục membership, ghi nhận khả năng IP đã đổi và mô tả cách application kết nối lại.
6. Chỉ trong môi trường lab phù hợp, tạo subnet tĩnh không xung đột và thử `--ip`. So sánh với cấp IP tự động.
7. Tạo Compose project với service ở front/back và một service nối cả hai; sửa `compose.yaml` để thay topology rồi dùng `docker compose up -d` cập nhật.
8. Xây checklist thay đổi mạng cho một service production giả định: kiểm tra phụ thuộc, thời gian bảo trì, thao tác thực thi, kiểm thử sau thay đổi và rollback.

## Tài liệu tham khảo

- [Docker CLI — docker network connect](https://docs.docker.com/reference/cli/docker/network/connect/): cú pháp, `--alias`, `--ip`, `--ip6`, `--gw-priority` và network membership.
- [Docker CLI — docker network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/): điều kiện container đang chạy, `--force` và ví dụ disconnect.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): multiple networks, route/gateway, network modes và kết nối.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge, default bridge, DNS tự động và khả năng connect/disconnect nóng.
- [Docker CLI — docker network create](https://docs.docker.com/reference/cli/docker/network/create/): tạo bridge, subnet, IPAM và các option.
- [Docker CLI — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): xác minh endpoint và cấu hình network.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): cách Compose quản lý network và service discovery.
- [Docker Compose — Networks reference](https://docs.docker.com/reference/compose-file/networks/): top-level network, internal và external network.
- [Docker Compose — Services reference](https://docs.docker.com/reference/compose-file/services/): khai báo `services.<name>.networks`, alias và gateway priority.
