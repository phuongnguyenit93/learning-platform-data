# Protected mode, bind và tường lửa trong Redis

Redis được sử dụng rộng rãi làm cache, kho dữ liệu khóa–giá trị, bộ đếm, hàng đợi Redis Streams và thành phần hỗ trợ phiên đăng nhập trong các ứng dụng Java. Redis có độ trễ thấp, nhưng chính đặc điểm đó cũng làm một Redis mở sai cổng mạng trở thành mục tiêu dễ bị truy cập trái phép: người lạ có thể thử đọc dữ liệu, xóa key hoặc thay đổi trạng thái dịch vụ nếu không có các lớp kiểm soát thích hợp.

Một lỗi cấu hình thường gặp là nhìn thấy `protected-mode yes` rồi kết luận Redis “đã an toàn”, trong khi tiến trình thực tế đang lắng nghe trên mọi interface và được Docker/Kubernetes hoặc firewall công bố rộng hơn dự kiến. Lỗi ngược lại là bật `bind 127.0.0.1` trên một Redis cần phục vụ ứng dụng ở máy khác, khiến client Java nhận `Connection refused`; người vận hành vội tắt protected mode mà không giải quyết đúng bài toán mạng.

Bài này thuộc chương **Bảo mật** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Trong lộ trình tìm hiểu String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, Java client và chẩn đoán hiệu năng, chúng ta sẽ tập trung vào ba cơ chế nền tảng:

- **Protected mode:** cơ chế phòng vệ mặc định của Redis trong một số tình huống cấu hình thiếu kiểm soát.
- **`bind`:** chỉ định những địa chỉ IP/interface mà Redis lắng nghe.
- **Tường lửa và chính sách mạng:** quyết định nguồn nào có thể đi tới cổng Redis qua đường mạng thực tế.

Mục tiêu là giải thích chính xác **mỗi lớp bảo vệ điều gì, không bảo vệ điều gì**, thiết kế cấu hình theo topology, tự kiểm chứng từ đúng góc nhìn client, phân biệt lỗi connectivity với authentication/TLS và thực hành trên Docker network cô lập.

**Nguyên tắc xuyên suốt:** không công khai Redis trực tiếp lên Internet. Dùng **phòng vệ nhiều lớp**: mạng riêng + firewall/allowlist + bind thích hợp + Redis ACL với quyền tối thiểu + TLS khi cần bảo vệ dữ liệu trên đường truyền + giám sát và vận hành có kiểm soát.

## 1. Vì sao Redis cần được bảo vệ ngay từ lớp mạng?

Một Redis dùng cho nền tảng học tập có thể chứa:

- Cache hồ sơ khóa học, cấu hình hoặc dữ liệu cá nhân.
- Session, trạng thái đăng nhập và khóa thu hồi token.
- Counter lượt xem, trạng thái hàng chờ và dữ liệu công việc chưa hoàn tất.
- Lua script/Redis Functions được phép thực hiện nhiều thao tác cập nhật.
- Metadata replication, Sentinel hoặc Redis Cluster liên quan hạ tầng.

Nếu client không có quyền truy cập nhưng vẫn **kết nối được tới cổng Redis**, kẻ tấn công đã có một điểm tương tác với dịch vụ. Nếu lớp xác thực/phân quyền cấu hình yếu hoặc bỏ trống, rủi ro tăng đáng kể.

Một phân tích tối thiểu:

| Tài sản | Điều cần bảo vệ | Hậu quả khi lộ/sai quyền |
| --- | --- | --- |
| Key/value cache | Tính bí mật và toàn vẹn phù hợp | Rò dữ liệu, sửa dữ liệu sai |
| Session/token metadata | Quyền truy cập và vòng đời | Chiếm phiên, bypass kiểm soát nghiệp vụ |
| Streams/queue | Tính toàn vẹn và sẵn sàng | Mất/nhân đôi công việc, gián đoạn xử lý |
| Redis primary | Khả năng phục vụ ghi | Thay đổi dữ liệu, xóa key, downtime |
| Replica/Sentinel/Cluster | Topology và cơ chế failover | Mất sẵn sàng, kết nối nhầm node |
| ACL/TLS secrets | Thông tin xác thực | Truy cập trái phép kéo dài |

**Bảo mật Redis không chỉ là đặt password.** Cần ngăn các đường kết nối không cần thiết *trước khi* client đến bước gửi lệnh hoặc xác thực.

## 2. Ba lớp không thay thế cho nhau

```mermaid
flowchart LR
    A["Java client / nguồn kết nối"] --> B{"Firewall, security group, NetworkPolicy"}
    B -->|"Cho phép đường mạng"| C{"Redis có lắng nghe IP:port bằng bind?"}
    B -->|"Chặn"| X["Timeout / network denied"]
    C -->|"Có"| D{"Protected mode / TLS / ACL"}
    C -->|"Không"| Y["Không có listener phù hợp"]
    D -->|"Hợp lệ"| E["Redis command"]
    D -->|"Từ chối"| Z["DENIED / NOAUTH / WRONGPASS / TLS error"]
```

| Lớp | Nơi áp dụng | Câu hỏi được giải quyết | Không giải quyết |
| --- | --- | --- | --- |
| **Firewall/SG/NetworkPolicy** | Host, cloud, container/orchestrator, router | Nguồn nào được đến Redis? | Redis ACL có cho phép lệnh gì |
| **`bind`** | Redis process | Redis lắng nghe địa chỉ nội bộ nào? | Có xác thực client hoặc mã hóa dữ liệu không |
| **Protected mode** | Redis server | Có từ chối kết nối không an toàn ở một số cấu hình mặc định không? | Thay thế firewall, TLS hay ACL đầy đủ |
| **ACL** | Redis command/identity layer | Ai được chạy lệnh nào, với key/channel nào? | Ngăn packet từ mạng không tin cậy tới listener |
| **TLS** | Kênh truyền | Mã hóa và xác minh kênh truyền theo cấu hình | Chọn subnet nào được phép kết nối |

Mỗi lớp có một ranh giới trách nhiệm. Nếu firewall đã chặn đường vào, Redis không cần xử lý request từ nguồn đó; nếu mạng cho kết nối, ACL và TLS trở thành những lớp kiểm tra tiếp theo.

## 3. Protected mode hoạt động thế nào?

Redis có tùy chọn cấu hình:

```conf
protected-mode yes
```

