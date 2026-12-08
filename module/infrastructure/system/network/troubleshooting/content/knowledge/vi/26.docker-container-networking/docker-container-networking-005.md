# Kiểm tra bridge, veth và đường ra ngoài qua máy chủ

Một container gọi `https://api.demo.example/health` liên tục timeout, trong khi cùng lệnh chạy trên Linux host thành công. Người xử lý nhìn thấy interface `docker0` đang `UP` nên cho rằng bridge tốt, rồi thử khởi động lại Docker. Nhưng container có thể nằm trên **user-defined bridge khác `docker0`**, default route trong container sai, host không forward gói, firewall chặn ở `FORWARD`, NAT/MASQUERADE không được áp dụng, DNS của container lỗi, hoặc server trả response nhưng chiều về bị mất. Chỉ riêng trạng thái `docker0 UP` không loại trừ tình huống nào.

Bài thuộc chương **Docker và container**, mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình từ triệu chứng và phạm vi ảnh hưởng đến **network namespace, Linux bridge, cặp veth, IP/routing, forwarding, firewall/NAT/conntrack, DNS, TCP/TLS/HTTP**, dùng công cụ đo và packet/log để khoanh vùng điểm nghẽn **thay vì sửa cấu hình theo phỏng đoán**.

> **Phạm vi mặc định:** các sơ đồ và lệnh chính mô tả **Docker Engine rootful trên Linux** sử dụng bridge driver thông thường. Docker Desktop, rootless Docker, `network_mode: host`, `none`, macvlan/ipvlan, overlay và plugin mạng có **đường đi khác**; kiểm loại network trước khi áp dụng các bước của bridge. `172.18.0.0/16`, `192.0.2.10`, `198.51.100.20` và tên `api.demo.example` chỉ là ví dụ, không phải giá trị từ máy của bạn. Chỉ quan sát container/host do bạn được quyền quản trị. Không chạy thao tác thay đổi network, flush firewall hoặc capture payload bí mật để “thử nhanh” trên production.

## 1. Kết quả học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt Docker **bridge network**, Linux **bridge device**, cặp **veth**, network namespace và **host uplink**.
2. Xác định container dùng network mode nào, gắn vào network nào, có IP/gateway/DNS nào và đi qua veth/bridge nào mà **không đoán tên `docker0`**.
3. Vẽ được đường đi container→bridge→host routing→forwarding/firewall→SNAT/physical uplink→remote, cũng như chiều phản hồi.
4. Kiểm tra L2: trạng thái veth, peer ifindex/iflink, bridge membership, ARP/IPv6 Neighbor Discovery và forwarding database (FDB).
5. Kiểm tra L3: default route, source address, host route, IP forwarding, policy routing/VRF, NAT MASQUERADE, conntrack và firewall `FORWARD`.
6. Phân biệt **container egress**, **host-originated traffic**, **container-to-container**, **ingress port publishing** và **DNS name resolution**.
7. Dùng `docker inspect`, `docker network inspect`, `ip`, `bridge`, `ss`, `nft`/`iptables`, `conntrack`, `tcpdump`/Wireshark và ứng dụng test với phạm vi chỉ đọc/giới hạn.
8. Khoanh gói bị dừng tại container, veth, bridge, host, uplink, remote hoặc **chiều return** bằng capture/counters ở nhiều điểm, không kết luận từ một `ping` hoặc một rule hit.
9. Nhận diện các ngoại lệ về rootless/Desktop/host/overlay, dual-stack IPv6, DNS, PMTU, published ports và xung đột chính sách firewall.
10. Lập báo cáo hiện trạng, bằng chứng, giới hạn, hướng xử lý và phép xác minh sau thay đổi được phê duyệt.

## 2. Mô hình tư duy: các lớp và điểm quan sát

| Thành phần | Vai trò trong Docker bridge rootful Linux | Không tự chứng minh |
| --- | --- | --- |
| **Network namespace container** | Có interfaces, addresses, routes, sockets và đôi khi firewall view riêng | Mọi traffic thật đã ra physical host NIC |
| **`eth0` trong container** | Đầu trong namespace của cặp veth (tên có thể khác) | Luôn nối vào `docker0` |
| **veth peer phía host** | Đầu nối vào Linux bridge, vận chuyển Ethernet frames qua cặp veth | Network bên ngoài Internet hoạt động |
| **Linux bridge `docker0` hoặc `br-*`** | L2 switching giữa các bridge ports/container và host L3 interface | Host `FORWARD`/NAT cho egress đã đúng |
| **Bridge gateway IP** | Địa chỉ host ở subnet container, thường là next hop của container | Gateway có route trả lời đến remote |
| **Host routing/forwarding** | Định tuyến từ bridge tới WAN/và ngược lại | Firewall/NAT cho phép mọi traffic |
| **Netfilter/nftables/iptables** | Policy forward, DNAT/SNAT/MASQUERADE theo cấu hình/backend | Một allow counter đảm bảo HTTP success |
| **Conntrack** | State giúp NAT/return traffic trong nhiều cấu hình | Có state nghĩa response đã tới app |
| **Host uplink** | Interface vật lý, VPN, bond, VLAN hoặc vNIC đưa gói ra ngoài | Remote service và DNS/TLS/HTTP tốt |
| **Remote endpoint/proxy** | Nhận gói, xử lý/forward hoặc trả response | IP/TCP ACK đồng nghĩa nghiệp vụ thành công |

**Phân biệt:** container có thể có `eth0` và IP hợp lệ, bridge có link `UP`, nhưng vẫn không có Internet vì IP forwarding off, firewall chặn, NAT không hợp lệ, return route thiếu hoặc TLS/HTTP lỗi. Chẩn đoán cần kiểm **theo lớp và theo chiều**.

## 3. Topology tham chiếu: egress qua Linux host

Giả định user-defined bridge có subnet `172.18.0.0/16`, gateway `172.18.0.1`, container A `172.18.0.2`. Host Linux có WAN NIC `ens192` với IP minh họa `192.0.2.10`. Remote test endpoint `198.51.100.20:443`.

```mermaid
flowchart LR
    subgraph CN["Container network namespace"]
        APP["App TCP/443 request"]
        CE["eth0: 172.18.0.2/16<br/>default via 172.18.0.1"]
        APP --> CE
    end
    CE <--> VH["vethXYZ (host peer)"]
    VH <--> BR["Linux bridge br-...<br/>gateway 172.18.0.1"]
    BR --> F["Host IP routing<br/>FORWARD policy + conntrack"]
    F --> NAT["SNAT/MASQUERADE (if configured)"]
    NAT --> WAN["Host uplink ens192<br/>192.0.2.10"]
    WAN <--> REM["Remote 198.51.100.20:443"]
```

**Thứ tự khái niệm:** container định tuyến packet đến địa chỉ gateway, phân giải MAC gateway qua ARP/ND, phát Ethernet frame qua veth; bridge đưa frame đến host L3 stack; host quyết định route egress, áp dụng forwarding/firewall/conntrack và thông thường SNAT theo Docker bridge policy, rồi gửi qua uplink. Packet reply phải đi về host, qua reverse NAT/stateful forwarding và bridge/veth tới container.

**Chú ý:** sơ đồ là mô hình logic, không mô tả thứ tự mọi netfilter hook, XDP, TC/eBPF hoặc Docker backend trên mọi phiên bản. **Linux bridge switch ở L2**, còn host **route/NAT ở L3/L4**; hai vai trò không phải một thao tác.

### 3.1. IP và MAC trên hai đoạn

```text
Container:
  eth0 IP 172.18.0.2/16
  default via 172.18.0.1 dev eth0

Host:
  bridge br-<id> IP 172.18.0.1/16
  physical uplink ens192 IP 192.0.2.10/24
  default route via upstream router on ens192

Before SNAT (container→host bridge):
  IP src 172.18.0.2:51422, dst 198.51.100.20:443
After SNAT (host WAN, when MASQUERADE applies):
  IP src 192.0.2.10:<translated-port>, dst 198.51.100.20:443

Reply WAN:
  IP src 198.51.100.20:443, dst 192.0.2.10:<translated-port>
Reply after reverse NAT:
  IP src 198.51.100.20:443, dst 172.18.0.2:51422
```

Port nguồn **có thể được giữ hoặc dịch** tùy NAT collision/policy; không khẳng định PAT luôn đổi port. Packet trên veth/bridge và WAN có thể có IP source khác do SNAT, nhưng phải khớp tuple/conntrack/timestamps và TCP SEQ/ACK; nếu có TCP proxy, sequence spaces lại khác.

## 4. Trước tiên xác định đúng network mode

Không nên bắt đầu bằng `docker0`. Docker hỗ trợ nhiều cách nối mạng; cùng lỗi “container không ra ngoài” nhưng ranh giới khác nhau.

| Network mode | Đường đi điển hình | Có dùng bridge/veth như sơ đồ không? |
| --- | --- | --- |
| **Default bridge** | Rootful Docker Linux, thường `docker0` | Thường có veth→`docker0`, kiểm thực tế |
| **User-defined bridge** | Mỗi network có bridge riêng, thường tên `br-...` | Thường có veth→bridge tương ứng |
| **host** | Container chia sẻ host networking stack | **Không có** isolated container eth0→Docker bridge như sơ đồ |
| **none** | Container thường chỉ có loopback | Không có đường ra mặc định |
| **container:<id>** | Dùng chung network namespace với container khác | Xem namespace của container được chia sẻ |
| **macvlan/ipvlan** | Container nối L2/L3 theo driver đó | Không theo mẫu Docker bridge/veth thông thường |
| **overlay / swarm** | VXLAN/overlay, distributed dataplane | Có thêm encapsulation/peers, không chỉ một bridge |
| **rootless Docker** | User-space network stack như slirp4netns/pasta tùy setup | Không tự có `docker0` ở host root namespace |
| **Docker Desktop** | Docker Engine có thể chạy trong VM | Host Linux “thật” có thể nằm trong VM, không ở OS desktop |

### 4.1. Lệnh xác định mode an toàn

```bash
# Chỉ xem một container được cấp quyền; thay <container> bằng name/ID thật.
docker inspect --format \
  'name={{.Name}} running={{.State.Running}} pid={{.State.Pid}} network_mode={{.HostConfig.NetworkMode}}' \
  <container>

# Xem các network attachment/IP/gateway của đúng container.
docker inspect --format '{{json .NetworkSettings.Networks}}' <container>

# Xem network objects với danh sách tên/driver.
docker network ls
```

`docker inspect` có thể in metadata nhạy cảm; **không in nguyên container configuration bao gồm environment variables** lên ticket hoặc kênh công khai. Các lệnh đọc Docker API có thể yêu cầu quyền vào Docker daemon socket, quyền này rất nhạy cảm; không cấp quyền nhóm `docker` cho người khác chỉ để đọc một lần.

### 4.2. Docker API endpoint có thể không phải host bạn đang đứng

```bash
# Chỉ đọc local Docker context; chú ý đang trỏ remote daemon hay Desktop?
docker context show
docker context ls
docker info --format 'OperatingSystem={{.OperatingSystem}} OSType={{.OSType}}'
```

Nếu CLI đang trỏ **Docker context remote**, `ip link` trong shell local có thể thuộc máy khác với host chạy containers. Nếu Docker Desktop, Linux bridge/veth nằm bên trong VM; mở `ip link` trên macOS/Windows không nhìn thấy bridge đó như Linux rootful host. Luôn xác nhận host/daemon identity trước khi so counters.

## 5. Preflight quan sát: không chạm cấu hình

Ghi một “evidence envelope” trước khi thử:

```text
Incident ID / UTC time / timezone:
Client host + Docker daemon context/OS:
Container name/ID (redacted in shared ticket), running state/PID:
Docker network mode, network ID, bridge driver/options:
Container namespace (inode), eth interface, IP/IPv6/gateway:
Host bridge name/IP/ifindex, veth peer mapping:
Host uplink IP/interface/VRF, route to destination:
DNS server/resolv.conf effective (secrets redacted):
Host IP forwarding and relevant firewall/NAT backend:
Counter epoch/boot ID, capturing interface, dropped capture packets:
Target protocol/host/IP:port + test window + permissions:
```

**Không thực hiện ngay:** `docker network rm`, `docker network disconnect/connect`, `docker restart`, `ip link set down`, `sysctl -w net.ipv4.ip_forward=1`, `iptables -F`, `nft flush ruleset`, `conntrack -F` hoặc tự đổi DNS/MTU. Các lệnh này có thể ảnh hưởng nhiều containers, xóa trạng thái NAT/established connections và làm mất chứng cứ cần điều tra.

## 6. Xác định network và bridge tương ứng

### 6.1. Đọc Docker network object

```bash
# Giả định container được gắn network user-defined tên 'app_net'.
docker network inspect app_net

# In ít trường nếu bản Docker CLI hỗ trợ Go template:
docker network inspect --format \
  'name={{.Name}} id={{.Id}} driver={{.Driver}} scope={{.Scope}} internal={{.Internal}} options={{json .Options}}' \
  app_net
```

Các trường cần đọc: `Driver` có phải `bridge`, `IPAM.Config` có `Subnet`/`Gateway` nào, `Internal`, `Options` như bridge name/NAT, containers attached và các endpoints. `Internal=true` có thể cố ý cô lập network khỏi external routing (chi tiết phụ thuộc Docker/network implementation); **không gọi không ra Internet là lỗi** khi thiết kế cố ý tách external connectivity.

### 6.2. Tên bridge có thể được đặt bằng option

- Default bridge trên Docker Engine rootful Linux thường tên `docker0`.
- Một user-defined network bridge thường tạo bridge tên `br-<network-id-prefix>`, nhưng có thể được đặt tên khác qua driver option (ví dụ `com.docker.network.bridge.name`).
- **Không suy** mọi bridge bắt đầu `br-` là của Docker, cũng không suy bridge có tên `docker0` luôn đang mang container được hỏi.
- Nếu Docker networking được quản trị bởi plugin/CNI khác hoặc rootless, không áp quy tắc tên trên.

