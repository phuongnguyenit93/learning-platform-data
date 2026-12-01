# Tạo, liệt kê và kiểm tra mạng bằng `docker network`

## Mục tiêu và bối cảnh

Trong chương **Mạng container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta không chỉ chạy container đơn lẻ mà còn cần kết nối các tiến trình: API gọi database, reverse proxy gửi request tới backend, công cụ giám sát truy vấn dịch vụ và các container kiểm thử giao tiếp với nhau. Docker Engine cung cấp các **network objects** và nhóm lệnh `docker network` để quản lý cách các container kết nối, tìm tên và trao đổi lưu lượng.

Khi đóng gói ứng dụng bằng Dockerfile, BuildKit và triển khai bằng Compose, biết kiểm tra mạng giúp phân biệt lỗi ứng dụng với lỗi DNS, kết nối, driver hoặc firewall. Bài này đi sâu vào **tạo, liệt kê và inspect mạng**, đồng thời sử dụng `connect`, `disconnect`, `rm` để kiểm chứng điều gì thay đổi khi container tham gia hoặc rời mạng.

### Sau bài học, bạn sẽ làm được gì?

1. Giải thích Docker network là gì, phân biệt network object với container endpoint, IP, DNS và port publishing.
2. Liệt kê mạng bằng `docker network ls`, đọc các cột `NETWORK ID`, `NAME`, `DRIVER`, `SCOPE`, sử dụng `--filter` và `--format`.
3. Tạo mạng **user-defined bridge** bằng `docker network create`, đặt tên có ý nghĩa và cấu hình driver, label, IPAM theo nhu cầu.
4. Dùng `docker network inspect` để đọc driver, subnet/gateway, trạng thái `Internal`/`Attachable`, các container endpoint và các tùy chọn quan trọng.
5. Tạo hai container cùng mạng, gọi nhau qua **tên container**, xác minh khả năng phân giải tên và HTTP/TCP thực tế.
6. Dùng `docker network connect`/`disconnect`, giải thích cô lập giữa các mạng và lý do một container có thể tham gia nhiều mạng.
7. Phân biệt mạng bridge mặc định với user-defined bridge và hiểu phạm vi áp dụng của `host`, `none`, `overlay`.
8. Phát hiện lỗi sai mạng, thiếu DNS, nhầm `localhost`, sai port, conflict subnet và cấu hình Compose.
9. Thực hiện cleanup có kiểm soát, không xóa mạng đang được ứng dụng khác sử dụng.

> **Tư duy cần nhớ:** `docker network create` tạo **đối tượng mạng**, không tự tạo ứng dụng, IP cố định hay mở cổng public. `docker network ls` cho danh sách; `docker network inspect` cho cấu hình và các endpoint; muốn khẳng định dịch vụ thực sự giao tiếp được vẫn phải kiểm tra **DNS, socket, listener và policy**.

## 1. Một Docker network gồm những gì?

Với Docker Engine chạy Linux containers, một user-defined bridge network thông thường sử dụng cơ chế mạng của Linux (network namespaces, virtual Ethernet interfaces, bridge, routing/NAT và các quy tắc firewall phù hợp với cấu hình Engine). Một container được gắn với network qua một **endpoint**; endpoint có thể mang IPv4/IPv6, MAC và khả năng phân giải tên dịch vụ.

```mermaid
flowchart TB
    HOST["Docker Engine trên Linux host"]
    HOST --> N["User-defined bridge: lab04-app"]
    N --> A["Container api<br/>Endpoint A / IP A"]
    N --> B["Container db<br/>Endpoint B / IP B"]
    A <-->|"Gọi tên db và port ứng dụng"| B
    HOST --> L["Host network interfaces / routing"]
    L -. "Egress hoặc published ports<br/>phụ thuộc driver/firewall" .-> N
```

Mạng cho phép các endpoint **có đường truyền ở cấp network**, nhưng không tự bảo đảm rằng tiến trình bên kia đang lắng nghe, ứng dụng cho phép truy cập hoặc firewall không chặn kết nối. Ví dụ container `api` có thể phân giải được tên `db`, nhưng `db:5432` vẫn không kết nối được nếu database chưa sẵn sàng hoặc chỉ bind tới `127.0.0.1` trong container `db`.

### 1.1. Những thành phần không nên đánh đồng

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Network object | `lab04-app` | Nhóm kết nối được Docker quản lý, có driver và IPAM |
| Network driver | `bridge` | Cách tạo và xử lý kết nối trên host/cluster |
| Endpoint | Container `api` gắn vào `lab04-app` | Quan hệ một container tham gia một mạng cụ thể |
| Container IP | `172.x.y.z` trên network đó | Địa chỉ có thể thay khi container tái tạo |
| DNS name/alias | `api`, `db` | Danh tính ổn định hơn địa chỉ IP trong phạm vi mạng được hỗ trợ |
| Container port | `8080/tcp` | Cổng tiến trình lắng nghe trong network namespace của container |
| Published port | `127.0.0.1:8080:80` | Quy tắc truy cập từ host/ngoài host theo ràng buộc địa chỉ, driver và firewall |
| Docker context | `default`, context remote | Xác định Docker daemon nào đang được điều khiển |

**Quan trọng:** Các container trên **cùng user-defined bridge network** thường có thể giao tiếp trực tiếp qua port của nhau mà **không cần `-p`**. Cờ `-p` dùng khi muốn công bố cổng container ra phía host; nó không phải điều kiện để gọi nội bộ container-to-container.

### 1.2. Phạm vi theo Docker Engine

Mạng `bridge` local thông thường tồn tại trong phạm vi **một Docker Engine host**. Một tên network giống nhau trên hai host khác nhau không có nghĩa các container đã cùng một mạng xuyên host. Nếu cần mạng multi-host với Docker Swarm, có driver `overlay` và các điều kiện cluster riêng; các hệ thống orchestrator như Kubernetes có mô hình mạng khác và không được quản lý chỉ bằng `docker network create`.

Trên Docker Desktop, Engine có thể chạy trong Linux VM; trên rootless Docker và Windows containers, networking drivers/hành vi host exposure có khác biệt. Trong bài thực hành, ví dụ nhắm tới **Docker Engine đang chạy Linux containers**, và các lệnh thao tác phải được thực hiện trên daemon thử nghiệm có quyền phù hợp.

## 2. Kiểm tra môi trường trước khi tạo mạng

Các lệnh quan sát nên chạy trước:

```bash
docker version
docker context show
docker info --format 'Daemon={{.Name}} OS={{.OSType}}'
docker network ls
```

Kiểm tra phần **Server** trong `docker version` trả về thành công. Nếu không thể kết nối daemon, sửa Docker context/socket trước khi chạy `network create`. `docker context show` cho biết context được chọn; các biến như `DOCKER_HOST` hoặc `DOCKER_CONTEXT` cũng có thể ảnh hưởng endpoint thực tế, nên khi nghi ngờ hãy so sánh context và server đã kết nối.

### 2.1. Các mạng thường thấy khi chạy Docker Engine Linux

Một Docker Engine Linux mới hoặc độc lập thường có những network tích hợp:

```text
NETWORK ID     NAME      DRIVER    SCOPE
...            bridge    bridge    local
...            host      host      local
...            none      null      local
```

Đây là đầu ra **minh họa**, không phải kết quả đo trên máy học. Những mạng bổ sung có thể xuất hiện do Compose, Swarm, Docker Desktop hoặc các ứng dụng khác.

