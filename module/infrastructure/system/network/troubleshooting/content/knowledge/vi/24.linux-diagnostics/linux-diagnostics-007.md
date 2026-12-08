# Kiểm tra network namespace và dùng đúng ngữ cảnh tiến trình

## 1. Vì sao host báo mạng khỏe nhưng ứng dụng Linux vẫn timeout?

Một dịch vụ API chạy trong container trên máy Linux. Quản trị viên đăng nhập vào node và thấy:

~~~bash
ip -br addr
ip route get 203.0.113.30
ss -lntp
curl --connect-timeout 3 https://api.example.test/health
~~~

Kết quả đều có vẻ bình thường: node có default route, host kết nối HTTPS được, và một service trên node đang listen cổng 8080. Tuy nhiên tiến trình API thực trong container báo `Network is unreachable` khi gọi outbound, còn người dùng nhận `Connection refused` khi gọi `127.0.0.1:8080` từ host.

Điều này không nhất thiết là mâu thuẫn. **Các lệnh chạy ở host kiểm tra network namespace của chính tiến trình chạy lệnh**, không tự kiểm tra namespace của API. Container có thể sở hữu interface `eth0`, loopback, route, firewall và socket table riêng. Một listener `127.0.0.1:8080` trong container không phải listener `127.0.0.1:8080` của host.

Bài nằm trong chương **Chẩn đoán Linux** của module **NETWORK_TROUBLESHOOTING**. Phù hợp mục tiêu module, ta sẽ bắt đầu bằng triệu chứng và phạm vi ảnh hưởng, kiểm tra IP, routing, DNS, TCP, TLS và HTTP trong **đúng ngữ cảnh tiến trình**, đối chiếu packet/log để xác định ranh giới lỗi thay vì đổi cấu hình theo phỏng đoán.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích Linux **network namespace (netns)** cô lập những thành phần mạng nào và thành phần nào **không** thuộc netns.
2. Xác định netns của một tiến trình bằng `/proc/PID/ns/net`, phân biệt **PID host, PID trong container, thread ID và inode của namespace**.
3. Phân biệt named namespace do `ip netns` quản lý với anonymous namespace do container runtime/CNI tạo.
4. Dùng `nsenter --target PID --net` và `ip netns exec NAME` đúng mục đích, hiểu giới hạn vì **mount namespace, DNS files, PID namespace và environment** không tự thay đổi cùng.
5. Kiểm interface, route/policy route, socket/listener, DNS resolver, ICMP/TCP/TLS/HTTP, netfilter và packet capture **ở đúng netns**.
6. Đối chiếu pod/container với host veth, bridge, CNI, tunnel, NAT, service mesh, proxy, VRF và `hostNetwork` mà không nhầm các kiểu cô lập.
7. Viết giả thuyết có thể bác bỏ, chọn phép đo đối chứng và đưa ra báo cáo điều tra có bằng chứng, giới hạn và phương án thay đổi an toàn.

> **Phạm vi an toàn:** `api.example.test` và các địa chỉ thuộc `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là ví dụ tài liệu. Các IP `10.40.0.0/16` chỉ mang tính mô phỏng mạng nội bộ. Chỉ xem namespace, process và bắt gói trên host/cluster được cấp quyền; không thay route, DNS, iptables/nftables, CNI, firewall, container privileges hoặc PID/netns mappings khi chưa được phê duyệt.

## 2. Network namespace là gì, cô lập đến đâu?

Linux network namespace là ngữ cảnh kernel chứa một tập **tài nguyên mạng logic**. Mỗi namespace có thể có:

- Network devices/links nhìn thấy bên trong: `lo`, `eth0`, `veth`, bridge, tunnel hoặc các interface được di chuyển vào đó.
- IPv4/IPv6 addresses, routing tables, policy-routing rules và những network configuration liên quan.
- Socket/address/port binding theo namespace: cùng `127.0.0.1:8080` có thể có listeners độc lập ở hai namespaces.
- Netfilter rules, connection tracking và những network stack settings được namespaced tùy kernel/feature.
- Neighbor/ARP/IPv6 ND information, network interface statistics và một số network-related `/proc/sys/net` settings.

**Network namespace không phải một VM**: các namespaces vẫn dùng chung Linux kernel, hardware/resources bên dưới và có thể được nối bằng veth/bridge/tunnel. Netns cũng **không tự cô lập files, hostname, PID, cgroup, environment hoặc process user identity**.

### 2.1. Hình dung nhiều ngữ cảnh trên cùng host

~~~mermaid
flowchart LR
    subgraph H["Host network namespace"]
      HLO["lo: 127.0.0.1"]
      HV["veth-host"]
      BR["bridge/CNI/NAT"]
      NIC["physical NIC"]
      HV --> BR --> NIC
    end
    subgraph P["Pod/Container network namespace"]
      PLO["lo: 127.0.0.1"]
      PE["eth0: 10.40.2.21"]
      PLO --- PE
    end
    PE <-->|"veth pair"| HV
    NIC --> WAN["WAN / backend"]
~~~

Nếu `curl http://127.0.0.1:8080` chạy **trên node** mà `curl` tương ứng trong **pod** trả 200, điều ấy có thể hoàn toàn hợp lý: hai lệnh đến **hai loopback namespaces khác nhau**.

### 2.2. Bảng cái gì thuộc namespace nào?

| Thành phần | Network namespace? | Ngữ cảnh cần kiểm |
| --- | --- | --- |
| `ip addr`, `ip link`, `ip route` | **Có** | Netns của tiến trình gọi `ip` |
| TCP/UDP local sockets, port bindings | **Có** theo socket netns | Socket nằm trong namespace nào |
| `127.0.0.1` và `::1` | **Có** | Loopback của netns hiện tại |
| `ip rule` và route selection | **Có**, ngoài ra có mark/VRF | Netns, source, mark, table, VRF |
| `nft`/`iptables`/conntrack | Thường per-netns | Policy tại chính netns và các netns trung gian |
| `/etc/resolv.conf`, `/etc/hosts` | **Không chỉ do netns** | Mount namespace/root filesystem và runtime config |
| `/etc/nsswitch.conf`, NSS libraries | **Không chỉ do netns** | User-space/mount/runtime của tiến trình |
| Process PID | PID namespace riêng | Host PID khác PID nhìn trong container |
| DNS cache của ứng dụng | Theo application/process | Runtime, proxy, DoH/DoT, caching |
| HTTP/TLS proxy configuration | App/environment/config | Không suy từ địa chỉ IP node |
| Container CPU/memory limits | Cgroup namespace/cgroups | Có thể ảnh hưởng latency nhưng không tạo route |

Điểm cần nhớ: **đúng netns là điều kiện quan trọng nhưng chưa đủ để tái hiện hoàn toàn ngữ cảnh ứng dụng**.

### 2.3. Netns khác VRF

**VRF (Virtual Routing and Forwarding)** trên Linux thường được hiện thực bằng VRF device và routing table/policy **bên trong một network namespace**; nó **không đồng nghĩa** tạo thêm netns. Một tiến trình trong host netns nhưng bind vào interface/VRF cụ thể có thể dùng route khác một `ip route get` không kèm context.

Trong sự cố routing, phải phân biệt:

- Sai **network namespace**;
- Đúng netns nhưng sai **source address/route table/VRF/fwmark/UID rule**;
- Đúng route nhưng ứng dụng dùng proxy hoặc socket đã được bind vào device khác.

## 3. Tiến trình, thread, socket và network namespace

### 3.1. Tiến trình chạy lệnh ở netns nào?

Một tiến trình Linux có tham chiếu tới network namespace. Khi bạn chạy `ip route` từ shell, nó đọc **namespace của chính shell/command**, không tự tìm namespace của dịch vụ đang lỗi.

~~~bash
# Dùng trên host đang được phép điều tra
readlink /proc/self/ns/net
readlink /proc/1/ns/net
~~~

Ví dụ output giả định:

~~~text
net:[4026531840]
net:[4026531840]
~~~

Cú pháp `net:[...]` biểu diễn namespace object/inode được kernel xuất qua namespace filesystem. **Giá trị là định danh phục vụ đối chiếu trong hệ thống/thời điểm đang kiểm**, không phải IP, Linux interface index, TCP socket ID hay định danh toàn cầu qua reboot.

**Chú ý `/proc/1`:** nếu lệnh chạy trong một container có PID namespace riêng, PID 1 có thể là init process **của container**, không phải PID 1 của host. Không lấy `/proc/1/ns/net` để xác định “host netns” khi chưa biết ngữ cảnh shell hiện tại.

### 3.2. PID nhìn từ host khác PID trong container

Ví dụ, một process có PID **1** trong container nhưng được host runtime hiển thị là PID **24680**. Lệnh:

~~~bash
# Giả sử 24680 là PID được xác minh trên host
PID=24680
readlink /proc/"$PID"/ns/net
~~~

sẽ tra **host-visible PID** theo `/proc` của nơi bạn đang chạy. Nếu nhầm PID 1 của container thành PID 1 host rồi dùng `nsenter -t 1 -n`, bạn có thể kiểm sai namespace mà output vẫn rất hợp lý.

Đối chiếu PID bằng nguồn có quyền như runtime metadata hoặc `ps -eo pid,comm` và lifecycle của process. Tránh dùng `pgrep -af` trên production nếu CLI arguments có thể chứa tokens/secrets. **PID được tái sử dụng**; nếu thời gian điều tra kéo dài, kiểm PID + process start time/container identity và namespace inode trước mỗi phép so.

