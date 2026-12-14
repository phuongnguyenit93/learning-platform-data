# Network namespace và phạm vi cách ly mạng

> **Chương:** Cách ly tiến trình  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích Linux **network namespace (netns)** cô lập những thành phần nào của ngăn xếp mạng và những gì vẫn được chia sẻ.
2. Vẽ đường đi của gói tin giữa hai namespace thông qua **veth**, bridge hoặc thiết bị mạng, từ đó phân biệt *tách không gian mạng* với *chặn kết nối bằng chính sách*.
3. Hiểu mối quan hệ giữa Linux network namespace, **container**, **Pod Kubernetes**, **Kubernetes Namespace**, **CNI** và **NetworkPolicy**.
4. Thực hành tạo hai network namespace trên Linux, quan sát địa chỉ IP, bảng định tuyến, loopback và kiểm tra khả năng kết nối.
5. Thiết kế và kiểm chứng mô hình **default deny + allow có chủ đích** cho các workload, đồng thời nhận diện giới hạn với `localhost`, `hostNetwork`, DNS và lưu lượng ở lớp ứng dụng.

## 1. Network namespace giải quyết vấn đề gì?

Trong một hệ điều hành Linux truyền thống, nhiều tiến trình có thể cùng nhìn thấy các giao diện mạng của máy, dùng chung bảng định tuyến và ngăn xếp mạng. Điều này không phù hợp nếu chúng ta muốn chạy nhiều workload có cấu hình mạng độc lập trên cùng một kernel.

**Linux network namespace** tạo ra một *khung nhìn mạng* riêng cho tập hợp tiến trình. Mỗi namespace có thể sở hữu:

- Danh sách **network interface** riêng, bao gồm giao diện loopback `lo`.
- Địa chỉ IPv4/IPv6 và cấu hình của các giao diện thuộc namespace đó.
- Bảng định tuyến và các quy tắc định tuyến (`routing tables`, `policy routing`).
- Các socket, địa chỉ/port bind, danh sách kết nối và phần lớn trạng thái ngăn xếp TCP/IP gắn với namespace.
- Các quy tắc lọc gói `iptables`/`nftables` và trạng thái xử lý mạng theo namespace, tùy thành phần/kernel hỗ trợ.
- Một số cấu hình mạng theo namespace, chẳng hạn sysctl thuộc nhóm `net.*` có phạm vi namespace.

Ví dụ, tiến trình A và B trong hai network namespace khác nhau có thể cùng lắng nghe `127.0.0.1:8080` mà không tranh chấp port, vì mỗi tiến trình có loopback và socket namespace riêng. Tuy nhiên, điều này **không làm hai tiến trình tự động không thể giao tiếp**: nếu có kết nối giữa hai namespace và chính sách cho phép, chúng vẫn gửi gói tin cho nhau.

### 1.1. Hai khái niệm cần phân biệt

**Cách ly không gian mạng** trả lời: “Tiến trình nhìn thấy những interface, route, socket và địa chỉ nào?” Linux network namespace chủ yếu giải quyết câu hỏi này.

**Kiểm soát luồng mạng** trả lời: “Gói tin nào được phép đi từ nguồn nào tới đích nào?” Firewall, ACL, Kubernetes NetworkPolicy, egress gateway hoặc cơ chế tương đương giải quyết câu hỏi thứ hai.

Một container có network namespace riêng nhưng được kết nối vào bridge với route ra ngoài vẫn có thể chủ động truy cập mạng. Ngược lại, hai tiến trình trong cùng network namespace có thể bị một số kiểm soát ở mức tiến trình hoặc ứng dụng hạn chế, nhưng không thể dựa vào NetworkPolicy của Kubernetes để cách ly traffic `localhost` giữa các container trong cùng Pod.

> **Nguyên tắc bảo mật:** Network namespace là một lớp nền cho cách ly. Nó không tự bảo đảm bí mật dữ liệu, xác thực đầu cuối, phân quyền dịch vụ, chống khai thác kernel hay ngăn mọi kết nối mạng.

## 2. Phạm vi tách biệt và phạm vi vẫn dùng chung

| Thành phần | Khi hai tiến trình nằm ở **hai network namespace** | Ý nghĩa bảo mật |
|---|---|---|
| Giao diện `lo` và địa chỉ `127.0.0.1` | Mỗi namespace có loopback riêng | Kết nối `localhost` ở A không đi tới `localhost` ở B |
| Giao diện `eth0`, veth, địa chỉ IP | Chỉ nhìn thấy interface được gán cho namespace đó | Giảm khả năng trực tiếp thao tác hoặc quan sát interface ở namespace khác |
| Bảng định tuyến | Có cấu hình riêng | Có thể không có đường tới đích khi chưa được cấu hình |
| Socket TCP/UDP và port bind | Được phân tách theo namespace | Hai namespace có thể cùng dùng một port trên địa chỉ của mình |
| Quy tắc firewall và trạng thái xử lý mạng | Có phạm vi tương ứng netns đối với các cơ chế hỗ trợ | Có thể áp dụng rule khác nhau theo từng namespace |
| Định danh người dùng, filesystem, PID | **Không được tách chỉ bởi network namespace** | Cần user/mount/PID namespace và quyền thích hợp |
| Kernel, driver và nhiều tài nguyên host | **Vẫn dùng chung kernel Linux** | Lỗi kernel, cấu hình đặc quyền hoặc quyền truy cập host vẫn có thể phá vỡ giả định cách ly |
| Switch, router, mạng vật lý, DNS ngoài namespace | Có thể tiếp cận qua các interface/route được nối | Cần thêm bảo vệ kênh truyền và chính sách truy cập |
| Dữ liệu ở tầng ứng dụng | Không được mã hóa hoặc cấp quyền chỉ nhờ netns | Cần TLS, xác thực, authorization, secret management |

**Lưu ý quan trọng về DNS:** `/etc/resolv.conf` là một **file** được tiến trình đọc để tìm DNS server, chịu ảnh hưởng mount/configuration của container. Việc đặt tiến trình vào netns mới không tự động tạo file cấu hình DNS riêng. Ngoài ra, có cấu hình DNS server cũng chưa bảo đảm Pod được phép gửi gói tin UDP/TCP 53 đến máy chủ đó.

**Lưu ý về root:** Người dùng `root` trong container không đương nhiên được sửa thiết bị mạng của host; quyền thực tế phụ thuộc namespace, Linux capabilities, user namespace và cấu hình runtime. Nhưng cũng không được xem “chạy trong network namespace” là rào chắn đủ mạnh nếu container được cấp `privileged` hoặc capability quá rộng.