**Protected mode không phải một firewall tổng quát.** Trên các phiên bản Redis OSS thông dụng, khi protected mode bật, Redis được chạy theo một kiểu cấu hình **không khai báo địa chỉ `bind` cụ thể** và **default user không yêu cầu mật khẩu**, Redis có cơ chế từ chối những connection không thuộc địa chỉ loopback. Đây là lớp cảnh báo/phòng vệ dành cho trường hợp người vận hành khởi động Redis thiếu cấu hình an toàn.

**Chi tiết kích hoạt phụ thuộc phiên bản và cấu hình xác thực/ACL.** Không suy ra toàn bộ hành vi chỉ từ một dòng `protected-mode yes`; cần kiểm tra tài liệu Redis của phiên bản triển khai, các địa chỉ được bind, trạng thái default user, ACL và thử từ đúng mạng client.

### Điểm dễ hiểu sai nhất

Một cấu hình:

```conf
protected-mode yes
bind 0.0.0.0
```

**không có nghĩa** Redis chỉ cho phép client từ localhost. `bind 0.0.0.0` là khai báo rõ Redis lắng nghe mọi địa chỉ IPv4 của container/host; không được coi protected mode là bộ lọc truy cập theo IP khi người quản trị đã chỉ định lắng nghe như vậy. Cần **firewall, ACL, TLS và phạm vi mạng** để bảo vệ listener.

Nếu thêm:

```conf
protected-mode no
```

thì bạn chủ động tắt một lớp phòng vệ. **Không làm vậy chỉ để sửa lỗi kết nối Java**, đặc biệt khi Redis có thể bị truy cập từ mạng không tin cậy.

### Tại sao protected mode không đủ?

- Không thay thế danh sách IP nguồn được phép.
- Không thay thế user/password/ACL để kiểm soát command.
- Không mã hóa lưu lượng hay đảm bảo client kết nối đúng server.
- Không biết môi trường Docker/Kubernetes/cloud có publish cổng ra đâu.
- Không thay thế việc giám sát phiên bản, patch, logging và backup.

**Cách vận hành đúng:** để `protected-mode yes` theo chính sách phù hợp, đồng thời khai báo listener và kiểm soát mạng/xác thực một cách **chủ đích**.

## 4. bind: Redis lắng nghe trên IP/interface nào?

`bind` kiểm soát địa chỉ **đích cục bộ** mà Redis mở socket lắng nghe:

```conf
bind 127.0.0.1
```

Nghĩa là Redis nghe trên IPv4 loopback của **chính host/container chạy Redis**. Một ứng dụng Java chạy ở máy khác không thể truy cập bằng cách dùng IP private của host nếu Redis chỉ bind loopback.

Các mẫu cấu hình:

| `bind` | Ý nghĩa thực hành | Đánh giá |
| --- | --- | --- |
| `bind 127.0.0.1` | Chỉ lắng nghe IPv4 loopback | Phù hợp Redis và client cùng network namespace |
| `bind 127.0.0.1 ::1` | Lắng nghe IPv4 và IPv6 loopback nếu host hỗ trợ | Phù hợp local-only; kiểm tra IPv6 |
| `bind 127.0.0.1 10.10.1.20` | Lắng nghe loopback và một IPv4 private có mặt trên máy | Phù hợp server private network có kiểm soát |
| `bind 10.10.1.20` | Chỉ lắng nghe IP private đó | Cần bảo đảm địa chỉ tồn tại khi khởi động |
| `bind 0.0.0.0` | Lắng nghe mọi địa chỉ **IPv4** khả dụng | Chỉ dùng khi có network firewall/ACL/TLS phù hợp |
| `bind ::` | Lắng nghe wildcard IPv6 nếu được cấu hình/hỗ trợ | Cần đánh giá cả khả năng truy cập IPv6 |

**`0.0.0.0` không phải địa chỉ để Java client kết nối.** Nó là wildcard phía listener. Java phải dùng một địa chỉ thực hoặc tên DNS có thể route được, ví dụ `redis-cache.internal:6379`.

### Một IP trên host khác không thể bind tùy ý

Nếu host Redis không sở hữu `10.10.1.20`, Redis có thể không mở được listener theo cấu hình này. Kiểm tra địa chỉ thực trên host/network namespace; Docker container thường **không** có IP của Docker host bên trong container.

### Một lưu ý về thay đổi cấu hình

`bind` là cấu hình listener; cần lập kế hoạch restart/redeploy theo cách Redis và platform hỗ trợ. **Đừng cho rằng chạy `CONFIG SET bind ...` trên production sẽ luôn được chấp nhận hoặc đảm bảo đổi listener ngay**. Đọc cấu hình startup, trạng thái socket thực tế và kiểm chứng từ client sau thay đổi.

## 5. Loopback là loopback của ai?

Đây là nguồn gây nhầm lẫn nhiều nhất trong Docker/Kubernetes:

```text
Host máy A:
  127.0.0.1 -> Host A

Redis container:
  127.0.0.1 -> chính Redis container

Java container:
  127.0.0.1 -> chính Java container

Pod Kubernetes:
  các container cùng Pod thường chia sẻ network namespace;
  127.0.0.1 trong cùng Pod có thể tới nhau.
```

Nếu Redis và Java nằm ở **hai container khác nhau** trên Docker bridge network, Java dùng `127.0.0.1:6379` sẽ trỏ về **Java container**, không phải Redis container.

Nếu Redis trong container chỉ `bind 127.0.0.1`, một container ngang hàng kết nối tới IP/hostname container Redis có thể bị từ chối do Redis không nghe trên IP đó. **Publish `-p 6379:6379` không tự thay đổi địa chỉ Redis đang bind bên trong container.**

### Tự kiểm tra bằng hai hướng

1. **Bên trong Redis container:** dùng `redis-cli -h 127.0.0.1 -p 6379 PING`.
2. **Từ chính network namespace của Java:** thử DNS, TCP/TLS và Redis AUTH theo policy.

Một lần `PING` thành công từ `docker exec` **không chứng minh** Java container hoặc VM khác kết nối được.

## 6. Tường lửa: lọc nguồn truy cập vào đúng cổng Redis

Redis mặc định thường dùng TCP **6379**, nhưng port có thể được thay bằng cấu hình hoặc TLS. Với host/cloud, chính sách mạng nên có nguyên tắc:

1. **Deny inbound theo mặc định** đối với Redis từ những nguồn không được tin cậy.
2. Chỉ cho phép **subnet/host/service identity** thật sự phải giao tiếp với Redis.
3. Chỉ mở **port và protocol** cần thiết.
4. Không mở Redis cho `0.0.0.0/0` hoặc `::/0` chỉ để “test cho nhanh”.
5. Kiểm tra cả firewall host, security group/cloud firewall, routing, Docker port publishing, IPv4/IPv6 và NetworkPolicy nếu có.
6. Có quy trình ghi nhận và rà soát các ngoại lệ truy cập.

