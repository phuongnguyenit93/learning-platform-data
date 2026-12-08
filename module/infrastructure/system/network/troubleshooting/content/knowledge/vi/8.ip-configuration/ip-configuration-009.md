# Đối chiếu cấu hình trong tiến trình, container và hệ điều hành chủ

## Mục tiêu và tình huống mở đầu

Một kỹ sư kiểm tra trên máy chủ Linux thấy `curl https://api.example.com` thành công, nhưng ứng dụng chạy trong container trên chính máy ấy vẫn báo `connection timed out`. Trường hợp khác, ứng dụng trong pod Kubernetes kết nối tới `http://127.0.0.1:8080` thành công, trong khi lệnh tương tự ở host trả `connection refused`. Có thể cả hai kết quả đều đúng: **mỗi lệnh đang chạy trong một ngữ cảnh mạng khác nhau**.

Trong chương **Cấu hình IP** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này hướng dẫn đối chiếu cấu hình từ **tiến trình thực sự phát sinh lỗi → container hoặc pod → hệ điều hành chủ → mạng bên ngoài**. Mục đích là xác định đúng chặng xảy ra sự cố bằng IP, route, DNS, TCP, TLS, HTTP, packet capture và log, thay vì sửa cấu hình host khi lỗi chỉ xuất hiện trong một network namespace, hoặc đổ lỗi DNS khi ứng dụng thật đang đi qua proxy.

Sau bài học, bạn có thể:

- Phân biệt **network namespace**, **mount namespace**, cấu hình riêng của tiến trình và cấu hình trên host.
- Đọc đúng IP/interface, route, DNS, `/etc/hosts`, socket lắng nghe, môi trường proxy và chính sách truy cập tại nơi **ứng dụng chạy**.
- Kiểm tra có kiểm soát trên Linux host, tiến trình hệ thống, Docker/Podman và Kubernetes pod; nhận biết tình huống `hostNetwork` hoặc hai container chung network namespace.
- Tìm nguyên nhân khi host truy cập được nhưng container không, khi container tự gọi `localhost` được nhưng bên ngoài không vào được, hoặc khi một pod DNS khác pod còn lại.
- Viết kết luận có bằng chứng và giới hạn, tránh suy luận chỉ từ kết quả `ping`, `nslookup` hay một lần `curl`.

> **Nguyên tắc:** Một phép thử chỉ đại diện cho ứng dụng khi bạn xác định được **điểm chạy lệnh, namespace, interface, địa chỉ nguồn, địa chỉ đích, tên miền, proxy, transport và thời điểm**. “Cùng một máy vật lý” chưa chắc là “cùng một đường mạng”.

## 1. Bốn lớp ngữ cảnh thường bị nhầm

Một tiến trình có thể thừa hưởng mạng của host hoặc được đặt vào network namespace riêng. Container thường sử dụng nhiều loại namespace; container và host có thể dùng chung kernel Linux mà vẫn có các interface, route và socket khác nhau. Ngoài ra, tiến trình vẫn có cấu hình riêng qua biến môi trường, file, bộ nhớ đệm DNS hoặc thư viện kết nối.

| Ngữ cảnh | Thường quyết định điều gì? | Cần đối chiếu bằng gì? |
| --- | --- | --- |
| **Tiến trình ứng dụng** | URL/port thực được gọi, HTTP proxy, `NO_PROXY`, resolver/runtime, DNS cache, IPv4/IPv6, timeout, TLS trust, socket bind | PID, log ứng dụng, cấu hình runtime, biến môi trường đã che dữ liệu nhạy cảm, request/trace ID |
| **Network namespace** | Interface, IP, bảng route/rule, neighbor, cổng lắng nghe, một phần state mạng và netfilter theo namespace | `readlink /proc/<PID>/ns/net`, `ip addr`, `ip route`, `ip rule`, `ss` trong namespace đó |
| **Filesystem/mount của tiến trình** | `/etc/resolv.conf`, `/etc/hosts`, `/etc/nsswitch.conf`, file CA, cấu hình ứng dụng | Đọc file **từ góc nhìn root/mount của đúng tiến trình** hoặc dùng shell trong container tương ứng |
| **Host và hạ tầng bên ngoài** | Veth/bridge, NAT, firewall, CNI, publish port, VPN, uplink, VLAN, DNS/route ở host, network policy | Docker/Podman/network runtime, `ip link`, route/firewall/log trên host, Kubernetes CNI và telemetry |

**Network namespace không chứa mọi thứ liên quan kết nối.** Ví dụ, hai tiến trình **chung network namespace** sẽ có cùng các interface và bảng route cơ bản, nhưng vẫn có thể dùng proxy khác nhau, resolver khác nhau, quy tắc ứng dụng khác nhau hoặc chứng chỉ CA khác nhau. Ngược lại, hai container trên cùng host thường có network namespace riêng; kết quả `127.0.0.1` của chúng không tương đương.

~~~text
                  Tiến trình ứng dụng P
       URL / DNS cache / proxy / timeout / TLS
                           |
                           v
                  Network namespace N
      lo, eth0, IP, neighbor, route, socket, netfilter
                           |
                     veth / CNI / NAT
                           |
                           v
                  Host network namespace H
      bridge, interface vật lý, route, policy, firewall
                           |
                           v
               Gateway / mạng đích / dịch vụ

  File DNS và hosts: còn phụ thuộc mount/root filesystem của P.
  Mọi đường đều có ngoại lệ: --network host, hostNetwork,
  user-mode networking, proxy, overlay hoặc network policy.
~~~

Sơ đồ thể hiện đường đi **thường gặp**, không phải một quy tắc bắt buộc của mọi container runtime. Docker rootless, Docker Desktop, Kubernetes với CNI/eBPF, service mesh và môi trường Windows/WSL2 có thể chuyển tiếp gói hoặc áp chính sách khác mô hình bridge/NAT đơn giản.

### Hiểu đúng `127.0.0.1` và `0.0.0.0`