### 2.1. Ví dụ về loopback

Giả sử:

- Namespace `app-ns` chạy server lắng nghe `127.0.0.1:8080`.
- Namespace `db-ns` có giao diện `lo` của riêng nó.
- Cả hai namespace được nối bằng một cặp veth và mỗi bên có địa chỉ mạng trên veth.

Khi tiến trình trong `db-ns` truy cập `127.0.0.1:8080`, nó truy cập loopback của **db-ns**, không phải server của app-ns. Muốn đến server, ứng dụng phải lắng nghe trên địa chỉ/interface có thể nhận gói từ veth, ví dụ `10.66.0.1:8080` hoặc `0.0.0.0:8080` (nếu được phép và phù hợp).

Đổi sang `0.0.0.0` có thể làm ứng dụng được truy cập từ nhiều đường hơn; đây là quyết định mở bề mặt tấn công, phải đi kèm chính sách cho phép nguồn kết nối.

## 3. Cơ chế Linux: network namespace, veth, bridge và route

Một namespace mới thường được khởi tạo với giao diện loopback riêng; các interface dùng để đi sang mạng khác phải được tạo, di chuyển hoặc gắn kết có chủ đích. Các thành phần phổ biến:

| Thành phần | Vai trò | Lưu ý |
|---|---|---|
| `ip netns` | Tạo, liệt kê, chạy lệnh trong network namespace có tên | Cần quyền phù hợp, thường chạy với `sudo` trong lab |
| `veth pair` | Hai đầu của một “dây mạng ảo”; gói đưa vào một đầu đi ra đầu còn lại | Một đầu có thể ở namespace A, đầu kia ở namespace B hoặc host |
| Linux bridge | Kết nối nhiều interface ở lớp 2 | Giúp namespace trao đổi dữ liệu; **không tự là firewall** |
| Route/default gateway | Xác định đích tiếp theo của gói tin | Namespace không có route tới đích có thể không gửi được gói tin |
| NAT / IP forwarding | Cho phép hoặc chuyển đổi đường đi tới mạng khác | Thường do host, runtime hoặc CNI quản lý |
| Firewall / NetworkPolicy | Quyết định lưu lượng nào được phép | Phải được thực thi trên đường đi; cấu hình riêng cần xác minh |

### 3.1. Hình dung hai netns với veth

```mermaid
flowchart LR
  subgraph HOST["Một Linux host dùng chung kernel"]
    subgraph A["netns: app-ns"]
      APP["Process A"]
      ALO["lo: 127.0.0.1"]
      VA["veth-a: 10.66.0.1/30"]
      APP --- ALO
      APP --- VA
    end
    subgraph B["netns: db-ns"]
      DB["Process B"]
      BLO["lo: 127.0.0.1"]
      VB["veth-b: 10.66.0.2/30"]
      DB --- BLO
      DB --- VB
    end
  end
  VA <-->|"Veth pair: gói tin hai chiều"| VB
```

Ở đây, hai namespace có bảng interface, IP và route khác nhau, nhưng **đã có đường nối giữa chúng**. Việc gửi được gói tin chưa nói lên ứng dụng có được phép đọc dữ liệu của phía bên kia hay không. Phân quyền ở tầng ứng dụng và firewall vẫn cần thiết.

### 3.2. Chuỗi truyền gói điển hình

Khi tiến trình trong `app-ns` gửi gói tới `10.66.0.2`:

1. Tiến trình tạo socket trong `app-ns`.
2. Kernel tra bảng route của `app-ns` và chọn `veth-a`.
3. Gói đi vào `veth-a` rồi xuất hiện ở `veth-b` trong `db-ns`.
4. Ngăn xếp mạng của `db-ns` xử lý gói; firewall và dịch vụ phía nhận quyết định có chấp nhận hay không.
5. Gói phản hồi đi theo route của `db-ns` và quay lại qua veth pair.

Không cần cấu hình NAT trong mô hình **veth nối trực tiếp hai namespace cùng subnet** này. Nếu đưa gói tới mạng ngoài lab, phải thiết kế thêm route, bridge/gateway, IP forwarding và có thể NAT. Không nên bật forwarding hoặc thêm rule NAT trên host production chỉ để thực hành.

## 4. Thực hành Linux: tạo hai network namespace

**Môi trường:** một máy ảo Linux dùng riêng cho lab, có `iproute2` và lệnh `ping`, quyền quản trị mạng. Các lệnh này sửa cấu hình mạng của máy lab, vì vậy chỉ chạy trong môi trường được phép, không thực hiện trên node Kubernetes production. Chọn tên `lesson-a` và `lesson-b` sau khi xác nhận chưa có namespace cùng tên.

### 4.1. Tạo namespace và cặp veth

```bash
# Xem trước các network namespace có tên.
sudo ip netns list

sudo ip netns add lesson-a
sudo ip netns add lesson-b

# Tạo hai đầu của cùng một veth pair.
sudo ip link add veth-a type veth peer name veth-b

# Di chuyển mỗi đầu vào một network namespace.
sudo ip link set veth-a netns lesson-a
sudo ip link set veth-b netns lesson-b
```

Ngay sau khi tạo, hai namespace có interface độc lập nhưng veth thường chưa được bật và chưa có địa chỉ. Tiến trình ở host không còn thấy hai đầu veth trong danh sách interface của host sau khi chúng đã được chuyển vào namespace tương ứng.

### 4.2. Gán địa chỉ, bật interface và loopback

```bash
sudo ip -n lesson-a address add 10.66.0.1/30 dev veth-a
sudo ip -n lesson-b address add 10.66.0.2/30 dev veth-b

sudo ip -n lesson-a link set dev lo up
sudo ip -n lesson-b link set dev lo up
sudo ip -n lesson-a link set dev veth-a up
sudo ip -n lesson-b link set dev veth-b up

# Xem trạng thái interface và route riêng của từng namespace.
sudo ip -n lesson-a address show
sudo ip -n lesson-b address show
sudo ip -n lesson-a route show
sudo ip -n lesson-b route show
```

Dự kiến mỗi namespace có route kết nối trực tiếp tới `10.66.0.0/30` thông qua đầu veth của mình. Không có default route ra Internet trong ví dụ này. Địa chỉ IPv6 link-local có thể xuất hiện tùy hệ thống, nhưng bài lab dùng IPv4 để dễ quan sát.

### 4.3. Kiểm tra kết nối và phạm vi loopback

