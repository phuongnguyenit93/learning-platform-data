# Phân biệt loopback của container với loopback máy chủ

## Mục tiêu học tập

Trong chương **Docker và container** của mô-đun **NETWORK_TROUBLESHOOTING**, lỗi thường gặp là: “Dịch vụ trong container trả lời trên `localhost`, nhưng máy chủ hoặc container khác không gọi được.” Một đồng nghiệp có thể thử `http://127.0.0.1:8080` trên host, một đồng nghiệp khác thử cùng URL bên trong container, nhưng **hai phép thử đi tới hai network stacks khác nhau** khi container dùng network namespace riêng.

Bài này hướng dẫn **phân biệt loopback của container với loopback máy chủ**, từ đó khoanh vùng nguyên nhân theo trình tự: triệu chứng và nguồn truy cập → Docker network namespace → địa chỉ bind của tiến trình → cổng publish → DNS/route/NAT/firewall → TCP → TLS/HTTP và log. Mục tiêu là thu bằng chứng bằng công cụ đo và quan sát, không sửa Docker hoặc firewall theo phỏng đoán.

Sau bài học, bạn có thể:

1. Giải thích chính xác `127.0.0.1`, `::1` và `localhost` trong **host**, **container A**, **container B** và chế độ chia sẻ network namespace.
2. Đọc sơ đồ **loopback, eth0, veth, Linux bridge, gateway, DNAT/published port** và biết đường đi khác nhau trên Docker Desktop/rootless.
3. Phân biệt ứng dụng bind `127.0.0.1` với bind `0.0.0.0` hoặc `[::]` trong container.
4. Hiểu khác biệt giữa **container port**, **host-published port** qua `-p`, khai báo `EXPOSE` và xuất bản tất cả exposed ports bằng `-P`.
5. Kết nối giữa containers trên user-defined bridge bằng **tên container/service + container port**, không mặc định gọi `localhost`.
6. Hiểu `host.docker.internal`, `host-gateway`, bridge gateway, `--network host` và `--network container:...` cùng các giới hạn nền tảng.
7. Chạy các phép kiểm **chỉ đọc, có giới hạn**: `docker inspect`, `docker ps`, `docker network inspect`, `docker exec` để quan sát, `ss`, `ip`, `getent` và `curl` khi có quyền.
8. Đọc kết quả `Connection refused`, `timeout`, `Name resolution failed`, HTTP 502/504 và TLS errors mà không quy mọi lỗi cho loopback.
9. Viết biên bản thể hiện **điểm phát sinh request, đích thực, IP:port, namespace, network driver, bind và published port**, ghép bằng chứng từ logs/capture.

> **Nguyên tắc:** `localhost` có nghĩa “chính network namespace của tiến trình đang thực hiện kết nối”, không nhất thiết là “máy vật lý chạy Docker”. Không tự mở `0.0.0.0` hoặc publish cổng ra Internet chỉ để thử kết nối.

## 1. Loopback là gì và vì sao cùng 127.0.0.1 lại khác đích?

Địa chỉ IPv4 `127.0.0.0/8` dành cho loopback, thường dùng `127.0.0.1`. IPv6 loopback là `::1`. Traffic tới địa chỉ loopback **không cần rời network stack của namespace đang dùng**. Tên `localhost` có thể được resolve thành `127.0.0.1`, `::1` hoặc các địa chỉ khác tùy file hosts/resolver và ứng dụng, nên cần xác minh address family khi có lỗi chỉ xảy ra trên IPv4/IPv6.

Một Docker container dùng bridge network trên Linux thông thường có **network namespace riêng** và interface loopback `lo` riêng. Vì vậy:

~~~text
Host network namespace                  Container A network namespace
+-----------------------------+         +------------------------------+
| lo: 127.0.0.1, ::1          |         | lo: 127.0.0.1, ::1           |
| NIC: 192.0.2.10             |         | eth0: 172.18.0.2            |
|                             |         |                              |
| host curl 127.0.0.1:8080    |         | curl 127.0.0.1:8080          |
|    -> host loopback         |         |    -> container A loopback   |
+-----------------------------+         +------------------------------+
                            (không cùng loopback)
~~~

Như vậy, nếu server chạy **trong container A** và bind `127.0.0.1:8080`, request đến `127.0.0.1:8080` **bên trong A** có thể thành công, nhưng kết nối từ host tới `127.0.0.1:8080` đang thử **host loopback**. Hai chuỗi IP:port giống nhau nhưng **không chỉ cùng socket**.

### 1.1. Điểm quan sát quyết định ý nghĩa

| Lệnh được chạy ở đâu | `127.0.0.1:8080` trỏ tới đâu? |
| --- | --- |
| Terminal trên host Linux | Socket trên loopback của **host** |
| `docker exec` trong container A | Socket trên loopback của **A** |
| `docker exec` trong container B có netns riêng | Socket trên loopback của **B** |
| Process dùng `--network host` trên Docker Engine Linux native | Host network namespace, nên chia sẻ host loopback |
| Process dùng `--network container:A` | Network namespace của **A**, chia sẻ loopback với A |
| Process trong Kubernetes Pod chung netns | Pod network namespace, chia sẻ loopback trong Pod; đây là mô hình riêng |

**Không áp dòng “mỗi container có loopback riêng” cho container đã chủ đích chia sẻ network namespace.** Phải xem `HostConfig.NetworkMode` và runtime/platform trước.

### 1.2. 127.0.0.1 không phải IP eth0 của container

