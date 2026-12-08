# Đọc network, endpoint và cấu hình kết nối bằng công cụ Docker

Hai container chạy bình thường, `docker ps` đều báo `Up`, nhưng ứng dụng trong container `web` không kết nối được tới `api:8080`. Một kỹ sư thấy `api` có IP `172.20.0.5` trong `docker inspect` và kết luận DNS hỏng; người khác thấy Docker đã publish cổng `8080` nên kết luận firewall host phải đang chặn. **Cả hai nhận định còn thiếu bước xác định network nào đang gắn với từng container, tên nào được phân giải trong network đó, và service có thật sự lắng nghe tại địa chỉ/port đích hay không.**

Bài thuộc chương **Docker và container**, dịch vụ **NETWORK_TROUBLESHOOTING**. Nội dung tập trung vào việc **đọc** thông tin Docker Engine để khoanh vùng lỗi kết nối trước khi thay cấu hình: phân biệt network với endpoint; kiểm tra driver, scope, IPAM, gateway, aliases, DNS nội bộ, published ports, route và socket; dùng log, packet capture và phép thử có phạm vi để tìm nguyên nhân thay vì xóa/tạo network hoặc mở cổng theo phỏng đoán.

> **Phạm vi:** Các tên `web`, `api`, `app-net`, `project_default`, địa chỉ `172.20.0.0/16` và cổng trong bài là mô phỏng. `192.0.2.10`, `198.51.100.20` và `2001:db8::/32` là dải địa chỉ tài liệu. Kết quả thực tế phụ thuộc Docker Engine/version, Linux hay Docker Desktop, rootless/rootful, Compose/Swarm, drivers và host firewall. Chỉ quan sát hệ thống được cấp quyền; thông tin `docker inspect` có thể chứa biến môi trường, IP nội bộ, đường dẫn mount và dữ liệu nhạy cảm. Không chia sẻ bản inspect đầy đủ nếu chưa xử lý các trường cần bảo vệ.

## 1. Mục tiêu học tập và mô hình tư duy

Học xong, bạn có thể:

1. Nhận diện Docker **network object**, **endpoint của một container trên network**, Docker network driver và vai trò của IPAM/subnet/gateway.
2. Dùng `docker network ls`, `docker network inspect`, `docker container inspect`, `docker ps` và `docker port` để xác định chính xác container nào gắn vào network nào và địa chỉ/port nào liên quan.
3. Phân biệt **cổng container lắng nghe**, **EXPOSE trong image**, **published host port**, **service DNS name/alias** và đường tới service thật.
4. Đọc trường `NetworkSettings.Networks` cùng `NetworkID`, `EndpointID`, `IPAddress`, `IPPrefixLen`, `Gateway`, `GlobalIPv6Address` và `Aliases` theo đúng ý nghĩa.
5. Nhận ra khác biệt của **default bridge, user-defined bridge, host, none, overlay, macvlan/ipvlan**, Compose, Docker Desktop và rootless.
6. Dựng đường đi container→container, host→container và external→published port, kiểm DNS, route, listen socket và TCP/TLS/HTTP.
7. Giải thích vì sao một bản `inspect` bình thường **chưa chứng minh kết nối ứng dụng thành công**, và tạo biên bản sự cố có dữ kiện, giả thuyết, phép thử và kết quả.

### Phân biệt năm đối tượng ngay từ đầu

| Đối tượng | Ví dụ | Bản chất |
| --- | --- | --- |
| **Docker network** | `app-net` | Network object do Docker quản lý: driver, scope, IPAM, options, endpoint memberships |
| **Docker container** | `api` | Container runtime object, có thể nối **nhiều networks** |
| **Network endpoint** | Endpoint của `api` trong `app-net` | Gắn **một container** với **một Docker network**; có EndpointID, IP/MAC/aliases liên quan |
| **Socket/listener** | `0.0.0.0:8080` trong namespace của `api` | Process thực sự nhận TCP/UDP; Docker inspect **không tự chứng minh listener tồn tại** |
| **Published port** | `127.0.0.1:18080 → container:8080` | Cách Docker cho phép truy cập từ host/đường ngoài qua cơ chế publish; **không giống cổng container** |

~~~mermaid
flowchart LR
    H["Host / client ngoài Docker"] --> PUB["Host publish\n127.0.0.1:18080"]
    PUB --> W["Container web\nnetwork endpoint app-net"]
    W --> NET["Docker network app-net\nbridge/IPAM/DNS"]
    NET --> A["Container api\n172.20.0.5:8080"]
    A --> L["Listener API\nTCP 0.0.0.0:8080"]
    NET -. "name/alias api" .-> W
~~~

Sơ đồ là một kiến trúc giả định. Một container có thể dùng host network, overlay/Swarm hoặc proxy thay cho đường bridge; khi đó các chặng thay đổi. Trước khi kiểm firewall hoặc DNS, hãy **chốt mô hình kết nối đang xảy ra trên Docker host cụ thể**.

## 2. Preflight: chắc chắn đang hỏi đúng Docker daemon

Docker CLI là **client**; các lệnh `docker network ls/inspect` phản ánh **Docker daemon mà CLI hiện đang kết nối**. Trên laptop có Docker Desktop, máy có nhiều daemon/rootless, SSH Docker context hoặc staging/production, một lệnh thành công vẫn có thể đang đọc **sai môi trường**.

~~~bash
# Xem Docker context CLI đang chọn:
docker context show

# Đọc bản Docker client/server:
docker version

# Tên và thông tin cơ bản daemon; có thể có chi tiết nhạy cảm:
docker info --format 'Name={{.Name}} ServerVersion={{.ServerVersion}}'

# Chỉ đọc containers đang chạy trên daemon hiện tại:
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
~~~

**Cần ghi:** host/daemon name, context, Engine version, rootless hay Docker Desktop nếu có, thời gian và người thực hiện. `docker info`/`docker inspect` không được chia sẻ nguyên văn nếu có secrets/labels nhạy cảm. Khi dùng `DOCKER_HOST`, `DOCKER_CONTEXT` hoặc lệnh có `--context`, chúng có thể làm thay đổi daemon đích; **đừng mặc định kết quả đến từ máy nơi terminal đang mở**.

### Các giới hạn của bước này

- `docker ps` mặc định chỉ hiển thị containers đang chạy. Dùng `docker ps -a` khi cần tìm container đã thoát, restart hoặc bị recreate; kiểm đúng thời điểm sự cố.
- Cột `PORTS` của `docker ps` là bản tóm tắt, **không khẳng định process trong container lắng nghe hoặc ứng dụng ready**.
- `docker version` cho biết version/khả năng giao tiếp client/server, **không** chứng minh bridge forwarding, DNS hay TCP hoạt động.
- Lệnh `docker inspect` lấy **snapshot của object lúc chạy lệnh**, có thể đổi khi container restart, network reconnect hoặc Compose recreate.
- Docker CLI có thể thiếu quyền truy cập socket. Thêm user vào nhóm `docker` thường cấp khả năng điều khiển host rất mạnh; **không thay quyền bảo mật chỉ để đọc inspect** nếu chưa có phê duyệt.

## 3. Liệt kê Docker networks và đọc driver/scope

Bắt đầu từ network objects mà daemon biết:

~~~bash
docker network ls
docker network ls --filter driver=bridge
docker network ls --filter driver=overlay
docker network ls --format 'table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}'
~~~

Ví dụ minh họa:

~~~text
NETWORK ID     NAME             DRIVER    SCOPE
a11111111111   bridge           bridge    local
b22222222222   host             host      local
c33333333333   none             null      local
d44444444444   project_default  bridge    local
e55555555555   shared-backend   bridge    local
~~~

| Cột | Ý nghĩa | Điểm cần cảnh giác |
| --- | --- | --- |
| `NETWORK ID` | ID của network object trong daemon | Không phải IP subnet hoặc ID TCP connection |
| `NAME` | Tên network trên Docker daemon | Trùng tên ở **daemon khác** không có nghĩa cùng network |
| `DRIVER` | Driver xử lý mạng (`bridge`, `host`, `null`, `overlay`, v.v.) | Driver không chứng minh các endpoints tự động reachable |
| `SCOPE` | Phạm vi object theo Docker, thường `local` hoặc `swarm` | `local` không có nghĩa «chỉ loopback», `swarm` không có nghĩa mọi node nhìn thấy mọi local endpoint |

**Network object khác với container endpoint.** `docker network ls` cho biết `app-net` tồn tại, **không** cho biết `web` và `api` đã cùng nối vào đó. Để biết membership, dùng network inspect và container inspect theo cả hai hướng.

### Lưu ý tên mặc định trong Docker

`bridge` là default bridge network của Docker Engine kiểu rootful Linux truyền thống; nó không có tất cả tính năng DNS/alias như user-defined bridge. `host` và `none` là network modes đặc biệt; không nên mong chúng có IPAM/bridge gateway và endpoint IP giống user-defined bridge. Một network `project_default` nhiều khả năng do Docker Compose tạo, nhưng muốn xác minh project/service phải đọc **labels/metadata**, không suy chắc từ tên.

## 4. docker network inspect: đọc đúng trường nào?

~~~bash
# Đọc đầy đủ (có thể dài và chứa IP/tên nhạy cảm):
docker network inspect app-net

# Chọn trường bằng Docker Go template, giảm lộ metadata không cần thiết:
docker network inspect --format '{{.Name}} {{.Id}} {{.Driver}} {{.Scope}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Options}}' app-net
docker network inspect --format '{{json .Containers}}' app-net
~~~

Các chuỗi `{{...}}` là **Go templates của Docker CLI**; `json` là hàm format hữu ích để in object. Dấu nháy đơn trong ví dụ phù hợp shell kiểu POSIX/PowerShell; cú pháp trích dẫn có thể khác Windows `cmd.exe`. Nếu template lỗi vì field không tồn tại hoặc object/driver khác, trước hết đối chiếu cấu trúc thực của chính object.

Ví dụ JSON **rút gọn có chủ đích**, không phải schema chuẩn bất biến:

~~~json
{
  "Name": "app-net",
  "Id": "d444444444440000",
  "Created": "2026-12-01T08:00:00Z",
  "Scope": "local",
  "Driver": "bridge",
  "EnableIPv6": false,
  "Internal": false,
  "Attachable": false,
  "IPAM": {
    "Driver": "default",
    "Config": [
      {
        "Subnet": "172.20.0.0/16",
        "Gateway": "172.20.0.1"
      }
    ]
  },
  "Containers": {
    "aabbcc112233": {
      "Name": "api",
      "EndpointID": "endpoint-api-illustrative",
      "MacAddress": "02:42:ac:14:00:05",
      "IPv4Address": "172.20.0.5/16",
      "IPv6Address": ""
    }
  },
  "Options": {
    "com.docker.network.bridge.name": "br-example"
  }
}
~~~