### Ví dụ policy

| Nguồn | Đích | Port | Quyết định |
| --- | --- | --- | --- |
| Java backend private subnet | Redis primary/private IP | TCP 6379 hoặc TLS port | **Allow** có điều kiện |
| Redis replica được đăng ký | Redis primary | Cổng replication/Redis thích hợp | **Allow** |
| Sentinel được triển khai | Redis data node và Sentinel peer | TCP 6379/26379 theo topology | **Allow** có điều kiện |
| Người dùng Internet | Redis private endpoint | Bất kỳ Redis port | **Deny** |
| Máy quản trị qua VPN/bastion | Redis management endpoint | Theo quy trình vận hành | **Allow** ngắn hạn/giới hạn |

**Không phải cứ “private IP” là an toàn.** Một subnet private có thể chứa nhiều workload không được quyền đọc/ghi Redis. Hãy hạn chế theo service identity, source security group hoặc IP/subnet nhỏ nhất phù hợp.

## 7. Ví dụ firewall Linux: hiểu trước khi áp dụng

Trên host Linux có UFW, để **chỉ cho** một subnet ứng dụng đến port Redis (ví dụ minh họa `10.20.10.0/24`):

```bash
sudo ufw status verbose
sudo ufw allow from 10.20.10.0/24 to any port 6379 proto tcp
sudo ufw status numbered
```

**Đây là lệnh thay đổi firewall — không chạy chỉ để đọc bài trên production.** Nó tạo một allow rule; **không tự thiết lập default deny hoặc xóa các allow rule rộng đang tồn tại**. Nếu trước đó firewall đã cho phép mọi nơi truy cập 6379, thêm rule hẹp **không giải quyết** lỗ hổng đó.

Một thiết kế production cần kiểm tra:

- Default inbound policy và các rule ưu tiên/trùng lặp.
- SSH/VPN/bastion: tránh tự khóa quyền quản trị khi bật/đổi firewall.
- Cổng SSH, health check, replication và monitoring cần thiết.
- IPv6 rules tương ứng, không chỉ IPv4.
- Firewall của cloud và thứ tự xử lý packet qua container bridge.
- Cửa sổ thay đổi, rollback plan, đối chiếu bằng thử nghiệm từ nguồn được phép lẫn bị chặn.

Không tự áp lệnh `ufw enable` hoặc cấu hình deny-all trên remote host đang phục vụ người dùng nếu chưa có cách đảm bảo phiên quản trị/rollback.

### Cloud firewall / security group

Ví dụ, security group của Redis chỉ cho phép inbound TCP port Redis từ **security group của Java backend**, thay vì một CIDR rất rộng. Với hệ thống có replica, Sentinel hoặc Cluster, thêm rule nội bộ riêng giữa những node tương ứng. Cloud SG không tự thay Redis ACL/TLS.

## 8. Bảo vệ song song IPv4 và IPv6

Chỉ khóa TCP 6379 trên IPv4 **không đủ** nếu host có địa chỉ IPv6 toàn cục và Redis đang nghe trên IPv6 wildcard.

Đo trên host Linux trong môi trường được phép:

```bash
ss -ltnp
```

Nhìn:

```text
127.0.0.1:6379   -> IPv4 loopback
10.10.1.20:6379  -> IPv4 private interface
0.0.0.0:6379     -> IPv4 wildcard
[::1]:6379       -> IPv6 loopback
[::]:6379        -> IPv6 wildcard
```

Đây là **hình thức output minh họa**. Trên Linux, cách socket IPv6 tương tác với IPv4-mapped addresses phụ thuộc option/hệ điều hành; cần kiểm tra kết nối thật thay vì chỉ đoán từ `[::]:6379`.

**Hệ quả:** phải xác minh firewall/SG cả IPv4 và IPv6, DNS A/AAAA, interface thực và cách Redis bind.

## 9. ACL: ai được dùng Redis sau khi kết nối?

Ngay cả khi firewall cho phép đúng Java backend, các container hoặc dịch vụ nội bộ vẫn có thể bị chiếm quyền. Redis 6+ có **ACL users** để hạn chế command và key/channel theo ứng dụng.

Một ví dụ cấu hình **dùng để giải thích**:

```conf
# redis.conf, giá trị đường dẫn chỉ là ví dụ
protected-mode yes
bind 127.0.0.1 10.10.1.20
port 6379
aclfile /etc/redis/users.acl
```

Trong ACL file được quản lý bằng secrets mechanism phù hợp:

```text
user default off
user appcache on >REPLACE_WITH_LONG_RANDOM_SECRET ~edu:cache:* +ping +get +mget +set +del
```

**Không triển khai nguyên mẫu mật khẩu `REPLACE_WITH_LONG_RANDOM_SECRET`.** Tạo secret mạnh riêng, lưu ngoài repo, giới hạn quyền đọc file, rotate định kỳ và không log ra telemetry. Cú pháp ACL trên là minh họa một user được giới hạn theo prefix `edu:cache:*` với một số command. Quyền thực tế phải kiểm tra theo command Redis version, kiểu dữ liệu và command path ứng dụng.

### Đừng lạm dụng default user

Nếu mọi service đều dùng tài khoản có toàn quyền, một backend bị xâm nhập có thể ảnh hưởng mọi key và chức năng quản trị Redis. Ưu tiên **user riêng cho từng service/role**, giới hạn:

- Command category hoặc danh sách command thật sự cần.
- Key patterns được phép đọc và ghi (trên Redis ACL hỗ trợ phân biệt selector/pattern phù hợp).
- Pub/Sub channels nếu ứng dụng dùng.
- Quản lý Redis: quyền admin riêng, không nhúng trong application credentials.

Đối với ứng dụng Java chỉ đọc cache, đừng cấp các command thay đổi config, xóa toàn database hoặc quản trị cluster.

### ACL không thay cho tường lửa

ACL bảo vệ sau khi socket/TLS handshake đã đến Redis. Nó **không giảm** tổng số kết nối từ nguồn không tin cậy như một firewall đúng nghĩa. Cũng không tự mã hóa nội dung truyền trên mạng.

## 10. TLS: bảo mật đường truyền

Khi dữ liệu đi qua mạng giữa nhiều máy, cân nhắc **TLS** để bảo vệ tính bí mật và toàn vẹn kênh truyền. Redis OSS hỗ trợ TLS trên những bản/build được cấu hình phù hợp.