### 3.3. Đồng nhất network namespace bằng inode

~~~bash
# Ví dụ hai PID đã được xác minh
readlink /proc/24680/ns/net
readlink /proc/24681/ns/net
readlink /proc/self/ns/net
~~~

Ví dụ:

~~~text
/proc/24680/ns/net -> net:[4026532701]
/proc/24681/ns/net -> net:[4026532701]
/proc/self/ns/net  -> net:[4026531840]
~~~

Hai process 24680/24681 cùng `net:[4026532701]` trong lúc quan sát, khác shell `net:[4026531840]`. Đây là bằng chứng mạnh rằng chạy lệnh trực tiếp ở shell host **không kiểm được socket/routing của process ấy**.

Không kết luận hai PIDs thuộc cùng **application instance** chỉ từ namespace inode: nhiều containers trong cùng pod có thể chia sẻ netns, còn một hostNetwork pod chia sẻ host netns.

### 3.4. Namespace còn có thể khác theo thread

Ở các chương trình đặc biệt, các threads có thể dùng `setns()`/`unshare()` để đổi namespace theo yêu cầu kernel/capabilities. Khi nghi tình huống này, có thể đối chiếu:

~~~bash
# PID/TID chỉ là minh họa; thay bằng TID thực tế
readlink /proc/24680/task/24680/ns/net
readlink /proc/24680/task/24689/ns/net
~~~

**Đa số dịch vụ không cần xuống đến thread-level**, nhưng lưu ý: một process leader có thể không đại diện mọi thao tác mạng của các threads. Ngoài ra, **socket đã tạo trong một netns** có thể giữ liên hệ với namespace lúc nó được tạo ngay cả khi thread sau đó thay đổi netns hoặc file descriptor được chuyển cho process khác. Vì vậy nhìn `/proc/PID/ns/net` là điểm khởi đầu, không luôn là bằng chứng tuyệt đối về mọi socket đang dùng.

### 3.5. Netns có thể tồn tại khi process khác còn giữ tham chiếu

Network namespace sống khi còn tham chiếu từ process, socket, bind mount hoặc cơ chế khác. Không thấy một PID dự kiến **không tự chứng minh namespace đã biến mất**; ngược lại, một process exit/restart có thể tạo namespace mới cùng tên container/pod nhưng inode khác. Ghi thời điểm, inode và container/pod instance khi so các file capture trước/sau restart.

## 4. Named network namespace và anonymous network namespace

### 4.1. `ip netns list` chỉ liệt kê named namespaces đã được quản lý

~~~bash
# Đọc các namespace có tên mà iproute2 quản lý
ip netns list

# Nếu công cụ util-linux có:
lsns -t net
~~~

Một máy có thể chạy nhiều containers mà `ip netns list` **không hiển thị chúng**. Container runtimes/CNI thường giữ namespace bằng process reference hoặc bind mount tại vị trí riêng, không nhất thiết đăng ký named netns dưới đường mà `ip netns` dùng.

**Sai lầm thường gặp:** “`ip netns list` rỗng nên toàn bộ processes chạy host netns.” Điều đúng hơn: **không thấy named namespaces ở vị trí quản lý đó**, cần kiểm `/proc/PID/ns/net` của process mục tiêu.

### 4.2. `lsns` hỗ trợ khám phá nhưng không bảo đảm toàn cảnh

~~~bash
# Thông tin về các network namespaces mà process visibility cho phép
lsns -t net
~~~

Công cụ `lsns` thường suy từ các references/processes nhìn thấy qua `/proc`. Kết quả có thể thiếu do quyền hạn, PID namespace, container sandbox, inaccessible processes hoặc namespace chỉ còn tham chiếu không dễ thấy. Đừng coi output là bảng thống kê hoàn hảo mọi namespace kernel trong mọi bối cảnh.

### 4.3. `ip netns identify` và `ip netns pids` dành cho named namespaces

~~~bash
# Chỉ ví dụ khi named namespace blue đã tồn tại
ip netns identify 24680
ip netns pids blue
~~~

`ip netns identify PID` chỉ trả tên khi có named namespace tương ứng mà công cụ nhận biết. `ip netns pids blue` lấy processes gắn với tên `blue` theo cơ chế iproute2. Không thấy tên không bác bỏ inode khác host; một anonymous netns có thể không có alias trong `ip netns list`.

### 4.4. Không đồng nhất inode với NSID

Lệnh `ip netns list-id` (nếu dùng) có thể hiển thị **network namespace IDs** được kernel quản lý theo ngữ cảnh **namespace quan sát**. Các NSID ấy không phải global ID, không phải inode `net:[...]` và không phải pcapng interface ID. Luôn ghi nguồn/cách thu ID trong báo cáo.

## 5. Chọn đúng cách chạy lệnh trong network namespace

### 5.1. Dùng `nsenter -t PID -n` để vào netns của tiến trình

Trên host được cấp quyền, khi đã xác minh `PID`:

~~~bash
PID=24680

# Xem địa chỉ trong network namespace của PID này
sudo nsenter --target "$PID" --net -- ip -br addr

# Xem route và policy rules trong netns của PID
sudo nsenter --target "$PID" --net -- ip route show
sudo nsenter --target "$PID" --net -- ip -6 route show
sudo nsenter --target "$PID" --net -- ip rule show
sudo nsenter --target "$PID" --net -- ip -6 rule show

# Xem socket listeners và TCP connections trong netns
sudo nsenter --target "$PID" --net -- ss -lntup
sudo nsenter --target "$PID" --net -- ss -ntoi state established
~~~

**`nsenter --net` thay network namespace của lệnh mới** nhưng **không tự đổi mount namespace, PID namespace, user namespace, root filesystem, current working directory, environment, cgroup hoặc proxy settings**. Điều này là nguyên nhân gốc của nhiều phép thử sai ngữ cảnh sẽ phân tích ở mục DNS.

Để vào netns cần quyền/capabilities và không bị LSM/runtime policy cấm. Việc `sudo` thành công ở host không bảo đảm mọi container sandbox đều cho `setns`; khi bị từ chối, dùng công cụ runtime/debug được phê duyệt, không tự nâng privileged không có quyền.

### 5.2. Dùng `ip netns exec NAME` với named namespace

~~~bash
# Chỉ áp dụng khi namespace blue thực sự có trong ip netns list
sudo ip netns exec blue ip -br addr
sudo ip netns exec blue ip route get 203.0.113.30
sudo ip netns exec blue ss -lnt
~~~

`ip netns exec blue COMMAND` vận hành trong named netns và có thể dựng **mount namespace tạm/bind mounts cho file cấu hình ở `/etc/netns/blue/...`** theo cơ chế iproute2 để legacy apps đọc per-netns config. Vì vậy nó có thể khác `nsenter -t PID -n` về file `/etc/resolv.conf` nhìn thấy. **Đừng đồng nhất hai lệnh là “tái hiện nguyên 100% container.”**

### 5.3. `ip -n NAME` tiện nhưng chỉ cho named namespace

~~~bash
ip -n blue -br addr
ip -n blue route show
ip -n blue rule show
~~~

Cú pháp `ip -n blue` thao tác trong named namespace `blue` cho các lệnh `ip`; không áp cho container anonymous netns khi chưa có tên. Không tạo named namespace mới chỉ để điều tra nếu đã có process PID hợp lệ.

### 5.4. Vào netns không đồng nghĩa chạy app trong container rootfs

Ví dụ sau dễ gây kết luận sai:

~~~bash
# Lệnh curl có network namespace của PID, nhưng nhiều ngữ cảnh khác vẫn của host
sudo nsenter -t "$PID" -n -- curl -v https://api.example.test/health
~~~

`curl` ở đây vẫn có thể dùng **host `/etc/resolv.conf`, `/etc/hosts`, CA store, NSS libraries, proxy environment và file config**. App container có thể dùng DNS server khác, TLS trust store khác hoặc application-level cache.

Nếu muốn tái hiện *user-space context* của container, ưu tiên **exec trong container bằng runtime chuẩn**, nếu container có công cụ và bạn có quyền; hoặc debug container đã được duyệt. Khi chỉ cần kiểm network path bằng `nsenter -n`, **giữ IP đích cố định, ghi rõ khác biệt resolver/rootfs** và đừng quy DNS/TLS failures cho namespace nếu context chưa tương đương.

### 5.5. Dùng mount/PID/user namespaces cần hiểu phạm vi và rủi ro

`nsenter` còn có tùy chọn vào mount namespace hoặc các namespace khác, nhưng điều đó làm thay đổi nhiều giả định về root filesystem, process visibility và privileges. `--mount` **không đơn giản bảo đảm** sẽ có đúng root/cwd, NSS libraries, environment hoặc capabilities của app. Việc vào PID/user namespace có thể yêu cầu quyền khác và ảnh hưởng cách lệnh thấy processes.

Trong production, **không tự chuyển hàng loạt namespaces hay sửa mount** để “được đúng context”. Dùng cơ chế `docker exec`/`kubectl exec` hoặc debug đã được phép và ghi những khác biệt còn tồn tại.

## 6. Quy trình xác định PID và namespace theo môi trường

### 6.1. Dịch vụ Linux thông thường (systemd/process)

Tìm PID thật theo service manager hoặc process inventory có quyền. Ví dụ nếu biết unit và process:

~~~bash
# Trên host, chỉ đọc; thay tên service bằng tên thực
systemctl show my-api.service -p MainPID
ps -eo pid,comm
~~~

Lệnh `MainPID` không nhất thiết là process thực hiện socket I/O: service có worker processes/threads. So PID **đang giữ listener/connection** nếu cần, và kiểm namespace của cả worker:

~~~bash
readlink /proc/24680/ns/net
readlink /proc/self/ns/net
~~~

Không dùng `pgrep` theo tên chung như `java` để chọn tùy tiện một PID nếu host có hàng chục apps Java.

### 6.2. Docker container

Nếu Docker daemon/local runtime hợp lệ trên máy đang điều tra, PID của container có thể lấy qua:

~~~bash
# Container ID chỉ là ví dụ; lệnh read-only
docker inspect --format '{{.State.Pid}}' my-api-container
~~~

Trong một triển khai Docker thông dụng trên Linux, `.State.Pid` có thể là **host PID của container init**. Xác minh nó còn sống và inode `/proc/PID/ns/net` trước khi `nsenter`. Nếu Docker CLI trỏ sang **remote daemon**, PID nói về **host chạy daemon**, không phải local laptop; không chạy `nsenter` với PID đó trên máy khác.

Các runtime như containerd/CRI/rootless có cách truy xuất PID khác; không giả sử `docker inspect` có sẵn hay hợp lệ cho Kubernetes/Podman mọi nơi.

### 6.3. Docker exec khi cần đúng user-space context

~~~bash
# Nếu công cụ có sẵn bên trong container và bạn được phép
docker exec my-api-container ip -br addr
docker exec my-api-container ip route show
docker exec my-api-container ss -lnt
docker exec my-api-container cat /etc/resolv.conf
~~~

`docker exec` khởi tạo command với ngữ cảnh container runtime (network/mount/user/etc. theo cấu hình) gần app hơn `nsenter -n` đơn thuần. Nhưng **environment của command mới và application runtime settings vẫn có thể khác**, một ảnh tối giản có thể không có `ip`/`ss`, và exec có thể không phản ánh sockets được mở trước khi app đổi namespace.

Không cài tool hoặc đổi image production mà chưa được duyệt chỉ vì container thiếu `ping`.

### 6.4. Kubernetes: network namespace thường chia sẻ trong một Pod

Thông thường các containers **trong cùng một Pod** chia sẻ **network namespace và Pod IP**, có thể giao tiếp qua `localhost` với nhau. **Hai Pods khác nhau** thường có namespaces và loopbacks riêng, kể cả trên cùng node.

Nếu container có công cụ và RBAC cho phép:

~~~bash
# Thay namespace/pod/container bằng thực tế
kubectl exec -n app-space pod/my-api-0 -c app -- ip -br addr
kubectl exec -n app-space pod/my-api-0 -c app -- ip route show
kubectl exec -n app-space pod/my-api-0 -c app -- cat /etc/resolv.conf
~~~

`kubectl exec` không tự bảo đảm bạn chọn đúng replica đang lỗi. Kiểm pod UID, node, container name, service/endpoint mapping và thời gian. Với distroless/minimal images, command có thể không tồn tại; dùng approved diagnostics/ephemeral container theo quy trình, không tự inject privileged tools.

### 6.5. Kubernetes hostNetwork

Một Pod cấu hình `hostNetwork: true` thường chia sẻ **network namespace của node**. Điều đó **không có nghĩa** Pod chia sẻ mọi mount/process/user context với host. Đồng thời DNS policy của hostNetwork Pod có thể khác Pod thường; đừng kết luận cùng DNS config chỉ vì cùng network namespace.

Hãy **so inode netns** nếu có host access, không suy chỉ từ tên Pod, IP nhìn ngoài hoặc việc command chạy được trên node.

### 6.6. Khi không có host PID hoặc quyền root

Không cố bypass sandbox. Ghi hạn chế:

~~~text
Container runtime PID unavailable
Node-level /proc restricted by RBAC/LSM/hidepid
No permission for nsenter or tcpdump
Can run approved kubectl exec or read app/proxy/CNI metrics
~~~

Đặt phép thử khác có bằng chứng: application logs, service mesh telemetry, Kubernetes events/logs, container-side `/etc/resolv.conf` và traces đã có sẵn. Nếu buộc phải capture/node-debug, yêu cầu nhóm có quyền thực hiện thay vì thay security settings để chạy lệnh.

## 7. Kiểm interface và loopback trong đúng netns

### 7.1. Không bị đánh lừa bởi cùng tên `eth0`

Nhiều Pods/containers có interface tên **`eth0`**, nhưng đây là **các devices trong những namespaces khác nhau**, không phải cùng NIC vật lý.

~~~bash
PID=24680

# Host view
ip -br addr
ip -d link show

# Target namespace view
sudo nsenter -t "$PID" -n -- ip -br addr
sudo nsenter -t "$PID" -n -- ip -d link show
sudo nsenter -t "$PID" -n -- ip -s link show
~~~

Ví dụ giả định:

~~~text
HOST:
eth0        UP   192.0.2.10/24
veth92c1    UP   ...

POD NETNS:
lo          UNKNOWN 127.0.0.1/8 ::1/128
eth0        UP      10.40.2.21/24
~~~

Không có IP 192.0.2.10 trong Pod netns là **bình thường**, không có nghĩa node mất IP. Ngược lại, `ip -br addr` host không thấy Pod IP không chứng minh Pod không có interface; host có thể nhìn peer veth hoặc tunnel representation khác.

### 7.2. Kiểm link state, drops và MTU đúng điểm

~~~bash
sudo nsenter -t "$PID" -n -- ip -s -d link show
sudo nsenter -t "$PID" -n -- ip -br address
~~~

`RX/TX dropped` của một virtual interface là counter tại **điểm đó**, không tự là loss trên WAN. MTU pod interface và MTU NIC underlay cũng có thể khác vì overlay/tunnel. Không đổi MTU toàn host chỉ vì một Pod veth hiển thị 1450.

### 7.3. Loopback mỗi netns khác nhau

Khi app bind `127.0.0.1:8080` trong netns Pod, một client **trong cùng netns** có thể kết nối. Client tại host `127.0.0.1:8080` trỏ tới loopback **host**, trừ khi hệ thống có port-forward/proxy đặc biệt.

Nếu bạn muốn kiểm từ ngoài Pod, hãy xác định app bind `0.0.0.0`/Pod IP hay chỉ loopback, Service/NAT/Ingress mapping và network policy. **Port-forward** có thể tạo đường riêng và không chứng minh đường mạng production hoạt động, dù hữu ích để xác minh app listener.

### 7.4. Nối host veth với pod interface

Có thể dùng:

~~~bash
# Thông tin link trong netns mục tiêu
sudo nsenter -t "$PID" -n -- ip -o -d link show

# Thông tin veth/bridge phía host
ip -o -d link show
bridge link show
~~~

Một veth peer có thể được hiển thị kiểu `eth0@if123`, còn phía host có interface index/tên khác. Giá trị `ifindex` có nghĩa **bên trong từng namespace**; cần mapping CNI/runtime để xác định chính xác peer. Không chọn bất kỳ `veth*@if123` theo cảm tính khi trên node có hàng trăm pods.

## 8. Routing đúng namespace, đúng source, đúng policy

### 8.1. Vì sao `ip route get` ở host có thể đánh lừa?

Giả sử:

~~~text
Host netns: default via 192.0.2.1 dev eth0
Pod netns: 10.40.2.0/24 dev eth0; no default route

Host curl to 203.0.113.30:443 -> success
Pod curl to 203.0.113.30:443 -> Network is unreachable
~~~

Host route không khắc phục Pod default route bị thiếu. Phải chạy cùng phép kiểm ở **Pod netns**:

~~~bash
sudo nsenter -t "$PID" -n -- ip -4 route show
sudo nsenter -t "$PID" -n -- ip -6 route show
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
sudo nsenter -t "$PID" -n -- ip rule show
~~~

Nếu một command báo `RTNETLINK answers: Network is unreachable`, đó có thể là **local route selection failure** trước khi có packet đi ra mạng. Nhưng vẫn cần kiểm source address, policy routing và actual application socket.

### 8.2. Một route lookup thiếu source context có thể khác app

Ví dụ:

~~~bash
# Chỉ đọc route choice; địa chỉ nguồn phải thực sự có nghĩa trong netns đó
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30 from 10.40.2.21
sudo nsenter -t "$PID" -n -- ip rule show
~~~

Linux có thể quyết định route theo source IP, UID, fwmark, TOS/DSCP, device binding, policy rules, VRF hoặc namespace. Một proxy/service mesh có thể redirection/mark traffic mà lệnh `ip route get` thông thường không tái hiện. Nếu app có `SO_BINDTODEVICE`, `SO_MARK` hoặc proxy environment, ghi rõ thêm; không suy chỉ từ default route.

### 8.3. IPv4 và IPv6 có đường riêng

~~~bash
sudo nsenter -t "$PID" -n -- ip -4 addr show
sudo nsenter -t "$PID" -n -- ip -6 addr show
sudo nsenter -t "$PID" -n -- ip -4 route show
sudo nsenter -t "$PID" -n -- ip -6 route show
~~~

App có thể chọn AAAA và thử IPv6 trước, trong khi người kiểm chỉ chạy `ping -4` host. IPv6 có thể thiếu route, firewall/ND/PMTU khác; cần ghi **destination IP thực và address family** của socket/flow.