| Mạng/driver | Mục đích chung | Lưu ý |
| --- | --- | --- |
| `bridge` mặc định | Kết nối container trên mạng bridge mặc định của Engine | Không có tính năng DNS tên container như user-defined bridge theo mặc định; cân nhắc user-defined bridge cho ứng dụng |
| User-defined `bridge` | Kết nối các container trong cùng một host, có DNS/alias | Phù hợp thực hành, Compose local và đa số ứng dụng trên một daemon |
| `host` | Dùng network namespace của host (môi trường hỗ trợ) | Không có network isolation kiểu bridge; `-p` không có tác dụng như trên bridge |
| `none` / `null` | Không gắn mạng thông thường cho container | Hữu ích với tác vụ không cần network; loopback vẫn có thể tồn tại |
| `overlay` | Mạng nhiều host trong Docker Swarm | Yêu cầu Swarm/setup phù hợp, không tự hoạt động chỉ bởi `network create` trên daemon thường |
| Driver từ plugin | Mạng do bên thứ ba quản lý | Cần plugin, quyền và vận hành riêng |

Không nên `docker network rm bridge`, `host`, `none` để “dọn mạng”; các network tích hợp không được quản lý như mạng tùy biến của bài lab.

### 2.2. Default bridge và user-defined bridge khác nhau ra sao?

Docker thường gắn container vào mạng `bridge` mặc định nếu không chỉ định `--network` và cấu hình daemon cho phép. User-defined bridge cho phép container giao tiếp qua **tên/alias với Docker embedded DNS**, thuận tiện hơn việc hard-code IP.

```bash
# Chạy trên bridge mặc định (chỉ minh họa):
docker run --rm --network bridge alpine:3.22 ip addr

# Chạy trên mạng do user tạo (chỉ khi mạng này tồn tại):
docker run --rm --network lab04-app alpine:3.22 ip addr
```

Khác biệt không chỉ ở tên mạng: Docker quản lý isolation, options và vòng đời của user-defined bridge riêng; có thể kết nối/ngắt container với mạng tùy biến sau khi tạo container. Với legacy `--link` trên default bridge, không nên dùng làm giải pháp mới cho service discovery.

## 3. Tạo user-defined bridge với `docker network create`

Lệnh cơ bản:

```bash
docker network create --driver bridge lab04-app
```

Kết quả thông thường là network ID (chuỗi hex); `lab04-app` là **tên** để tham chiếu. Docker Engine tạo network object và phân bổ IPAM subnet theo pool của daemon khi không chỉ định subnet. Việc network tồn tại không đồng nghĩa đã có container nào tham gia.

Các lệnh tạo mạng ở mục 3 là **ví dụ cho nhiều cách cấu hình cùng một network**; nếu làm bài từ đầu đến cuối, hãy **chọn một cách tạo duy nhất ở bước 2 mục 6** thay vì chạy lần lượt mọi ví dụ `network create lab04-app`.

### 3.1. Cú pháp và ý nghĩa các tùy chọn

```text
docker network create [OPTIONS] NETWORK
```

| Tùy chọn | Tác dụng |
| --- | --- |
| `--driver bridge` hoặc `-d bridge` | Chọn network driver; nếu không ghi, driver mặc định phụ thuộc Engine/config |
| `--label key=value` | Gắn metadata quản trị; hữu ích để lọc mạng do lab/project tạo |
| `--subnet CIDR` | Chỉ định dải mạng IPAM; phải tránh trùng subnet khác và mạng host/VPN |
| `--gateway IP` | Đặt gateway cho subnet tương ứng khi driver/IPAM hỗ trợ |
| `--ip-range CIDR` | Giới hạn vùng IP dành cho phân bổ động trong subnet (theo hỗ trợ IPAM) |
| `--aux-address name=IP` | Đặt địa chỉ dự phòng/loại trừ trong IPAM khi thích hợp |
| `--internal` | Tạo network hạn chế kết nối ra bên ngoài theo cơ chế driver/Engine |
| `--ipv6` | Bật IPv6 cho network, cần Engine/IPAM/host hỗ trợ |
| `--attachable` | Cho phép container độc lập tham gia các network có cơ chế yêu cầu attachability, thường quan trọng với overlay Swarm |
| `--opt key=value` | Tùy chọn driver-specific, ví dụ bridge networking options |
| `--config-only` / `--config-from` | Dùng cho các trường hợp quản trị network configuration nâng cao |

Không bật mọi cờ chỉ vì CLI chấp nhận chúng. Một số chỉ có nghĩa với driver cụ thể; `--attachable` không phải điều kiện để dùng một **local user-defined bridge** trong các ví dụ đơn giản. Với `overlay`, điều kiện Swarm và attachable cần xem xét riêng.

### 3.2. Đặt tên và label phục vụ vận hành

Ví dụ dành cho môi trường lab:

```bash
docker network create \
  --driver bridge \
  --label training.module=docker-networking \
  --label training.lesson=network-004 \
  lab04-app
```

Tên network trùng hoặc giống nhau có thể gây nhập nhằng khi tham chiếu và quản trị, tùy phiên bản và phạm vi daemon. Vì vậy không xem tên network là định danh bảo mật hoặc thay thế việc đối chiếu ID. Khi lặp lại bài, hãy `docker network ls`/`inspect` trước để tránh sửa/xóa tài nguyên của người khác.

Labels giúp tự động hóa chọn đúng tài nguyên cần quản lý:

```bash
docker network ls --filter 'label=training.lesson=network-004'
docker network inspect lab04-app --format '{{json .Labels}}'
```

Một label có thể được thêm cho mục đích kiểm kê, nhưng **không phải ACL**: người có quyền thay đổi Docker network có thể tạo tài nguyên với label tương tự. Không dùng label như bằng chứng duy nhất để xóa mạng trên daemon dùng chung.

### 3.3. Khi nào chỉ định subnet/gateway?

Mặc định Docker sẽ chọn IPAM subnet từ pool khả dụng theo cấu hình daemon. Điều này thường đủ cho ứng dụng Compose/local.

Ví dụ **minh họa cú pháp** với dải mạng dành riêng cho lab:

```bash
# KHÔNG chạy nguyên mẫu nếu dải này trùng với LAN/VPN/route hiện có.
docker network create --driver bridge \
  --subnet 172.30.44.0/24 \
  --gateway 172.30.44.1 \
  lab04-custom-ipam
```

Nếu cần IP tĩnh cho một container, cú pháp runtime có thể dùng `--ip` với user-defined network có IPAM cấu hình phù hợp. Tuy vậy, trong thiết kế ứng dụng nên ưu tiên **DNS name hoặc service name**, vì IP có thể thay khi container recreate. Một subnet custom có thể xung đột với VPN, mạng cloud, mạng doanh nghiệp hoặc bridge khác; cần khảo sát bảng định tuyến và kế hoạch IP trước khi dùng.

### 3.4. Cẩn trọng với `--internal`, IPv6 và NAT

`--internal` hữu ích khi muốn hạn chế lưu lượng egress của các container gắn vào network theo cơ chế Docker. Tuy nhiên nó **không thay thế firewall, network policy hay kiểm soát host**: nếu container có nhiều network attachments, ứng dụng có thể đi ra ngoài qua network khác; những tùy chọn driver/IPv6/gateway cũng thay đổi đường đi.

`--ipv6` phụ thuộc hỗ trợ của Docker Engine và host, địa chỉ IPAM và yêu cầu routing/firewall; không tự cấp global IPv6 reachable từ Internet. Khi mở cổng public hoặc thay đổi `com.docker.network.bridge.*` driver options, cần đánh giá firewall/NAT, tránh suy luận an toàn chỉ từ `docker network inspect`.

## 4. Liệt kê và lọc bằng `docker network ls`

Lệnh thường dùng:

```bash
docker network ls
```

Đầu ra có thể như sau:

```text
NETWORK ID     NAME          DRIVER    SCOPE
7f8e9d0a1b2c   bridge        bridge    local
3a4b5c6d7e8f   host          host      local
0a1b2c3d4e5f   none          null      local
8b9c0d1e2f3a   lab04-app     bridge    local
```

Đây là dữ liệu **minh họa**. Network ID thực tế khác nhau ở mỗi Docker daemon. Một tên dễ nhớ giúp con người tham chiếu; **network ID** định danh network object cụ thể và nên được ghi nhận khi cần kiểm tra thay đổi/xóa có kiểm soát.

### 4.1. Đọc các cột

| Cột | Câu hỏi cần trả lời |
| --- | --- |
| `NETWORK ID` | Đối tượng mạng nào? `docker network ls` thường rút gọn ID; `--no-trunc` hiển thị đầy đủ |
| `NAME` | Tên mạng do Docker hoặc người dùng đặt |
| `DRIVER` | Mạng dùng driver nào, ví dụ `bridge`, `host`, `null`, `overlay` |
| `SCOPE` | Phạm vi driver/network, ví dụ `local` hoặc `swarm` |

`SCOPE=local` không đồng nghĩa mạng chỉ cho phép traffic local trên container. Nó mô tả phạm vi quản lý network; khả năng kết nối Internet, truy cập từ host và container khác phụ thuộc driver, firewall và cấu hình runtime.

### 4.2. Lọc theo tên, driver, label và scope

```bash
# Chỉ liệt kê mạng có tên khớp bộ lọc.
docker network ls --filter name=lab04

# Chỉ liệt kê network có driver bridge.
docker network ls --filter driver=bridge

# Chỉ lấy các network local.
docker network ls --filter scope=local

# Lọc theo label giá trị cụ thể.
docker network ls --filter 'label=training.lesson=network-004'

# Hiện network ID đầy đủ thay vì rút gọn.
docker network ls --no-trunc
```

Một câu lệnh có thể truyền nhiều `--filter`; các điều kiện và kết quả lọc thực tế phụ thuộc cách Docker CLI/Engine xử lý từng key và phiên bản. Nếu lọc trả về nhiều mạng có tên/label tương tự, phải xác nhận **từng ID và nội dung inspect** trước khi thao tác xóa.

### 4.3. `--format`: lấy kết quả có cấu trúc cho script

```bash
# Mẫu định dạng bảng.
docker network ls \
  --format 'table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}'

# Gọn để ghi nhật ký kiểm kê:
docker network ls \
  --format '{{.Name}} {{.Driver}} {{.Scope}}'

# Chỉ in tên các mạng bridge:
docker network ls --filter driver=bridge --format '{{.Name}}'
```

Chú ý: template và các trường hỗ trợ có thể khác giữa `docker network ls`, `docker network inspect` và `docker inspect` container. `ls` cung cấp **tóm tắt**; nếu cần subnet/gateway hoặc container nào đang gắn, phải dùng `inspect`.

### 4.4. `ls` có cho biết mạng đang hoạt động không?

Không đầy đủ. `docker network ls` liệt kê network objects kể cả khi **không có container nào** tham gia. Nó không bảo đảm rằng DNS được giải quyết, một service đang lắng nghe hay mọi endpoint có quyền kết nối. Tình trạng đó cần được kiểm tra ở mức network inspect, container inspect và một request thật.

## 5. Kiểm tra cấu hình và endpoint với `docker network inspect`

Lệnh cơ bản:

```bash
docker network inspect lab04-app
```

Kết quả trả về một mảng JSON. Các trường thường gặp với **user-defined bridge trên Linux**:

```json
[
  {
    "Name": "lab04-app",
    "Id": "<network-id>",
    "Created": "<timestamp>",
    "Scope": "local",
    "Driver": "bridge",
    "EnableIPv6": false,
    "IPAM": {
      "Driver": "default",
      "Config": [
        {
          "Subnet": "172.x.y.0/24",
          "Gateway": "172.x.y.1"
        }
      ]
    },
    "Internal": false,
    "Attachable": false,
    "Containers": {},
    "Options": {},
    "Labels": {
      "training.module": "docker-networking"
    }
  }
]
```

Đây là **JSON rút gọn để giải thích cấu trúc**, không phải payload đầy đủ được Docker Engine tạo ra. `172.x.y.0/24` và `<network-id>` là placeholder không phải địa chỉ/ID hợp lệ. Trên daemon khác có thể có nhiều trường và giá trị không giống ví dụ, nhất là overlay/Swarm, IPv6 hoặc Docker Desktop.

### 5.1. Các trường quan trọng

| Trường | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `Name`, `Id` | Tên và ID của network object | Kiểm tra đúng đối tượng |
| `Driver`, `Scope` | Công nghệ và phạm vi mạng | Phân biệt bridge local và overlay Swarm |
| `IPAM.Driver`, `IPAM.Config` | Cơ chế cấp phát IP, subnet, gateway, IP ranges nếu có | Tìm conflict dải IP |
| `EnableIPv6` | Trạng thái hỗ trợ IPv6 của mạng | Đánh giá kết nối v4/v6 |
| `Internal` | Mạng được cấu hình internal hay không | Đối chiếu yêu cầu egress |
| `Attachable` | Cho phép attach container độc lập theo đặc điểm driver | Quan trọng với một số overlay networks |
| `Containers` | Các endpoint/container mà network đang ghi nhận | Phát hiện ai đang dùng mạng |
| `Options` | Các cấu hình driver-specific | Phân tích bridge name, gateway/NAT options khi có |
| `Labels` | Metadata để quản trị network | Truy dấu project/bài lab |

Đừng xem `Containers: {}` là bằng chứng tuyệt đối không có bất kỳ process nào dùng một Linux bridge theo cách ngoài Docker; đây là thông tin endpoints **mà Docker quản lý**. Với overlay, danh sách endpoint có thể phản ánh phạm vi nhìn thấy từ node/daemon, không phải toàn bộ trạng thái service cluster.

### 5.2. Lấy đúng trường bằng Go template

```bash
docker network inspect lab04-app \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'

docker network inspect lab04-app \
  --format 'Internal={{.Internal}} Attachable={{.Attachable}} IPv6={{.EnableIPv6}}'

docker network inspect lab04-app \
  --format '{{json .IPAM.Config}}'

docker network inspect lab04-app \
  --format '{{json .Containers}}'

docker network inspect lab04-app \
  --format '{{json .Labels}}'
```

Với network có nhiều container, có thể liệt kê tên và IP của các endpoint đang được Docker ghi nhận:

```bash
docker network inspect lab04-app \
  --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}}{{println}}{{end}}'
```

Kết quả `IPv4Address` thường có dạng `172.x.y.z/16` hoặc CIDR phù hợp mạng, không nhất thiết là IP không kèm prefix. Dùng output để kiểm chứng, **không hard-code IP động** vào ứng dụng hoặc lưu làm địa chỉ cố định lâu dài.

### 5.3. Phân biệt network inspect và container inspect

Network object cho biết **ai đang kết nối vào network**. Container inspect cho biết **container cụ thể** đang ở những network nào:

```bash
# Cần container thật đang tồn tại.
docker inspect <container-id> \
  --format '{{json .NetworkSettings.Networks}}'
```

Khi container gắn nhiều mạng, mỗi mạng có thể có IP, gateway, aliases, endpoint ID khác nhau. Chỉ nhìn một IP từ `docker inspect` rồi cho rằng container có một interface là chưa đủ.

Để lấy endpoint của một network có tên chứa dấu gạch ngang từ template container:

```bash
docker inspect <container-id> \
  --format '{{json (index .NetworkSettings.Networks "lab04-app")}}'
```

`<container-id>` chỉ là placeholder; thay bằng tên/ID thật. Nếu không gắn mạng `lab04-app`, giá trị `index` có thể rỗng hoặc khác tùy template và phiên bản; hãy kiểm tra `.NetworkSettings.Networks` tổng thể trước.

### 5.4. Câu hỏi mà `inspect` không trả lời đầy đủ

`docker network inspect` **không thay thế**:

- Việc kiểm tra ứng dụng đang bind tới `0.0.0.0`, `127.0.0.1` hay một địa chỉ khác.
- Kiểm tra DNS runtime trong container (`nslookup`, `getent hosts`) và HTTP/TCP request.
- Kiểm tra iptables/nftables/host firewall, cloud security groups hoặc hệ thống policy khác.
- Đo latency, packet loss, MTU hoặc throughput.
- Đánh giá dữ liệu có bị mã hóa **giữa các node** hay không.

Vì vậy quy trình chẩn đoán cần bắt đầu bằng metadata nhưng kết thúc bằng **kết nối thật** từ đúng nguồn tới đúng đích.

## 6. Bài thực hành A — Tạo và kiểm tra một user-defined bridge

**Điều kiện:** Docker Engine Linux (hoặc Docker Desktop đang chạy Linux containers), Docker CLI/Compose phù hợp, quyền tạo network/container, có thể tải `nginx:alpine` và `busybox:1.36`. Lệnh theo shell Bash/PowerShell khác nhau khi cần sử dụng biến shell; ví dụ cơ bản ở phần này không cần nội suy đường dẫn host.

**An toàn:** Dùng Docker context/lab daemon đúng mục đích. Không chạy trên production daemon; không xóa các network/container có tên tương tự nếu chúng đã tồn tại từ trước. Tên `lab04-app`, `lab04-web`, `lab04-client` được **dành cho lab này**.

### Bước 1 — Kiểm tra trước khi tạo

```bash
docker context show
docker network ls
docker ps -a --format 'table {{.Names}}\t{{.Status}}'

# Nếu những tên lab đã tồn tại, không overwrite/xóa của người khác.
docker network inspect lab04-app
```

`docker network inspect lab04-app` trước khi tạo dự kiến báo **không tìm thấy network**. Nếu tồn tại, phải dừng và chọn tên demo khác hoặc xác minh đó là tài nguyên của chính bạn từ lần thực hành trước.

### Bước 2 — Tạo mạng và kiểm tra metadata

```bash
docker network create --driver bridge \
  --label training.module=docker-networking \
  --label training.lesson=network-004 \
  lab04-app

docker network ls --filter name=lab04-app
docker network inspect lab04-app \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
docker network inspect lab04-app \
  --format '{{json .IPAM.Config}}'
docker network inspect lab04-app \
  --format '{{json .Containers}}'
```

Kỳ vọng `Driver=bridge`, `Scope=local`, và `Containers` ban đầu là `{}`. `IPAM.Config` có subnet/gateway do Docker chọn theo daemon; **không cần nhớ một dải IP cụ thể** để hoàn thành bài.

### Bước 3 — Chạy web server vào mạng, không publish port

```bash
docker run -d --name lab04-web \
  --network lab04-app \
  nginx:alpine

docker ps --filter name=lab04-web
docker network inspect lab04-app \
  --format '{{json .Containers}}'
```

`nginx:alpine` là image mẫu có HTTP server mặc định ở **port 80 trong container**. Ta **không dùng `-p`**, vì muốn tập trung kiểm chứng container-to-container trong cùng network. Đến đây không nên kỳ vọng `http://localhost:80` trên máy host luôn trỏ vào Nginx của lab.

### Bước 4 — Chạy client cùng mạng và truy vấn bằng tên

```bash
docker run -d --name lab04-client \
  --network lab04-app \
  busybox:1.36 sh -c 'sleep 3600'

# Kiểm tra DNS ở user-defined bridge.
docker exec lab04-client nslookup lab04-web

# Kiểm chứng HTTP, không cần biết IP của web container.
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

Kỳ vọng `nslookup` phân giải `lab04-web` tới một IP nội bộ và `wget` in nội dung trang HTML mẫu của Nginx. Các tiện ích trong `busybox:1.36` có thể khác chút theo image tag/platform; nếu `nslookup` hoặc `wget` không có, chọn một image debug có công cụ phù hợp theo quy trình được phép, không sửa container Nginx production để cài thêm tiện ích.

**Điều vừa chứng minh:** Client truy cập server bằng **tên container** trên user-defined bridge, không cần publish port 80 ra host và không hard-code địa chỉ IP.

### Bước 5 — Kiểm tra hai endpoint ở cả hai chiều

```bash
docker network inspect lab04-app \
  --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}}{{println}}{{end}}'

docker inspect lab04-web \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect lab04-client \
  --format '{{json .NetworkSettings.Networks}}'
```

Kỳ vọng network `lab04-app` có hai endpoints. Nếu IP của server thay khi recreate, client vẫn nên dùng tên `lab04-web` hoặc **service name** ở Compose, thay vì lưu IP trong cấu hình application.

### Bước 6 — Kiểm tra `localhost` đúng nghĩa

```bash
# 127.0.0.1 bên trong client là loopback của client, không phải lab04-web.
docker exec lab04-client sh -c \
  'wget -T 3 -qO- http://127.0.0.1:80/ || echo "no web server on client loopback"'
```

Trong môi trường lab không có web server tại container `lab04-client`, request đến `127.0.0.1:80` dự kiến thất bại. Đây là lỗi kinh điển khi cấu hình API gọi DB bằng `localhost:5432`: API thực ra đang gọi chính container API, **không phải** container DB. Trên user-defined bridge hãy dùng tên DB/service, đúng cổng ứng dụng lắng nghe.

## 7. Bài thực hành B — `connect`/`disconnect` và cô lập các mạng

Một container có thể tham gia **nhiều Docker networks** cùng lúc; mỗi network attachment tạo một endpoint tương ứng. Điều này giúp xây mô hình reverse proxy ở mạng frontend, API ở cả frontend/backend, database chỉ ở backend. Tuy nhiên, việc một container **đa-homed** tham gia nhiều mạng cũng cần được xem là ranh giới tin cậy: nó có thể giao tiếp trên các mạng mà nó được gắn, dù các mạng khác vốn tách biệt.

### Bước 1 — Tạo mạng thứ hai, chưa gắn Nginx

Tiếp tục từ lab ở mục 6, khi `lab04-web` và `lab04-client` còn chạy:

```bash
docker network create --driver bridge \
  --label training.lesson=network-004 \
  lab04-isolated

docker network ls --filter name=lab04
docker network inspect lab04-isolated \
  --format '{{json .Containers}}'
```

Kỳ vọng `lab04-isolated` chưa có endpoint. Tên `isolated` ở đây chỉ có nghĩa **mạng thứ hai không có Nginx**, **không** có nghĩa mạng được tạo với `--internal` hoặc bị cắt Internet. Phải phân biệt **cô lập giữa network objects** với cấu hình **internal network**.

### Bước 2 — Cho client tham gia thêm mạng thứ hai

```bash
docker network connect lab04-isolated lab04-client

docker inspect lab04-client \
  --format '{{json .NetworkSettings.Networks}}'

docker network inspect lab04-app \
  --format '{{json .Containers}}'

docker network inspect lab04-isolated \
  --format '{{json .Containers}}'