- `127.0.0.1` là loopback của **network namespace hiện tại**. Một chương trình chạy trong container thường không truy cập được dịch vụ ở `127.0.0.1` của host chỉ bằng cách gọi `127.0.0.1`.
- Dịch vụ bind `127.0.0.1:8080` trong container chỉ nhận kết nối loopback của namespace đó, trừ khi có cơ chế chuyển tiếp đặc biệt. Publish port ở host **không tự bảo đảm** ứng dụng bind loopback bên trong được truy cập qua interface container.
- Dịch vụ bind `0.0.0.0:8080` thường lắng nghe trên mọi địa chỉ **IPv4** phù hợp trong namespace, nhưng vẫn có thể bị firewall, network policy, route hoặc runtime port mapping chặn.
- `::1` và `::` tương ứng với loopback và địa chỉ lắng nghe IPv6; hành vi dual-stack của socket IPv6 phụ thuộc cấu hình ứng dụng và hệ điều hành. Không mặc định socket `::` cũng nhận IPv4.
- `localhost` là hostname, có thể phân giải thành `127.0.0.1`, `::1` hoặc lựa chọn khác theo ứng dụng; nên ghi IP thực tế đã kết nối.

## 2. Chuẩn hóa phép thử trước khi so host và container

Trước tiên mô tả **triệu chứng nghiệp vụ** theo đường đi thực tế:

| Cần ghi | Ví dụ đủ cụ thể |
| --- | --- |
| Tiến trình / workload | Service `payment-api` trong container `app` của pod `payment-api-abc` |
| Điểm nguồn | Pod IP, node, namespace Kubernetes, interface và source address tại thời điểm lỗi |
| Đích logic | `https://api.example.com:443/orders`, HTTP method và hành động thử nghiệm |
| Đích kết nối | IP thực, A/AAAA, TCP hay QUIC/UDP, proxy/mesh có tham gia không |
| Triệu chứng | Timeout trước TCP, lỗi kiểm tra cert, HTTP 503, phản hồi sai hoặc lỗi nghiệp vụ |
| Thời gian | Ngày giờ, múi giờ, tần suất, lần cuối thành công |
| Điểm đối chứng | Cùng endpoint từ host, container khác hoặc pod khác với biến thay đổi được ghi rõ |
| Bằng chứng | Exit code, stderr, remote IP, DNS/TCP/TLS timing, log, request ID |

Các hostname `example.com` và IP `203.0.113.10`, `192.0.2.10`, `198.51.100.10`, `2001:db8::10` trong bài là **giá trị dành cho tài liệu**, không phải đích thử nghiệm thật. Chỉ chạy phép thử tới endpoint, tài khoản và môi trường được cho phép. Với API có tác dụng phụ, dùng health endpoint hoặc request thử nghiệm an toàn đã được phê duyệt.

### Những thứ phải giữ giống nhau

Giữa hai phép thử, giữ **scheme, hostname, port, path, method, thời điểm, kỳ vọng trả lời** và nếu có thể cùng chính sách proxy/TLS. Nếu bạn đổi từ `https://api.example.com` trên host sang `http://203.0.113.10` trong container, bạn đã đổi DNS, TLS, SNI, HTTP Host, port mặc định và có thể cả backend. Kết quả không xác định biến nào gây khác biệt.

**Quy tắc báo cáo:** “Host thành công, container lỗi” chỉ là điểm khởi đầu. Muốn kết luận do mạng container, cần xác nhận chúng đang truy cập **cùng dịch vụ logic**, qua điều kiện đã được đối chiếu.

## 3. Đọc network namespace của tiến trình trên Linux

### 3.1. Xác định PID và namespace thực tế

Giả sử ứng dụng là một service do systemd quản lý; thay `example.service` bằng tên thật:

~~~bash
# Xác định PID chính của dịch vụ và cấu hình cô lập mạng ở mức systemd
systemctl show example.service \
  -p MainPID -p PrivateNetwork -p NetworkNamespacePath

# Từ shell trên host, ghi network namespace của shell và PID 1 trên host
readlink /proc/self/ns/net
readlink /proc/1/ns/net

# Ví dụ khi đã xác minh PID 4242 là tiến trình cần điều tra
APP_PID=4242
readlink /proc/$APP_PID/ns/net
~~~

Kết quả thường có dạng `net:[402653XXXX]`. Hai symlink có **cùng inode namespace** cho thấy tại thời điểm đo các tiến trình đang ở cùng network namespace. Inode khác cho thấy namespace khác. **Không dùng `/proc/1` từ trong một container để mặc định chỉ PID 1 của host**: PID namespace của container có thể khiến `/proc/1` là tiến trình đầu tiên bên trong container.

Ghi rõ PID thuộc hệ điều hành chủ hay bên trong container; PID có thể đổi sau restart. `ip netns list` thường chỉ liệt kê **named network namespaces** do công cụ iproute2 quản lý, không liệt kê đầy đủ mọi namespace của container. Việc danh sách trống không chứng minh máy không có netns riêng.

### 3.2. Đọc IP/route từ host và từ namespace của PID

~~~bash
# GÓC NHÌN HOST: chỉ đọc hiện trạng
ip -br link
ip -br -4 addr
ip -br -6 addr
ip -4 route
ip -6 route
ip rule show
ip -4 route get 203.0.113.10
ss -lnt

# GÓC NHÌN NETWORK NAMESPACE CỦA TIẾN TRÌNH 4242
# Cần quyền phù hợp để vào namespace. Không thay đổi cấu hình.
APP_PID=4242
sudo nsenter -t "$APP_PID" -n -- ip -br addr
sudo nsenter -t "$APP_PID" -n -- ip -4 route
sudo nsenter -t "$APP_PID" -n -- ip -6 route
sudo nsenter -t "$APP_PID" -n -- ip rule show
sudo nsenter -t "$APP_PID" -n -- ip -4 route get 203.0.113.10
sudo nsenter -t "$APP_PID" -n -- ss -lnt
~~~

`nsenter -n` chạy **lệnh kiểm tra** trong network namespace của tiến trình đích, nhưng không tự thay thế toàn bộ filesystem, biến môi trường, ID người dùng hoặc logic của chính ứng dụng. Cụ thể, nếu dùng `nsenter -n -- getent hosts ...` mà không tham gia mount namespace phù hợp, công cụ có thể vẫn đọc `/etc/resolv.conf` của host; đó **không phải** phép thử DNS tương đương với tiến trình đích.

**Bảng route của tiến trình khác host chưa chắc là lỗi:** container bridge thông thường có IP và default gateway riêng, trong khi host route tới bridge và uplink. Điều cần xác minh là **có tuyến phù hợp để tới IP đích, gateway/next hop còn tiếp cận được, nguồn IPv4/IPv6 được chọn thế nào và chính sách có chặn không**.