**Đây là bản mô phỏng:** ID/EndpointID/Options đã thay để minh họa; output thực chứa ID định dạng Docker và các trường tùy driver. Không dựa vào thứ tự key JSON.

| Trường network inspect | Ý nghĩa vận hành | Không được suy ra |
| --- | --- | --- |
| **`Name` / `Id`** | Tên và network object ID trong daemon | Cùng tên trên hai daemon là cùng L2 |
| **`Driver`** | Loại network implementation | Có quyền đi tới mọi network khác |
| **`Scope`** | Phạm vi local/swarm của Docker object | Trạng thái route/overlay giữa các host khỏe mạnh |
| **`IPAM.Driver`** | Cơ chế cấp địa chỉ theo driver/IPAM | DHCP của mạng vật lý chắc chắn đang dùng |
| **`IPAM.Config[].Subnet`** | Dải prefix được IPAM cấp cho network | Mọi địa chỉ trong subnet đang được cấp hoặc reachable |
| **`IPAM.Config[].Gateway`** | Gateway cấu hình tương ứng subnet IPAM | Gateway có phản hồi trên wire hoặc có egress NAT hợp lệ |
| **`EnableIPv6`** | Cờ network hỗ trợ IPv6 theo config/driver | Container đã có IPv6 dùng được hoặc có route v6 end-to-end |
| **`Internal`** | Đánh dấu network internal theo semantics Docker driver | Mọi egress chắc chắn bị chặn theo cùng một kiểu trên mọi plugin |
| **`Attachable`** | Network cho phép dạng attach phù hợp, đặc biệt một số overlay | Container hiện tại đã attach |
| **`Containers`** | Map endpoints mà daemon báo tại network (tùy driver/node) | Danh sách toàn cục mọi task trên mọi Swarm node |
| **`Options`** | Cài đặt driver, như tên bridge nếu có | Host OS bridge thực tên như network name Docker |

### IPAM có nhiều Config và các giới hạn

`IPAM.Config` có thể có nhiều entry (ví dụ IPv4 + IPv6). Một network thiếu `Gateway` trong inspect không nhất thiết hỏng: driver/mode đặc biệt có thể không dùng gateway kiểu bridge. Với overlay, macvlan hoặc cấu hình external plugin, logic cấp IP và đường đi phải được hiểu theo **driver thực tế**.

Nếu hai networks dùng dải trùng lắp, đừng kết luận ngay Linux route sai: kiểm container đã attach networks nào, table/policy route trong đúng namespace và **network nào được chọn cho destination**. Docker có thể ngăn một số kiểu subnet conflict lúc tạo network, nhưng overlap với VPN/remote network ngoài Docker vẫn có thể xảy ra.

## 5. docker container inspect: đọc NetworkSettings.Networks và endpoint

Một container có thể tham gia **nhiều Docker networks cùng lúc**, và **mỗi network attachment có IP, gateway, endpoint ID, aliases riêng**. Không dùng một `NetworkSettings.IPAddress` ở cấp ngoài để làm nguồn duy nhất, nhất là với user-defined networks.

~~~bash
# Chỉ chọn trường cần thiết thay vì in cả biến môi trường của container:
docker container inspect --format '{{.Name}}' api
docker container inspect --format '{{.HostConfig.NetworkMode}}' api
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Đọc network IDs/endpoint details cho nhiều attachments:
docker container inspect --format '{{range $n, $v := .NetworkSettings.Networks}}{{printf "%s: network=%s endpoint=%s ipv4=%s/%d gateway=%s\n" $n $v.NetworkID $v.EndpointID $v.IPAddress $v.IPPrefixLen $v.Gateway}}{{end}}' api
~~~

Go template `range` duyệt map nên **không bảo đảm thứ tự networks cố định**. Các field có thể rỗng trên host/none, overlay, Docker rootless hoặc tùy Engine version. Khi cần debug JSON field, dùng `{{json .NetworkSettings.Networks}}` rồi xem đúng key hiện có.

Ví dụ của container `api`:

~~~json
{
  "app-net": {
    "IPAMConfig": null,
    "Links": null,
    "Aliases": ["api", "backend"],
    "NetworkID": "d444444444440000",
    "EndpointID": "endpoint-api-illustrative",
    "Gateway": "172.20.0.1",
    "IPAddress": "172.20.0.5",
    "IPPrefixLen": 16,
    "IPv6Gateway": "",
    "GlobalIPv6Address": "",
    "GlobalIPv6PrefixLen": 0,
    "MacAddress": "02:42:ac:14:00:05"
  },
  "metrics-net": {
    "IPAMConfig": null,
    "Aliases": ["api-metrics"],
    "NetworkID": "f666666666660000",
    "EndpointID": "endpoint-metrics-illustrative",
    "Gateway": "172.21.0.1",
    "IPAddress": "172.21.0.9",
    "IPPrefixLen": 16,
    "IPv6Gateway": "",
    "GlobalIPv6Address": "",
    "GlobalIPv6PrefixLen": 0,
    "MacAddress": "02:42:ac:15:00:09"
  }
}
~~~

Đây là cấu trúc **minh họa**. Thông tin như `DNSNames`, `DriverOpts` hoặc fields khác có thể xuất hiện trên những phiên bản Engine mới; đừng yêu cầu mọi bản Docker đều có cùng tập key.

| Trường của network attachment | Giải nghĩa đúng | Bẫy thường gặp |
| --- | --- | --- |
| **Key `app-net`** | Network mà container tham gia | Tên network không đồng nghĩa FQDN DNS |
| **`NetworkID`** | ID của Docker **network object** | Không phải EndpointID, cũng không phải socket connection ID |
| **`EndpointID`** | ID attachment/endpoint trong network | Không phải TCP 5-tuple và không tồn tại bất biến sau reconnect |
| **`IPAddress` / `IPPrefixLen`** | IPv4 được gán và độ dài prefix | Không tự bảo đảm listener/route/DNS hoạt động |
| **`Gateway`** | Gateway của attachment theo cách Docker báo | Không tự là gateway default mà mọi destination sẽ chọn |
| **`IPv6Gateway` / `GlobalIPv6Address`** | IPv6 settings theo phiên bản/mode | Empty không tự nói Docker host thiếu IPv6 trên mọi network |
| **`MacAddress`** | MAC của endpoint theo semantics driver | Không phải MAC của host physical NIC hay server bên ngoài |
| **`Aliases` / `DNSNames`** | Tên discovery được báo cho attachment ở network thích hợp | Không bảo đảm tên có thể resolve trên **network khác** |
| **`IPAMConfig`** | Yêu cầu địa chỉ tĩnh/link IPAM nếu có | `null` không tự chứng minh cấp IP thất bại |
| **`Links`** | Metadata liên quan cơ chế links cũ nếu tồn tại | Không dùng legacy links làm mặc định cho service discovery mới |

### Hai chiều phải đối chiếu

Để kiểm container `web` và `api` cùng `app-net`:

~~~bash
# Từ góc nhìn của từng container:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Từ góc nhìn network:
docker network inspect --format '{{json .Containers}}' app-net
~~~

**Điều muốn thấy:** cả hai có entry `app-net` và `NetworkID` trùng với ID của network đã xác định trên **cùng daemon**. Nếu `web` chỉ nối `frontend-net` mà `api` chỉ nối `backend-net`, việc cố resolve `api` qua DNS của `frontend-net` thường không đúng thiết kế (trừ khi có proxy/gateway/service discovery khác).

### Phân biệt network, endpoint và sandbox

Trên Docker Engine Linux, container có network namespace/sandbox phù hợp với mode và endpoints. **Một container nối hai network không có nghĩa hai network tự được bridge với nhau để mọi container khác liên lạc ngang**. Container đa-homed có thể truy cập dịch vụ trên từng network theo route/policy của nó, nhưng Docker network isolation/host firewall và service binding vẫn quyết định luồng. Container không mặc nhiên hoạt động như router chuyển tiếp giữa các network chỉ vì có hai IP.

**EndpointID không phải request ID.** Nếu ứng dụng báo `ECONNREFUSED`, EndpointID chỉ giúp đối chiếu attachment, không chỉ ra server có listen port nào, TCP SYN có đi đúng nơi không hoặc firewall đã reject ra sao.

## 6. Địa chỉ và route nhìn từ container khác với host

Đối với bridge networking điển hình, container có **network namespace riêng**, IP riêng trên interface như `eth0`, còn host có veth peer, Linux bridge và routing/NAT theo thiết kế. Vì vậy:

- `ip addr` trên **host** không hiển thị trực tiếp mọi địa chỉ như thể chúng nằm trên một host interface.
- `docker container inspect` hiển thị IP Docker báo cho attachment, nhưng không chứng minh **process đang dùng source IP đó cho một destination cụ thể**.
- `docker exec` chạy lệnh **bên trong container namespace**, giúp đối chiếu `ip address/route/neigh` thực tế.
- Tên interface trong container thường là `eth0`, `eth1`..., **không** cần trùng tên host `veth...`; một container có thể có nhiều endpoints/links.

### Bộ lệnh quan sát có điều kiện

~~~bash
# Kiểm các network attachments bằng Docker Engine metadata:
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Chỉ khi container đang chạy, bạn có quyền và image có iproute2:
docker exec api ip -br address show
docker exec api ip route show
docker exec api ip route get 198.51.100.20
docker exec api ip neigh show

# IPv6 nếu network/host hỗ trợ và container có công cụ:
docker exec api ip -6 address show
docker exec api ip -6 route show
~~~

**Lệnh `docker exec` yêu cầu container đang chạy**, công cụ bên trong image tồn tại và daemon/user có quyền. Image distroless/minimal có thể **không có `sh`, `ip`, `ping` hoặc `curl`**: lỗi `executable file not found` **không phải lỗi network**. Đừng cài package hoặc sửa image production chỉ để chạy probe khi chưa có quy trình; cân nhắc telemetry ứng dụng hoặc container debug chuyên dụng được cấp quyền.

### Gateway IP chưa đủ để khẳng định egress

Ví dụ `api` có gateway `172.20.0.1` trên `app-net` và gateway `172.21.0.1` trên `metrics-net`. Thực tế khi gọi `198.51.100.20`, kernel chọn **một route/source IP**; không thể chỉ nhìn hai dòng `Gateway` trong inspect rồi đoán default route. Dùng `ip route get` **trong đúng container namespace** và socket/capture để xác minh.