### 6.3. Đối chiếu với Linux bridge thật

```bash
# Trên đúng Linux host của Docker daemon, chỉ đọc.
ip -br link
ip -d link show type bridge
ip -j addr show

# Danh sách các port đang gắn vào Linux bridge
bridge link show

# Với tên bridge đã xác nhận, ví dụ br-app:
ip -d link show dev br-app
ip -4 addr show dev br-app
```

`br-app` chỉ là tên ví dụ: thay bằng bridge thực từ `docker network inspect` hoặc host config. Trạng thái bridge `UP` không xác nhận attached veth port đúng, container route đúng hoặc host forwarding/NAT hoạt động.

## 7. Cặp veth: hai đầu ở hai network namespaces

**veth** là một cặp interfaces ảo kết nối trực tiếp: packet gửi qua đầu A sẽ được nhìn từ đầu B. Trong Docker bridge rootful phổ biến, một đầu thường tên `eth0` trong container netns, đầu còn lại tên `veth...` trong host namespace và gắn làm port của bridge.

```mermaid
flowchart LR
    subgraph CONT["Container netns"]
        E["eth0<br/>ifindex 5<br/>iflink 27"]
    end
    E <-- "veth pair" --> V["host vethXYZ<br/>ifindex 27<br/>master br-app"]
    V <--> B["br-app<br/>172.18.0.1/16"]
```

`ifindex 5/iflink 27` chỉ là **ví dụ**, không phải ID cố định. Trong Linux, `ifindex` là định danh interface trong namespace, còn `iflink` của một veth thường tham chiếu **ifindex của peer ở namespace còn lại**. Nhiều công cụ hiển thị dạng `eth0@if27` hoặc `vethXYZ@if5`.

### 7.1. Xem phía container

```bash
# Chỉ chạy nếu container có 'ip' (minimal images có thể thiếu).
docker exec <container> ip -d link show
docker exec <container> ip -j addr show
docker exec <container> ip -4 route show
docker exec <container> ip -6 route show

# Xem peer link index từ sysfs nếu container có shell và đường dẫn:
docker exec <container> sh -c 'cat /sys/class/net/eth0/ifindex; cat /sys/class/net/eth0/iflink'
```

**Đây là các lệnh chỉ đọc network state**, nhưng `docker exec` mở một process trong container; có thể không được phép với production workload hoặc image thiếu shell/ip. Không cài `iproute2` vào container production chỉ để debug nếu change control chưa cho phép. Nếu container không có `ip`, dùng phương pháp đọc namespace từ host khi có quyền.

### 7.2. Xem phía host và ghép peer

```bash
ip -d link show
bridge link show

# Với host veth thật đã xác định:
ip -d link show dev vethXYZ
cat /sys/class/net/vethXYZ/ifindex
cat /sys/class/net/vethXYZ/iflink
```

Ghép **container eth0 iflink = host veth ifindex** trong cùng thời điểm; đối chiếu đầu ngược lại, namespace, bridge membership và container ID. Nếu container restart và netns/veth được tạo mới, mapping cũ không còn hợp lệ; ghi timestamp và không dùng ifindex như khóa vĩnh viễn.


## 8. Đọc network namespace từ host khi container thiếu công cụ

Container tối giản có thể không có `ip`, `ping`, `ss` hoặc shell. Không nên cài công cụ vào image đang chạy chỉ để điều tra. Nếu bạn **có quyền quản trị Linux host và đúng container**, có thể dùng host binary đọc **network namespace** của process container bằng `nsenter`.

### 8.1. Lấy PID đang chạy, xác thực identity

```bash
# Chỉ trên đúng Docker daemon/host; thay container thật.
docker inspect --format \
  'running={{.State.Running}} pid={{.State.Pid}} id={{.Id}}' \
  <container>

# Lấy PID làm biến nếu được phép, không chạy khi container stopped.
PID=$(docker inspect --format '{{.State.Pid}}' <container>)
printf 'PID=%s\n' "$PID"
```

**Điều kiện tiên quyết:** xác nhận container `Running=true` và PID là **số dương của container cần điều tra**. Tránh dùng PID=0 hoặc PID cũ sau restart. `docker inspect` trả PID trên host Docker daemon; nếu CLI trỏ Docker context remote, PID không chỉ tới process trên máy shell local.

### 8.2. Đọc netns không thay namespace của host

```bash
# Trên đúng Docker Engine Linux host với quyền đã phê duyệt.
# -n chỉ chuyển network namespace cho process được nsenter chạy.
sudo nsenter --target "$PID" --net ip -d link show
sudo nsenter --target "$PID" --net ip -j addr show
sudo nsenter --target "$PID" --net ip -4 route show table all
sudo nsenter --target "$PID" --net ip -6 route show table all
sudo nsenter --target "$PID" --net ip -4 rule show
sudo nsenter --target "$PID" --net ss -tan
```

`nsenter` **tạo một process chạy lệnh trong namespace**, không đổi mạng của PID/container đang chạy nếu lệnh chỉ đọc. Tuy nhiên lệnh ở trên vẫn cần quyền namespace và có thể không được policy cho phép; **không tự dùng `--privileged`, mở CAP_SYS_ADMIN hoặc host PID namespace** chỉ để quan sát. `nsenter --net` không tự chuyển **mount namespace**, nên `/etc/resolv.conf` đọc qua host mount có thể **không phải file resolver của container**; để xem file container, dùng lệnh read-only `docker exec <container> cat /etc/resolv.conf` nếu có và được phép, hoặc thu từ cấu hình/runtime được chủ sở hữu cung cấp.

### 8.3. Ghép iflink trong netns với host veth

Ví dụ:
 
```text
Inside container netns:
  5: eth0@if27: ... state UP ... link-netnsid 0
  /sys/class/net/eth0/ifindex = 5
  /sys/class/net/eth0/iflink  = 27

On host namespace:
  27: vethc01@if5: ... master br-app ... state UP

Linux bridge membership:
  vethc01 listed under br-app
```

Ở đây, **host ifindex 27** tương ứng peer của container `eth0`; `ifindex 5` trong container có thể trùng số ifindex của một interface khác trên host mà không mâu thuẫn vì namespaces độc lập. Đối chiếu thêm container ID/network attachment và timestamps để tránh nhầm khi veth được tạo/xóa nhanh.

## 9. Kiểm tra trạng thái L2: bridge port, MAC và FDB

Bridge là **L2 switch** trong kernel. Nó dùng thông tin MAC/port và Forwarding Database để chuyển Ethernet frames giữa veth ports hoặc đưa frame tới host stack qua bridge interface. **Không phải mọi gói từ container đi Internet đều được bridge “switch” tới physical NIC như một port:** trong topology thông thường, bridge gateway thuộc host, nên gói được đưa lên **host L3 routing** rồi mới ra WAN.

### 9.1. Lệnh quan sát

```bash
# Trên đúng Linux host:
ip -d link show type bridge
bridge link show
bridge fdb show

# Với bridge đã xác định từ inspect:
bridge fdb show br br-app

# MAC/MTU/operstate của bridge/veth:
ip -d link show dev br-app
ip -d link show dev vethc01
```

`bridge fdb show` hiển thị các MAC→port mappings, có thể gồm local/permanent/learned entries; **không thấy một MAC trong FDB ở một thời điểm không đồng nghĩa không có packet**: dynamic entries có aging, một số địa chỉ chưa được learned, bridge forwarding khác tùy flags, VLAN filtering hoặc offload. Xác minh MAC của container eth0, host veth và bridge, ARP/neigh trước khi quy lỗi.

### 9.2. Bridge membership quan trọng hơn tên interface

Cặp veth tồn tại nhưng host peer **không thuộc bridge mà container gateway đang dùng** có thể dẫn đến không ARP được gateway. Ngược lại một veth nằm đúng bridge nhưng link `DOWN`, STP/blocking hoặc VLAN filtering policy có thể làm frames không được forward. Lúc này kiểm:
 
- `master br-app` trên host veth; interface `UP`/carrier/operstate.
- Bridge link state, bridge port flags/learning, STP state nếu có bật.
- Bridge VLAN settings và PVID nếu Docker/host thực dùng VLAN filtering: `bridge vlan show`.
- MAC address source/destination, FDB và ARP/ND packets tại đúng veth/bridge.
- Host interface của gateway có IP trong subnet tương ứng.
 
Không bật promisc, tắt STP hoặc sửa bridge membership theo đoán; đó là **thay đổi có thể ảnh hưởng toàn network**.

## 10. ARP và Neighbor Discovery: đi được tới gateway chưa?

Để container `172.18.0.2` gửi packet ngoài subnet, nó thường cần gửi tới MAC của gateway `172.18.0.1` qua ARP (IPv4) hoặc Neighbor Discovery (IPv6). Nếu không phân giải được next-hop MAC, packet có thể không đi qua L2 dù route table có default route.

### 10.1. Đọc neighbor state

```bash
# Bên trong container, nếu có iproute2:
docker exec <container> ip -4 neigh show
docker exec <container> ip -6 neigh show

# Hoặc trong đúng container netns bằng host binary (có quyền):
sudo nsenter --target "$PID" --net ip -4 neigh show
sudo nsenter --target "$PID" --net ip -6 neigh show

# Host bridge neighbor entry (namespace host):
ip -4 neigh show dev br-app
ip -6 neigh show dev br-app
```