Nếu ứng dụng được cấu hình bind vào một source IP cụ thể, dùng VRF, policy routing theo UID, packet mark hoặc socket option, kết quả `ip route get <IP>` mặc định chỉ là **dự đoán cho một ngữ cảnh nhất định**; có thể không phản ánh route của socket thực tế. Khi cần điều tra sâu, bổ sung source address, UID/mark (nếu đã biết), kết nối thực và trace ở mạng/ứng dụng. Không kết luận tuyến hỏng chỉ từ một lần chạy lệnh route tổng quát.

### 3.3. Cấu hình DNS nhìn từ filesystem của tiến trình

~~~bash
# File của host
cat /etc/resolv.conf
cat /etc/nsswitch.conf
cat /etc/hosts

# Đọc từ root filesystem mà tiến trình đích nhìn thấy.
# Lệnh có thể cần quyền và file có thể không tồn tại trong image tối giản.
APP_PID=4242
sudo cat /proc/$APP_PID/root/etc/resolv.conf
sudo cat /proc/$APP_PID/root/etc/hosts
sudo cat /proc/$APP_PID/root/etc/nsswitch.conf
~~~

Đường `/proc/$APP_PID/root/...` giúp nhìn vào root filesystem gắn với tiến trình, nhưng một ứng dụng có thể dùng resolver khác: DNS cache của runtime, DoH, cấu hình DNS riêng, tệp không theo chuẩn hoặc proxy phân giải thay. File `/etc/resolv.conf` cũng có thể là symlink, bind mount hoặc do runtime tạo động. Do đó, kết hợp **file cấu hình + lệnh tra tên trong môi trường thực + log ứng dụng**.

Trên Linux, `getent ahosts api.example.com` dùng cơ chế tra tên của thư viện hệ thống (NSS trong môi trường thích hợp), trong khi `dig` hỏi DNS trực tiếp theo cấu hình công cụ; hai kết quả có thể khác do `/etc/hosts`, search domain, cache hoặc thư viện ứng dụng. Một tiến trình Java/Go/Node/Python còn có thể cache hoặc chọn resolver/IPv4/IPv6 khác với `getent`. Phải kiểm tra đúng **client gây lỗi** trước khi khẳng định DNS đã được kiểm chứng.

## 4. Đối chiếu container Docker hoặc Podman với host

### 4.1. Xác định kiểu mạng trước

Ví dụ một container tên `webapp` trên Docker:

~~~bash
# Chỉ đọc một số thuộc tính cần thiết; không in toàn bộ inspect
# vì metadata rộng có thể chứa biến môi trường bí mật.
docker inspect --format '{{.State.Pid}} {{.HostConfig.NetworkMode}}' webapp
docker inspect --format '{{json .NetworkSettings.Networks}}' webapp

# Xem cổng publish ở runtime/host, nếu có
docker port webapp

# Xem mạng do Docker quản lý
docker network ls
~~~

Tương tự, với Podman dùng `podman inspect`, `podman port` và `podman network ls` khi phiên bản cung cấp tùy chọn tương ứng. Cần đọc đúng network mode: bridge, host, none, mạng do người dùng tạo, container dùng chung network namespace hoặc cơ chế rootless. Chạy công cụ quản lý container có thể đòi quyền đặc biệt; chỉ sử dụng quyền được cấp.

| Kiểu mạng/thành phần | Điều thường xảy ra | Điều cần kiểm tra |
| --- | --- | --- |
| Docker bridge | Container có địa chỉ và route riêng, qua bridge/veth; NAT hoặc publish port tùy chiều | IP/route trong container, veth/bridge, host forwarding/firewall/NAT |
| User-defined bridge | Các container cùng mạng có thể phân giải tên qua DNS do Docker cung cấp | Network membership, DNS thực tế trong container và port đích |
| `--network host` trên Linux phù hợp | Container dùng network namespace host | Vẫn có thể khác mount, proxy, DNS file, ứng dụng và permission |
| `--network none` | Không có kết nối mạng ngoài theo cấu hình mặc định, thường chỉ còn loopback | Đây có phải thiết kế mong đợi hay không |
| Dùng chung namespace với container khác | Hai container thấy cùng loopback/interface/socket port space | Container phụ và chính có thể khác filesystem, resolver, proxy |
| Rootless, Docker Desktop, WSL2 | Có thể tồn tại VM hoặc user-mode forwarding nằm giữa host và container | Xác định “host” đang nói tới Windows/macOS, Linux VM hay namespace nào |

Docker có thể tạo resolver nội bộ `127.0.0.11` trên các mạng do runtime quản lý; địa chỉ này là **resolver theo ngữ cảnh container**, không phải DNS server chung của host. Đừng coi `127.0.0.11` là bằng chứng cấu hình DNS sai khi nó là thiết kế của mạng Docker đó.

### 4.2. Chạy lệnh ngay trong container

~~~bash
# Công cụ chỉ hoạt động nếu image có shell và binary tương ứng.
docker exec webapp sh -c 'ip -br addr; ip route; cat /etc/resolv.conf'
docker exec webapp sh -c 'cat /etc/hosts; getent hosts api.example.com'
docker exec webapp sh -c 'ss -lnt'

# Lấy PID host của container nếu cần đối chiếu với netns từ host
docker inspect --format '{{.State.Pid}}' webapp
~~~

Không phải image nào cũng có `sh`, `ip`, `ss`, `getent` hoặc `curl`; các image distroless có thể chỉ chứa một binary ứng dụng. Việc lệnh thiếu **không** nói lên rằng network container hỏng. Có thể đối chiếu namespace qua PID host bằng công cụ đã có trên host, dùng telemetry runtime hoặc phương pháp debug được đội vận hành phê duyệt. Đừng tự cài gói, thêm đặc quyền hoặc thay image production chỉ để chạy lệnh.

Nếu container có `curl`, chạy **cùng URL**, cùng method và kiểm tra như host:

~~~bash
# Từ HOST
curl -sS -o /dev/null \
  -w 'status=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 https://api.example.com/health

# Từ CONTAINER
docker exec webapp curl -sS -o /dev/null \
  -w 'status=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 https://api.example.com/health
~~~