Một container bridge thường có IP như `172.18.0.2` trên `eth0`. IP đó là địa chỉ để các peer trên mạng container hoặc host native Linux giao tiếp theo route/firewall phù hợp. Nó **khác `127.0.0.1`**, vốn chỉ đi tới loopback tại nơi chạy lệnh.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` trong bài là dải tài liệu. `172.18.0.0/16` chỉ là **ví dụ mạng Docker**, không phải subnet mặc định bảo đảm của mọi máy.

## 2. Linux Docker bridge: container và host liên lạc theo đường nào?

Một bridge user-defined có thể có topology:

~~~text
              Linux host network namespace
   +-------------------------------------------------+
   | NIC ngoài: 192.0.2.10                           |
   | lo: 127.0.0.1                                   |
   | bridge br-xxxx: 172.18.0.1                       |
   | vethA ---- bridge ---- vethB                     |
   +----|---------------------|----------------------+
        |                     |
  +-----|---------------+ +---|-------------------+
  | Container A netns   | | Container B netns     |
  | lo 127.0.0.1        | | lo 127.0.0.1          |
  | eth0 172.18.0.2     | | eth0 172.18.0.3       |
  | API :8080           | | Worker                |
  +---------------------+ +-----------------------+
~~~

Trên **Docker Engine Linux native với bridge network** thường có veth pairs, Linux bridge, địa chỉ IP và NAT/firewall phù hợp. Đây là mô hình để suy luận về **đường mạng**, không phải bảo đảm mọi cài đặt Docker dùng đúng `docker0` hay subnet `172.17.0.0/16`.

Trên **Docker Desktop Windows/macOS**, Docker Engine và bridge thường nằm trong VM/network virtualization. Host OS không nhất thiết truy cập trực tiếp container IP và cũng có thể không thấy Linux bridge/veth từ terminal host. Trong **rootless Docker**, mạng và port forwarding còn có thể qua user-space networking. Vì vậy **quan sát Docker Desktop không phải luôn là Linux host namespace trong VM**.

### 2.1. Những thành phần cần phân biệt

- **lo trong container:** traffic local của container.
- **eth0 trong container:** interface nối với Docker network qua endpoint/virtual networking.
- **veth/bridge trên Linux Engine:** hỗ trợ forwarding giữa containers và host theo network driver/policy.
- **Bridge gateway:** địa chỉ như `172.18.0.1` có thể là địa chỉ của host phía bridge trên Linux native, nhưng **không phải host loopback**.
- **Host published port:** một cơ chế đưa kết nối tới host IP:port vào container IP:port (NAT/user-space forwarding tùy nền tảng).
- **Remote client:** máy khác kết nối tới host IP:port và cần qua firewall, policy và port binding.

### 2.2. IP container có thể thay đổi

Khi container được recreate hoặc network thay đổi, IP như `172.18.0.2` có thể đổi. Đối với **nhiều containers trong cùng user-defined bridge**, nên dùng **DNS tên service/container** khi phù hợp, không hardcode container IP. Nếu container ở khác network, tên dịch vụ có thể không resolve/không reachable, dù cả hai cùng một Docker host.

## 3. Ứng dụng bind 127.0.0.1, 0.0.0.0 hay [::] bên trong container?

Một HTTP server cần **bind socket** vào địa chỉ mà các kết nối sẽ nhắm tới. Khác biệt này quyết định liệu một request từ ngoài network namespace có thể tới listener không.

~~~text
Container A netns:
  lo:   127.0.0.1
  eth0: 172.18.0.2

APP bind 127.0.0.1:8080:
  curl trong A tới 127.0.0.1:8080  -> có thể OK
  Container B tới 172.18.0.2:8080 -> không match listener đó
  Host -p 8080:8080 forward tới eth0 -> có thể bị refused

APP bind 0.0.0.0:8080:
  curl trong A tới 127.0.0.1:8080  -> thường OK qua IPv4 wildcard
  Container B tới 172.18.0.2:8080 -> có thể OK nếu network/policy cho phép
  Host published port -> có thể OK nếu forwarding/firewall đúng
~~~

### 3.1. Bảng bind và khả năng nhận kết nối

| Địa chỉ ứng dụng bind **bên trong container A** | Local từ A | Từ B qua A:8080 | Qua host published port |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Có thể nhận qua A loopback | Thường không, vì đích là A eth0 | Thường không, vì chuyển tiếp tới A eth0 |
| `0.0.0.0:8080` | Có thể nhận IPv4 | Có thể nếu hai container có route/network | Có thể nếu publish/ACL/NAT đúng |
| `172.18.0.2:8080` | Qua đúng container IP, không phải A loopback | Có thể nếu network/policy đúng | Có thể nếu forwarding tới IP đó |
| `[::1]:8080` | IPv6 loopback của A | Không trực tiếp từ netns khác | Không bằng IPv4 publish thông thường |
| `[::]:8080` | IPv6 wildcard | Phụ thuộc IPv6 routing và socket options | Phụ thuộc IPv6 enable/publish và socket configuration |

**Cẩn trọng IPv6:** `[::]` có thể nhận cả IPv4-mapped connections nếu dual-stack được bật, hoặc chỉ IPv6 nếu `IPV6_V6ONLY` bật. Không mặc định `[::]:8080` đồng nghĩa listener IPv4 `0.0.0.0:8080`.

### 3.2. “Bật 0.0.0.0” là thay đổi phạm vi lắng nghe, không phải phép kiểm vô hại

Nếu dịch vụ bind `0.0.0.0`, nó nhận kết nối trên các địa chỉ IPv4 phù hợp trong **container namespace**, nhưng **không có nghĩa tự động public Internet**. Phơi bày thực tế còn phụ thuộc Docker network, publish, host bind/firewall, upstream ACL, service auth. Dù vậy thay bind từ `127.0.0.1` sang `0.0.0.0` **có thể mở đường truy cập mới từ các peer trên container network**. Chỉ đề xuất thay khi hiểu security boundary và được phê duyệt.

### 3.3. Một service khỏe ở 127.0.0.1 chưa đủ

Ví dụ process `python -m http.server`, Node.js, Spring Boot, ASP.NET Core, gRPC server hay Redis có thể dùng bind defaults **khác nhau theo framework/config/version**. Một app trả HTTP 200 tại `127.0.0.1` bên trong container không chứng minh app đang lắng nghe trên `eth0`. Phải đọc socket listener tại đúng netns, app startup logs và config.

## 4. Docker -p: host port khác container port

Trong một phép publish kiểu:

~~~text
Host 127.0.0.1:18080 --> Docker forwarding --> Container A 172.18.0.2:8080
       ^                                             ^
       |                                             |
     host port 18080                           container port 8080
~~~

Hai số cổng **có thể khác nhau**. Cú pháp thông thường là:

~~~text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

Ví dụ **minh họa, không tự chạy trên production**:

~~~bash
# Chỉ trong LAB với image/owner/port được phép.
docker run --name lab-api -p 127.0.0.1:18080:8080 demo-api:local
~~~

Ý nghĩa: Docker yêu cầu chuyển TCP kết nối tới **host loopback port 18080** sang **container TCP port 8080**. Để request thành công, container phải có listener phù hợp **trên địa chỉ mà forwarding nhắm tới**, thường là container eth0/IPv4, chứ không chỉ `127.0.0.1` trong container.

### 4.1. Host bind IP của -p độc lập với bind IP của app

Hai cặp sau khác nhau:

- **Host publish bind `127.0.0.1:18080`**: cổng phía host hướng tới loopback host, nhằm hạn chế truy cập từ mạng ngoài (còn phải xét phiên bản, firewall và security policy).
- **Container app bind `0.0.0.0:8080`**: app nhận kết nối IPv4 tới địa chỉ phù hợp bên trong container, kể cả container eth0 khi mạng cho phép.

Kết hợp **host publish loopback** + **container app bind wildcard** thường dùng cho dịch vụ chỉ muốn truy cập từ host qua một cổng riêng, nhưng vẫn phải xem các peer trên Docker network và chính sách nội bộ.

### 4.2. Không ghi HOST_IP trong -p có thể mở cổng rộng

~~~text
-p 18080:8080
~~~

Nếu không chỉ rõ host IP, Docker thường publish lên các địa chỉ host theo default network binding và có thể làm cổng reachable từ **máy khác**, trừ khi policy/firewall giới hạn. Trên Linux có thể có forwarding qua iptables/nftables hoặc docker-proxy; trên Desktop có lớp forwarding trong host/VM. **Không coi -p mặc định là localhost-only.**

### 4.3. EXPOSE khác published port

`EXPOSE 8080` trong Dockerfile là **metadata/tài liệu về port ứng dụng**, không tạo host listening port. `-P` (viết hoa) yêu cầu Docker publish các exposed ports tới host ports do hệ thống cấp phát. `-p` (viết thường) chỉ định mapping cụ thể.

| Khai báo | Tác động |
| --- | --- |
| `EXPOSE 8080` trong image | Ghi metadata, không tự publish ra host |
| `docker run -p 127.0.0.1:18080:8080` | Publish host loopback 18080 → container 8080 |
| `docker run -p 18080:8080` | Publish host port 18080 trên host bind theo cấu hình |
| `docker run -P` | Publish exposed ports trên host ports được Docker chọn |
| Không publish port | Các containers trên cùng network vẫn có thể nói chuyện qua container port nếu được phép |

**Container-to-container traffic không cần -p** khi hai peer có thể kết nối trực tiếp trên Docker network. Đừng publish port ra host chỉ để sửa việc một peer cùng user-defined bridge không tìm được service name.

### 4.4. Đọc published ports từ Docker, không đoán

~~~bash
# Read-only inventory; thay tên container đã được phép xem.
docker ps --filter "name=lab-api" --format "table {{.Names}}\t{{.Ports}}\t{{.Status}}"

docker port lab-api

docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
docker inspect --format '{{.HostConfig.NetworkMode}}' lab-api
~~~

**Lưu ý:** `docker ps` có thể hiển thị cả `8080/tcp` không có mũi tên publish, nghĩa container port **không được publish**. Một dòng như `127.0.0.1:18080->8080/tcp` mới cho thấy mapping được yêu cầu. Với host mode/rootless/desktop hoặc các network drivers khác, hiển thị và datapath thực có thể khác.

## 5. “localhost” đúng hay sai? Ma trận theo nơi phát request

Giả sử container **api** chạy ứng dụng trên **container port 8080** và được nối tới user-defined bridge **app-net**. Container **worker** nối cùng app-net. Host publish `127.0.0.1:18080:8080`. API bind `0.0.0.0:8080`, tất cả các kết nối đều nằm trong phạm vi được phép.

| Nguồn thực hiện request | Địa chỉ đích | Có thể tới API không? | Điều kiện |
| --- | --- | --- | --- |
| Bên trong `api` | `127.0.0.1:8080` | Có | API đang listen và khỏe |
| Bên trong `worker` | `127.0.0.1:8080` | **Không**, nếu worker netns riêng | Nó đang gọi worker |
| Bên trong `worker` | `api:8080` | Có thể | Cùng user-defined network, DNS và policy đúng |
| Host shell | `127.0.0.1:18080` | Có thể | Host publish/forward, app bind và ACL đúng |
| Host shell | `127.0.0.1:8080` | Không do mapping trên | Host chỉ publish 18080, trừ service khác trên 8080 |
| Máy khác trên LAN | `192.0.2.10:18080` | Thường **không** với publish loopback-only | Không được host bind ngoại bộ |
| Bên trong `api` | `host.docker.internal:18080` | Phụ thuộc môi trường | Đây là đường tới host, không phải đường mặc định tự gọi API |
| Host shell | `172.18.0.2:8080` | Phụ thuộc nền tảng | Linux native bridge có thể route trực tiếp; Desktop thường không |

**Thay đổi một dữ kiện** (ví dụ `api` chỉ bind `127.0.0.1:8080`) có thể làm hai hàng từ host/worker **thất bại**, dù hàng từ chính api vẫn hoạt động.

## 6. Container-to-container: gọi tên service, không gọi localhost của peer

Trên **user-defined bridge network**, Docker thường cung cấp cơ chế DNS để containers resolve tên container và network aliases. Docker Compose thường tạo user-defined network cho dự án, cho phép service **worker** gọi **api** theo service name.

~~~text
User-defined bridge app-net

worker (172.18.0.3) ---- DNS resolve api ----> api (172.18.0.2)
worker sends TCP to 172.18.0.2:8080
api listens 0.0.0.0:8080
~~~

Địa chỉ ứng dụng ví dụ:

~~~text
Trong worker:
  http://api:8080/health

Không nên dùng:
  http://localhost:8080/health
  (vì localhost trong worker là worker)
~~~

### 6.1. Có phải container name luôn resolve được?

Không. Điều kiện phổ biến:

- Hai containers phải có **mạng chung** và name/alias được Docker DNS công bố trong phạm vi đó.
- **User-defined bridge** hỗ trợ automatic DNS-based name resolution; **default bridge** không có cùng tính năng name resolution tự động theo cách user-defined bridge.
- Với Compose, **service name** thường là lựa chọn ổn định hơn IP container, nhưng kết nối thực vẫn cần port và protocol đúng.
- Container có thể có **nhiều network interfaces**, và kết quả DNS/IP/path cần xét network chung.
- Network policy/iptables/bridge isolation hoặc dịch vụ chỉ bind loopback vẫn có thể làm kết nối thất bại dù DNS resolve đúng.

### 6.2. Port nội bộ và port publish không được nhầm

Nếu Docker publish `host:18080 → api:8080`, container worker cùng network thường gọi **`api:8080`**, **không gọi `api:18080`**. Port 18080 là cổng ở phía host trong mapping, không tự mở thêm listener 18080 bên trong api.

### 6.3. DNS thành công không chứng minh TCP/HTTP thành công

Resolve `api` ra IP container chỉ chứng minh bước DNS. Nếu TCP refused, kiểm tra app bind/port/listener. Nếu timeout, kiểm tra network membership, ACL/firewall và datapath. Nếu HTTP 503/504, xem application/upstream logs, không thay network chỉ vì status code.

## 7. Container-to-host: host.docker.internal và bridge gateway

Vấn đề khác: một process **trong container** cần gọi dịch vụ chạy **trên host**, ví dụ một database hoặc HTTP mock server.

**Sai lầm phổ biến:** cấu hình trong container `DATABASE_HOST=127.0.0.1` rồi mong nó trỏ tới database trên host. Trên Docker bridge mặc định, `127.0.0.1` là container, nên database trên host không tự xuất hiện tại đó.

### 7.1. Docker Desktop trên Windows/macOS

Docker Desktop thường cung cấp tên `host.docker.internal` để container gọi host qua networking integration của Desktop:

~~~text
Container client -> host.docker.internal:5432 -> Host service
~~~

Tên này **không phải 127.0.0.1 trong container** và không bảo đảm app trên host reachable nếu service, host firewall, forwarding và quyền không cho phép. Docker Desktop networking qua VM cũng không nhất thiết tương đương gateway `172.17.0.1` của native Linux bridge.

### 7.2. Docker Engine Linux native

Tên `host.docker.internal` **không bắt buộc được tạo sẵn** trong container. Docker Engine hỗ trợ giá trị đặc biệt `host-gateway` để cấu hình ánh xạ tên tới host gateway phù hợp, chẳng hạn qua tùy chọn tạo container **khi được phê duyệt**:

~~~bash
# CHỈ minh họa cấu hình tạo container trong LAB, không áp lên production.
docker run --add-host=host.docker.internal:host-gateway demo-client:local
~~~

Một container dùng user-defined bridge có thể nhìn thấy gateway như `172.18.0.1`, nhưng **không mặc định gateway luôn là 172.17.0.1**, và mapping host-gateway còn phụ thuộc daemon/network configuration.

### 7.3. Host service chỉ bind 127.0.0.1 có thể không reachable qua gateway

Trên Linux native, nếu host database chỉ bind `127.0.0.1:5432`, container kết nối tới **bridge gateway IP:5432** sẽ không match listener chỉ nằm trên host loopback. Thay DNS thành host gateway **không tự tạo khả năng truy cập**. Cần xét giải pháp thiết kế an toàn như proxy được kiểm soát, service bind đúng interface được bảo vệ hoặc shared network namespace nếu được phê duyệt.

Trên Docker Desktop, một số cơ chế chuyển tiếp có hành vi khác Linux native; **không khái quát kết quả từ một nền tảng sang tất cả**.

### 7.4. Vì sao không đề xuất bind 0.0.0.0 ngay lập tức?

Mở host database ra mọi interface có thể phơi dịch vụ ra LAN/Internet, phá segmentation hoặc yêu cầu auth. Nếu mục tiêu là container gọi một service trên host, ưu tiên xác định **nền tảng, source container, host bind, firewall và phạm vi truy cập được phép** rồi lựa chọn kiến trúc an toàn, không mở port tràn lan.

## 8. Network modes làm thay đổi kết luận về localhost

Docker hỗ trợ nhiều network modes. Loopback semantics cần kiểm tra theo **network namespace thực**, không chỉ theo từ “container”.

| Network mode | Loopback từ process trong container | Đặc điểm |
| --- | --- | --- |
| `bridge` | Container netns riêng | Phổ biến; dùng eth0, bridge/NAT |
| User-defined `bridge` | Container netns riêng | Có DNS container/service names trong mạng chung |
| `none` | Netns riêng chỉ có loopback (cần kiểm tra lo state) | Không có egress mạng mặc định |
| `host` (Linux native) | **Chia sẻ host netns và host loopback** | Không có mapping -p riêng; ports có thể xung đột với host |
| `container:other` | **Chia sẻ netns của container other** | Hai process có cùng loopback và địa chỉ/ports |
| Một số container/pod runtimes khác | Phụ thuộc chia sẻ netns | Không thể giả định mỗi process có localhost riêng |

### 8.1. --network host trên Linux

Ở host networking native Linux, process container dùng network namespace của host. Vì vậy, từ process ấy, `127.0.0.1:8080` là host loopback; nếu có listener host port 8080 được cấp quyền, process có thể gọi được. Nhưng mode này **giảm cách ly network**, có thể xung đột host ports và `-p` không có ý nghĩa publish như bridge mode (thường bị bỏ qua hoặc cảnh báo).

**Không đổi sang host network chỉ để sửa lỗi localhost.** Đó là quyết định kiến trúc/an ninh, không phải phép đo.

### 8.2. Docker Desktop host network cần kiểm tra phiên bản/tính năng

Docker Desktop có thể hỗ trợ host networking trong một số bản/cấu hình với tùy chọn phải bật, nhưng semantics/giới hạn của host ↔ Linux VM khác engine Linux native. Không khẳng định `--network host` trên mọi Desktop luôn có toàn bộ hành vi giống host netns vật lý Linux. Ghi phiên bản, OS và feature configuration thực.

### 8.3. --network container:A và shared netns

Hai containers dùng **cùng network namespace** thì `127.0.0.1` được chia sẻ giữa chúng, dù process/filesystem có thể tách. Tuy nhiên việc bind trùng port có thể xung đột, và Docker giới hạn một số network-related options khi chia sẻ namespace. Đây là trường hợp ngoại lệ quan trọng với câu “localhost chỉ là bản thân container”.

### 8.4. None không phải lỗi DNS

Container dùng `--network none` chủ ý không có external network interface mặc định. Ứng dụng vẫn có thể tự gọi loopback nếu interface được bật; không thể kỳ vọng route ra Internet hay bridge peers. Nếu `curl localhost` hoạt động còn HTTP call từ host thất bại, trước hết xác minh network mode thay vì chỉnh DNS.

## 9. IPv4, IPv6 và địa chỉ localhost

Tên `localhost` là **hostname**, không phải một literal IP duy nhất. Resolver trong container có thể trả `::1` trước `127.0.0.1` hoặc ngược lại, tùy `/etc/hosts`, NSS và client.

Nếu server chỉ listen `127.0.0.1:8080` nhưng client cố nối `::1:8080`, kết quả có thể refused dù IPv4 listener khỏe. Để phân biệt:

~~~bash
# CHỈ khi đúng container có curl và endpoint được phép.
curl -4 --connect-timeout 3 --max-time 8 -v http://localhost:8080/health
curl -6 --connect-timeout 3 --max-time 8 -v http://localhost:8080/health
~~~

`-4`/`-6` giúp kiểm tra family; `curl` thất bại trên IPv6 không chứng minh IPv4 hỏng. Nếu container không có IPv6 enable hoặc không có usable IPv6 route, cần ghi rõ điều đó. **Không tắt IPv6 hoặc thay /etc/hosts chỉ để xóa symptom khi chưa hiểu app.**

### 9.1. Host publish IPv4 và IPv6 có thể khác

Docker port publishing có thể bind host IPv4, IPv6 hoặc cả hai tùy options, Docker version và network setup. `127.0.0.1:18080` chỉ có ý nghĩa IPv4 host loopback; `[::1]:18080` là IPv6 loopback. Không suy từ một mapping IPv4 rằng IPv6 host loopback cũng được publish.

### 9.2. TLS chứng chỉ và localhost

Khi test `https://127.0.0.1:8443`, TLS certificate có thể hợp lệ cho `api.example.test` chứ không hợp lệ với IP loopback. Kết nối TCP thành công nhưng TLS verify failed **không phải Docker network lỗi**. Cần giữ đúng hostname/SNI và endpoint được phép; đừng tự thêm `-k` hay tắt verify để “chữa” lỗi.