```bash
# Từ lesson-a đến địa chỉ veth của lesson-b:
sudo ip netns exec lesson-a ping -c 2 -W 1 10.66.0.2

# Từ lesson-b đến lesson-a:
sudo ip netns exec lesson-b ping -c 2 -W 1 10.66.0.1

# Mỗi bên kiểm tra loopback của chính mình:
sudo ip netns exec lesson-a ping -c 1 127.0.0.1
sudo ip netns exec lesson-b ping -c 1 127.0.0.1
```

**Kết quả mong đợi:** Hai namespace ping được nhau qua veth nếu máy lab cho phép ICMP và interface đã lên. Mỗi bên ping được địa chỉ loopback của mình. Chúng không tự có đường tới Internet vì chưa có default gateway và kết nối ra mạng ngoài.

Nếu `ping` thất bại, lần lượt kiểm tra địa chỉ, trạng thái `UP`, route, firewall, công cụ ping và quyền cần thiết để gửi ICMP. Không vội kết luận rằng “namespace bảo mật tuyệt đối” chỉ vì ping không thành công; lỗi định tuyến, thiếu interface hoặc rule firewall cũng cho kết quả tương tự.

### 4.4. Dọn lab

```bash
# Chỉ xóa các namespace do bài lab này đã tạo.
sudo ip netns del lesson-a
sudo ip netns del lesson-b
```

Khi hai đầu veth vẫn thuộc những namespace này, chúng sẽ bị hủy cùng namespace khi không còn tiến trình nào giữ tài nguyên cần thiết. Nếu có tiến trình đang sử dụng namespace, tài nguyên có thể tiếp tục tồn tại cho đến khi tiến trình thoát; cần kiểm tra trước khi xem môi trường đã được dọn hoàn toàn.

### 4.5. Rút ra điều gì từ lab?

- **Tách biệt:** Hai namespace có bảng interface và route riêng.
- **Địa chỉ loopback:** `127.0.0.1` không trỏ sang tiến trình ở namespace khác.
- **Kết nối có chủ đích:** Veth giúp gói tin đi qua ranh giới namespace.
- **Không đồng nghĩa với chính sách bảo mật:** Vừa nối veth là hai bên có thể gửi gói; muốn chỉ cho phép một dịch vụ/port, phải thêm cơ chế lọc hoặc xác thực ở lớp phù hợp.
- **Không cách ly kernel:** Cả hai namespace vẫn sử dụng kernel Linux của máy lab.

## 5. Trong container: netns được cấp phát và chia sẻ như thế nào?

Container runtime thường kết hợp nhiều Linux namespace (PID, mount, user, network, UTS, IPC, …) với cgroups, capabilities và các tính năng bảo mật khác. Cụ thể, **network namespace quyết định ngữ cảnh mạng của tiến trình**, nhưng không tự quyết định quyền file, quota CPU/RAM, khả năng đọc secret hay truy cập Kubernetes API.

### 5.1. Container dùng netns riêng

Ở chế độ kết nối mạng container thông dụng, runtime tạo/ghép một netns và đưa interface vào đó, đồng thời cấu hình IP, route, DNS và kết nối tới bridge hoặc mạng do plugin cung cấp. Hai container có netns khác nhau thường có loopback và không gian port riêng, nhưng chúng vẫn có thể giao tiếp qua mạng được nối.

Ví dụ về lựa chọn mạng ở Docker Engine trên Linux:

| Cách chạy | Mạng nhìn thấy | Hệ quả |
|---|---|---|
| Bridge network | Container có netns riêng, interface nối tới bridge do Docker quản lý | Container có IP riêng; kết nối và NAT phụ thuộc bridge/network configuration |
| `--network none` | Container không được nối vào mạng bên ngoài; về cơ bản chỉ có loopback | Giảm đáng kể đường ra/vào; không chặn hoàn toàn rủi ro kernel hoặc lộ dữ liệu qua tài nguyên khác |
| `--network host` | Container dùng network namespace của host (trên Linux Engine) | Không có ranh giới mạng host/container như bridge; xung đột port và phạm vi interface giống host |
| Chia sẻ network namespace của container khác | Hai container cùng không gian IP, socket và loopback | Phù hợp mô hình sidecar nhưng mất cách ly mạng giữa hai tiến trình |

Chi tiết triển khai phụ thuộc runtime, rootless mode, Docker Desktop và hệ điều hành. Đừng suy mọi nền tảng container đều xử lý `host` networking giống hệt nhau.

### 5.2. Linux namespace không phải Kubernetes Namespace

| Khái niệm | Thuộc lớp nào? | Phạm vi chính |
|---|---|---|
| **Linux network namespace** | Nhân Linux | Ngăn xếp mạng của nhóm tiến trình: interface, IP, route, socket, loopback |
| **Kubernetes Namespace** | API Kubernetes | Phạm vi logic đặt tên tài nguyên, quota, RBAC và chọn đối tượng chính sách |
| **Pod** | Đơn vị triển khai Kubernetes | Nhóm container cùng địa chỉ IP và network namespace, có thể chia sẻ volume |
| **NetworkPolicy** | API Kubernetes + plugin thực thi | Khai báo lưu lượng ingress/egress được phép cho các Pod được chọn |
| **CNI** | Giao diện tích hợp mạng container | Plugin thiết lập/gỡ cấu hình network namespace, interface, IP và cơ chế mạng; enforcement tùy plugin |

Một Kubernetes Namespace **không mặc nhiên cách ly kết nối mạng** giữa Pod thuộc các namespace khác nhau. RBAC cũng không tự giới hạn lưu lượng TCP/UDP. Các lớp kiểm soát phục vụ mục đích khác nhau và cần phối hợp.

## 6. Kubernetes Pod và phạm vi cách ly thực tế

### 6.1. Các container trong cùng Pod dùng chung mạng

Trong mô hình Pod thông thường, những container thuộc cùng Pod **chia sẻ một network namespace**:

- Cùng **Pod IP**, giao diện mạng và route.
- Cùng không gian port. Hai tiến trình cùng bind một địa chỉ/port/protocol không thể hoạt động đồng thời trừ khi socket sharing được thiết kế riêng.
- Có thể truy cập lẫn nhau qua `localhost` khi dịch vụ lắng nghe trên địa chỉ đó.
- Không có ranh giới NetworkPolicy riêng giữa container ứng dụng và sidecar trong cùng một Pod.