Thay endpoint `/health` bằng đường dẫn thật được cho phép. `status=000` chỉ có nghĩa curl chưa nhận được HTTP status hợp lệ; **exit code và stderr** mới giúp xác định lỗi phân giải tên, TCP, TLS hay timeout. Các mốc thời gian curl là thời gian tích lũy từ đầu request; không được xem chúng là thời lượng độc lập của từng giai đoạn.

**Lưu ý:** Cùng kết quả `curl` không bảo đảm tiến trình ứng dụng dùng cùng proxy, CA hoặc cache DNS. Curl có thể đọc biến môi trường proxy của shell và dùng hệ thống tin cậy khác runtime. Mục tiêu là xác định **phép thử tương đương ở đâu và khác ở đâu**.

### 4.3. Vì sao host vào được cổng publish nhưng container không?

Giả sử runtime công bố `8080:8080`. Đây là hai góc nhìn khác nhau:

~~~text
           Host namespace                      Container namespace
       curl http://127.0.0.1:8080                     ...
                    |                                  |
          publish port / DNAT / proxy                  |
                    |                                  |
                    +--------------------------► 172.x.x.x:8080
                                                   │
                                          App listen 0.0.0.0:8080?

Nếu app chỉ listen 127.0.0.1:8080 trong container,
đường từ host tới IP interface của container thường không tới listener đó.
~~~

Đọc kết quả `ss -lnt` trong container và `docker port` trên host; đừng suy từ cổng publish rằng tiến trình đã lắng nghe đúng địa chỉ. Nếu app listen `0.0.0.0:8080` mà host vẫn không vào được, kiểm tra port mapping, địa chỉ host được bind, NAT/firewall, đường forwarding và log runtime. Cổng container và cổng host có thể khác nhau, ví dụ `127.0.0.1:18080 → container:8080`.

Một kết nối từ container tới `127.0.0.1:8080` chỉ kiểm tra listener **trong namespace container đó**, không kiểm tra cổng publish ở host. Nếu Docker Desktop hoặc môi trường rootless dùng cơ chế chuyển tiếp riêng, cần xác định chính xác vị trí probe thay vì giả định mọi đường đều đi qua cùng Docker bridge của Linux host.

## 5. Kubernetes: phân biệt container, pod, node và Service

### 5.1. Pod có chung network namespace

Trong kiến trúc Kubernetes thông thường, **các container cùng một pod dùng chung network namespace**: chúng thấy cùng Pod IP, interface và `localhost`. Điều đó cho phép app và sidecar giao tiếp qua `127.0.0.1:<port>`, nhưng đồng thời hai tiến trình không thể cùng bind một địa chỉ/cổng TCP giống nhau trong cùng namespace.

Tuy nhiên, container vẫn có filesystem, biến môi trường, credential và cấu hình ứng dụng riêng. **DNS file hoặc cấu hình proxy có thể khác theo mount/biến môi trường**, ngay cả khi container cùng pod chia sẻ IP/route.

| Điểm thử | Điểm được kiểm tra | Lỗi dễ suy diễn sai |
| --- | --- | --- |
| Lệnh trên **node** | Network namespace và DNS/route của node | Thành công không chứng minh pod từ node này truy cập được |
| `kubectl exec` vào container **app** | Góc nhìn của container app, gồm netns pod và filesystem/env của app shell | Không chắc mô phỏng DNS cache/TLS/proxy của tiến trình app |
| `kubectl exec` vào **sidecar** | Cùng netns pod, nhưng có thể khác file DNS, env, CA và chính sách gửi request | Sidecar curl tốt không bảo đảm app tốt |
| Pod khác cùng namespace Kubernetes | Network namespace khác; có thể khác node, label, policy và DNS | “Cùng Kubernetes namespace” không nghĩa là cùng đường dữ liệu |
| Kubernetes **Service** | Tên/ClusterIP/virtual service tới các endpoint sau policy/load balancing | Tới Service được không đồng nghĩa Pod IP riêng được, và ngược lại |
| Pod `hostNetwork: true` | Dùng netns của node | DNS policy vẫn có thể khác host; cần kiểm tra cấu hình pod |

Một pod có thể có nhiều interface khi dùng plugin mạng thứ cấp; điều này không thay đổi nguyên tắc **cần đọc route/source thực trong namespace**. Trên cluster dùng service mesh, sidecar hoặc ambient proxy, đường request của app có thể qua interception, mTLS hoặc policy riêng; lệnh `curl` trong debug container có thể không đại diện đầy đủ cho traffic ứng dụng nếu không có cùng redirect/policy.

### 5.2. Thu thập dữ liệu read-only từ pod và workload

Ví dụ minh họa namespace `demo`, pod `web-abc123`, container `app`; hãy thay bằng tên hiện có:

~~~bash
# Tìm pod và node thực sự chứa workload
kubectl get pod -n demo -o wide

# Kiểm tra cấu hình pod (bao gồm pod IP, node, network, DNS policy)
kubectl get pod web-abc123 -n demo -o yaml

# Khi image hỗ trợ shell và công cụ tương ứng:
kubectl exec -n demo web-abc123 -c app -- sh -c \
  'ip -br addr; ip route; cat /etc/resolv.conf; cat /etc/hosts'

# Xem các hostname được phân giải trong đúng container
kubectl exec -n demo web-abc123 -c app -- getent hosts api.example.com

# Xem socket lắng nghe (khi ss có sẵn)
kubectl exec -n demo web-abc123 -c app -- ss -lnt

# Kiểm tra Service và endpoint khi sự cố liên quan tên Service
kubectl get svc -n demo
kubectl get endpointslice -n demo -l kubernetes.io/service-name=api -o wide
~~~

`kubectl get pod -o yaml` và `describe` có thể chứa metadata nội bộ, địa chỉ, mount và tham chiếu tới Secret. Chỉ trích các trường thực sự cần điều tra, che định danh nhạy cảm khi chia sẻ; không xuất toàn bộ `env`, token hoặc secret vào báo cáo.

Kubernetes `NetworkPolicy` có thể hạn chế traffic theo pod labels, namespace, đích và cổng, nhưng **chỉ khi plugin CNI thực thi** và điều kiện chính sách tương ứng được áp dụng. Vì vậy nếu hai pod khác nhãn có kết quả khác nhau, cần đối chiếu policy và CNI:

~~~bash
kubectl get networkpolicy -n demo
kubectl get pod web-abc123 -n demo --show-labels
~~~