```

Kỳ vọng `lab04-client` có endpoint trên **cả hai mạng**, còn `lab04-web` chỉ nằm trên `lab04-app`. Client **vẫn gọi được** Nginx vì hai container còn chia sẻ network `lab04-app`:

```bash
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

Đây là một kiểm chứng quan trọng: kết nối thêm vào mạng thứ hai **không tự ngắt mạng thứ nhất**.

### Bước 3 — Ngắt client khỏi mạng chung với web

```bash
docker network disconnect lab04-app lab04-client

docker inspect lab04-client \
  --format '{{json .NetworkSettings.Networks}}'
docker network inspect lab04-app \
  --format '{{json .Containers}}'
```

Kỳ vọng `lab04-client` chỉ còn `lab04-isolated`, còn `lab04-web` vẫn ở `lab04-app`. Thử phân giải/kết nối:

```bash
# Dự kiến không thể truy cập web bằng DNS name chỉ tồn tại trên mạng khác.
docker exec lab04-client sh -c \
  'if wget -T 3 -qO- http://lab04-web:80/; then \
     echo "UNEXPECTED: investigate other routes or DNS"; \
   else \
     echo "EXPECTED: client cannot reach web by lab04-app name"; \
   fi'
```

Với mạng lab độc lập, expected outcome là truy vấn thất bại do không còn đường phân giải/tuyến phù hợp. **Không xem lỗi timeout riêng lẻ là chứng cứ duy nhất của isolation**: cần kiểm tra `.NetworkSettings.Networks`, DNS server, host routing và có hay không published ports/đường mạng khác. Nếu `lab04-web` là tên được DNS bên ngoài phân giải bất thường, kết quả có thể khác và cần điều tra.

### Bước 4 — Kết nối lại để khôi phục liên lạc

```bash
docker network connect lab04-app lab04-client
docker exec lab04-client nslookup lab04-web
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

Kỳ vọng request lại thành công. IP của client trên `lab04-app` có thể khác trước khi disconnect; **tên** là cách xác định dịch vụ ổn định hơn IP động.

### Bước 5 — Phân biệt container đang chạy và đang dừng

`docker network connect`/`disconnect` hỗ trợ thay đổi network attachments cho nhiều trường hợp container đã tạo, kể cả khi chạy, nhưng network state/runtime endpoint còn phụ thuộc driver và phiên bản Engine. Trên production, nên khai báo kết nối trong Compose/orchestrator thay vì trông đợi chỉnh tay một container: khi ứng dụng recreate, các thay đổi ngoài cấu hình khai báo có thể mất.

Thực hành trên một container khác đang chạy giúp nhìn hiệu ứng ngay, nhưng không tự động cập nhật môi trường mới được triển khai bởi Compose.

## 8. Xóa mạng đúng phạm vi bằng `docker network rm`

Sau khi làm xong lab, Docker yêu cầu các endpoints đang dùng network phải được xử lý trước khi xóa mạng:

```bash
# Chỉ dọn hai container mang đúng tên của bài lab,
# sau khi xác nhận bạn đã tạo chúng.
docker ps -a --filter name=lab04-web
docker ps -a --filter name=lab04-client
docker rm -f lab04-client lab04-web

# Đọc lại trước khi xóa network.
docker network inspect lab04-app --format '{{json .Containers}}'
docker network inspect lab04-isolated --format '{{json .Containers}}'

# Chỉ xóa hai network do bài lab này tạo.
docker network rm lab04-app lab04-isolated
docker network ls --filter name=lab04
```

`docker rm -f` **buộc dừng và xóa** các container có tên được chỉ định. Chỉ dùng khi chắc chắn đó là container thử nghiệm của chính mình; nếu có container khác cùng tên từ trước, phải dừng và điều tra thay vì xóa. `docker network rm` thường **báo lỗi** nếu network còn endpoint đang sử dụng; không tự ngắt các container ứng dụng quan trọng.

### 8.1. Vì sao không nên dùng `docker network prune` để kết thúc bài?

```bash
# Chỉ hiển thị cú pháp; KHÔNG chạy trên daemon dùng chung khi chưa kiểm kê.
docker network prune
```

Lệnh này có thể xóa **nhiều custom networks không được container nào tham chiếu**, kể cả network của dự án khác đang tạm dừng triển khai. Nó không phải công cụ “xóa riêng mạng lab04”. Có thể dùng `--filter label=...` trong những quy trình quản trị phù hợp, nhưng vẫn phải xác minh phạm vi và network ID trước khi xóa.

Nếu network không còn container nhưng vẫn cần cho một deployment sắp tới, một lệnh `prune` có thể khiến automation hoặc Compose `external: true` không tìm được network. Lựa chọn an toàn là **chỉ xóa tên/ID xác định** sau khi inspect.

### 8.2. Network và container có vòng đời khác nhau

- `docker network create` tạo network object độc lập với container.
- `docker run --network ...`/`network connect` gắn endpoint.
- `docker stop` không đồng nghĩa xóa container/network; endpoint và cách Docker trình bày trạng thái phụ thuộc lifecycle.
- `docker rm` xóa container và các tham chiếu network liên quan của container.
- `docker network rm` xóa **network object** khi không còn endpoint đang sử dụng; không xóa image, Dockerfile, host data hoặc volumes.

Không gộp các đối tượng lifecycle vào cùng một thao tác dọn để “đơn giản hóa”: image, container, network, volume và BuildKit cache có chính sách giữ/xóa khác nhau.

## 9. Mạng do Docker Compose tạo và quản lý

Compose giúp đặt ứng dụng nhiều container vào các network được khai báo. Theo mặc định, một project Compose không tự chọn toàn bộ các mạng có sẵn trên host; Compose thường tạo một **user-defined bridge network** riêng cho project nếu không cấu hình khác.

### 9.1. Compose mặc định: DNS theo tên service

Ví dụ `compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
  client:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 600"]
```

Sau:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec client nslookup web
docker compose exec client wget -T 5 -qO- http://web:80/
```

Compose sẽ dùng mạng mặc định của project và cung cấp DNS name **`web`** trong phạm vi network đó, nên client có thể gọi `http://web:80/`. Không cần biết tên container được Compose tạo hoặc IP do Engine cấp. Với Compose, ưu tiên **service name** hơn container ID và không tự đặt `container_name` khi không thật sự cần.

### 9.2. Khai báo frontend/backend rõ ràng

```yaml
services:
  proxy:
    image: nginx:alpine
    networks: [frontend]
    ports:
      - "127.0.0.1:8080:80"

  api:
    image: alpine:3.22
    command: ["sleep", "600"]
    networks: [frontend, backend]

  db:
    image: alpine:3.22
    command: ["sleep", "600"]
    networks: [backend]

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

Đây là **mô hình topology**, không phải hệ thống API/DB thực: `api`, `db` chỉ chạy `sleep`, không có dịch vụ thật đang lắng nghe. `proxy` có endpoint ở `frontend`, `db` ở `backend`; `api` là container gắn cả hai mạng. `backend: internal: true` hạn chế kết nối bên ngoài theo cơ chế Engine; nó **không chặn mọi đường đi** khi `api` đồng thời gắn mạng frontend. Nếu `api` bị chiếm quyền, nó có thể truy cập các dịch vụ backend được phép theo mạng; phân đoạn mạng chỉ là **một lớp phòng vệ**.

Port mapping `127.0.0.1:8080:80` nhằm giới hạn điểm công bố ở phía host theo cấu hình Engine, nhưng việc port có thể tiếp cận từ những nguồn nào còn phụ thuộc phiên bản, Docker Desktop, firewall và host network settings. Không đồng nhất việc publish port với việc **hai container cùng mạng** giao tiếp qua cổng nội bộ.

### 9.3. Tên mạng thực tế có thể mang tiền tố project

Với:

```yaml
networks:
  backend:
    driver: bridge
