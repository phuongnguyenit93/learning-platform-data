# Mô hình đe dọa và giới hạn truy cập mạng trong Redis

Một Redis server có thể phản hồi `PING` trong vài mili giây nhưng vẫn hoàn toàn không an toàn: cổng dữ liệu mở ra Internet, ứng dụng dùng chung tài khoản quyền quản trị, replica truyền dữ liệu qua mạng không tin cậy hoặc Redis Cluster bus cho phép những node không được phép tiếp cận. Sự cố ở lớp bảo mật thường không biểu hiện bằng latency cao ngay từ đầu; kẻ tấn công có thể **đọc dữ liệu, sửa giá trị, xóa key, làm cạn tài nguyên hoặc di chuyển sang hệ thống khác** trước khi có cảnh báo.

Trong Redis, **an toàn truy cập mạng là một chuỗi kiểm soát có nhiều lớp**: xác định ai/thiết bị nào được gửi lưu lượng, giới hạn cổng và luồng đi, mã hóa và xác thực kết nối, cấp đúng quyền Redis command/key, bảo vệ dữ liệu/bản sao và quan sát các bất thường. Không có một tùy chọn `bind`, `protected-mode` hay `requirepass` duy nhất thay thế được toàn bộ chuỗi này.

Bài thuộc chương **Bảo mật** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Redis được dùng làm cache, kho String/Hash/Set/Sorted Set, Streams, TTL, giao dịch, replication, Sentinel, Cluster và dữ liệu phục vụ Java clients. Vì vậy mô hình đe dọa phải xét **cả đường đọc/ghi trực tiếp lẫn những đường phụ** như replication, backup, service discovery, client reconnect và monitoring.

**Mục tiêu học tập**

1. Xây mô hình đe dọa Redis theo **tài sản, tác nhân, điểm vào, luồng dữ liệu và ranh giới tin cậy**.
2. Phân loại các rủi ro lộ thông tin, giả mạo, sửa/xóa dữ liệu, lạm dụng lệnh quản trị, từ chối dịch vụ và chuyển động ngang.
3. Thiết kế **network allowlist theo luồng** cho Redis data port, Sentinel, Redis Cluster bus, replicas và công cụ vận hành.
4. Phân biệt vai trò của `bind`, `protected-mode`, firewall/security group, Kubernetes NetworkPolicy, TLS/mTLS và Redis ACL.
5. Đánh giá đường tấn công từ Internet, pod bị chiếm quyền, SSRF, sai cấu hình cloud, lộ credential và client bị compromise.
6. Đặt giới hạn truy cập phù hợp cho standalone, Sentinel, Cluster và Java/Spring Data Redis.
7. Xây test, checklist, giám sát và runbook xử lý Redis bị lộ cổng hoặc lưu lượng truy cập bất thường mà không làm hỏng dữ liệu production.

## 1. Bắt đầu từ câu hỏi: phải bảo vệ những gì?

Trước khi cấu hình port hoặc ACL, cần lập **danh mục tài sản (*assets*)**. Không phải mọi key Redis có mức độ quan trọng như nhau.

| Tài sản | Ví dụ | Rủi ro nếu lộ hoặc mất |
| --- | --- | --- |
| Cache | `cache:product:42`, kết quả truy vấn | Rò rỉ dữ liệu, tăng tải DB khi cache bị xóa |
| Phiên xác thực | Session/token reference, state đăng nhập | Chiếm phiên, giả mạo người dùng, từ chối dịch vụ |
| Rate limiter | Bộ đếm đăng nhập/API quota | Bỏ qua giới hạn an toàn nếu key bị xóa/sửa |
| Lock/idempotency marker | Khóa tác vụ, mã yêu cầu đã xử lý | Xử lý trùng, race condition, giao dịch sai |
| Dữ liệu nghiệp vụ | Tồn kho, giỏ hàng, giá trị điều phối | Sửa số liệu, gian lận, mất nhất quán |
| Redis Streams | Entry, consumer groups, pending | Mất event, replay sai, xử lý trùng |
| Credentials/ACL | Password, ACL file, secret ở client | Truy cập trái phép theo quyền tương ứng |
| Topology | Địa chỉ node, Cluster node ID, Sentinel master name | Lộ sơ đồ nội bộ, chuyển hướng/đánh lừa client |
| Persistence và backup | RDB/AOF, snapshot trên volume/cloud | Lộ cả dataset dù không truy cập TCP Redis |
| Nhật ký vận hành | SLOWLOG, command/error logs, traces | Lộ key name, địa chỉ, payload hoặc secrets |

### 1.1. Bảo mật có ít nhất ba thuộc tính

- **Confidentiality:** người không có quyền không được đọc key, nội dung hoặc bản sao dữ liệu.
- **Integrity:** người không có quyền không được sửa/xóa key, reset counters, thay cấu hình hoặc thay vai trò node.
- **Availability:** không để lưu lượng, lệnh nặng hoặc kết nối bất thường làm Redis quá tải, OOM, bị ngắt hay mất quorum.

Với Redis giữ **chỉ cache có thể rebuild**, ưu tiên có thể khác với Redis giữ **tồn kho** hoặc **session**. Tuy vậy “chỉ cache” không có nghĩa được phép lộ: cache vẫn có thể chứa thông tin cá nhân hay dữ liệu chưa được phép công khai.

### 1.2. Redis không tự trở thành nguồn dữ liệu giao dịch đáng tin cậy

ACL/TLS bảo vệ truy cập nhưng không làm replication bất đồng bộ biến thành commit đồng thuận mạnh. Một write hợp lệ vẫn có thể mất sau failover nếu chưa tới bản sao được promote. Với nghiệp vụ cần bảo đảm cao, xác định nguồn sự thật, transaction, idempotency, reconciliation và retention riêng.

## 2. Xác định các tác nhân trong mô hình đe dọa

Một hệ thống Redis thường có nhiều nhóm tác nhân khác nhau:

1. **Người dùng bên ngoài:** truy cập qua web/mobile/API, không được có socket trực tiếp tới Redis.
2. **Ứng dụng hợp lệ:** Java Spring Boot, background worker, batch jobs và consumers được phép truy cập một nhóm key.
3. **Quản trị viên/vận hành:** thao tác giám sát, backup, bảo trì hoặc failover có quyền nâng cao.
4. **Redis peers:** primary, replicas, Redis Cluster nodes và Redis Sentinel processes.
5. **Hệ thống quan sát/backup:** exporter, collector, backup agent với phạm vi quyền riêng.
6. **Tác nhân bị compromise:** container Java bị RCE, credential bị lộ, workload trong cùng VPC bị chiếm quyền hoặc đối tác nội bộ không còn đáng tin.
7. **Hạ tầng trung gian:** load balancer, proxy, DNS, NAT, service mesh và cloud networking.

**Đừng mặc định “ở cùng mạng nội bộ thì đáng tin”.** Một pod hoặc VM trong cùng subnet có thể thuộc nhóm dịch vụ không cần Redis và có thể bị lạm dụng làm bàn đạp.

### 2.1. Phạm vi rủi ro theo nguồn truy cập

| Nguồn | Quyền mong muốn | Rủi ro phải ngăn |
| --- | --- | --- |
| Browser của người dùng | Chỉ gọi HTTPS API | Không được mở TCP Redis hay Redis protocol |
| Java cache service | Read/write trong namespace được giao | Không được `FLUSHALL`, `CONFIG`, đọc key tenant khác |
| Stream worker | Các Stream/group được giao | Không được xóa Stream hệ thống khác |
| Redis replica | Nhân bản với primary được chỉ định | Không được kết nối/ghép node ngoài topology |
| Sentinel | Giám sát/failover nhóm được giao | Không cho process lạ can thiệp control plane |
| Observer | `PING`, `INFO` và lệnh xem cần thiết | Không có quyền thay configuration hoặc xóa dataset |
| Backup agent | Truy cập snapshot/backup có kiểm soát | Không làm lộ dữ liệu qua bucket/volume/log |

## 3. Ranh giới tin cậy và luồng dữ liệu

**Trust boundary** là chỗ lưu lượng chuyển giữa hai vùng có quyền, khả năng kiểm soát hoặc mức độ tin cậy khác nhau.

```mermaid
flowchart LR
    subgraph INTERNET["Vùng không tin cậy"]
        U["Browser / mobile"]
        X["Internet attacker"]
    end
    subgraph EDGE["Vùng edge/API"]
        G["HTTPS gateway"]
    end
    subgraph APP["Vùng ứng dụng"]
        J["Java Spring Boot"]
        W["Stream worker"]
    end
    subgraph DATA["Redis private network"]
        P["Redis primary"]
        R["Redis replica"]
        S1["Redis Sentinel A"]
        S2["Redis Sentinel B"]
    end
    subgraph OPS["Vùng vận hành"]
        O["Observer / backup agent"]
    end

    U -->|"HTTPS/authz"| G
    G -->|"Request đã kiểm tra"| J
    J -->|"Redis TLS + ACL + network allowlist"| P
    W -->|"Redis TLS + ACL"| P
    P -->|"Replication đã bảo vệ"| R
    S1 <-->|"Sentinel peers"| S2
    S1 -->|"Monitoring/HA"| P
    S2 -->|"Monitoring/HA"| R
    O -->|"Quyền observability/backup riêng"| P
    X -.->|"Không được mở đường"| P
    X -.->|"Không được mở đường"| S
```

Sơ đồ minh họa **đường truy cập được phép**. Hai mũi tên nét đứt nhấn mạnh hành vi cần chặn, không hàm ý chỉ cần một firewall rule là đủ.

### 3.1. Tập luồng phải được mô tả hai chiều

Không chỉ ghi “Java được nối Redis” mà cần xác định:

- **Nguồn**: service, pod namespace, subnet, tài khoản và failure domain nào?
- **Đích**: Redis primary, replica, Sentinel hay Cluster bus?
- **Port/protocol**: TCP/TLS nào; có dùng DNS hoặc proxy không?
- **Quyền Redis**: ACL user, command categories và key patterns nào?
- **Phản hồi**: client có nhận được reply lớn, Pub/Sub stream hay Redis redirect sang node khác?
- **Môi trường**: production/staging/development và quyền truy cập liên vùng.