Nếu host có VPN trùng subnet Docker `172.20.0.0/16`, route từ container/host tới đích VPN có thể bị ảnh hưởng bởi prefix overlap. Cần so **host routing, container routing, Docker IPAM, NAT và chính sách VPN**; đừng thay toàn bộ address pool Docker khi chưa có bằng chứng và kế hoạch ảnh hưởng tất cả containers.

### Địa chỉ tĩnh hay động?

Docker có thể gán IPv4 động từ IPAM hoặc địa chỉ tĩnh theo network config. Dù hôm nay `api=172.20.0.5`, **container có thể đổi IP khi recreate/reconnect**. Dùng **tên service/alias trong cùng user-defined network** nếu kiến trúc hỗ trợ, thay vì hardcode IP ephemeral; nếu hệ thống bắt buộc fixed IP, ghi rõ ownership/IPAM/điều kiện cấp và health/lifecycle.

## 7. Expose, publish và listener: ba thứ thường bị nhầm

Một container image có thể khai báo `EXPOSE 8080` (thông qua Dockerfile/metadata), nhưng **EXPOSE không mở cổng trên host, không chứng minh process đang lắng nghe**. Cổng `-p`/`--publish` tạo mapping từ host side tới container port khi cấu hình mạng/engine hỗ trợ.

~~~bash
# Cột PORTS chỉ là một bản tóm tắt:
docker ps --format 'table {{.Names}}\t{{.Ports}}'

# Mapping đã publish cho container cụ thể:
docker port api

# Các cấu hình/tình trạng khác nhau; không cần in full inspect:
docker container inspect --format '{{json .Config.ExposedPorts}}' api
docker container inspect --format '{{json .HostConfig.PortBindings}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Ví dụ hình thức tương đương với cấu hình publish `127.0.0.1:18080:8080/tcp`:

~~~text
Config.ExposedPorts:
  {"8080/tcp":{}}

HostConfig.PortBindings:
  {"8080/tcp":[{"HostIp":"127.0.0.1","HostPort":"18080"}]}

NetworkSettings.Ports:
  {"8080/tcp":[{"HostIp":"127.0.0.1","HostPort":"18080"}]}

docker port api:
  8080/tcp -> 127.0.0.1:18080
~~~

| Bằng chứng | Có thể khẳng định | Chưa thể khẳng định |
| --- | --- | --- |
| `Config.ExposedPorts` có `8080/tcp` | Image/container khai báo exposed port | Host publish port hoặc ứng dụng đã listen |
| `HostConfig.PortBindings` có 127.0.0.1:18080 | Publish binding theo cấu hình container | TCP request từ host/Internet chắc thành công |
| `NetworkSettings.Ports` có actual binding | Engine báo published port mapping hiện tại | App ready, TLS đúng hostname, host firewall cho phép |
| `docker port api` in mapping | Có published mapping mà Docker thấy | Client từ Internet đi được tới IP/port đó |
| `docker ps` status `Up` | Container process/PID chính đang chạy | Service bên trong khỏe mạnh hoặc port đang listen |
| `docker inspect State.Health.Status` là `healthy` | Healthcheck của container đang báo đạt theo định nghĩa được khai báo | Mọi API endpoint, database và đường ngoài đều tốt |

### Ba đường kết nối cần phân biệt

~~~text
A. Container khác trên cùng user-defined bridge:
   web -> api:8080     (không nhất thiết qua host published port)

B. Process trên Docker host:
   host -> 127.0.0.1:18080 -> Docker publish/NAT/proxy -> api:8080

C. Client Internet vào IP public của host:
   Internet -> host-public-ip:18080 -> ... -> api:8080
   (nếu mapping bind 127.0.0.1 thì thường KHÔNG đi theo đường C)
~~~

Với mapping bind vào **`127.0.0.1` của host**, mục đích thông thường là chỉ tiếp cận từ host; **không nên suy từ `docker ps` rằng port này public từ Internet**. Mức độ cô lập thực tế còn phụ thuộc Docker version, host network/firewall và routing (đã có khác biệt trên một số bản cũ); cần kiểm từ nguồn thật được phép thay vì dựa hoàn toàn vào mô tả.

**Chú ý Docker Desktop:** Docker Engine thường nằm trong Linux VM, nên bridge interface/container IP không nhất thiết reachable trực tiếp từ Windows/macOS host; published ports có thể đi qua cơ chế forwarding của Desktop. Đừng giả định `curl 172.20.0.5:8080` từ laptop luôn là phép thử đúng. Với rootless, port forwarding có thể qua user-space networking, không tương ứng chính xác DNAT trong host rootful.

### Nếu host publish tồn tại nhưng không kết nối được

Thực hiện theo thứ tự: **đúng host IP/host port/protocol?** → **mapping là của container hiện hành?** → **container listener có bind 0.0.0.0/địa chỉ endpoint hay chỉ 127.0.0.1 trong container?** → **TCP path host/Docker forwarding/firewall?** → **TLS/HTTP readiness?**. Gọi `http://127.0.0.1:18080` **trong container** là loopback **của container**, không phải loopback host.

## 8. DNS nội bộ và aliases trên Docker network

Trên **user-defined bridge networks**, Docker thường cung cấp **embedded DNS** để các container cùng network có thể truy cập nhau bằng tên container/service/alias được Docker đăng ký cho network đó. Trong nhiều cấu hình Linux container, `/etc/resolv.conf` có `nameserver 127.0.0.11`. Địa chỉ đó là **resolver bên trong container namespace/Docker networking**, **không** phải mặc định DNS server trên host.

~~~bash
# Metadata aliases trên từng network:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Chỉ nếu image và quyền cho phép đọc resolver config:
docker exec web cat /etc/resolv.conf

# Nếu image có getent (thường trên glibc-based images):
docker exec web getent hosts api

# Nếu có curl, kiểm thẳng dịch vụ qua tên và port:
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

**Lệnh probe là minh họa**: lệnh có thể vắng mặt trong image; đường `/health` có thể không tồn tại. Với TLS, dùng HTTPS và xác minh hostname/certificate theo URL đúng, **không thêm `-k`** chỉ để che chứng chỉ sai. Một `getent` thành công chứng minh resolver trong container trả một địa chỉ tại thời điểm đó, **không** chứng minh TCP/HTTP path hoạt động.

### Khác biệt default bridge và user-defined bridge

| Kiểu network | Tên/alias nội bộ | Điều cần nhớ |
| --- | --- | --- |
| **Default `bridge`** | Không tự động cung cấp container-name resolution theo cách user-defined bridge; legacy `--link` có hành vi riêng | Đừng kỳ vọng `ping api` chỉ vì cả hai ở default bridge |
| **User-defined `bridge`** | Embedded DNS/name/aliases cho endpoints trên network phù hợp | Cần chung network và đúng alias; tên có thể mơ hồ khi trùng |
| **Overlay/Swarm** | Service discovery của Docker Swarm, tùy VIP hoặc DNSRR | DNS service không nhất thiết trả trực tiếp từng container endpoint |
| **`host`** | Container dùng host networking semantics; không có endpoint bridge bình thường | Không áp mặc định `127.0.0.11`/bridge DNS |
| **`none`** | Không có mạng ngoài loopback theo network mode | Không có service discovery qua bridge ở mode đó |

### Alias là theo từng attachment, không phải tên toàn cục

Ví dụ `api` có alias `backend` trên `app-net` nhưng không có alias đó trên `metrics-net`. Container chỉ tham gia `metrics-net` **không mặc nhiên resolve được `backend`**. Khi một tên được nhiều endpoints đăng ký trên cùng network, DNS có thể trả nhiều địa chỉ/ứng viên; **không dùng một DNS answer duy nhất làm bằng chứng chọn đúng backend cho mọi lần gọi**.

### DNS thành công nhưng TCP vẫn lỗi

~~~text
getent hosts api
  172.20.0.5 api

curl http://api:8080/health
  Connection refused
~~~

Nếu kết quả thực tương tự, DNS có vẻ đã phân giải được IP, nhưng connection bị từ chối bởi một endpoint hoặc thiết bị trả RST/reject. Kiểm **server bind/listener**, container health, địa chỉ/port mà request thực đi tới và Docker network isolation. `ECONNREFUSED` khác với `Could not resolve host` (name lookup), và khác với `connect timeout` (có thể drop/return path/listener hoặc nhiều nguyên nhân khác).

### DNS external khác DNS container-to-container

Một container truy cập `api.example.test` có thể cần resolver upstream được Docker forward hoặc cấu hình riêng trong daemon/container. **Embedded Docker DNS giải tên trên user-defined networks** không đồng nghĩa DNS công khai hoạt động. Đối chiếu tên nội bộ với FQDN bên ngoài, `/etc/resolv.conf`, policy của daemon, VPN/split DNS và các tools DNS phù hợp nếu có. Các môi trường sử dụng `network_mode: host`, proxy, hoặc custom DNS có hành vi khác; không áp công thức 127.0.0.11 cho mọi container.

## 9. Đọc driver và network mode đúng với từng kiến trúc

Docker cung cấp nhiều loại networking. **Driver/mode khác nhau tạo ra mô hình endpoint khác nhau**; không nên yêu cầu mọi container đều có `172.x` address, `docker0`, gateway và DNS như một user-defined bridge.

| Driver/mode | Mô hình phổ biến | Kiểm bằng Docker và bổ trợ |
| --- | --- | --- |
| **User-defined `bridge`** | Các endpoints container trên một bridge cục bộ, thường có DNS aliases | `docker network inspect`, `container inspect`, route/listen trong container, bridge/veth trên host Linux nếu có |
| **Default `bridge`** | Bridge mặc định, cơ chế name resolution ít thuận tiện hơn | `docker network inspect bridge`, IP/port, không giả định container-name DNS |
| **`host` networking** | Container dùng host network namespace theo chế độ được hỗ trợ; không có IP container bridge riêng | `HostConfig.NetworkMode`, listener/port trên host, không cần publish bridge |
| **`none`** | Container có loopback nhưng không có egress network do Docker gắn | `NetworkMode=none`; kiểm thiết kế offline, không gọi đây là lỗi mặc định |
| **`overlay`** | Network xuyên các Docker daemons trong Swarm theo driver/service | Scope swarm, service/task attachment, overlay reachability, node-to-node connectivity |
| **`macvlan`** | Container có địa chỉ/MAC theo kiểu L2 trực tiếp hơn trên mạng vật lý | Parent interface, switch port/VLAN, L2 ACL, IPAM, host-to-container limitations |
| **`ipvlan`** | Địa chỉ mạng container theo cơ chế ipvlan L2/L3 | Parent, mode L2/L3, route ở gateway và host, VLAN/prefix |
| **Custom/plugin driver** | Network được driver bên thứ ba quản lý | Plugin-specific options, IPAM, daemon logs và tài liệu driver |