## 10. Lệnh quan sát Docker không sửa container

Trước khi dùng bất kỳ lệnh `docker` nào, xác nhận đúng Docker context/daemon, quyền và tên container. Việc đọc `docker inspect` có thể trả thông tin mạng nhạy cảm; chỉ trích thông tin cần thiết, không xuất secrets/environment ra ngoài.

~~~bash
# Phiên bản và Docker context giúp biết đang nhìn daemon nào.
docker version
docker context show

# Chỉ xem container và published port.
docker ps --filter "name=lab-api" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# Network mode, port mapping và IP container.
docker inspect --format '{{.HostConfig.NetworkMode}}' lab-api
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
docker inspect --format '{{json .NetworkSettings.Networks}}' lab-api

# Logs có giới hạn, không theo dõi vô hạn.
docker logs --since 10m --tail 100 lab-api
~~~

**Cẩn trọng:** `docker inspect` không nên xuất toàn bộ `Config.Env` nếu chứa password/token. `docker logs` cũng có thể chứa credentials/request payload; cần bảo vệ.

### 10.1. Đọc thành viên network và gateway

~~~bash
# Chỉ đọc network được chủ sở hữu cho phép.
docker network inspect app-net

# Nếu cần xem bridge host trên Linux native và được phép.
ip -br addr
ip route
~~~