Ví dụ tham khảo:

```conf
# Đường dẫn chứng chỉ chỉ là ví dụ, không phải file có sẵn.
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/redis.crt
tls-key-file /etc/redis/tls/redis.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
protected-mode yes
```

`port 0` là cách tắt listener TCP **không TLS** trong cấu hình này; `tls-port` mở listener có TLS khi Redis hỗ trợ và certificate/secret hợp lệ. Tùy topology, replica, Sentinel, Cluster client và cluster bus có thể cần thêm các tùy chọn TLS tương ứng.

**Không dùng `tls-auth-clients yes` nếu chưa có kế hoạch cấp phát chứng chỉ client**, vì client chưa có certificate có thể không kết nối được. Ngược lại, tắt client certificate authentication cũng cần đánh giá yêu cầu bảo mật và phương án ACL.

Ví dụ CLI khi có TLS:

```bash
redis-cli --tls --cacert /path/to/ca.crt -h redis.internal -p 6379 PING
```

Tùy cấu hình mTLS, client còn cần `--cert` và `--key`. Không tắt kiểm tra chứng chỉ chỉ để kết nối được. Bên cạnh TLS, **Redis ACL vẫn cần được thiết kế đúng quyền**.

## 11. Docker: bind trong container khác port publishing ở host

Một Docker network chứa Redis và Java thường có hai tầng:

```mermaid
flowchart LR
    I["Internet / máy bên ngoài"] --> H{"Docker host published ports?"}
    H -->|"Có -p"| D["Container Redis IP:6379"]
    J["Java container cùng network"] --> D
    D --> B{"Redis bind / TLS / ACL"}
    H -->|"Không publish"| X["Không có listener host-published qua đường đó"]
```

### Hai lệnh có nghĩa khác nhau

```bash
# Host publish TCP 6379 trên tất cả interface host: RỦI RO.
docker run -p 6379:6379 ...

# Host publish chỉ trên IPv4 loopback host:
docker run -p 127.0.0.1:6379:6379 ...
```

Đây là **cú pháp minh họa, không phải lệnh Docker hoàn chỉnh**; không dán các dòng có `...` vào terminal. Thứ nhất có thể cho phép truy cập từ các mạng đến được Docker host nếu firewall không chặn. Thứ hai hạn chế điểm publish vào host loopback trong triển khai thông thường, nhưng cần kiểm tra behavior **theo phiên bản Docker và cấu hình networking**: một số phiên bản/cấu hình cũ có những ngoại lệ truy cập cổng publish loopback. **Không coi `127.0.0.1:6379:6379` là sự thay thế tuyệt đối cho firewall.**

### Một nguyên tắc dễ thực hiện

Nếu Java và Redis đều chạy trên **cùng Docker network**, thường **không cần publish Redis ra Docker host**. Java có thể dùng tên service/container Redis và cổng bên trong, nhưng Redis phải bind một địa chỉ có thể nhận kết nối qua network đó, và mạng/ACL phải được kiểm soát.

**Chỉ định `bind 0.0.0.0` trong container không tự tạo host port publishing**, nhưng nó cho phép Redis nghe trên các interface của container. Các container khác trên cùng network có thể là nguồn kết nối; đó là lý do phải giới hạn network membership, auth/TLS và privilege.

## 12. Docker Compose và phân tách network

Một cách phòng vệ là đặt Redis trong **private backend network**, không khai báo `ports` cho service Redis:

```yaml
services:
  redis:
    image: redis:7.4
    command: ["redis-server", "/usr/local/etc/redis/redis.conf"]
    volumes:
      - ./redis.conf:/usr/local/etc/redis/redis.conf:ro
    networks:
      - backend
    # Không có ports: 6379:6379

  application:
    image: your-java-app:example
    networks:
      - backend
      - frontend

networks:
  backend:
    internal: true
  frontend: {}
```

Đây là **sơ đồ Compose minh họa**, không chạy nguyên mẫu khi chưa có `redis.conf`, ứng dụng, secrets và network policy đầy đủ. `internal: true` giới hạn kết nối ra/vào theo semantics của Docker network, nhưng **không phải cơ chế ACL cho từng container ở cùng backend network**.

Vì vậy cần:

1. Không cho các container không tin cậy tham gia backend network.
2. Không publish Redis port nếu không có yêu cầu được phê duyệt.
3. Trong Redis container, chọn `bind` phù hợp với network namespace.
4. Bảo vệ Redis bằng ACL/TLS khi cần, không chỉ dựa vào tên network.
5. Kiểm chứng từ một container **được phép** và một nguồn **không được phép**.

## 13. Kubernetes: Service không phải firewall

Trong Kubernetes, Redis thường đứng sau `Service` kiểu `ClusterIP`. Một Service có địa chỉ nội bộ **không mặc nhiên** giới hạn mọi pod trong cluster; khả năng truy cập còn phụ thuộc CNI và **NetworkPolicy**.

Mẫu policy **chỉ minh họa nguyên tắc**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: redis-allow-backend
  namespace: learning
spec:
  podSelector:
    matchLabels:
      app: redis
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: backend
      ports:
        - protocol: TCP
          port: 6379