### 9.1. Host network: vì sao `docker port` có thể trống?

Nếu container dùng `network_mode: host`/`--network host` trên nền tảng hỗ trợ, process chia sẻ networking stack/port namespace phù hợp với host, **không có lớp publish kiểu bridge**. Vì thế Docker publish `-p` thường bị bỏ qua/cảnh báo khi kết hợp host mode; kiểm listener của host bằng `ss -lntup` khi được phép. Trên Docker Desktop, tính năng host networking phụ thuộc version/thiết lập và có giới hạn; đừng đồng nhất với hành vi rootful Linux truyền thống.

~~~bash
docker container inspect --format '{{.HostConfig.NetworkMode}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api

# Chỉ trên host Linux/namespace đúng và có quyền:
ss -lnt
~~~

**Không được kết luận container `api` không có dịch vụ vì `docker port api` không ra mapping** khi nó dùng host network. Tương tự, một port host đang listen không nhất thiết thuộc container: cần process ownership, service logs và mapping container PID phù hợp.

### 9.2. None network

Với network mode `none`, Docker không cung cấp đường mạng thông thường cho container bên ngoài loopback. Tình trạng `ip route` không có default và `docker network inspect none` ít thông tin có thể là **đúng thiết kế**, nhất là các batch jobs offline. Trước khi «sửa», đối chiếu yêu cầu kiến trúc; việc kết nối vào một bridge mới sẽ **thay đổi bề mặt tấn công** và cần phê duyệt.

### 9.3. Macvlan/ipvlan không giống bridge

Với macvlan/ipvlan, container IP có thể nằm trong LAN/prefix của hạ tầng vật lý; giao tiếp tới host parent network interface có **giới hạn riêng** trong nhiều cấu hình macvlan và cần thiết kế host-side interface hoặc route phù hợp. Switch MAC filtering, 802.1Q trunk, port-security, VLAN parent và IPAM có thể quyết định reachability. Đừng kết luận container sai IP chỉ vì không truy cập được host parent IP; cần hiểu driver và đường L2/L3 đã thiết kế.

### 9.4. Overlay và service discovery Swarm

Một overlay network có thể trải nhiều nodes, trong khi `docker network inspect` chạy trên một node **không phải luôn hiện đầy đủ tất cả endpoints remote**. Dịch vụ Swarm có thể dùng **VIP** hoặc **DNSRR** cho discovery theo endpoint mode, và có cả ingress/routing mesh đối với published service ports.

~~~bash
# Những lệnh này chỉ có ý nghĩa nếu daemon đang là một phần Swarm phù hợp:
docker network ls --filter driver=overlay
docker network inspect <overlay-network-name>

# Nếu được phép xem Swarm services:
docker service ls
docker service inspect --format '{{json .Endpoint}}' <service-name>
docker service ps <service-name>
~~~

Trong bài, các chuỗi `<overlay-network-name>` và `<service-name>` là **placeholder phải thay**, không chạy nguyên văn. Với overlay, cần kiểm **service/task placement, endpoint mode, overlay data/control plane, firewall ports và node reachability** theo thiết kế thực. `docker network inspect` chỉ nói có object/membership được báo, chưa chứng minh VXLAN encapsulation hoặc packet thật đi qua các nodes.

## 10. Docker Compose: service name, network name và container name

Trong Docker Compose, nhiều dịch vụ có thể được đặt vào **mạng mặc định của Compose project**, thường là network bridge do Compose quản lý với tên có prefix project (ví dụ `shop_default`). Service thường được truy cập bằng **service name** trên những networks chúng cùng tham gia. Nếu cấu hình khai báo nhiều networks hoặc `network_mode`, điều kiện này thay đổi.

Ví dụ cấu hình **giảng giải**, không phải file phải tạo trong assignment:

~~~yaml
services:
  web:
    image: example/web:1.0
    networks:
      - frontend
  api:
    image: example/api:1.0
    networks:
      - frontend
      - backend
  db:
    image: example/db:1.0
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
~~~

Ở ví dụ này, `web` và `api` có network chung `frontend`, nên `web` có thể dùng service-name `api` trên network đó nếu DNS/runtime được cấu hình đúng. `web` và `db` không có network chung; `web` không tự động resolve/kết nối trực tiếp tới `db` qua Docker service discovery. `api` có hai attachments nhưng **không mặc nhiên forward packets của `web` sang `db`**; ứng dụng `api` thực hiện kết nối riêng đến `db`.

### Lệnh xác minh Compose object khi cần

~~~bash
# Chỉ nếu đang ở đúng Compose project/workdir hoặc chỉ định project rõ:
docker compose ps

# Xác minh labels của Docker network mà không in toàn bộ inspect:
docker network inspect --format '{{json .Labels}}' shop_frontend

# Đọc labels service/project từ container nếu được phép:
docker container inspect --format '{{json .Config.Labels}}' web

# Xem network attachments thực của từng container:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

**Lưu ý:** tên `web`/`api` trong Compose file là **service names**, còn container actual names có thể dạng `shop-web-1` và `shop-api-1`, khác theo version/project/scale. Trong thực tế, thay tên lệnh inspect bằng **container ID/name lấy từ `docker ps` của đúng daemon**. Trên Compose network có labels như `com.docker.compose.project`, `com.docker.compose.network` theo phiên bản; các labels cần được đọc để xác minh scope, **không suy tuyệt đối từ prefix tên**.

### External network và project name

Nếu Compose cấu hình `external: true` cho một network, Compose dự kiến sử dụng network đã tồn tại. Hai stacks dùng chung một external network có thể nhìn thấy tên service/alias của nhau theo cấu hình, dẫn đến name collisions hoặc rủi ro cô lập nếu không kiểm soát. Ngược lại, hai stacks có mạng mặc định **khác project** không tự kết nối dù service names trùng nhau.

**Không tùy tiện đưa container vào một external/shared network để «chữa DNS»**: hành động đó mở đường liên lạc L3/L4 giữa nhiều nhóm dịch vụ và có thể thay đổi security boundary. Ưu tiên xác nhận intended topology và phê duyệt khi cần.

## 11. Nhiều network attachments: gateway, route và source IP

Một container multi-homed có thể có:

~~~text
Network frontend:
  IP 172.20.0.5/16, gateway 172.20.0.1, alias api

Network backend:
  IP 172.21.0.9/16, gateway 172.21.0.1, alias api-db-client

Service calls:
  web -> api:8080            (qua frontend)
  api -> db:5432             (qua backend)
  api -> api.example.test    (cần egress/default route thực)
~~~

Trong `docker inspect`, cả hai gateways có thể được in nhưng kernel thường cần chọn route tới **một đích cụ thể**. Kết quả có thể chịu tác động bởi route metrics, gateway priority theo Docker/Engine/Compose version, add/remove network, policy routing và ứng dụng bind source address.

~~~bash
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Chỉ nếu container có iproute2 và đang chạy:
docker exec api ip -4 route show
docker exec api ip -4 route get 198.51.100.20
docker exec api ip -6 route show

# Kiểm chính xác tên gắn trong container không phải trên Docker host:
docker exec api cat /etc/resolv.conf
~~~

**Không dùng thứ tự key trong JSON hoặc thứ tự `docker network ls` để suy default gateway.** Nếu ứng dụng bind source IP, route get mặc định của shell có thể khác socket thật. Cần đối chiếu `ss` trong đúng container (nếu có), local IP được ghi ở client và packet capture.

### Network internal không có nghĩa container hoàn toàn cô lập mọi thứ

`Internal: true` được Docker dùng để giới hạn kết nối ra bên ngoài network theo semantics của driver. Nhưng container có **hai interfaces**, một vào network internal và một vào network bình thường, có thể thực hiện các kết nối qua giao diện còn lại nếu route/firewall cho phép. Không xem `Internal=true` là biện pháp bảo mật tuyệt đối cho mọi đường đi, và cũng không bỏ qua policy trên host/overlay/plugin.

### Subnet overlap với VPN, host LAN hoặc mạng nội bộ

Nếu user-defined network dùng `172.20.0.0/16` và host/VPN cũng có route tới đích `172.20.10.20` ngoài Docker, lookup của container/host có thể đưa gói vào sai interface, hoặc NAT/return path sai. Các biểu hiện hay gặp:

- DNS phân giải hostname tới IP đúng theo thiết kế, nhưng TCP SYN không tới hệ thống remote.
- `ip route get` trong container trả route trực tiếp tới Docker bridge subnet thay vì đi VPN.
- `curl` từ host thành công nhưng từ container thất bại hoặc ngược lại.
- Một subnet hoạt động trong staging nhưng conflict với mạng production/VPN.

**Chưa đủ cơ sở để sửa IPAM pool bằng cách xóa network đang chạy.** Cần đo route, src/dst, tunnels, network IDs và owners của prefix, đánh giá mạng nào được phép đổi rồi triển khai theo kế hoạch thay đổi và rollback.

## 12. Docker Desktop, rootless và remote daemon: tránh suy mô hình Linux rootful

### 12.1. Docker Desktop trên macOS/Windows

Docker Engine thường chạy trong **Linux VM**; Docker bridge interface và container IP có thể nằm phía trong VM, không xuất hiện trên host OS như Linux rootful. Container-to-container vẫn có DNS/bridge networking phù hợp, nhưng **host→container** thường dựa vào published ports/port forwarding của Desktop thay vì host truy cập trực tiếp IP bridge.

**Tình huống:** `docker inspect api` có `172.20.0.5`, nhưng `curl http://172.20.0.5:8080` từ Windows host thất bại, trong khi `curl http://127.0.0.1:18080` tới published port thành công. Điều này **có thể là hành vi kiến trúc Desktop bình thường**, không chứng minh Docker network lỗi.

### 12.2. Rootless Docker

Trong rootless mode, daemon và networking hoạt động không có quyền root host theo cơ chế được hỗ trợ; có thể dùng **RootlessKit, slirp4netns hoặc pasta** tùy cấu hình/version. Những giả định về `docker0`/`iptables nat` trên root host, IP reachability trực tiếp và cách publish port có thể không đúng.