Không suy network subnet từ tên mặc định `docker0`; user-defined bridges thường có tên `br-...`, Docker Desktop bridge có thể nằm trong VM. Trong output network inspect, xem **driver**, **IPAM subnet/gateway**, **connected containers**, không đưa kết quả nguyên văn vào tài liệu công khai nếu có dữ liệu nội bộ.

### 10.2. docker exec có tạo process quan sát

`docker exec` **chạy một process mới bên trong container**; lệnh bên trong có thể chỉ đọc, nhưng vẫn yêu cầu quyền Docker và tạo tác động CPU ngắn. Dùng với container được cấp quyền, tránh tự cài công cụ hoặc chỉnh cấu hình production.

~~~bash
# Kiểm tra nội bộ trong container có sh và công cụ tương ứng.
docker exec lab-api sh -c 'hostname; ip -br addr; ip route'
docker exec lab-api sh -c 'ss -lnt'
docker exec lab-api sh -c 'getent hosts localhost'
~~~

Các image tối giản như distroless có thể **không có shell, ip, ss, getent hoặc curl**. Lỗi `exec: "sh": executable file not found` là **thiếu công cụ**, không chứng minh TCP/route bị hỏng. Dùng app logs, health instrumentation hoặc debug workflow đã được phê duyệt; không tự sửa image/deploy để cài tool.

## 11. Kiểm tra tại đúng điểm nguồn và đích

Một chương trình điều tra tốt **đo từ nhiều điểm**:

1. **Bên trong api container:** listener bind gì? Có tự gọi `127.0.0.1:8080` được không?
2. **Bên trong worker container:** DNS `api` resolve IP nào? Gọi `api:8080` ra sao?
3. **Host shell:** Docker publish host IP:port nào? Gọi `127.0.0.1:18080` có đi qua mapping không?
4. **Máy từ xa nếu trong phạm vi:** cổng host có được bind ra LAN và ACL/firewall cho phép không?
5. **Logs và packet capture:** request có vào service không? Nếu không, dừng ở chặng nào?

### 11.1. Lệnh curl có giới hạn khi đã được cấp quyền

~~~bash
# Host -> host-published localhost port, chỉ khi được phép.
curl -4 --connect-timeout 3 --max-time 8 -v http://127.0.0.1:18080/health

# Trong API container -> chính loopback của API, nếu có curl.
docker exec lab-api sh -c 'curl -4 --connect-timeout 3 --max-time 8 -v http://127.0.0.1:8080/health'

# Trong worker -> tên service trên mạng chung, nếu có curl.
docker exec lab-worker sh -c 'curl -4 --connect-timeout 3 --max-time 8 -v http://api:8080/health'
~~~

Không chạy một loop curl vô hạn hoặc load test làm đầy link. `curl` tạo kết nối HTTP thực; chọn health endpoint cho phép và không dùng GET trên endpoint có side effects.

### 11.2. Đọc listener ở đúng namespace

Trên Docker Engine Linux native, để xem listener app bind gì, `ss -lnt` **bên trong container** có thể cho:

~~~text
State  Recv-Q Send-Q  Local Address:Port
LISTEN 0      128     127.0.0.1:8080
~~~

Đây là bằng chứng listener chỉ lắng nghe trên A loopback. Nếu nhìn `ss -lnt` trên **host**, có thể thấy hoặc không thấy listener host publish tùy Docker NAT/user-space proxy; **vắng một socket host :18080 trong ss chưa tự chứng minh Docker không publish**. Phải xem Docker mapping và kiểm tra kết nối thật.

### 11.3. Thất bại ở một điểm không đủ định vị

Nếu `docker exec api curl localhost` thành công nhưng `curl host:18080` thất bại, còn nhiều giả thuyết: API bind loopback, wrong container port, Docker forwarding/ACL, Docker Desktop VM, host bind khác, host firewall hoặc hai phép test dùng **hai protocol/địa chỉ khác**. Muốn kết luận phải đối chiếu listener, `docker port` và DNS/route trong đúng namespace.

## 12. Phân biệt lỗi DNS, connect, TLS và HTTP

| Dấu hiệu | Lớp nghi vấn | Bước kiểm tra phân biệt |
| --- | --- | --- |
| `Could not resolve host: api` | Docker DNS/network membership | Có mạng chung? Tên service đúng? |
| `Connection refused` tới container IP:port | Không có listener phù hợp hoặc RST/policy | `ss -lnt` trong api, bind IP, container port |
| `Connection refused` tại host loopback | Không có host mapping/listener, Docker forwarding hoặc đích từ chối | `docker port`, host IP/port, app listener |
| `Connection timed out` | Packet/filter/route/return path, service unresponsive | Route/ACL, two-sided packet trace có giới hạn |
| TCP OK nhưng `SSL certificate problem` | TLS hostname/trust | SNI, cert SAN/chain, DNS name |
| HTTP 404 | App/router/URL | Path/Host header, app logs |
| HTTP 502/504 từ proxy | Upstream/proxy/application | Proxy→backend socket, request ID, upstream logs |
| Container DNS đúng, TCP timeout | Transport hoặc policy, không phải DNS riêng | Listener, route, firewall/ACL, packet capture |
| Host curl OK, worker localhost fail | Worker localhost không phải api | Dùng api service name trên shared network |