```

Compose thường tạo network tên dạng `<project>_backend`, không đơn thuần là `backend`. Giá trị project phụ thuộc thư mục dự án, `-p`, `COMPOSE_PROJECT_NAME` và cấu hình Compose. Vì thế:

```bash
docker compose config
docker network ls --filter driver=bridge

# Lọc các mạng Compose theo label project, cần tên project thực tế:
docker network ls --filter 'label=com.docker.compose.project=<project>'
```

`<project>` là placeholder trong tài liệu, thay bằng tên thật. Không dựa vào tên mạng đoán từ tên folder mà bỏ qua `docker compose config`/labels.

### 9.4. Dùng mạng đã tạo trước với `external: true`

Nếu bạn đã tạo riêng `lab04-app` và muốn một project Compose tham gia mạng đó:

```yaml
services:
  web:
    image: nginx:alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: lab04-app
```

Compose **không tự tạo** `lab04-app` trong ví dụ này: network external phải tồn tại trước. `docker compose down` thông thường không xóa mạng đã khai báo external. Điều đó không làm network trở thành global across hosts; `lab04-app` vẫn là network object trên Docker daemon mà Compose đang điều khiển.

Nếu Compose báo `network ... declared as external, but could not be found`, kiểm tra đúng Docker context và `docker network ls/inspect` trên daemon đó, không đổi `external: false` tùy tiện trên production.

## 10. Bảo mật: tạo mạng riêng không đồng nghĩa đã cô lập tuyệt đối

User-defined bridge giúp tổ chức giao tiếp nội bộ, nhưng **không nên xem nó như security boundary duy nhất**. Cần đánh giá cả port publishing, firewall, quyền Docker daemon, network endpoints và ứng dụng thực sự đang lắng nghe.

### 10.1. Container-to-container và host-to-container

Hai container cùng một user-defined bridge có thể gọi nhau bằng tên và port ứng dụng. Khác với điều đó, `-p` tạo đường truy cập đến cổng container qua host theo cấu hình runtime:

```bash
# Chỉ mở rộng ví dụ; lab04-app phải còn tồn tại (hoặc được tạo lại
# sau bước cleanup ở mục 8), tên lab04-public-web chưa được dùng.
docker run -d --name lab04-public-web \
  --network lab04-app \
  -p 127.0.0.1:8088:80 \
  nginx:alpine
```

Với ví dụ trên, mong muốn là host truy cập Nginx qua `127.0.0.1:8088`, còn container khác trên `lab04-app` vẫn gọi được service qua **port 80**. Hành vi thực tế còn phụ thuộc Docker Engine, networking driver và host firewall; trên một số phiên bản/cấu hình cũ, published port gắn loopback có thể có ngoại lệ về phạm vi truy cập. Kiểm tra từ vị trí phù hợp trước khi coi đây là cấu hình chặn truy cập từ mạng bên ngoài.

**Chú ý:** Lệnh `-p 8088:80` không ghi địa chỉ host thường làm cổng được publish trên các host interfaces theo mặc định, có nguy cơ công khai ngoài dự định. Luôn rà firewall, Docker daemon settings và chính sách ingress của môi trường triển khai.

Khi cần kiểm tra published ports:

```bash
docker port lab04-public-web
docker inspect lab04-public-web --format '{{json .NetworkSettings.Ports}}'
```

Đây là thông tin port mapping, **khác** với `docker network inspect lab04-app` (cấu hình và endpoints mạng). Để dọn ví dụ phụ khi đã tạo thành công:

```bash
docker rm -f lab04-public-web
```

Chỉ dọn container tên trên nếu chắc chắn chính bạn đã tạo ở môi trường lab.

### 10.2. Mạng frontend/backend: ai thực sự chia sẻ mạng?

Thiết kế thường gặp:

```mermaid
flowchart LR
    HOST["Host / reverse proxy ingress"] --> FRONT["frontend network"]
    FRONT --> P["proxy"]
    FRONT --> A["api"]
    A --> BACK["backend network"]
    BACK --> DB["database"]
    OTHER["worker khác chỉ ở frontend"] -. "Không có endpoint trực tiếp<br/>trên backend" .-> DB
```

Docker không tự cho container chỉ nằm trên `frontend` phân giải tên của container chỉ nằm trên `backend` qua embedded DNS của mạng kia. Tuy nhiên, nếu có published port, proxy layer, host routing, privileged access, hoặc container nối hai mạng chuyển tiếp lưu lượng, đường đi thực tế có thể khác. Vì thế cần kiểm tra cả **network membership lẫn mọi đường truy cập khác**.

### 10.3. Mạng `--internal` không phải firewall tổng quát

```bash
# Chỉ ví dụ cú pháp; không cần thực hiện trong bài lab chính.
docker network create --driver bridge --internal lab04-internal
docker network inspect lab04-internal \
  --format 'Internal={{.Internal}}'
```

Một network internal theo cơ chế của Docker giúp cô lập phần kết nối với mạng bên ngoài, nhưng nếu container tham gia **nhiều network**, đường egress qua network khác vẫn có thể tồn tại. Nó không tự kiểm tra ứng dụng hoặc chặn việc lộ secret trong log/image. Không dùng `--internal` thay cho quy tắc firewall/egress network policy của hạ tầng.

Không khẳng định đã “ngắt Internet hoàn toàn” chỉ vì `.Internal=true` trong inspect: cần thử kết nối thực tế từ đúng container và xem routing/firewall có những endpoint nào khác.

### 10.4. Quyền điều khiển Docker Engine rất nhạy cảm

Người có quyền dùng Docker socket trên **rootful daemon** thường có khả năng tạo container với nhiều quyền đặc biệt, truy cập host data và đổi network/port mapping. Không cấp quyền Docker API cho một ứng dụng không tin cậy chỉ để nó tạo mạng theo ý muốn. Trong CI/CD, dùng service account/daemon tách biệt, hạn chế endpoint và không cho người dùng tùy ý chạy `docker network prune` trên shared host.

### 10.5. IP không phải danh tính nghiệp vụ

Khi `docker network inspect` hiển thị IP, ta chỉ biết trạng thái endpoint hiện tại. IP có thể được tái sử dụng sau khi container bị xóa, và một tên network/service không đủ để xác minh đối tác thực sự của kết nối nhạy cảm.

Với truy cập giữa các dịch vụ quan trọng, kết hợp network segmentation với **xác thực ứng dụng, TLS/mTLS khi phù hợp, quản lý secrets, kiểm soát quyền và audit**. Đừng dùng kết luận “cùng Docker network nên an toàn” để bỏ xác thực API/database.

## 11. Chẩn đoán sự cố thường gặp

| Hiện tượng / thông báo | Nguyên nhân khả dĩ | Bước kiểm tra phù hợp |
| --- | --- | --- |
| `network ... not found` khi `docker run --network ...` | Tên network sai, chưa tạo, đang dùng daemon khác | `docker context show`, `docker network ls`, `docker network inspect <name>` |
| `network with name ... already exists` | Tên đã được dùng trên daemon, có thể thuộc lab trước hoặc người khác | Inspect ID/labels/containers; không xóa bừa |
| `pool overlaps with other one on this address space` | Dải `--subnet` chồng lấn với network do Docker/IPAM quản lý | Xem `.IPAM.Config` các mạng, đổi kế hoạch IPAM |
| VPN mất đường đi sau khi tạo bridge | Docker network CIDR xung đột route/VPN hoặc policy firewall | Kiểm tra host routes/VPN, tránh hard-code subnet không khảo sát |
| `driver not found` / không hỗ trợ `overlay` | Driver/plugin thiếu hoặc chưa bật Swarm khi driver yêu cầu | `docker info`, `network ls`, xác minh chế độ Swarm/driver |
| `cannot connect to network` với container | Container không tồn tại, driver không hỗ trợ hoặc endpoint xung đột | `docker ps -a`, `docker network inspect`, `docker inspect` |
| `network has active endpoints` khi xóa | Container vẫn còn attached, kể cả container đã dừng | Inspect `.Containers`, xử lý lifecycle của chính resource đó |
| `nslookup: can't resolve ...` | Hai container không cùng user-defined network, sai tên hoặc DNS config | `docker inspect ... .NetworkSettings.Networks`, `network inspect` |
| Tên resolve được nhưng request `connection refused` | Port sai hoặc tiến trình không lắng nghe đúng interface | Kiểm tra logs, container process, listener `0.0.0.0` |
| Request timeout trong khi endpoint tồn tại | Firewall, route, policy, app treo hoặc network sai | DNS/IP/port check theo từng lớp; không chỉ `ping` |
| `localhost` từ API không tới DB | `127.0.0.1` trỏ về chính network namespace API | Dùng DNS/service name của DB và port container |
| `docker network ls` có mạng nhưng inspect `Containers: {}` | Chưa có endpoint đang được Docker ghi nhận | Kiểm tra `docker ps -a` và network attachment |
| Client thấy IP nhưng host không truy cập `localhost:80` | Không publish port ra host hoặc bind địa chỉ khác | `docker port`, `.NetworkSettings.Ports`, `-p` và firewall |
| Compose service không nhận được tên service khác | Khác network/Compose project, alias sai hoặc container chưa sẵn sàng | `docker compose config`, `ps`, `network inspect` |
| Container có hai network nhưng traffic ra sai interface | Route/default gateway selection hoặc network priority | Kiểm tra network endpoints, routes, gateway settings |
| Kết nối sau khi recreate không ổn định | IP thay, DNS cache, endpoint cũ hoặc startup timing | Dùng service name, reconnect/backoff/healthchecks |
| `bridge` network lỗi nhưng `host` chạy được | Khác biệt NAT/firewall, bind address, route, MTU | Điều tra bridge config thay vì chuyển production sang host mode |
| Docker Desktop khác Linux native | VM/file-sharing/network forwarding, host reachability khác | Xác định OS/context/Engine trước khi kết luận |