Đối với các kết nối TCP đã được thiết lập, firewall stateful thường cho phép traffic phản hồi theo phiên mà không cần mở cổng vào tùy ý theo chiều ngược lại. Nhưng **Redis replication, Sentinel và Cluster** có các kết nối khởi tạo riêng giữa các tiến trình, phải được mô hình hóa chính xác.

## 4. Dùng STRIDE để nhận diện các loại đe dọa

Một cách thực dụng là áp dụng **STRIDE** cho các luồng Redis:

| Nhóm | Ví dụ trong Redis | Kiểm soát chính |
| --- | --- | --- |
| **S — Spoofing** | Kẻ tấn công dùng credential Redis bị lộ, giả client | TLS/mTLS khi phù hợp, ACL, secret rotation, network allowlist |
| **T — Tampering** | Ghi đè session/tồn kho, xóa Stream, đổi config | Quyền command/key tối thiểu, integrity check, audit |
| **R — Repudiation** | Không biết service nào thực hiện thay đổi nguy hiểm | Identity theo service, log/traces có kiểm soát, change management |
| **I — Information disclosure** | Đọc cache chứa PII, `MONITOR`/backup lộ payload | TLS, ACL key patterns, bảo vệ backups và observability |
| **D — Denial of service** | Kết nối quá nhiều, command nặng, Lua lâu, output buffer lớn | Network limit, `maxclients`, timeout, capacity/rate control |
| **E — Elevation of privilege** | Tài khoản cache được cấp `@all` hay lạm dụng `CONFIG`/`MODULE` | Tách tài khoản, giới hạn commands, quản trị qua kênh riêng |

STRIDE là khung để **đặt câu hỏi**, không phải chứng nhận rằng đã xử lý đủ mọi lỗ hổng.

### 4.1. Ví dụ threat statement có thể kiểm chứng

> Nếu một ứng dụng Java ở subnet dùng chung bị chiếm quyền và Redis mở cổng cho toàn subnet với ACL user quyền quản trị, kẻ tấn công có thể dùng chính kết nối hợp lệ đó để đọc hoặc xóa key không thuộc ứng dụng.

Đây là một rủi ro cụ thể vì đã xác định **điểm vào, tài sản, tác động và điều kiện dẫn tới sự cố**. Giải pháp phải giảm quyền ở cả lớp mạng **lẫn** lớp Redis; chỉ chuyển cổng từ 6379 sang cổng khác không giải quyết root cause.

## 5. Bảng các đường truy cập Redis thường gặp

| Thành phần | Cổng thường thấy | Ai thực sự cần truy cập? | Không nên mở cho |
| --- | --- | --- | --- |
| Redis client/data TCP | `6379` theo cấu hình thường gặp | Java/worker/observer và Redis peers được phép | Internet, các workload không liên quan |
| Redis TLS listener | Có thể `6379` hoặc cổng riêng `tls-port` | Client/peer hỗ trợ TLS | Client plaintext nếu deployment yêu cầu TLS |
| Redis Sentinel API | `26379` thường gặp | Sentinel peers, client Sentinel-aware, quản trị đã cho phép | Public Internet hoặc service không dùng HA |
| Redis Cluster bus | Mặc định thường `data port + 10000`, ví dụ `16379` | Các Redis Cluster nodes trong cùng topology | Java application, Internet, observer không cần thiết |
| Redis replica data connection | Data port của primary | Replica đã được định danh/phân quyền | Node lạ muốn sao chép dataset |
| Redis management/metrics | Tùy exporter/managed service | Monitoring control plane được phép | Public listener không có authentication |
| Backup volume/bucket | Không phải Redis TCP port | Backup/restore principals cụ thể | Service account không cần đọc backup |

**Đây là các giá trị phổ biến, không phải “port chuẩn bất biến”.** Khi đổi Redis `port`, `tls-port`, `cluster-port` hoặc khai báo địa chỉ publish, phải lấy cấu hình thực tế. Sentinel và Cluster có thể dùng cơ chế TLS, NAT hoặc mạng container cần kiểm chứng thêm. Redis Cluster bus là đường **node-to-node**, không phải API để Java gửi `GET`.

### 5.1. Không chỉ quan tâm cổng 6379

Một thiết kế “chặn Internet tới 6379” nhưng để `26379` hay Cluster bus lộ ra ngoài vẫn thiếu kiểm soát. Hãy lập **inventory toàn bộ listener và traffic flow** trước khi đưa Redis vào môi trường production.

### 5.2. Port đổi tên không phải bảo mật

Chuyển Redis từ `6379` sang `46379` có thể giảm nhiễu scan tự động nhưng không sửa được network policy, ACL, TLS hoặc quyền của client. Không dùng “security through obscurity” thay thế kiểm soát thực.

## 6. Redis không phải dịch vụ nên xuất trực tiếp ra Internet

Trong mô hình ứng dụng thông thường, Redis nhận request từ **backend services đã xác thực**, không phải từ browser của người dùng. Công khai cổng Redis tạo bề mặt tấn công rất lớn:

- Redis protocol được thiết kế cho client đã được kiểm soát, không thay cho HTTP API authorization.
- Lệnh thao tác key có thể thay đổi dữ liệu trực tiếp, bỏ qua kiểm tra nghiệp vụ của Java.
- Ngay cả khi có ACL, endpoint public vẫn chịu scan, brute-force và DoS không cần thiết.
- Nếu có cấu hình sai hoặc credential lộ, thiệt hại có thể xảy ra trên toàn dataset mà client được phép truy cập.

**Ưu tiên kết nối qua mạng private, firewall/security groups, service identity và TLS/ACL**. Với developer từ xa, dùng kênh truy cập đã được tổ chức phê duyệt như bastion/VPN/zero-trust access, không tạm mở port cho mọi IP.

### 6.1. Điều cần kiểm chứng trong cloud

- Redis có public IP/public DNS hay không.
- Security group/firewall inbound rules có CIDR quá rộng như `0.0.0.0/0` hoặc `::/0` không.
- Có internet gateway/route, load balancer hoặc port forwarding mở đường ngoài ý muốn không.
- Managed Redis endpoint có bắt buộc private networking/auth/TLS theo chế độ triển khai không.
- Có outbound traffic từ service không cần Redis tới Redis subnet hay không.

Network policy hiệu lực phải xét **cả đường định tuyến, firewall, DNS và các proxy trung gian**, không chỉ một trường YAML.

## 7. bind: giới hạn interface lắng nghe

Redis có thể cấu hình địa chỉ mà process lắng nghe qua `bind`.

Ví dụ **chỉ cho phép loopback trên máy local**:

```conf
bind 127.0.0.1 ::1
protected-mode yes
port 6379
```

Không phải mọi máy đều có IPv6 `::1` được bật; cần kiểm tra listener và khả năng bind thực tế. Với ứng dụng chạy trên máy khác, Redis phải lắng nghe trên một **private interface** phù hợp và có firewall/ACL/TLS, thay vì tự động mở ra mọi interface.

### 7.1. bind 0.0.0.0 nghĩa là gì?

```conf
bind 0.0.0.0
```

Nó yêu cầu process lắng nghe trên các IPv4 interfaces phù hợp trong network namespace. **Không đồng nghĩa đã cho phép truy cập qua mọi firewall**, nhưng nếu host/container/port mapping cho phép thì Redis có thể reachable từ nơi không mong muốn.

**Không dùng `bind 0.0.0.0` + tắt bảo vệ chỉ để sửa `Connection refused`** khi chưa xác minh network boundaries, TLS và ACL. Trong Kubernetes, interface binding có thể liên quan pod IP, sidecar và service networking.

### 7.2. bind không phân biệt service identity

Nếu Redis bind private IP của subnet, **mọi client có network path tới địa chỉ đó** có thể thử kết nối. `bind` không nói client nào được quyền `GET` hoặc `FLUSHALL`. Phân quyền cần firewall/NetworkPolicy và Redis ACL.

### 7.3. Xác minh listener

Trên host Linux **được quyền quản trị**:

```bash
ss -lnt
```

Đối chiếu port/listening address với config và container port mapping. Không mặc định một port không xuất hiện trong `ss` của host là đã an toàn nếu Redis chạy trong container/VM network namespace khác.

## 8. protected-mode: lưới an toàn, không phải mô hình bảo mật đầy đủ

`protected-mode yes` là cơ chế bảo vệ các tình huống Redis được khởi động mà **chưa có cấu hình network/auth phù hợp**. Tùy phiên bản và cấu hình cụ thể, nó có thể hạn chế truy cập từ địa chỉ không phải loopback khi server ở trạng thái mặc định không an toàn.

```conf
protected-mode yes
```

Những giới hạn quan trọng:

1. Protected mode **không thay thế** firewall, ACL, TLS hoặc mô hình ranh giới tin cậy.
2. Không giả định nó sẽ chặn mọi truy cập từ client không đáng tin trong mọi kiểu `bind`/auth.
3. Khi cấu hình Redis đã cho phép truy cập từ mạng riêng, vẫn phải áp dụng kiểm soát cụ thể.
4. Không tắt protected mode một cách máy móc khi thấy lỗi `DENIED Redis is running in protected mode`; hãy sửa đúng binding/network/auth trước.

### 8.1. Vì sao chỉ có password là chưa đủ?

Nếu cổng Redis vẫn public, mật khẩu có thể bị dò tìm, đánh cắp qua log, shell history hoặc kết nối không TLS. Một ứng dụng hợp lệ có quyền quá rộng cũng có thể bị lợi dụng qua RCE/SSRF. Password là **một lớp**, không phải giấy phép mở Internet.

## 9. Network least privilege: lập allowlist theo đường lưu lượng

Nguyên tắc là **default-deny và chỉ cho phép các luồng đã chứng minh cần thiết**. Phạm vi cần mô tả bằng source identity, destination, port, protocol và mục đích.