Đọc đúng daemon context và mode, kiểm published bindings/port forward bằng Docker metadata, rồi đo từ host/client. **Không chỉnh rootful iptables/firewall để sửa một rootless daemon** khi chưa xác định đúng datapath.

### 12.3. Remote Docker context

Nếu `docker context show` chỉ đến daemon qua SSH/TCP, `docker ps`/`inspect` báo trạng thái containers **trên máy remote**. `127.0.0.1:18080` trong thông tin publish là loopback **của Docker daemon host theo semantics đó**, không tự là loopback laptop CLI. Để test, phải chọn đúng điểm quan sát và đường truy cập đã được cấp quyền; SSH port forwarding hoặc proxy sẽ tạo một đường kết nối khác.

### 12.4. Khả năng khác nhau giữa các phiên bản

Docker networking phát triển theo Engine, Docker Desktop, Compose và drivers: tên field/behavior của host networking, IPv6 binding, gateway priority, DNS names hoặc port forwarding có thể khác. Bài này tập trung vào **nguyên tắc đọc và xác minh**, không mặc định một CLI output example là hợp đồng bất biến. Ghi rõ version khi lập biên bản, đặc biệt nếu so hai môi trường mà một nơi có lỗi và một nơi không.

## 13. Bộ lệnh Docker chỉ đọc theo ba câu hỏi cụ thể

Không nên chạy một danh sách lệnh dài rồi hy vọng thấy đáp án. Hãy chia phép đo theo câu hỏi **container đang ở đâu?**, **endpoint được cấu hình thế nào?**, **tầng nào thật sự không kết nối được?**

### 13.1. Container đang tồn tại, ở trạng thái nào?

~~~bash
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Ports}}'

# Thông tin chọn lọc của đúng container:
docker container inspect --format '{{.Id}} {{.Name}} {{.State.Status}}' api
docker container inspect --format '{{json .State.Health}}' api
docker container inspect --format '{{.RestartCount}}' api

# Tên network mode và attachments:
docker container inspect --format '{{.HostConfig.NetworkMode}}' api
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Đọc `State.Health` chỉ có ý nghĩa khi container khai báo healthcheck; trạng thái healthcheck thành công **không đồng nghĩa mọi đường truy cập/endpoint đều tốt**. `RestartCount` và `State.Status` giúp xác minh container có vừa restart, nhưng cần timestamp/log để ghép sự cố. Nếu Compose recreate container, **ID và endpoint có thể đổi**, còn tên service vẫn giữ nguyên: đừng đọc pcap của instance cũ rồi ghép với inspect của instance mới.

### 13.2. Network đang tồn tại và kết nối giữa endpoints ra sao?

~~~bash
docker network ls --format 'table {{.Name}}\t{{.Driver}}\t{{.Scope}}'
docker network inspect --format '{{.Id}} {{.Driver}} {{.Internal}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Containers}}' app-net

# Kiểm network nào được gắn với client và server:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Chỉ gọi `docker network inspect app-net` trên **daemon đã chốt ở preflight**. Một field `Containers` rỗng có thể vì chưa có attachment, khác network mode, overlay/node-local visibility hoặc instance vừa bị thay; **không suy kết luận duy nhất từ một JSON map** khi hệ thống có nhiều nodes/daemons.

### 13.3. Port, listener và tình trạng service

~~~bash
docker port api
docker container inspect --format '{{json .Config.ExposedPorts}}' api
docker container inspect --format '{{json .HostConfig.PortBindings}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api

# Chỉ khi container có ss và được phép quan sát process:
docker exec api ss -lnt

# Chỉ nếu container có công cụ getent/curl:
docker exec web getent hosts api
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

**Thứ tự chẩn đoán:** nếu không resolve, xem name/network DNS; nếu resolve nhưng `Connection refused`, xem listener/port và TCP RST; nếu timeout, xem route, policy, overlay/NAT/return path; nếu TCP thành công nhưng HTTP lỗi, xem TLS/HTTP/server logs. `docker exec` là thao tác chạy process trong container **được phép**, nhưng không phải read-only tuyệt đối theo mọi lệnh; chỉ dùng các công cụ quan sát đã xác định, không chạm secrets hoặc sửa hệ thống.

### 13.4. Log và Docker events có phù hợp không?

~~~bash
# Đọc log của một container trong khoảng hẹp, có timestamp:
docker logs --timestamps --since '2026-12-08T10:00:00+07:00' \
  --until '2026-12-08T10:05:00+07:00' api

# Đọc sự kiện network trong cửa sổ (nếu daemon còn lưu chúng):
docker events \
  --since '2026-12-08T10:00:00+07:00' \
  --until '2026-12-08T10:05:00+07:00' \
  --filter type=network
~~~

Các mốc ngày là **ví dụ**, phải thay theo thời điểm sự cố. Docker events **không phải nhật ký audit lưu vô hạn**; khả năng lấy lịch sử phụ thuộc daemon và event buffer, restart/vòng đời. `docker logs` là output stdout/stderr theo log driver/config, có thể thiếu application access logs hoặc bị cắt do rotation; cũng có thể chứa token/PII. Nếu không có events/log, ghi **«không đủ telemetry»** thay vì kết luận không xảy ra network disconnect.

### 13.5. Network metrics và container stats

~~~bash
# Đọc CPU, memory và NET I/O tổng theo container trong một snapshot:
docker stats --no-stream web api
~~~

`NET I/O` trong `docker stats` là tổng/giá trị theo định nghĩa Docker và runtime, **không** nói riêng TCP/8080 hoặc destination `api`; khối lượng dữ liệu có thể chịu ảnh hưởng của network mode/container lifecycle. Container có network I/O tăng không đồng nghĩa ứng dụng nhận HTTP response; dùng per-flow packet capture hoặc app instrumentation nếu cần.

## 14. Từ Docker metadata đến gói thật: kiểm theo tầng

Một phép điều tra tốt luôn đi từ **Docker control-plane metadata** sang **data plane thật**. Một container đã attach network và có IP là trạng thái quản lý; TCP/UDP path vẫn phụ thuộc kernel bridge/tunnel/host firewall, socket và ứng dụng.

### 14.1. Đặt điểm quan sát đúng

~~~mermaid
flowchart LR
    C["Client container\ngetent + route + socket"] --> V["Container eth0/veth\nendpoint IP/MAC"]
    V --> B["Linux bridge / overlay\nnetwork driver"]
    B --> H["Host firewall/NAT\npublished mapping nếu dùng"]
    H --> S["Server container eth0\nlistener TCP/UDP"]
    S --> A["Ứng dụng\nTLS/HTTP/gRPC/log"]
~~~

Đây là một đường minh họa tổng quát; **container-to-container trên cùng bridge không nhất thiết đi qua published port/NAT host**. Đặt capture tại các điểm có thể nhìn thấy packet ở từng chặng, không bắt theo tên veth giả định từ một lần recreate.

### 14.2. Kiểm trong container (chỉ khi có công cụ)

~~~bash
# Container client, kiểm resolver và route:
docker exec web cat /etc/resolv.conf
docker exec web ip -br address show
docker exec web ip route get 172.20.0.5

# Server, kiểm IP và listener:
docker exec api ip -br address show
docker exec api ss -lnt

# Nếu client có curl, test TCP/HTTP với hostname Docker:
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

**Giới hạn:** distroless image có thể không có `ip`/`curl`/`ss`; lỗi thiếu tool khác hoàn toàn lỗi TCP. Có thể dùng **application logs/metrics, ephemeral debug container hoặc host namespace inspection được phê duyệt**; không mặc định được phép chạy privileged container, mount host network namespace hay cài package vào production.

### 14.3. Host Linux rootful: soi bridge/veth/NAT khi thực sự liên quan

Trên Linux Engine rootful và có quyền:

~~~bash
# Xem interfaces và bridge membership:
ip -br link show
ip -d link show
bridge link

# Đường host/route:
ip route show

# Chỉ kiểm bảng firewall theo framework đang được dùng:
sudo nft list ruleset

# Hoặc hệ thống cũ dùng iptables; xem mà không chỉnh:
sudo iptables -t nat -S

# Capture có giới hạn tại interface đã xác minh; ví dụ tên giả:
sudo tcpdump -ni br-example -s 160 -c 120 'tcp port 8080'
~~~

Đọc `nft list ruleset`/iptables có thể in **nhiều cấu hình bảo mật nhạy cảm**; chỉ khi có phép và cần thiết, giới hạn chia sẻ. Docker có thể dùng iptables/nftables/port forward theo phiên bản; **một lệnh không thấy DNAT rule không tự chứng minh publish bị lỗi**, nhất là rootless/Desktop/plugin. Vị trí capture phải được xác minh từ `docker network inspect`, host link metadata và topology; không giả định bridge luôn tên `docker0` hoặc `br-example`.

### 14.4. TCP flags nói gì?

| Phép đo | Quan sát | Hướng điều tra |
| --- | --- | --- |
| `getent hosts api` | Không có IP/tên không tồn tại | Client ở network nào, alias nào đăng ký, Docker DNS/config |
| DNS trả `172.20.0.5` | Có A record được trả | Chưa biết listener/port; kiểm TCP connection |
| TCP SYN không rời client | App/proxy/source route, namespace, firewall local | Kiểm route, socket và capture tại client |
| SYN đi khỏi client nhưng không tới server | Bridge/overlay/tunnel/host firewall/route | Capture ở hai đầu chặng, counters và driver |
| Server nhận SYN, trả RST | Không có listener, reject policy hoặc socket không nhận | Kiểm đúng port/bind/restart, TCP sequence và log |
| Server gửi SYN-ACK nhưng client không nhận | Return path/NAT/conntrack/overlay | So capture chiều về và firewall state |
| TCP connected, TLS xác minh sai | Cert/SNI/hostname/CA/endpoint | Không quy lỗi Docker DNS khi TCP đúng IP nhưng identity sai |
| TCP/TLS connected, HTTP `503` | Server/LB/proxy/app readiness | Kiểm HTTP request ID, handler/upstream và health |

**Không chạy `curl -k`/`--insecure` để che lỗi TLS**, không đề xuất tắt firewall hoặc nối mọi container vào cùng bridge như bước chẩn đoán. Nếu dịch vụ trả HTTP `200` qua host published port nhưng container-to-container vẫn lỗi, đó có thể là **hai data paths khác nhau**; đo cả hai ở nguồn thích hợp.

### 14.5. Packet capture và TCP ports có thể đánh lừa