### 11.1. `docker network inspect` là bước đầu, không phải bước cuối

```bash
# Xác nhận daemon.
docker context show
docker version

# Liệt kê và inspect network.
docker network ls
docker network inspect <network-name>

# Xác nhận network attachments, port mappings và trạng thái container.
docker ps -a
docker inspect <container-id> \
  --format '{{json .NetworkSettings.Networks}}'
docker inspect <container-id> \
  --format '{{json .NetworkSettings.Ports}}'

# Xem logs khi ứng dụng chưa lắng nghe.
docker logs --tail 100 <container-id>
```

`<network-name>`/`<container-id>` là placeholder; thay bằng giá trị thực. Các thông tin có thể chứa IP và tên dịch vụ nội bộ; không đăng log/JSON inspect chứa dữ liệu nhạy cảm lên trang công khai nếu không được phép.

### 11.2. Dùng request từ đúng namespace

Để kiểm tra liên lạc giữa `client` và `web`, chạy công cụ mạng **bên trong client** (hoặc container debug tham gia cùng network), không chỉ từ host:

```bash
# Khi lab04-client và lab04-web đang chạy và cùng lab04-app:
docker exec lab04-client nslookup lab04-web
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

Kiểm tra từ host tới `localhost:8080` là kiểm tra **published port**, không thay thế kiểm tra đường client-to-web nội bộ. `ping` chỉ cho biết một số traffic ICMP có thể đi qua, không chứng minh ứng dụng TCP/HTTP hoạt động; trên các môi trường hạn chế ICMP, ping còn có thể thất bại khi TCP vẫn tốt.

### 11.3. Quy trình tìm nguyên nhân

```mermaid
flowchart TD
    A["Container A không truy cập được B"] --> B["Xác nhận context/daemon và tên container"]
    B --> C["docker network ls + inspect"]
    C --> D{"A và B có chung<br/>network phù hợp?"}
    D -- "Không" --> E["Sửa --network, connect<br/>hoặc Compose networks"]
    D -- "Có" --> F{"DNS tên B<br/>resolve được?"}
    F -- "Không" --> G["Kiểm tra user-defined bridge,<br/>alias, container health, DNS"]
    F -- "Có" --> H{"Port của B đang<br/>lắng nghe và chấp nhận?"}
    H -- "Không" --> I["Logs/app bind address,<br/>port, startup readiness"]
    H -- "Có" --> J["Kiểm tra firewall, routes,<br/>policies, proxy, app auth"]
    E --> K["Thử HTTP/TCP từ namespace A"]
    G --> K
    I --> K
    J --> K
```

Không xử lý `Connection refused` bằng cách xóa network ngay. Một tiến trình chỉ bind `127.0.0.1` bên trong **container B** sẽ không nghe trên container IP mà A đang dùng, dù cả hai đã cùng một network. Cần chỉnh cấu hình listener của ứng dụng rồi triển khai lại, không chỉ thay đổi network.

## 12. Quy trình vận hành lặp lại được

Đối với một ứng dụng trên một Docker daemon Linux, có thể dùng chuỗi kiểm tra:

1. **Xác nhận đúng daemon:** `docker context show` và `docker version`.
2. **Liệt kê:** `docker network ls` và lọc network đang quan tâm.
3. **Tạo khi cần:** `docker network create --driver bridge --label ... <name>`; chỉ dùng subnet custom khi đã khảo sát IPAM.
4. **Kiểm tra cấu hình:** `docker network inspect` đọc driver, scope, IPAM, internal, labels.
5. **Gắn container:** qua `docker run --network`, `docker network connect` hoặc khai báo trong Compose.
6. **Kiểm tra endpoint:** network inspect và container inspect đối chiếu tên, mạng, IP/aliases.
7. **Kiểm tra kết nối thật:** DNS + ứng dụng TCP/HTTP từ đúng container nguồn.
8. **Ghi nhận bảo mật:** có publish port nào, network nào chứa dữ liệu nhạy cảm, có multi-network attachment nào?
9. **Dọn theo owner:** chỉ `docker network rm` những network đã xác minh không còn sử dụng; tránh prune mù quáng.

Với hệ thống có CI/CD, cấu hình network nên nằm trong **Compose hoặc công cụ điều phối** được quản lý phiên bản, thay vì các lệnh `connect` thủ công không được tái lập. `docker network inspect` đóng vai trò bằng chứng hiện trạng sau triển khai.

## 13. Bài tập vận dụng và câu hỏi tự kiểm tra

### Bài tập A — Dự đoán output `docker network inspect`

Giả sử thực hiện:

```bash
docker network create --driver bridge practice-net
docker run -d --name frontend --network practice-net nginx:alpine
docker run -d --name debug-client --network practice-net \
  busybox:1.36 sh -c 'sleep 3600'