### 12.1. Refused khác timeout

`Connection refused` thường phù hợp với TCP RST hoặc lỗi cục bộ khi không có listener/forward phù hợp. `Timeout` phù hợp với không nhận phản hồi kịp, ví dụ firewall drop, route/return path hay service bị treo; nhưng không xác định hop nào chỉ từ thông báo. Nếu packet capture có gaps, cần kiểm tra capture dropped stats trước khi quy router làm mất gói.

### 12.2. TCP connected khác ứng dụng khỏe

Một published port có thể cho TCP handshake thành công nhưng app trả 500, proxy trả 504 hoặc TLS handshake fail. Đừng sửa Docker bridge/NAT khi bằng chứng cho thấy TCP đã đến đúng process; hãy theo request ID, HTTP status, upstream dependencies và logs.

## 13. Phân biệt năm địa chỉ được gọi là “host”

Từ “host” trong hội thoại vận hành thường không đủ rõ. Cần yêu cầu người báo lỗi cung cấp **địa chỉ, cổng và điểm phát request**, vì các khái niệm sau có thể rất khác nhau:

| Tên gọi | Ví dụ | Bản chất |
| --- | --- | --- |
| Host loopback | `127.0.0.1` trong terminal host | Local endpoint của host namespace |
| Container loopback | `127.0.0.1` trong `api` | Local endpoint của netns API |
| Host bridge gateway | `172.18.0.1` | IP gateway trên Docker bridge Linux native nếu network có cấu hình này |
| Host LAN IP | `192.0.2.10` | Địa chỉ NIC host reachable theo route/firewall |
| Host published endpoint | `127.0.0.1:18080` | Host listener/forwarding endpoint được Docker publish |
| Docker Desktop special hostname | `host.docker.internal` | Tên nội bộ hỗ trợ đường container → host trên các môi trường thích hợp |

**Bridge gateway IP không phải loopback**, kể cả chúng cùng thuộc host Linux. Một host service chỉ bind `127.0.0.1` có thể **không** lắng nghe trên bridge gateway IP. Một host published endpoint có thể map tới **container khác hoặc port khác** với thông tin tên gọi mà đồng nghiệp đưa ra.

### 13.1. Câu hỏi tối thiểu khi nhận báo lỗi

Thay vì hỏi “Có ping được localhost không?”, hãy hỏi:

1. **Chạy lệnh ở đâu?** Host shell, API container, worker container, WSL2 guest, Docker Desktop VM hay máy khác?
2. **Lệnh cụ thể?** Full URL/protocol, hostname/IP, port, IPv4/IPv6.
3. **Service mong đợi chạy ở đâu?** Host process, container process, proxy hay sidecar?
4. **Listener bind gì?** `127.0.0.1`, `0.0.0.0`, container IP hay `[::]`?
5. **Đường nào phải đi qua?** Container DNS, bridge, host publish, NAT, firewall, proxy.
6. **Lỗi nguyên văn và thời gian?** Refused, timed out, DNS, TLS, HTTP 502/504.

Thông tin này giúp tránh hai người “đều curl localhost” nhưng đang thử **hai hệ thống mạng hoàn toàn khác**.

## 14. Ví dụ Docker Compose: API và worker trên cùng network

Giả sử một hệ thống nội bộ có hai services: **api** lắng nghe TCP/8080 và **worker** gọi API. Ví dụ dưới đây là **cấu hình minh họa chỉ dùng trong lab**, không phải file người học cần triển khai lên production. Image `demo-api:local` và `demo-worker:local` chỉ là tên giả định; muốn chạy cần ứng dụng/image thật được phép.

~~~yaml
services:
  api:
    image: demo-api:local
    environment:
      APP_BIND: "0.0.0.0"
      APP_PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - app-net

  worker:
    image: demo-worker:local
    environment:
      API_BASE_URL: "http://api:8080"
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
~~~

Các biến `APP_BIND`/`APP_PORT` chỉ có tác dụng **nếu chính ứng dụng mẫu thực sự đọc chúng**. Cấu hình Compose không tự buộc một binary bất kỳ bind đúng IP.

### 14.1. Truy cập từ host

Host được phép có thể gọi **`http://127.0.0.1:18080/health`** vì Compose publish **host port 18080** tới **API container port 8080**. Bên trong API, app phải nghe trên địa chỉ thích hợp như `0.0.0.0:8080`. Nếu app chỉ bind `127.0.0.1:8080` trong container, host publish có thể không tới được listener ấy.

### 14.2. Truy cập từ worker

Worker dùng **`http://api:8080/health`**, vì `api` là service name trên user-defined network. Nếu worker dùng `http://localhost:8080`, nó sẽ nhắm vào **worker loopback** và thường không có API listener tại đó.

Worker **không cần gọi host port 18080**, vì nó có network path trực tiếp tới API container port 8080. Việc publish host port là để phục vụ đường từ host/nguồn khác theo chính sách, không tạo một đường giao tiếp bắt buộc giữa các containers.

### 14.3. Không có ports có nghĩa containers không nói chuyện được?

Không. Nếu bỏ mục `ports` của API, worker và API vẫn có thể liên lạc qua shared user-defined bridge network nếu routing/policy và app bind cho phép. **`ports` dùng để publish ra host**, không phải khai báo mọi port có thể được trao đổi trong Docker network.

### 14.4. Sự cố chỉ xảy ra sau khi chuyển từ Compose sang docker run

Một app có thể gọi `api` thành công trong Compose vì service discovery của user-defined bridge. Khi chạy độc lập trên default bridge với tên service không được tự resolve theo cùng cơ chế, nó có thể bị DNS error. Không tự đổi URL thành `localhost`: cần xác minh **network membership và name resolution policy**.

## 15. Quy trình chẩn đoán ít tác động theo chín bước

### Bước 1 — Ghi triệu chứng và phạm vi

Ghi lỗi nguyên văn, endpoint, protocol, source IP:port, destination URL/IP:port, thời gian UTC, app/container IDs và người dùng bị ảnh hưởng. Phân biệt `Connection refused` với DNS lookup error, TLS alert và HTTP status.

### Bước 2 — Xác định Docker context và nền tảng

Xác minh đây là Docker Engine Linux native, Docker Desktop Windows/macOS, rootless Docker hay môi trường VM/WSL. Ghi Docker version và context. **Đừng giả định host shell luôn là host namespace của Docker daemon**.

### Bước 3 — Kiểm tra NetworkMode và network membership

Đọc `docker inspect` đúng container: `HostConfig.NetworkMode`, `NetworkSettings.Networks`, driver, IP/container network và gateway. Nếu là `host` hoặc `container:other`, điều chỉnh giả thuyết localhost cho đúng netns chia sẻ.

### Bước 4 — Kiểm tra ứng dụng bind đúng địa chỉ

Trong API container hoặc từ app startup log, xác định socket listener là `127.0.0.1:8080`, `0.0.0.0:8080`, `[::]:8080` hay một địa chỉ cụ thể. Đừng suy từ `EXPOSE` hoặc `docker ps` rằng app chắc chắn đang listen.

### Bước 5 — Kiểm tra container-to-container DNS và đường trực tiếp

Nếu request phát từ worker, xác định hai services có **mạng chung** không, `api` resolve gì trong worker, worker thử **api:8080** hay **localhost:8080**. Kiểm tra connection nhỏ, có quyền, đúng protocol.

### Bước 6 — Kiểm tra host publish endpoint nếu đó là đường mong muốn

Đọc `docker port`/`NetworkSettings.Ports`: host IP, host port, container port, protocol. Nếu mapping là `127.0.0.1:18080:8080`, test host loopback **18080**, không nhầm host **8080**.

### Bước 7 — Kiểm tra chiều từ container về host khi có yêu cầu

Nếu service ở **host**, xem cách container tìm địa chỉ host: `host.docker.internal` trên Desktop, host-gateway mapping hoặc bridge gateway trên Linux native. Kiểm tra host service có bind đúng interface được phép và firewall cho phép không; đừng đổi sang `0.0.0.0` theo cảm tính.

### Bước 8 — Ghép layer TCP/TLS/HTTP và logs

Nếu connect thành công nhưng HTTP lỗi, theo request IDs, upstream dependencies và TLS logs. Nếu refused/timeout, cần route/bridge/NAT/firewall evidence và capture có giới hạn nếu cần. Với Docker Desktop phải xét lớp VM/forwarding trước khi quy lỗi veth/bridge trên host OS.