- **TSO/GRO/checksum offload** trên host làm packet length/checksum trong pcap khác wire frame; không tự suy thiết bị gửi packet hỏng.
- NAT thay tuple; cần ghép source/destination/ports trước–sau theo connection/session mapping.
- Reverse proxy/service mesh có **hai kết nối TCP/TLS riêng**, không ghép `tcp.stream` bằng số index giữa hai pcap.
- Docker network bridge có thể thấy cả ARP/ICMPv6, UDP DNS và TCP; capture filter chỉ TCP/8080 sẽ **không bắt lỗi phân giải DNS trước kết nối**.
- Docker network inspect là **snapshot ở lúc gọi**, còn packet capture có thể thuộc container trước restart/recreate. Ghi timestamp, container ID và EndpointID để đối chiếu.

## 15. Checklist khoanh vùng theo một đường kết nối

| Bước | Câu hỏi | Bằng chứng cần |
| --- | --- | --- |
| **1. Context** | Đang hỏi đúng daemon/context và đúng thời điểm lỗi? | `docker context show`, `docker version`, container ID |
| **2. Client/target** | Tên nào gọi dịch vụ nào, port/protocol nào? | URL/hostname, logs, HTTP/gRPC request ID |
| **3. Network membership** | Client và server có chung network thích hợp? | Hai `NetworkSettings.Networks` và `docker network inspect` |
| **4. Endpoint config** | NetworkID/IP/prefix/alias có phù hợp không? | `NetworkID`, `EndpointID`, `IPAM`, aliases |
| **5. Name resolution** | Tên `api` có resolve ở client namespace? | `getent`/resolver logs, `/etc/resolv.conf` |
| **6. Route/source** | Client sẽ gửi từ IP nào qua interface nào? | `ip route get` trong đúng container, socket/capture |
| **7. Port/listener** | App lắng nghe trên `0.0.0.0`/endpoint hay chỉ loopback? | `ss -lnt`, app log/listen config |
| **8. Publish** | Có đang kiểm path qua host port hay nội bộ? | `docker port`, `NetworkSettings.Ports`, host IP bind |
| **9. Packet path** | SYN/SYN-ACK/UDP query đi tới đâu? | Capture hai đầu chặng, bridge/overlay/ACL logs |
| **10. L7** | TCP thành công thì TLS/HTTP/gRPC có thành công? | Cert/SNI, HTTP status, app/proxy logs |
| **11. Lifecycle** | Container/network/endpoint có vừa thay? | IDs, `docker events`, restart/create timestamps |
| **12. Kết luận** | Tầng nào đã chứng minh lỗi? | Fact vs hypothesis, counter evidence, phép thử kế tiếp |

### Cây quyết định một ca «web không gọi được api»

~~~mermaid
flowchart TD
    A["web không gọi được api:8080"] --> B["Kiểm đúng Docker daemon,\nweb/api container IDs"]
    B --> C{"NetworkSettings.Networks có mạng chung?"}
    C -- "Không" --> D["Kiểm intended topology/Compose,\nkhông tự connect network"]
    C -- "Có" --> E["Kiểm alias, DNS từ web"]
    E --> F{"Tên api phân giải đúng IP?"}
    F -- "Không" --> G["Docker DNS, alias, network scope,\nconflict và resolver"]
    F -- "Có" --> H["Kiểm route và TCP đến IP:8080"]
    H --> I{"TCP established?"}
    I -- "Refused" --> J["Listener/bind/port;\nRST hoặc reject"]
    I -- "Timeout" --> K["Packet capture, bridge/overlay,\nfirewall và return path"]
    I -- "Có" --> L["TLS/HTTP/gRPC và health/app logs"]
    D --> M["Ghi bằng chứng và thay đổi có phê duyệt"]
    G --> M
    J --> M
    K --> M
    L --> M
~~~

**Không được gọi «Docker networking lỗi» chỉ vì HTTP 500 từ ứng dụng.** Ngược lại, một `docker inspect` có IP và network membership đúng **chưa xác nhận data plane**. Kết luận cần có **luồng giao dịch, IP/port thực, packet/log tại điểm lỗi và giả thuyết đã loại trừ**.

## 16. Tám tình huống chẩn đoán từ Docker metadata tới nguyên nhân

### Ca A — Hai container Up nhưng không chung Docker network

**Triệu chứng giả định:** container `web` gọi `http://api:8080/health` báo `Could not resolve host: api`. `docker ps` cho thấy cả `web` và `api` đều `Up`.

**Dữ kiện:**

~~~text
docker inspect web, NetworkSettings.Networks:
  frontend-net: IP 172.20.0.3

docker inspect api, NetworkSettings.Networks:
  backend-net:  IP 172.21.0.5

docker network inspect frontend-net:
  Containers: web

docker network inspect backend-net:
  Containers: api
~~~

**Giải thích:** hai endpoints **không chung network Docker có name discovery phù hợp**. Không đủ bằng chứng nói daemon DNS hỏng: `api` chỉ được đăng ký ở `backend-net` trong mô hình này. Nếu kiến trúc muốn `web` gọi `api`, cần xác nhận thiết kế có network chung hay gateway/proxy, chứ không tự gắn `web` vào network chứa database nhạy cảm.

**Kiểm tiếp:** đối chiếu Compose service networks, Docker network labels, expected isolation/ACL; sau khi có quyết định/phê duyệt, kiểm lại network membership và resolver từ `web`. **Không tự chạy `docker network connect` để thử trên production.**

### Ca B — Resolve được IP nhưng API chỉ listen trên loopback của container

**Triệu chứng:** `docker exec web getent hosts api` trả `172.20.0.5`, nhưng `docker exec web curl http://api:8080` bị `Connection refused`. `docker exec api curl http://127.0.0.1:8080` lại thành công.

**Dữ kiện bổ sung:**

~~~text
docker exec api ss -lnt:
  LISTEN ... 127.0.0.1:8080

docker inspect api NetworkSettings.Networks:
  app-net: 172.20.0.5/16
~~~

**Giải thích:** DNS và endpoint IP có vẻ đúng, nhưng service đang bind **127.0.0.1 trong namespace của `api`**, không nhận kết nối trên `172.20.0.5`. Loopback của mỗi container là riêng. Đây là **listen/bind configuration**, không phải nguyên nhân bắt buộc nằm ở Docker DNS/bridge.

**Kiểm tiếp:** xác nhận service có cần listen `0.0.0.0:8080`/địa chỉ endpoint theo thiết kế hay không, xem process/system logs và healthcheck. Việc đổi bind làm thay đổi bề mặt truy cập, cần đánh giá network policy thay vì mở mọi interface theo thói quen.

### Ca C — Publish tồn tại nhưng người ngoài không gọi được

**Triệu chứng:** `docker port api` hiển thị `8080/tcp -> 127.0.0.1:18080`. Lệnh từ chính Docker host tới `127.0.0.1:18080` thành công, nhưng client ở LAN gọi `198.51.100.20:18080` timeout.

**Giải thích:** mapping bind **host loopback**, mục tiêu thường là host-only. Đây có thể là hành vi bảo vệ đúng thiết kế, không phải Docker tự dưng drop gói; cũng cần kiểm host firewall/routing và version, không mặc định ngoài LAN có thể truy cập.

**Kiểm tiếp:** xác nhận yêu cầu **public exposure có thật** hay client nên đi qua reverse proxy/TLS ingress. Không tự đổi `127.0.0.1` thành `0.0.0.0` để chữa timeout: hành động đó có thể công khai API ra mọi interface host.

### Ca D — Compose recreate khiến IP/EndpointID đổi, ứng dụng hardcode IP cũ

**Triệu chứng:** sau deploy, service `api` vẫn `healthy`, nhưng `web` cố kết nối `172.20.0.5` cũ và timeout. Inspect hiện tại:

~~~text
api container ID mới: abc-new
api EndpointID mới: endpoint-new
api app-net IP mới: 172.20.0.9

web app config:
  UPSTREAM_IP=172.20.0.5  (giá trị hardcode cũ)
~~~

**Giải thích:** container/network endpoint có **vòng đời không bất biến**. Docker có thể cấp IP mới khi recreate/reattach; DNS/service alias được thiết kế để giảm phụ thuộc vào IP không ổn định.

**Kiểm tiếp:** so container creation/restart/events, aliases, application logs và thực tế DNS name `api` resolve ra đâu. Hướng giải quyết thường là **service-name discovery hoặc cấu hình được quản lý**, không áp một static IP mới vào hàng loạt file một cách thủ công.

### Ca E — Network IPAM trùng subnet VPN nên route đi sai

**Triệu chứng:** `web` gọi một API VPN `172.20.10.20:443` từ container timeout, nhưng host gọi được. Docker network `app-net` có `IPAM.Subnet=172.20.0.0/16`. Client container có attached route trực tiếp tới `172.20.0.0/16`.

**Bằng chứng:** `docker exec web ip route get 172.20.10.20` chọn `eth0` local bridge, không đi VPN/gateway như thiết kế; packet không tới endpoint remote. `docker network inspect` xác nhận subnet overlap. DNS có thể hoàn toàn đúng.

**Giải thích:** **route overlap/địa chỉ đích bị hiểu là on-link**, không phải firewall tự nhiên chặn API. Kiểm prefix ownership, networks khác, VPN routing, host NAT/return path và ứng dụng bind source. **Không xóa network đang chạy hoặc đổi default address pools ngay** khi chưa đánh giá tất cả containers và service dependencies.

### Ca F — Container trên Docker Desktop có IP bridge nhưng host không ping/curl trực tiếp

**Triệu chứng:** Docker Desktop/macOS có `api=172.20.0.5`, nhưng host gọi trực tiếp IP đó không có route. Cùng lúc published port `localhost:18080` thành công.

**Giải thích:** bridge networking nằm trong Linux VM và Desktop forwarding cung cấp đường truy cập qua published port; đây có thể là **hành vi nền tảng bình thường**. `docker network inspect` cho biết container endpoint IP nhưng không có nghĩa host OS phải có L3 route trực tiếp vào subnet Docker.

**Kiểm tiếp:** test từ một container trên cùng Docker network, test host published port, ghi Docker Desktop version/config. Không thêm static route tới bridge VM theo phỏng đoán hay quy lỗi service khi HTTP đã thành công trên path được thiết kế.

### Ca G — Overlay network tồn tại nhưng service trên node khác timeout

**Triệu chứng:** `docker network ls` có overlay `backend-overlay`, service `api` có tasks ở nhiều Swarm nodes. Một task gọi service tên `api` nhưng request tới remote task timeout.

**Giải thích:** network object/scope Swarm và service discovery hiện diện **không chứng minh overlay data plane khỏe**. Tùy VIP/DNSRR, client có thể đi tới service VIP hoặc task IP; packet còn phụ thuộc overlay encapsulation, routing, node-to-node firewall/MTU và placement.