```

Trong một namespace có default-deny hoặc các NetworkPolicy tương tác, cần đánh giá **tính hợp của các allow rules**: NetworkPolicy thường bổ sung quyền cho phép, không phải rule deny có thứ tự như một số firewall truyền thống. Một policy khác có thể cho phép nguồn rộng hơn. CNI phải hỗ trợ enforcement thì NetworkPolicy mới có hiệu lực.

### Lưu ý vận hành

- Chọn namespace/podSelector đúng workload; một label trùng rộng có thể mở quyền ngoài ý muốn.
- Nếu client/Redis khác namespace, cấu hình `namespaceSelector`/`podSelector` cẩn thận.
- Replica, Sentinel, monitoring và Cluster bus cần chính sách riêng theo topology.
- Không tạo `Service type: LoadBalancer` hoặc `NodePort` cho Redis nếu chưa có yêu cầu, bảo mật và kiểm thử rõ ràng.
- Redis `bind 127.0.0.1` trong Pod thường **không đáp ứng** kết nối qua ClusterIP của Service từ Pod khác.
- Nếu Redis và Java nằm cùng Pod và thực sự chia sẻ network namespace, loopback có thể phù hợp; đánh giá security boundary và lifecycle của kiểu triển khai này.

## 14. Redis replication, Sentinel và Cluster cần nhiều tuyến mạng hơn

Không phải mọi topology Redis chỉ sử dụng một cổng:

| Thành phần | Tuyến giao tiếp | Cổng phổ biến | Điều phải giới hạn |
| --- | --- | --- | --- |
| Client Java → Redis data node | GET/SET và command | TCP 6379 hoặc TLS port | Chỉ client/role được phép |
| Replica → primary | Replication | Cổng Redis data của primary | Chỉ replica liên quan |
| Sentinel ↔ Redis data | Monitoring, discovery/reconfiguration | Cổng Redis data | Chỉ Sentinel được phép |
| Sentinel ↔ Sentinel | Coordination/HELLO | TCP 26379 mặc định cho Sentinel | Chỉ peer Sentinel và client cần discovery |
| Redis Cluster node ↔ node | Cluster bus/gossip/failover | Thường data port + 10000, ví dụ 16379 | Chỉ node Cluster được phép |
| Client Cluster → primary/replica | Routing đến đúng node | Cổng Redis data từng node | Client phải route được tới advertised endpoint |

**Không mở cluster bus hoặc Sentinel port ra Internet.** Với cluster bus, port thực tế có thể được cấu hình bằng tham số tương ứng; **không mặc định 16379 nếu data port hoặc cluster-port đã đổi**.

### Redis Cluster và địa chỉ advertise

Redis Cluster client có thể nhận `MOVED`/`ASK` và địa chỉ node từ topology. Dù client đầu tiên kết nối được entry node, các IP/port mà Cluster công bố phải **truy cập được từ Java** và được firewall cho phép. Nếu IP advertise là IP container không route được từ ứng dụng, lỗi có thể chỉ xuất hiện khi key rơi vào slot thuộc node khác.

### Sentinel discovery

Java client dùng Sentinel có thể hỏi `SENTINEL GET-MASTER-ADDR-BY-NAME` rồi kết nối tới primary được trả về. ACL/firewall phải cho phép cả **tuyến Java → Sentinel** và **Java → Redis primary thực**. Việc Sentinel trả địa chỉ đúng không bảo đảm socket đến primary được firewall cho qua.

## 15. Java client: xác thực không phải chỉ đặt host và port

Một ví dụ ứng dụng Redis standalone qua Jedis (chỉ biểu diễn kết nối, **không bao gồm secrets cụ thể**):

```java
import redis.clients.jedis.Jedis;

public class RedisConnectivityProbe {
    public static void main(String[] args) {
        // Địa chỉ này phải trỏ đến endpoint Redis được phép truy cập.
        // Ví dụ chỉ dùng khi Redis và JVM ở cùng host/network namespace.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            System.out.println(jedis.ping());
        }
    }
}
```

Ví dụ trên chỉ phù hợp với **Redis loopback trong lab hoặc môi trường đã được phép kết nối**. Production phải dùng cấu hình SDK tương ứng để cung cấp **ACL username/password**, TLS/truststore/certificate, timeout, connection pool và host DNS đã được kiểm chứng. Cú pháp constructors và TLS setup thay đổi theo phiên bản Jedis, Lettuce hoặc Spring Data Redis.

### Cấu hình dạng ý tưởng, không chứa secret

```text
redis.endpoint=redis-cache.internal
redis.port=6379
redis.username=appcache
redis.password=<LOAD_FROM_SECRET_MANAGER>
redis.tls.enabled=true
redis.connect-timeout=...
redis.command-timeout=...
```

Đây là **tên cấu hình minh họa**, không phải keys chuẩn áp dụng cho mọi Java framework. Không hardcode password vào source code, command line, Docker image, application log hoặc repository.

### Những kết quả khác nhau cần phân loại

| Kết quả | Lớp vấn đề thường gặp | Bước điều tra |
| --- | --- | --- |
| `Connection refused` | Redis không nghe IP/port đó, container/service không hoạt động | `bind`, `ss`, service/pod status |
| `Connection timed out` | Đường mạng, firewall drop, route, policy | SG, UFW, NetworkPolicy, route |
| `DENIED Redis is running in protected mode` | Protected mode từ chối nguồn | Cấu hình bind/auth/network; không tắt bừa |
| `NOAUTH Authentication required` | Kết nối tới Redis nhưng chưa xác thực | ACL user/password từ secret manager |
| `WRONGPASS` | Thông tin đăng nhập hoặc user không hợp lệ | ACL/config/rotation, không log secret |
| `NOPERM` | User có auth nhưng không được phép command/key | ACL rule, quyền tối thiểu đúng chức năng |
| TLS handshake/cert error | Sai protocol, CA, cert/SNI/hostname | Cấu hình TLS và trust chain |
| `READONLY` trên write | Ghi vào replica thay vì primary | Sentinel/Cluster routing/role |

**Không dùng cách xử lý “nếu lỗi thì thử lại bằng user admin”** trong ứng dụng. Hãy sửa role, route hoặc ACL theo nguyên tắc quyền tối thiểu.

## 16. Kiểm tra cấu hình Redis đang chạy

Trên Redis được phép quản trị, các lệnh đọc:

```redis
PING
CONFIG GET bind
CONFIG GET protected-mode
CONFIG GET port
CONFIG GET tls-port
ACL WHOAMI
INFO server
INFO clients
INFO replication
```

**Một số CONFIG/ACL command có thể bị ACL hạn chế**; đó là tính năng bảo vệ, không phải dấu hiệu Redis hỏng. Không cấp quyền quản trị cho application user chỉ để dashboard đọc config.

### CONFIG và file config không phải lúc nào cũng giống nhau

`CONFIG GET` cho biết trạng thái runtime mà server hỗ trợ công bố; file `redis.conf` được dùng khi startup có thể khác nếu một số cấu hình đã được sửa lúc chạy hoặc được cung cấp qua command line/entrypoint. Khi chẩn đoán cần xác định:

1. Redis thực sự đọc file config nào khi khởi động?
2. Command line arguments hay environment/config operator có override không?
3. Runtime `CONFIG GET` phản ánh gì?
4. Socket thực đang lắng nghe những interface nào?
5. Network/security group/port publishing cho phép những đường nào?
6. Redis có được restart sau thay đổi file hay không?

**Đừng chỉ đọc mỗi một file `redis.conf` rồi khẳng định hệ thống đang dùng đúng cấu hình ấy.**

## 17. Kiểm chứng từ ba góc nhìn: server, client được phép, nguồn bị chặn

Một quy trình xác minh có bằng chứng:

```mermaid
flowchart TD
    A["Đọc redis.conf + runtime CONFIG GET"] --> B["Xem listener thực trên host/container"]
    B --> C["Thử từ client đúng source network"]
    C --> D{"Được phép kết nối + AUTH/TLS OK?"}
    D -->|"Có"| E["Thử command theo ACL tối thiểu"]
    D -->|"Không"| F["Đối chiếu bind/route/firewall/DNS/TLS"]
    E --> G["Thử từ nguồn không được phép"]
    G --> H{"Nguồn bị chặn?"}
    H -->|"Có"| I["Ghi nhận bằng chứng/pass"]
    H -->|"Không"| J["BLOCKER: bề mặt mạng mở quá rộng"]