### Bước 9 — Báo cáo bằng chứng, đề xuất thay đổi có kiểm soát

Trình bày **source namespace → destination IP:port → listener bind → Docker mapping → kết quả test → giới hạn**, ghi cạnh tranh giả thuyết. Chỉ khi có owner và phê duyệt mới đổi bind address, published ports, network mode, firewall hoặc Compose config; đặt baseline, canary, rollback.

## 16. Packet capture: chứng minh đường đi nhưng nhớ giới hạn phép thu

Khi quan sát socket và Docker metadata không đủ, packet capture có thể giúp xác định **SYN/SYN-ACK/RST** xuất hiện ở đâu. Tuy nhiên cần chọn đúng network namespace và interface.

### 16.1. Điểm capture thay đổi điều thấy

~~~text
Client từ LAN
   |
   v
Host NIC (192.0.2.10:18080)
   |
   v
Docker NAT/port forwarding
   |
   v
Bridge/veth (172.18.0.2:8080)
   |
   v
Container eth0 -> App listener
~~~

- Capture ở **host NIC** có thể thấy destination host port 18080.
- Capture ở **bridge/veth** trên Linux native có thể thấy destination container IP:8080 sau NAT, tùy forwarding path.
- Capture **trong container** thấy packets vào container eth0, không nhất thiết thấy host pre-NAT IP/port.
- Traffic từ **API gọi API loopback** có thể chỉ có trên **lo trong container**, không đi qua bridge/veth.
- Trên Docker Desktop, bridge/veth có thể **nằm trong VM**, không thấy từ host Windows/macOS shell.

Nếu capture trên host NIC không thấy request API tự gọi `127.0.0.1` bên trong container, điều đó là **bình thường**: gói loopback không cần rời container namespace.

### 16.2. Lệnh capture có giới hạn cho Linux native

~~~bash
# CHỈ trên interface/flow được phép; địa chỉ IP chỉ minh họa.
# Tối đa 12 giây hoặc 200 packets, điều kiện tới trước.
sudo timeout -s INT 12 tcpdump -ni eth0 \
  -c 200 -s 128 \
  'tcp and host 192.0.2.10 and port 18080'
~~~

Lệnh này quan sát **host NIC** theo filter ví dụ; nếu traffic chỉ đi host loopback hoặc container bridge, **không thấy packet trên eth0 không chứng minh packet chưa từng tồn tại**. Cần xác minh interface/namespace thật và Docker forwarding path trước. Khi xem pcap, kiểm tra `packets dropped by kernel`, NIC/capture losses và snaplen; thiếu record không tự chứng minh router drop.

### 16.3. Tránh phụ thuộc packet capture để xác nhận localhost

Nếu ứng dụng chỉ bind loopback, `ss` trong container và một phép `curl` nhỏ ở đúng nguồn thường đủ phân biệt. Không cần bật promiscuous capture toàn host hoặc ghi full TLS payload khi chỉ cần xác định listener IP.

### 16.4. NAT có thể đổi destination IP:port

Gói trước NAT có thể mang `192.0.2.10:18080`, trong khi sau Docker forwarding mang `172.18.0.2:8080`. Khi so hai pcap, phải ghép NAT mapping và timestamps, không chỉ lọc một 5-tuple cố định. Với user-space proxy hoặc Desktop VM, có thể có **hai TCP connections độc lập** thay vì một forwarding path thuần DNAT.

## 17. Bảo mật, độ tin cậy và các điều không nên làm

Loopback thường được dùng như **security boundary mềm**: tiến trình chỉ muốn nhận local traffic. Thay bind hoặc publish có thể vô tình mở dịch vụ ra vùng mạng rộng hơn.

### 17.1. Rủi ro phổ biến

| Thao tác | Rủi ro |
| --- | --- |
| Đổi app bind từ `127.0.0.1` thành `0.0.0.0` | Peer khác trên container network có thể truy cập |
| Đổi `-p 127.0.0.1:18080:8080` thành `-p 18080:8080` | Host port có thể tiếp cận từ nhiều interfaces/LAN |
| Dùng `--network host` | Giảm network isolation, xung đột ports, mở rộng bề mặt truy cập |
| Tắt iptables/nftables hoặc firewall | Thay chính sách cho nhiều services, tạo lỗ hổng |
| Dùng `--privileged` để debug | Quyền container quá rộng, không cần cho kiểm tra thông thường |
| Chạy script cài curl/ss vào container production | Sửa image/runtime, có thể vi phạm immutability và policy |
| Bật tcpdump toàn host vô hạn | Gây tải, mất gói capture, lưu dữ liệu nhạy cảm |
| Đăng nguyên `docker inspect` hoặc env | Có thể lộ token/secret/internal topology |

Trong mọi trường hợp, dùng **lệnh đọc trước**, kiểm tra owner và mục tiêu truy cập. Nếu thay đổi thật cần giải pháp bền vững (địa chỉ bind, proxy, segmentation), thử trên lab/canary có phê duyệt và kế hoạch rollback.

### 17.2. Docker API access cũng nhạy cảm

Người có quyền điều khiển Docker daemon có thể có khả năng ảnh hưởng đáng kể tới host/containers. Chỉ dùng `docker exec`, `docker inspect` và network commands trong phạm vi được cấp quyền, không mở Docker daemon TCP API hoặc mount Docker socket vào container chỉ để tiện debug.

### 17.3. Một health check “localhost OK” là bằng chứng giới hạn

Docker health check có thể chạy **bên trong container** và dùng `127.0.0.1:8080`; nó có thể báo healthy dù host published port sai hoặc container peers không kết nối được. Ngược lại, health check có thể fail do thiếu binary/path khi service vẫn hoạt động qua mạng. Đọc **Healthcheck command**, thời điểm và log thay vì đồng nhất `healthy` với externally reachable.

## 18. Các biến thể khó: rootless, sidecar và reverse proxy

### 18.1. Rootless Docker

Rootless Docker có thể dùng user-space networking/port forwarding và các giới hạn khác so với rootful Linux bridge. Đường từ host đến container hoặc từ container đến host **không nhất thiết trùng mô hình docker0/veth trên host rootful**. Cần ghi rõ mode và đọc mapping/behavior thực; đừng yêu cầu sửa iptables host nếu datapath chủ yếu qua rootless forwarding.

### 18.2. Sidecar chia sẻ namespace

Nếu hai processes/containers chia sẻ network namespace, ví dụ một mô hình sidecar chủ đích, chúng có thể gọi nhau bằng `127.0.0.1:PORT`. Điều này là **ngoại lệ hợp lệ** với quy tắc mỗi container network bridge riêng. Trong Kubernetes Pod, containers dùng chung network namespace ở cấp Pod nên localhost giữa containers trong Pod có thể hoạt động; không áp suy luận đó cho hai Docker Compose services độc lập.

### 18.3. Reverse proxy chạy ở đâu?

Có hai mô hình phải tách:

~~~text
Mô hình 1:
Host Nginx -> published host port -> API container

Mô hình 2:
Proxy container -> api:8080 trên shared Docker network
~~~

Trong mô hình 1, proxy trên host dùng **host-published port** nếu thiết kế như vậy. Trong mô hình 2, proxy container dùng **service name + container port**, không mặc định `localhost`. Nếu proxy và API chia sẻ netns, localhost có thể hợp lệ, nhưng đó là cấu hình khác.

### 18.4. Localhost trong biến môi trường có thể là dấu vết cấu hình cũ

Một app trước khi container hóa có `API_URL=http://localhost:8080` vì mọi process chạy trên host. Khi tách thành hai containers độc lập, URL đó cần được đánh giá lại theo topology. Không thay URL bằng `0.0.0.0`: **0.0.0.0 là địa chỉ bind wildcard, không phải địa chỉ đích thích hợp để client gọi một service**. Đích phải là **DNS service name, địa chỉ container/host phù hợp hoặc proxy endpoint**.

### 18.5. Docker DNS và custom network không thay thế firewall

Hai containers có thể resolve nhau nhưng không connect được nếu application bind loopback, network isolation, bridge filtering, host firewall hoặc proxy path sai. DNS success chứng minh bước tên→IP; **không chứng minh TCP/HTTP thành công**.

## 19. Mười hai tình huống chẩn đoán có lời giải

### Tình huống A — Trong API curl localhost OK, host gọi published port refused