```

Đây là bài tập trên **daemon thử nghiệm**, chỉ dùng tên trên khi chúng chưa tồn tại. Hãy trả lời:

1. `docker network ls --filter name=practice-net` trả về thông tin nào?
2. Trong `docker network inspect practice-net`, `Driver` và `Scope` dự kiến là gì trên Linux Engine?
3. `.Containers` dự kiến có mấy endpoints?
4. `debug-client` có cần `-p 8080:80` mới gọi được `frontend:80` không?
5. Khi `frontend` bị xóa và tạo lại, có nên giữ IP cũ trong cấu hình client không?

**Gợi ý:** Driver thường là `bridge`, scope `local`, có hai endpoints khi hai container còn attached; client có thể gọi qua tên trên mạng chung mà không cần host port mapping. Dùng tên/alias thay IP động. Dọn các container/networks của bài này riêng khi hoàn thành.

### Bài tập B — Phân biệt `bridge` mặc định với user-defined bridge

Một học viên chạy hai container không truyền `--network` rồi cố gọi nhau bằng `http://name:8080` nhưng thất bại. Sau khi tạo user-defined bridge và cho hai container tham gia, việc tra tên hoạt động.

Hãy giải thích tính năng service discovery của **user-defined bridge** và vì sao không nên khắc phục bằng cách tra IP thủ công rồi hard-code. Cần kiểm chứng bước nào để không nhầm lỗi DNS với ứng dụng chưa mở port?

### Bài tập C — Chọn subnet theo mạng thực tế

Đội A đề xuất:

```bash
docker network create --driver bridge \
  --subnet 10.10.0.0/16 \
  --gateway 10.10.0.1 \
  billing-net
```

Nhưng VPN công ty cũng đang dùng `10.10.0.0/16`. Hãy mô tả rủi ro route/subnet overlap, cách kiểm tra các subnet Docker đã cấp bằng `docker network inspect`, và vì sao trong nhiều tình huống nên để Docker IPAM tự chọn subnet thay vì tùy tiện đặt dải cố định. Không thực thi lệnh tạo mạng này trên host đang dùng VPN tương ứng.

### Bài tập D — Một container tham gia nhiều mạng

Mạng `frontend` có `proxy` và `api`; mạng `backend` có `api` và `db`. `proxy` và `db` không cùng network. Hãy lập bảng khả năng phân giải tên/giao tiếp nội bộ trực tiếp của ba cặp `proxy→api`, `api→db`, `proxy→db`, rồi phân tích vì sao **`api` là điểm nối tin cậy quan trọng**.

Sau đó, giải thích điều gì thay đổi khi admin dùng `docker network connect backend proxy`: quyền truy cập tiềm năng được mở rộng ra sao, và vì sao thay đổi thủ công ngoài Compose có thể làm drift khi recreate.

### Bài tập E — Network tồn tại nhưng không gọi được ứng dụng

Học viên ghi nhận:

```text
docker network inspect demo-net:
  Driver: bridge
  Containers: api và db đều có endpoint

docker exec api getent hosts db:
  trả được IP của db

Request tới db:5432:
  Connection refused
```

Hãy giải thích vì sao **DNS hoạt động không chứng minh TCP listener đang hoạt động**. Nêu cách kiểm tra logs/process/readiness của database, port đúng và việc database chỉ bind `127.0.0.1` bên trong container `db`. Đừng xóa mạng hoặc chuyển sang `network_mode: host` khi chưa xác định listener.

### Bài tập F — Compose external network

Compose có:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: team-shared-net
```

Hãy dự đoán kết quả khi `team-shared-net` **không tồn tại** trên Docker daemon đang được chọn; giải thích vì sao Compose không tự tạo mạng external, và nêu lệnh để xác minh trước (`docker context show`, `docker network ls`, `docker network inspect team-shared-net`).

### Bài tập G — Bảo mật và port publishing

Cho hai câu lệnh:

```bash
# Chỉ minh họa; không chạy đồng thời trên cùng một host port.
docker run -d --network app-net -p 8080:80 nginx:alpine
docker run -d --network app-net -p 127.0.0.1:8080:80 nginx:alpine
```

Đâu là sự khác biệt về **địa chỉ host bind**? Tại sao vẫn cần kiểm tra firewall, phiên bản Engine và network exposure thực tế? Vì sao các container cùng `app-net` vẫn có thể giao tiếp bằng port 80 nội bộ dù không publish host port?

### Bảng tự đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Hiểu network object | Phân biệt network, endpoint, container IP và port publishing |
| Thành thạo `create` | Tạo user-defined bridge có tên/label hợp lý |
| Thành thạo `ls` | Lọc theo tên/driver/label, biết `ls` không hiện chi tiết IPAM |
| Thành thạo `inspect` | Đọc driver, scope, IPAM, internal, endpoint/container list |
| Hiểu DNS | Hai container trong cùng user-defined bridge gọi nhau qua tên |
| Hiểu isolation | Biết network riêng/multi-network attachments và giới hạn của phân đoạn mạng |
| Biết `connect`/`disconnect` | Chứng minh thay đổi membership và kết nối |
| Hiểu Compose | Dùng service name, project network, external network |
| Biết xử lý lỗi | Phân biệt DNS, listener, wrong network, port publishing, IPAM conflict |
| Thực hành an toàn | Không xóa mạng đang dùng hoặc dùng prune tùy tiện |

## 14. Kết luận

`docker network create` tạo một network object có driver, IPAM và các lựa chọn về phạm vi kết nối. `docker network ls` cho phép kiểm kê các mạng trên Docker daemon được chọn. `docker network inspect` là nguồn bằng chứng quan trọng để biết mạng nào đang tồn tại, subnet/gateway nào được sử dụng, những container nào đang gắn endpoint và mạng đã được cấu hình internal/attachable hay chưa.

Tuy nhiên, network metadata **không bảo đảm ứng dụng hoạt động**. Khi API không kết nối được DB, hãy kiểm tra theo thứ tự **đúng Docker context → network membership → DNS → port/listener → firewall/policy → ứng dụng**. Trong user-defined bridge, ưu tiên tên container hoặc tên service của Compose, không hard-code IP; và đừng nhầm cổng nội bộ với published host port.

Trong triển khai thực tế, dùng Docker Compose hoặc công cụ điều phối để lưu cấu hình network có phiên bản, kết hợp phân đoạn mạng với xác thực ứng dụng và nguyên tắc ít đặc quyền. Khi dọn tài nguyên, chỉ xóa network đã xác định là của bài lab/dự án, không dùng `docker network prune` như thao tác mặc định.

## Tài liệu tham khảo

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): các loại network, containers, Docker DNS, host exposure và driver.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): default bridge, user-defined bridge, DNS và isolation.
- [Docker Docs — `docker network create`](https://docs.docker.com/reference/cli/docker/network/create/): `--driver`, `--subnet`, `--gateway`, `--internal`, labels và options.
- [Docker Docs — `docker network ls`](https://docs.docker.com/reference/cli/docker/network/ls/): danh sách network, filters và `--format`.
- [Docker Docs — `docker network inspect`](https://docs.docker.com/reference/cli/docker/network/inspect/): metadata mạng, IPAM và endpoints.
- [Docker Docs — `docker network connect`](https://docs.docker.com/reference/cli/docker/network/connect/) và [`docker network disconnect`](https://docs.docker.com/reference/cli/docker/network/disconnect/): thay đổi membership.
- [Docker Docs — `docker network rm`](https://docs.docker.com/reference/cli/docker/network/rm/) và [`docker network prune`](https://docs.docker.com/reference/cli/docker/network/prune/): cleanup và phạm vi tác động.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): khác biệt giữa port nội bộ và host mapping.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): DNS tên service, project networks và recreate.
- [Docker Docs — Compose networks reference](https://docs.docker.com/reference/compose-file/networks/): topology, driver, internal, external, name.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): xác định Docker daemon local/remote.
- [Docker Docs — Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): Swarm multi-host networking và điều kiện triển khai.