### 8.4. VRF nằm trong netns không đồng nghĩa namespace khác

Một process trong cùng network namespace có thể bind VRF hoặc device. `ip route show` chỉ bảng main có thể thiếu route trong bảng VRF. Khi nghi vấn, đọc `ip -d link`, `ip rule`, các routing tables phù hợp và thông tin socket binding nếu có quyền. Không tạo thêm netns hoặc chuyển interface VRF để “sửa” trước khi xác minh actual route.

## 9. Socket/listener: `ss` phải được chạy tại đúng chỗ

### 9.1. `ss` nhìn socket table của netns hiện tại

~~~bash
# Kết quả của host netns
ss -lntup

# Socket table của PID mục tiêu
sudo nsenter -t "$PID" -n -- ss -lntup
sudo nsenter -t "$PID" -n -- ss -ant
sudo nsenter -t "$PID" -n -- ss -ntoi state established
~~~

Vì network namespaces có independent port namespaces, host `ss -lnt` không có cổng 8080 **không chứng minh container không listen**. Có thể có listener `0.0.0.0:8080` trong Pod netns và listener khác `0.0.0.0:8080` trên host netns không xung đột.

`ss -p` có thể không hiển thị process name/PID nếu người chạy không có quyền nhìn tương ứng `/proc`/PID namespace hoặc socket ownership; **không có process metadata không có nghĩa socket vô chủ**.

### 9.2. Bind address quyết định phạm vi truy cập

| Local bind trong Pod netns | Kết nối nội bộ Pod | Kết nối từ node/Pod khác | Điều kiện |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Có thể được | Thường **không trực tiếp** qua Pod IP | Loopback chỉ trong netns |
| `0.0.0.0:8080` | Có thể được | Có thể qua Pod IP | Còn tùy policy, routing, firewall |
| `10.40.2.21:8080` | Có thể được qua Pod IP | Có thể từ nguồn có route/policy phù hợp | App bind IP chính xác |
| `[::1]:8080` | IPv6 loopback trong netns | Không trực tiếp từ nơi khác | IPv6 loopback riêng |
| `[::]:8080` | IPv6 wildcard | Phụ thuộc IPv6 policy và `IPV6_V6ONLY` | Không mặc định nhận IPv4 |

**Không đồng nhất** IPv6 wildcard listener với dual-stack IPv4+IPv6. Giá trị `IPV6_V6ONLY`, socket options và framework khác nhau; kiểm thật bằng `ss` và thử đúng IPv4/IPv6.

### 9.3. Đọc trạng thái TCP để khoanh vùng

~~~bash
sudo nsenter -t "$PID" -n -- ss -ntoi state syn-sent
sudo nsenter -t "$PID" -n -- ss -ntoi state established
sudo nsenter -t "$PID" -n -- ss -ntoi state close-wait
~~~

Diễn giải tham khảo:

- **SYN-SENT nhiều:** chưa hoàn tất handshake, cần kiểm route, SYN egress/SYN-ACK ingress, proxy và firewall.
- **ESTABLISHED:** TCP connected, **không chứng minh TLS/HTTP thành công**.
- **CLOSE-WAIT tăng kéo dài:** peer đã đóng chiều gửi; app có thể chưa đóng socket, cần xem lifecycle, không mặc định firewall gây lỗi.
- **Retransmission/RTT** trong `ss -i` là metric theo TCP socket đúng netns, không tự suy nguyên nhân mất gói.

Nếu trong Pod không thấy socket nhưng app log có lỗi connect, cân nhắc socket tồn tại rất ngắn, app mở ở **thread/netns khác**, dùng proxy khác, hoặc bạn bắt sai instance.

### 9.4. Socket đã tạo trước khi đổi netns

Một socket có liên hệ với netns lúc tạo; nếu tiến trình đổi netns sau đó, socket/file descriptor cũ có thể không thuộc netns hiện tại của thread. Đối với loại service dùng socket activation, fd passing, privileged network setup hoặc `setns()` linh hoạt, chỉ đọc inode `/proc/PID/ns/net` chưa đủ để suy socket thực. Cần kiểm service/socket activation, fd ownership và đúng network namespace của socket qua instrumentation/telemetry được phép.

Đây là **ngoại lệ nâng cao**, không cần giả định mọi container gặp phải; đưa vào khi dữ liệu không khớp giữa current PID netns và quan sát connection.

## 10. DNS: `nsenter -n` chưa tái tạo DNS của ứng dụng

### 10.1. DNS có phần mạng và phần user-space

Khi app gọi `getaddrinfo()` hoặc resolver thư viện, kết quả có thể phụ thuộc:

- `/etc/resolv.conf`: nameserver/search/ndots/options;
- `/etc/hosts` và `/etc/nsswitch.conf`;
- Container mount namespace, root filesystem, libc/NSS modules;
- systemd-resolved local stub `127.0.0.53` hoặc D-Bus;
- Local cache/negative cache trong OS, JVM, Go, browser hoặc app;
- DoH/DoT, proxy DNS và split DNS từ VPN;
- Network namespace thật sự được dùng để gửi DNS packet;
- DNS policy của Kubernetes Pod và runtime network mode.

**`/etc/resolv.conf` là file trong filesystem/mount context**, không “biến thành file container” chỉ vì bạn chạy `nsenter -n`. Còn `127.0.0.53` khi được cấu hình là một loopback **trong netns đang chạy**: host có listener ở `127.0.0.53:53` không có nghĩa Pod cũng có resolver ở IP ấy.

### 10.2. So hai phép thử để tìm khác biệt ngữ cảnh

~~~bash
# Host user-space context
cat /etc/resolv.conf
getent ahosts api.example.test

# Đã vào netns target, nhưng lệnh vẫn dùng nhiều file/libs của host
sudo nsenter -t "$PID" -n -- cat /etc/resolv.conf
sudo nsenter -t "$PID" -n -- getent ahosts api.example.test
~~~

Nếu hai `cat /etc/resolv.conf` ra giống nhau, **chưa chứng minh container dùng cùng DNS**; vì `nsenter --net` không thay mount namespace, cả hai command có thể đang đọc **cùng file host**.

Để đọc user-space DNS config thật, ưu tiên khi được phép:

~~~bash
docker exec my-api-container cat /etc/resolv.conf
docker exec my-api-container cat /etc/hosts
docker exec my-api-container getent ahosts api.example.test
~~~

Hoặc trong Pod có tool:

~~~bash
kubectl exec -n app-space pod/my-api-0 -c app -- cat /etc/resolv.conf
kubectl exec -n app-space pod/my-api-0 -c app -- getent ahosts api.example.test
~~~

Các lệnh trên có thể không khả dụng trong distroless image; không thay app image ngoài quy trình để chạy thử. Nếu app dùng custom DNS/DoH, lệnh `getent` vẫn có thể khác application thực; xác minh runtime resolver logs.

### 10.3. `dig` trực tiếp không đồng nghĩa resolver OS

~~~bash
# Bắt DNS ở đúng netns nếu traffic là UDP/TCP 53
sudo nsenter -t "$PID" -n -- tcpdump -ni any -c 80 'udp port 53 or tcp port 53'

# Chỉ khi muốn kiểm một resolver IP rõ ràng, tránh name lookup khác đường
sudo nsenter -t "$PID" -n -- dig @192.0.2.53 api.example.test A
~~~

`dig @server` hỏi thẳng resolver chỉ định, **bỏ qua một phần logic NSS/hosts/search/cache của app** và có thể dùng khác route/source/protocol. Nếu resolver dùng DoH/DoT, filter cổng 53 có thể không thấy query.

Khi DNS fail chỉ trong Pod, chọn điểm capture theo **Pod DNS client→CoreDNS/resolver→response**; có thể cần host/Pod-side DNS logs thay vì kết luận “ngắt mạng” từ một timeout.

### 10.4. `ip netns exec` và per-netns config files

Với named namespace `blue`, iproute2 có cơ chế dùng per-namespace files như `/etc/netns/blue/resolv.conf` khi chạy `ip netns exec blue ...`. Vì vậy `nsenter -n` và `ip netns exec` có thể đọc **khác DNS config** dù cùng network namespace.

**Không tạo/sửa** `/etc/netns/blue/resolv.conf` trên production chỉ để làm bài test. Ghi rõ công cụ, namespace, mount context và file thực được sử dụng.

## 11. Kiểm kết nối IP, TCP, TLS và HTTP đúng netns

### 11.1. Phép đo ngắn, rõ nguồn và đích

~~~bash
# Chỉ thử được với đích/lưu lượng đã được phê duyệt
sudo nsenter -t "$PID" -n -- ping -n -c 3 -W 1 192.0.2.1

# IP đích tài liệu, thực tế thay bằng IP dịch vụ hợp lệ
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
~~~

Nếu `ping` báo `Operation not permitted` trong container, có thể thiếu `CAP_NET_RAW` hoặc bị policy, **không chứng minh network unreachable**. ICMP cũng có thể bị chặn/rate limit dù TCP/443 hoạt động.

### 11.2. TCP connect khác hoàn thành HTTPS