| Nguồn | Đích | Luồng cần thiết | Ghi chú |
| --- | --- | --- | --- |
| Java application pods | Redis data nodes | TCP tới Redis TLS/data listener | Chỉ các app được cấp quyền |
| Redis primary/replicas | Redis peers | Data/replication ports | Theo topology và cơ chế reconnect |
| Redis Cluster nodes | Cluster peers | Cluster bus port | Chỉ node thuộc Cluster |
| Sentinel peers | Sentinel peers | Sentinel port | Cho discovery/voting theo topology |
| Sentinel | Redis primary/replica | Redis data listener | Để monitor và điều phối HA |
| Sentinel-aware Java clients | Sentinel | Sentinel listener | Để tìm primary theo tên |
| Monitoring agent | Redis / Sentinel | Endpoint/API quan sát tương ứng | ACL chỉ đọc, không mượn admin creds |
| Backup agent | Nguồn backup/persistence | Đường backup đã phê duyệt | Ưu tiên private storage và encryption |

Luồng không có trong bảng phải có lý do riêng mới được cấp quyền. Đừng cho phép **toàn bộ subnet ứng dụng** truy cập toàn bộ Redis khi chỉ một service thực sự cần.

### 9.1. Egress cũng quan trọng như ingress

Giới hạn **ingress tới Redis** ngăn kết nối từ nguồn không đáng tin. Giới hạn **egress từ pod bị compromise** giúp thu hẹp khả năng chuyển động ngang và gửi dữ liệu ra Internet. Tuy nhiên egress deny sai có thể chặn DNS, Sentinel discovery, replication hoặc cluster gossip.

**Không áp dụng default-deny lên production mà chưa lập đầy đủ flow inventory và canary.**

### 9.2. Phân vùng theo chức năng dữ liệu

Nếu một Redis dùng cho cache công khai và Redis khác chứa session/token, nên có **service identity, ACL, subnet/policy và secret riêng**. Tránh một credential hoặc một network rule cho phép cache service đọc session store chỉ vì cả hai đều dùng Redis.

## 10. Firewall/security groups: ví dụ tư duy an toàn

Một firewall rule nên thể hiện:

```text
ALLOW source=orders-api-private-subnet
      destination=redis-data-private-ip
      protocol=TCP
      port=6379 (hoặc tls-port thực tế)

DENY  source=public-internet
      destination=redis-*
      protocol=TCP
      ports=data, sentinel, cluster-bus
```

Đây là **pseudo-policy**, không phải cú pháp của một cloud provider. Trong môi trường thật, ưu tiên security group tham chiếu service identity hoặc các tập nguồn nhỏ, tránh CIDR rộng khó kiểm soát.

### 10.1. Địa chỉ private không tự bảo đảm riêng tư

Một địa chỉ `10.0.0.0/8` có thể reachable từ các VPC/peering/VPN khác, tùy route. Do đó “Redis chỉ dùng private IP” vẫn chưa đủ: phải kiểm tra **ai có đường mạng và quyền**.

### 10.2. Hai tầng security groups và host firewall

Cloud security group có thể chặn từ xa trước khi traffic vào VM, còn host/container policy giới hạn thêm những nguồn đã tới subnet. Một policy “allow all internal” tại host có thể chấp nhận được trong một kiến trúc được quản lý chặt, nhưng không được thay thế việc kiểm toán ingress ở cloud/VPC.

### 10.3. Cẩn trọng với IPv6

Chặn `0.0.0.0/0` không tự chặn các luồng IPv6. Kiểm tra listener `::`, IPv6 routes và rules `::/0` riêng. Redis có thể bị lộ qua IPv6 dù kiểm tra IPv4 không phát hiện.

## 11. Kubernetes NetworkPolicy: ví dụ hạn chế ingress

Giả sử tất cả pod trong **namespace `redis-system`** có các labels được tổ chức kiểm soát:

- Redis data nodes: `app.kubernetes.io/name: redis-data`.
- Sentinel: `app.kubernetes.io/name: redis-sentinel`.
- Ứng dụng được phép: `app.kubernetes.io/part-of: redis-client`.

Ví dụ **chỉ minh họa ingress tới Redis data pods**, không phải manifest production hoàn chỉnh:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: redis-data-ingress
  namespace: redis-system
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: redis-data
  policyTypes:
    - Ingress
  ingress:
    # Chỉ những pod đã phân vai được nối Redis data listener.
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/part-of: redis-client
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-sentinel
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-data
      ports:
        - protocol: TCP
          port: 6379

    # Cluster bus chỉ dành cho Redis nodes.
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-data
      ports:
        - protocol: TCP
          port: 16379
```

### 11.1. Điều kiện để ví dụ có ý nghĩa

1. NetworkPolicy chỉ được thực thi nếu **CNI/network plugin hỗ trợ**.
2. `podSelector` của rule này khớp Redis pods trong namespace `redis-system`; `from.podSelector` không có namespaceSelector mặc định chỉ khớp pods **trong cùng namespace**.
3. Nếu Java nằm ở namespace khác, phải thêm **namespaceSelector và podSelector** đúng cú pháp; không sửa thành allow mọi namespace.
4. Cổng `16379` chỉ đúng nếu Redis Cluster bus thực dùng cổng đó. Standalone không nhất thiết cần bus.
5. Policy này xử lý **ingress**, không tự cấu hình egress từ Redis/Sentinel/client.
6. Nếu có một NetworkPolicy khác cho phép ingress rộng, hiệu lực ingress policies thường là **hợp** các luồng được phép; rule này không “override” allow rộng đã tồn tại.
7. Label là thuộc tính Kubernetes cần **RBAC/admission controls** bảo vệ; một workload không đáng tin có thể cố giả label nếu có quyền tạo/chỉnh pod.

### 11.2. Sentinel có policy riêng

Nếu triển khai Sentinel, cần xây thêm policy cho cổng Sentinel, ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: redis-sentinel-ingress
  namespace: redis-system
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: redis-sentinel
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-sentinel
        - podSelector:
            matchLabels:
              app.kubernetes.io/part-of: redis-client
      ports:
        - protocol: TCP
          port: 26379
```

Đây cũng chỉ là **một phần của topology**. Sentinel phải được phép kết nối outbound tới Redis nodes; app clients phải được phép egress tới Sentinel/data listeners; Redis peers cần replication và bus. Nếu cluster dùng TLS ở cổng khác hoặc Java chạy khác namespace, điều chỉnh theo sơ đồ đã kiểm chứng.

### 11.3. Không dùng một rule để “chứng minh” phân đoạn toàn cụm

Một NetworkPolicy có thể đúng cú pháp nhưng không tác dụng nếu CNI không hỗ trợ, pod labels khác, traffic đi qua hostNetwork, hoặc có đường ingress khác nằm ngoài phạm vi policy. Cần **negative tests từ nguồn không được phép** và đánh giá chính sách thực thi của nền tảng.

## 12. Dùng network segmentation cùng Redis ACL

Một design phòng thủ theo chiều sâu:

```mermaid
flowchart TD
    U["Pod/VM khởi tạo kết nối"] --> N{"Network allowlist"}
    N -->|"Không"| D["TCP kết nối bị từ chối / timeout"]
    N -->|"Có"| T{"TLS + xác minh peer"}
    T -->|"Không"| E["Bắt tay không hợp lệ"]
    T -->|"Có"| A{"Redis AUTH / ACL identity"}
    A -->|"Không"| F["NOAUTH/WRONGPASS"]
    A -->|"Có"| C{"ACL command + key patterns"}
    C -->|"Không"| G["NOPERM"]
    C -->|"Có"| H["Redis xử lý lệnh theo semantics và trạng thái"]
```

Các lớp giải quyết **những vấn đề khác nhau**:

- Firewall/NetworkPolicy: **ai có thể mở đường mạng**.
- TLS/mTLS: **bí mật, toàn vẹn lưu lượng và/hoặc xác thực peer**.
- ACL: **user Redis nào được gọi command nào trên key/channel nào**.
- Java authorization: **người dùng ứng dụng có được phép yêu cầu nghiệp vụ này không**.

Một request đã qua cả TLS và ACL vẫn có thể sai nghiệp vụ nếu Java thiếu kiểm tra tenant authorization.

## 13. Redis ACL: tránh một tài khoản quyền cao cho mọi service

Redis ACL hỗ trợ tách users và quyền theo **commands, key patterns và Pub/Sub channels**. Ý tưởng là cấp quyền tối thiểu cho vai trò đã xác định.

Ví dụ **cấu hình ACL file mang tính minh họa** (không chứa credential thật):

```text
user default off
user cache_reader on >REPLACE_WITH_SECRET ~cache:* +ping +get +mget +ttl +pttl
user cache_writer on >REPLACE_WITH_SECRET ~cache:* +ping +get +set +del +expire
```

**Không dùng chuỗi `REPLACE_WITH_SECRET` làm mật khẩu thực** và không paste password vào shell history. Trong production, tạo secret đủ mạnh qua quy trình tổ chức, phân quyền ACL file và dùng secret manager; cấu hình tài khoản quản trị an toàn trước khi tắt default user để tránh tự khóa quản trị.

### 13.1. Quyền command và key đều cần đúng

Chỉ cho `+GET` nhưng pattern `~*` vẫn cho đọc **bất kỳ key nào** nếu client có thể biết tên key. Chỉ pattern `~cache:*` nhưng cho `+@all` lại cấp rất nhiều command không cần thiết; đặc biệt nhóm lệnh quản trị có thể gây rủi ro.

Nguyên tắc:

1. Mỗi ứng dụng có ACL identity riêng.
2. Cho phép **lệnh cụ thể** trước khi mở rộng category.
3. Giới hạn tên key theo namespace; kiểm tra mọi key trong multi-key command.
4. Giới hạn Pub/Sub channel patterns khi dùng Pub/Sub.
5. Không cấp `CONFIG`, `MODULE`, `DEBUG`, `SHUTDOWN`, `FLUSHALL`, `FLUSHDB`, `ACL SETUSER` hoặc các quyền quản trị tương đương nếu không thực sự cần.
6. Giới hạn `EVAL`/`FUNCTION` cho service không cần script tùy ý; script được phép có thể truy cập dữ liệu theo những quyền mà server thực thi và chính sách Redis/phiên bản hỗ trợ.

### 13.2. Key prefix không tự tách tenant an toàn

Nếu một Java service dùng ACL `~tenant:*` cho mọi tenant và Java nhận ID tenant từ HTTP request mà không kiểm tra quyền, kẻ tấn công vẫn có thể yêu cầu đọc key tenant khác **thông qua ứng dụng hợp lệ**. Redis ACL không biết session HTTP. Phải kiểm tra tenant/owner ở Java và cân nhắc identity/key pattern tách biệt nếu mức cách ly yêu cầu.