**Dữ kiện:** API trong container trả HTTP 200 khi gọi `127.0.0.1:8080`. Docker mapping là `127.0.0.1:18080->8080/tcp`. Bên trong container `ss -lnt` cho listener `127.0.0.1:8080`, không có listener trên eth0/wildcard.

**Diễn giải:** app chỉ bind loopback của container nên host-forwarded traffic tới container eth0 không match listener. Đối chiếu quyền/an ninh trước khi chuyển app bind tới interface phù hợp; không tăng port host hoặc chỉnh DNS để chữa.

### Tình huống B — Worker gọi localhost và gặp Connection refused

**Dữ kiện:** API và worker nằm trên cùng user-defined bridge; API lắng nghe `0.0.0.0:8080`. Worker cấu hình `API_URL=http://localhost:8080`, trả refused.

**Diễn giải:** localhost trong worker là **worker loopback**. Dùng **`http://api:8080`** theo service discovery nếu được thiết kế/cho phép, kiểm chứng network membership và port. Không cần publish host port cho peer cùng Docker network.

### Tình huống C — EXPOSE 8080 nhưng docker port không có mapping

**Dữ kiện:** Dockerfile có `EXPOSE 8080`, `docker ps` hiện `8080/tcp` nhưng không có `HOST_PORT->8080`. Host gọi `localhost:8080` refused.

**Diễn giải:** EXPOSE là metadata, **không tự tạo host publish**. Nếu kiến trúc cần host access, cần thiết kế mapping có quyền; không kết luận app/container không chạy chỉ từ host localhost refused.

### Tình huống D — Host publish port 18080 nhưng người dùng gọi 8080

**Dữ kiện:** `docker port api` ghi `8080/tcp -> 127.0.0.1:18080`; app bind wildcard, host `127.0.0.1:18080` trả 200, host `127.0.0.1:8080` refused.

**Diễn giải:** người dùng nhầm **host port** với **container port**. Không đổi app để lắng nghe thêm 18080; tài liệu hóa đúng endpoint phía host.

### Tình huống E — Container gọi host database qua localhost

**Dữ kiện:** DB chạy trên host; app container cấu hình `DB_HOST=127.0.0.1`, báo refused. Docker bridge netns riêng.

**Diễn giải:** container tự gọi mình, không gọi DB host. Trên Desktop có thể dùng `host.docker.internal` khi host service có thể truy cập; trên Linux native xem gateway/host-gateway và host bind/firewall. **Không tự public database trên 0.0.0.0**.

### Tình huống F — Đã dùng bridge gateway nhưng host DB vẫn refused

**Dữ kiện:** DB host listen `127.0.0.1:5432`, container gọi bridge gateway `172.18.0.1:5432` bị refused.

**Diễn giải:** gateway IP không phải host loopback; DB chỉ bind 127 không match. Cần solution/forwarding an toàn có phê duyệt, không phải sửa DNS hay iptables ngẫu nhiên.

### Tình huống G — Trên Linux native host network thì localhost hoạt động

**Dữ kiện:** Với `--network host` trên Docker Engine Linux native, process container gọi `127.0.0.1:5432` và tới DB host.

**Diễn giải:** host networking chia sẻ host netns, nên localhost chung. **Không dùng kết quả này để tuyên bố bridge mode bị lỗi**; hai network modes có semantics khác. Chuyển sang host mode cần đánh giá quyền/cổng.

### Tình huống H — Hai containers chia sẻ network namespace

**Dữ kiện:** Container B chạy với `--network container:A`; B gọi localhost:8080 tới listener A và thành công.

**Diễn giải:** hai process chia sẻ netns, nên đây là **cùng loopback**. Phải đọc `HostConfig.NetworkMode` trước khi khẳng định localhost sai.

### Tình huống I — Docker Desktop host gọi container IP thất bại, published port thành công

**Dữ kiện:** Trên máy Windows/macOS có Docker Desktop, host gọi `172.18.0.2:8080` timeout nhưng `127.0.0.1:18080` trả 200.

**Diễn giải:** container bridge IP có thể nằm trong Linux VM, host OS không có route trực tiếp tới IP đó; published port qua Docker Desktop forwarding là đường hỗ trợ. Không áp mô hình Linux native bridge vào host Windows/macOS.

### Tình huống J — localhost giải sang IPv6 ::1, app chỉ nghe IPv4

**Dữ kiện:** Trong container, `curl -4 localhost:8080` OK; `curl -6 localhost:8080` refused, app nghe `127.0.0.1:8080` không có `[::1]:8080`.

**Diễn giải:** đây là khác biệt IPv4/IPv6 listener, **không phải mạng bridge hỏng**. Xác minh resolver và socket family của app; không tắt IPv6 theo phỏng đoán.

### Tình huống K — Proxy container trả 502 dù host publish khỏe

**Dữ kiện:** Host gọi `127.0.0.1:18080` tới API trả 200. Proxy container cấu hình upstream `http://localhost:8080` rồi trả 502.

**Diễn giải:** proxy localhost là **proxy container**, không phải API. Trong shared bridge proxy nên dùng `api:8080` khi kiến trúc cho phép; xem proxy upstream logs và DNS. Host publish success không chứng minh proxy container biết đường API.

### Tình huống L — Healthcheck trong container healthy nhưng máy khác không reach được

**Dữ kiện:** Healthcheck gọi `127.0.0.1:8080` từ trong API, báo healthy. Docker publish `127.0.0.1:18080:8080`, máy khác LAN truy cập host IP:18080 thất bại.

**Diễn giải:** healthcheck chứng minh local API path; host publish bị giới hạn loopback nên remote LAN thường không tới. Đây có thể là **chính sách an ninh mong muốn**. Không đổi host bind ra tất cả interfaces chỉ để làm healthcheck “được từ xa”.

## 20. Mẫu nhật ký thu thập bằng chứng

~~~text
Incident ID và người quan sát:
Triệu chứng/lỗi nguyên văn, HTTP/TLS code và UTC:
Đích URL, hostname, protocol, port và IP thực:
Nguồn thực hiện request: host/remote/container A/container B:
Docker Engine context/version và OS/platform:
Docker Desktop/rootless/Linux native/VM/WSL:
Container name/ID, owner và service:
NetworkMode/NetworkDriver:
HostConfig.NetworkMode và container network membership:
Network subnet/gateway, eth0, lo và IP container:
API listener process, bind IP:port, IPv4/IPv6:
EXPOSE metadata (nếu có):
Published host IP:port -> container IP:port:
docker port / NetworkSettings.Ports snapshot:
Các containers có shared network/netns không:
DNS service name và kết quả resolve tại source:
host.docker.internal / host-gateway có cấu hình không:
Địa chỉ host service bind và firewall rule liên quan:
Host NAT/port forwarding path, proxy path:
Test từ trong API (URL và HTTP/TCP result):
Test từ worker (URL và HTTP/TCP result):
Test từ host shell (URL và HTTP/TCP result):
Test từ remote client nếu được phép:
ss/ip/route/lệnh read-only và output tối thiểu:
Application/proxy logs, request ID, mốc UTC:
Packet capture points/filter/time/capture dropped stats:
Các quan sát E1/E2/E3 có nguồn:
Các giả thuyết H1/H2 cạnh tranh:
Phép kiểm tiếp theo ít tác động:
Thay đổi kiến nghị, quyền, baseline, canary, rollback:
Kết luận đúng phạm vi và điều chưa chứng minh:
~~~

### 20.1. Ví dụ kết luận có căn cứ

> Trong cửa sổ 02:10–02:14 UTC, container `api` chạy trên user-defined bridge và có IP `172.18.0.2`. `docker port api` hiển thị mapping `127.0.0.1:18080->8080/tcp`. Bên trong API, socket TCP listener chỉ bind `127.0.0.1:8080`; phép gọi local trả HTTP 200. Từ host, kết nối tới `127.0.0.1:18080` bị refused. Những dữ kiện này **ủng hộ giả thuyết published traffic không tới được listener chỉ bind trên container loopback**. Bước tiếp theo là đối chiếu policy/địa chỉ app bind dự kiến và thiết kế truy cập từ host, thay vì thay bridge subnet hoặc firewall theo phỏng đoán.

Một báo cáo có giá trị phải phân biệt **đích của mỗi localhost**, **cổng host và container**, và **lớp xử lý đang trả lỗi**.

## 21. Bài tập tự đánh giá có đáp án

### Bài 1 — Hai localhost có giống nhau không?