**Kiểm tiếp:** xác định service endpoint mode, task/node placement và local vs remote task, kiểm DNS/VIP mapping, overlay connectivity và packet capture ở hai node. Không dùng riêng `Containers` của `docker network inspect` một node để khẳng định các remote tasks không tồn tại.

### Ca H — Docker DNS trả tên đúng nhưng TLS hostname không hợp lệ

**Triệu chứng:** container `web` giải `api` thành `172.20.0.5` và TCP/8443 kết nối thành công, nhưng `curl https://api:8443` báo certificate name mismatch. Gọi bằng hostname nội bộ chuẩn được chứng chỉ bao phủ thì TLS thành công.

**Giải thích:** Docker DNS/network attachment có thể đúng; lỗi xảy ra **ở TLS identity**. Cert SAN phải phù hợp **hostname URL** cần xác minh, SNI/termination phải đúng và CA chain hợp lệ. Gọi IP literal thay vì hostname có thể tạo mismatch khác dù TCP tốt.

**Kiểm tiếp:** xem hostname mà client thực gọi, certificate SAN, SNI, proxy/ingress virtual host, TLS logs và route IPv4/IPv6 nếu có. **Không dùng `curl -k` hoặc tắt verify** để gọi đây là sự cố đã sửa.

## 17. Bài thực hành có kiểm soát: đọc mà không sửa Docker network

Giả sử môi trường lab đã cung cấp hai containers `web` và `api` trên daemon Docker hợp lệ. Bạn **không cần tạo, xóa, connect/disconnect network hoặc restart container** để hoàn thành bài. Nếu containers không tồn tại, dùng ví dụ JSON của bài để trả lời câu hỏi lý thuyết; không tự tạo objects trong workspace/ngữ cảnh không được phép.

### Pha 1 — Xác định daemon và network objects

~~~bash
date -Is
docker context show
docker version
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Ports}}'
docker network ls --format 'table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}'
~~~

Ghi **thời gian, Docker Engine context và container IDs**. Nếu không có `web`/`api`, không đoán chúng nằm ở daemon khác hoặc tự chuyển sang production context.

### Pha 2 — Đọc network và endpoint theo hai chiều

~~~bash
# Thay app-net bằng tên đã đọc từ đúng daemon:
docker network inspect --format '{{.Name}} {{.Driver}} {{.Scope}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Containers}}' app-net

docker container inspect --format '{{.HostConfig.NetworkMode}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Ghi **network IDs, EndpointIDs, IP/prefix, gateway, aliases, network driver và scope**. Kiểm network mà cả client và server **cùng tham gia**, không chọn subnet chỉ vì nó có cùng prefix với host.

### Pha 3 — Phân biệt cổng công bố với listener

~~~bash
docker port api
docker container inspect --format '{{json .Config.ExposedPorts}}' api
docker container inspect --format '{{json .HostConfig.PortBindings}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api

# Khi container có ss và có quyền quan sát:
docker exec api ss -lnt
~~~

So sánh **container port**, **host binding** và **socket Local Address**. Nếu server listen `127.0.0.1:8080`, container khác gọi endpoint IP sẽ có kết quả khác với chính container gọi loopback.

### Pha 4 — Name, route và kết quả kết nối từ đúng nơi

~~~bash
# Chỉ nếu image có các lệnh cần thiết và bạn có quyền:
docker exec web cat /etc/resolv.conf
docker exec web getent hosts api
docker exec web ip route show
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

Phân biệt các kết quả: không phân giải tên, TCP refused, connect timeout, TLS error và HTTP error. Mỗi kết quả khoanh vùng **một tập giả thuyết khác nhau**. Nếu image thiếu tool, ghi điều đó và dùng logs/telemetry được phép; không coi thiếu `curl` là mạng hỏng.

### Pha 5 — Ghi lại bằng chứng và điều chưa kiểm

Mỗi dòng kết quả phải kèm **thời gian, container ID, network ID, lệnh, output rút gọn và nhận định có giới hạn**. Nếu không có pcap/tcpdump thì kết luận dừng ở control-plane/điều đã được probe xác nhận; không tuyên bố đã chứng minh packet drop tại bridge khi chỉ dựa vào `docker inspect`.

## 18. Bài tập tự đánh giá có đáp án

| Dữ kiện/câu hỏi | Đáp án có căn cứ |
| --- | --- |
| `docker network ls` hiện `app-net` | Đã chứng minh `web` ở network này? **Chưa**, phải đọc endpoint membership |
| `docker network inspect` có `Driver=bridge` | Có chắc container service reachable? **Không**, chưa kiểm DNS/route/listener |
| `NetworkID` và `EndpointID` có giống nhau không? | **Không**: network object ID khác network attachment ID |
| Container có hai entry trong `NetworkSettings.Networks` | Có **hai attachments**; không đồng nghĩa container tự router giữa chúng |
| Docker IPAM có `Subnet=172.20.0.0/16` | Mọi IP trong subnet đã cấp? **Không**; đó là dải IPAM |
| `IPAM.Config[].Gateway=172.20.0.1` | Đã chứng minh có Internet? **Không**; gateway metadata không tự chứng minh egress |
| `Aliases` có `backend` trên `app-net` | Tên này chắc dùng được ở một network khác? **Không**, alias theo attachment/network |
| `docker ps` có `Up` | API chắc ready? **Không**, cần health/listener/request evidence |
| Image có `EXPOSE 8080` | Host đã mở cổng 8080? **Không**, EXPOSE là metadata |
| `docker port api` không in mapping | App chắc không listen? **Không**; service có thể chỉ dùng internal network hoặc host network |
| Bind `127.0.0.1:18080` trên host | Client Internet chắc kết nối được? **Không**; thường chỉ host loopback |
| Container `api` listen `127.0.0.1:8080` | `web` gọi `172.20.0.5:8080` chắc thành công? **Không**, loopback của `api` khác endpoint IP |
| Container nội bộ không publish port | Container cùng user-defined bridge có thể gọi nhau không? **Có thể**, nếu có route/policy và listener; không cần host publish |
| `getent hosts api` trả `172.20.0.5` | Đã chứng minh HTTP endpoint tốt? **Không**; mới thấy name lookup |
| `curl` báo `Connection refused` | DNS chắc lỗi? **Không nhất thiết**; kiểm bind/socket/RST/reject |
| `curl` báo `Could not resolve host` | Khả năng ưu tiên kiểm? **Tên/alias/DNS/network membership** trong namespace client |
| Default `bridge` container không resolve name `api` | Luôn là bug? **Không**; default bridge không có tự động DNS name discovery như user-defined bridge |
| `127.0.0.11` trong container | DNS server host vật lý? **Không**; thường là Docker embedded resolver trong namespace |
| Container có `HostConfig.NetworkMode=host` | Có thể đọc container bridge IP như mode bridge không? **Không**, cơ chế khác |
| Container có `NetworkMode=none` | Không có default route là lỗi chắc chắn? **Không**, có thể đúng thiết kế offline |
| `Scope=swarm` | `docker network inspect` trên một node liệt kê mọi remote task? **Chưa chắc** |
| Swarm service dùng VIP | VIP chắc là container IP thật? **Không**; cần phân biệt service VIP với task endpoint |
| Desktop host không route tới `172.20.0.5` | Docker bridge chắc hỏng? **Không**, Engine có thể ở Linux VM |
| Docker rootless không có rootful DNAT rule ở host | Published port chắc hỏng? **Không**, có thể dùng RootlessKit/user-space path |
| Container vừa bị Compose recreate | IP/EndpointID có thể đổi không? **Có**, nên không hardcode IP ephemeral |
| Docker network subnet trùng prefix VPN | Có thể chọn nhầm route không? **Có**, xác minh bằng `ip route get` trong đúng namespace |
| `Internal=true` trên một attachment | Container multi-homed chắc không egress qua network khác? **Không**, còn route/interfaces khác |
| `docker inspect` đầy đủ | Có thể chứa secrets/metadata nhạy cảm? **Có**, ưu tiên format các trường cần đọc |
| Docker context là daemon remote | `127.0.0.1` trong publish có luôn là laptop CLI không? **Không**, là loopback theo host/daemon context |
| Docker inspect và pcap có timestamp khác nhiều | Có thể là instance đã recreate? **Có thể**, cần ghép container ID, endpoint, lifecycle và clocks |

### Bài A — Ghép NetworkID và EndpointID

**Đề:** Docker network `app-net` có ID `N1`. Container `web` có:

~~~text
NetworkSettings.Networks:
  frontend-net: NetworkID=N2, EndpointID=E2, IP=172.20.0.3
~~~

Container `api` có:

~~~text
NetworkSettings.Networks:
  app-net: NetworkID=N1, EndpointID=E1, IP=172.21.0.5
~~~

Hỏi có thể kết luận hai containers cùng `app-net` không? Tại sao `EndpointID=E1` không đồng nghĩa Docker network `N1`?

**Đáp án:** **Không**; `web` chỉ được báo tham gia `frontend-net` (N2) và `api` tham gia `app-net` (N1) trong dữ kiện đề. NetworkID là ID của network object, còn EndpointID là ID attachment của container trong network, nên khác nhau. Muốn `web` gọi `api` cần intended topology/route/proxy và name discovery phù hợp, không thể dùng việc cả hai có IPv4 để suy chúng chung L2.

### Bài B — EXPOSE và host publish

**Đề:** Inspect `api` cho:

~~~text
Config.ExposedPorts        8080/tcp
HostConfig.PortBindings    127.0.0.1:18080 -> 8080/tcp
NetworkSettings.Ports      127.0.0.1:18080 -> 8080/tcp
ss trong api              127.0.0.1:8080 LISTEN
~~~

Hỏi vì sao `web` ở cùng network gọi `http://api:8080` có thể bị refused, và vì sao client Internet gọi `host-public-ip:18080` có thể không tới?

**Đáp án:** Listener `api` bind **loopback trong container**, không listen endpoint IP `api` trên bridge. Published host port bind **host loopback**, thường không phục vụ client ở Internet. Hai nguyên nhân liên quan **hai vị trí loopback khác nhau**, không phải EXPOSE đã tạo firewall rule. Hướng xử lý cần xét listen address và public exposure theo yêu cầu bảo mật, có phê duyệt.

### Bài C — Chẩn đoán DNS đúng mà TCP timeout