Lưu ý `NetworkPolicy` là một khả năng, không phải lời giải mặc định cho mọi timeout: DNS, CNI route, NAT, node, service proxy, ứng dụng đích hoặc cloud firewall cũng có thể liên quan.

### 5.3. DNS và Service trong Kubernetes

Pod thường có `/etc/resolv.conf` do kubelet/runtime tạo theo `dnsPolicy` và `dnsConfig`. Với chính sách phù hợp, nó có thể trỏ tới Cluster DNS (thường là CoreDNS) và chứa search suffix kiểu `<namespace>.svc.cluster.local`. **Đây chỉ là ví dụ mặc định**, tên miền cluster, DNS IP và `ndots` phụ thuộc cấu hình thực.

Một ứng dụng gọi `api` trong namespace `demo` có thể được mở rộng bằng search domain thành tên Service `api.demo.svc.cluster.local`. Lệnh tương tự chạy trên node hoặc ngoài cluster không nhất thiết phân giải được tên ngắn `api` hoặc truy cập ClusterIP.

**Các câu hỏi phân biệt có ích:**

1. Tên đã được mở rộng và trả về IP nào **bên trong container app**?
2. Pod `dnsPolicy` dùng Cluster DNS hay DNS của node? Có `hostNetwork` hoặc `dnsConfig` tùy chỉnh không?
3. Lỗi xảy ra khi phân giải tên Service, khi nối tới ClusterIP hay khi nối tới **Pod IP endpoint**?
4. Service có endpoint phù hợp và chúng thực sự ready không? Có policy, port hoặc app listener khác nhau không?
5. Kết quả có phụ thuộc node chứa pod không, hay phụ thuộc nhãn/policy của workload?

Thử `curl` từ node tới ClusterIP thất bại **không đủ** kết luận Service hỏng cho pod; không phải mọi môi trường triển khai ClusterIP theo cùng cách từ host. Ngược lại, curl tới Pod IP thành công không bảo đảm tên Service, load balancing hoặc policy phía client hoạt động.

## 6. DNS, proxy và cấu hình ứng dụng có thể làm hai tiến trình khác nhau

Network namespace giống nhau vẫn có thể tạo kết quả khác nhau vì **cơ chế mà tiến trình dùng trước khi mở socket**.

### 6.1. Bảng kiểm cấu hình theo tiến trình

| Yếu tố | Host shell | App/container/pod | Ý nghĩa khi khác nhau |
| --- | --- | --- | --- |
| `/etc/resolv.conf` | Resolver và search domain của host | Resolver/search domain do runtime hoặc mount riêng | Cùng hostname có thể ra IP khác hoặc timeout |
| `/etc/hosts` | Mục ghi thủ công của host | Runtime có thể thêm hostname/container IP/host aliases | Tra tên không cần DNS; `dig` và `getent` có thể khác |
| NSS/runtime resolver | libc và cấu hình host | Go/Java/Node/Python, cache, DNS library riêng | Cùng file DNS nhưng kết quả truy vấn hoặc TTL khác |
| HTTP(S) proxy | Biến env của shell | Proxy ở service config, env, sidecar, JVM flags | Gói ra IP proxy thay vì IP đích; DNS có thể xảy ra tại proxy |
| `NO_PROXY` và domain nội bộ | Đường trực tiếp/bypass | Danh sách bỏ qua proxy khác | Một request qua proxy, request kia không |
| TLS trust/SNI | CA store của host, URL của CLI | CA bundle/runtime, SNI, client cert riêng | TCP thành công nhưng HTTPS vẫn lỗi trong app |
| IPv4/IPv6 và chọn address | Tool chọn một A/AAAA | Runtime hoặc Happy Eyeballs chọn khác | Host tốt qua IPv4, app lỗi qua IPv6 hoặc ngược lại |
| Timeout, retry, DNS cache | Tùy CLI | Tùy cấu hình app và connection pool | Lỗi của app có thể tồn tại sau khi CLI thử lại thành công |
| Bind address và port | Listener host | Listener container/pod/sidecar | `127.0.0.1` và `0.0.0.0` mang phạm vi khác |

### 6.2. Không để lộ thông tin proxy và chứng thực khi kiểm tra

Khi điều tra biến môi trường, chỉ liệt kê **tên** biến trước, không in nguyên giá trị vì URL proxy có thể chứa username/password:

~~~bash
# Từ shell đang điều tra: chỉ hiển thị TÊN biến, không hiển thị giá trị
env | cut -d= -f1 | grep -Ei '^(http|https|all|no)_proxy$'

# Xác định ứng dụng có cấu hình proxy/CA riêng bằng cách xem
# tài liệu vận hành và log cấu hình đã che dữ liệu nhạy cảm.
~~~

Cần thận trọng với `docker inspect` toàn bộ, `kubectl exec -- env`, `/proc/<PID>/environ`, `curl -v` và dump HTTP header: chúng có thể phơi bày token, proxy credentials, cookie hoặc cấu hình bí mật. Để so proxy trực tiếp và proxy trung gian, dùng endpoint thử nghiệm và chế độ kết nối được **chính sách cho phép**; không tự dùng `--noproxy '*'` để vượt proxy bắt buộc trong môi trường sản xuất.

### 6.3. Phân biệt lỗi DNS với lỗi kết nối tới một IP cụ thể

Giả sử ứng dụng truy cập `https://api.example.com/health` và đã xác minh một endpoint hợp lệ là `203.0.113.10`. Trong **cùng ngữ cảnh** có thể so:

~~~bash
# Thử bằng hostname theo cấu hình của curl ở môi trường hiện tại
curl -sS -o /dev/null --connect-timeout 4 --max-time 12 \
  -w 'code=%{http_code} ip=%{remote_ip}\n' \
  https://api.example.com/health

# Giữ hostname trong URL, TLS SNI, tên kiểm tra chứng chỉ
# và HTTP Host; chỉ thay IP kết nối cho hostname/cổng này
curl -sS -o /dev/null --connect-timeout 4 --max-time 12 \
  --resolve 'api.example.com:443:203.0.113.10' \
  -w 'code=%{http_code} ip=%{remote_ip}\n' \
  https://api.example.com/health
~~~