Host chạy `curl localhost:8080` và container A chạy cùng lệnh. Chúng có nhất thiết gọi cùng process không?

**Đáp án:** không. Nếu A có netns riêng thì host localhost là host loopback, A localhost là A loopback. Chỉ các chế độ chia sẻ netns có thể làm chúng tương ứng.

### Bài 2 — API chỉ bind loopback container

App A bind `127.0.0.1:8080`, B trong cùng bridge gọi `api:8080` bị refused. Phân tích?

**Đáp án:** B gọi A qua IP eth0/container network, không qua A loopback. Listener chỉ bind 127 không match địa chỉ eth0; cần xem thiết kế bind và chính sách.

### Bài 3 — API bind wildcard

App A bind `0.0.0.0:8080`. Điều đó tự public Internet không?

**Đáp án:** không tự động. Nó mở lắng nghe IPv4 phù hợp trong A netns; reachable phụ thuộc network membership, host port publish và firewall.

### Bài 4 — Port host khác port container

Có `-p 127.0.0.1:18080:8080`. Host nên gọi cổng nào?

**Đáp án:** `127.0.0.1:18080`. Container port là 8080.

### Bài 5 — Worker nên gọi API URL nào?

Worker và API cùng user-defined bridge, API bind wildcard :8080. Worker gọi `localhost:8080` sai. Đích ưu tiên?

**Đáp án:** `api:8080` hoặc service alias hợp lệ trên mạng chung, vì localhost của worker là worker.

### Bài 6 — EXPOSE có publish không?

Dockerfile có `EXPOSE 8080` và không có `-p`. Host localhost:8080 có tự được publish?

**Đáp án:** không. EXPOSE là metadata; `-p` hoặc `-P` mới yêu cầu host publishing.

### Bài 7 — Gateway có phải host localhost?

Container gọi `172.18.0.1:5432` nhưng DB host bind `127.0.0.1:5432`. Có mặc nhiên được nối không?

**Đáp án:** không. Bridge gateway IP khác loopback host, listener chỉ bind 127 không tự nhận trên gateway.

### Bài 8 — Docker Desktop và host.docker.internal

`host.docker.internal` có phải luôn tự có trên mọi Linux Docker Engine không?

**Đáp án:** không. Docker Desktop thường hỗ trợ; Linux native cần kiểm tra daemon hoặc cấu hình host-gateway/hosts theo chính sách.

### Bài 9 — Host mode

Trên Docker Engine Linux native, container dùng `--network host`. Loopback bên trong là của ai?

**Đáp án:** chia sẻ host network namespace nên `127.0.0.1` là host loopback. Cần cân nhắc security/isolation, không phải sửa lỗi tùy tiện.

### Bài 10 — Shared namespace

B chạy `--network container:A`. B có dùng localhost gọi A được không?

**Đáp án:** có thể, vì hai containers chia sẻ network namespace và loopback, nếu A listener trên port đó.

### Bài 11 — Docker Desktop container IP

Host macOS không ping/curl trực tiếp IP container trên bridge nhưng host published port hoạt động. Có chứng minh app/container lỗi không?

**Đáp án:** không. Bridge IP có thể ở VM, không routable trực tiếp từ host OS; published forwarding là đường truy cập phù hợp.

### Bài 12 — 127 so với ::1

`curl -4 localhost:8080` OK, `curl -6 localhost:8080` refused. Có chứng minh bridge NAT lỗi không?

**Đáp án:** không. Có thể app chỉ listen IPv4 loopback, không có IPv6 listener.

### Bài 13 — TLS lỗi ở host localhost

TCP connect tới host published HTTPS port được, nhưng cURL báo certificate name mismatch. Có sửa Docker bridge không?

**Đáp án:** chưa. TCP đã đến endpoint; cần hostname/SNI, certificate SAN/chain, không tự bỏ TLS verification.

### Bài 14 — Healthcheck healthy nhưng remote LAN không reach

Docker healthcheck trong A dùng `127.0.0.1:8080`, host port publish chỉ trên `127.0.0.1`. Vì sao remote máy khác không tới?

**Đáp án:** healthcheck chỉ kiểm tra local A. Host publish loopback thường chặn direct remote LAN; có thể đúng chủ đích an ninh.

### Bài 15 — Một câu lệnh ss trên host không thấy cổng

`docker port A` có mapping nhưng `ss -lnt` của host không hiện published port. Đã chứng minh Docker không forward chưa?

**Đáp án:** chưa. Docker có thể dùng NAT thay cho host userspace listener; xem inspect/mapping và một TCP probe có quyền.

### Bài 16 — Khi nào nên đổi network mode?

Worker gọi localhost thất bại, đồng nghiệp đề xuất ngay `--network host`. Đây có phải bước chẩn đoán ít tác động?

**Đáp án:** không. Host mode đổi network isolation, source/ports và có thể gây xung đột. Ưu tiên kiểm tra source namespace, service DNS, API bind và network membership, chỉ đổi mode theo thiết kế/approval.

## 22. Checklist trước khi kết luận “Docker localhost bị lỗi”

- [ ] Đã ghi URL/IP:port, protocol, lỗi nguyên văn và timestamp UTC.
- [ ] Đã biết **lệnh gọi chạy trong host hay container nào**.
- [ ] Đã xác định Docker Engine Linux native, Desktop hay rootless/VM/WSL.
- [ ] Đã đọc `HostConfig.NetworkMode` và không mặc định mọi container netns riêng.
- [ ] Đã phân biệt host `127.0.0.1` với container `127.0.0.1`.
- [ ] Đã xét `::1` và IPv4/IPv6 resolver behavior.
- [ ] Đã xác nhận app listener bind IP và **container port** thực.
- [ ] Không đồng nhất `EXPOSE` với host published port.
- [ ] Đã ghi host publish **HOST_IP:HOST_PORT → CONTAINER_PORT**.
- [ ] Không nhầm cổng host 18080 với cổng container 8080.
- [ ] Đã kiểm tra container-to-container **shared network và service name/DNS**.
- [ ] Không dùng `localhost` trong worker để gọi API ở netns độc lập.
- [ ] Đã phân biệt container→host với host→container.
- [ ] Đã kiểm tra `host.docker.internal` có được nền tảng hỗ trợ hay cấu hình chưa.
- [ ] Không coi bridge gateway là host loopback.
- [ ] Đã biết host service bind chỉ 127 có thể không nhận trên gateway.
- [ ] Đã xét host mode/shared netns làm localhost semantics thay đổi.
- [ ] Đã không áp trực tiếp Linux docker0/veth model cho Docker Desktop/VM/rootless.
- [ ] Đã dùng inspect/port/log/ss/ip/getent/curl có giới hạn khi được phép.
- [ ] Đã biết distroless image thiếu shell/tool không đồng nghĩa mạng lỗi.
- [ ] Đã phân biệt DNS failure, TCP refused, timeout, TLS và HTTP 502/504.
- [ ] Không dùng host `ss` thiếu listener như bằng chứng duy nhất Docker publish hỏng.
- [ ] Nếu dùng pcap, đã xác minh capture point/NAT mapping và capture dropped stats.
- [ ] Không tự publish cổng ra 0.0.0.0, dùng privileged/host mode hoặc tắt firewall để “test”.
- [ ] Đã có owner, baseline, phê duyệt, canary và rollback nếu đề xuất thay đổi.
- [ ] Báo cáo nêu **source namespace, đích thực, listener bind, mapping, network driver và kết luận có giới hạn**.

**Kết luận bài học:** `localhost` không phải “máy chạy Docker” theo nghĩa cố định mà là **loopback của network namespace thực hiện kết nối**. Với Docker bridge thông thường, host, API container và worker container có loopback riêng; API chỉ bind `127.0.0.1` có thể hoạt động nội bộ nhưng không nhận qua container eth0 hoặc published host port. `-p` ánh xạ **host IP:port → container port** và khác `EXPOSE`; containers trên user-defined bridge nên dùng **service name và container port**. Container gọi host cần đường như `host.docker.internal` trên nền tảng hỗ trợ, bridge gateway hoặc proxy được kiểm soát, không được mặc định gọi host bằng container localhost. Host networking và shared netns là ngoại lệ cần nhận diện, không phải biện pháp sửa lỗi mặc định. Bằng cách so đúng điểm phát request, listener, Docker metadata, TCP/TLS/HTTP logs và packet capture có giới hạn, người điều tra khoanh vùng được lỗi mà không thay cấu hình theo phỏng đoán.