**Đề:** `web` có `getent hosts api` trả `172.20.0.5`, `docker inspect` xác nhận cả hai ở `app-net`. Nhưng `curl http://api:8080` connect timeout. Một kỹ sư muốn sửa upstream DNS. Dữ kiện hiện có đủ chứng minh DNS sai chưa?

**Đáp án:** **Không**. DNS đã trả một địa chỉ ở thời điểm thử; cần kiểm có trùng endpoint hiện hành không, `ip route get` trong `web`, listener `api`, firewall/bridge policy, packet SYN/SYN-ACK và return path. Nếu IP stale sau recreate, cần xác minh vòng đời; nếu IP đúng nhưng packet drop, DNS không phải tầng đầu gây lỗi.

### Bài D — Service alias bị giới hạn network

**Đề:** `api` tham gia `frontend-net` với alias `backend` và `metrics-net` không có alias đó; `monitor` chỉ tham gia `metrics-net`. `monitor` không resolve được `backend`. Có phải Docker DNS toàn daemon hỏng không?

**Đáp án:** **Không**. Docker aliases/service discovery phụ thuộc **network attachment**. Hãy kiểm aliases thực, DNS server trong `monitor` và name đúng trên `metrics-net`. Không gắn `monitor` sang `frontend-net` nếu security boundary không cho phép.

### Bài E — IPAM và VPN route overlap

**Đề:** Docker bridge có subnet `172.20.0.0/16`; API qua VPN có IP `172.20.10.20`. Trong container:

~~~text
ip route get 172.20.10.20:
  172.20.10.20 dev eth0 src 172.20.0.3
~~~

Có thể kết luận lỗi ưu tiên nằm ở đâu?

**Đáp án:** Kết quả cho thấy kernel xem đích là **on-link của Docker subnet** và chọn `eth0`, không phải hướng VPN định dùng. Ưu tiên xác minh **CIDR overlap và route selection**, sau đó host VPN/return path, DNS và packet capture. Không bắt đầu bằng TLS/certificate hay phá network production để đổi subnet ngay.

### Bài F — Port publish ở Docker Desktop

**Đề:** Trên macOS Docker Desktop, host không connect được `172.20.0.5:8080` nhưng `localhost:18080` hoạt động. `docker port` báo `8080/tcp -> 127.0.0.1:18080`. Cần coi đây là lỗi route của Docker bridge không?

**Đáp án:** **Không đủ bằng chứng**. Bridge có thể nằm trong Linux VM và Desktop chỉ forward published host ports. Thử từ container cùng network, xác minh Docker Desktop version/mode và listener. Việc host không route trực tiếp tới container IP không mặc định là sự cố.

### Bài G — Lỗi overlay chỉ ở một Swarm node

**Đề:** Overlay network có `Scope=swarm`. Requests tới tasks trên node A tốt, node B thường timeout. `docker network inspect` trên node A không hiện endpoint của task ở node B. Có chứng minh task B không attach network không?

**Đáp án:** **Chưa**. Visibility có thể node-local; cần `docker service ps`, task/node metadata, `service inspect` VIP/DNSRR, network inspect trên node B nếu được phép, packet capture/node firewall/overlay reachability. Không dùng một bản inspect trên node A làm danh sách global đầy đủ.

### Bài H — Sự cố sau recreate nhưng Docker events không còn

**Đề:** Application log lưu đích `172.20.0.5`, inspect hiện tại cho `api=172.20.0.9`, `RestartCount=0`. `docker events --since` không có bản ghi reconnect. Có được kết luận IP chưa từng thay đổi không?

**Đáp án:** **Không**. Compose có thể **recreate container mới** với `RestartCount=0`, ID/EndpointID khác instance cũ; event buffer có thể không còn dữ liệu lịch sử. So deployment logs, container Created/ID, Docker events khi có, resolver output và application config. Việc không thấy event không phải bằng chứng không có sự kiện.

## 19. Mẫu biên bản sự cố kết nối Docker

Biên bản cần cho phép người khác lặp lại phép kiểm mà **không yêu cầu đọc toàn bộ secrets trong container inspect**.

~~~text
Mã sự cố / người xác minh / thời gian và timezone:
Triệu chứng nguyên văn (DNS error / connection refused / timeout / TLS / HTTP):
Endpoint, URL/FQDN, protocol, port, request ID hoặc trace ID:
Host/OS, Docker Engine/CLI/Compose version, Docker context/daemon:
Docker Desktop/rootless/rootful/remote daemon/Swarm (nếu có):
Container CLIENT: ID, name, image version, State, Created, RestartCount:
Container SERVER: ID, name, image version, State, Health:
Network mode của từng container:
Từng network: Name, NetworkID, Driver, Scope, Internal, IPAM Subnet/Gateway:
Attachment của client: network, EndpointID, IP/prefix, aliases:
Attachment của server: network, EndpointID, IP/prefix, aliases:
Có chung Docker network / name-discovery domain phù hợp không?
DNS tại client: resolv.conf/resolver, tên gọi, query result, IP trả về:
Route/source IP tại client trong đúng namespace:
Server listener: IP bind, TCP/UDP port, health/result:
EXPOSE metadata, HostConfig.PortBindings, NetworkSettings.Ports:
Host published bind IP/port; client đang gọi qua đường nào:
Gateway/bridge/overlay/VLAN/VPN/host firewall liên quan:
Packet capture client/host/server: SYN, SYN-ACK, RST, ICMP, return path:
Application/proxy/TLS/HTTP logs, request ID và thời điểm:
Docker events / deployment/recreate/reconnect timestamps:
Đã xác minh điều gì (ghi command + output đã ẩn thông tin nhạy cảm):
Giả thuyết chưa loại trừ và phản chứng quan trọng:
Giới hạn phép đo (image thiếu tool, không có capture, clock skew, driver mode):
Phép kiểm kế tiếp được phép, chủ sở hữu và tác động:
Thay đổi được phê duyệt, rollback và mốc kiểm sau thay đổi:
Kết quả sau xử lý: DNS, TCP, TLS, HTTP/gRPC, latency và lỗi:
~~~

### Bảng sự kiện kết nối nên kèm theo

| Thời điểm (giả định) | Điểm quan sát | Dữ kiện | Kết luận giới hạn |
| --- | --- | --- | --- |
| **10:00:00.000** | Docker daemon | `api` ID `C1`, NetworkID `N1`, EndpointID `E1`, IP `172.20.0.5` | Docker báo attachment tại lúc inspect |
| **10:00:00.050** | Container `web` | DNS `api → 172.20.0.5` | Tên được resolve ở namespace client |
| **10:00:00.090** | Container `web` | TCP SYN tới `172.20.0.5:8080` | Client đã thử kết nối |
| **10:00:00.095** | Container `api` | Listener chỉ `127.0.0.1:8080` | Service không lắng nghe trên IP endpoint |
| **10:00:00.110** | Client `web` | `Connection refused` | Kết nối bị từ chối; cần kiểm RST/host policy nếu muốn quy nguồn |
| **10:00:01.000** | Application log | Health route nội bộ loopback trả 200 | Loopback thành công, **không** chứng minh bridge endpoint reachable |

Không lấy timestamps ở hai máy khác nhau để tính chênh mili giây nếu chưa kiểm **clock offset/drift**. Bảng chỉ mô phỏng cách ghi nguồn bằng chứng; để kết luận root cause nên có **listener binding + TCP reset/packet behavior hoặc phép kiểm tương đương**, thay vì đoán một packet RST chỉ từ thông báo ứng dụng.

### Tiêu chuẩn một kết luận có thể kiểm chứng

Một báo cáo tốt tách các mức:

1. **Sự thật quan sát:** «`web` và `api` có chung `NetworkID=N1` trong snapshot lúc 10:00; client resolve `api` thành `172.20.0.5`».
2. **Kết quả thử kết nối:** «TCP từ `web` đến `api:8080` bị `Connection refused`; `ss` trong `api` chỉ báo listener `127.0.0.1:8080`».
3. **Giả thuyết mạnh nhất:** «Application bind loopback trong container, không phục vụ endpoint IP Docker»; tìm phản chứng bằng capture/log nếu cần.
4. **Quyết định xử lý:** «Xác minh intended bind scope và network security; thay đổi cấu hình listen theo quy trình, đo lại từ đúng nguồn client».
5. **Kiểm chứng:** «DNS vẫn phân giải đúng, TCP established, TLS/HTTP health đạt và không mở cổng ra host ngoài thiết kế».

Điều **không đủ điều kiện** để viết: «Docker network hỏng» chỉ vì `docker ps` báo Up mà request timeout, «DNS sai» chỉ vì IP endpoint thay sau recreate hoặc «Firewall đã chặn» khi chưa có packet/drop evidence.

## 20. Ghi nhớ

**`docker network ls` liệt kê network objects; `docker network inspect` cho biết driver, scope, IPAM, gateway và endpoints mà daemon báo; `docker container inspect .NetworkSettings.Networks` cho biết attachments, NetworkID, EndpointID, IP/prefix và aliases theo từng network.** Những thông tin đó giúp dựng **mô hình kết nối**, nhưng chưa chứng minh DNS, TCP, TLS hoặc HTTP thực sự thành công.

**Container port khác EXPOSE metadata, khác published host port và khác listener.** Một container không publish port vẫn có thể được container khác trong network phù hợp gọi trực tiếp. Ngược lại, `-p 127.0.0.1:18080:8080` không bảo đảm Internet truy cập được và `EXPOSE 8080` không buộc ứng dụng listen. Cần kiểm **đúng network mode**, đúng source namespace, route, alias, cổng/protocol và socket của service.

Mô hình bridge không áp được nguyên vẹn cho **host/none, overlay/Swarm, macvlan/ipvlan, Docker Desktop, rootless hoặc Docker daemon remote**. Với multi-network containers, không đoán default gateway từ thứ tự JSON; với Compose, không hardcode địa chỉ endpoint có thể thay khi recreate; với overlay, không coi một node-local inspect là bức tranh toàn Swarm.

Quy trình chẩn đoán đáng tin cậy là **xác nhận daemon → xác nhận container IDs và network membership → đọc IPAM/endpoint/aliases → phân giải tên trong đúng container → kiểm route/source và listener → xác định đường host publish hay nội bộ → quan sát TCP/UDP/TLS/HTTP cùng log → tìm điểm đầu tiên kết nối không tiến triển → chỉ thay cấu hình theo bằng chứng và có phê duyệt**. Khi không đủ dữ liệu, ghi rõ điều chưa thể xác minh; **đừng xóa network, tắt firewall, mở mọi port hay bỏ xác minh TLS theo phỏng đoán**.