Pod còn thường dùng một **sandbox/infra container** duy trì network namespace và cấu hình mạng; các container workload tham gia không gian mạng đó. Đây là chi tiết triển khai phổ biến; khi phân tích bảo mật, quan trọng nhất là **Pod là đơn vị chia sẻ mạng**, không phải mỗi container trong Pod đều có netns độc lập.

```mermaid
flowchart LR
  subgraph NODE["Kubernetes node: một kernel dùng chung"]
    subgraph PODA["Pod A — shared network namespace (IP A)"]
      API["Container API :8080"]
      SIDE["Sidecar / proxy"]
      API <-->|"localhost"| SIDE
    end
    subgraph PODB["Pod B — network namespace khác (IP B)"]
      DB["Container database :5432"]
    end
  end
  API <-->|"Pod network; policy khi được hỗ trợ"| DB
```

**Hệ quả bảo mật:** Sidecar bị xâm nhập có thể gửi request đến cổng `localhost` của ứng dụng trong cùng Pod; NetworkPolicy giữa hai Pod không chặn được kết nối nội bộ này. Cần đánh giá mức tin cậy của từng container sidecar, quyền chung, secret được mount và cơ chế xác thực ở ứng dụng.

### 6.2. Khi Pod dùng `hostNetwork: true`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: host-network-example
spec:
  hostNetwork: true
  containers:
    - name: demo
      image: registry.example.com/demo@sha256:REPLACE_WITH_REAL_DIGEST
```

Manifest minh họa trên **không phải cấu hình khuyến nghị cho ứng dụng thông thường**. Với `hostNetwork: true`, Pod dùng network namespace của node. Điều này mở rộng phạm vi interface, route và port có thể tiếp cận; còn việc NetworkPolicy áp dụng với host-network Pod hay không **phụ thuộc CNI và cách triển khai**. Không giả định chính sách dành cho Pod bình thường sẽ chặn traffic theo cách tương tự.

Phân biệt với `hostPort`: hostPort ánh xạ cổng của Pod lên node theo cơ chế runtime/CNI, làm tăng bề mặt tiếp cận nhưng không nhất thiết đặt container vào host network namespace. Cả `hostNetwork` và `hostPort` đều cần review nhu cầu thực và quy tắc exposure.

### 6.3. Mạng Pod và CNI

Theo mô hình mạng Kubernetes thông dụng, các Pod có địa chỉ IP riêng và có thể giao tiếp qua Pod network nếu hạ tầng cung cấp đường đi. Thành phần **CNI (Container Network Interface)** giúp thiết lập/gỡ cấu hình kết nối mạng, cấp IP, route và các chức năng bổ sung tùy plugin.

Các cách triển khai thực tế có thể dựa trên:

- Bridge hoặc veth được nối vào mạng node.
- Overlay (ví dụ encapsulation) để chuyển gói giữa nhiều node.
- Native routing hoặc cấp địa chỉ IP có thể định tuyến trực tiếp.
- Xử lý gói bằng iptables/nftables, eBPF hoặc dataplane chuyên biệt.

**CNI thiết lập kết nối** và **CNI hỗ trợ NetworkPolicy** là hai khả năng cần kiểm tra riêng. Có Pod network hoạt động không có nghĩa mọi rule NetworkPolicy đã được thực thi.

## 7. NetworkPolicy: giới hạn lưu lượng giữa các Pod

Đối tượng Kubernetes `NetworkPolicy` mô tả traffic được phép cho tập hợp Pod theo label selector. Với plugin hỗ trợ thực thi, NetworkPolicy chuẩn chủ yếu xử lý **ingress** (đi vào Pod) và **egress** (đi ra Pod) ở **lớp mạng/lớp vận chuyển**, ví dụ IP, TCP, UDP, SCTP nếu hỗ trợ.

### 7.1. Các quy tắc cần nhớ

1. **Mặc định không có policy chọn một Pod:** Kubernetes NetworkPolicy API không tự chặn lưu lượng Pod đó; khả năng kết nối cụ thể còn phụ thuộc hạ tầng/CNI và kiểm soát khác.
2. **Một Pod bị cô lập theo một chiều:** Khi có policy chọn Pod và bao gồm hướng `Ingress` hoặc `Egress`, chỉ những kết nối được cho phép theo hướng đó mới đi qua theo ngữ nghĩa NetworkPolicy chuẩn.
3. **Allow có tính cộng dồn:** Nếu nhiều policy chọn cùng Pod, các tập traffic được phép được lấy **hợp**. NetworkPolicy chuẩn không cung cấp rule “deny” có thứ tự để ghi đè một allow khác.
4. **Tính theo hai đầu nếu cả hai đầu được cô lập:** Traffic Pod A → Pod B cần egress của A cho phép **và** ingress của B cho phép.
5. **Policy nằm trong một Kubernetes Namespace** và `podSelector` chọn Pod trong chính Namespace đó; `namespaceSelector` chọn Namespace theo label để cho phép luồng xuyên namespace.
6. **NetworkPolicy không cung cấp xác thực ứng dụng/TLS/L7 authorization.** Một kết nối TCP được cho phép vẫn có thể mang request trái phép nếu dịch vụ không tự kiểm tra danh tính và quyền.

### 7.2. Mô hình minh họa

Giả sử namespace `inventory` có ba workload:

- `frontend`: gọi `inventory-api` qua TCP 8080.
- `inventory-api`: xử lý yêu cầu và gọi `postgres` qua TCP 5432.
- `postgres`: chỉ nhận kết nối từ `inventory-api`.

Mục tiêu là: mặc định chặn ingress/egress và **chỉ mở các luồng cần thiết**. Ở bài lab này, giả định ba workload đều cùng namespace, label đúng `app=frontend`, `app=inventory-api` và `app=postgres`. Đồng thời phải cấu hình các luồng khác như traffic của ingress controller, probe, DNS, giám sát tùy kiến trúc.

```mermaid
flowchart LR
  F["frontend (app=frontend)"]
  A["inventory-api (app=inventory-api)"]
  D["postgres (app=postgres)"]
  F -->|"TCP 8080"| A
  A -->|"TCP 5432"| D