```

### Tại server

Trên Linux host, đọc listener:

```bash
ss -ltnp
```

Nếu chạy Docker, xem cấu hình publish **trên đúng container**, và kiểm tra Redis từ network namespace của nó. Nếu dùng Kubernetes, kiểm tra Service endpoint, Pod IP và NetworkPolicy.

### Tại Java client được phép

Xác minh:

- DNS trả endpoint thích hợp.
- TCP/TLS handshake thành công.
- ACL user xác thực thành công.
- Lệnh `PING`/`GET` hoặc command được phép chạy.
- Command **không được phép** thực sự bị `NOPERM` (chỉ trong lab/test account).

### Từ nguồn không được phép

Xác minh kết nối bị chặn/không có route theo chính sách. **Không quét mạng bên thứ ba**, không dùng công cụ tấn công hoặc dò port diện rộng ngoài phạm vi được ủy quyền. Thử đúng IP/port lab hoặc endpoint thuộc hệ thống bạn quản lý và có sự cho phép.

## 18. Lab Docker: Redis chỉ nghe loopback dù cùng Docker network

Lab này minh họa chính xác **`bind` khác firewall/network**. Chỉ dùng **hai loại container lab** trên một Docker network `--internal`, không publish cổng Redis lên host. Không dùng Redis chứa dữ liệu quan trọng.

### Bước A — Tạo network nội bộ của riêng bài

```bash
docker pull redis:7.4
docker network create --internal redis-security-bind-lab-net
```

`--internal` giới hạn kết nối ra/vào theo semantics Docker network; nó **không cấp quyền ACL** giữa các container cùng network. Chỉ sử dụng Docker engine/network riêng cho lab, không gắn thêm workload khác vào network này.

### Bước B — Khởi động Redis chỉ bind loopback

```bash
docker run --name redis-security-loopback-lab --rm \
  --network redis-security-bind-lab-net \
  -d redis:7.4 redis-server \
  --bind 127.0.0.1 --protected-mode yes \
  --appendonly no --save ""

docker exec redis-security-loopback-lab redis-cli -h 127.0.0.1 PING
```

**Dự kiến:** Redis CLI chạy **bên trong chính container Redis** trả `PONG`. Lệnh này **không chứng minh** container khác kết nối được; nó chỉ truy cập listener qua loopback của Redis container.

### Bước C — Thử từ container khác trên cùng network

```bash
docker run --rm --network redis-security-bind-lab-net \
  redis:7.4 redis-cli -h redis-security-loopback-lab -p 6379 PING
```

**Kết quả mong đợi:** kết nối không thành công, thường do không có listener trên IP private của Redis container. Trường hợp DNS/network khác biệt có thể cho thông báo lỗi khác. Mục tiêu là **thử từ góc nhìn client khác**, không kiểm tra nội dung secret.

**Giải thích:** Redis đang `bind 127.0.0.1` **bên trong Redis container**, nên một client container khác không thể đến loopback của container Redis chỉ bằng hostname Docker.

### Bước D — Đọc cấu hình runtime của Redis

```bash
docker exec redis-security-loopback-lab redis-cli CONFIG GET bind
docker exec redis-security-loopback-lab redis-cli CONFIG GET protected-mode
docker exec redis-security-loopback-lab redis-cli CONFIG GET port
docker exec redis-security-loopback-lab redis-cli ACL WHOAMI
```

Kỳ vọng `bind` thể hiện địa chỉ loopback, `protected-mode` là `yes`. **Không suy từ giá trị protected mode rằng đây là nguyên nhân duy nhất của việc client container khác bị chặn**: ở lab này, việc không có listener trên IP container đã đủ giải thích.

### Bước E — Không “sửa” bằng cách tắt protected mode

Lệnh sau **không được thực hiện** trong bài lab:

```text
CONFIG SET protected-mode no
```

Vì Redis vẫn chỉ bind loopback, tắt protected mode **không biến địa chỉ 127.0.0.1 thành listener trên interface Docker**. Đây là một ví dụ vì sao thay đổi sai lớp bảo vệ vừa không sửa nguyên nhân, vừa tạo thói quen vận hành nguy hiểm.

### Bước F — Dọn đúng tài nguyên lab

```bash
docker stop redis-security-loopback-lab
docker network rm redis-security-bind-lab-net
```

Container được tạo với `--rm` và không gắn volume, nên dữ liệu lab bị bỏ khi stop. **Chỉ dừng/xóa đúng container và network do chính bạn tạo**. Không dùng `FLUSHALL`/`FLUSHDB` hoặc thay cấu hình Redis dùng chung.

## 19. Một cấu hình remote Redis an toàn cần đủ điều kiện nào?

Nếu Java backend ở máy khác **cần** kết nối Redis qua private network, cấu hình phải thay đổi có chủ đích:

```conf
# redis.conf: minh họa cấu hình riêng cho mạng private
bind 127.0.0.1 10.20.1.10
protected-mode yes
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/redis.crt
tls-key-file /etc/redis/tls/redis.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
aclfile /etc/redis/users.acl
```

**Đây là mẫu ý tưởng**, không phải cấu hình sẵn sàng triển khai: phải bảo đảm `10.20.1.10` là IP thực của Redis host; TLS build/certificates/CA và mTLS của client đã chuẩn bị; ACL file chứa secret mạnh; firewall chỉ cho những source service cần thiết; application kết nối đúng hostname chứng chỉ. **Không tự thay IP/cổng rồi áp vào production** khi chưa kiểm tra đường quản trị, health checks và failover.

### Một lối suy luận đúng

```text
Yêu cầu: Java từ subnet 10.20.10.0/24 phải kết nối Redis.