### 13.3. Redis ACL và protected-mode không thay thế nhau

Protected mode là lưới bảo vệ cấu hình thiếu an toàn; ACL xử lý identity và quyền Redis command. Khi có ACL vẫn cần mạng private và TLS. Khi có network deny-by-default vẫn cần ACL vì một service được phép có thể bị compromise.

## 14. TLS/mTLS: bảo vệ kết nối đang được cho phép

NetworkPolicy giúp giới hạn đường đi, nhưng không mặc định mã hóa bytes giữa Java và Redis. Nếu luồng có thể bị quan sát hoặc đi qua các vùng không cùng trust domain, bật TLS được kiểm chứng phù hợp.

Một cấu hình Redis TLS **mang tính sơ đồ**:

```conf
port 0
tls-port 6379
tls-cert-file /run/secrets/redis-server.crt
tls-key-file /run/secrets/redis-server.key
tls-ca-cert-file /run/secrets/redis-ca.crt
tls-auth-clients yes
```

Trong môi trường hỗ trợ, `port 0` vô hiệu hóa listener plaintext tương ứng; `tls-port` tạo TLS listener. `tls-auth-clients yes` yêu cầu client certificate hợp lệ theo cấu hình CA, tạo thành một phần của **mutual TLS** khi client và server xác thực nhau.

**Đây chưa phải cấu hình triển khai hoàn chỉnh**: cần kiểm tra phiên bản Redis được build có TLS, quyền file key, certificate renewal, hostname verification, Redis ACL, replica/Cluster/Sentinel TLS và các giới hạn network.

### 14.1. TLS bảo vệ lưu lượng, không tự tạo quyền key

Một client có certificate hợp lệ có thể vẫn chỉ nên được đọc cache và không được `FLUSHALL`. TLS/mTLS và ACL giải quyết hai tầng khác nhau.

### 14.2. TLS với replication và Cluster

Các tính năng Redis như `tls-replication` và `tls-cluster` liên quan tới đường replication/Cluster khi TLS được cấu hình và phiên bản hỗ trợ:

```conf
tls-replication yes
tls-cluster yes
```

**Không bật riêng hai dòng này rồi kết luận mọi kênh đã mã hóa.** Cần bảo đảm cả primary, replicas, Cluster bus và client endpoints thực sự tương thích với TLS, cert và traffic policies. Môi trường Sentinel có cấu hình riêng phù hợp với bản Redis/nhà cung cấp.

### 14.3. Kiểm chứng bằng Redis CLI

```bash
# Chỉ dùng với endpoint được phép và chứng chỉ thật.
redis-cli --tls --cacert /path/to/ca.pem \
  -h redis.internal.example -p 6379 \
  --user observer --askpass PING
```

Nếu mTLS bắt buộc, cần thêm client cert/key theo phương thức Redis CLI hỗ trợ. Không dùng tùy chọn bỏ kiểm tra certificate hoặc gửi mật khẩu vào command line chỉ để health check thành công.

## 15. Bảo vệ secrets và lifecycle của Redis identity

Mật khẩu Redis hoặc Redis ACL user bị lộ có thể bị dùng từ mọi nơi có đường network tới Redis. Vì vậy secret hygiene ảnh hưởng trực tiếp đến network threat model.

### 15.1. Những nơi credential dễ bị lộ

- Tệp `application.yml` hoặc `application.properties` được commit lên Git.
- Biến môi trường bị dump vào diagnostic bundle/log.
- Redis URI chứa password được log nguyên văn.
- Shell history và danh sách process khi truyền password như tham số CLI.
- Container image có file secrets bake sẵn.
- Monitoring exporter hoặc backup script dùng admin user.
- JVM heap dumps và crash reports chứa config runtime.

### 15.2. Quy trình cấp và xoay secret

1. Chọn tài khoản Redis theo service/role, quyền nhỏ nhất.
2. Lưu secret trong cơ chế được phê duyệt, giới hạn ai có quyền đọc.
3. Thiết kế rotation có **giai đoạn chồng lấp** nếu deployment cần tránh downtime.
4. Theo dõi Redis client reconnect/auth failures sau rotation.
5. Thu hồi credential cũ sau khi xác minh tất cả clients chuyển đổi.
6. Kiểm tra backup/logs/CI artifacts không còn secret lộ.

Redis hỗ trợ ACL rotation theo cơ chế phiên bản, nhưng trình tự cụ thể phải kiểm thử với cách kết nối của Lettuce/Jedis, Sentinel và Cluster. **Đừng thay credential production đột ngột mà không có rollback plan và inventory clients.**

### 15.3. Service account riêng cho replication/observability

Không dùng tài khoản `default` có quyền lớn cho Java, replica, Sentinel, exporter và DBA cùng lúc. Khi phân quyền thay đổi hoặc một service bị compromise, phạm vi ảnh hưởng phải **giới hạn theo chức năng**.

## 16. Redis Sentinel: control plane cũng cần bảo vệ

Sentinel giám sát primary/replica, trao đổi tình trạng, điều phối failover và cung cấp discovery cho clients. Nó là **control plane**; không chứa toàn bộ dataset như Redis primary, nhưng vẫn có khả năng ảnh hưởng lớn tới availability và hướng kết nối.

```mermaid
flowchart TD
    J["Java Sentinel-aware client"] -->|"Discovery tới Sentinel"| S1["Sentinel A"]
    J --> S2["Sentinel B"]
    J --> S3["Sentinel C"]
    S1 <-->|"Phối hợp"| S2
    S2 <-->|"Phối hợp"| S3
    S3 <-->|"Phối hợp"| S1
    S1 -->|"Monitor/HA commands"| P["Redis primary"]
    S2 --> P
    S3 --> P
    P -->|"Replication"| R["Redis replica"]
    X["Nguồn ngoài trust boundary"] -.->|"Không được truy cập"| S1
```

### 16.1. Những đường phải được cho phép có chủ đích

- Sentinel peers cần liên lạc theo topology đã định.
- Sentinel phải kết nối tới Redis primary và replicas được giám sát.
- Java client có thể cần kết nối tới **nhiều Sentinel endpoints** để tìm primary mới.
- Java client sau discovery vẫn cần đường TCP/TLS tới **Redis primary được trả về**, không chỉ tới Sentinel.
- Nếu Redis/Sentinel quảng bá IP/port không reachable từ client, “quorum OK” vẫn không đảm bảo ứng dụng truy cập được.

### 16.2. Mối đe dọa qua Sentinel

- Một Sentinel listener public tạo bề mặt tấn công control plane không cần thiết.
- Cấu hình auth/TLS sai làm discovery/failover không hoạt động hoặc bị can thiệp.
- Client tin duy nhất một Sentinel và cache IP quá lâu có thể tiếp tục ghi vào node cũ sau failover.
- Firewall cho phép Sentinel-to-Sentinel nhưng chặn Sentinel-to-Redis có thể làm monitoring sai.
- Một nhóm Sentinel đặt cùng failure domain có thể cùng mất khả năng quan sát.

Quorum và đa số giúp chống một số góc nhìn lỗi, **không thay thế authentication hoặc mạng riêng**. Không chạy `SENTINEL FAILOVER` hoặc `REPLICAOF` như một phép thử “read only”.

## 17. Redis Cluster: bảo vệ data port và cluster bus

Redis Cluster phân chia 16.384 hash slots giữa nhiều primary, đồng thời các node sử dụng **cluster bus** để trao đổi thông tin về topology, failure detection và phối hợp giữa nodes.

### 17.1. Hai đường khác nhau

```text
Java / worker       -> Redis client port (ví dụ 6379)
Redis Cluster node  -> Redis Cluster bus (thường 16379)
Replica             -> Redis data/replication listener của primary
```

Cluster bus không phải API dùng cho Java `GET`/`SET`. Nó phải được giới hạn cho **Redis Cluster members**, không mở cho mọi application pods chỉ vì chúng cần data port.

### 17.2. Cluster bus port không luôn bằng 16379

Trong cấu hình Redis Cluster phổ biến, bus port mặc định có thể được suy từ data port cộng 10000; các cách khai báo port riêng, TLS hoặc managed services có thể thay đổi cấu hình thực tế.

Khi viết firewall:

1. Đọc `port`/`tls-port` và bus port/cluster announce settings.
2. Xác minh node-to-node connectivity qua các failure domains.
3. Đảm bảo peer Redis không bị buộc đi qua public Internet ngoài ý muốn.
4. Chặn application/bastion không có nhu cầu truy cập bus.
5. Kiểm thử resharding, replica promotion và node restart trên staging.

### 17.3. Topology redirect tạo thêm đường kết nối

Nếu Java Cluster-aware client khởi tạo kết nối tại node A, server có thể phản hồi:

```text
MOVED slot host:port
ASK slot host:port
```

Client sau đó cần có đường network tới **owner/đích được quảng bá**, không phải chỉ tới seed node A. Một policy chỉ allow Java→seed 6379 có thể hoạt động với vài key, rồi lỗi hàng loạt khi truy cập slot ở node B.

### 17.4. Cluster topology không phải dữ liệu tin tưởng vô điều kiện

Chỉ kết nối tới Cluster endpoints do tổ chức kiểm soát, xác thực TLS theo domain và áp dụng allowlist cho các host có thể được redirect. Không cho phép một response không đáng tin làm Java chủ động kết nối tới **bất kỳ host:port trên Internet** mà không có network boundary.

Không vì redirect failure mà cho phép egress tới `0.0.0.0/0`. Hãy sửa cấu hình quảng bá địa chỉ/node map và kết nối thực sự cần thiết.

## 18. Một ứng dụng Java bị chiếm quyền: rủi ro chuyển động ngang

Xét kịch bản Java cache service bị chiếm quyền xử lý lệnh từ xa do lỗi của chính ứng dụng. Mạng Redis đang cấu hình:

```text
Java service network -> mọi Redis ở toàn VPC
ACL application user -> +@all và ~*
TLS -> có, nhưng credential hợp lệ nằm trong process Java
```

TLS ngăn nghe trộm trên đường truyền nhưng **không ngăn tác nhân đã chiếm quyền Java dùng chính secret hợp lệ**. Nếu ACL cấp quyền quá rộng, họ có thể đọc hoặc xóa key ngoài phạm vi cache.