```

### 7.3. Bước 1 — Default deny cả hai chiều

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: inventory
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

`podSelector: {}` chọn mọi Pod trong namespace `inventory`. Policy không có phần `ingress` hoặc `egress` cho phép, vì vậy khi được CNI thực thi, toàn bộ Pod được chọn sẽ không có traffic ingress/egress được NetworkPolicy cho phép, trừ những traffic ngoài phạm vi áp dụng của API/CNI. Đây là baseline để mở quyền theo từng kết nối.

**Không triển khai đột ngột vào production:** policy này có thể làm gián đoạn DNS, gọi dịch vụ và luồng vào từ gateway. Dựng trước ở namespace thử nghiệm và kiểm tra dependency.

### 7.4. Bước 2 — Cho phép frontend gọi API

Nguồn và đích đều đang bị default deny, nên cần **hai policy**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-to-api
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: inventory-api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: inventory-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Đây là hai chiều cho phép của **một yêu cầu giao tiếp**. Policy đầu chọn nguồn `frontend` và cho phép egress đến Pod có label `inventory-api`; policy thứ hai chọn đích `inventory-api` và cho phép ingress từ `frontend`.

### 7.5. Bước 3 — Cho phép API gọi database

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-egress-to-postgres
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: inventory-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: postgres-ingress-from-api
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: inventory-api
      ports:
        - protocol: TCP
          port: 5432
```

Kết quả mong đợi nếu các selector khớp và CNI thực thi đúng:

| Nguồn → đích | Port | Kết quả dự kiến | Lý do |
|---|---:|---|---|
| frontend → inventory-api | TCP 8080 | Cho phép | Egress nguồn và ingress đích đều đã mở |
| inventory-api → postgres | TCP 5432 | Cho phép | Có hai policy tương ứng |
| frontend → postgres | TCP 5432 | Chặn | Không được cho phép từ frontend và không được nhận bởi postgres |
| postgres → frontend | TCP 8080 | Chặn | Không có quy tắc cho luồng này |
| inventory-api → Internet | TCP 443 | Chặn | Chưa có egress phù hợp |
| frontend → DNS | UDP/TCP 53 | Chặn cho đến khi mở luồng DNS | Default deny egress vẫn áp dụng |

Gói **phản hồi** của một kết nối đã được NetworkPolicy cho phép được xem là thành phần của kết nối đó trong triển khai có trạng thái như yêu cầu ngữ nghĩa chính sách. Không cần thêm một policy chiều ngược để riêng gói trả lời. Tuy nhiên, việc hai bên khởi tạo **kết nối mới** ở chiều ngược vẫn là một luồng khác và cần policy tương ứng.

### 7.6. Bước 4 — Xem xét DNS và những phụ thuộc ẩn

Nếu workload gọi tên DNS thay vì IP, phải bảo đảm có đường tới DNS resolver. Ví dụ sau chỉ là **mẫu cho cluster nơi DNS Pod thuộc namespace `kube-system` và mang label `k8s-app=kube-dns`**; không phải mọi cluster có topology/label giống vậy.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-egress-to-cluster-dns
  namespace: inventory
spec:
  podSelector:
    matchExpressions:
      - key: app
        operator: In
        values:
          - frontend
          - inventory-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Điều kiện `namespaceSelector` và `podSelector` trong **cùng một phần tử** của danh sách `to` có quan hệ **AND**: chỉ chọn DNS Pod có label tương ứng **trong** namespace đã chọn. Nếu viết thành hai phần tử `to` riêng, đó là quan hệ **OR** và có thể mở rộng quyền hơn mong đợi.

Cần xác minh:

- DNS của cluster có chạy bằng các Pod/label đó không, hay dùng dịch vụ khác, NodeLocal DNSCache hoặc DNS ngoài cluster?
- Policy được áp dụng trước hay sau các bước NAT và xử lý Service IP theo cơ chế CNI đang dùng?
- Ứng dụng có cần DNS ngoài, proxy, metadata endpoint, registry hoặc telemetry sink nào nữa không?

Không mở `egress: - {}` để “sửa DNS” vì cách đó cho phép mọi đích theo hướng egress. Chỉ cho phép những đích và port được xác minh, hoặc sử dụng chính sách egress do nền tảng quản lý phù hợp môi trường.

### 7.7. Cách chọn nguồn/đích xuyên namespace

Ví dụ giả định:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: reporting
        podSelector:
          matchLabels:
            role: consumer
    ports:
      - protocol: TCP
        port: 8080