Bước 1: Redis có IP private 10.20.1.10 thực không?
Bước 2: bind và TLS listener có sẵn trên IP đó không?
Bước 3: firewall/SG có CHỈ cho source được duyệt tới cổng không?
Bước 4: ACL user của Java chỉ có lệnh/key cần dùng không?
Bước 5: Java có DNS, truststore/client certificate và timeout đúng không?
Bước 6: thử cả nguồn allow và nguồn deny, rồi ghi kết quả.
```

Không dùng `bind 0.0.0.0` + không ACL + mở public port chỉ vì “môi trường dev”. Nếu cần test từ máy cá nhân, chọn VPN/bastion/tunnel có kiểm soát và scope phù hợp.

## 20. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bước xác minh |
| --- | --- | --- |
| `redis-cli` trong container trả PONG nhưng Java container bị refused | Redis chỉ bind loopback bên trong container | `CONFIG GET bind`, listener trên IP container |
| Redis protected mode báo DENIED | Cấu hình không đáp ứng điều kiện bảo vệ mặc định của Redis | Bind/auth/ACL và nguồn kết nối |
| `protected-mode yes` nhưng người ngoài vẫn kết nối được | Bind/network công bố listener, protected mode không phải IP firewall | SG/UFW/Docker publish, ACL/TLS |
| Đã thêm UFW rule hẹp nhưng port vẫn public | Rule allow rộng đã có, Docker/cloud route khác | Toàn bộ policy effective và các lớp firewall |
| Java timeout, Redis không ghi log auth | Packet không tới Redis hoặc bị drop | Route, security group, NetworkPolicy |
| `NOAUTH` hoặc `WRONGPASS` | Sai/missing credentials | Secret manager, ACL config/rotation |
| `NOPERM` cho `GET` | User auth thành công nhưng thiếu quyền | ACL key pattern và command permission |
| TLS handshake fail | Client plain TCP vào TLS port hoặc CA/cert mismatch | TLS port, truststore, mTLS |
| Java kết nối được node A nhưng Redis Cluster redirect lỗi | Node advertise IP không route, thiếu port/data-node firewall | `CLUSTER SHARDS`, `MOVED`/`ASK`, network |
| Sentinel trả primary nhưng Java không ghi được | Java không route được data endpoint hoặc primary đổi | Sentinel discovery, ACL/TLS, role |
| Bind tới IP private làm Redis không start | Host/container không sở hữu IP đó | Interface/IP trong network namespace |
| Host có IPv6 public, policy chỉ chặn IPv4 | Listener IPv6 và firewall v6 chưa kiểm tra | `ss`, IPv6 SG/UFW, DNS AAAA |
| Docker `-p 127.0.0.1` nhưng tool bên ngoài vẫn truy cập | Engine/networking/version hoặc route khác | Kiểm tra Docker version, firewall và test từ nguồn ngoài |
| NetworkPolicy không có tác dụng | CNI không thực thi hoặc policy khác allow rộng | CNI, policy effective, label selector |
| Redis bị OOM/đứt kết nối dù ACL đúng | Quyền truy cập không giải quyết capacity/DoS | RAM, maxmemory, clients, rate limit |

**Đừng gom mọi lỗi thành “Redis firewall”.** Kết nối bị từ chối ở TCP, lỗi TLS, thiếu xác thực, thiếu ACL permission và lệnh `READONLY` là các vấn đề ở những lớp khác nhau.

## 21. Quan sát vận hành và phát hiện bề mặt mạng ngoài ý muốn

Một dashboard bảo mật Redis nên theo dõi **cấu hình lắng nghe và khả năng kết nối**, không chỉ metric lưu lượng:

| Tín hiệu | Nguồn | Hành động khi bất thường |
| --- | --- | --- |
| Listener IP/port thay đổi | OS `ss`, config management | So sánh allowlist, change log |
| Docker published ports mới | Container/orchestration config | Xác định ai phê duyệt |
| Cloud SG mở rộng | Audit log/IaC drift | Review source CIDR/SG |
| Kubernetes Service/NetworkPolicy drift | IaC, K8s audit | Kiểm tra từ pod allow/deny |
| ACL auth failures | Redis logs/metrics phù hợp | Điều tra credential misuse |
| `connected_clients` tăng bất thường | `INFO clients` | Kiểm tra nguồn, pool và abuse |
| Network input/output bất thường | `INFO stats` và OS | Xác định client và command mix |
| TLS errors/cert sắp hết hạn | Logs, cert monitor | Rotate cert theo kế hoạch |
| Sentinel/Cluster route lỗi | Client logs, topology | Xác minh advertised IP và firewall |

Tùy phiên bản Redis, có thể dùng một số quan sát liên quan ACL như `ACL LOG` để điều tra lỗi xác thực/phân quyền, nhưng **đây là command quản trị nhạy cảm**; phân quyền, retention và việc xem log phải phù hợp chính sách.

### Gắn nhãn nguồn bằng chứng

Ví dụ:

```text
timestamp, environment, redis-node-id, role, listener-ip,
port, source-service, expected-policy, observed-result
```

Không log mật khẩu, private key, token hoặc raw payload Redis trong công cụ giám sát không được bảo vệ.

## 22. Runbook khi phát hiện Redis có thể truy cập ngoài ý muốn

Khi thấy Redis listener hoặc host port mở rộng ngoài dự kiến:

1. **Xác nhận phạm vi:** endpoint nào, IP IPv4/IPv6 nào, port nào và môi trường nào.
2. **Không tự thực hiện truy vấn xóa/ghi thử trên production.** Dùng phép kiểm tra kết nối/read-only có quyền và bằng chứng mạng.
3. **Giới hạn đường vào tại lớp mạng** theo incident/change procedure, tránh làm mất tuyến quản trị/replication hợp lệ.
4. **Kiểm tra ACL/TLS:** có user không password, quyền quá rộng hoặc certificate không hợp lệ không.
5. **Xem lịch sử thay đổi:** Docker publish, Compose, Kubernetes Service, Security Group, IaC diff, startup args.
6. **Điều tra dấu hiệu truy cập trái phép** trong log/ACL log/network telemetry, bảo quản bằng chứng.
7. **Rotate credentials** và khóa quyền khi xác định secret có thể đã lộ, theo quy trình không gây outage ngoài ý muốn.
8. **Xác minh lại từ nguồn allow và deny**, gồm IPv4/IPv6 và client Java thật.
9. **Khôi phục giám sát, backup và kiểm tra dữ liệu** nếu có bằng chứng integrity bị ảnh hưởng.
10. **Ghi hậu kiểm**: nguyên nhân, ranh giới trách nhiệm, test hồi quy để ngăn lỗi lặp lại.

Nếu Redis chứa dữ liệu quan trọng, một lần exposure không thể được “sửa xong” chỉ bằng cách đóng port. Cần đánh giá dấu hiệu đọc/ghi trái phép, trạng thái dữ liệu, credentials và khả năng phục hồi.

## 23. Checklist cấu hình bảo mật trước production

1. **Không có Redis port public** trừ khi có ngoại lệ cực kỳ cụ thể, được thiết kế bảo mật và phê duyệt.
2. Kiểm tra `bind` theo **địa chỉ thuộc host/container thực**, không dựa vào hostname ở một namespace khác.
3. Giữ `protected-mode yes` theo baseline và hiểu điều kiện kích hoạt, **không dựa vào nó thay firewall**.
4. Firewall/SG chỉ allow những nguồn cần thiết; kiểm tra cả IPv4, IPv6 và các rule hiệu lực.
5. Redis ACL user riêng theo service, **default user** bị hạn chế/tắt phù hợp, quyền command/key tối thiểu.
6. Secrets sinh ngẫu nhiên, lưu trong secret manager/file được bảo vệ, rotate; không hardcode trong repo.
7. TLS và kiểm tra certificate/hostname khi threat model yêu cầu; mTLS theo chính sách.
8. Docker Redis service không dùng `ports` nếu không cần host publish; phân tách networks.
9. Kubernetes dùng Service/NetworkPolicy/IaC phù hợp, xác minh CNI và policy effective.
10. Khi dùng replication, Sentinel hoặc Cluster, mở **chính xác** các đường nội bộ cần cho topology.
11. Node address Redis Cluster/Sentinel công bố **route được từ Java**, không công khai ngoài ranh giới đã duyệt.
12. Thử connectivity từ client hợp lệ và client bị chặn; một lần PONG nội bộ không đủ.
13. Kiểm tra `NOAUTH`/`NOPERM`/TLS lỗi riêng, không chữa bằng tắt security controls.
14. Dùng Redis/OS logs, metrics, audit và alert để phát hiện policy drift và truy cập bất thường.
15. Có phương án rollback khi đổi firewall để không tự cắt đường quản trị/replication.
16. Không sử dụng Redis làm nơi lưu secret không cần thiết; áp dụng phân loại dữ liệu, TTL và encryption phù hợp.
17. Có backup/restore, patching, kiểm thử dependency và incident response; firewall không thay các cơ chế này.

## 24. Câu hỏi tự kiểm tra

1. Redis protected mode khác một network firewall ở điểm nào?
2. Vì sao `protected-mode yes` không đủ khi Redis đã được cấu hình lắng nghe trên mọi IPv4 interface?
3. `bind 127.0.0.1` có nghĩa gì khi Redis chạy trong Docker container khác Java container?
4. Vì sao Docker `-p 6379:6379` không tự làm Redis đang bind loopback nghe trên interface container?
5. `0.0.0.0` có phải địa chỉ IP để client Java kết nối không?
6. Khi `bind 10.20.1.10` mà Redis không start, cần kiểm tra điều kiện nào?
7. Tại sao chỉ chặn IPv4 6379 vẫn có thể để lộ Redis trên IPv6?
8. UFW allow một subnet hẹp có đủ bảo vệ nếu một allow rule `0.0.0.0/0` vẫn còn không?
9. Một Redis trong private subnet có cần ACL không? Vì sao?
10. ACL giới hạn command/key khác firewall giới hạn source IP như thế nào?
11. Password Redis có tự mã hóa nội dung lệnh truyền qua mạng không?
12. `port 0` và `tls-port 6379` cùng xuất hiện có ý nghĩa gì?
13. Vì sao bật `tls-auth-clients yes` có thể làm Java client chưa cấu hình mTLS không kết nối được?
14. Trong Docker, sự khác nhau giữa `networks` và `ports` là gì?
15. Vì sao Kubernetes Service `ClusterIP` không đồng nghĩa chỉ một backend pod được kết nối Redis?
16. NetworkPolicy có thể bị vô hiệu hóa hoặc mở rộng do những điều kiện nào?
17. Với Redis Sentinel, Java cần kết nối những loại endpoint nào để ghi sau failover?
18. Redis Cluster thường có cổng cluster bus khác cổng dữ liệu như thế nào?
19. Vì sao một Java Cluster client kết nối entry node được nhưng vẫn lỗi ở key của shard khác?
20. Hãy phân biệt `Connection refused`, `timeout`, `DENIED protected mode`, `NOAUTH`, `NOPERM` và TLS certificate error.
21. Nếu `redis-cli PING` chạy thành công trong Redis container, cần làm gì để chứng minh Java container thật sự được phép kết nối?
22. Vì sao không được dùng `CONFIG SET protected-mode no` làm bước sửa lỗi đầu tiên?
23. Khi nghi Redis bị lộ ra Internet, ngoài đóng port còn phải đánh giá những hậu quả gì?
24. Bạn sẽ thiết kế phép thử allow/deny nào cho Redis trong một private network?

**Ghi nhớ:** `protected-mode` là **phòng vệ an toàn mặc định cho một số cấu hình Redis thiếu kiểm soát**, còn `bind` quyết định Redis lắng nghe interface cục bộ nào và **firewall/SG/NetworkPolicy** quyết định nguồn mạng nào được tiếp cận. **Không lớp nào tự thay cho ACL hoặc TLS**. Một Redis chỉ `bind 127.0.0.1` trong Docker không được client container khác truy cập qua Docker network; ngược lại, Redis `bind 0.0.0.0` và được publish port có thể tạo bề mặt tấn công rộng nếu network rule sai. Muốn triển khai an toàn, cần cấu hình theo topology, phân quyền tối thiểu, mã hóa khi cần và **kiểm chứng từ góc nhìn server, client được phép và nguồn bị chặn**. Chỉ thay đổi security settings khi có kế hoạch kiểm thử và rollback.

### Tài liệu tham khảo chính thức

- [Redis security — protected mode, network security, ACL và TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/).
- [Redis configuration — redis.conf và các tùy chọn cấu hình](https://redis.io/docs/latest/operate/oss_and_stack/management/config/).
- [Redis ACL — phân quyền người dùng và command/key patterns](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).
- [Redis TLS — cấu hình kênh bảo mật](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/).
- [Redis replication — đường kết nối primary/replica](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [Redis Sentinel — discovery và failover](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis Cluster specification — node addressing và cluster bus](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- [Docker networking — bridge networks và published ports](https://docs.docker.com/engine/network/).
- [Kubernetes NetworkPolicy — lọc lưu lượng pod](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