~~~bash
# Host binary chạy trong target netns, nhưng resolver/CA/proxy context vẫn của host
sudo nsenter -t "$PID" -n -- curl \
  --noproxy '*' --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null -w 'remote=%{remote_ip} http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`--noproxy '*'` chỉ là **phép đối chứng loại proxy**; không mặc định tái hiện app nếu app được thiết kế qua proxy bắt buộc. Nếu phép thử chạy trực tiếp qua IP/route còn ứng dụng dùng proxy hoặc mTLS, kết quả khác nhau là bình thường.

`curl` dùng host CA trust store khi chạy `nsenter --net` mà không đổi mount context. **Không dùng `-k` để bỏ kiểm certificate** như workaround và không khẳng định TCP lỗi nếu thật ra chỉ thiếu CA trong môi trường test.

### 11.3. Giữ HTTPS hostname khi kiểm một IP cụ thể

~~~bash
# Minh họa: --resolve chọn destination IP, vẫn giữ URL Host/TLS SNI
sudo nsenter -t "$PID" -n -- curl \
  --noproxy '*' \
  --resolve api.example.test:443:203.0.113.30 \
  --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null -w 'remote=%{remote_ip} http=%{http_code}\n' \
  https://api.example.test/health
~~~

Trong môi trường thực, cần hostname/certificate/IP hợp lệ. `--resolve` **không tái hiện** mọi kiểu proxy DNS hoặc DNS cache của app, mà dùng để tách vấn đề **network path tới IP** khỏi **name resolution**. Nếu certificate mismatches xuất hiện, không gán đó là lỗi netns.

### 11.4. Phân rã các triệu chứng

| Hiện tượng trong đúng netns | Tầng ưu tiên kiểm | Bằng chứng thêm |
| --- | --- | --- |
| `Network is unreachable` ở `connect` | Route/policy rule/IPv6/source | `ip route get`, `ip rule`, socket binding |
| `No route to host` | Route/ICMP unreachable/policy | Packet capture và error origin |
| `Connection refused` | Không listener hoặc RST từ peer/middlebox | `ss -lnt`, SYN/RST hai điểm |
| TCP SYN-SENT lâu | SYN/SYN-ACK path, ACL/NAT, server backlog | `ss -ntoi`, pcap, firewall logs |
| TCP ESTABLISHED, TLS fail | SNI/cert/ALPN/CA/mTLS/proxy | TLS logs/curl verbose, no `-k` |
| HTTPS 502/504 | Proxy/upstream/backend, queue/timeout | HTTP request ID, proxy/backend traces |
| DNS timeout only in Pod | Resolver/route/UDP policy | Pod `resolv.conf`, DNS captures |
| IPv6 fail, IPv4 success | Family-specific address/route/firewall/PMTU | `ip -6 route`, actual resolved IP |
| Pod localhost success, node localhost fail | Loopback scoped to Pod netns | `ss` in Pod and host, Pod IP reachability |

## 12. Netfilter/NAT/conntrack: đúng netns không chỉ nhìn một firewall

### 12.1. Rules có thể được đánh giá ở nhiều namespaces

Một packet đi từ Pod netns qua veth tới host netns rồi qua physical NIC có thể chịu:

- Netfilter/hooks trong Pod netns, nếu có rules;
- CNI/eBPF/network policy xử lý tại host/veth hooks;
- Host netns iptables/nftables, NAT/conntrack;
- Cloud/security-group policy bên ngoài host;
- Firewalls/load balancers trung gian.

Vì vậy đọc `nft list ruleset` **trong Pod netns** không thấy drop rule **không loại trừ host/CNI policy chặn traffic**. Và nhìn host netfilter có rule ALLOW không tự chứng minh Pod-side route/socket đúng.

~~~mermaid
flowchart LR
    P["Pod netns<br/>route / socket / possible filter"] --> V["veth / CNI"]
    V --> H["Host netns<br/>netfilter / NAT / conntrack"]
    H --> F["External firewall / LB"]
    F --> S["Destination"]
~~~

### 12.2. Lệnh quan sát policy cần có quyền

~~~bash
# Chỉ đọc; root/capabilities có thể cần
sudo nsenter -t "$PID" -n -- nft list ruleset

# Đọc ruleset trong namespace shell host (khác netns mục tiêu)
sudo nft list ruleset
~~~

Không phải mọi host dùng nftables: có thể là iptables-legacy, CNI eBPF, appliance hoặc host firewall manager. Một ruleset rỗng không chứng minh không có policy trong data path.

`conntrack -L` có thể trả ra rất nhiều entries và tốn tài nguyên; chỉ dùng trong cửa sổ/ngữ cảnh được phép, có filter phù hợp khi cần, không dùng như bước đầu cho mọi ticket. Conntrack state ở host thường khác quan sát tại Pod netns.

### 12.3. Source IP có thể thay sau NAT

~~~text
Inside Pod:
  TCP 10.40.2.21:51024 -> 203.0.113.30:443

After host SNAT:
  TCP 198.51.100.20:42011 -> 203.0.113.30:443
~~~

Một capture egress host lọc source `10.40.2.21` có thể rỗng vì source đã bị SNAT. Đừng kết luận Pod không phát packet; so capture **Pod veth trước NAT** với **host egress sau NAT**, ghép bằng NAT mapping/time/flow.

### 12.4. Security context và capabilities