```

Policy ingress mẫu chỉ cho phép Pod có `role=consumer` **trong các Kubernetes Namespace có `team=reporting`**. Các label trên Namespace là dữ liệu quản trị quan trọng: nếu người không đáng tin cậy có quyền sửa label namespace, họ có thể thay đổi phạm vi được policy cho phép. Cần phân quyền và audit quyền chỉnh label theo thiết kế multi-tenant.

`ipBlock` có thể dùng với CIDR cho địa chỉ IP; hiệu lực đối với địa chỉ Pod, Service, SNAT/DNAT và lưu lượng ra ngoài phụ thuộc plugin/đường đi thực tế. Không nên dùng `ipBlock` để thay thế hoàn toàn workload identity cho luồng giữa các Pod khi có thể dùng selector.

## 8. Những giới hạn bảo mật không được suy diễn từ netns

### 8.1. Chia sẻ kernel

Hai network namespace có giao diện mạng riêng nhưng vẫn cùng kernel. Nếu tiến trình đạt quyền đặc biệt hoặc khai thác lỗ hổng ở kernel/runtime, ranh giới netns có thể không đủ. Các biện pháp bổ sung:

- Chạy workload không phải root khi khả thi.
- Bỏ capabilities không cần thiết, đặc biệt xem xét `CAP_NET_ADMIN`, `CAP_NET_RAW` và `privileged`.
- Sử dụng seccomp, AppArmor/SELinux theo hỗ trợ hệ thống.
- Cập nhật kernel, container runtime và node.
- Hạn chế hostPath, host namespace và quyền truy cập socket hệ thống.

`CAP_NET_ADMIN` có thể cho tiến trình quản trị interface, route hoặc rule mạng trong phạm vi quyền/namespace của nó. `CAP_NET_RAW` cho phép một số thao tác tạo raw socket và gửi gói mức thấp. Cấp các quyền đó có thể tăng khả năng quan sát, giả mạo hoặc thay đổi lưu lượng trong namespace; không cấp chỉ để chạy debug tiện hơn.

### 8.2. Kubernetes NetworkPolicy không lọc mọi thứ

Các giới hạn điển hình của NetworkPolicy chuẩn:

- **Không chặn traffic `localhost` giữa container cùng Pod** vì chúng dùng chung network namespace.
- **Không thay thế TLS, mTLS, JWT, kiểm tra authorization hay bảo vệ secret.**
- **Không phải API lọc HTTP path, method hay danh tính người dùng.** Muốn chính sách tầng ứng dụng cần gateway, service mesh hoặc cơ chế hỗ trợ tương ứng.
- **Không tự tạo tường lửa cho mọi dịch vụ bên ngoài cluster**, cũng không tự định nghĩa chính sách theo tên miền FQDN. Một số CNI cung cấp tính năng mở rộng, nhưng đó không phải tính năng bảo đảm của NetworkPolicy chuẩn.
- **Không bảo đảm cùng ngữ nghĩa cho hostNetwork/host traffic trên mọi CNI.** Phải kiểm tra tài liệu plugin và thử nghiệm đường host, NodePort, load balancer, hairpin và NAT.
- **Không ngăn tạo Pod có quyền cao**; cần RBAC, Pod Security Admission và admission policy.
- **Không tự giới hạn mọi kết nối chỉ vì Pod khác namespace.** Không có policy áp dụng thì không thể lấy khác namespace làm bằng chứng “đã cô lập”.

### 8.3. Liên hệ với network threat modeling

Đối với từng luồng, hãy ghi:

| Luồng | Ranh giới tin cậy | Điều cần kiểm soát |
|---|---|---|
| Internet → gateway → Pod | Mạng không tin cậy sang workload | TLS, xác thực, input validation, rate limit, ingress policy |
| Frontend Pod → API Pod | Hai workload/identity riêng | NetworkPolicy hai chiều, workload identity, quyền API |
| API Pod → database | Workload sang dữ liệu nhạy cảm | Egress/ingress chọn lọc, TLS, quyền database, xoay vòng secret |
| Pod → Kubernetes API | Workload sang control plane | Service account, RBAC, token scope, audit |
| Pod → node/host | Container sang kernel/host | Security context, capability tối thiểu, không hostNetwork nếu không cần |
| Pod → metadata/Internet | Workload sang hệ thống ngoài | Egress policy, proxy, xác thực đích, bảo vệ credential |
| Pod/node → SIEM | Runtime sang hệ thống giám sát | Log integrity, giới hạn dữ liệu nhạy cảm, quyền đọc và retention |

Ví dụ một Pod bị khai thác qua HTTP vẫn có thể thử gọi metadata endpoint, Kubernetes API hoặc database nếu mạng và credential cho phép. Netns chỉ xác định góc nhìn mạng; **đặc quyền và đường đi có sẵn** quyết định khả năng di chuyển ngang. Vì vậy, mỗi trust boundary cần được kiểm tra bằng cả network policy lẫn identity/authorization.

## 9. Quan sát và kiểm chứng trên Kubernetes

### 9.1. Đọc cấu hình trước khi thử kết nối

```bash
# Liệt kê Pod và label sẽ được NetworkPolicy chọn.
kubectl get pods -n inventory --show-labels

# Quan sát tất cả NetworkPolicy đang áp dụng trong namespace.
kubectl get networkpolicy -n inventory
kubectl describe networkpolicy -n inventory
kubectl get networkpolicy -n inventory -o yaml

# Kiểm tra các trường mạng và security context của workload.
kubectl get pod -n inventory <pod-name> -o yaml
```

Trong lệnh cuối, thay `<pod-name>` bằng tên Pod hợp lệ. Tìm các dấu hiệu như `hostNetwork`, `hostPort`, service account, container ports, label và `securityContext`. Xác minh policy selector dựa vào **label của Pod thật**, không chỉ tên Deployment.

### 9.2. Xác minh namespace nhìn từ tiến trình

Trong Linux, các liên kết `/proc/<pid>/ns/net` cho phép quan sát nhận dạng network namespace theo inode của namespace. Nếu container có công cụ cần thiết, một lệnh tham khảo:

```bash
# Trong shell của container có /proc và tiện ích readlink:
readlink /proc/self/ns/net