### 18.1. Biện pháp giới hạn blast radius

- **Tách Redis theo nhạy cảm**: cache, session, rate limit và state nghiệp vụ có thể dùng deployments riêng.
- **Egress allowlist theo service**: chỉ những Redis endpoints mà service thực sự cần.
- **ACL riêng theo service**: lệnh, key patterns, Pub/Sub channels nhỏ nhất.
- **Giới hạn quản trị**: không cấp lệnh thay role, xóa toàn bộ hoặc thay ACL cho app user.
- **Secret rotation và incident response**: có khả năng thu hồi credential riêng mà không ngắt toàn hệ thống.
- **Theo dõi theo identity**: kết nối, errors, access-denied và rate anomalies theo app role.
- **Input validation/authorization**: kiểm tra tenant và object ownership trong Java trước khi đặt tên Redis key.

### 18.2. SSRF khác quyền Redis protocol

SSRF cho phép attacker điều khiển một phần đích hoặc request của backend, nhưng mức độ ảnh hưởng phụ thuộc họ có thể phát **Redis protocol bytes** hay chỉ HTTP, qua proxy nào, có auth/TLS hay không. Không suy rằng mọi SSRF đều tự động đọc được Redis; điều cần làm là **không để ứng dụng có egress tùy ý tới Redis** và giới hạn các điểm kết nối có thể được lựa chọn.

### 18.3. Một private subnet vẫn có thể là trust boundary yếu

Nếu namespace staging và production cùng có đường tới Redis production, việc staging bị chiếm quyền có thể mở đường tới dữ liệu production. NetworkPolicy/security groups nên tách environment và service role, không chỉ tách “Internet” với “nội bộ”.

## 19. Tấn công từ chối dịch vụ và giới hạn tài nguyên

Không cần quyền `FLUSHALL` mới có thể làm Redis mất availability. Một client hợp lệ với quyền lệnh quá rộng hoặc workload không được giới hạn có thể:

- Mở rất nhiều connections dẫn tới `maxclients` hoặc file-descriptor pressure.
- Gửi nhiều commands hoặc pipeline sâu hơn Redis xử lý kịp.
- Dùng lệnh trả kết quả rất lớn, gây output buffer/network pressure.
- Chạy Lua/Functions lâu, ảnh hưởng các requests khác trên cùng Redis node.
- Tạo quá nhiều key/value, làm RAM đầy và kích hoạt eviction/OOM.
- Tăng Pub/Sub slow-consumer buffers hoặc replication backlog.
- Gây traffic burst khiến Java connection pools cùng retry, tạo reconnect storm.

### 19.1. Phòng ngừa theo nhiều lớp

| Lớp | Biện pháp | Giới hạn |
| --- | --- | --- |
| Network | Chỉ cho service cần thiết kết nối; giới hạn ingress/egress | Không tự chặn service đã được allow hoạt động quá mức |
| Application | Rate limit, validation, timeout, circuit breaker, bounded retries | Phải xử lý đúng idempotency và critical paths |
| Redis ACL | Không cấp lệnh/script/quyền quản trị không cần | Không phải quota ops/s cho mọi user |
| Redis config | `maxclients`, output buffer limits, maxmemory/eviction phù hợp | Không có một cấu hình chữa mọi loại DoS |
| Capacity | CPU/RAM/network headroom, scale/shard hợp lý | Hot slot/key có thể vẫn là bottleneck |
| Observability | Errors, memory, buffers, commandstats, p95/p99 | Cảnh báo phải kết hợp hành động có kiểm soát |

### 19.2. maxmemory không phải giới hạn RAM tuyệt đối

`maxmemory` chi phối eviction/OOM theo memory accounting Redis; RSS còn có thể tăng vì buffers, fragmentation và fork copy-on-write khi RDB/AOF. Một workload tạo output buffers lớn có thể gây OOM hệ điều hành dù dataset chưa quá lớn.

### 19.3. Noeviction và allkeys ảnh hưởng khác nhau đến bảo mật

- `noeviction` giúp tránh Redis tự xóa state vì áp lực bộ nhớ, nhưng write có thể thất bại OOM.
- `allkeys-*` cho phép eviction cả key không TTL, có thể phá idempotency marker, lock/session/rate-limit counter nếu trộn với cache.
- `volatile-*` chỉ chọn key có TTL và có thể OOM nếu không còn key eligible.

Đừng coi eviction policy là “chỉ tối ưu cache”. Nếu Redis lưu dữ liệu liên quan **authorization hoặc bảo đảm nghiệp vụ**, mất key sớm có thể biến thành lỗ hổng correctness/security.

## 20. Lua, Redis Functions và lệnh quản trị mở rộng bề mặt tấn công

Redis hỗ trợ Lua/Functions để thực hiện nhiều thao tác nguyên tử trong một Redis node. Tính năng này hữu ích cho cache, rate limit, lock hoặc giao dịch cục bộ, nhưng một script quá nặng hoặc không kiểm soát đầu vào có thể làm tăng latency đáng kể.

### 20.1. Không cho chạy script tùy ý

Nếu service không thực sự cần `EVAL`/`EVALSHA`/`FCALL`, không cấp quyền chỉ để “dễ dùng”. Nếu cần script:

1. Giữ script ngắn, bounded iterations, bounded input sizes.
2. Đặt tên key qua `KEYS`; không lấy chuỗi không tin cậy rồi tự tạo Redis key ngoài hợp đồng.
3. Kiểm soát script/function source trong code review và quy trình triển khai.
4. Đo latency, CPU và tail impact với workload thực.
5. Không coi script atomic là transaction có rollback mọi lỗi runtime.
6. Trong Redis Cluster, xác minh key cùng hash slot, không giả định script có thể gọi sang node khác.

### 20.2. Lệnh có nguy cơ cao

Các lệnh/quyền thay topology, cấu hình hoặc dataset, ví dụ `CONFIG`, `ACL SETUSER`, `MODULE`, `DEBUG`, `SHUTDOWN`, `FLUSHALL`, `FLUSHDB`, `REPLICAOF` hoặc `CLUSTER RESET`, không nên nằm trong ACL của Java application thông thường.

Không dùng một danh sách cứng bất biến làm policy duy nhất: Redis versions/modules có thể bổ sung commands. Quy trình cấp quyền phải dựa vào `ACL CAT`/`COMMAND` và các chức năng thực sự cần thiết của phiên bản đang chạy.

### 20.3. ACL cho phép command không đồng nghĩa đúng nghiệp vụ

Một service được quyền `SET cache:*` vẫn có thể ghi giá trị nguy hiểm nếu dữ liệu đầu vào chưa được validate, ví dụ cache poisoning làm API trả dữ liệu sai. Cần quản lý schema, TTL, integrity checks và source-of-truth invalidation ở ứng dụng.

## 21. Redis Streams, Pub/Sub và dữ liệu điều phối

Đường xử lý sự kiện có mô hình đe dọa riêng:

| Tài sản/luồng | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| `XADD` vào Stream | Kẻ khác tạo event giả, làm consumer hành động sai | Producer ACL, schema validation, identity/authorization |
| `XREADGROUP` | Consumer không đúng vai trò đọc sự kiện nhạy cảm | Consumer key/command permissions, private network |
| `XACK`/`XDEL`/`XTRIM` | Xác nhận/xóa event chưa xử lý | Least privilege, retention và business reconciliation |
| Pub/Sub channels | Subscriber lạ nghe thông tin hoặc publisher giả tin | ACL channel patterns, TLS, giới hạn peers |
| Consumer group metadata | Mất pending state khi key bị xóa/evict | Chính sách retention, bảo toàn dữ liệu và recovery |

### 21.1. Pub/Sub không phải audit log

Pub/Sub messages không được Redis tự lưu thành backlog để subscriber offline replay. Nếu event quan trọng cho bảo mật/kinh doanh, cần cơ chế bền vững như Streams có retention phù hợp, transactional outbox hoặc broker được thiết kế cho mục tiêu đó.

### 21.2. Streams vẫn cần bảo vệ dữ liệu

Redis Streams cung cấp entry IDs và consumer groups, nhưng nếu key Stream bị xóa, trim trước khi consumer đọc, hoặc Redis mất dữ liệu chưa replicate, ứng dụng vẫn có thể bỏ lỡ sự kiện. Mã hóa network/ACL chỉ giải quyết quyền truy cập, **không tự cung cấp exactly-once hay durability tuyệt đối**.

## 22. Persistence, snapshot và backup là một đường rò dữ liệu khác

Giới hạn port Redis **không bảo vệ tệp trên đĩa**. RDB/AOF thường chứa dữ liệu ứng dụng ở dạng có thể được Redis khôi phục; nếu file/bucket snapshot bị đọc trái phép, kẻ tấn công có thể lấy dữ liệu mà không cần kết nối tới cổng Redis.

### 22.1. Bảo vệ dữ liệu ở trạng thái lưu trữ

- Giới hạn permission của Redis data directory, volume và backup objects.
- Mã hóa volume/bucket bằng phương án được tổ chức phê duyệt; quản lý khóa riêng.
- Không copy RDB/AOF thật lên laptop/test environment thiếu kiểm soát.
- Đặt retention, backup lifecycle và quyền xóa/phục hồi riêng.
- Kiểm soát KMS/IAM principals có thể giải mã snapshot.
- Kiểm tra restore drill với dataset đã được ẩn danh khi có thể.

### 22.2. TLS trên network không mã hóa RDB/AOF tự động

`tls-port` giúp bảo vệ lưu lượng trên connection nhưng **không tự chuyển file RDB/AOF thành ciphertext trên volume**. Bảo vệ at-rest cần lớp riêng và phù hợp với yêu cầu tuân thủ.

### 22.3. Key names cũng có thể nhạy cảm

Key như `user:email:alice@example.com` hoặc `token:secret-value` có thể tiết lộ PII/credential thông qua Redis logs, snapshots, `CLIENT LIST`/`MONITOR` hoặc tools. Ưu tiên ID không nhạy cảm, quy tắc naming rõ ràng, bảo mật log và không đưa secrets vào tên key.

## 23. Java/Spring Boot: cấu hình kết nối an toàn

Một Java client production thường cần:

- Endpoint private được phép qua network allowlist.
- TLS với kiểm tra CA và hostname (hoặc mTLS nếu được yêu cầu).
- Redis ACL user riêng cho service, secret từ cơ chế bảo mật của môi trường.
- Command/read/connect timeout hữu hạn và reconnect backoff.
- Redis Cluster/Sentinel-aware topology khi dùng HA; không hardcode primary IP.
- Metrics theo endpoint/role/service nhưng không gắn raw key/secret.
- Logic idempotency và reconciliation cho write có outcome UNKNOWN.

### 23.1. Ví dụ cấu hình định hướng cho Spring Boot

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      username: cache_reader
      ssl:
        enabled: true
      timeout: 2s
      connect-timeout: 2s
      # Password được cấp qua secret/config injection riêng.
      # TLS trust material phải được cấu hình đầy đủ.
```

Đây là **mẫu phác thảo** cho dòng Spring Boot hỗ trợ các keys này, không chứa secrets thật và không đủ để triển khai trực tiếp. Hãy xác minh tên property theo phiên bản Spring Boot/Lettuce đang dùng. Nếu Redis cần Sentinel hoặc Cluster, thay cách khai báo endpoints bằng mode tương ứng; không đồng thời coi một host cố định là lời giải HA.

### 23.2. Hai kiểu lỗi quan trọng khác nhau

```text
Redis trả NOPERM/WRONGPASS:
  -> Client đã đến được một Redis process, nhưng không được cấp quyền.

Client timeout sau khi gửi INCR/LPUSH/XADD:
  -> Outcome có thể UNKNOWN, dù socket hiện tại đã reconnect.
```

Không retry mù các lệnh có tác dụng phụ. Cần operation ID và nguồn đối soát phù hợp; từ một timeout không thể kết luận chắc chắn Redis “chưa ghi”.

### 23.3. Một Redis health check nên kiểm tra gì?

`PING` có thể được dùng để kiểm tra liveness/đường kết nối, nhưng readiness phụ thuộc workload:

- Client write phải tới **primary hiện tại** hoặc Cluster owner đúng slot.
- Replica read workload cần chấp nhận mức lag được định nghĩa.
- Redis ACL user phải được quyền dùng **những commands cần thiết** cho service, không chỉ `PING`.
- TLS/secret rotation không được làm client reconnect vô hạn.
- Stream consumer cần khả năng đọc group, recover pending và xử lý idempotently.

Một probe dùng admin credential và trả `PONG` không chứng minh ACL user của ứng dụng có thể `SET` key đúng namespace.

## 24. Mô hình đe dọa với tên key và tenant boundaries

Giả sử nhiều tenants dùng chung Redis Cluster, key được đặt:

```text
cart:{tenant42:user7}:items
cart:{tenant42:user7}:total
session:{tenant42:user7}:state
```

Hash tag giúp đưa các key có cùng aggregate vào một hash slot, nhưng **hash tag không phải cơ chế authorization**. Nếu Java chỉ lấy `tenantId` từ request JSON mà không kiểm tra quyền, người dùng có thể yêu cầu Java đọc key của tenant khác dù Redis network và ACL đều hoạt động “đúng cấu hình”.

### 24.1. Các ràng buộc cần nối với nhau

1. Tenant identity phải đến từ context xác thực/ủy quyền tin cậy.
2. Đặt tên key theo quy ước được kiểm tra và tránh nối chuỗi input tùy ý.
3. Redis ACL giới hạn namespace/lệnh ở phạm vi service, hoặc tenant nếu thật sự có identity tách riêng.
4. Dữ liệu cache/TTL/eviction phải giữ nguyên semantics quyền truy cập.
5. Source of truth vẫn phải kiểm tra ownership/tenant khi trả dữ liệu.

### 24.2. Không dùng ACL key pattern như SQL row-level security

Redis ACL biết **Redis command và tên key**, không tự biết user HTTP, JWT claims hay database row ownership. Một service có quyền `~tenant:*` phải tự thực hiện phân quyền tenant đúng ở Java.

## 25. Quan sát an ninh: tín hiệu từ Redis và hạ tầng

Redis metrics là một phần bằng chứng, không phải audit log không thể sửa đổi. Nên kết hợp log truy cập mạng, service identity, ACL/auth failures, server stats và hành vi Java.

| Nguồn | Tín hiệu | Câu hỏi điều tra |
| --- | --- | --- |
| VPC/firewall/CNI | Luồng bị từ chối, bất thường source/destination | Ai đang cố tới Redis port? |
| TLS/ingress gateway | Handshake/certificate failures | Sai chứng chỉ hay traffic bất thường? |
| Redis ACL | `ACL LOG`/`NOPERM`/auth errors ở bản hỗ trợ | User nào bị từ chối quyền gì? |
| `INFO clients` | `connected_clients`, `blocked_clients` | Connection count có vượt baseline? |
| `INFO stats` | `rejected_connections`, errors, ops/s | Có connection churn và lệnh lỗi? |
| `CLIENT LIST` | `name`, `user`, `addr`, `omem` | Service nào có connection bất thường? |
| `INFO memory` | RSS, dataset, buffers, maxmemory | Có memory pressure/DoS? |
| `INFO replication` | Link/lag/role | Có node lạ hay failover bất thường? |
| Java tracing/metrics | Connection failures, reconnect rate, command latency | Ảnh hưởng API và nguồn lỗi? |
| Change/IAM logs | Security group, NetworkPolicy, ACL edits | Ai đã thay đường truy cập hoặc quyền? |

### 25.1. ACL LOG chỉ là một tín hiệu

Ở phiên bản/hệ Redis hỗ trợ, `ACL LOG` có thể giúp điều tra những thao tác bị ACL từ chối. Nhưng không được suy “ACL LOG không có bản ghi = không ai truy cập Redis trái phép”: lệnh đã được cho phép không nhất thiết bị ghi, log có giới hạn kích thước và đường truy cập ngoài Redis như backup không xuất hiện ở đây.

### 25.2. CLIENT LIST cần được bảo vệ

`CLIENT LIST` có thể hiển thị IP nội bộ, ACL user, client names và metadata. Không dump toàn bộ danh sách vào log công khai. Thu thập `INFO clients` thường xuyên hơn; dùng `CLIENT LIST` khi điều tra có mục tiêu, hạn chế raw labels có cardinality cao.

### 25.3. Không bật MONITOR liên tục để làm IDS

`MONITOR` có thể sinh lưu lượng lớn và lộ key/command arguments; trên server đang tải cao còn có thể gây overhead. Một chương trình giám sát an ninh nên dựa vào **telemetry có thiết kế và phân quyền**, không dựa vào việc ghi lại mọi Redis command plaintext vô thời hạn.

## 26. Kịch bản kiểm thử allowlist có đủ chiều âm và chiều dương

Một network policy đúng phải **cho phép các luồng cần thiết** và **từ chối những luồng không cần**.

| Kịch bản | Nguồn | Đích | Kỳ vọng |
| --- | --- | --- | --- |
| Java cache đọc | App được phép | Redis data listener | TCP/TLS + ACL đúng → command được phép |
| Java không dùng Redis | App khác | Redis data listener | Network bị từ chối |
| Client Internet | Ngoài VPC | Redis data/Sentinel/Cluster bus | Không có đường truy cập công khai |
| Sentinel discovery | Java Sentinel-aware | Sentinel port | Được phép và đã xác thực |
| Sentinel monitoring | Sentinel | Redis data nodes | Được phép theo topology |
| Cluster node gossip | Redis Cluster A | Redis Cluster B bus | Được phép theo port thực tế |
| Ứng dụng thường gọi bus | Java app | Redis Cluster bus | Bị chặn |
| Redis replica sync | Replica | Primary replication/data listener | Được phép và có auth/TLS đúng |
| Observer chỉ đọc | Monitoring | Redis observation APIs | Được phép với quyền tối thiểu |
| Observer thay ACL | Monitoring | Redis ACL admin command | Redis trả `NOPERM` |
| Client không có cert tin cậy | Nguồn test được phép | Redis TLS listener | TLS handshake bị từ chối |
| Service sai password | Nguồn test được phép | Redis listener | Auth thất bại, có telemetry |

### 26.1. Kiểm thử từ đúng network namespace

Một test chạy trên laptop của admin **không** đại diện cho một pod Java ở namespace khác. Phải kiểm tra từ đúng nguồn có label/identity, VPC route, service mesh và security groups tương đương.

### 26.2. Các sai lầm khi đọc kết quả âm

- Connection timeout có thể do firewall, route, DNS hoặc server quá tải, không nhất thiết do policy đúng.
- `NOPERM` chứng minh command bị ACL từ chối, nhưng TCP tới Redis **vẫn đang mở**.
- `NOAUTH` không chứng minh Redis an toàn trước lỗi mật khẩu lộ.
- `PING` thành công không chứng minh những Redis nodes khác hoặc Sentinel/Cluster bus đã được bảo vệ.

### 26.3. Một kiểm thử phải có rollback

Trên staging, lưu cấu hình, đo kết quả trước/sau và sẵn sàng đảo thay đổi NetworkPolicy nếu lỡ chặn replication/failover hoặc Java egress. Không “thử độ an toàn” bằng cách ngắt cổng Redis production không có kế hoạch kiểm soát tác động.

## 27. Lab cô lập: quan sát Redis không mở cổng ra host

Lab này dùng một container Redis với network mode **none**, không publish cổng ra host; cho phép người học xem cấu hình và quan sát từ **bên trong container**, không liên quan tới production.

```bash
# Chỉ thực hiện trên Docker host lab được phép.
docker run -d --name redis-security-001 \
  --network none \
  redis:7.4 redis-server \
    --bind 127.0.0.1 \
    --protected-mode yes \
    --save "" \
    --appendonly no