`nsenter`, packet capture, policy rules và raw sockets có thể đòi `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, `CAP_NET_RAW` hoặc quyền khác tùy operation/kernel/user namespace/LSM. **Không có quyền chạy một công cụ không phải bằng chứng mạng bị lỗi**. Ghi `EPERM` và tìm nguồn quan sát hợp lệ thay vì bật privileged container hoặc giảm bảo mật một cách tự phát.


## 13. Packet capture ở đâu: Pod, host veth, bridge hay underlay?

Một packet có thể được nhìn ở **Pod eth0, host-side veth, bridge/CNI, tunnel và NIC underlay**. Đó là nhiều **điểm quan sát**, chưa chắc nhiều lần truyền hay retransmission.

~~~mermaid
flowchart LR
    A["App trong Pod netns"] --> B["Pod eth0 / P1"]
    B --> C["Host veth / P2"]
    C --> D["CNI / bridge / policy"]
    D --> E["Host NIC / P3"]
    E --> F["WAN / LB / server"]
    D -. "Overlay nếu có" .-> T["VXLAN / tunnel"]
    T --> E
~~~

### 13.1. Bắt trong đúng netns của tiến trình

~~~bash
PID=24680

# Bắt hữu hạn; chỉ trên hệ thống đã cấp quyền
sudo nsenter --target "$PID" --net -- tcpdump \
  -ni any -tttt -s 192 -c 120 \
  'tcp port 443 or udp port 53 or icmp or icmp6'
~~~

Đọc kết quả với các giới hạn:

- `-i any` nhìn các interface trong **netns của lệnh tcpdump**, không tự bao gồm tất cả host/Pod namespaces.
- Một packet có thể xuất hiện nhiều bản ghi nếu qua nhiều virtual interfaces/hook; `any` cũng có thể dùng Linux cooked SLL/SLL2.
- `-s 192` cắt payload để giảm dữ liệu nhạy cảm nhưng có thể làm thiếu quoted ICMP hoặc TLS metadata.
- Filter cổng 53 bỏ lỡ **DoH/DoT**, và filter trên không bao quát QUIC UDP/443 hoặc tunnel outer.
- `tcpdump` thất bại `EPERM` có thể do quyền `CAP_NET_RAW`/`CAP_NET_ADMIN`/LSM, **không phải bằng chứng mạng mất gói**.

### 13.2. So Pod veth với host veth và NIC

~~~bash
# Bắt tại Pod eth0 (địa chỉ original)
sudo nsenter -t "$PID" -n -- tcpdump \
  -ni eth0 -tttt -c 100 'host 203.0.113.30'

# Bắt tại host-side veth đã xác minh peer tương ứng
sudo tcpdump -ni veth92c1 -tttt -c 100 'host 203.0.113.30'

# Trên NIC underlay sau NAT/tunnel có thể cần filter khác
sudo tcpdump -ni eth0 -tttt -c 100 \
  'host 203.0.113.30 or icmp or icmp6'
~~~

Ba lệnh ở đây chỉ là **cấu trúc phép thử**, không nên chạy nối tiếp rồi ghép chúng như capture cùng thời điểm. Phải thu trong cùng cửa sổ/flow và xác minh host-side veth còn thuộc đúng Pod. Một network policy, SNAT hoặc tunnel có thể đổi tuple/encapsulation, nên filter NIC `host 203.0.113.30` không nhất thiết match packet outer.

### 13.3. Một TCP segment, nhiều bản ghi

~~~text
Pod eth0 OUT: seq=9001, len=1000
Host veth RX: seq=9001, len=1000
Host bridge:  seq=9001, len=1000
NIC egress wire-side: một transmission tương ứng
~~~

Đây có thể là **cùng segment được bắt qua nhiều hooks**. Không báo ba lần retransmission chỉ từ ba dòng, cũng không tự xóa chúng: khi sender thật sự retransmit, **mỗi lần phát lại cũng có thể bị ghi ở nhiều nơi**. Để phân biệt, dùng single-interface/wire-side capture, TCP ACK/SACK và retransmission counters.

### 13.4. Sau NAT hoặc overlay, header sẽ khác

~~~text
Pod eth0:
  10.40.2.21:51024 -> 203.0.113.30:443 TCP SYN

Host egress after SNAT:
  198.51.100.20:42011 -> 203.0.113.30:443 TCP SYN

Nếu overlay VXLAN:
  Outer 192.0.2.10:ephemeral -> 192.0.2.11:4789 UDP
  Inner TCP packet carried inside VXLAN
~~~

Phải ghép bằng NAT mapping, timestamp, TCP signature và tunnel context. Không dùng hash toàn packet hoặc **source Pod IP** như bất biến xuyên cả route.

### 13.5. File capture được ghi theo mount context nào?

~~~bash
sudo nsenter -t "$PID" -n -- tcpdump -ni eth0 \
  -s 160 -c 150 -w /tmp/approved-lab.pcap \
  'host 203.0.113.30'
~~~

Đường `/tmp/approved-lab.pcap` là filesystem theo **mount/root context của command**, thường vẫn là host nếu chỉ vào network namespace. Nó **không bắt buộc** xuất hiện trong container `/tmp`. Không lưu file chứa credentials ra đường dẫn chia sẻ không được phép; giới hạn snaplen/size, phân quyền và retention.

## 14. `/proc/PID/net` khác gì `/proc/PID/ns/net`?

### 14.1. Namespace identity và bảng mạng

~~~bash
# Trả về danh tính network namespace
readlink /proc/24680/ns/net

# Đọc một số bảng trong network namespace của PID
cat /proc/24680/net/route
cat /proc/24680/net/tcp
cat /proc/24680/net/tcp6

# Đọc bảng tương ứng của shell hiện tại
cat /proc/net/route
cat /proc/net/tcp
~~~

`/proc/24680/net/tcp` phản ánh **TCP sockets trong netns của PID 24680**, **không chỉ các sockets do chính PID 24680 sở hữu**. Nếu hai processes chia sẻ netns, nội dung `/proc/PID/net/tcp` có thể tương tự dù chúng phục vụ ứng dụng khác nhau.

- `/proc/PID/ns/net`: định danh namespace.
- `/proc/PID/net/*`: trạng thái network stack **theo namespace**.
- `/proc/PID/fd/*`: descriptors **theo process**, có thể là socket fd nhưng cần quyền và còn có trường hợp socket được tạo ở netns khác.
- `/proc/sys/net/*`: một số tunables namespaced, không phải mọi sysctl kernel đều independent.

`ss` thường dễ diễn giải hơn bảng kernel raw, nhưng vẫn phải chạy ở **đúng netns**.

### 14.2. PID biến mất, restart hoặc tái sử dụng

Nếu app restart, PID host có thể thay và một PID cũ có thể được tái sử dụng. Kiểm **process identity, start time, namespace inode và thời điểm capture** trước khi đối chiếu. Không kết luận “route thay đổi tự nhiên” từ hai phép thử thực ra chạy trên hai Pod/replicas khác nhau.

### 14.3. Socket cũ có thể vẫn thuộc netns cũ

Trong một số daemon dùng `setns()`, `unshare()`, socket activation hoặc file descriptor passing, **socket đã được tạo trong netns X** có thể tồn tại trong khi thread/process hiện đang ở netns Y. Khi đó `/proc/PID/ns/net` của process leader **không đủ** để suy tất cả socket traffic. Kiểm thread namespace, socket lifecycle, file descriptors và service instrumentation theo quyền. Đây là tình huống chuyên sâu, không cần giả định cho mọi app thông thường.

## 15. Một network namespace nhưng nhiều ngữ cảnh ứng dụng

### 15.1. Ba lớp ngữ cảnh cần tách riêng

~~~mermaid
flowchart TD
    P["Process đang lỗi"] --> N["Network namespace<br/>IP, route, socket, loopback"]
    P --> M["Mount / root filesystem<br/>resolv.conf, hosts, NSS, CA"]
    P --> E["Runtime/user context<br/>proxy env, UID, cgroup, capabilities"]
    N --> R["CNI / host NAT / VPN / path"]
    M --> D["DNS và TLS certificate trust"]
    E --> S["Device binding, mark, permission, scheduling"]
~~~

`nsenter -t PID -n` thường giải quyết **chỉ phần network namespace**. Nó không tự chạy cùng libraries, CA store, app resolver cache, shell environment hay socket options của ứng dụng.

### 15.2. Một ví dụ DNS sai ngữ cảnh

~~~text
Host /etc/resolv.conf:
  nameserver 127.0.0.53

Pod /etc/resolv.conf:
  nameserver 10.96.0.10
  search app-space.svc.cluster.local svc.cluster.local
  options ndots:5
~~~

Nếu host chạy `nsenter -t PID -n -- getent ahosts api.example.test`, command có thể đọc **host resolv.conf** nhưng gửi packet trong **Pod netns**. Local stub `127.0.0.53` không có listener trong Pod → test timeout, mặc dù application thật dùng CoreDNS `10.96.0.10` và chạy tốt.

Giải pháp chẩn đoán: xác minh file DNS/NSS trong container runtime context (ví dụ `kubectl exec` khi có tool), kiểm application resolver/DoH/cache, và packet capture đúng server. **Không đổi CoreDNS chỉ vì một phép thử `nsenter -n` sai mount context.**

### 15.3. Proxy và service mesh làm đích kết nối thay đổi

Ứng dụng có thể dùng `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, Java proxy options, local sidecar hoặc transparent redirect. `curl --noproxy '*'` chạy trong đúng netns chỉ kiểm **đường trực tiếp**, không xác nhận đường qua proxy của ứng dụng. Nếu traffic đi mTLS sidecar, TCP connection tới backend có thể được tạo **bởi sidecar**, có tuple/sequence mới dù các containers trong cùng Pod netns.

Ghi **actual remote IP:port, request ID, proxy upstream, SNI/ALPN, app config**. Không dump toàn bộ environment vào ticket vì có thể lộ secrets.

### 15.4. Cgroup và scheduler có thể làm app trễ dù route bình thường

CPU throttling, process starvation, JVM pauses hoặc application connection pool cạn có thể làm DNS/TLS/HTTP timeout trong khi TCP path khỏe. Netns không tự là nguyên nhân. Khi TCP RTT/packet capture bình thường nhưng HTTP TTFB cao, kiểm **cgroup CPU/IO metrics, proxy queue, application traces và DB** thay vì chỉ chạy lại `ip route`.

## 16. Quy trình chuẩn từ triệu chứng tới đúng ranh giới

~~~mermaid
flowchart TD
    A["App báo DNS/TCP/TLS/HTTP fail"] --> B["Xác minh instance, host PID, Pod/container"]
    B --> C["So /proc/PID/ns/net với shell"]
    C --> D{"Khác netns?"}
    D -->|Có| E["nsenter --target PID --net hoặc runtime exec"]
    D -->|Không| F["Ghi rõ netns trùng; kiểm context khác"]
    E --> G["ip addr/route/rule + ss trong target"]
    F --> G
    G --> H["DNS mount/NSS/proxy/source route/IPv6"]
    H --> I["Tái hiện traffic được phép, log actual flow"]
    I --> J{"TCP handshake hoàn tất?"}
    J -->|Không| K["Pod veth -> CNI -> NAT -> return path"]
    J -->|Có| L["TLS/HTTP/proxy/backend/CPU/queue"]
    K --> M["Capture hai biên, ghép NAT/counters"]
    L --> M
    M --> N["Kết luận, uncertainty, test và change có phê duyệt"]
~~~

### Bước 1 — Xác minh process thực sự tạo socket

Ghi container/pod UID, node, PID host và trong container, process start time, replica, request ID, lỗi và thời gian. Tránh chọn PID ngẫu nhiên theo `java` hoặc một Pod khác sau rollout.

### Bước 2 — So network namespace identities

~~~bash
readlink /proc/self/ns/net
readlink /proc/24680/ns/net
readlink /proc/24681/ns/net
~~~

Nếu inode khác, các kết quả `ip`/`ss` từ shell host **chưa giải thích** process mục tiêu. Nếu giống, vẫn phải kiểm DNS/mount/proxy/user context.

### Bước 3 — Kiểm route, source và socket ở đúng netns

~~~bash
PID=24680
sudo nsenter -t "$PID" -n -- ip -br addr
sudo nsenter -t "$PID" -n -- ip route get 203.0.113.30
sudo nsenter -t "$PID" -n -- ip -6 route show
sudo nsenter -t "$PID" -n -- ip rule show
sudo nsenter -t "$PID" -n -- ss -lntup
sudo nsenter -t "$PID" -n -- ss -ntoi state established
~~~

Nếu local route lookup fail, chưa cần đổi WAN firewall. Nếu route có mà Pod veth không thấy SYN, kiểm app socket, policy hooks và capture coverage. Nếu SYN rời Pod nhưng không tới đích, khoanh qua host/CNI/NAT và chiều về.

### Bước 4 — Đối chứng user-space context

So resolver files, NSS/hosts, runtime DNS policy, proxy settings và app CA store. Lệnh `nsenter -n` dùng host filesystem **không tự là bản sao container**. Nếu Pod distroless, dùng logs/telemetry/debug tools đã được phép thay vì sửa image production.

### Bước 5 — Đặt hai capture points, ghi scope/clock

Bắt ở Pod `eth0` và host-side veth cùng thời gian; sau đó dịch điểm ra CNI/NAT egress hoặc LB. Đọc SYN/SYN-ACK/RST, DNS, ICMP, TLS handshake và response. Kiểm capture drops, duplicate multi-interface, offload, đúng NAT translation và direction. Ghi packet evidence hỗ trợ/bác bỏ giả thuyết.

### Bước 6 — Không chẩn đoán mọi lỗi là IP/routing

TCP `ESTABLISHED` rồi vẫn có TLS SNI/cert/ALPN fail. HTTP 413/502/504 là mã phản hồi tầng ứng dụng/proxy, không tự là route failure. Nếu một Pod có DNS cache khác, hãy kiểm resolver context thay vì sửa NAT.

### Bước 7 — Đề xuất thay đổi đúng phạm vi

Điều chỉnh Pod routing/CNI, DNS policy, listener bind, network policy hoặc proxy config chỉ sau khi đã có **target component, evidence, người có quyền, rollback và đo trước/sau**. Tránh chuyển netns hoặc hạ security controls của production để “làm thử cho nhanh”.

## 17. Ma trận triệu chứng và phép thử phân biệt

| Triệu chứng | Điểm cần đo đầu | Chưa thể kết luận |
| --- | --- | --- |
| Host curl tốt, Pod curl timeout | PID netns, Pod route/DNS/proxy, Pod capture | Host route đã chứng minh Pod path tốt |
| `ip netns list` rỗng | `/proc/PID/ns/net`, `lsns` | Không có anonymous netns |
| Host `ss` không có :8080 | `ss` trong process netns | App không listen |
| Pod localhost 200, host localhost refused | Loopback scoping và bind address | Host firewall drop |
| App DNS OK, `nsenter -n getent` fail | Mount/hosts/resolv.conf của command | CoreDNS hỏng |
| Pod DNS fail, host DNS tốt | Pod DNS policy, NSS, actual resolver IP | WAN mất kết nối |
| Pod SYN ra, NIC WAN lọc source Pod IP không thấy | NAT mapping, translated tuple, tunnel | SYN bị mất |
| Pod route có, không thấy SYN tại host | Pod socket, veth/CNI hooks, filter | Packet chắc chắn bị firewall chặn |
| TCP ESTABLISHED, HTTPS fail | TLS SNI/CA/ALPN, proxy logs | TCP/IP network hoàn toàn lỗi |
| Một replica fail, các replicas khác OK | Đúng Pod UID/PID/node, CNI identity | Toàn cluster down |
| hostNetwork Pod DNS fail | Mount, Pod DNS policy, proxy app | Netns khác node |
| IPv6 fail, IPv4 OK | Pod AAAA/IPV6 source, route, PMTU | App server chết |
| Sidecar mTLS có upstream TCP mới | Proxy request ID và per-leg sockets | TCP sequence khác là lost packet |
| `ss -p` thiếu process | Proc visibility/permissions/PID ns | Socket không có owner |
| `ping` báo permission denied | Capabilities/LSM, TCP probe | Không có route |
| `tcpdump -i any` thấy nhiều bản | Veth/bridge/overlay path, single-interface | Sender retransmit nhiều lần |

## 18. Tám ca chẩn đoán từ thực tế vận hành

### Ca A — Host có default route, Pod thiếu default route

**Triệu chứng:** node kết nối HTTPS được; app trong Pod báo `Network is unreachable`.

**Bằng chứng:** host `ip route get` chọn gateway, Pod `ip route get 203.0.113.30` fail. Pod route table chỉ có connected subnet; không có SYN rời Pod. Netns inode Pod khác host.

**Kết luận:** ưu tiên route/CNI setup **trong Pod netns**, chưa có bằng chứng firewall Internet drop. Kiểm Pod lifecycle, route rules và CNI, không copy host default route vào hàng loạt pods khi chưa được duyệt.

### Ca B — Listener chỉ bind loopback Pod

**Triệu chứng:** Pod curl `http://127.0.0.1:8080` nhận 200, host curl cùng URL refused.

**Bằng chứng:** Pod `ss -lnt` có `127.0.0.1:8080`, host `ss` không có cổng; inode khác nhau.

**Kết luận:** hai loopbacks độc lập. Nếu Service/Ingress cần truy cập Pod IP, app có thể cần bind Pod IP/wildcard theo cấu hình hợp lệ. Không mở host firewall như giải pháp cho một listener không bind địa chỉ bên ngoài.

### Ca C — `ip netns list` trống nhưng container có netns riêng

**Triệu chứng:** operator kết luận “Docker không tách mạng”.

**Bằng chứng:** `ip netns list` rỗng, nhưng `readlink /proc/self/ns/net` của host và `readlink /proc/$PID/ns/net` của container trả inode khác.

**Kết luận:** container đang trong **anonymous netns**. Dùng `nsenter -t PID -n`/runtime exec; không `ip netns add` tùy tiện để “khôi phục”.

### Ca D — Bài test DNS sai mount context

**Triệu chứng:** `nsenter -n getent` timeout, trong khi app xử lý request bằng hostname thành công.

**Bằng chứng:** host resolv.conf trỏ `127.0.0.53`, Pod resolv.conf trỏ cluster DNS `10.96.0.10`. `nsenter -n` giữ mount host nhưng đổi loopback tới Pod.

**Kết luận:** test ghép **host resolver config + Pod network path**, không tái hiện app. Đọc DNS trong container mount context trước; không sửa cluster DNS dựa vào một test sai.

### Ca E — Host nft allow nhưng CNI eBPF policy drop

**Triệu chứng:** Pod gửi outbound TCP/443 thất bại; host nftables có ACCEPT.

**Bằng chứng:** SYN đến host veth; CNI policy telemetry ghi drop cho Pod identity/flow; host egress không thấy translated SYN. Pod local nft rules rỗng.

**Kết luận:** kiểm CNI/eBPF/network policy tại ranh giới host, không coi Pod nft rỗng hoặc host ACCEPT là allow end-to-end. Thay đổi chính sách theo approval.

### Ca F — Sidecar tạo kết nối mới nên TCP sequence khác

**Triệu chứng:** capture downstream và upstream proxy có TCP seq khác, operator nghĩ packet đã bị “thay dữ liệu”.

**Bằng chứng:** sidecar terminate TLS và tạo upstream TCP connection khác; request ID/trace cho thấy một RPC được forward. Pod và sidecar có thể chia netns, nhưng sockets khác.

**Kết luận:** sequence spaces độc lập là bình thường qua **full proxy**. Đo từng chặng và proxy dwell bằng tracing, không suy mất gói từ seq mismatch.

### Ca G — hostNetwork Pod vẫn có resolver khác host

**Triệu chứng:** host curl tốt, hostNetwork Pod DNS timeout.

**Bằng chứng:** Pod và node netns inode trùng; Pod mount/resolv.conf và DNS policy khác host, hoặc app dùng resolver/proxy khác.

**Kết luận:** hostNetwork **chỉ dùng chung network namespace**, không tất cả filesystem/config. Kiểm mount/runtime/app resolver trước khi gọi lỗi route.

### Ca H — IPv6 chỉ lỗi ở một replica

**Triệu chứng:** 1 trong 3 Pods timeout khi gọi FQDN; các Pod khác thành công.

**Bằng chứng:** replica lỗi chọn AAAA và thiếu IPv6 route/policy đúng trong netns của node hiện tại; `curl -4` tới endpoint thành công. Hai replicas khác dùng IPv4 hoặc CNI state khác.

**Kết luận:** kiểm address family, route/ND/firewall/PMTU và real remote IP theo **đúng Pod**. Không quy toàn cluster DNS hỏng khi chỉ một path family gặp lỗi.

## 19. Chín bài thực hành kèm gợi ý

### Bài 1 — Hai tiến trình có cùng netns không?

~~~text
Host shell: net:[4026531840]
App PID 24680: net:[4026532701]
Worker PID 24681: net:[4026532701]
~~~

**Đáp án:** app/worker chia cùng netns trong thời điểm đo; host shell khác. `ip route` ở host không tự mô tả route app. Cùng netns **không bảo đảm** cùng mount/proxy/env.

### Bài 2 — `ip netns list` rỗng nghĩa gì?

~~~text
ip netns list -> empty
readlink /proc/24680/ns/net -> net:[4026532701]
readlink /proc/self/ns/net -> net:[4026531840]
~~~

**Đáp án:** không có named namespace được công cụ liệt kê, nhưng PID 24680 dùng anonymous/separate netns. Không tạo namespace mới chỉ để điều tra; dùng `nsenter` vào PID thật.

### Bài 3 — Host routing khỏe, Pod route fail

~~~text
host route get 203.0.113.30: via 192.0.2.1 dev eth0
pod route get 203.0.113.30: Network is unreachable
pod tcpdump: no SYN for this connection
~~~

**Đáp án:** route lookup local fail trong Pod netns là giả thuyết mạnh, app có thể chưa gửi packet. Kiểm Pod IP/default route/rules/IPv4-vs-IPv6/CNI setup, không sửa host WAN firewall trước.

### Bài 4 — DNS bị kiểm sai filesystem

~~~text
host resolv.conf: nameserver 127.0.0.53
pod resolv.conf:  nameserver 10.96.0.10
nsenter -t PID -n -- cat /etc/resolv.conf -> 127.0.0.53
~~~

**Đáp án:** `nsenter -n` có thể vào đúng Pod netns nhưng vẫn đọc **host mount file**. Dùng container runtime exec/Pod config để xác minh resolver thật, rồi đo DNS path.

### Bài 5 — Pod localhost và node localhost

~~~text
Pod ss:  LISTEN 127.0.0.1:8080
Host ss: no 8080
Pod curl localhost: 200
Host curl localhost: refused
~~~

**Đáp án:** loopback khác netns. Nếu cần nhận bên ngoài, kiểm listener bind Pod IP/wildcard, Service/Ingress target và network policy. Không suy app chết từ host socket table.

### Bài 6 — Ghép gói qua SNAT

~~~text
Before SNAT:
10.40.2.21:51024 -> 203.0.113.30:443 SYN

After SNAT:
198.51.100.20:42011 -> 203.0.113.30:443 SYN
~~~

**Đáp án:** một flow có thể được nhìn hai dạng nếu NAT mapping xác minh. Capture WAN lọc source `10.40.2.21` có thể không match. Giữ original/translated tuples, TCP seq/time và counters.

### Bài 7 — hostNetwork có làm mọi ngữ cảnh giống node không?

**Đáp án:** không. Netns có thể chung, nhưng rootfs/mount, `/etc/resolv.conf`, application resolver, proxy env, CA trust store và process privilege có thể khác. Kiểm riêng các tầng.

### Bài 8 — Pod có route nhưng NIC không thấy SYN original

**Yêu cầu:** lập 8 bước trước khi kết luận firewall drop.

**Hướng giải:** xác minh Pod/PID/netns; route/`ip rule`; socket SYN-SENT; Pod `eth0` capture; host-side veth mapping; CNI/eBPF policy; host NAT mapping và egress theo translated tuple; outer tunnel/filter và return SYN-ACK; kiểm drop/snaplen/clock; chọn cặp biên có đủ bằng chứng trước khi đề xuất thay đổi.

### Bài 9 — Socket cũ sau `setns()`

Một daemon tạo TCP socket ở netns X, thread chuyển sang netns Y sau đó; process leader symlink chỉ Y nhưng socket vẫn hoạt động qua X.

**Đáp án:** socket có thể gắn với netns lúc tạo, nên current thread namespace **không chứng minh** mọi socket thuộc Y. Kiểm service activation, FD passing, thread-level namespaces và socket telemetry bằng quyền phù hợp.

## 20. Những nhận định sai thường gặp

| Kết luận vội | Điều đúng hơn |
| --- | --- |
| “Host default route tốt nghĩa Pod tốt.” | Route/rules theo netns và context |
| “Host ss không có port nghĩa container không listen.” | Socket table theo netns |
| “localhost của Pod là localhost của node.” | Loopback của riêng netns |
| “ip netns list trống nghĩa không có namespaces.” | Container có thể anonymous netns |
| “PID 1 luôn là host init.” | PID namespace có PID 1 riêng |
| “Cùng netns thì cùng resolv.conf.” | Mount namespace và DNS policy độc lập |
| “nsenter -n giống hệt docker exec.” | Chỉ netns; mount/env/user khác |
| “ip netns exec và nsenter -n luôn cùng DNS.” | Named netns có cơ chế per-netns bind mounts |
| “/proc/PID/net/tcp chỉ là socket của PID ấy.” | Thường là sockets của toàn netns |
| “Socket luôn theo netns hiện tại của process.” | Socket có thể tồn tại sau setns/FD pass |
| “Pod nft rỗng nghĩa không có network policy.” | CNI/eBPF/host/cloud filters |
| “Host nft allow nghĩa Pod được phép outbound.” | Nhiều policy boundaries |
| “Ping EPERM nghĩa network unreachable.” | Có thể thiếu privileges |
| “ss -p thiếu PID nghĩa socket vô chủ.” | PID namespace/proc permissions |
| “Host DNS test tốt chứng minh app resolver tốt.” | App/cache/DoH/search/mount có thể khác |
| “TCP ESTABLISHED nghĩa HTTPS hoạt động.” | TLS/proxy/HTTP/backend còn lỗi |
| “Host WAN không thấy source Pod IP = drop.” | NAT/tunnel đã đổi tuple |
| “Pod -i any nhìn tất cả Pods trên node.” | `any` chỉ netns hiện tại |
| “Ba capture records là ba transmissions.” | Veth/bridge/tunnel có nhiều hooks |
| “Không có công cụ trong distroless thì phải cài vào Pod.” | Dùng approved debug/telemetry, không sửa prod image |
| “Đổi route ngay rồi xem có hết lỗi không.” | Làm mất bằng chứng, tạo rủi ro sản xuất |

## 21. Mẫu phiếu điều tra network namespace

~~~text
Mã sự cố, owner, mức ảnh hưởng, thời gian/múi giờ:
Application/URL/protocol, request ID, actual destination IP:port:
Host/node, container runtime, Pod UID/replica và container:
Host PID, container PID, process start time:
Host/shell netns inode:
Target PID (và worker/TID nếu cần) netns inode:
Named/anonymous netns, PID source/mapping:
Netns của lệnh chẩn đoán và phạm vi đã kiểm:
Mount/rootfs của diagnostic command, resolv.conf, hosts, NSS:
Application DNS resolver/DoH/cache, actual A/AAAA result:
Proxy env/sidecar config (đã che secrets), TLS CA context:
Pod interface/IPv4/IPv6/MTU/link status:
Pod route/rule/source IP/VRF/fwmark/device binding:
Local listeners/bind addresses, TCP socket states trong netns:
Capture P1: Pod eth0, direction, time, filter:
Capture P2: host veth/CNI boundary, time, filter:
Capture P3: host egress after NAT/tunnel, time, filter:
NAT original/translated/outer tuple, mapping metadata:
Capture drop/offload/duplicate observations limitations:
Netfilter/CNI/network policy counters và return path:
TCP SYN/SYN-ACK/RST/retransmission, DNS/ICMP/TLS/HTTP result:
Proxy/backend/app traces, CPU/queue metrics:
Triệu chứng có tái hiện bằng app/runtime exec/nsenter không?:
H1/H2 giả thuyết, điều kiện xác nhận/bác bỏ:
Những phần đã xác minh và chưa có bằng chứng:
Proposed change, approval, rollback và test sau sửa:
Nơi lưu log/pcap, quyền truy cập, retention:
~~~

Báo cáo “host curl tốt còn Pod curl hỏng” mới nói sự khác biệt. Báo cáo có **process PID+netns inode, resolver/mount context, route/listener, two-sided captures, CNI/NAT counters và request IDs** giúp nhóm tiếp theo xác minh nguyên nhân.

## 22. Checklist trước khi sửa Linux networking

- Đã chọn đúng **service/Pod/replica/process/PID** tạo connection chưa?
- Inode netns của shell và process có khớp? Có PID reuse/redeploy chưa?
- Container có anonymous netns dù `ip netns list` trống không?
- Có phân biệt network namespace và mount/PID/user/cgroup contexts không?
- `nsenter -n` đang dùng host DNS/CA/proxy khác app thật không?
- `127.0.0.1` và listener bind đã được kiểm trong **đúng netns** chưa?
- `ip route get` có đúng source/IPv4/IPv6/policy/mark/VRF/socket binding không?
- DNS app có dùng `getaddrinfo`/cache/DoH/proxy khác `dig` không?
- Netfilter/CNI/host NAT/security groups có nhiều ranh giới policy không?
- Capture đúng Pod veth/host peer và translated/outer tuple chưa?
- Đã kiểm time windows, capture drops, offload và packet duplication không?
- TCP handshake đã thành công nhưng TLS/HTTP/backend thực sự lỗi chứ?
- Có quyền thay đổi, rollback, và phương pháp đo user-facing before/after chưa?

## 23. Tổng kết

- **Netns xác định interface, IP, routes, socket table và loopback**. Lệnh mạng trên host **không tự tương đương** lệnh của app trong container.
- **`/proc/PID/ns/net` là kiểm tra đầu tiên**. Ghi PID thật, inode namespace và lifecycle để tránh nhầm Pod/replica hoặc PID reuse.
- **`ip netns list` chỉ thấy named namespaces** mà iproute2 quản lý. Containers có thể dùng **anonymous netns**; `nsenter -t PID -n` giúp vào đúng namespace khi có quyền.
- **`nsenter --net` không tự thay mount/rootfs/env/CA/DNS files**. Nếu chẩn đoán DNS/TLS, cần user-space runtime context tương đương hoặc nêu rõ giới hạn.
- **`ss` và loopback theo netns**, nên host không thấy listener không tự chứng minh app không listen. Socket/FD được tạo trước `setns()` là ngoại lệ nâng cao.
- **Pod, host, CNI và cloud có thể lọc traffic ở nhiều chặng**. Không thấy rule trong Pod không nghĩa allow end-to-end.
- **Bắt gói ở đúng ranh giới**: Pod eth0→veth/CNI→host NAT/tunnel→đích. Giữ NAT mapping, actual IP/port, timestamp và capture quality.
- **Ứng dụng dùng proxy, sidecar, DNS cache, TLS trust và CPU quota**; một đường IP bình thường không bảo đảm end-to-end HTTP/gRPC ổn.
- **Không sửa cấu hình theo phỏng đoán**. Lập giả thuyết có thể bác bỏ, thử ít và có quyền, đo lại cùng workload, giữ rollback.

**Nguyên tắc cuối:** khi host Linux kiểm tra thấy “mạng khỏe” nhưng tiến trình thực báo lỗi, trước hết hãy hỏi **lệnh ấy chạy trong cùng network namespace và cùng DNS/proxy/socket context của tiến trình đang lỗi chưa?**. Xác minh đúng ngữ cảnh và ranh giới đo rồi mới khoanh vùng nguyên nhân và quyết định thay đổi.