State `REACHABLE`/**STALE**/**DELAY**/**PROBE** và `INCOMPLETE` có ý nghĩa khác nhau; `STALE` **không tự là lỗi**, vì entry có thể hợp lệ nhưng chưa được xác nhận gần đây. `INCOMPLETE` kéo dài khi app gọi gateway gợi ý vấn đề neighbor resolution, cần xem ARP request/reply hoặc IPv6 NS/NA ở veth/bridge và gateway stack.

### 10.2. Không dùng ping làm bằng chứng duy nhất

```bash
# Ví dụ chỉ nếu gateway và quyền ICMP đã được xác nhận:
docker exec <container> ping -c 3 -W 1 172.18.0.1
```

Nếu ping gateway fail nhưng ARP/neigh resolved, có thể do gateway chặn ICMP Echo hoặc container image thiếu ping. Nếu ping gateway tốt, ta mới xác nhận **một phần container→host gateway reachability**, không xác nhận host NAT, WAN/Internet, DNS, TCP/443, TLS hoặc HTTP app.

## 11. Kiểm route và source IP trong container

### 11.1. Trạng thái cần đọc

```bash
# Container đã có iproute2; nếu không, dùng nsenter như mục 8.
docker exec <container> ip -4 addr show
docker exec <container> ip -4 route show
docker exec <container> ip -4 rule show
docker exec <container> ip -4 route get 198.51.100.20

# IPv6 nếu network thực sự bật và app dùng IPv6:
docker exec <container> ip -6 addr show
docker exec <container> ip -6 route show
docker exec <container> ip -6 route get 2001:db8::20
```

Một trạng thái tham khảo:
 
```text
172.18.0.2/16 dev eth0
172.18.0.0/16 dev eth0 proto kernel scope link src 172.18.0.2
default via 172.18.0.1 dev eth0
ip route get 198.51.100.20:
  198.51.100.20 via 172.18.0.1 dev eth0 src 172.18.0.2
```

**Đây là output minh họa**, không phải cam kết Docker luôn dùng subnet/gateway đó. `ip route get` mô phỏng quyết định route từ namespace với thông số được đưa vào, **không phát packet** và không khẳng định firewall/NAT/remote service hoạt động. Với nhiều networks attached, container có thể có hơn một route, metric và source IP; kiểm đúng source chọn cho destination thực thay vì chỉ nhìn IP của network đầu tiên.

### 11.2. Container không có default route

Nếu container thuộc network `--internal` hoặc `network_mode: none` theo thiết kế, **không có route ra Internet có thể hoàn toàn đúng**. Nếu một app được kỳ vọng cần egress, kiểm trước network mode/attachment/`Internal`, policy và owner. Không tự chạy `ip route add default ...` trong container production; route do Docker/network plugin quản lý có thể bị khôi phục sau restart và làm cấu hình lệch thiết kế.

## 12. Host L3 routing: gateway có biết đường ra ngoài không?

Một packet từ `172.18.0.2` tới `198.51.100.20` đến Linux host bridge gateway. Host phải có **route egress** (và trong cấu hình routed/no-NAT, đường về cũng phải biết subnet container).

### 12.1. Đọc route, policy rules và uplink

```bash
# Trên Linux host của Docker daemon:
ip -4 route show table all
ip -4 rule show
ip -6 route show table all
ip -6 rule show
ip -br addr
ip -d link show

# Route lookup minh họa; không gửi packet:
ip -4 route get 198.51.100.20
```

Lưu ý: `ip route get DEST` trên host tính **host-originated route** với bối cảnh mặc định. **Forwarded packet từ bridge** có thể chịu policy routing khác theo `iif`, source, fwmark, VRF. Nếu muốn mô phỏng ngữ cảnh forward, `ip route get` có tham số `from`/`iif` trong iproute2, nhưng nó vẫn chỉ là **lookup simulation**, không thay packet/conntrack/firewall evidence. Kiểm đúng router table/rule của host và routing domain.

### 12.2. IP forwarding là điều kiện cần, không đủ

```bash
# Read-only, host namespace:
sysctl net.ipv4.ip_forward
sysctl net.ipv6.conf.all.forwarding
```

Nếu Linux host được cấu hình route IPv4 giữa Docker bridge và WAN, `net.ipv4.ip_forward=1` thường cần thiết cho forwarding. Nhưng dù =1, firewall `FORWARD`/nftables/conntrack/NAT vẫn có thể ngăn packet. Nếu =0, cần xác minh **đúng namespace/backend/rootless path và chủ ý thiết kế** trước khi gọi lỗi. Không bật bằng `sysctl -w` tùy tiện; Docker hoặc nhà quản trị có thể quản lý flag theo policy.
 
**Quan trọng:** nếu network mode là `host` hoặc proxy chạy user-space, đường packet không theo mẫu bridge→host FORWARD. Không áp logic `ip_forward` của rootful bridge cho rootless slirp4netns chỉ vì container có TCP timeout.

## 13. Forwarding firewall: FORWARD khác INPUT

Packet từ container qua host tới remote **không giống packet gửi tới service của chính host**. Với rootful Linux bridge routed egress, thường phải xem **FORWARD hook** (và Docker-managed chains/nft rules), không chỉ `INPUT`. Packet tới published port từ bên ngoài có thể trải qua DNAT và forwarding tới container, còn host-originated request dùng đường khác.

| Loại gói | Hướng logic | Điều cần kiểm |
| --- | --- | --- |
| Host chạy `curl remote` | Local host OUTPUT→POSTROUTING→uplink | Host output policy, route, DNS/TLS |
| Container gọi remote | Container→bridge→host FORWARD→NAT→uplink | FORWARD policy, NAT/conntrack, route |
| Remote trả cho container | Uplink→conntrack reverse NAT→FORWARD→bridge→veth | State/return route/filter |
| Container gọi host gateway | Container→bridge→host local INPUT | Host listener/policy, không cùng đường Internet egress |
| Remote gọi published host port | Uplink→DNAT/proxy→container hoặc host listener | Published mapping, policy, DNAT, proxy |
| Container A gọi B cùng bridge | L2 bridge/veth, có thể qua bridge netfilter/policy | Bridge ports, endpoint isolation, L2/ACL |
 
### 13.1. Xem policy với backend thực đang dùng

```bash
# Chỉ đọc; quyền yêu cầu tùy host.
sudo -n nft -a list ruleset

# Nếu hệ thống sử dụng iptables compatibility backend:
sudo -n iptables -t filter -S
sudo -n iptables -t filter -L FORWARD -n -v -x
sudo -n iptables -t nat -S
```

Docker có thể sử dụng iptables backend hoặc nftables backend theo phiên bản/cấu hình; một số hosts dùng nftables qua iptables-nft và có policies ngoài Docker do admin/cloud/CNI thêm. **Không mặc định chain `DOCKER-USER` tồn tại trên mọi backend**. Với iptables Docker-managed deployments, `DOCKER-USER` thường là điểm dành cho chính sách do người quản trị đặt; với nftables backend/đường khác, phải đọc **hook priorities và ruleset thực**. **Một ACCEPT ở một chain không đảm bảo packet không bị drop ở chain/hook khác.**

### 13.2. Cẩn thận với chính sách host firewall managers

`ufw`, `firewalld`, nftables services và Docker có thể tương tác không như kỳ vọng nếu quản trị viên nhìn **chỉ một công cụ**. Các rules có thể được insert theo thứ tự, tùy network manager/runtime. Trước khi đề xuất allow rule, ghi:
 
- Policy/ruleset owner, backend và service đang quản lý.
- Chain/hook, priority, interface match, source/dest, conntrack state.
- Rule hit counters **trước/sau** phép thử, có đủ phân biệt flow không.
- Mức ảnh hưởng khi sửa rule và kế hoạch rollback.
 
Không chạy `iptables -P FORWARD ACCEPT`, `iptables -F`, `ufw disable`, `systemctl stop firewalld` hoặc `nft flush ruleset` để “kiểm chứng”; những thao tác này có thể mở network sai policy hoặc làm gián đoạn container khác.

## 14. NAT/SNAT/MASQUERADE: container đi ra với source IP nào?

Trong cấu hình bridge IPv4 rootful phổ biến, Docker có thể cấu hình **MASQUERADE/SNAT** để container private IP ra ngoài bằng IP của host uplink. Khi external network không biết route tới subnet container, SNAT tạo return path thông qua conntrack. Tuy nhiên Docker có các lựa chọn routing/gateway/NAT modes, `internal`, `enable_ip_masquerade` và external policies, nên **không thể giả định mọi bridge luôn SNAT**.

### 14.1. Kiểm Docker network options và NAT rules

```bash
# Docker network object, chứa driver/ipam/internal/options:
docker network inspect app_net

# Read-only, tùy backend:
sudo -n iptables -t nat -S
sudo -n nft -a list ruleset
```

Trong iptables NAT backend, ví dụ rules có thể match `-s 172.18.0.0/16 ! -o br-app -j MASQUERADE`, nhưng **không áp câu lệnh cụ thể này lên host** nếu chưa biết cấu hình. Một số networks ở chế độ routed/no-NAT dùng external route tới subnet container. Nếu bridge là internal network, việc không có MASQUERADE cho Internet có thể là **đúng thiết kế**.

### 14.2. Dấu hiệu SNAT đang diễn ra

| Điểm capture | Source IP mong đợi ở ví dụ SNAT | Lưu ý |
| --- | --- | --- |
| Container `eth0` outbound | `172.18.0.2` | Pre-NAT source |
| Host veth peer outbound | `172.18.0.2` | Tùy hook/capture position |
| Host bridge outbound | `172.18.0.2` | Bridge có thể nhìn 2 chiều/trùng frames |
| Host WAN NIC `ens192` outbound | `192.0.2.10` | Chỉ khi SNAT/MASQUERADE áp dụng |
| Remote server ingress | `192.0.2.10` (hoặc upstream NAT) | ISP/VPN/proxy có thể NAT tiếp |
 
Không dùng **source port nguyên vẹn** làm điều kiện duy nhất để match trước/sau NAT, vì PAT có thể đổi port khi collision. Ghép timestamp, destination, translated tuple/conntrack, TCP SEQ/ACK hoặc UDP application sequence. Nếu có transparent proxy/TCP termination, data stream mới không nhất thiết giữ SEQ.

## 15. Conntrack và chiều phản hồi

Nhiều NAT/forwarding configurations của Docker/Linux dùng **conntrack** để duy trì ánh xạ original/reply tuple và state. Một flow TCP ra WAN có thể có state để khi reply quay lại host, packet được **reverse NAT** tới container. Nhưng việc conntrack có entry **không đồng nghĩa** packet đã tới app hoặc TLS/HTTP thành công.

### 15.1. Read-only conntrack observation

```bash
# Chỉ khi CLI/permission có sẵn:
sudo -n conntrack -S

# Một flow cụ thể, lọc có mục đích nếu được cho phép:
sudo -n conntrack -L -p tcp --orig-src 172.18.0.2

# Read-only current usage (gauge):
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

`conntrack -L` có thể hiển thị IP/ports nội bộ của nhiều flows; **không xuất toàn bộ bảng ra ngoài**. CLI/flags phụ thuộc phiên bản và protocol family; kiểm đúng namespace/zone và user privileges. `nf_conntrack_count` là gauge, `max` là giới hạn; nhìn count thấp ở hai thời điểm **không loại trừ** bảng bị đầy giữa khoảng. `conntrack -S` có counters per-CPU/tổng hợp; so cùng epoch/time.

### 15.2. Trường hợp return path bị mất

Giả định pcap trên WAN thấy container-originated SYN đã SNAT thành `192.0.2.10:41000` và remote gửi SYN-ACK về source đó. Nếu WAN host ingress thấy SYN-ACK nhưng bridge/container không thấy:
 
1. Kiểm NAT original/reply tuples, conntrack state/zone/timeout.
2. Kiểm host `FORWARD`/nftables và reverse NAT mapping.
3. Kiểm reverse route tới bridge subnet.
4. Kiểm rp_filter/anti-spoofing hoặc firewall policy theo interface (nếu liên quan).
5. Kiểm capture point/filter, namespace, local route và packet drops.
 
**Đừng gọi remote server không phản hồi** khi đã có SYN-ACK ở host WAN; ranh giới nghi vấn lúc này là **WAN ingress→container ingress**. Không flush conntrack để thử: thao tác đó có thể ngắt hàng nghìn established connections.

## 16. DNS trong container: khác host, khác bridge

Một container có thể **truy cập IP remote tốt nhưng không phân giải hostname**. Docker xử lý DNS theo loại network và daemon/container configuration:
 
- Trong **user-defined networks**, Docker thường cấp **embedded DNS resolver `127.0.0.11`** trong container namespace để phân giải container names/services và forward queries theo thiết kế.
- Trên **default bridge**, container có thể nhận cấu hình resolver từ host/daemon theo cách khác; không mặc định có cùng service discovery DNS của user-defined bridge.
- Custom `--dns`, Compose `dns:` hoặc Docker daemon DNS policy có thể thay behavior; app có resolver riêng cũng có thể bypass OS.
- **`127.0.0.11` là loopback trong container network namespace**, không phải host DNS daemon đang lắng nghe trên `127.0.0.11`.
 
### 16.1. Đọc resolver thực trong container

```bash
# Chỉ nếu container có cat/shell; đừng in secrets.
docker exec <container> cat /etc/resolv.conf

# Trên một số images có getent / nslookup:
docker exec <container> getent ahosts api.demo.example

# So với host: host resolver có thể KHÁC namespace/path
resolvectl status
```

Khi container không có shell/`cat`, cần dùng host/runtime metadata hoặc instrumentation được quyền, **không mặc định /etc/resolv.conf của Linux host chính là nội dung container**. Với DNS failure:
 
1. Xác nhận actual hostname/endpoint app cần và lỗi `NXDOMAIN`/`SERVFAIL`/timeout.
2. Xem container DNS server configuration, network attachment, search domains.
3. Đo query/response tại resolver/socket với tool được phép, không gửi hàng loạt queries.
4. Kiểm Docker embedded resolver/daemon forwarding và đường host→upstream DNS nếu liên quan.
5. Nếu tên resolve ra IPv6 trước, kiểm IPv6 route/egress và fallback app; lỗi hostname đôi khi là **address family selection**.
 
**Test host `getent` thành công không chứng minh container DNS thành công**, vì resolver, namespace, search domains và source/route khác. **Test kết nối IP thành công không chứng minh DNS thành công**. Và ngay cả phân giải DNS thành công cũng chưa chứng minh TCP/TLS/HTTP end-to-end.

## 17. Dựng thứ tự probe từ L2 tới ứng dụng

Giả sử bạn đã xác nhận bridge rootful mode, container IP/gateway, remote IP và quyền test. Chọn các phép thử nhỏ:
 
| Bước | Test và điểm quan sát | Nếu thành công | Nếu thất bại |
| --- | --- | --- | --- |
| 1 | Container `ip addr/route` | Có source và default/connected route hợp lệ | Kiểm attachment, mode, route intent |
| 2 | Container ARP/ND tới gateway | Có neighbor resolution | Bridge/veth, VLAN/ARP/ND |
| 3 | Container → gateway ICMP (nếu được phép) | Một phần local path hoạt động | Không đủ quy lỗi vì ICMP policy |
| 4 | Container → remote IP TCP/443 | Egress L3/L4 tới peer/có SYN-ACK | Capture bridge/WAN, FORWARD/NAT/route |
| 5 | Container → hostname DNS | Resolver cho kết quả dự kiến | Embedded DNS/daemon/upstream/source |
| 6 | Container → hostname HTTPS | TLS/HTTP từ đúng peer hoàn tất | Phân biệt cert/proxy/status/backend |
| 7 | So host-originated test | Có hướng đối chứng | Host OUTPUT khác container FORWARD |
| 8 | Capture return path | Có packet reverse NAT về container | Khoanh giữa WAN ingress và bridge/veth |
 
Với `curl`, đo thành phần DNS/connect/TLS/TTFB/total. Với HTTPS, HTTP payload bị mã hóa trên wire; nếu chỉ có TCP capture không thể đọc URI/status trừ khi có giải mã hợp lệ. **Không yêu cầu xuất TLS session secrets trên production** để dễ xem.


## 18. Phép thử TCP/TLS/HTTP nhỏ và cách đọc kết quả

Các lệnh sau chỉ phù hợp nếu container **đã có công cụ**, người dùng được phép gọi đúng endpoint và đó là HTTP GET read-only. Không cài hoặc chạy một debug container privileged mới trong production chỉ để có `curl`.
 
```bash
# Trong container đang chạy, nếu có curl:
docker exec <container> curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} local=%{local_ip}:%{local_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'

# Kiểm riêng TCP connect / socket state nếu container có ip/ss:
docker exec <container> ss -tan
```

**Lưu ý về lệnh và kết quả:**
 
- `api.demo.example` là tên giả; thay endpoint thực được phép, đừng gửi token/cookie vào log probe.
- `time_*` là các mốc tích lũy từ đầu transfer, không cộng chúng lại thành total. Với connection reuse/proxy/TLS resumption, các giai đoạn có thể khác một kết nối mới.
- `http_code=000` thường chỉ chưa nhận HTTP response; xem **exit code và stderr**, không gán HTTP 500.
- `curl` mặc định có thể dùng proxy theo các biến `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` trong process được thực thi; actual peer có thể là proxy chứ không phải backend.
- Việc host `curl` thành công nhưng container `curl` thất bại không tự chỉ rõ firewall: hai requests có thể khác DNS, CA bundle, protocol family, proxy configuration, source IP, route hoặc network mode.
- Nếu app dùng mTLS, custom trust store, gRPC hoặc WebSocket, một `curl` đơn giản không tái hiện toàn bộ. Thu app logs/trace theo quyền và kiểm **đúng cùng đường**.

### 18.1. Phân biệt các lớp lỗi thường thấy

| Kết quả | Điều biết được | Bước kế tiếp |
| --- | --- | --- |
| `Could not resolve host` | Client resolver không có đáp án dùng được | Docker DNS/network config, query/response và search domain |
| `Network is unreachable` | Route/source/protocol family không có đường thích hợp | Container `ip route/rule`, IPv6, network mode |
| `No route to host` | Có thể là route/ICMP unreachable/firewall reject tùy OS | Neighbor, host route/ACL/ICMP và pcap |
| `Connection timed out` ở TCP connect | Không hoàn thành handshake trong thời gian | SYN hai chặng, SYN-ACK return, FORWARD/NAT |
| `Connection refused` | Có phản hồi từ stack/middlebox từ chối connect | Peer/port/service listener, RST/REJECT origin |
| `SSL certificate problem` | Đã tới bước TLS validation | CA/SNI/hostname/time/proxy, không tự là packet loss |
| HTTP `403` | Có HTTP responder từ chối yêu cầu | WAF/authz/gateway/app logs, request ID |
| HTTP `502` hoặc `504` | Thường là gateway/upstream failure/timeout semantics | Proxy upstream attempts/backend, không chỉ host networking |
| HTTP `200` nhưng body thiếu | Header status không đủ xác nhận chuyển đủ dữ liệu | Framing, TCP RST/FIN, app client exit |
 
**Không có HTTP status trên TCP capture mã hóa** không chứng minh server chưa trả HTTP: TLS che payload; phải kết hợp client/proxy logs hoặc giải mã lab được phép.

## 19. Bắt gói tại từng ranh giới: veth, bridge và uplink

Một pcap chỉ biết packet **đã được ghi ở điểm bắt**. Muốn khoanh packet biến mất, ghi ít nhất hai điểm liên tiếp trên đường đi, capture cả **hai chiều** và đối chiếu đồng hồ/capture dropped counters.
 
```mermaid
flowchart LR
    E["Container eth0<br/>pre-NAT"] --> V["Host veth<br/>pre-NAT"]
    V --> B["Docker bridge<br/>pre-NAT"]
    B --> H["Host forwarding/NAT"]
    H --> W["Host WAN<br/>post-NAT"]
    W --> R["Remote server"]
```
 
### 19.1. Ví dụ capture trên Linux host có quyền

```bash
# Chỉ với container/host/peer đã được phê duyệt.
# Dừng sau tối đa 50 packets hoặc 15 giây (GNU timeout).
# Dùng host veth/bridge/uplink thật, KHÔNG đoán bằng tên ví dụ.
sudo timeout -s INT 15s tcpdump -i vethXYZ -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'

sudo timeout -s INT 15s tcpdump -i br-app -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'

sudo timeout -s INT 15s tcpdump -i ens192 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```
 
Nếu phải phân tích một sự kiện ngắn, hãy bố trí **capture đồng thời** tại nhiều ranh giới (có quyền và traffic budget), sau đó mới thực hiện một request. Chạy từng lệnh xong mới chạy request lần tiếp theo dễ so **nhầm nhiều lần gọi khác nhau**. `-s 160` có thể thiếu protocol headers dài, TCP options/HTTP payload và tunnel encapsulation; chọn snaplen theo bằng chứng cần nhưng tránh lưu credentials. `tcpdump` thường cần CAP_NET_RAW/CAP_NET_ADMIN hoặc quyền tương đương trên host; không tự cấp `--privileged` cho container chỉ để bắt gói.
 
### 19.2. Capture matrix trong trường hợp SNAT

| Điểm | Khi gửi SYN | Khi reply SYN-ACK | Điều có thể suy |
| --- | --- | --- | --- |
| Container eth0 | `172.18.0.2:51422 → 198.51.100.20:443` | `198.51.100.20:443 → 172.18.0.2:51422` | TCP path ở phía container |
| Host veth | Pre-NAT source container | Reply sau reverse NAT | Veth/bridge ingress/egress |
| Host br-app | Thường còn pre-NAT | Thường return về container | L2 gateway boundary, có thể có bản ghi trùng |
| Host WAN ens192 | Source host `192.0.2.10:41000` sau SNAT | Dest host `192.0.2.10:41000` | Host đã xử lý egress/NAT đến WAN |
| Remote server NIC | Source host hoặc upstream NAT | Dest host/public NAT IP | Đã tới remote host capture hook |
 
Các giá trị minh họa tùy firewall/NAT mode. Nếu `tcpdump -i br-app` bắt được một frame hai lần vì position/bridge, **không đếm trùng thành hai gói ứng dụng**. TCP checksum “incorrect” ở host outbound pcap cũng có thể do checksum offload, không tự là packet hỏng trên dây.
 
### 19.3. Phép suy luận theo điểm mất packet

1. **Container có SYN**, host veth **không thấy SYN**: kiểm peer mapping, container netns, capture coverage/filters, veth và interface state.
2. Veth thấy SYN, **bridge không thấy**: kiểm bridge port membership, bridge/VLAN filtering, local packet capture hooks; không tự quy do firewall `FORWARD` trước khi xác nhận.
3. Bridge thấy SYN, **WAN không thấy**: ưu tiên host route, forwarding, firewall/NAT, policy/conntrack, qdisc/driver egress.
4. WAN thấy SYN, **remote không thấy**: nghi đoạn upstream/ISP/VPN/firewall trung gian nhưng cần kiểm route/capture ở remote và chiều đi thực.
5. Remote thấy SYN và phát SYN-ACK, **host WAN không thấy reply**: return path/upstream NAT/ACL hoặc capture thiếu.
6. Host WAN thấy SYN-ACK, **container không thấy**: reverse NAT/conntrack, forwarding/firewall, reverse route, bridge/veth/neighbor.
7. Container nhận SYN-ACK, TLS/HTTP vẫn lỗi: chuyển kiểm certificate/SNI/ALPN/proxy/app/backend, không đổ cho SYN path.
 
**Không có packet trong một capture chưa chắc là packet mất**: một phía có thể bị lọc, capture quá muộn, asymmetric routing, host NIC offload, packet đi interface khác hoặc dropped by capture kernel. Ghi rõ timestamp, interface, filter, snaplen, `captured vs dropped`.
 
## 20. NAT mapping và counter delta: bằng chứng không nằm ở một con số

Để đo cấu hình và counters trước/sau một phép thử, nên lưu hai snapshot cùng thời điểm ngắn:
 
```bash
# Tất cả chỉ đọc, chạy tại host được phép.
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
ip -s link show dev br-app
ip -s link show dev vethXYZ
ip -s link show dev ens192
tc -s qdisc show dev ens192
sysctl net.ipv4.ip_forward

# Firewall/NAT stats cần quyền và backend chính xác:
sudo -n nft -a list ruleset
sudo -n conntrack -S
```
 
Sau khi gọi một bounded GET, lặp đúng nguồn số liệu với **cùng boot ID/namespace/ifindex/counter epoch**; nếu interface/driver/qdisc/chain reset, không trừ counters hai epoch. `rx_dropped`/`tx_dropped` là cumulative theo source, không phải số packet rơi chỉ của GET. `conntrack_count` là gauge, không thể tính “connections created” bằng chênh hai snapshots. Nếu một test GET chỉ gửi vài packets mà qdisc drops tăng 100, có thể 100 drops của workload nền.
 
### 20.1. Bẫy “counter của rule ACCEPT tăng”

Một Docker-managed firewall ACCEPT rule hit có thể cho biết packets đã match rule/hook đó; nhưng:
 
- Packet có thể bị policy ở **hook/priority khác** chặn.
- Route/next hop, NAT hoặc remote server vẫn có thể lỗi.
- NAT translation có thể không tồn tại hoặc return bị chặn.
- Rule counter có thể gộp nhiều containers/flows.
 
Vì vậy **rule hit ≠ HTTP 200**, cũng như **Docker bridge UP ≠ Internet healthy**. Để gắn với request, cần flow tuple, request time, per-flow pcap/conntrack và app logs.
 
## 21. Published ports và egress là hai bài toán khác nhau

Docker `-p 8080:80` hoặc Compose `ports:` thường phục vụ **ingress tới container** qua địa chỉ/cổng trên host. Nó không bắt buộc để container tự gọi Internet; trong một mạng bridge có outbound routing/NAT đúng, **không publish port vẫn có thể egress**.
 
### 21.1. Sơ đồ chiều ingress

```mermaid
flowchart LR
    C["External client"] --> HP["HostIP:8080"]
    HP --> RULE["DNAT/firewall or userland proxy"]
    RULE --> CP["ContainerIP:80"]
    CP --> APP["HTTP service"]
```
 
### 21.2. Lệnh kiểm hiện trạng, không publish mới

```bash
docker port <container>
docker inspect --format '{{json .NetworkSettings.Ports}}' <container>
docker inspect --format '{{json .HostConfig.PortBindings}}' <container>

# Host listeners có thể không hiển thị toàn bộ kernel DNAT paths.
ss -lntup
```
 
Nếu `ss -lntup` không thấy process listen trên `8080`, **không tự kết luận port không published**, vì Docker có thể xử lý bằng NAT mà không có userland proxy process. Ngược lại Docker port mapping tồn tại không tự chứng minh external firewall/security group/WAN route cho phép.
 
### 21.3. Bind 127.0.0.1 không có nghĩa public

Một mapping như `127.0.0.1:8080:80` thường nhằm giới hạn host-local access; còn `0.0.0.0:8080:80` có thể mở trên nhiều host interfaces tùy firewall/network policy. Tuy nhiên **bảo mật thực phụ thuộc Docker version, host routing, firewall và external network**, nên không dựa duy nhất vào chuỗi bind address để khẳng định service hoàn toàn không lộ ở ngoài. Kiểm bằng authorized client ngoài cùng site/segment và đọc ruleset.
 
### 21.4. Hairpin và kết nối ngược vào published host port

Một container gọi `http://HOST_IP:8080` để truy cập container khác/cùng container có thể đi đường khác với gọi `http://other-container:80` trực tiếp. NAT hairpin, userland proxy, route về host, bridge policy và source IP có thể khác; không dùng kết quả hairpin thành bằng chứng “Internet egress tốt”. Kiểm packet ở đúng bridge/host interface và backend reachability.
 
## 22. Container-to-container trong cùng bridge và qua nhiều networks

Trong một user-defined bridge, các endpoints cùng network thường giao tiếp với nhau bằng địa chỉ/container name theo Docker DNS/bridge policy. Nhưng Docker có thể quản lý **container isolation**, inter-container communication settings và firewall rules tùy network/configuration. Hai containers nằm **hai user-defined bridges khác nhau** không tự được quyền giao tiếp L2 trực tiếp.
 
| Trường hợp | Cần xem | Cạm bẫy |
| --- | --- | --- |
| A và B cùng bridge, A ping B | veth peers, bridge FDB, ARP/ND, ICMP policy | Ping ICMP fail chưa chắc TCP app fail |
| A gọi tên B | Docker embedded DNS/aliases và network attachment | B có nhiều networks/aliases, DNS answer khác theo netns |
| A và B khác bridges | L3 forwarding, isolation, published ports, intended topology | Không mong một L2 broadcast domain chung |
| Container A gọi host gateway | Host local `INPUT` và listener | Không đo host FORWARD egress bằng một ping gateway |
| Container A gọi remote Internet | Container route, host FORWARD/NAT, return | Published ports không quyết định outbound |
| Container gọi service bên host | Host bind address, bridge gateway, policy | Host service chỉ bind `127.0.0.1` sẽ không tự nhận gói tới bridge IP |
 
**Không bật `com.docker.network.bridge.enable_icc` hoặc kết nối container sang mạng nhạy cảm để “khắc phục”** khi chưa có security review. Sự cô lập giữa networks có thể là yêu cầu đúng của sản phẩm.
 
## 23. IPv6 và dual-stack trong Docker bridge

Không mặc định mọi Docker bridge đã có IPv6. Nếu user-defined network bật IPv6, container có thể có IPv6 address/route khác IPv4; đường ra ngoài qua host có thể dùng **routed IPv6** hoặc NAT/gateway mode khác tùy network configuration. Vì vậy:
 
- Kiểm `EnableIPv6` và `IPAM.Config` của đúng network, `docker inspect` container IPv6 address/gateway.
- Đọc `ip -6 addr/route/rule/neigh` trong container netns, bridge gateway IPv6, host IPv6 forwarding.
- Kiểm ICMPv6 Neighbor Discovery và **Packet Too Big** để tránh PMTU black hole.
- Xác minh host/upstream routing và firewall IPv6; **không mặc định IPv4 MASQUERADE áp dụng cho IPv6**.
- Khi DNS trả cả A/AAAA, app có thể chọn IPv6; nếu IPv6 path hỏng và client fallback IPv4, lỗi có thể “thỉnh thoảng” hoặc chậm chứ không fail hoàn toàn.
 
### 23.1. Đối chứng ép IP family khi app/tool hỗ trợ

```bash
# Chỉ thực hiện nếu container đã có curl và endpoint test được phép:
docker exec <container> curl -4 -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'
docker exec <container> curl -6 -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'
```
 
Nếu `-4` tốt, `-6` fail, đó là bằng chứng sự khác biệt **theo address family** trong điều kiện test; chưa biết do DNS AAAA, route IPv6, upstream firewall, PMTU, server listener hay TLS app. Xem `curl -v`/logs có quyền và capture IPv6/ICMPv6 tại veth/host/uplink. **Không vô hiệu hóa IPv6 toàn host chỉ để hết cảnh báo**.


## 24. Ngoại lệ rootless Docker: không săn `docker0` ở host root namespace

Rootless Docker chạy Docker daemon và containers không dựa vào root privileges như cấu hình rootful truyền thống. Egress có thể đi qua một **user-space networking stack** như slirp4netns hoặc một backend khác (ví dụ pasta, tùy setup/runtime). Vì thế:
 
- Docker network object có thể nói `bridge` trong Docker context nhưng **host root namespace không có interface `docker0` giống cách rootful triển khai**.
- Địa chỉ/gateway trong container có thể khác Docker Engine rootful default.
- NAT/port forwarding có thể được xử lý bởi user-space backend, không hiện trọn ở iptables/NAT chains của host root namespace.
- Docker daemon socket và network namespace thuộc quyền user, có thể nằm trong path/namespace khác.
 
### 24.1. Xác định backend thực trước khi suy luận

```bash
# Chỉ đọc Docker daemon context mà shell này đang kết nối:
docker context show
docker info --format 'SecurityOptions={{json .SecurityOptions}}'
docker inspect --format '{{.HostConfig.NetworkMode}}' <container>
docker network inspect app_net

# Trên host, đọc process/interface theo quyền; không thay cấu hình:
ip -br link
ip -4 route show
```
 
Nếu kết quả cho thấy rootless, **đừng báo “missing docker0 = lỗi bridge”**. Định vị host/container namespace, user-space network backend, app logs, socket/forwarder stats và đường thực ra ngoài. Việc container ra Internet được có thể chứng minh qua packet/application test, dù host rootful bridge commands không thấy gì.
 
### 24.2. Giới hạn quyền trong rootless

Rootless không có nghĩa mọi lệnh `nsenter` đều được phép hoặc mount namespaces dễ quan sát bằng root user khác. Không chạy Docker daemon rootful song song, đổi network mode hoặc dùng privileged helper để “sửa” khi chưa có owner/approval. Nếu thiếu quyền, báo rõ **rootless backend unobserved** rồi lấy authorized telemetry/daemon logs.

## 25. Ngoại lệ Docker Desktop, host mode, overlay, macvlan/ipvlan

### 25.1. Docker Desktop có Linux VM

Trên macOS/Windows Docker Desktop, network namespaces/bridges của Linux containers thường nằm **trong Linux VM**, không phải trong host networking stack của desktop OS. Vì vậy:
 
- `docker network inspect` qua CLI có thể đọc config trong VM.
- `ip link show` trên Linux VM khác `ipconfig` Windows hoặc network interfaces macOS.
- Published port forwarding có thể đi qua **Desktop networking/VM boundary** trước khi vào container.
- Không suy LAN ARP/route/bridge trên desktop OS từ `docker0` trong VM, hoặc ngược lại.
 
Để khoanh, ghi **Docker context/daemon OS** và chia rõ ba điểm: client desktop/host, VM/container dataplane, remote service. Với quyền hạn chế vào VM, dùng Docker-level metadata, container app probes và Desktop networking diagnostics theo workflow của chủ sở hữu; không tự truy cập VM nội bộ ngoài quyền.

### 25.2. `network_mode: host`

Ở Linux host mode, container chia sẻ **host network namespace**; `127.0.0.1` trong container thường là host loopback. Không tìm cặp veth/bridge riêng của container như rootful bridge. Port publish options không có cùng ý nghĩa nếu process bind trực tiếp host socket; phải xem host `ss -lntup`, process binding, route/firewall và app logs. Tính hỗ trợ/semantics host mode có thể khác trên Docker Desktop, nên không coi nó hoàn toàn tương đương Linux bare-metal nếu chưa kiểm môi trường.

### 25.3. `none`, macvlan và ipvlan

- `none`: container thường không được gắn network ngoài loopback; không ra Internet là **đúng thiết kế** nếu không có cấu hình khác.
- **macvlan**: container có L2 identity và uplink parent riêng, một số mode có hạn chế giao tiếp **host↔container** mặc định; không áp bridge/veth mẫu.
- **ipvlan**: chia sẻ/ánh xạ traffic qua parent theo L2/L3 mode; phải đọc network driver/IPAM/route của thực tế.
 
### 25.4. Overlay/Swarm

Overlay có thể thêm VXLAN encapsulation, distributed peers, overlay routes và firewall/port requirements. Một ping trong cùng node bridge không đánh giá cross-node overlay. Cần xác minh **local container veth, overlay interface/tunnel, underlay route/MTU, VTEP peers và ingress load-balancing** theo quyền, thay vì quy mọi lỗi overlay cho `docker0`.
 
**Quy tắc chung:** khi network driver/mode không phải rootful bridge, dùng kiến trúc của driver đó; đừng cố làm dữ liệu phù hợp sơ đồ sai.

## 26. Trùng subnet, policy routing và VPN: route đúng cổng chưa chắc đúng đường

Docker bridge thường dùng RFC1918 subnets. Nếu container network `172.18.0.0/16` trùng **VPN/office subnet** cũng dùng `172.18.0.0/16`, host hoặc container có thể chọn đường connected route tới Docker bridge thay vì đường VPN theo metric/longest-prefix match. Kết quả:
 
- Host truy cập `172.18.5.10` ngoài VPN lại ARP ở bridge.
- Container truy cập corporate `172.18.10.20` tưởng là **cùng subnet**, ARP trực tiếp trong bridge thay vì qua default gateway.
- DNS trỏ về private IP nằm trong trùng subnet, khiến tình trạng **IP Internet công cộng tốt nhưng corporate host fail**.
 
### 26.1. Quan sát trên container và host

```bash
# Trong container network namespace:
docker exec <container> ip -4 addr show
docker exec <container> ip -4 route get 172.18.10.20

# Trên host:
ip -4 route show table all
ip -4 rule show
ip -4 route get 172.18.10.20
```
 
`ip route get` là **route lookup**, không phải network packet sent; so destination prefix với route thực, VPN table/VRF và IPAM subnet Docker. Nếu host có nhiều bridges với overlapping ranges hoặc source policy routing/marks, kết quả có thể thay theo source/container; cần đọc `ip rule` và tables, không chỉ một `default via`.
 
**Không đổi Docker bridge subnet đang chạy** chỉ vì phát hiện overlap; thao tác recreate network có thể đổi IP/route của nhiều containers. Chuyển thành change request với IPAM ownership, migration plan, firewall/NAT/DNS dependencies, rollback và xác minh sau rollout.

## 27. PMTU, tunnel overhead và “gói nhỏ tốt, gói lớn treo”

Đường Docker bridge→host→VPN/overlay có thể thêm nhiều lớp encapsulation. Gói TCP SYN nhỏ chạy tốt nhưng TLS application data/HTTP response lớn bị treo nếu path MTU discovery bị ngăn.
 
- IPv4 DF path có thể cần ICMP Destination Unreachable **Fragmentation Needed (Type 3/Code 4)**.
- IPv6 router phát **ICMPv6 Packet Too Big (Type 2/Code 0)** khi cần hạ MTU.
- TCP MSS được thương lượng lúc handshake; có thể cần điều chỉnh theo tunnel design, nhưng không suy phải “set MSS 1200” cho mọi mạng.
- UDP/QUIC chịu packet sizing/PMTU theo protocol của nó; lỗi HTTP/3 qua UDP khác TCP test cùng hostname.
 
### 27.1. Dữ kiện cần thu

```bash
# Chỉ đọc hiện trạng MTU/route/interface:
ip -d link show dev br-app
ip -d link show dev ens192
ip -4 route get 198.51.100.20
ip -6 route show

# Nếu có quyền capture, xem ICMP PMTU errors có giới hạn:
sudo timeout -s INT 15s tcpdump -i ens192 -nn -s 160 -c 30 \
  'icmp or icmp6'
```
 
Ví dụ: request GET/health trả 200, upload/download 10 MiB treo; bridge veth có SYN/ACK/TLS handshake, WAN capture thấy retransmission các segments lớn; remote trace hoặc router log báo ICMP PTB bị chặn. Kết luận có thể hướng tới **PMTU black hole**, nhưng cần kiểm packet sizes/ICMP quotes/capture two-way và server app; không tự gọi chung là “Docker bridge mất gói”.
 
## 28. Security và giới hạn quan sát: root không phải phương pháp debug mặc định

Docker Engine socket thường có quyền quản trị hạ tầng rất rộng; `docker inspect`/`docker exec` có thể tiết lộ dữ liệu nội bộ. Root trên host có thể xem packets/keys/secrets của workloads khác. Khi soạn runbook:
 
1. Chỉ kiểm container/network có chủ sở hữu và authorization; ghi mục đích, thời gian, operator role.
2. Ưu tiên **Docker metadata, route, counters, TCP handshake headers và app logs đã redact** trước khi lấy full payload.
3. Đặt giới hạn capture interface, host:port, duration, snaplen, packet count; không bắt tràn trên toàn host.
4. Không dùng `--privileged`, `--net=host`, CAP_SYS_ADMIN, host PID namespace, `nsenter` vào container khác hoặc gắn Docker socket vào debug image mà chưa qua approval.
5. Giữ token, cookies, Authorization, mTLS material và environment variables ngoài ticket/log public.
6. Không flush conntrack, nft rules hay bridge networks trên production để “kiểm chứng”; có thể ngắt mọi kết nối hoặc phá isolation.
7. Nếu cần thử thay đổi, owner phải có rollback, traffic budget và baseline/before-after evidence.
 
**Khả năng đọc càng mạnh thì cần kiểm soát quyền càng chặt.** Một bài chẩn đoán tốt vẫn có thể dừng tại “thiếu quyền quan sát upstream firewall” và nêu chính xác cần owner cung cấp bằng chứng gì.

## 29. Flowchart khoanh vùng một lỗi container→Internet

```mermaid
flowchart TD
    A["Container không gọi được external service"] --> B{"Đúng Docker daemon và network mode?"}
    B -->|Không| C["Xác nhận Desktop/rootless/host/overlay; dùng topology tương ứng"]
    B -->|Rootful bridge| D{"Container có IP + route đúng tới peer?"}
    D -->|Không| E["Network attachment, IPAM, default route, internal mode"]
    D -->|Có| F{"Neighbor gateway/L2 veth→bridge hoạt động?"}
    F -->|Không| G["veth peer, bridge master, ARP/ND, VLAN/filter"]
    F -->|Có| H{"Host bridge thấy SYN/UDP probe?"}
    H -->|Không| I["Capture coverage, veth/bridge filtering, local policy"]
    H -->|Có| J{"Host WAN có packet tương ứng sau FORWARD/NAT?"}
    J -->|Không| K["Host route, ip_forward, firewall, NAT, conntrack, qdisc"]
    J -->|Có| L{"WAN nhận reply từ remote?"}
    L -->|Không| M["Remote listener, upstream path/ACL, return routing"]
    L -->|Có| N{"Container nhận reply sau reverse NAT?"}
    N -->|Không| O["Conntrack, FORWARD return policy, bridge/veth, capture"]
    N -->|Có| P{"DNS/TLS/HTTP ứng dụng thành công?"}
    P -->|Không| Q["Resolver, SNI/cert, proxy, HTTP/gRPC status, backend"]
    P -->|Có| R["Đo lặp/đối chứng, xác định scope và ghi report"]
```
 
**Một nhánh “Không” nghĩa phải kiểm bằng chứng ở ranh giới tương ứng**, không được tự sửa một dòng firewall. Nếu capture chỉ một chiều hoặc bị drop packets, cần cải thiện phép đo trước khi kết luận ranh giới mất gói.

## 30. Tình huống A — Chỉ nhìn `docker0 UP`, bỏ sót user-defined bridge

**Bối cảnh:** app container thuộc Docker network `frontend_net` nhưng người điều tra chạy `ip addr show docker0`, thấy `docker0` hoạt động và khẳng định L2 tốt.
 
**Bằng chứng giả định:** `docker network inspect frontend_net` cho driver `bridge`, IPAM `172.18.0.0/16`, gateway `172.18.0.1` và bridge name `br-abc`. Container `eth0@if27` nối host veth`c01`, master của veth là `br-abc`. `docker0` thuộc subnet `172.17.0.0/16`, không có container ấy.
 
**Giải thích:** đã kiểm **sai network object**. Bridge `docker0` UP không có giá trị đánh giá packet path của container trong `br-abc`.
 
**Cách khẳng định:** so container NetworkSettings.Networks, network ID/bridge option, veth peer iflink/ifindex, master và route IP trong container. Sau đó capture đúng `br-abc`/veth/host WAN. Không sửa `docker0` hoặc đổi network attachments theo đoán.

## 31. Tình huống B — Cặp veth tồn tại nhưng bridge port không đúng

**Bối cảnh:** container thấy IP `172.18.0.2/16` và default via `172.18.0.1`, nhưng ARP neighbor `172.18.0.1 INCOMPLETE`. Host có interface veth tương ứng.
 
**Bằng chứng:** container eth0 `iflink=27` trùng host veth ifindex 27. `bridge link show` cho veth đó không thuộc `br-app` như network design, hoặc link state DOWN. Container ARP request có trong pcap veth nhưng gateway không reply ở bridge.
 
**Giải thích:** vấn đề được khoanh ở **veth/bridge/L2 membership hoặc forwarding**, chưa tới host NAT/WAN.
 
**Bước tiếp:** xác minh container restart đã tái tạo peer không, master/bridge VLAN settings, gateway bridge IP, bridge pcap/ARP và owner policy. Không dùng `ip link set master ...` trong production để sửa nóng mà không hiểu Docker lifecycle/controller: Docker có thể ghi đè lại.

## 32. Tình huống C — Gateway ping tốt, Internet TCP fail vì forwarding policy

**Bối cảnh:** container ping `172.18.0.1` thành công; container TCP SYN tới remote `198.51.100.20:443` xuất hiện ở bridge, nhưng không thấy trên host WAN.
 
**Bằng chứng giả định:** host route tới remote qua `ens192` hợp lệ, `net.ipv4.ip_forward=1`. nftables/iptables `FORWARD` policy/drop rule match source bridge subnet và tăng counter tương ứng trong same test window; WAN pcap không có SYN.
 
**Giải thích:** local gateway reachability kiểm **container→host INPUT**, không kiểm **container→WAN FORWARD**. Dữ liệu hướng đến policy forwarding chặn flow; không phải DNS hay remote server.
 
**Kiểm chứng:** đối chiếu rule hook/priority, source/dest/ports, rule owner, per-flow capture, Docker firewall backend. Chỉ chủ sở hữu phê duyệt policy change sau risk review, rồi kiểm packet SYN đi ra WAN và SYN-ACK quay lại container; **không set FORWARD ACCEPT toàn hệ thống**.

## 33. Tình huống D — NAT bị thiếu trong mạng cần masquerade

**Bối cảnh:** container `172.18.0.2` có route/gateway; host `FORWARD` chấp nhận, WAN capture thấy SYN đi ra với **source `172.18.0.2`**, remote/public network không có route trở về RFC1918 subnet. Host own `curl` thành công.
 
**Giải thích:** lưu lượng container đã ra WAN nhưng **không được SNAT** theo thiết kế đang kỳ vọng; remote có thể drop vì source private/unroutable. Khác với host-originated traffic, vốn source host WAN IP và đi qua OUTPUT.
 
**Kiểm tiếp:** Docker network options/internal/gateway mode, NAT backend/rules, route policy, external return route và WAN source IP; nếu mạng **cố ý routed/no-NAT** cần có route upstream tới subnet. Không tự thêm `MASQUERADE` cho mọi subnet vì có thể phá mô hình routed hoặc bypass kiểm soát.


## 34. Tình huống E — SYN-ACK đã vào host WAN nhưng mất đường về container

**Bối cảnh:** container gửi TCP SYN đến API remote qua rootful bridge. Pcap bridge ghi `172.18.0.2:51422→198.51.100.20:443`, WAN ghi translated source `192.0.2.10:41000`. Remote gửi SYN-ACK; WAN ingress capture trên host cũng thấy SYN-ACK tới `192.0.2.10:41000`, nhưng container không nhận được.
 
**Giải thích:** không được nói remote không trả lời vì **WAN đã nhận response**. Nghi ranh giới **WAN ingress→reverse NAT/conntrack/FORWARD→bridge/veth**.
 
**Bằng chứng bổ sung:** kiểm `conntrack -L` của original/reply tuple theo đúng zone/netns; nftables/iptables return-direction drops, host routing bridge subnet, `rp_filter` nếu phù hợp, veth/bridge pcap và capture dropped count. Với conntrack full/eviction hoặc rule reset giữa test, reply có thể không match state.
 
**Kiểm chứng:** sau policy fix được phê duyệt, phải thấy **cùng SYN-ACK** sau reverse NAT trên veth/container và TCP connect hoàn tất. Không flush conntrack để thử.

## 35. Tình huống F — Host phân giải DNS, container không phân giải được

**Bối cảnh:** Host `getent ahosts api.demo.example` nhận IP, container `curl` báo `Could not resolve host`. Container thuộc user-defined bridge.
 
**Bằng chứng:** `docker exec <container> cat /etc/resolv.conf` cho `nameserver 127.0.0.11`, nhưng app DNS query timeout; `docker network inspect` xác nhận container attachment và network không ở `none`. Test bằng remote IP/`curl --resolve` trong lab có thể hoàn tất TCP/TLS/HTTP nếu dùng đúng hostname validation và đường đi, cho thấy lỗi gắn với resolver.
 
**Giải thích:** Docker embedded DNS trong namespace container và forwarding tới upstream khác với host resolver. Host DNS healthy **không chứng minh container DNS healthy**. `127.0.0.11` không phải một service trên host loopback để ping từ host.
 
**Đo tiếp:** DNS queries/replies tại container resolver boundary, Docker daemon/runtime logs theo quyền, upstream DNS ACL/route, `--dns` policy, search domains và DNS IPv4/IPv6 answer. Không chỉnh `/etc/resolv.conf` trực tiếp trong container rồi xem đó là fix bền vững.

## 36. Tình huống G — Remote corporate IP trùng Docker subnet

**Bối cảnh:** Docker user bridge `172.18.0.0/16`, corporate VPN cũng route `172.18.0.0/16`. Trong container, `ip route get 172.18.10.20` trả `dev eth0 scope link`, trong khi `172.18.10.20` phải nằm ở corporate network qua VPN.
 
**Bằng chứng:** container ARP requests “Who has 172.18.10.20?” xuất hiện tại veth/bridge, không có reply; host VPN route cho prefix lại nằm ở bảng khác. Calls tới public IP vẫn tốt.
 
**Giải thích:** connected subnet trong container khiến traffic **không đi gateway**; lỗi là **IPAM address overlap/route selection**, không phải “Docker NAT mất”. Chỉ đổi DNS server không giúp khi A record vẫn trỏ tới IP thuộc overlapping subnet.
 
**Bước xử lý qua owner:** thống nhất non-overlapping IPAM design, kiểm dependencies, network recreation/migration window và rollback. Không tự `docker network rm` hoặc sửa subnet của bridge đang chạy.

## 37. Tình huống H — Published port hoạt động, egress ra ngoài vẫn lỗi

**Bối cảnh:** Client ngoài gọi `HostIP:8080` và nhận HTTP 200 từ container port 80, nhưng chính container không gọi được remote HTTPS. Kỹ sư kết luận NAT tốt vì inbound mapping chạy.
 
**Giải thích:** **Published inbound DNAT/proxy** và **container-originated outbound SNAT/forward** là hai đường khác. Thành công của một đường không đảm bảo đường kia, nhất là firewall chains, source route hoặc NAT policy khác nhau.
 
**Đo tiếp:** container route/DNS, bridge SYN, WAN source IP, FORWARD outbound, return conntrack. Nếu inbound mapping dùng userland proxy, đường ingress có thể còn khác hơn. Không publish thêm cổng outbound với hy vọng sửa egress: publish không phải yêu cầu để container truy cập Internet.

## 38. Tình huống I — Rootless: không có `docker0` trên root host

**Bối cảnh:** Docker CLI trỏ rootless daemon của user. `docker network inspect` hiển thị bridge network; host root `ip link` không có `docker0`/`br-*` như mong đợi. Container vẫn truy cập Internet được.
 
**Giải thích:** network egress được xử lý trong rootless namespace/user-space backend; việc không có `docker0` ở root host namespace **không phải lỗi**. Các counters/iptables root host cũng có thể không mô tả đường NAT của container.
 
**Đo tiếp:** Docker context, `docker info` security options, rootless backend/process, container app logs, namespace/network stack được phép quan sát, host uplink/remote observations. Không tự chuyển daemon sang rootful chỉ để dễ debug.

## 39. Tình huống J — Docker Desktop VM boundary làm pcap sai điểm

**Bối cảnh:** Container chạy Linux trên Docker Desktop. Người điều tra trên máy Windows nhìn adapter Ethernet không thấy `vethXYZ` rồi báo Docker không tạo veth. Một pcap trên physical adapter cũng không thấy IP `172.18.0.2` của container.
 
**Giải thích:** Linux bridge/veth có thể nằm **trong VM**; ra physical adapter, packet đã qua forwarding/NAT/proxy của Desktop/VM hoặc được bọc/đổi địa chỉ. Thiếu raw container IP ở NIC desktop không chứng minh container packet không rời VM.
 
**Đo tiếp:** Docker context/VM architecture, client↔Desktop VM boundary, packet ở container (khi được phép), host/VM egress và remote response. Đừng áp nguyên xi `ip link` Linux bare-metal trên Windows/Mac host.

## 40. Tình huống K — Cùng bridge container A gọi B được, gọi host gateway service lỗi

**Bối cảnh:** A gọi B theo tên Docker network và nhận HTTP 200; A gọi `172.18.0.1:9000` trên host timeout/refused. App host service chỉ bind `127.0.0.1:9000`.
 
**Giải thích:** container→container trên bridge và container→**host-local listener** là hai đích khác nhau. Process bind host loopback `127.0.0.1` thường không listen trên host bridge IP `172.18.0.1`; thiếu listener trên bridge address có thể đúng policy.
 
**Bằng chứng:** host `ss -lntup` thể hiện bind address, pcap bridge thấy SYN tới host gateway, host input firewall/listener logs. Không sửa bridge veth khi L2 tốt; cần owner quyết định service có được phép lắng nghe trên bridge/gateway và ACL như thế nào. Không mở `0.0.0.0` trên mọi interface thiếu security review.

## 41. Tình huống L — IPv4 container khỏe, IPv6 fail và app chờ fallback

**Bối cảnh:** Docker network có IPv4/IPv6 attachments; DNS service trả A/AAAA. `curl -4` trong container thành công, `curl -6` timeout. Container có IPv6 address nhưng không có default IPv6 route phù hợp, hoặc host IPv6 forwarding/upstream route thiếu.
 
**Giải thích:** **dual-stack không có nghĩa cả hai address families đều có egress**. App có thể thử AAAA rồi fallback A, làm tăng latency/tạo lỗi chập chờn theo client.
 
**Đo tiếp:** container `ip -6 addr/route/get`, bridge IPv6 gateway, host `net.ipv6.conf.all.forwarding`, ICMPv6 NS/NA/PTB, external IPv6 route/firewall và TLS SNI/endpoint. Không suy IPv6 luôn dùng MASQUERADE chỉ vì IPv4 đang làm vậy.

## 42. Tình huống M — PMTU black hole trên tunnel làm response lớn treo

**Bối cảnh:** Container gửi GET nhỏ trả HTTP 200, tải response lớn qua VPN/overlay treo. TCP handshake, route và MASQUERADE bình thường; server thấy TCP retransmission các segments lớn. Router trung gian muốn báo **ICMP Packet Too Big/Fragmentation Needed** nhưng policy chặn chiều quay về.
 
**Giải thích:** phù hợp **Path MTU Discovery failure**, không phải mọi bytes đều bị bridge drop. Với IPv6 router không fragmentation forwarded packets; sender cần biết path MTU qua PTB. MTU veth/bridge khác với effective tunnel MTU có thể làm vấn đề phức tạp.
 
**Đo tiếp:** packet sizes, MSS, tunnel overhead, IPv4 DF/ICMP Type3 Code4 hoặc ICMPv6 Type2, capture gateway trước/sau tunnel; server/application log để loại backend stall. Không sửa MTU toàn host hoặc bật ICMP toàn diện thiếu policy.

## 43. Tình huống N — Có `FORWARD ACCEPT` nhưng policy khác chặn return

**Bối cảnh:** Một rule iptables/nftables cho outbound bridge subnet `ACCEPT` và counter tăng. TCP SYN xuất hiện ở host WAN, SYN-ACK cũng quay về host, nhưng container timeout. Một security chain ở hook khác có rule drop packets từ WAN tới bridge hoặc conntrack state đã mất.
 
**Giải thích:** một `ACCEPT` trên một chain **không bắt buộc là verdict cuối trong toàn dataplane**, nhất là có nhiều base chains/hook priorities, XDP/TC/eBPF hoặc host security tooling. `Docker firewall allow` không tự đảm bảo return path.
 
**Đo tiếp:** ruleset backend thực, counters theo **source/destination/conntrack state cả hai chiều**, reverse NAT mapping, bridge/veth pcap và log firewall. Đề xuất cụ thể rule có owner, scope, audit và rollback; không xóa hết `FORWARD` policy.

### 43.1. Tổng hợp 14 ca theo ranh giới

| Ca | Ranh giới nghi vấn | Bằng chứng quyết định nên có |
| --- | --- | --- |
| A | Chọn sai bridge | Docker inspect network/bridge và veth master |
| B | Container→bridge L2 | iflink↔ifindex, bridge membership, ARP/ND |
| C | Host forwarding | Bridge có SYN, WAN không có, matching FORWARD drop |
| D | NAT/source address | WAN SYN dùng private source, return route không phù hợp |
| E | Return path | WAN có SYN-ACK, container không có; conntrack/filter |
| F | DNS | `127.0.0.11` query/forward, IP connect đối chứng |
| G | IPAM/VPN overlap | Container connected route chọn L2 thay vì VPN |
| H | Ingress vs egress | Published port tốt, outbound FORWARD/SNAT fail |
| I | Rootless backend | Không có rootful docker0 nhưng user-space network path |
| J | Desktop VM | Điểm capture desktop không nhìn inner veth/bridge |
| K | Host listener | Service chỉ bind loopback, không bind bridge IP |
| L | IPv6 | `curl -4` tốt, `-6` fail, route/ND/forwarding riêng |
| M | PMTU | Large payload fail; ICMP PTB/tunnel MSS |
| N | Firewall layering | One allow rule hit, other hook/return path drop |


## 44. Bài thực hành tổng hợp: một container, ba điểm bắt gói, hai chiều

### 44.1. Mục tiêu và điều kiện tiên quyết

Bạn đang ở **lab Linux Docker Engine rootful** có user-defined bridge (không phải rootless/Desktop/overlay), có quyền quan sát **một container A** và host. Host được cấu hình với uplink tới **server test HTTPS đọc-only**. Docker network không phải internal-only và theo thiết kế có outbound NAT. Người học **không thay bất kỳ cấu hình nào**: chỉ đọc thông tin, gửi một GET an toàn tới endpoint test và thu lượng packet nhỏ nếu được phép.
 
Mục tiêu là trả lời được:
 
- Đâu là bridge thật của container, đâu là veth host peer của `eth0`?
- Container chọn source/default route và neighbor gateway nào?
- SYN đi được tới điểm nào? Sau NAT source IP/port có đổi không?
- SYN-ACK có quay về qua host FORWARD/reverse NAT đến container không?
- DNS/TLS/HTTP có thành công, và nếu không thì lỗi ở layer nào?
 
### 44.2. Bước 1 — Khóa phạm vi và ghi cấu hình

```bash
# Ở đúng Docker Engine Linux host:
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
docker context show
docker inspect --format \
  'running={{.State.Running}} pid={{.State.Pid}} network_mode={{.HostConfig.NetworkMode}}' \
  <container>
docker inspect --format '{{json .NetworkSettings.Networks}}' <container>
docker network inspect app_net
ip -d link show type bridge
bridge link show
ip -4 route show table all
ip -4 rule show
sysctl net.ipv4.ip_forward
```
 
Ghi snapshot những giá trị vừa quan sát, không gửi raw inspect output ra ngoài vì có container names/internal IP. Nếu Docker network driver không phải `bridge` hoặc rootless/VM, **dừng và chuyển runbook topology tương ứng**.

### 44.3. Bước 2 — Ghép veth và gateway

Giả định:
 
```text
Docker network: app_net
  Driver=bridge Internal=false
  IPAM subnet=172.18.0.0/16 gateway=172.18.0.1
  Linux bridge=br-app

Container A:
  eth0 ifindex=5 iflink=27
  IP 172.18.0.2/16
  default via 172.18.0.1 dev eth0

Host:
  vethc01 ifindex=27 iflink=5, master br-app
  br-app IPv4 172.18.0.1/16
  ens192 IPv4 192.0.2.10/24
```
 
Các con số là **dataset mô phỏng**. Trong máy thật, dùng `nsenter` hoặc `docker exec` được cấp quyền để thấy đúng `iflink` và container route. Nếu eth0 iflink không tương ứng host veth ifindex, kiểm container restart/netns identity trước khi quy lỗi.

### 44.4. Bước 3 — Ghi một request và log ứng dụng

```bash
# Chỉ khi container đã có curl, đã duyệt endpoint GET read-only:
docker exec <container> curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```
 
Ghi **curl exit code/stderr**, peer IP thực (có thể CDN/proxy), local source IP/port, HTTP version và request ID nếu có. Không giả định request ID tồn tại hay HTTP 200 luôn là kết quả nghiệp vụ; nếu endpoint trả 3xx/4xx/5xx, kiểm DNS/TLS/HTTP response source theo scope.

### 44.5. Bước 4 — So packet tại veth, bridge và host WAN

Trên host, nếu được quyền và đã giới hạn duration/packet count, bắt **đồng thời** tại ba điểm cùng cửa sổ. Không chạy lần lượt rồi dùng ba requests khác nhau như cùng một flow.
 
| Mốc | Container/veth | Bridge | WAN | Ý nghĩa |
| --- | --- | --- | --- | --- |
| t=0 ms | C SYN source 172.18.0.2:51422 | Có cùng SYN | Có SYN source 192.0.2.10:41000 | Container→WAN và SNAT có bằng chứng |
| t=18 ms | — | — | SYN-ACK tới host WAN | Remote hoặc middlebox đã trả |
| t=19 ms | SYN-ACK đã reverse NAT tới 172.18.0.2 | SYN-ACK | — | Return path đến container hoạt động |
| t=20 ms | Client ACK | ACK | ACK sau SNAT | TCP handshake hoàn tất |
| t=32 ms | ClientHello/TLS app data | Gói đi qua | Gói đã SNAT | TLS bytes có mặt trên wire |
| t=180 ms | TLS app data chiều về | Gói nhận | WAN reply | Có encrypted response bytes, chưa biết HTTP status chỉ từ pcap |
 
**Đây chỉ là timeline minh họa**, không phải số liệu đo thực. SYN/ACK/SEQ/port/capture timestamps phải đến từ pcap cùng flow; nếu TCP proxy terminate connection, các TCP SEQ không cần giống nhau hai phía proxy. HTTP status/URI của HTTPS không thấy trong pcap mã hóa nếu không giải mã hợp lệ; phải dùng client/app log.

### 44.6. Bước 5 — Phân tích bốn kết quả giả định

**Kịch bản 1:** bridge có SYN, WAN không có; `FORWARD` drop rule match flow tăng. Kết luận tạm: **host forwarding policy** ở ranh giới bridge→WAN; chưa kiểm được app layer.
 
**Kịch bản 2:** bridge có SYN, WAN có SYN với source `172.18.0.2`; server ở Internet không có route về container subnet. Kết luận tạm: **SNAT/routed network mismatch**, cần owner xác nhận NAT mode/return route.
 
**Kịch bản 3:** WAN đã thấy SYN-ACK, bridge không thấy reply và conntrack state không phù hợp. Kết luận tạm: **return-path NAT/filter/route**; remote đã trả TCP, không quy remote server timeout.
 
**Kịch bản 4:** container hoàn thành TCP/TLS, `curl` báo HTTP 403. Kết luận: **HTTP responder từ chối theo policy/auth**; kiểm WAF/gateway/app logs và request ID, không sửa bridge hay NAT chỉ vì status 403.

### 44.7. Bước 6 — Đối chứng an toàn

Giữ nguyên cùng container, DNS answer/peer, source network, protocol, method và test duration khi có thể. So:
 
- Rootful Docker container test vs host-originated `curl` **nhưng ghi rõ OUTPUT khác FORWARD**.
- Container IP literal/forced resolver target vs hostname **chỉ trong lab và giữ TLS hostname verification** để tách DNS.
- IPv4 vs IPv6 khi network đúng dual-stack.
- Một GET thành công vs timeout cùng endpoint với request IDs và packet traces khác nhau.
 
**Không kích hoạt stress test, restart container/daemon hoặc thay firewall/NAT trong bài thực hành**. Nếu owner duyệt chỉnh sửa, mở **run ID mới** và chụp lại cấu hình + packet cùng conditions; không ghi đè pcap/baseline.

## 45. Bài tập có đáp án

### Bài 1 — `docker0` có nghĩa container chắc đang nối vào nó không?

Một container thuộc network `orders_net`, host `docker0 UP`. **Đáp án:** không; user-defined bridge thường có Linux bridge riêng. Cần `docker inspect`/`docker network inspect`, veth master mapping và IPAM.

### Bài 2 — Phân biệt Linux bridge và veth

Trong container `eth0@if27`, host `vethc01` có ifindex 27, master `br-app`. **Đáp án:** `eth0` và `vethc01` là hai đầu cặp veth; `br-app` là L2 switch mà host peer gắn vào. `iflink=27` không phải IP address hay TCP port.

### Bài 3 — Container có IP nhưng không có default route

`ip addr` có `172.18.0.2/16` nhưng `ip route` chỉ có connected route. **Đáp án:** packet ngoài subnet có thể không có đường; kiểm `Internal` network, Docker IPAM/gateway/route design. Nếu internal-only là đúng chủ ý, không tự thêm default route.

### Bài 4 — ARP neighbor `INCOMPLETE`

Container có default via `172.18.0.1`, neighbor `INCOMPLETE`. **Đáp án:** nghi ARP/gateway L2; kiểm host veth peer, bridge port, ARP request/reply, interface/link, gateway IP. Không ưu tiên NAT Internet khi gateway MAC chưa resolved.

### Bài 5 — Ping gateway tốt nhưng Internet không

**Đáp án:** ping gateway thường kiểm container→host local path; Internet egress qua **host FORWARD/NAT/route**. Cần SYN/UDP ở bridge và WAN, không tự coi ping gateway là proof.

### Bài 6 — Forwarding flag bật là đủ chưa?

Host `net.ipv4.ip_forward=1`, container vẫn không ra Internet. **Đáp án:** chưa; xem FORWARD firewall, routing policy, NAT/conntrack, uplink/return, DNS/TLS/HTTP.

### Bài 7 — INPUT accept nhưng container traffic fail

Host firewall INPUT accept, FORWARD drop. **Đáp án:** container→Internet thường đi **FORWARD**, không host INPUT. Kiểm đúng hook, state và NAT backend.

### Bài 8 — SNAT source port có cần đổi không?

Container source port 51422, WAN source host port cũng 51422. **Đáp án:** có thể đúng; MASQUERADE/SNAT có thể giữ port nếu không va chạm. Kiểm source IP, conntrack tuple và packet flow, không bắt buộc PAT đổi port.

### Bài 9 — Published port có giúp outbound không?

Container gọi Internet timeout; người vận hành đề nghị `docker run -p 8080:80`. **Đáp án:** published port là ingress mapping host→container, không phải điều kiện outbound egress; không giải quyết thiếu FORWARD/SNAT/DNS.

### Bài 10 — WAN có SYN nhưng source private

SYN tới external `198.51.100.20` còn source `172.18.0.2`, upstream không route subnet này. **Đáp án:** nghi thiếu SNAT hoặc thiết kế routed/no-NAT thiếu return route; xem Docker bridge gateway mode/NAT policy. Không thêm MASQUERADE bừa bãi trước khi xác nhận intent.

### Bài 11 — WAN nhận SYN-ACK, container không nhận

**Đáp án:** remote đã trả; ưu tiên reverse NAT/conntrack, FORWARD return policy, reverse route/bridge/veth, pcap coverage.

### Bài 12 — Docker `127.0.0.11` có phải host resolver?

**Đáp án:** đó thường là Docker embedded resolver trong container network namespace user-defined bridge. Host `127.0.0.11` không nhất thiết có service tương ứng. Đọc container resolv.conf và Docker/upstream DNS path.

### Bài 13 — Host DNS tốt, container DNS fail

**Đáp án:** host resolver/namespace/route khác container; kiểm 127.0.0.11, DNS query/response, Docker network and upstream DNS, search domains. Không suy host DNS tốt nghĩa container tốt.

### Bài 14 — Container IP thành công, hostname thất bại

**Đáp án:** nghi DNS hoặc hostname/IPv6 selection; kiểm resolver. Nếu test HTTPS theo IP literal, vẫn phải bảo toàn TLS hostname/SNI và certificate validation; không disable verification để gọi là success.

### Bài 15 — `-4` thành công, `-6` timeout

**Đáp án:** sự khác biệt theo IP family. Kiểm Docker IPv6 enablement, container route, gateway, host forwarding/ND/PTB, upstream route/firewall và actual AAAA; không tắt IPv6 production theo phỏng đoán.

### Bài 16 — Rootless không thấy `docker0`

**Đáp án:** có thể bình thường do user-space networking backend; xác định daemon/rootless mode và điểm đo. Không tự chuyển rootful để sửa.

### Bài 17 — Docker Desktop pcap không thấy veth

**Đáp án:** Linux bridges có thể nằm trong VM; capture trên OS desktop không nhìn inner interface. Kiểm Docker context và VM boundary, không nói veth chưa được tạo chỉ từ OS physical NIC.

### Bài 18 — Bridge đúng, veth đúng, corporate host mất kết nối

Docker subnet và VPN đều `172.18.0.0/16`. **Đáp án:** nghi subnet overlap/connected route ưu tiên path sai; so `ip route get` container/host và IPAM policy, xử lý bằng migration có owner.

### Bài 19 — TCP/443 handshake tốt, HTTP 403

**Đáp án:** có HTTP responder từ chối; kiểm WAF/authz/gateway/app logs và request ID, không tự coi bridge/NAT hỏng.

### Bài 20 — HTTP/1.1 200 nhưng response body bị cắt

**Đáp án:** status 200 chưa đủ chứng minh transfer thành công; xem Content-Length/framing, client exit, TCP FIN/RST, proxy/backend logs.

### Bài 21 — Host qdisc drops tăng 30 trong test

Có thể kết luận 30 packets của container A bị drop? **Đáp án:** không; counter có thể aggregate nhiều flows, qdisc stage khác. Cần cùng time/counter epoch, per-flow pcap, source/dest/DSCP and app metrics.

### Bài 22 — Conntrack count thấp cuối test

`nf_conntrack_count` thấp ở hai snapshots nhưng log báo table full giữa. **Đáp án:** count là gauge, có thể peak rồi giảm. Cần time series, conntrack -S/insert failed, không flush state.

### Bài 23 — MTU nhỏ thì phải sửa Docker bridge?

Response lớn treo trên VPN, ICMPv6 PTB bị chặn. **Đáp án:** nghi PMTU/tunnel overhead và return ICMP; sửa bridge MTU không phải mặc định đúng. Cần size/DF/MSS, tunnel path, security-approved policy.

### Bài 24 — `ss -lntup` không thấy published port

Docker hiển thị `HostPort=8080` nhưng host không có process listen. **Đáp án:** Docker có thể dùng kernel DNAT chứ không userland proxy listener. Kiểm published mapping, NAT/backend rules, external path và firewall.

### Bài 25 — Kết luận khi thiếu packet trong một capture

Bridge có SYN, WAN pcap không có; WAN capture chỉ dùng `tcp dst port 443`. **Đáp án:** filter này có thể bắt outbound SYN nhưng không bắt reply (`src port 443`). Nếu đang kết luận mất outbound SYN, cần kiểm filter/IP NAT/capture drops/timestamps/interface; **không có packet trong pcap không tự chứng minh drop**.

### Bài 26 — Một ACCEPT rule hit tăng nhưng connection timeout

**Đáp án:** ACCEPT tại một hook không đảm bảo các hooks/policies còn lại cho phép; kiểm conntrack return, NAT, route, XDP/TC/nft priorities và peer logs.

### Bài 27 — `network_mode: host` không có container veth

**Đáp án:** trên Linux host networking mode, container dùng host network namespace, thường không có cặp veth/bridge riêng. Dùng host socket/route/firewall logs; không coi missing veth là lỗi.

### Bài 28 — Chạy lại sau sửa có quyền thế nào?

Một thay đổi firewall đã được phê duyệt, một GET thành công. **Đáp án:** ghi revision/owner/rollback, run ID mới, capture cùng container→host→WAN/return, kiểm DNS/TCP/TLS/HTTP và flows khác, lặp phù hợp giờ tải; không coi một HTTP 200 là bằng chứng mọi path khỏe.


## 46. Câu hỏi thường gặp khi chẩn đoán Docker bridge

### 46.1. Container gọi `127.0.0.1:8080` không thấy service đang chạy trên host — tại sao?

Trong container bridge network namespace, `127.0.0.1` thường là **loopback của chính container**, không phải host. Nếu service trên host chỉ bind `127.0.0.1`, container gọi host bridge gateway IP cũng không tự vào listener ấy. Muốn container được phép truy cập host service, phải xác định **host bind address, network path/firewall/identity policy** theo thiết kế; không bind tất cả interfaces bừa bãi. `network_mode: host` và Docker Desktop có semantics khác, nên xem mode trước.

### 46.2. Sao `ping` host gateway được mà HTTPS ngoài Internet không?

Ping gateway kiểm local L2/L3 tới host bridge gateway; Internet còn cần **host FORWARD**, NAT/conntrack, uplink route, return path, DNS, TCP/TLS và HTTP. Ping cũng dùng ICMP, có thể bị ưu tiên/chặn khác TCP/443. Bắt một flow với đúng remote IP và xem packet ở veth, bridge, WAN hai chiều để xác định ranh giới.

### 46.3. Không thấy `DOCKER-USER` có phải Docker firewall lỗi?

Không mặc định. Chain/hook Docker quản lý phụ thuộc firewall backend, Docker version và network mode. Kiểm `docker info`/host firewall backend cùng `nft -a list ruleset` hoặc `iptables -S` theo quyền; rootless/overlay/Desktop còn khác. Không tự tạo chain mang tên giống Docker hoặc tự flush ruleset để “khớp tài liệu”.

### 46.4. Một container có thể gắn nhiều bridge networks không?

Có thể, tùy runtime/driver policy. Container có thể có nhiều interfaces/IP addresses và route/source selection; DNS answers cũng phụ thuộc attachments/aliases. Vì vậy trước khi chọn một veth, phải đọc **tất cả NetworkSettings.Networks** và `ip route get` đúng destination. Nếu route thay lúc network attach/detach, snapshot trước/sau không còn cùng điều kiện.

### 46.5. Một request TCP bị retransmit có chứng minh bridge làm mất packet không?

Không. Retransmission có thể do mất data, mất TCP ACK ở chiều về, reordering, app/host capture thiếu packets hoặc middlebox. TCP `ACK` xác nhận byte ranges, **không xác nhận HTTP handler**. Cần client/server capture cùng connection, TCP SEQ/ACK, NAT mapping, capture drop statistics để khoanh đoạn có loss thật.

### 46.6. Có nên chạy `docker run --network container:<id> nicolaka/netshoot` để debug?

Đây là cách một số môi trường lab dùng tools trong **network namespace được chia sẻ**, nhưng **tạo thêm container/process**, chia sẻ network access của workload và có thể tăng rủi ro security/exposure. Không coi đây là read-only tuyệt đối hoặc khuyến nghị mặc định trên production. Ưu tiên Docker metadata, ứng dụng logs và `nsenter` read-only khi được quản trị phê duyệt; mọi debug container phải qua chính sách images, permissions, artifacts và cleanup của tổ chức.

### 46.7. Docker network `Internal=true` có phải sự cố?

Chưa chắc. Mạng internal-only có thể được thiết kế để hạn chế egress. Nếu container cũng gắn network khác có đường ra, app có thể dùng route đó. Cần xác nhận **intended architecture** từ owner và source route; đừng “sửa” bằng cách tắt isolation hoặc attach thêm public bridge thiếu approval.

### 46.8. Container DNS trả kết quả, vì sao vẫn timeout?

DNS chỉ giải quyết tên→địa chỉ. TCP SYN có thể mất, route/NAT sai, IPv6 unreachable, TLS certificate/SNI fail, proxy ACL chặn hoặc backend service đang quá tải. Ghi DNS answer và actual peer, sau đó đo connect/TLS/HTTP theo chiều, dùng pcap/request IDs để khoanh.

### 46.9. Nếu Docker container có IP `172.18.0.2`, liệu remote phải thấy chính IP đó?

Không khi mạng dùng SNAT/MASQUERADE ra ngoài; remote thường thấy host WAN IP (hoặc upstream NAT/proxy). Trong mô hình routed/no-NAT, remote có thể thấy container IP nếu upstream có route và policy. Đừng giả định source IP không thay hoặc port luôn đổi; kiểm NAT mode và packet capture thật.

### 46.10. Vì sao `docker port` báo mapping nhưng bên ngoài không truy cập được?

Port publishing chỉ là cấu hình mapping; external path còn gồm host bind address, firewall/ACL/security group, router/NAT, userland proxy hoặc kernel DNAT, container listener, app protocol và DNS. Một số môi trường Docker Desktop còn có VM port-forward layer. Kiểm từng ranh giới với packet/log, không gán toàn bộ cho bridge.

### 46.11. Vì sao `docker exec <container> ip` báo command not found?

Image có thể minimal/distroless, không đóng gói `iproute2` hoặc shell. Đó **không phải bằng chứng networking hỏng**. Dùng Docker inspect hoặc authorized host `nsenter --net ip ...`, vẫn cần chú ý namespace/host identity và quyền. Không cài mới tools vào production image chỉ để thuận tiện.

### 46.12. Khi nào có thể coi bài điều tra đã đủ?

Khi đã chỉ rõ **container/netns/network mode**, veth/bridge nếu áp dụng, IP route/neighbor, host forwarding/NAT, packet hai chiều hoặc giới hạn capture, DNS/TLS/HTTP outcome; có **mức chắc chắn của kết luận**, owner, các giả thuyết còn mở và bước đo lại sau thay đổi được phê duyệt. Đủ để giao cho owner xử lý không có nghĩa đã có quyền thay đổi.

## 47. Mẫu biên bản điều tra và minh họa kết luận

Một báo cáo tốt có thể đọc lại sau nhiều ngày mà không cần hỏi “bạn đang bắt ở đâu?” hoặc “`tcp.stream=4` thuộc file nào?”:
 
```text
Incident ID / UTC timestamp + timezone:
Service=NETWORK_TROUBLESHOOTING / symptom / affected user scope:
Container name/ID (redacted for sharing), running/PID:
Docker daemon host/context, rootful/rootless/Desktop, OS/kernel:
Network mode, Docker network ID/driver, Internal, IPAM subnet/gateway:
All NetworkSettings.Networks attachments, IPv4/IPv6:
Container netns ID, eth0 ifindex/iflink, link/IP/MTU:
Host veth peer name/ifindex/iflink/master:
Host Linux bridge name/IP and bridge VLAN/FDB context:
Container route/rules/source to real destination:
Host routing tables/rules, uplink, VRF/VPN, IPv4/IPv6 forwarding:
Nftables/iptables backend, FORWARD policy/hook/priority:
NAT/MASQUERADE config, pre-NAT and post-NAT tuples:
Conntrack original/reply tuples, current count/limit, state:
Container DNS resolver, 127.0.0.11 if present, effective answers:
Actual remote peer/proxy, TCP/UDP port, SNI/HTTP version:
Authorized probe type/method, max requests/timeouts/packet budget:
Start/end time, client exit code, DNS/connect/TLS/HTTP timings:
Capture points: container/veth/bridge/host WAN/remote:
Per-capture interface, snaplen, filter, packet count/dropped count:
TCP SYN/ACK/SEQ or UDP sequence, direction, NAT translation:
Last observed packet and first point where absent:
ICMP errors/PMTU, interface/qdisc/firewall counters:
Request ID/trace ID, proxy/backend app logs if applicable:
Topology assumptions and exception checks (rootless/Desktop/overlay):
Evidence gathered vs hypothesis vs unknown; clock offsets:
Security handling: redaction, retention, permissions:
Owner, approved change scope, rollback, post-change validation:
```

### 47.1. Kết luận tốt — có bằng chứng và giới hạn

> “Container A dùng Docker bridge network `app_net`, IP `172.18.0.2/16`, gateway `172.18.0.1`; `eth0` iflink=27 khớp host vethc01 ifindex=27, master `br-app`. Trong lần GET read-only tới `198.51.100.20:443`, TCP SYN xuất hiện trên host veth và bridge, nhưng không thấy trên `ens192` trong cửa sổ capture đã kiểm capture dropped packets. Host có route ra WAN và `net.ipv4.ip_forward=1`. Firewall `FORWARD` rule match traffic source `172.18.0.0/16` và TCP/443 có drop counter tăng theo đúng khoảng thử. Dữ kiện hỗ trợ mạnh giả thuyết policy forwarding chặn container egress trước NAT/WAN. Tuy nhiên chưa xác định mọi flow khác có cùng vấn đề; cần owner của firewall kiểm chain/hook/priority và triển khai thay đổi hẹp có rollback, sau đó xác minh SYN/SYN-ACK và HTTPS ứng dụng hoàn tất.”

Kết luận này **không** suy packet loss từ một số counter duy nhất: nó ghép **cấu hình + packet + rule + thời gian + scope**. Nếu chỉ có pcap một phía và filter chưa được kiểm, phải hạ mức tin cậy.

### 47.2. Kết luận chưa đạt

> “`docker0 UP` nên Docker network tốt. Container không vào Internet do Linux firewall; hãy `iptables -F`, xóa mạng rồi tạo lại.”

Sai vì chưa chắc container dùng `docker0`, chưa quan sát veth/bridge/WAN/return path, chưa phân biệt DNS/TLS/app và đề xuất thao tác nguy hiểm có thể gây outage toàn host hoặc phá isolation.

### 47.3. Bàn giao đúng trách nhiệm

Nếu đã khoanh lỗi tại **Docker network attachment/veth**, giao owner Docker/CNI/runtime; nếu tại **host NAT/FORWARD**, giao owner host security/network; nếu tại **WAN/VPN/ISP**, giao owner routing; nếu tại **DNS**, giao owner resolver/platform; nếu tại **TLS/WAF/HTTP/gRPC**, giao owner application/edge. Không tự yêu cầu mọi nhóm “xem lại mạng”: gửi **mốc packet cuối, điểm không thấy, tuples và log liên quan**.
 
## 48. Checklist hoàn thành và thông điệp cuối

Một bài điều tra **bridge, veth và đường ra ngoài qua máy chủ** đủ chất lượng khi:
 
1. **Xác định đúng Docker daemon/host/context**, rootful Linux bridge hay rootless/Desktop/host/overlay/macvlan để dùng đúng topology.
2. **Đọc đúng container/network attachment**, Driver, IPAM subnet/gateway, `Internal` và network mode, không suy từ tên `docker0`.
3. **Xác minh network namespace và ifindex/iflink**, ghép `eth0` container với veth host peer và Linux bridge master cùng thời điểm.
4. **Xác minh L2/neighbor**, link state, bridge port/FDB/VLAN, ARP hoặc IPv6 ND đến gateway; hiểu ping gateway chỉ kiểm local path.
5. **Xác minh container routing**, source IP và default/connected routes cho đích thực, phát hiện nhiều interfaces, IPv6/IPv4 selection hoặc overlapping VPN subnet.
6. **Xác minh host routing/forwarding**, uplink/interface, policy routing, VRF và host `ip_forward` đúng context; host OUTPUT khác container FORWARD.
7. **Đọc firewall backend thực**, rule/hook/priority, state, counters, không cho rằng một ACCEPT hoặc `DOCKER-USER` mô tả toàn bộ.
8. **Đọc NAT và conntrack**, source/port trước/sau MASQUERADE, original/reply mapping và return path; không mặc định mọi bridge NAT hoặc every published port hỗ trợ egress.
9. **Phân biệt DNS**, container resolver/`127.0.0.11` và host DNS; kiểm query/answer trước khi quy DNS timeout cho TCP.
10. **Đo TCP/TLS/HTTP có giới hạn**, thực tế peer/IP/port, errno, exit code, status, SNI/cert, timings và request ID; không kết luận TCP ACK là HTTP success.
11. **Bắt packet có định vị**, trên veth/bridge/WAN/remote khi được phép, hai chiều, đúng flow/timestamps/filter/snaplen, kiểm capture drops, offload và NAT translations.
12. **Tính counters trước/sau đúng epoch**, biết drop ở NIC/qdisc/conntrack có thể là aggregate, không gán cho một GET khi thiếu per-flow chứng cứ.
13. **Kiểm ngoại lệ**: Docker Desktop VM, rootless user-space stack, host/none, overlay, IPv6 routed/NAT, published ports, MTU/PMTUD và cross-network isolation.
14. **Giữ an toàn và không thay đổi ngẫu nhiên**: không flush firewall/conntrack, restart Docker, gắn debug container privileged, sửa IPAM/MTU/VLAN hoặc mở port theo đoán.
15. **Có báo cáo tái hiện được**: triệu chứng/đường đi, packet ở ranh giới cuối, giả thuyết có thể bác bỏ, dữ liệu thiếu, chủ sở hữu và validation/rollback sau thay đổi được duyệt.

**Điều cần nhớ:** Trong cấu hình rootful Linux bridge, **container `eth0` nối qua veth tới Linux bridge, packet ngoài subnet đi vào host L3 forwarding, có thể được NAT qua host uplink, rồi reply phải quay về đúng conntrack/route và veth**. Mỗi điểm là một ranh giới cần quan sát — không phải một toggle để thử thay. Với **NETWORK_TROUBLESHOOTING**, hãy luôn kiểm network mode trước, ghép packet và log theo hai chiều, dùng phép thử nhỏ có kiểm soát và chỉ thay đổi khi bằng chứng đã khoanh đúng nguyên nhân.