**Không** dùng `https://203.0.113.10/health` như đối chứng tương đương HTTPS bằng tên: URL IP có thể đổi TLS SNI, kiểm tra hostname trong chứng chỉ và HTTP Host. `--resolve` rất hữu ích với kết nối trực tiếp nhưng nếu client dùng HTTP/HTTPS proxy thì **proxy có thể phân giải đích thay**, nên chưa chắc IP ép ở máy khách được dùng. Cần xác nhận luồng proxy/CONNECT và log nơi thực sự mở kết nối.

Nếu phép thử với `--resolve` thành công còn truy cập bình thường lỗi phân giải **trong cùng môi trường**, nghi vấn DNS/resolver mạnh hơn. Nếu chỉ một IP đích hỏng, kiểm tra CDN/backend, route, family IPv4/IPv6 hoặc chính sách đích; đừng gọi đó là “DNS server chết” khi DNS đã trả lời thành công.

## 7. Khi route và DNS đúng mà kết nối vẫn hỏng: mở rộng theo tầng

Một network namespace có IP, default route và DNS hợp lệ **chưa chứng minh** đường dữ liệu tới đích hoạt động:

| Quan sát từ đúng workload | Nhánh kiểm tra tiếp theo |
| --- | --- |
| Không có route tới IP hoặc source address không hợp lệ | Bảng route/rule, interface, CNI/bridge, VLAN, route source/policy |
| Resolver timeout hoặc trả `SERVFAIL` | DNS từ môi trường đó, search domain, CoreDNS/Docker DNS, proxy, forwarder |
| DNS tốt nhưng TCP SYN không nhận SYN-ACK | Route đi/về, namespace/veth/bridge, NAT, firewall, CNI/network policy, listener |
| TCP bị `Connection refused` | Listener đích/cổng, RST từ đích hoặc thiết bị trung gian, publish port, bind address |
| TCP 443 tốt nhưng TLS fail | SNI, CA/cert, TLS policy, sidecar/inspection, client certificate, clock |
| TLS tốt nhưng HTTP 401/403 | Auth/role, WAF, mTLS policy, tenant, token/session |
| HTTP 502/503/504 | Ingress/service proxy, backend health, upstream timeout, request ID và logs |
| HTTP 200 ở `/health` nhưng nghiệp vụ lỗi | Đúng method/path và API phụ chưa? DNS/HTTP của dependency khác? |

Chú ý **transport**: `Test-NetConnection -Port 443` và `nc -vz` kiểm tra TCP, trong khi HTTP/3 dùng QUIC trên UDP 443. Một phép thử TCP thành công không chứng minh cùng kết quả trên QUIC. Ngoài ra, `ping` dùng ICMP có thể bị lọc; ping thành công không chứng minh HTTP, và ping thất bại không chứng minh ứng dụng không truy cập được.

### Quan sát gói ở hai namespace khi cần

Với môi trường được phép thu thập, so capture ở **interface nguồn bên trong namespace**, veth/bridge host hoặc phía đích; giới hạn thời gian và dữ liệu:

~~~bash
# Ví dụ: từ đúng netns của tiến trình đích, quan sát một IP/cổng
# Thay PID, interface eth0 và IP ví dụ theo nơi cần đo.
APP_PID=4242
sudo nsenter -t "$APP_PID" -n -- \
  tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'host 203.0.113.10 and (tcp port 443 or udp port 443)'
~~~

Nếu trong namespace thấy SYN gửi ra nhưng host uplink không thấy, kiểm tra interface/route, bridge/veth, policy và điểm bắt gói. Nếu uplink thấy SYN nhưng không thấy trả lời, cần thêm capture/log ở gateway, firewall và đích để biết gói mất chiều đi hay chiều về. Không có SYN-ACK **ở một điểm** chưa chỉ ra thiết bị nào gây mất.

Chú ý NAT: IP nguồn và cổng có thể thay đổi giữa netns, host và phía đích; phải đối chiếu conntrack/NAT hoặc 5-tuple trước/sau dịch để ghép đúng phiên. Với eBPF, service mesh, overlay hoặc user-mode networking, đường capture có thể khác sơ đồ veth truyền thống. Không tự flush iptables/nftables/conntrack, restart CNI hay thay route để “thử” khi chưa có bằng chứng.

## 8. Bốn tình huống thực hành có lời giải

### Tình huống A — Host phân giải DNS được, container không được

**Bối cảnh giả định:** Dịch vụ `billing` chạy trong container Docker; host truy cập `https://api.example.com/health` thành công, ứng dụng ghi “name resolution failed”.

| Phép thử | Quan sát |
| --- | --- |
| Host `getent hosts api.example.com` | Trả IP hợp lệ |
| Container `/etc/resolv.conf` | Dùng resolver theo network container, khác host |
| Container `getent hosts api.example.com` | Timeout |
| Container gọi IP đích bằng `curl --resolve` giữ hostname | TCP/TLS/HTTP thành công qua đường trực tiếp được phép |
| Docker/controller log | DNS upstream dành cho mạng container không trả lời đúng thời điểm |

**Nhận định:** Có bằng chứng mạnh cho **đường phân giải tên trong ngữ cảnh container**, chưa chứng minh resolver host có lỗi và chưa xác định upstream nào hỏng. Cần đối chiếu resolver thực, cấu hình network container, DNS forwarding, firewall và log theo timestamp. Không thay `/etc/resolv.conf` của host hoặc hardcode IP vào ứng dụng khi chưa xác minh cơ chế DNS container.

**Ngoại lệ phải ghi:** Nếu ứng dụng dùng proxy còn lệnh đối chứng `curl` đi trực tiếp, chúng chưa tương đương; cần đo lại cùng chính sách proxy.

### Tình huống B — Trong container gọi localhost được, từ host không tới

**Bối cảnh giả định:** Container `webapp` publish port `18080:8080`, trong container chạy `curl http://127.0.0.1:8080/health` thành công; host `curl http://127.0.0.1:18080/health` trả `Connection refused`.

**Bằng chứng:** `ss -lnt` **bên trong container** cho thấy app chỉ bind `127.0.0.1:8080`, không bind IP interface container. `docker port` xác nhận host publish `18080` tới port container `8080`.

**Nhận định:** App đang nghe trên **loopback riêng của container**; điều đó giải thích vì sao lưu lượng qua IP interface container thường không tới listener. Kiểm tra yêu cầu bind của ứng dụng, chính sách công bố dịch vụ và thay đổi được phép để listen địa chỉ phù hợp; sau khi sửa đo lại từ container, host và điểm mạng dự kiến. Không tuyên bố Docker NAT hỏng chỉ từ kết quả ban đầu.