```

Image `redis:7.4` là ví dụ chứ không khẳng định là phiên bản mới nhất. Lab tắt persistence; container chỉ nhằm học **listener và kiểm soát mạng**, không chứa dữ liệu quan trọng.

### 27.1. Quan sát từ trong container

```bash
docker exec redis-security-001 redis-cli PING
docker exec redis-security-001 redis-cli ROLE
docker exec redis-security-001 redis-cli CONFIG GET bind
docker exec redis-security-001 redis-cli CONFIG GET protected-mode
docker exec redis-security-001 redis-cli INFO clients
```

Ở đây Redis chỉ bind vào loopback **của chính network namespace container**. Một client trên host không được Docker publish port Redis này để truy cập. Không mở port ra host chỉ để nhìn thấy `PONG`; dùng `docker exec` trong lab.

### 27.2. Kiểm tra network mode

```bash
docker inspect --format '{{.HostConfig.NetworkMode}}' redis-security-001
```

Kỳ vọng: `none`. Đồng thời xem danh sách port mapping của container bằng công cụ Docker quản trị để xác nhận **không publish Redis data port**.

### 27.3. So sánh về mặt mô hình

| Cấu hình | Đường truy cập | Nhận xét |
| --- | --- | --- |
| `--network none` + bind loopback | Bên trong container | Phù hợp lab kiểm chứng không mở network |
| Publish `127.0.0.1:16379:6379` | Có thể truy cập qua loopback host nếu Redis lắng nghe phù hợp | Vẫn cần ACL/TLS nếu có nguồn không tin cậy trên host |
| Publish trên mọi interface host | Có thể tạo đường ngoài host tùy firewall | Không phải cấu hình mặc định nên chọn cho production |
| Redis private VPC + SG/ACL/TLS | Application services được phép | Hướng phổ biến cho deployment thật |

### 27.4. Dọn lab

```bash
docker stop redis-security-001
docker rm redis-security-001
```

Chỉ xóa container lab đúng tên do bạn tạo. Không thực hiện `FLUSHALL`, `SHUTDOWN` hoặc chỉnh `CONFIG SET` trên Redis dùng chung.

## 28. Tình huống thực hành: Java đọc cache qua mạng riêng

**Yêu cầu nghiệp vụ:** service catalog cần `GET`/`MGET` vài cache keys; không cần sửa session hay thay cấu hình Redis.

### 28.1. Thiết kế đề xuất

1. Redis đặt ở subnet riêng, không có public endpoint.
2. Firewall cho phép riêng catalog service tới Redis data/TLS port.
3. Redis ACL `catalog-reader` chỉ có `GET`, `MGET`, `TTL` và `PING` nếu cần; key pattern `~cache:catalog:*`.
4. TLS xác thực server; dùng mTLS nếu hạ tầng yêu cầu.
5. Credential đọc từ secret manager, không hardcode vào repo.
6. Java cache misses chuyển về source DB/API có authorization.
7. Metrics ghi request success/errors, p95/p99 và kết nối, không log payload.

### 28.2. Tại sao không cấp lệnh quản trị?

Catalog chỉ đọc cache không cần `CONFIG`, `ACL`, `MODULE`, `EVAL` hay `FLUSHDB`. Khi RCE xảy ra ở catalog service, giới hạn này giúp giảm thiệt hại dù attacker có thể dùng identity Redis của catalog.

### 28.3. Bài kiểm chứng

- Catalog service nhận được `PONG`/`GET` cho đúng namespace.
- Catalog service bị `NOPERM` khi thử thao tác ngoài quyền trên staging.
- Một unrelated pod không thể thiết lập TCP connection tới Redis listener.
- Internet không có route tới data/Sentinel/bus ports.
- TLS client không tin cậy bị từ chối ở đúng boundary.

Không cần “tấn công” rộng hoặc quét hàng loạt IP để chứng minh kết quả. Chỉ thử **những endpoints được phê duyệt** và ghi bằng chứng theo định danh service.

## 29. Kịch bản vận hành: Redis bị lộ port ra mạng không mong muốn

Khi phát hiện một Redis endpoint có thể truy cập từ vùng không được phép, ưu tiên **giảm bề mặt tấn công và bảo toàn bằng chứng**, thay vì lập tức xóa dữ liệu hay chạy các lệnh phá hủy.

### 29.1. Trình tự phản ứng

1. **Xác minh phạm vi:** listener IP/port, public/private route, security groups, NetworkPolicies và container port maps.
2. **Giảm rủi ro ngay:** hạn chế inbound tại network boundary theo quy trình khẩn cấp đã được phê duyệt.
3. **Bảo toàn quan sát:** thu log/metrics theo chính sách, dấu thời gian, cấu hình network và ACL changes; không log secrets.
4. **Đánh giá credentials:** tài khoản nào có thể đã bị dùng hoặc lộ? Cần rotate/revoke theo thứ tự nào?
5. **Kiểm tra Redis state:** role/topology, user ACL, persistence/backups và các dấu hiệu thay đổi không mong muốn.
6. **Đối soát nguồn dữ liệu:** session, idempotency, inventory/Streams và các nguồn sự thật nếu có.
7. **Khôi phục có kiểm soát:** verify clients hợp lệ vẫn truy cập được, reconnect/HA/replication không bị cắt.
8. **Post-incident:** xác định ai đã tạo lỗ hổng, mở rộng phát hiện policy drift, cập nhật CI/admission/monitoring.

### 29.2. Không nên làm gì?

- Không `FLUSHALL` chỉ để “dọn dấu vết”.
- Không xóa snapshots/logs trước khi xác định yêu cầu lưu giữ bằng chứng.
- Không thay toàn bộ password một cách không điều phối khiến mọi Java clients đồng loạt ngắt.
- Không cho rằng “chưa thấy Redis errors” nghĩa chưa bị truy cập trái phép.
- Không tái mở endpoint để kiểm thử tùy tiện khi chưa có quy trình bảo vệ.

Nếu nghi ngờ có xâm nhập hoặc dữ liệu nhạy cảm đã lộ, chuyển sang quy trình **security incident response của tổ chức** và đánh giá nghĩa vụ thông báo theo phạm vi pháp lý liên quan.

## 30. Runbook: Redis nội bộ vẫn bị truy cập bởi service không liên quan

Một Redis ở private subnet có thể reachable từ quá nhiều workloads.

**Bước 1:** xác định các actual source IP/service identities qua VPC/CNI logs và danh sách app deployments.

**Bước 2:** kiểm tra security groups/NetworkPolicy và rule rộng đang hiệu lực. Nhớ rằng policies có thể cộng dồn các allow flows.

**Bước 3:** đối chiếu `CLIENT LIST`/`INFO clients` bằng quyền quan sát để xác định nhóm connections bất thường; tránh công bố raw metadata.

**Bước 4:** kiểm tra ACL users và phân quyền key/command. Nếu tất cả apps dùng chung `default`, ưu tiên kế hoạch tách identity.

**Bước 5:** giảm ingress/egress theo service-role, canary để không làm gián đoạn replication/Sentinel/Cluster.

**Bước 6:** xoay secrets khi cần, xác minh các clients hợp lệ reconnect đúng.

**Bước 7:** thử negative/positive connectivity từ đúng namespace/subnet.

**Bước 8:** đưa rule drift vào kiểm thử tự động/infra-as-code; xem xét admission policy ngăn mở wildcard ingress.

Không chỉ thay `bind` nếu root cause là security group quá rộng hoặc client đã có credential quyền cao.

## 31. Runbook: Redis Cluster/Sentinel có HA nhưng application timeout

**Triệu chứng:** Redis nodes còn sống, Sentinel báo quorum hoặc Cluster báo có slots, nhưng Java requests vẫn lỗi.

1. Kiểm tra Java đang dùng **Cluster-aware/Sentinel-aware** client phù hợp.
2. Xác định địa chỉ/ports được Redis/Sentinel quảng bá; chúng có nằm trong network allowlist không?
3. Kiểm tra TLS certificates và xác thực trên data/peer links.
4. Kiểm tra app→mọi relevant primaries, app→Sentinel endpoints, Redis peers→bus và Sentinel→Redis data paths.
5. Quan sát `ROLE`, `INFO replication`, `CLUSTER SHARDS` hoặc `SENTINEL GET-MASTER-ADDR-BY-NAME` theo mode.
6. Đối chiếu errors `MOVED`, `ASK`, `READONLY`, `NOAUTH`, `NOPERM` với log Java.
7. Xác minh client topology refresh/reconnect và retry policy; idempotency cho outcome UNKNOWN.
8. Đo lại API readiness và failover recovery, không chỉ `PING` từng node.

**Không mở toàn bộ firewall/egress** để “làm Redis Cluster chạy được”. Sửa đúng các luồng có trong topology.

## 32. Checklist trước production

| Kiểm soát | Câu hỏi xác minh | Bằng chứng cần có |
| --- | --- | --- |
| Asset inventory | Redis lưu những loại dữ liệu gì, độ nhạy và source of truth? | Data classification và owners |
| Endpoint inventory | Có public Redis listener/port forwarding không? | Listener/route/SG audit |
| Network least privilege | App nào thật sự cần Redis? | Allowlist theo service/namespace |
| Ingress test | Nguồn không được phép có bị chặn? | Negative tests có timestamp |
| Egress test | Client có chỉ tới nodes/ports được phép? | Policy và topology tests |
| Redis Cluster | Bus chỉ mở giữa nodes? | Flow map, peer connectivity |
| Sentinel | Sentinel peers/client discovery an toàn? | Quorum + auth/TLS/route test |
| Replication | Primary/replicas xác thực và kết nối an toàn? | Replication link và cert test |
| Redis ACL | App users được quyền nhỏ nhất? | ACL review, denied-command tests |
| TLS/mTLS | Peer identity được xác minh? | Valid/invalid cert tests |
| Secrets | Không có credentials trong repo/log/image? | Secret scan và rotation plan |
| Java authorization | Tenant/operation ownership được kiểm tra? | Authz tests |
| Scripts/functions | Không cấp execution tùy ý? | Allowlist/code review |
| Memory/DoS | Có capacity/rate/buffer limits hợp lý? | Load test và alert |
| Persistence | RDB/AOF/backups được bảo vệ? | At-rest/restore policy |
| Observability | Có audit/metrics đủ mà không lộ PII? | Alert/runbook và access review |
| HA/readiness | Failover vẫn hoạt động khi policy được áp? | Staging failover evidence |
| Incident response | Ai cô lập Redis, rotate keys, restore? | Escalation và rollback playbook |

### 32.1. Trạng thái PASS phải có điều kiện

Một bảng checklist toàn dấu tick không có ý nghĩa nếu không có **phép thử âm** và bằng chứng ngày giờ/môi trường. Ví dụ policy “chặn app không liên quan” chỉ PASS khi một nguồn thực sự không được phép thử kết nối và thất bại vì đúng boundary đã thiết kế, trong khi nguồn hợp lệ vẫn hoạt động.

## 33. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Redis là cache nên không cần threat model.” | Cache vẫn có thể chứa PII, session và ảnh hưởng availability |
| “Private IP nghĩa là mọi service nội bộ đều đáng tin.” | Cần phân tách trust domains và service identity |
| “Chỉ cần đổi port 6379 là an toàn.” | Port khác không thay firewall/ACL/TLS |
| “protected-mode thay cho firewall và authentication.” | Chỉ là lưới bảo vệ một số trạng thái cấu hình |
| “bind 0.0.0.0 là yêu cầu bắt buộc để chạy Redis.” | Chỉ bind interface thực sự cần, có kiểm soát |
| “Có password rồi có thể mở Redis public.” | Vẫn có brute-force, credential leak, DoS và authz risk |
| “TLS bảo đảm client không thể xóa key.” | TLS bảo vệ transport, ACL mới giới hạn Redis commands |
| “mTLS tự cho phép quyền theo tenant.” | TLS peer identity không hiểu HTTP tenant authorization |
| “Một ACL user +@all dùng chung dễ quản lý nên tốt.” | Tăng blast radius khi một service bị compromise |
| “ACL ~cache:* đủ bảo vệ tất cả tenants.” | App vẫn phải kiểm tra owner/tenant |
| “NetworkPolicy ingress tự bảo vệ mọi egress.” | Egress và DNS/peer flows là bài toán riêng |
| “Một NetworkPolicy mới override mọi allow cũ.” | Các policy cho phép có thể có hiệu lực hợp cộng |
| “Kubernetes NetworkPolicy luôn có hiệu lực ở mọi cluster.” | Phụ thuộc CNI và phạm vi triển khai |
| “Chỉ chặn data port 6379 là đủ.” | Còn Sentinel, Cluster bus, replication và backup |
| “Cluster bus là port Java client phải truy cập.” | Dành cho Redis Cluster peers |
| “Java chỉ cần tới seed node của Redis Cluster.” | Redirect có thể yêu cầu tới owners khác |
| “Sentinel leader là Redis primary.” | Sentinel là control plane, Redis replica được promote |
| “Quorum Sentinel chứng minh đường Java tới new primary ổn.” | Java còn cần đúng route, TLS, ACL và reconnect |
| “Mã hóa Redis network làm RDB/AOF được mã hóa.” | At-rest phải được bảo vệ riêng |
| “Replica là bản backup bất biến.” | Replication phản ánh write/delete/eviction, không thay backup |
| “ACL LOG trống chứng minh chưa từng có truy cập trái phép.” | Chỉ một nguồn telemetry giới hạn |
| “MONITOR luôn an toàn cho production security audit.” | Có overhead và có thể lộ payload |
| “PING thành công chứng minh ứng dụng có quyền ghi.” | PONG chỉ là một tín hiệu connectivity |
| “Redis timeout nghĩa ghi chưa xảy ra.” | Write outcome có thể UNKNOWN |
| “maxmemory chặn mọi DoS gây tăng RSS.” | Output buffers, fork/COW và RAM host vẫn có giới hạn |
| “Có TTL thì rate-limit key luôn tồn tại tới hết TTL.” | Eviction có thể xóa sớm dưới một số policy |
| “Chuyển mọi key về một hash tag giúp vừa scale vừa an toàn.” | Tạo hot slot, không tạo authz |
| “Client name là định danh bảo mật.” | CLIENT SETNAME không thay ACL/TLS/identity |
| “Nghi bị lộ Redis thì FLUSHALL là bước đầu.” | Phải cô lập đường truy cập, bảo toàn bằng chứng và đối soát |

## 34. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Trong Redis, tài sản nào cần bảo vệ ngoài String/Hash values?
2. Cache có thể rebuild có cần kiểm soát confidentiality và integrity không? Vì sao?
3. Phân biệt network trust boundary, TLS peer authentication, Redis ACL và Java authorization.
4. Với STRIDE, nêu một ví dụ cho Spoofing, Tampering, Information disclosure và Denial of service trong Redis.
5. Vì sao browser hoặc mobile app không nên kết nối trực tiếp Redis data port?
6. Những port thường gặp của Redis data, Sentinel và Redis Cluster bus là gì? Tại sao không được coi chúng là hằng số?
7. Lệnh `bind` giúp gì? Nó có tự phân biệt hai Java services cùng subnet không?
8. `protected-mode` là gì, và vì sao không được coi đó là firewall?
9. Một Redis có private IP trong VPC đã an toàn tuyệt đối trước service bị compromise chưa?
10. Vì sao rule allow `0.0.0.0/0` hoặc `::/0` là rủi ro khi áp dụng vào Redis?
11. Một system đã chặn IPv4 public nhưng vẫn bind IPv6 `::`: cần kiểm tra gì thêm?
12. Vì sao đổi port mặc định Redis không thay thế network allowlist?
13. Đưa ra allowlist cần thiết cho một Java cache service chỉ đọc.
14. Với Redis Sentinel, những đường kết nối nào giữa Sentinel peers, Redis data nodes và Java client phải cho phép?
15. Quorum/majority của Sentinel có thay thế authentication không?
16. Trong Redis Cluster, vì sao Java cần tới nhiều primary nhưng không cần truy cập Cluster bus?
17. Nếu Redis Cluster trả `MOVED` tới node B và Java chỉ được egress tới seed A, vì sao request thất bại?
18. Phân biệt Redis data port, replication connection và Cluster bus port.
19. Kubernetes NetworkPolicy chỉ có ingress có chặn được outbound từ Java pod không? Vì sao?
20. Vì sao policy có `podSelector` cùng namespace chưa đủ khi app chạy namespace khác?
21. CNI không hỗ trợ NetworkPolicy thì manifest YAML hợp lệ có bảo vệ Redis không?
22. Vì sao thêm một policy ingress hạn chế có thể không thu hồi được quyền allow rộng từ một policy khác?
23. Trong Redis ACL, `~cache:*` và `+GET` đóng vai trò riêng ra sao?
24. Tại sao không dùng chung admin ACL user cho cache reader và Stream worker?
25. Hãy kể ít nhất năm commands/nhóm quyền không nên cấp cho Java service thông thường.
26. Nếu Java có ACL pattern `~tenant:*`, Redis có tự kiểm tra JWT tenant claim không?
27. TLS bảo vệ gì? TLS có tự mã hóa file RDB/AOF không?
28. Khi nào cần mTLS và vì sao vẫn cần Redis ACL?
29. Nêu ít nhất năm nguồn có thể làm lộ Redis password trong vận hành Java.
30. Đề xuất quy trình rotate Redis credentials không làm hàng nghìn client reconnect thất bại đồng loạt.
31. Một pod Java bị RCE, nhưng Redis có TLS hợp lệ; attacker còn có thể làm gì nếu ACL cấp `@all`?
32. SSRF liên quan đến Redis thế nào và mạng egress nên giới hạn ra sao?
33. Một service tạo 50.000 Redis connections trong vài phút: những metric nào cần đo trước khi tăng `maxclients`?
34. Redis `allkeys-lru` có thể gây vấn đề gì cho idempotency markers và rate limits?
35. Vì sao `maxmemory` không bảo đảm Redis RSS không bao giờ vượt giới hạn container?
36. Tại sao Redis Pub/Sub không thay thế audit log có replay?
37. Một `XTRIM` ngoài ý muốn có thể ảnh hưởng tính đúng của Stream consumers như thế nào?
38. Vì sao cấp `EVAL` tùy ý có thể làm tăng bề mặt tấn công hiệu năng?
39. Nếu RDB snapshot bị đặt trong bucket public, việc Redis TCP port private có ngăn data disclosure không?
40. Redis `ACL LOG` trống có chứng minh chưa từng có hành vi nguy hiểm không?
41. Thiết kế một kiểm thử âm từ pod không được phép và kiểm thử dương từ Java app được phép cho Redis TLS listener.
42. Vì sao một `PING` qua admin account không chứng minh ACL của app service đúng?
43. Thiết kế runbook Redis bị mở public listener nhưng chưa có dấu hiệu dữ liệu bị thay đổi.
44. Thiết kế runbook khi Kubernetes NetworkPolicy chặn replication/Cluster sau một lần rollout.
45. Một Redis Cluster có ba primary ở các zone khác nhau: bạn sẽ xác minh đường client, bus, replication và TLS thế nào?
46. Hãy thiết kế threat model cho Redis lưu đồng thời session đăng nhập, cache sản phẩm và rate limiter. Có nên tách deployments không?
47. Nêu cách thu thập bằng chứng điều tra mà không log secrets hoặc toàn bộ `CLIENT LIST`.
48. Tại sao failover thành công không đồng nghĩa mọi write đã có durability mạnh?
49. Đưa ra các nguyên tắc chống command abuse mà không cần ngắt mọi kết nối Redis.
50. Hãy lập checklist triển khai trước production gồm kiểm soát mạng, TLS, ACL, secret rotation, backup và phép thử âm.

**Ghi nhớ:** Bảo vệ Redis bắt đầu từ **mô hình đe dọa**: phân loại dữ liệu/tài sản, xác định tác nhân và ranh giới tin cậy, rồi lập allowlist cho **đúng các luồng Redis data, replication, Redis Cluster bus, Sentinel và vận hành**. `bind` và `protected-mode` chỉ là những lớp trong cấu hình server; chúng không thay **firewall/NetworkPolicy, TLS/mTLS, Redis ACL và authorization của Java**. Không mở Redis trực tiếp ra Internet, không dùng chung ACL quyền quản trị cho mọi service, không coi private subnet là hoàn toàn tin cậy. Bảo vệ cả backups, secrets, logs và scripts; quan sát access denials, connection churn, buffers, topology và latency. Kiểm thử cả **luồng phải được phép lẫn luồng phải bị từ chối**, bảo đảm failover/replication vẫn hoạt động sau khi siết policy. Khi có sự cố, **cô lập có kiểm soát, bảo toàn bằng chứng, xoay secret và đối soát dữ liệu** thay vì phá hủy dataset. Redis an toàn cần **defense in depth và quy trình vận hành liên tục**, không phải một tham số duy nhất.