# Có thể kiểm tra interface/route nếu image có iproute2.
ip address show
ip route show
```

Hai tiến trình hiển thị cùng inode netns trên cùng host thường đang dùng chung network namespace. Không nên suy từ việc hai container có cùng Pod IP rằng chúng bị cô lập mạng với nhau. Với image tối giản không có shell hay `ip`, hãy dùng công cụ quan sát được nền tảng cho phép hoặc debug container có kiểm soát; tránh thêm shell và công cụ quản trị vào image production chỉ để tiện debug.

### 9.3. Lập bảng kiểm thử lưu lượng

Trước khi triển khai policy, nên chuẩn bị các ca thử:

| Ca thử | Nguồn | Đích/port | Kỳ vọng |
|---|---|---|---|
| T1 | frontend | inventory-api:8080 | Cho phép |
| T2 | frontend | postgres:5432 | Chặn |
| T3 | inventory-api | postgres:5432 | Cho phép |
| T4 | inventory-api | Internet:443 | Chặn nếu chưa có ngoại lệ |
| T5 | frontend | DNS resolver:53 | Cho phép khi có DNS policy đúng |
| T6 | Pod khác namespace | inventory-api:8080 | Chặn nếu không có policy ingress cho nguồn đó |
| T7 | Một container trong Pod | Container khác cùng Pod qua localhost | Có thể kết nối nếu dịch vụ lắng nghe và không có kiểm soát khác |
| T8 | Pod yêu cầu hostNetwork | Node interface | Phải review riêng, không dựa vào kết quả T1–T6 |

Thử nghiệm nên chạy bằng client được kiểm soát **trong đúng namespace, Pod label và network path** cần kiểm chứng. Nếu image đích dùng distroless không có `sh`/`curl`/`nc`, có thể dùng Pod kiểm thử riêng đã được cấp phép và gán label phù hợp; kiểm tra xem Pod thử có vô tình khớp policy khác hay không.

Ví dụ sử dụng lệnh từ container thử nghiệm đã có `nc`:

```bash
# Minh họa cách thử kết nối TCP từ bên trong Pod thử nghiệm.
nc -z -w 3 inventory-api 8080
nc -z -w 3 postgres 5432
```

Trong lab, kết quả T1/T2 chỉ có ý nghĩa khi **Pod thử thực sự mang nhãn `app=frontend` và chịu cùng policy**. Một lệnh từ máy của quản trị viên hoặc từ host node không tương đương việc kiểm thử egress của Pod nguồn.

Để chẩn đoán, kết hợp:

1. DNS có phân giải đúng địa chỉ dịch vụ không?
2. Gói có đi qua đường CNI và NetworkPolicy mong đợi không?
3. Lỗi là **timeout do mạng/policy**, **connection refused do không có listener**, hay **HTTP 401/403 do phân quyền ứng dụng**?
4. Pod và Namespace có label đúng không?
5. Ở cả nguồn và đích, chiều policy có cho phép hay không?
6. Có NAT, mesh proxy, hostNetwork, node-local DNS hoặc rule tùy chỉnh tác động đến đường đi không?

Một kết nối thành công không chứng minh có mã hóa, xác thực hoặc quyền truy cập dữ liệu phù hợp. Một kết nối thất bại cũng không tự chứng minh NetworkPolicy đang hoạt động: phải xác minh nguyên nhân.

## 10. Tình huống sự cố và trách nhiệm các nhóm

### Tình huống A — NetworkPolicy “đã tạo” nhưng Pod vẫn gọi được mọi nơi

Nhóm ứng dụng thêm `NetworkPolicy` vào namespace rồi thử gọi một API ngoài dự kiến; kết nối vẫn thành công.

**Hướng điều tra:**

- Xem policy có chọn đúng Pod và đúng hướng `Egress` không.
- Kiểm tra CNI có hỗ trợ/thực thi Kubernetes NetworkPolicy hay không.
- Kiểm tra có policy khác đã cho phép egress rộng hơn không; các allow được cộng dồn.
- Xác định traffic thực sự đi từ Pod network hay qua hostNetwork/proxy/tunnel.
- Kiểm tra IP, Service, DNS và NAT để chắc chắn đích đã được hiểu đúng.

**Phân vai:** Lập trình viên mô tả luồng hợp lệ và nhu cầu của workload; nền tảng xác minh enforcement, dataplane và policy; bảo mật kiểm tra khoảng trống, mức tác động và điều kiện cho phép triển khai.

### Tình huống B — API bị lỗi sau khi bật default deny

Sau khi bật default deny, `frontend` không gọi được `inventory-api` hoặc `inventory-api` không kết nối `postgres`.

**Hướng điều tra:**

1. Xác nhận cả **egress của nguồn** và **ingress của đích** đã được mở cho port đúng.
2. Kiểm tra pod labels và namespace đang chạy, port thật của ứng dụng khác gì `Service.port`/`targetPort`.
3. Kiểm tra DNS; nếu DNS bị chặn, ứng dụng có thể báo “name resolution failed” trước cả khi thử TCP.
4. Kiểm tra kết nối trên IP/port thực tế và đọc log CNI/policy nếu công cụ hỗ trợ.
5. Bổ sung allow chính xác, review với chủ dịch vụ và kiểm thử lại ca bị chặn.

Không xử lý sự cố bằng cách thay default deny thành allow-all lâu dài. Nếu buộc phải dùng ngoại lệ vận hành, cần giới hạn phạm vi, owner và thời hạn xử lý.

### Tình huống C — Sidecar và ứng dụng dùng chung localhost

Ứng dụng `api` chỉ bind `127.0.0.1:9000` và cho rằng “không ai ngoài container này gọi được”. Tuy nhiên, một sidecar trong cùng Pod có thể gọi cổng đó vì cả hai container chia sẻ netns.

**Hướng xử lý:**

- Xem sidecar có thật sự được tin cậy ở mức tương đương ứng dụng không, ai quản lý image/credential của sidecar.
- Nếu cần phân biệt quyền, áp dụng xác thực/ủy quyền ở endpoint, socket permission phù hợp hoặc thiết kế ranh giới workload khác thay vì phụ thuộc duy nhất vào loopback.
- Hạn chế secret được mount cho từng container và khả năng đọc filesystem/volume dùng chung.
- Giám sát và review thay đổi sidecar như một thành phần của trust boundary.

**Bài học:** Một Pod là đơn vị chia sẻ network namespace. NetworkPolicy giữa Pod không bảo vệ traffic nội bộ container–container trong Pod.

### Tình huống D — Pod sử dụng hostNetwork để “fix networking”

Một dịch vụ chuyển sang `hostNetwork: true` để giải quyết lỗi kết nối. Ngay sau đó, dịch vụ có thể quan sát interface của node và sử dụng port của host.

**Hướng xử lý:**

- Xác minh root cause: lỗi CNI, route, DNS, MTU, policy hay service discovery.
- Khôi phục mô hình Pod network thông thường nếu không có nhu cầu kỹ thuật bắt buộc.
- Nếu tác vụ đặc biệt cần hostNetwork, xác định owner, ranh giới node, quyền capability, quy tắc egress và giám sát theo cách triển khai CNI.
- Nhóm bảo mật đánh giá mở rộng bề mặt tấn công; nhóm nền tảng xây guardrail để hạn chế áp dụng tràn lan.

## 11. Hướng dẫn phòng ngừa theo vòng đời DevSecOps

Vì mô-đun DEVSECOPS_CONTAINER_SECURITY bao quát bảo mật từ build image, SBOM, registry đến runtime, việc hiểu network namespace cần đi cùng các bước trước và sau khi triển khai:

| Giai đoạn | Câu hỏi mạng và trách nhiệm |
|---|---|
| **Thiết kế ứng dụng** | Lập trình viên xác định inbound/outbound cần thiết, port, giao thức, đích và secret; tránh phụ thuộc không rõ nguồn |
| **Build image** | Kiểm tra base image/dependency; không cài công cụ mạng đặc quyền không cần; chạy không phải root, giảm capability; không đóng gói token |
| **CI/CD và SBOM** | Nền tảng giới hạn egress của runner, quyền tải dependency/push registry; tạo SBOM và liên kết với đúng image digest |
| **Registry** | Giới hạn danh tính push/pull, xác minh nguồn và artifact; quản lý đường kết nối registry của node/runner |
| **Kubernetes admission** | Kiểm soát `hostNetwork`, `hostPort`, `privileged`, capability và nguồn image; áp baseline chính sách Pod |
| **Runtime** | CNI thực thi NetworkPolicy; xác minh route, DNS, source/destination thực tế; dùng RBAC, TLS và quyền API song song |
| **Giám sát/ứng phó** | Quan sát egress bất thường, DNS lookup lạ, lưu lượng lateral movement; có owner để cô lập, thu hồi credential và phục hồi |

### 11.1. Bảng kiểm trước khi đưa workload vào production

- [ ] Liệt kê ingress/egress hợp lệ với đích, port, giao thức, chủ sở hữu và lý do.
- [ ] Container ứng dụng chạy với quyền tối thiểu, không yêu cầu `CAP_NET_ADMIN`/`CAP_NET_RAW`/`privileged` nếu không cần.
- [ ] Không bật `hostNetwork` hoặc `hostPort` chỉ để xử lý lỗi cấu hình mạng.
- [ ] Kiểm tra Pod có sidecar nào dùng chung `localhost` và quyền truy cập secret hay không.
- [ ] NetworkPolicy có default deny phù hợp và allow tối thiểu; cả nguồn và đích được kiểm tra.
- [ ] Xác minh label Pod/Namespace, quyền sửa label và tác động của policy cộng dồn.
- [ ] CNI thực thi policy; đã thử ít nhất một luồng **được phép** và một luồng **bị chặn**.
- [ ] DNS, telemetry, registry, service discovery và ingress gateway đã được đưa vào bảng dependency.
- [ ] Có xác thực/ủy quyền ở ứng dụng, bảo vệ credential và mã hóa khi dữ liệu nhạy cảm đi qua mạng.
- [ ] Có giám sát lưu lượng bất thường, cảnh báo, runbook và khả năng truy ngược Pod → image digest → owner.

## 12. Bài tập tự kiểm tra

### Bài tập 1 — Nhận diện phạm vi netns

Hai container X và Y chạy ở hai network namespace riêng, mỗi container đều có tiến trình bind `127.0.0.1:8080`. Người quản trị nối hai namespace bằng một cặp veth.

Hãy trả lời:

1. Hai tiến trình có tranh chấp port không? Vì sao?
2. X gọi `127.0.0.1:8080` thì kết nối đến tiến trình nào?
3. X có thể gọi địa chỉ veth của Y không? Cần những điều kiện gì?
4. Cặp veth có tự bảo đảm chỉ X được gọi Y không?

**Gợi ý:** Mỗi namespace có loopback/socket riêng; kết nối qua veth cần IP, route, dịch vụ lắng nghe và các rule cho phép. Veth chỉ tạo đường truyền, chưa phải bộ lọc quyền.

### Bài tập 2 — Phân tích NetworkPolicy theo chiều

Namespace `inventory` có default deny ingress/egress. Một policy mới cho phép ingress vào `inventory-api` từ `frontend` trên TCP 8080, nhưng không có policy egress nào cho `frontend`.

1. Frontend có khởi tạo kết nối tới API thành công theo NetworkPolicy chuẩn không?
2. Cần bổ sung rule theo chiều nào và chọn Pod nào?
3. Nếu một policy khác đã mở egress tới mọi đích cho frontend, allow hẹp có làm egress bị thu hẹp lại không?
4. Vì sao thử kết nối từ node host không thay được việc thử từ Pod frontend?

**Đáp án định hướng:** Nguồn đã bị egress-isolated nên vẫn bị chặn; cần cho phép egress frontend tới API. Các allow là phép hợp, không tự thu hẹp policy đang cho phép rộng. Host và Pod có network path/identity khác nhau.

### Bài tập 3 — Tìm lỗ hổng giả định

Một đội khẳng định: “Hai container trong Pod được tách biệt vì Kubernetes có NetworkPolicy. Ứng dụng bind localhost nên sidecar không thể truy cập. Pod khác namespace không thấy được Pod này. Chúng ta không cần kiểm tra DNS hay hostNetwork.”

Hãy chỉ ra **ít nhất bốn giả định sai** và viết lại một đoạn threat model gồm các mục: tài sản, ranh giới tin cậy, đường tấn công có thể xảy ra, kiểm soát cần có và cách kiểm chứng.

### Bài tập 4 — Thiết kế chính sách cho một dịch vụ mới

Một dịch vụ `report-api` cần:

- Nhận HTTPS qua ingress controller.
- Gọi `postgres` trên TCP 5432.
- Gọi một API ngoài tổ chức trên TCP 443.
- Phân giải DNS và gửi telemetry.

Hãy lập **bảng luồng** gồm nguồn, đích, port, giao thức, lý do, danh tính và owner; sau đó xác định phần nào dùng NetworkPolicy chuẩn, phần nào cần egress proxy/kiểm soát theo đích, phần nào cần TLS và authorization. Cuối cùng, nêu ca thử “được phép” và “bị chặn” cho từng nhóm luồng.

**Gợi ý:** NetworkPolicy chuẩn làm việc tốt với pod/namespace selector và CIDR; chính sách theo FQDN hay quyền API mức HTTP cần giải pháp bổ sung tùy nền tảng.

## 13. Tóm tắt kiến thức cốt lõi

1. **Network namespace** tách không gian interface, IP, route, loopback và socket giữa các nhóm tiến trình; chúng vẫn dùng chung kernel.
2. **Veth, bridge, route và CNI** tạo kết nối giữa các không gian mạng. Chúng không mặc nhiên giới hạn việc ứng dụng nào được trao đổi dữ liệu.
3. **Pod Kubernetes thông thường là đơn vị chia sẻ network namespace.** Container trong cùng Pod chia sẻ IP/localhost; Kubernetes Namespace là khái niệm quản trị khác với Linux network namespace.
4. **NetworkPolicy cần CNI thực thi** và thường hoạt động theo mô hình allow cộng dồn, có thể cô lập riêng ingress hoặc egress. Với hai Pod đều bị cô lập, phải cho phép ở cả đầu gửi lẫn đầu nhận.
5. **Phạm vi cách ly mạng có giới hạn:** hostNetwork, host traffic, NAT, DNS, traffic localhost trong Pod, quyền container và lớp ứng dụng cần các kiểm soát bổ sung.
6. **Kiểm chứng bằng thực nghiệm và bằng chứng:** một kết nối thành công/thất bại chưa đủ. Cần đối chiếu Pod labels, policy, CNI, route, DNS, TCP listener, log và kết quả authorization.

## Tài liệu tham khảo

- [Linux manual — network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): tài nguyên mạng được tách theo namespace và cách namespace tồn tại.
- [Linux manual — veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html): nguyên lý cặp virtual Ethernet.
- [Linux manual — ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html): thao tác tạo, quan sát và chạy lệnh trong namespace.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): các container trong Pod chia sẻ mạng và tài nguyên.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): semantics ingress, egress, selector và giới hạn chính sách.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): cấu hình quyền, capabilities và đặc quyền.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): kết nối container qua bridge network.

**Thông điệp chính:** Network namespace giúp Linux phân tách góc nhìn mạng của tiến trình, còn **kiểm soát ai được kết nối đến ai** là trách nhiệm của chính sách mạng, danh tính và cơ chế bảo vệ ứng dụng. Khi thiết kế container security, hãy mô hình hóa cả đường đi gói tin lẫn ranh giới quyền, sau đó kiểm chứng từng trường hợp bằng kết quả thực tế.