### Tình huống C — Hai pod cùng node, chỉ một pod gọi Service được

**Bối cảnh giả định:** Pod A và B đều trên node N và cùng namespace Kubernetes. A phân giải `orders.demo.svc.cluster.local` thành IP Service và truy cập TCP thành công; B phân giải cùng tên nhưng TCP timeout.

**Quan sát bổ sung:** B có nhãn workload khác A. `NetworkPolicy` được CNI áp dụng chỉ cho phép nhóm client mang nhãn của A tới port Service/backend.

**Nhận định:** Phạm vi ảnh hưởng nằm ở **policy theo danh tính workload/pod**, không phải “mạng node N hỏng”. Cần đối chiếu selectors, CNI policy thực thi, endpoint, port và log chặn; xác minh quyền truy cập mà B thực sự được yêu cầu. Không tự xóa policy toàn namespace để đạt kết quả thử.

**Một khả năng khác:** Nếu B còn dùng `dnsPolicy` khác hoặc file resolver sai, có thể nó thất bại ngay trước bước TCP. Vì vậy phải ghi kết quả DNS và IP đích trong từng phép thử, không bỏ qua các bước chỉ vì cùng node.

### Tình huống D — Host và pod cùng IP đích nhưng lỗi TLS khác nhau

**Bối cảnh giả định:** Host kết nối `https://api.example.com` thành công, pod trong cùng node kết nối TCP 443 thành công nhưng ứng dụng báo lỗi certificate authority. `curl` trong pod với CA riêng cũng lỗi.

**Nhận định:** Đường IP/TCP **của phép thử đó** đã làm việc; nghi vấn ưu tiên là **trust store, proxy kiểm tra TLS, sidecar, mTLS hoặc cấu hình TLS của workload**, không phải lỗi default route chỉ vì pod và host khác nhau. Kiểm tra chain CA và SNI/hostname trong URL, cấu hình runtime, có interception hay không và chứng chỉ phù hợp. Không dùng `curl -k`/`--insecure` làm tiêu chí xác nhận dịch vụ khỏe.

## 9. Các sai lầm thường gặp

1. **Dùng host `ip route` thay route của tiến trình:** Container có default route riêng, còn host có thể đi qua bridge/NAT hoặc một VPN khác.
2. **Chạy `nsenter -n getent` rồi kết luận DNS giống ứng dụng:** Vào mỗi netns chưa thay mount namespace, file resolver hay logic runtime. Cần đối chiếu filesystem và client thực.
3. **Coi `ip netns list` trống nghĩa là không có container namespace:** Danh sách named netns không thể hiện tất cả netns đang tồn tại.
4. **Nhầm `localhost` của pod/container với host:** Loopback gắn với network namespace; với Kubernetes pod, các container **cùng pod** chia sẻ loopback.
5. **Chỉ xem `docker port`/Kubernetes Service rồi kết luận app đã listen:** Phải kiểm tra bind address và cổng trong workload, endpoints và policy thực.
6. **Coi host `dig` tốt là DNS ứng dụng tốt:** Hosts file, NSS, CoreDNS, Docker DNS, DoH, proxy và runtime cache có thể khác.
7. **Đồng nhất `curl` trong shell với tiến trình production:** Biến môi trường, CA store, proxy, connection pool, timeout, DNS cache và HTTP version có thể khác.
8. **Coi pod cùng namespace Kubernetes là chung network namespace:** Chỉ các container **trong cùng pod** thường chia sẻ network namespace; hai pod khác nhau có địa chỉ/route/policy riêng.
9. **Kết luận lỗi routing khi `curl` báo 403/503:** HTTP response nghĩa là đã nhận được phản hồi ở tầng ứng dụng/proxy cho phép thử đó; cần xem policy/backend.
10. **Đổi cấu hình nhiều nơi cùng lúc:** Thay DNS host, restart container, đổi policy và đổi image cùng lúc sẽ làm mất khả năng xác định nguyên nhân.

## 10. Quy trình xử lý có thể lặp lại

Thực hiện từ **điểm gây lỗi** và đi ra ngoài theo chứng cứ:

1. **Chốt tiến trình và thao tác:** PID/workload/container/pod, URL/method, thời điểm, lỗi nguyên văn và request ID. Xác định runtime, proxy, service mesh và người sở hữu.
2. **Phân biệt namespace:** Xem process netns, netns host, chế độ container/`hostNetwork` và vị trí của các interface.
3. **Kiểm tra cấu hình của đúng workload:** IP, route/rule, source address, `/etc/resolv.conf`/`hosts`, cache DNS, proxy, TLS store, bind address/socket.
4. **Lặp cùng phép thử tại hai điểm:** Một lần ở workload lỗi, một lần ở host hoặc workload tốt. Ghi IP thực, status, exit code, DNS/TCP/TLS timing, transport và proxy.
5. **Chọn một lớp khác biệt:** DNS? Route/neighbor? TCP? TLS? HTTP/backend? Kiểm tra log hoặc capture tại ranh giới đó, tránh mở rộng không cần thiết.
6. **Đối chiếu hạ tầng:** Veth/bridge, CNI, NAT/firewall, NetworkPolicy, Service/endpoints, proxy, gateway, route chiều về. Kiểm tra nguồn/đích cùng cửa sổ thời gian.
7. **Kết luận có điều kiện và giao việc:** Ghi điều đã quan sát, điều chưa kiểm chứng, độ rộng ảnh hưởng và phép thử phân biệt tiếp theo. Chỉ đổi cấu hình theo quy trình sau khi xác nhận giả thuyết.

### Sơ đồ ra quyết định

~~~text
Ứng dụng lỗi kết nối
        |
        v
Đã tái hiện từ đúng tiến trình/container/pod chưa?
        | Không → xác định PID, namespace, cấu hình runtime
        | Có
        v
DNS và đích kết nối có đúng với hostname/URL/proxy?
        | Không → resolver, hosts, proxy, DNS cache, search domain
        | Có
        v
Namespace có IP, route, source và next hop phù hợp?
        | Không → interface, veth/CNI, route/rule, VLAN, NAT
        | Có
        v
TCP/QUIC tới IP:port có hoạt động?
        | Không → listener, bridge, firewall/policy, đường đi/về
        | Có
        v
TLS hợp lệ và HTTP đúng thao tác trả phản hồi mong đợi?
        | Không → cert/SNI/proxy/mesh, ingress, backend, auth, API
        | Có → đối chiếu trường hợp lỗi gián đoạn, phiên ứng dụng,
               lựa chọn IP/edge và khoảng thời gian xảy ra lỗi
~~~

Đây là **thứ tự gợi ý**, không phải ràng buộc phải chạy đủ mọi công cụ. Nếu đã có HTTP 503 cùng request ID tại ingress, có thể bắt đầu điều tra backend. Nếu tiến trình báo resolver timeout trước khi có socket TCP, điều tra DNS và cấu hình runtime trước.

## 11. Mẫu báo cáo sự cố

~~~text
Thời điểm/múi giờ: ...
Ứng dụng và thao tác thất bại: ...
Host/node (ID đã làm sạch): ...
PID/service, container, pod, namespace Kubernetes: ...
Network namespace (inode/mode), hostNetwork/bridge/CNI: ...
Góc nhìn nguồn: IP/interface/route/source IPv4 hoặc IPv6: ...
URL hostname/method/port, IP thực, transport: ...
Resolver, hosts, search domain, DNS cache (nếu biết): ...
Proxy/NO_PROXY, sidecar/mesh và TLS trust (đã che dữ liệu nhạy cảm): ...
Listener/bind address/cổng: ...
Quan sát từ workload: exit code, stderr, DNS/TCP/TLS/HTTP timing/status
Quan sát từ host/điểm tốt: cùng endpoint và biến khác biệt đã ghi
Packet/log/metric: tại netns, veth/bridge, firewall/CNI, đích: ...
Phạm vi tạm xác nhận: ...
Giả thuyết ưu tiên và bằng chứng: ...
Điều chưa xác minh hoặc chưa tương đương giữa phép thử: ...
Phép đo phân biệt tiếp theo và đội phụ trách: ...
~~~

Không đưa secret, token, cookie, mật khẩu, private key, file environment nguyên bản hoặc nội dung traffic nhạy cảm vào ticket. Hạn chế quyền thực thi `nsenter`, `docker exec`, `kubectl exec` và capture theo chính sách của tổ chức; các ví dụ ở đây nhằm **quan sát**, không tự cấp thêm quyền hoặc thay đổi cấu hình.

## 12. Tự kiểm tra

**Câu 1.** `ip route` trên host có default gateway tốt, nhưng tiến trình trong container báo `Network is unreachable`. Có thể khẳng định route container tốt không?

**Gợi ý:** Không. Đọc IP/route/source trong **network namespace của tiến trình**, xem network mode, bridge/veth và policy. Host có route không đồng nghĩa netns khác có cùng route.

**Câu 2.** Hai container cùng pod Kubernetes, một container truy cập `127.0.0.1:9000` được, container kia không. Điều nào phải kiểm tra?

**Gợi ý:** Chúng thường chia sẻ cùng loopback, nhưng công cụ, thời điểm, giao thức IPv4/IPv6, port, proxy, TLS và cấu hình ứng dụng có thể khác. Kiểm tra listener thật bằng `ss` trong netns, URL và log của từng client.

**Câu 3.** Host `getent` phân giải `orders.demo.svc.cluster.local` thất bại, pod trong namespace `demo` phân giải thành công. Có phải CoreDNS sai?

**Gợi ý:** Chưa. Host có thể không sử dụng Cluster DNS hoặc search config của pod. Xác minh đích và DNS trong pod, policy `dnsPolicy` và kết quả truy vấn từ client thật.

**Câu 4.** `nsenter -t 4242 -n getent hosts api.example.com` trả IP giống host. Đã chứng minh tiến trình 4242 dùng cùng DNS chưa?

**Gợi ý:** Chưa. `-n` chỉ tham gia network namespace; `getent` vẫn có thể dùng mount/`resolv.conf` của host. Tiến trình 4242 còn có runtime cache, proxy hoặc resolver riêng.

**Câu 5.** Docker publish `18080:8080`, app trong container chỉ listen `127.0.0.1:8080`. Vì sao bên ngoài thường không tới?

**Gợi ý:** Dịch vụ đang bind loopback trong namespace container; port forwarding thường chuyển tới IP interface container. Kiểm tra bind address, port mapping và đường forwarding; thiết kế lại listen theo nhu cầu và chính sách.

**Câu 6.** Pod A và pod B cùng node và cùng namespace Kubernetes. A truy cập Service được, B timeout TCP. Có thể kết luận node lỗi không?

**Gợi ý:** Không. Hai pod có netns, nhãn, NetworkPolicy và đường CNI có thể khác; so DNS/IP thực, policy, source address, endpoint/port và capture.

**Câu 7.** `curl` trên host thành công, ứng dụng trong container báo lỗi chứng chỉ, cả hai cùng IP đích. Hướng điều tra?

**Gợi ý:** So hostname/SNI, CA trust store, client certificate, proxy/sidecar và TLS policy của **ứng dụng thực**; IP và TCP tốt chưa chứng minh TLS tốt.

**Câu 8.** `curl --resolve` trong container không tạo kết nối tới IP ép khi sử dụng proxy HTTP. Công cụ sai hay phép thử chưa tương đương?

**Gợi ý:** Proxy có thể tự phân giải và kết nối đích; cần kiểm tra phương thức CONNECT/proxy và log, so phép thử trực tiếp khi được phép. Không quy ngay DNS của container sai.

**Bài thực hành cuối bài:** Dùng một môi trường thử nghiệm được phép với host và ít nhất một container hoặc pod. Chạy cùng một endpoint an toàn từ **host và workload**, ghi network namespace, IP/route, DNS file và kết quả truy vấn, proxy, IP đích, TCP/TLS/HTTP status, socket lắng nghe và log liên quan. Chỉ ra **ba khác biệt thực tế**, chọn **một khác biệt có quan hệ đến triệu chứng** và thiết kế phép đo đối chứng chứng minh hoặc bác bỏ giả thuyết. Bài đạt yêu cầu khi kết luận phân biệt rõ **dữ kiện quan sát được**, **điều chưa chắc chắn** và **bước kiểm chứng tiếp theo**, không đòi thay cấu hình sản xuất theo phỏng đoán.
