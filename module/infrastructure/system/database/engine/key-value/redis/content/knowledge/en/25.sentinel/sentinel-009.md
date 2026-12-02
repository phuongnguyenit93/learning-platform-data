# Xác thực, TLS và cấu hình truy cập Sentinel

Redis Sentinel giám sát các máy chủ Redis primary/replica, hỗ trợ phát hiện sự cố và tổ chức failover khi primary không còn hoạt động đúng. Ứng dụng Java có thể hỏi Sentinel để biết địa chỉ primary hiện tại, rồi kết nối trực tiếp tới Redis để đọc/ghi. Vì vậy, bảo vệ một hệ thống có Sentinel **không chỉ là đặt mật khẩu cho port 6379**: còn có các kết nối Sentinel tới Redis, các Sentinel nói chuyện với nhau, client hỏi Sentinel, replica xác thực với primary và các đường truyền TLS.

Bài này tập trung vào **xác thực, TLS và cấu hình truy cập Sentinel** trong chương **Sentinel** của mô-đun Redis, gắn với thực hành nhân bản, lưu bền, Java client và chẩn đoán vận hành. Mục tiêu là thiết kế hệ thống mà một sự cố quyền hoặc chứng chỉ **không âm thầm làm hỏng giám sát, khám phá node hay failover**.

> **Phạm vi phiên bản:** Redis ACL trên data nodes có từ Redis 6; Sentinel hỗ trợ ACL cho chính endpoint Sentinel từ Redis 6.2. TLS có từ Redis 6 khi bản build hỗ trợ TLS. Ví dụ minh họa sử dụng Redis Open Source hiện đại, không phải cấu hình chép thẳng lên production. Chuỗi như `<REDIS_MONITOR_SECRET>` là **biến đại diện phải thay bằng secret được cấp phát an toàn**, không phải mật khẩu mẫu để dùng thật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Vẽ được các luồng xác thực **Sentinel → Redis**, **Sentinel ↔ Sentinel**, **Replica → Primary** và **Application → Sentinel → Redis**.
- Phân biệt `sentinel auth-user`/`sentinel auth-pass` với `sentinel sentinel-user`/`sentinel sentinel-pass`, `requirepass`, `masteruser`/`masterauth` và tài khoản ứng dụng.
- Tạo Redis ACL với **quyền tối thiểu** cho Sentinel giám sát và thực hiện chuyển vai trò.
- Bảo vệ channel nội bộ `__sentinel__:hello`, tránh cho application user có quyền Pub/Sub quá rộng.
- Thiết lập ACL trên endpoint Sentinel cho tài khoản **inter-Sentinel** và **client discovery**.
- Hiểu trường hợp tương thích legacy password-only và cách tránh trộn các mô hình xác thực trên cùng nhóm Sentinel.
- Cấu hình TLS cho Redis data nodes, replica replication, Sentinel listener, kết nối Sentinel tới Redis và giữa các Sentinel.
- Xác minh chứng chỉ CA, SAN, mTLS, hostname, endpoint trả về sau failover và ảnh hưởng của NAT/container.
- Kết nối Jedis với **hai bộ thông tin đăng nhập riêng** cho Sentinel và Redis.
- Chẩn đoán `NOAUTH`, `WRONGPASS`, `NOPERM`, TLS handshake failure, sai hostname và lỗi failover do thiếu quyền.
- Xây checklist triển khai, quay vòng credential/chứng chỉ và bộ kiểm thử failover an toàn.

## 2. Bốn nhóm kết nối cần bảo vệ

Một topology Sentinel thường có:

```mermaid
flowchart TB
    APP["Ứng dụng Java"] -->|"1. ACL + TLS discovery"| S1["Sentinel S1 :26379"]
    APP -->|"2. ACL + TLS data"| P["Redis Primary :6379"]
    S1 <-->|"3. ACL + TLS mesh"| S2["Sentinel S2 :26379"]
    S1 <-->|"3. ACL + TLS mesh"| S3["Sentinel S3 :26379"]
    S1 -->|"4. ACL + TLS monitor/failover"| P
    S2 -->|"4. monitor"| R["Redis Replica :6379"]
    P -->|"5. replication auth + TLS"| R
    APP -.->|"Khám phá địa chỉ primary mới"| S2
```

| Luồng | Ai mở connection tới ai? | Thông tin xác thực | Vai trò |
| --- | --- | --- | --- |
| **Ứng dụng → Sentinel** | Java client → Sentinel | Tài khoản **discovery** trên Sentinel | Đọc địa chỉ primary, topology được phép |
| **Ứng dụng → Redis** | Java client → primary/replica | Tài khoản **application** trên Redis data node | Lệnh `GET`, `SET`… theo key ACL |
| **Sentinel → Redis** | Sentinel → primary và replicas | `sentinel auth-user` + `sentinel auth-pass` cho tên master group | `PING`, `INFO`, `ROLE`, Pub/Sub hello, điều phối failover |
| **Sentinel ↔ Sentinel** | Sentinel kết nối Sentinel khác | `sentinel sentinel-user` + `sentinel sentinel-pass` (ACL mode) | Giám sát chéo, đồng thuận/ủy quyền failover |
| **Replica → Primary** | Redis replica → Redis primary | `masteruser` + `masterauth` trên replica | Sao chép dữ liệu theo replication protocol |

**Tất cả đều là các danh tính/đường tin cậy khác nhau.** Nếu dùng cùng một mật khẩu “redis123” cho application, Sentinel mesh, monitoring và replication, việc rò rỉ một secret có thể khiến kẻ tấn công được phép thực thi lệnh quản trị ở nhiều nơi.

### 2.1. Sentinel không nằm trên đường truyền mọi lệnh GET/SET

Quy trình thông thường:

1. Client hỏi một trong các Sentinel bằng `SENTINEL get-master-addr-by-name mymaster`.
2. Sentinel trả địa chỉ host/port của primary.
3. Client tạo connection **mới tới Redis primary** bằng credential và TLS của Redis data node.
4. Khi failover, Sentinel thông báo topology mới; client phải làm mới pool/connection và dùng credential phù hợp ở primary mới.

Do đó **xác thực thành công tới Sentinel không đồng nghĩa client đã có quyền tới Redis**, và ngược lại. Port Sentinel mặc định **26379** chỉ cung cấp control plane/discovery, không phải port để gửi `SET` tới dataset.

### 2.2. Ba nhóm quyền đặc biệt cần tách

Trong phần hướng dẫn tiếp theo sẽ dùng các tên tài khoản minh họa:

- `redis-sentinel-monitor`: tài khoản **trên Redis primary/replica**, để các Sentinel giám sát và điều phối failover.
- `sentinel-mesh-admin`: tài khoản **trên chính Sentinel instances**, phục vụ các Sentinel xác thực tới nhau.
- `sentinel-discovery`: tài khoản **trên Sentinel instances**, dùng cho ứng dụng hỏi thông tin.

Riêng `app-redis` là tài khoản trên Redis data nodes để ứng dụng thực hiện thao tác dữ liệu. Không yêu cầu bốn tên này phải giống nhau.

## 3. Preflight: topology, phiên bản và phạm vi mạng

Trước khi sửa cấu hình xác thực/TLS:

1. Xác định số Sentinel, địa chỉ DNS/IP, cổng và failure domain. Một triển khai bền vững thường dùng **ít nhất ba Sentinel độc lập**.
2. Kiểm tra bản Redis và khả năng TLS/ACL của **từng** Sentinel, primary và replica.
3. Xác định `master-name` trong `sentinel monitor`, ví dụ `mymaster`; đây là định danh nhóm Redis, không phải tên user.
4. Kiểm tra cách các node **khám phá địa chỉ nhau**, đặc biệt DNS, container, Kubernetes Service, NAT và firewall.
5. Xác định nơi quản lý secret/certificate và quy trình phát hành lại.
6. Giữ đường quản trị dự phòng hợp lệ để tránh tự khóa toàn bộ hệ thống khi bật `default off`.

Ví dụ một Sentinel tối thiểu (chưa bật auth/TLS, chỉ để nhận diện cấu hình):

```conf
port 26379
sentinel monitor mymaster 10.20.0.10 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

`2` ở cuối `sentinel monitor ... 2` là **quorum phát hiện ODOWN**, không phải hai replica, không phải số tài khoản được cấp quyền. Quorum và đa số Sentinel cần để ủy quyền failover cũng không đồng nghĩa chế độ synchronous replication của Redis.

### 3.1. Sentinel cần file cấu hình có thể ghi

Sentinel lưu trạng thái phát hiện được và thông tin primary mới bằng cách **rewrite file cấu hình**. Nó cần file tồn tại và có quyền ghi; chạy Sentinel với một file `sentinel.conf` chỉ đọc có thể khiến Sentinel không khởi động hoặc không duy trì trạng thái sau failover.

Điều này tạo trade-off về bảo mật:

- File phải ghi được bởi tài khoản dịch vụ Sentinel.
- File có thể chứa `sentinel auth-pass` và `sentinel sentinel-pass`, do đó **không được world-readable**.
- Quản lý file qua volume/permission phù hợp; đừng đưa private key hay mật khẩu vào Git.
- Khi dùng automation quản lý file, phải hiểu Sentinel có thể tự sửa file trong runtime; tránh deploy đè khiến state cũ quay lại.

## 4. Lớp xác thực thứ nhất: Sentinel tới Redis data nodes

Đây là luồng thường gây lỗi “Sentinel không thấy replica” hoặc “phát hiện down được nhưng failover thất bại” khi ACL thiếu quyền.

### 4.1. Dùng ACL trên Redis 6+

Trên **mỗi Redis primary và replica có thể tham gia nhóm `mymaster`**, phải có cùng một tài khoản monitor với tên, secret và quyền phù hợp:

```text
ACL SETUSER redis-sentinel-monitor ON >REPLACE_WITH_SECRET resetchannels &__sentinel__:hello +multi +slaveof +ping +exec +subscribe +config|rewrite +role +publish +info +client|setname +client|kill +script|kill
```

Đây là **mẫu quyền Redis chính thức để tham khảo**; yêu cầu kiểm tra command rename, ACL rules và phiên bản thực tế. `REPLACE_WITH_SECRET` không phải secret production; dòng minh họa được thực hiện trong phiên Redis CLI admin có quyền, nơi `>password` thuộc cú pháp ACL (nếu gửi qua shell phải tránh diễn giải `>` thành redirection).

Vai trò của một số quyền:

| Quyền | Tại sao Sentinel có thể cần? |
| --- | --- |
| `+ping`, `+info`, `+role` | Kiểm tra tình trạng và topology |
| `+subscribe`, `+publish` | Khám phá Sentinel qua channel hello |
| `+multi`, `+exec` | Thực hiện một số tác vụ quản trị theo transaction |
| `+slaveof` | Thay đổi quan hệ replica/primary trong failover (tên lệnh tương thích lịch sử với `REPLICAOF`) |
| `+config|rewrite` | Ghi lại cấu hình khi điều phối |
| `+client|setname`, `+client|kill` | Quản lý kết nối theo cơ chế Sentinel |
| `+script|kill` | Xử lý trường hợp script gây block |
| `resetchannels &__sentinel__:hello` | Chỉ cho phép Pub/Sub channel nội bộ Sentinel cần |

**Sentinel không cần `+@all`, `allkeys` hay `allchannels` trên data nodes** chỉ để giám sát. Đây là nguyên tắc giảm quyền đáng kể so với cấp admin cho mọi kết nối.

### 4.2. Cấu hình cho từng Sentinel

Trong file `sentinel.conf` của **mọi Sentinel** giám sát `mymaster`:

```conf
sentinel monitor mymaster 10.20.0.10 6379 2
sentinel auth-user mymaster redis-sentinel-monitor
sentinel auth-pass mymaster <REDIS_MONITOR_SECRET>
```

Tên `mymaster` **phải trùng** với tên nhóm khai trong `sentinel monitor`. Cặp `auth-user`/`auth-pass` cho phép Sentinel đăng nhập tới cả primary **và các replica thuộc nhóm đó**; hãy cấp danh tính này đồng nhất ở tất cả node có thể tham gia.

Nếu Sentinel quản lý nhiều master group, có thể có **bộ credential riêng cho từng tên group**. Không cố cấu hình `sentinel auth-user` như username của Sentinel endpoint: đó là tài khoản **đăng nhập vào Redis data nodes**.

### 4.3. Channel __sentinel__:hello là ranh giới bảo mật

Sentinel dùng channel `__sentinel__:hello` trên **Redis data nodes** để phát hiện lẫn nhau và trao đổi thông tin topology. Bản tin HELLO của cơ chế discovery **không có lớp xác thực riêng cho nội dung**, nên các Sentinel nhận và tin thông tin này từ channel.

Nếu một tài khoản ứng dụng có:

```text
allchannels
&*
```

hoặc có quyền `PUBLISH` tới `__sentinel__:hello`, tài khoản đó có thể gửi nội dung HELLO giả để đánh lừa Sentinel về endpoint và làm ảnh hưởng giám sát/failover; trường hợp nghiêm trọng có thể dẫn đến kết nối tới địa chỉ do kẻ tấn công kiểm soát và lộ thông tin xác thực dùng trên các connection quản trị.

**Phải áp dụng đồng thời**:

1. Tài khoản monitor chỉ có `&__sentinel__:hello` cho Pub/Sub.
2. **Mọi tài khoản không phải Sentinel** trên primary/replica bị từ chối publish/subscribe channel này.
3. Kiểm tra cả tài khoản `default` — đặc biệt trên deployment nâng cấp từ cấu hình cũ có quyền rộng.
4. Xem prefix `__sentinel__:` là **namespace nội bộ được bảo vệ**.

Từ Redis 7.0, `acl-pubsub-default` mặc định nghiêng về `resetchannels` cho user mới, nhưng điều đó **không tự thu hẹp những ACL cũ đã tồn tại**. Không suy rằng dùng Redis 7+ thì channel hello chắc chắn đã an toàn.

### 4.4. Khác với xác thực Replica → Primary

Redis replica dùng **bộ credential replication** của nó để đăng nhập vào primary. Trong ACL mode, trên primary có thể tạo user riêng:

```text
ACL SETUSER redis-replica ON >REPLACE_WITH_REPL_SECRET +psync +replconf +ping
```

Rồi trên mỗi replica:

```conf
masteruser redis-replica
masterauth <REPLICA_SECRET>
```

Các quyền này khác hẳn tài khoản `redis-sentinel-monitor`. Replica cần đủ quyền để tham gia replication stream, Sentinel cần quyền để **giám sát và cấu hình lại vai trò**. Khi failover, một node trước là replica sẽ thành primary; cần đảm bảo **ACL của tất cả data nodes** đã được chuẩn bị cho thay đổi vai trò.

## 5. Legacy password-only: requirepass và masterauth

Trước khi dùng ACL theo user, nhiều deployment Redis dùng `requirepass` và `masterauth`.

Ví dụ các node Redis **cùng nhóm** (primary và replica có thể đổi vai trò):

```conf
requirepass <REDIS_DATA_PASSWORD>
masterauth <REDIS_DATA_PASSWORD>
```

Và trên **mọi Sentinel**:

```conf
sentinel auth-pass mymaster <REDIS_DATA_PASSWORD>
```

Điểm then chốt là Sentinel dùng một `auth-pass` theo master group để vào **primary và replicas**, nên password-only cần thống nhất giữa các node được giám sát. `masterauth` thuộc data replica để nối tới primary; `sentinel auth-pass` thuộc Sentinel để giám sát data nodes.

### 5.1. Ưu tiên ACL theo vai trò khi có thể

Password-only kém linh hoạt vì khó chia nhỏ quyền; client có cùng mật khẩu có thể được quyền rộng hơn mức cần thiết. ACL cho phép tạo:

- User monitor có quyền cấu hình và channel hello, **không có quyền GET/SET arbitrary keys**.
- User replica có quyền `PSYNC`/`REPLCONF`.
- User application chỉ vào những key theo `~pattern` và command cần thiết.
- User discovery trên Sentinel chỉ có quyền đọc topology.

Khi di chuyển từ password-only sang ACL, phải lên kế hoạch từng bước và kiểm tra failover sau thay đổi; không tắt `default` trước khi chắc chắn tất cả client, replica và Sentinel đã có credential mới.

## 6. Lớp xác thực thứ hai: bảo vệ chính endpoint Sentinel

Sentinel server tự lắng nghe connection từ ứng dụng và Sentinel khác, thường ở port `26379`. Cấp mật khẩu trên Redis primary **không tự bảo vệ port Sentinel**.

Tài liệu Redis phân biệt:

- **ACL mode** cho Sentinel từ **Redis 6.2**.
- **Password-only mode** trên Sentinel từ các Redis phiên bản cũ hơn.
- **Không trộn ACL mode và password-only mode trên cùng một nhóm Sentinel** như thể chúng luôn tương thích.

### 6.1. ACL trên Sentinel: admin cho inter-Sentinel

Để các Sentinel xác thực với nhau, tài liệu Redis minh họa một **tài khoản admin có quyền rộng trên Sentinel**, vì các Sentinel cần thực hiện những lệnh coordination/quản trị, không chỉ truy vấn địa chỉ primary.

Trên **mỗi Sentinel instance**:

```text
ACL SETUSER sentinel-mesh-admin ON >REPLACE_WITH_MESH_SECRET allchannels +@all
```

Sau khi đã kiểm chứng tài khoản admin mới có thể đăng nhập và hoạt động trên toàn bộ mesh, mới cân nhắc:

```redis
ACL SETUSER default off
```

**Lưu ý:** `+@all` ở đây dành cho **tài khoản inter-Sentinel admin trên endpoint Sentinel**, không phải quyền được cấp cho tài khoản ứng dụng hoặc cho Sentinel monitor trên Redis data nodes. Secret này phải được quản lý rất chặt và chỉ cho phép sử dụng từ host/network có quyền.

Trong cấu hình của **mỗi Sentinel**:

```conf
sentinel sentinel-user sentinel-mesh-admin
sentinel sentinel-pass <SENTINEL_MESH_SECRET>
```

Hai chỉ thị `sentinel sentinel-user` và `sentinel sentinel-pass` cấu hình **credential Sentinel dùng để đăng nhập vào các Sentinel khác**. Chúng **không thay thế** `sentinel auth-user mymaster ...`/`auth-pass` để đăng nhập tới Redis data nodes.

### 6.2. Tài khoản chỉ đọc dành cho ứng dụng discovery

Ứng dụng không cần `+@all` trên Sentinel chỉ để lấy địa chỉ primary. Trên từng Sentinel có thể tạo user discovery giới hạn theo API của client:

```text
ACL SETUSER sentinel-discovery ON >REPLACE_WITH_APP_SENTINEL_SECRET -@all +auth +client|getname +client|id +client|setname +command +hello +ping +role +sentinel|get-master-addr-by-name +sentinel|master +sentinel|myid +sentinel|replicas +sentinel|sentinels +sentinel|masters
```

Đây là **mẫu ACL đọc topology** từ tài liệu chính thức; hãy kiểm tra các lệnh bổ sung mà Jedis/Lettuce hoặc thư viện thực tế sử dụng. Một số client subscribe kênh events hoặc gọi các lệnh khác để cập nhật topology; nếu dùng chúng thì phải cấp **chính xác** các lệnh/channels cần thiết, không bật `+@all` để “sửa lỗi” một cách mù quáng.

Với user discovery:

- Nên từ chối `SENTINEL FAILOVER`, `SENTINEL RESET`, `SENTINEL SET` và những lệnh chỉnh topology.
- Không cho quản lý `ACL SETUSER` hay `CONFIG SET` trên Sentinel.
- Chỉ cấp quyền để client khám phá primary/replica và health theo nhu cầu.
- Test cả discovery **sau** failover, không chỉ lúc startup.

### 6.3. Vì sao ACL mesh và ACL client khác nhau?

| User ở Sentinel | Được dùng bởi | Quyền điển hình |
| --- | --- | --- |
| `sentinel-mesh-admin` | Các Sentinel giao tiếp với nhau | Quản trị/coordination, bảo vệ secret và network |
| `sentinel-discovery` | Java/Go/Node client | Truy vấn địa chỉ primary, danh sách nodes, heartbeat |
| `default` | Legacy hoặc kết nối chưa định danh | Nên tắt/hạn chế khi migration hoàn tất |

**Tài khoản inter-Sentinel không phải credential “mặc định” gửi cho mọi client**. Nếu ứng dụng bị lộ token, chỉ nên ảnh hưởng khả năng khám phá metadata được phép chứ không được phép chỉ đạo failover.

## 7. Password-only cho chính Sentinel

Khi không dùng ACL trên Sentinel, các instance có thể cấu hình:

```conf
requirepass <SENTINEL_SHARED_PASSWORD>
```

Theo tài liệu Redis, mật khẩu này có **hai mục đích**:

1. Bắt client kết nối tới Sentinel phải xác thực.
2. Được Sentinel dùng để **xác thực với những Sentinel khác**.

Vì vậy các Sentinel trong nhóm password-only cần cấu hình **cùng mật khẩu**. Nó không phải `sentinel auth-pass mymaster`, vốn dùng cho Redis data nodes.

**Không sao chép cùng password Redis data node sang Sentinel vì tiện quản lý.** Những tài khoản này đại diện các bề mặt tấn công khác nhau; khi ACL sẵn có, ưu tiên tách user/secret.

### 7.1. Di trú từ requirepass sang ACL

Một quy trình được lên kế hoạch:

1. Tạo user admin mesh và discovery trên **tất cả** Sentinel khi endpoint vẫn còn đường truy cập hợp lệ.
2. Kiểm tra các user bằng một client riêng và xác minh quyền cần thiết.
3. Thiết lập `sentinel sentinel-user`/`sentinel-pass` trên toàn bộ mesh.
4. Theo dõi discovery, `+sentinel`, `-sdown`/`+sdown`, `+odown` và tình trạng quorum.
5. Chuyển Java client sang username/password của user discovery.
6. Chỉ khi inter-Sentinel và client đều ổn mới bỏ mode cũ/disable `default` theo runbook.

**Đừng thực hiện cả việc đổi secret, đổi ACL và bật TLS trong một bước không có khả năng phục hồi**. Chia thành những lượt có xác minh để tránh mất quyền truy cập đồng loạt.

## 8. Authentication không thay thế network isolation

Dù có ACL, port Sentinel và Redis không nên mở ra Internet công cộng.

Phạm vi truy cập mạng tối thiểu:

| Endpoint | Client hợp lệ | Điều nên chặn |
| --- | --- | --- |
| Redis primary/replica `:6379` hoặc TLS port | Ứng dụng được phép, replica, Sentinels | Internet public, service không liên quan |
| Sentinel `:26379` hoặc TLS port | Sentinels cùng mesh, ứng dụng discovery, operator | Internet public, app không cần discovery |
| SSH/management | Bastion, operator được kiểm soát | Truy cập quản trị trực tiếp từ mọi pod |

Áp dụng firewall/security group/Kubernetes NetworkPolicy, private networking, authentication, TLS và audit phối hợp. `bind`/protected-mode chỉ là một lớp bảo vệ; không thay thế chính sách network hoặc ACL.

### 8.1. ACL trên Redis và trên Sentinel là hai không gian độc lập

Một thao tác dễ nhầm:

```text
Redis primary: ACL SETUSER sentinel-discovery ...
```

không tự tạo user đó trên port Sentinel. Ngược lại, `ACL SETUSER redis-sentinel-monitor` trên một Sentinel không tạo quyền giám sát trên Redis primary. Luôn xác định chính xác **đang kết nối tới port nào** trước khi đọc/ghi ACL.

## 9. TLS: mã hóa cả control plane lẫn data plane

Redis Open Source hỗ trợ TLS từ Redis 6, với bản build có TLS. TLS bảo vệ khỏi nghe lén/chỉnh sửa dữ liệu trên mạng khi thiết lập và kiểm tra chứng chỉ đúng.

Với Sentinel cần bảo vệ:

- Java → Sentinel: địa chỉ primary, metadata topology, và credential discovery.
- Sentinel → Sentinel: thông tin coordination, xác thực giữa các instance.
- Sentinel → Redis data nodes: credential monitor, lệnh điều phối failover.
- Redis replica → primary: replication traffic và credential replica.
- Java → Redis primary: giá trị ứng dụng và credential data.

**Chỉ bật TLS trên port Redis 6379 không bảo đảm Java → Sentinel hay Sentinel ↔ Sentinel đã mã hóa.**

### 9.1. Chứng chỉ và CA

Redis TLS thông thường sử dụng:

```conf
tls-cert-file /secure/redis/node.crt
tls-key-file /secure/redis/node.key
tls-ca-cert-file /secure/ca/root-ca.crt
```

- `tls-cert-file`: chứng chỉ server.
- `tls-key-file`: private key tương ứng, cần permission chặt.
- `tls-ca-cert-file`: CA tin cậy dùng xác minh peer.

Mỗi endpoint phải có certificate phù hợp với **DNS name hoặc IP mà peer thực sự kết nối**. Nên có SAN DNS/IP đúng với kiến trúc; tránh tắt hostname validation để vượt lỗi cấu hình DNS/cert.

### 9.2. mTLS khác Redis ACL

Redis TLS mặc định có thể yêu cầu **client certificate** được CA tin cậy xác nhận. Đây là mutual TLS (**mTLS**) và được điều khiển bằng:

```conf
tls-auth-clients yes
```

Nếu cấu hình:

```conf
tls-auth-clients no
```

server không bắt client xuất trình certificate như yêu cầu mTLS; kết nối vẫn có thể được mã hóa, nhưng phải có **Redis AUTH/ACL** và kiểm soát network phù hợp. **Không dùng `tls-auth-clients no` như cách bỏ qua xác thực ứng dụng.**

ACL và TLS giải quyết các khía cạnh khác nhau:

| Cơ chế | Kiểm tra điều gì? |
| --- | --- |
| CA/certificate | Peer TLS có chứng chỉ do nguồn tin cậy cấp? |
| Hostname/SAN | Certificate có khớp endpoint mà client định kết nối? |
| mTLS | Client có certificate hợp lệ? |
| Redis ACL | Client sau khi đăng nhập được phép thực hiện lệnh, truy cập key/channel nào? |
| Network policy | Ai được tiếp cận port để bắt đầu kết nối? |

Production nên kết hợp các lớp phù hợp thay vì coi một lớp là đủ.

## 10. Ví dụ TLS cho Redis primary/replica

Giả sử Redis data nodes được truy cập qua TLS trên port **6379**. Một khung cấu hình trên mỗi Redis data node:

```conf
# redis.conf - minh hoa, duong dan file can co that.
port 0
tls-port 6379
tls-cert-file /secure/tls/redis-node.crt
tls-key-file /secure/tls/redis-node.key
tls-ca-cert-file /secure/tls/ca-chain.crt
tls-auth-clients yes
```

Ý nghĩa:

- `port 0`: tắt listener TCP plaintext của Redis node.
- `tls-port 6379`: mở listener TLS.
- `tls-auth-clients yes`: yêu cầu certificate từ các client theo chính sách mTLS; ứng dụng, Sentinel và replica đều phải có **chứng chỉ client** được CA tin cậy.
- ACL/`AUTH` vẫn được dùng để quyết định user được chạy lệnh nào.

### 10.1. Replica phải dùng TLS cho outbound replication

Trên replica:

```conf
replicaof redis-primary.internal 6379
tls-replication yes
masteruser redis-replica
masterauth <REPLICA_SECRET>
```

Với mTLS, replica còn cần các file cert/key/CA từ cấu hình TLS chung. Khi replica kết nối `redis-primary.internal:6379`, chứng chỉ phía primary phải hợp lệ cho tên DNS/IP được dùng; việc chỉ mở `tls-port 6379` ở primary mà **không bật `tls-replication yes` ở replica** thường dẫn tới lỗi bắt tay/giao thức.

**Lưu ý:** ví dụ dùng hostname vì TLS certificate thường có SAN DNS. Nếu phiên bản Redis/topology chưa hỗ trợ hostname đúng cách, phải giải quyết bằng thiết kế DNS/announce/cert tương thích, không tắt xác minh hostname để cho qua.

### 10.2. Xác minh một Redis node bằng redis-cli

Trên máy kiểm thử có chứng chỉ client hợp lệ và quyền:

```bash
redis-cli --tls \
  --cacert /secure/ca-chain.crt \
  --cert /secure/client.crt \
  --key /secure/client.key \
  --user app-redis --askpass \
  -h redis-primary.internal -p 6379 PING
```

`--askpass` tránh đưa plaintext password trực tiếp trong command-line arguments. Vẫn phải bảo vệ terminal history, file certificate/key và biến môi trường chứa secrets.

**Không sử dụng `--insecure` hay `tls-auth-clients no` để tạo kết quả “test pass”** trên production khi mục tiêu là xác minh mTLS/hostname. Nếu một test không thành công, kiểm tra CA, SAN, certificate expiry và cách client config được nạp.

## 11. Ví dụ TLS cho Sentinel instances

Sentinel kế thừa nhiều tùy chọn network/TLS của Redis. Điểm đặc biệt được tài liệu Redis nhấn mạnh: **`tls-replication`** quyết định Sentinel có sử dụng TLS cho các kết nối đi tới Redis primary/replica và cho kết nối giữa các Sentinel hay không.

Khung `sentinel.conf` của Sentinel S1:

```conf
# Sentinel TLS-only: port mac dinh plaintext tat.
port 0
tls-port 26379
tls-cert-file /secure/tls/sentinel-s1.crt
tls-key-file /secure/tls/sentinel-s1.key
tls-ca-cert-file /secure/tls/ca-chain.crt
tls-auth-clients yes
tls-replication yes

# Master group, qua TLS Redis port 6379.
sentinel monitor mymaster 10.20.0.10 6379 2

# S1 -> primary va replicas (tai khoan tren Redis nodes).
sentinel auth-user mymaster redis-sentinel-monitor
sentinel auth-pass mymaster <REDIS_MONITOR_SECRET>

# S1 -> S2/S3 (tai khoan tren Sentinel nodes).
sentinel sentinel-user sentinel-mesh-admin
sentinel sentinel-pass <SENTINEL_MESH_SECRET>
```

Sentinel S2/S3 dùng cổng và certificate riêng, có cùng cấu hình auth logic, cùng CA trust, cùng tên `mymaster` và quorum theo kế hoạch. Trong thực tế các địa chỉ `10.20.0.x` chỉ là **địa chỉ minh họa mạng riêng**; phải thay bằng endpoint đã được kiểm chứng.

### 11.1. Bốn lỗi TLS thường gặp

| Sai cấu hình | Triệu chứng |
| --- | --- |
| Có `tls-port` nhưng Sentinel thiếu `tls-replication yes` | Kết nối đi tới Redis/peer Sentinel có thể dùng sai giao thức |
| Redis primary TLS-only, replica thiếu `tls-replication yes` | Replica không đồng bộ |
| Sentinel listener TLS-only, ứng dụng kết nối TCP plaintext | Handshake/protocol failure |
| Redis/Sentinel yêu cầu client cert nhưng client không có | TLS handshake bị từ chối trước ACL AUTH |

**TLS handshake thành công chưa đồng nghĩa client có quyền**: sau TLS, Redis vẫn có thể trả `WRONGPASS` hoặc `NOPERM` do username/password/ACL không đúng.

### 11.2. Quy tắc liên quan nhiều chứng chỉ

Một Sentinel có thể vừa là:

- **TLS server** khi Java client hoặc peer Sentinel kết nối tới port 26379.
- **TLS client** khi nó kết nối tới primary/replica hoặc peer khác.

Khi cả hai phía yêu cầu mTLS, nó phải có certificate/key thích hợp làm **chứng chỉ máy chủ** và được chấp nhận khi đóng vai trò **TLS client** theo PKI đã thiết kế. Trong nhiều hạ tầng có thể dùng certificate cho cả hai vai trò nếu EKU/CA/policy cho phép; trong môi trường yêu cầu phân tách EKU hoặc CA, phải cấp chứng chỉ theo chính sách và kiểm tra khả năng Redis sử dụng chứng chỉ tương ứng.

### 11.3. TLS-on nhưng vẫn mở port plaintext

Nếu cấu hình:

```conf
port 26379
tls-port 26380
```

thì Sentinel có **cả listener plaintext và TLS**. Bật TLS chưa đủ để nói “mọi connection đều mã hóa”. Trên môi trường yêu cầu TLS-only, sử dụng `port 0` và giới hạn network inbound như thiết kế.

## 12. Kết nối TLS và tên host trả về sau failover

TLS certificate validation cần tên peer khớp SAN. Nhưng Sentinel có thể khám phá Redis replica qua IP và trả địa chỉ IP của primary sau failover. Vấn đề:

```text
Java hỏi Sentinel: mymaster đang ở đâu?
Sentinel trả: 10.20.0.12:6379
Java kết nối TLS 10.20.0.12
Server cert: DNS: redis-replica-2.internal
Không có IP SAN: 10.20.0.12
=> TLS hostname / identity mismatch
```

Không được sửa bằng cách **tắt certificate validation** hoặc dùng trust-all SSL context trong production. Cần điều chỉnh DNS, SAN hoặc cấu hình announce để endpoint client dùng khớp với certificate được cấp.

### 12.1. Hostname support của Sentinel

Từ Redis 6.2, Sentinel có các tùy chọn:

```conf
sentinel resolve-hostnames yes
sentinel announce-hostnames yes
```

Ý nghĩa:

- `resolve-hostnames yes`: cho phép Sentinel chấp nhận/resolve hostname trong `sentinel monitor` và một số địa chỉ replica khám phá.
- `announce-hostnames yes`: Sentinel sử dụng hostname khi công bố instance, viết cấu hình và trả lời client thay vì mặc định công bố IP.

Nếu dùng hostname trong `sentinel monitor`:

```conf
sentinel resolve-hostnames yes
sentinel announce-hostnames yes
sentinel monitor mymaster redis-primary.internal 6379 2
```

Hãy chắc rằng **mọi Sentinel** có DNS resolver ổn định và các client tương thích khi Sentinel trả hostname. Một số client Sentinel cũ mặc định đợi IP; phải thử với đúng phiên bản Jedis/Lettuce trong môi trường thực.

### 12.2. Announce địa chỉ của replicas và Sentinel

Redis replica có thể được cấu hình để công bố hostname:

```conf
replica-announce-ip redis-replica-2.internal
```

Sentinel có thể công bố địa chỉ/cổng dùng để các Sentinel khác liên hệ:

```conf
sentinel announce-ip sentinel-s1.internal
sentinel announce-port 26379
```

Hai tham số announce giúp tránh quảng bá IP/port container nội bộ không thể truy cập. Nhưng một hostname công bố phải:

1. Được DNS resolve đúng từ **mọi client có quyền**.
2. Dẫn tới port TLS thực sự mở.
3. Trùng với SAN được cấp cho endpoint TLS.
4. Phù hợp với network policy, NAT/LB/Service mesh.

Một tên chỉ resolve trong pod network nhưng được trả cho Java client ngoài network ấy sẽ làm ứng dụng mất kết nối sau failover, dù bản thân Sentinel cluster vẫn hoạt động.

### 12.3. NAT/Docker và mapping port

Redis Sentinel tự khám phá những Sentinel khác bằng thông báo HELLO, trong đó node công bố địa chỉ/port của mình. NAT và port mapping có thể làm thông tin này không còn khớp với endpoint truy cập thật.

Ví dụ:

```text
S1 trong container:  172.18.0.2:26379
S1 được công bố:    sentinel-s1.internal:31679
S2 chỉ truy cập được sentinel-s1.internal:31679
```

Nếu S1 công bố `172.18.0.2:26379` mà S2 không có route tới IP ấy, Sentinel auto-discovery hoặc quorum sẽ lỗi. Tương tự Redis replica announce sai port làm Sentinel không thể kết nối replica để promote.

Giải pháp gồm mạng host/port 1:1, address announce đúng hoặc topology container hỗ trợ DNS ổn định. Phải xác minh **kết nối hai chiều** và TLS identity, không chỉ một lần `PING` từ host quản trị.

## 13. Không nhầm xác thực Redis replication với Sentinel authentication

Một nhóm gồm Redis primary P, replica R và Sentinel S:

```text
Application --[sentinel-discovery]--> Sentinel S
Application --[app-redis]----------> Redis P
Sentinel S --[redis-sentinel-monitor]--> P va R
Sentinel S --[sentinel-mesh-admin]--> Sentinel khac
Replica R --[redis-replica]--------> P
```

Nếu P yêu cầu `masterauth` ở R nhưng lại cấp credential `redis-sentinel-monitor` cho S, R **không tự dùng** credential của S để replicate. Các connection khác nhau, được cấu hình ở phía khởi tạo connection tương ứng.

### 13.1. Failover và chuẩn bị role mới

Khi một replica được promote:

- Nó trở thành Redis primary mà ứng dụng sẽ truy cập.
- Sentinel có thể cần gửi `REPLICAOF NO ONE`/`SLAVEOF NO ONE` và các lệnh cấu hình khác.
- Các replica còn lại cần auth và TLS để theo primary mới.
- Ứng dụng cần credential Redis data hợp lệ trên **primary mới**, không chỉ trên primary ban đầu.
- Chứng chỉ của primary mới cần hợp lệ với hostname được Sentinel trả.

Vì vậy, kiểm tra chỉ P đầu tiên là chưa đủ. **Đồng nhất ACL/PKI giữa các node có thể hoán đổi vai trò** là điều kiện quan trọng để failover thực sự hữu dụng.

### 13.2. ACL không tự đồng bộ giữa Sentinel và Redis

ACL user trên Sentinel và ACL user trên Redis data nodes tồn tại trong các process riêng. Không mặc định replication của dataset sẽ tạo **ACL user của Sentinel endpoint**. Cần provision lại ACL/cert đúng trên từng instance theo công cụ quản trị của hệ thống.

Đối với Redis data primary/replica, chính sách phân phối/duy trì ACL giữa các node phải được kiểm tra riêng; không dựa vào việc một user được tạo trên primary rồi tự xuất hiện ở tất cả replica bằng dữ liệu keyspace.

## 14. Java Jedis: hai bộ credential và hai kênh TLS

Jedis hiện đại có `RedisSentinelClient` để hỏi Sentinel và quản lý chuyển kết nối tới primary mới. Theo tài liệu Redis, từ **Jedis 7.2.0**, API mới này được giới thiệu để thay dần `JedisSentinelPool`.

**Điểm cốt lõi:** xây riêng cấu hình **data nodes** và **Sentinel nodes**.

```java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisClientConfig;
import redis.clients.jedis.RedisSentinelClient;

import java.util.Set;

public final class SecureSentinelClientExample {
    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing environment configuration: " + name);
        }
        return value;
    }

    public static void main(String[] args) {
        // Hai bo credential; hostname phai khop TLS certificate SAN.
        JedisClientConfig redisConfig =
                DefaultJedisClientConfig.builder()
                        .user("app-redis")
                        .password(required("REDIS_APP_PASSWORD"))
                        .ssl(true)
                        .build();

        JedisClientConfig sentinelConfig =
                DefaultJedisClientConfig.builder()
                        .user("sentinel-discovery")
                        .password(required("REDIS_SENTINEL_DISCOVERY_PASSWORD"))
                        .ssl(true)
                        .build();

        Set<HostAndPort> sentinels = Set.of(
                new HostAndPort("sentinel-s1.internal", 26379),
                new HostAndPort("sentinel-s2.internal", 26379),
                new HostAndPort("sentinel-s3.internal", 26379));

        try (RedisSentinelClient client =
                RedisSentinelClient.builder()
                        .masterName("mymaster")
                        .sentinels(sentinels)
                        .clientConfig(redisConfig)
                        .sentinelClientConfig(sentinelConfig)
                        .build()) {

            String value = client.get("demo:sentinel:health");
            System.out.println("Health key present: " + (value != null));
        }
    }
}
```

Trong ví dụ:

- `clientConfig(redisConfig)` áp vào kết nối **Redis primary/data**.
- `sentinelClientConfig(sentinelConfig)` áp vào kết nối **Sentinel/discovery**.
- `ssl(true)` bật TLS ở API Jedis tương thích, **không** cấu hình truststore/client certificate tự động theo nhu cầu PKI riêng của tổ chức.
- JVM phải trust CA phù hợp, và nếu server yêu cầu mTLS thì JVM/client config phải có **client certificate/private key**.
- Hai biến môi trường chỉ là ví dụ để tránh hardcode; môi trường chạy thật cần secret manager/rotation, không đưa secret vào log.

### 14.1. Lưu ý Jedis version và API TLS

Jedis từ các phiên bản mới hỗ trợ `SslOptions` để quản lý truststore/keystore và mức kiểm tra TLS; các setter TLS legacy như `ssl(true)` có thể bị đánh dấu deprecated tùy version. Vì vậy:

1. Chọn một phiên bản Jedis cụ thể và xem Javadoc tương ứng.
2. Cấu hình **CA trust**, chứng chỉ client khi mTLS, hostname verification ở mức đầy đủ.
3. Giữ hai bộ cấu hình Sentinel/data độc lập; có thể dùng cùng truststore CA nếu cùng PKI nhưng **không chia sẻ credentials theo mặc định**.
4. Kiểm thử sau failover với primary mới và hostname được trả bởi Sentinel.

**Không sao chép đoạn `ssl(true)` rồi kết luận mTLS production đã được triển khai:** nếu thiếu truststore hoặc certificate client, lỗi TLS là kết quả chính xác cần sửa ở cấu hình PKI.

### 14.2. Vì sao dùng Sentinel-aware client?

Một ứng dụng chỉ gọi:

```java
// Khong phai Sentinel-aware:
// new Jedis("redis-primary-old.internal", 6379)
```

sẽ giữ endpoint cũ nếu failover. Sentinel-aware client hỏi địa chỉ primary hiện tại và thiết lập lại đường kết nối sau thay đổi topology theo cơ chế thư viện hỗ trợ.

Ngay cả với client đúng, failover không tự biến mọi operation thành exactly-once. Timeout trong `INCR`, `DECRBY` hoặc transaction có thể xảy ra sau khi write đã thực thi; phải có idempotency hoặc đối soát phù hợp.

## 15. Java Lettuce/Spring Data: hai lớp credentials

Một số ứng dụng Spring sử dụng Lettuce thay cho Jedis. Mô hình là như nhau:

1. Sentinel addresses và tên nhóm `mymaster`.
2. **Sentinel username/password** dành cho discovery.
3. **Redis username/password** dành cho data nodes.
4. SSL/TLS options cho **cả đường Sentinel lẫn đường Redis** theo API và phiên bản thư viện.
5. Read/Write policy và reconnect sau failover.

Ví dụ cấu hình logic (pseudo-config, **không phải file `application.yml` đảm bảo dùng được trên mọi bản Spring Boot**):

```text
sentinel:
  master-name: mymaster
  endpoints: sentinel-s1.internal:26379, sentinel-s2.internal:26379
  credentials: sentinel-discovery / <SENTINEL_DISCOVERY_SECRET>
redis:
  credentials: app-redis / <REDIS_APP_SECRET>
tls:
  sentinel: required, verify certificate + hostname
  redis: required, verify certificate + hostname
```

Không tự suy tên property Spring từ pseudo-config rồi coi như mã chạy. Với Spring Data Redis/Lettuce, sử dụng đúng `RedisSentinelConfiguration`, các thuộc tính sentinel username/password trong bản hỗ trợ và cấu hình SSL client phù hợp.

### 15.1. Cách đánh giá readiness đúng

Một probe ứng dụng nên phân biệt:

- Kết nối được tới ít nhất một Sentinel bằng TLS và auth.
- Lấy được master address cho đúng `mymaster`.
- Kết nối được tới **Redis primary hiện tại** qua TLS và data credential.
- Chạy thành công `PING` hoặc `GET` key probe được ACL cho phép.
- Nếu SLA cần khả năng ghi, thử một write idempotent/được phép trong môi trường test hoặc một health mechanism đã thiết kế.

Probe chỉ `PING` vào port 26379 không chứng minh application có thể ghi data sau failover.

## 16. Kiểm tra bằng redis-cli và lệnh quản trị

Giả sử đã có CA và client cert/key thích hợp, các kiểm tra sau dùng **Redis test/private network**.

### 16.1. Đăng nhập Sentinel với user discovery

```bash
redis-cli --tls \
  --cacert /secure/ca-chain.crt \
  --cert /secure/client.crt \
  --key /secure/client.key \
  --user sentinel-discovery --askpass \
  -h sentinel-s1.internal -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

Kỳ vọng: trả **hai phần tử host và port** của primary hiện tại. Trong môi trường đã cấu hình hostname announcement, host có thể là DNS thay vì IP; hãy kiểm tra đường truy cập thực tế.

### 16.2. Lệnh discovery bổ sung

```redis
SENTINEL masters
SENTINEL master mymaster
SENTINEL replicas mymaster
SENTINEL sentinels mymaster
```

Một user discovery giới hạn phải được cấp quyền những lệnh ứng dụng thực sự sử dụng. Nếu thiếu quyền, lỗi `NOPERM` là đúng với ACL; giải quyết bằng việc đánh giá nhu cầu thực chứ không cấp admin chung.

### 16.3. Thử quyền bị cấm

Trong một môi trường test, user discovery **không được phép** gọi:

```redis
SENTINEL failover mymaster
```

Mục đích kiểm tra là thấy Redis từ chối bằng `NOPERM`, **không được kích hoạt failover**. Chỉ thực hiện negative test khi đã chắc user thực sự bị hạn chế, để tránh điều phối failover ngoài ý muốn.

### 16.4. Đăng nhập Redis với tài khoản dữ liệu

Sau khi lấy host/port primary, tạo **connection Redis mới**, dùng username/password của user `app-redis` cùng TLS config. Không dùng `sentinel-discovery` để chạy `GET` trên primary, và không dùng `redis-sentinel-monitor` cho ứng dụng thông thường.

### 16.5. Kiểm tra trạng thái Sentinel bằng account quản trị

Với quyền phù hợp:

```redis
SENTINEL ckquorum mymaster
SENTINEL master mymaster
SENTINEL replicas mymaster
SENTINEL sentinels mymaster
ROLE
INFO sentinel
```

`SENTINEL ckquorum` giúp kiểm tra có đủ số Sentinel và quyền ủy quyền failover dự kiến không; nó **không phải** phép kiểm tra chứng minh mọi write đã được đồng bộ/durable.

## 17. Những lỗi phổ biến và cách phân biệt

| Lỗi/triệu chứng | Có thể xảy ra ở đâu? | Nguyên nhân thường gặp | Hướng xác minh |
| --- | --- | --- | --- |
| `NOAUTH Authentication required` | Redis hoặc Sentinel | Client chưa gửi `AUTH` | Cấu hình username/password, luồng kết nối |
| `WRONGPASS invalid username-password pair` | Redis hoặc Sentinel | Sai user, password, user bị tắt | Kiểm tra secret version, ACL user state, đúng endpoint |
| `NOPERM this user has no permissions...` | Redis hoặc Sentinel | Đăng nhập được nhưng thiếu command/key/channel permission | `ACL GETUSER`, `ACL LOG`, command thực tế |
| TLS `handshake_failure` | Cả hai | Không tin CA, thiếu client cert, cipher/protocol không chung | Certificate chain, EKU, TLS version |
| Certificate expired/not yet valid | Cả hai | Cert hết hạn hoặc đồng hồ lệch | Validity time, clock/NTP |
| Hostname mismatch | Java → Redis/Sentinel, Sentinel → Redis | IP/DNS được announce khác SAN | Hostname được trả, SAN, `announce-hostnames` |
| TCP connect failed | Cả hai | Port/bind/firewall/network policy/NAT | Endpoint, listener, firewall, route |
| Sentinel không thấy primary | Sentinel → Redis | Sai `auth-user/auth-pass` hoặc TLS | Redis logs, Sentinel logs, ACL/auth |
| Sentinel thấy primary nhưng không promote được | Sentinel → Redis/mesh | Thiếu `+slaveof`/`+role`/`+config|rewrite` hoặc không đủ quorum | Log failover, ACL LOG, `ckquorum` |
| `SENTINEL get-master-addr-by-name` bị `NOPERM` | Java → Sentinel | User discovery thiếu lệnh | ACL trên **Sentinel** |
| App tìm được primary nhưng `SET` lỗi | Java → Redis | Sai Redis credential hoặc data ACL | Redis node ACL, role, TLS |
| Sau failover mới xảy ra TLS mismatch | Java → promoted primary | SAN/announce của replica mới sai | Cert mọi node có thể promote |
| Sentinel mesh không đủ số node | Sentinel ↔ Sentinel | Sai mesh secret, port 26379, TLS hoặc announcement | `SENTINEL sentinels`, `ckquorum`, logs |
| Replica link down | Replica → Primary | Sai `masteruser/masterauth` hoặc TLS replication | `INFO replication` ở hai đầu |

### 17.1. Vì sao NOAUTH, WRONGPASS và NOPERM cần xử lý khác nhau?

`NOAUTH`: chưa xác thực trên connection. `WRONGPASS`: thông tin xác thực sai hoặc user bị disable. `NOPERM`: đã xác thực nhưng **ACL từ chối thao tác**. Không nên giải quyết cả ba bằng cách thay user thành `default` hoặc cấp `+@all`.

Ví dụ client discovery cần:

```redis
SENTINEL get-master-addr-by-name mymaster
```

Nếu user thiếu `+sentinel|get-master-addr-by-name`, nó nhận `NOPERM`. Hướng khắc phục là bổ sung **quyền được review** trên Sentinel ACL, không phải sửa mật khẩu Redis primary.

### 17.2. ACL LOG và permission audit

Khi có quyền quản trị hợp lệ:

```redis
ACL LOG 10
ACL GETUSER sentinel-discovery
```

`ACL LOG` có thể giúp xác định command/key/channel bị từ chối; `ACL GETUSER` hiển thị quyền user. **Không xuất toàn bộ cấu hình nhạy cảm vào log công khai**, và không thực hiện kiểm tra bằng tài khoản admin chia sẻ cho nhiều service.

`ACL LOG` chỉ hỗ trợ xác định vấn đề ACL tại **node đã được truy vấn**. Nếu lỗi bắt tay TLS xảy ra trước bước AUTH/ACL, cần kiểm tra TLS logs/network, không mong ACL LOG ghi nhận nó.

### 17.3. Đừng suy từ PING

Một kết quả:

```redis
PING
```

trả `PONG` chỉ nói connection/responding state ở thời điểm đó. Nó **không chứng minh**:

- User monitor có quyền `REPLICAOF` khi failover.
- Sentinels đã nhìn thấy nhau hoặc đạt quorum.
- Java discovery user gọi được `SENTINEL get-master-addr-by-name`.
- Primary mới có certificate hợp lệ sau promote.
- Replica replication auth đang hoạt động.

Nên thiết kế **bộ kiểm thử theo từng luồng** thay vì một test `PING` duy nhất.

## 18. Xoay vòng mật khẩu ACL không làm gián đoạn cả mesh

Credential rotation phải xét rằng Sentinel có thể duy trì connection lâu dài, tự reconnect, và nhiều node có thể được promote. Xoay secret không nên bằng cách đổi một file rồi restart mọi node cùng lúc.

### 18.1. Nguyên tắc “add — migrate — remove”

Một kế hoạch an toàn:

1. **Chuẩn bị** secret mới, thời gian hiệu lực, quyền và kế hoạch phục hồi; không ghi secret trong Git.
2. **Cấp thêm** credential mới trên mọi node đích (Redis data nodes hoặc Sentinel endpoints), giữ credential cũ trong giai đoạn chuyển.
3. **Chuyển client khởi tạo kết nối** sang credential mới: tất cả Sentinel khi đổi user monitor/mesh; tất cả Java instances khi đổi discovery/data user; replicas khi đổi replication auth.
4. Theo dõi reconnect, ACL errors, HELLO discovery và failover health.
5. Sau khi xác nhận không còn connection cần credential cũ, **thu hồi** user/password cũ và kiểm tra lại.

Đối với Redis ACL có nhiều password trên cùng user, chính sách có thể sử dụng giai đoạn hai password cho cùng user để tránh chuyển đổi đột ngột; thực hiện theo hướng dẫn ACL thực tế và hạn chế thời gian overlap. Cách khác là **versioned users** với username mới, rồi chuyển từng client. Không được để credential cũ sống vô thời hạn sau rotation.

### 18.2. Rotation Sentinel → Redis

Đối tượng cần đồng bộ:

- User monitor mới trên **mọi data node**.
- `sentinel auth-user mymaster ...`/`auth-pass` trên **tất cả Sentinel**.
- Connections Sentinel đến primary và replicas, cả command và Pub/Sub.
- Các node có thể trở thành primary sau failover.

Nếu đổi tài khoản trên primary trước nhưng quên replica, Sentinel có thể giám sát primary bình thường mà không có quyền quản lý replica sau promote. **Phải kiểm thử failover theo tình huống role swap**, không chỉ test trạng thái ổn định.

### 18.3. Rotation inter-Sentinel

Trước khi bỏ user/secret mesh cũ:

- Đảm bảo mọi Sentinel đã nhận cấu hình `sentinel sentinel-user`/`sentinel-pass` mới.
- Có thể thử auth từ từng Sentinel tới các peers theo kế hoạch.
- Kiểm tra danh sách peer bằng `SENTINEL sentinels mymaster` và `SENTINEL ckquorum mymaster`.
- Duy trì đủ số Sentinels trong từng giai đoạn.

Không cho ứng dụng dùng credential mesh admin như một giải pháp tạm, vì rủi ro đặc quyền sẽ lan sang toàn bộ application layer.

### 18.4. Rotation ứng dụng

Với user `sentinel-discovery` và `app-redis`:

- Hai secret có thể được xoay **độc lập**.
- Thư viện Java phải reload credentials hoặc restart connection pool theo chính sách đã thiết kế.
- Kết nối cũ có thể còn giữ auth state; chỉ kiểm tra trên các connection đã mở là chưa đủ.
- Test reconnect sau failover để chắc rằng **connection mới** dùng secret mới.

Một production rollout nên có canary, alert, thời điểm kết thúc overlap và người phụ trách rollback.

## 19. Quay vòng certificate và CA trust

TLS certificates có hạn sử dụng. Nếu một Redis replica được promote mà certificate của nó đã hết hạn, client Java có hostname verification đúng sẽ từ chối kết nối — điều nên xảy ra về mặt bảo mật nhưng có thể trở thành outage.

### 19.1. Kế hoạch chứng chỉ

| Giai đoạn | Công việc |
| --- | --- |
| Chuẩn bị | Theo dõi expiry; cấp cert mới có SAN đúng DNS/IP và EKU phù hợp |
| Overlap CA | Khi đổi CA, chuẩn bị trust bundle cho cả CA cũ và mới theo policy |
| Deploy | Đưa cert/key mới vào các node; reload/restart có kiểm soát theo khả năng phiên bản |
| Verify | Thử TLS đến tất cả Sentinel/data nodes với hostname mà client thực sự dùng |
| Failover test | Promote replica test để xác minh cert của primary mới |
| Thu hồi | Loại CA/cert cũ khi không còn peer phụ thuộc, có kế hoạch rollback |

### 19.2. Một số chi tiết vận hành

- Cert phải có SAN tương ứng với **địa chỉ được announce**, không chỉ tên host của máy ở thời điểm cấp chứng chỉ.
- Java truststore phải chứa CA thích hợp và client keystore chứa cert/key nếu mTLS.
- Kiểm tra đồng hồ/NTP vì certificate `notBefore`/`notAfter` dựa vào thời gian.
- Hạn chế permission file private key; không mount key world-readable.
- Khi phát hành bằng Kubernetes/secret volume, phải chắc Redis/JVM **nạp lại** dữ liệu chứng chỉ đúng theo hành vi hỗ trợ; đổi file trên disk không luôn làm connection đang sống tự thay certificate.
- Đừng “fix” lỗi bằng trust-all, disable hostname validation hoặc tăng mức quyền ACL.

### 19.3. TLS và hiệu năng

TLS thêm chi phí handshake, encrypt/decrypt và certificate validation; nó có thể tác động latency/CPU. Tuy vậy, trong hệ thống yêu cầu bảo mật, giải pháp là **sizing và connection reuse**, không gỡ TLS. Đặc biệt, việc tạo kết nối Sentinel mới cho mỗi request Java vừa tăng TLS handshakes vừa tạo tải discovery không cần thiết.

## 20. Bộ kiểm thử bảo mật Sentinel ở môi trường cô lập

Các bài kiểm thử bên dưới chỉ dùng hệ thống test có ba Sentinel S1/S2/S3, một Redis primary P và hai replicas R1/R2, đã được cấp ACL/TLS tương ứng. Không thử failover cưỡng bức, thay ACL hoặc chặn network trên production nếu chưa có change plan.

### 20.1. Test A — Discovery hợp lệ

**Điều kiện:** user `sentinel-discovery` chỉ có quyền đọc topology.

Từ Java hoặc redis-cli qua TLS:

```redis
SENTINEL get-master-addr-by-name mymaster
```

**Mong đợi:** trả host/port primary; TLS/ACL đều thành công; hostname trả về kết nối được với certificate Redis phù hợp.

### 20.2. Test B — Discovery không được điều phối failover

Với user discovery bị giới hạn, thử **trong Redis test**:

```redis
SENTINEL failover mymaster
```

**Mong đợi:** `NOPERM` và không có thay đổi topology. Trước khi chạy phải xác nhận ACL đã chặn quyền; nếu không chắc, **không thử lệnh** vì nó có thể trigger failover thật.

### 20.3. Test C — Sai Redis monitor credential

Trong Redis test cô lập, mô phỏng một Sentinel không còn credential hợp lệ để kết nối P:

```text
S1 -> P: AUTH user/password incorrect
S1 -> P: unable to monitor
```

**Mong đợi:** log xác thực thất bại và trạng thái monitor suy giảm. Không coi việc S1 còn `PING` được trên port 26379 là bằng chứng Sentinel điều phối failover được.

Khôi phục credential theo quy trình, kiểm tra lại P/R1/R2 và các peers.

### 20.4. Test D — Thiếu channel __sentinel__:hello

Đặt user monitor thiếu quyền Pub/Sub cho channel hello **trong môi trường test**.

**Mong đợi:** có lỗi ACL cho publish/subscribe, Sentinel discovery không đầy đủ hoặc peers/topology không cập nhật. Sau khi khôi phục quyền chính xác `&__sentinel__:hello`, theo dõi thông báo hello và peer discovery trở lại.

Không công bố hoặc thử payload HELLO giả: mục tiêu là kiểm tra permission, không khai thác kênh nội bộ.

### 20.5. Test E — Không cho application publish hello

Tạo user `app-redis` chỉ có quyền GET/SET trên namespace test, không có quyền channel hello.

**Mong đợi:** các thao tác dữ liệu được phép; nỗ lực publish tới `__sentinel__:hello` bị **NOPERM**. Không cần gửi payload đặc biệt; có thể kiểm tra ACL theo cách an toàn và đối chiếu với kết quả từ Redis test.

### 20.6. Test F — TLS thiếu certificate client

Nếu Redis/Sentinel yêu cầu mTLS:

1. Kết nối TLS với CA tin cậy, **không gửi client cert** từ một test client.
2. Kết nối lại với client cert/key hợp lệ.

**Mong đợi:** lần đầu bị từ chối tại TLS handshake; lần sau vượt TLS và tiếp tục được kiểm tra ACL. Đây là hai lớp xác thực khác nhau.

### 20.7. Test G — Hostname mismatch

Tạo tình huống kiểm thử certificate có SAN `DNS:redis-primary.internal` nhưng client dùng `10.20.0.10` mà certificate **không có IP SAN**.

**Mong đợi:** client có hostname verification đầy đủ từ chối connection; kết nối bằng hostname hợp lệ hoạt động. Cần sửa announce/DNS/cert thay vì tắt validation.

### 20.8. Test H — Failover và role mới

Trong test có quyền, dùng quy trình failover đã được quản lý để promote R1.

Kiểm chứng:

- S1/S2/S3 vẫn đạt quorum và liên lạc được sau auth/TLS.
- Java discovery nhận địa chỉ primary mới R1.
- Java kết nối R1 qua TLS và `app-redis` credential.
- Các replica còn lại nối tới R1 với `masteruser`/`masterauth` và `tls-replication yes`.
- Sentinel vẫn có quyền giám sát/điều phối với mọi node sau đổi vai trò.

Nếu test chỉ chạy tới bước “Sentinel báo R1 là primary” mà không thử đường Java và replication, chưa đủ để kết luận truy cập sau failover an toàn.

### 20.9. Test I — Rotate secret theo pha

Trong test, tạo user/secret mới, cấp trên mọi endpoint, chuyển clients, xác minh reconnect, rồi thu hồi secret cũ. **Mong đợi:** không mất discovery và quorum quá thời gian cho phép; secret cũ không còn dùng được sau khi kết thúc overlap.

### 20.10. Test J — Mất Sentinel nhưng còn quorum

Chủ động dừng S3 trong test. Với S1/S2 vẫn kết nối nhau và đáp ứng yêu cầu quorum/majority, client có thể khám phá primary qua các Sentinel còn lại. Nếu S1/S2 không thể kết nối do TLS/credential, bài kiểm thử phải **thất bại**, không được xem S3 chết là nguyên nhân duy nhất.

### 20.11. Ma trận kết quả kiểm thử

| Case | ACL | TLS | Discovery | Failover | Kết quả mong đợi |
| --- | --- | --- | --- | --- | --- |
| A: discovery đúng | Pass | Pass | Pass | Không kích hoạt | Lấy đúng primary |
| B: user hạn chế | Deny quyền failover | Pass | Pass | Không được phép | NOPERM |
| C: monitor secret sai | Fail | TLS có thể pass | Suy giảm | Không đáng tin | Alert auth |
| D: hello channel bị chặn | Fail channel | Pass | Suy giảm | Có rủi ro | Alert ACL |
| E: app publish hello | Deny | Pass | Không ảnh hưởng | Không ảnh hưởng | NOPERM |
| F: thiếu client cert | Chưa tới ACL | Fail | Fail | — | Handshake reject |
| G: SAN sai | Chưa tới ACL | Fail identity | Fail | — | Hostname reject |
| H: failover R1 | Pass | Pass | Pass | Pass | Java vào R1 an toàn |
| I: rotation | Pass sau migrate | Pass | Pass | Không mất quorum | Thu hồi secret cũ |
| J: mất S3 | Pass | Pass | Pass | Theo quorum/majority | S1/S2 tiếp tục |

Trong bảng, các trạng thái là **kỳ vọng kiểm thử**; không phải log thực tế đã đo.

## 21. Checklist khai báo ACL theo từng node

Đây là bảng dùng khi review deployment nhiều instance:

| Node | Redis monitor user | Redis replica user | App data user | Sentinel mesh user | Sentinel discovery user |
| --- | --- | --- | --- | --- | --- |
| Redis P | **Có** | **Có** (cho replica nối vào) | **Có** | Không | Không |
| Redis R1 | **Có** | **Có** (nếu được promote) | **Có** | Không | Không |
| Redis R2 | **Có** | **Có** (nếu được promote) | **Có** | Không | Không |
| Sentinel S1 | Không | Không | Không | **Có** | **Có** |
| Sentinel S2 | Không | Không | Không | **Có** | **Có** |
| Sentinel S3 | Không | Không | Không | **Có** | **Có** |

Mục tiêu là tránh kiểu cấu hình “thử trên primary, quên replica” hoặc “thêm user discovery trên Redis data node, tưởng Sentinel cũng có user đó”.

### 21.1. Kiểm tra máy chủ trước khi rollout

Trên Redis data nodes:

```redis
ACL GETUSER redis-sentinel-monitor
ACL GETUSER redis-replica
ACL GETUSER app-redis
INFO replication
```

Trên Sentinel endpoints:

```redis
ACL GETUSER sentinel-mesh-admin
ACL GETUSER sentinel-discovery
SENTINEL master mymaster
SENTINEL ckquorum mymaster
```

Các lệnh trên cần được chạy bằng **tài khoản quản trị riêng**, với logs đã ẩn dữ liệu nhạy cảm. Kết quả có `NOPERM` với account application chỉ đọc là đúng kỳ vọng.

### 21.2. ACL persistence

Nếu ACL được quản lý bằng một **ACL file**, sau khi chỉnh user qua runtime `ACL SETUSER` cần dùng quy trình lưu/đồng bộ phù hợp, chẳng hạn `ACL SAVE` khi đã cấu hình `aclfile`. `CONFIG REWRITE` không thay thế `ACL SAVE` cho ACL file độc lập.

Không mặc định mọi user được tạo bằng lệnh runtime tự tồn tại sau reboot. Sentinel rewrite configuration state và ACL persistence là **hai cơ chế quản lý cần được kiểm tra riêng**.

## 22. Bài tập vận dụng

### Bài 1 — Phân biệt hai auth-pass

`sentinel auth-pass mymaster SECRET_A` và `sentinel sentinel-pass SECRET_B` dùng để đăng nhập vào đâu?

**Đáp án:** `SECRET_A` cho Sentinel đăng nhập Redis primary/replicas của `mymaster`; `SECRET_B` cho Sentinel đăng nhập **các Sentinel khác** trong ACL mesh mode.

### Bài 2 — User discovery

Ứng dụng chỉ cần tìm primary, có nên dùng `sentinel-mesh-admin` với `+@all` không?

**Đáp án:** Không. Cấp user discovery giới hạn lệnh `SENTINEL get-master-addr-by-name` và các lệnh client thực sự cần.

### Bài 3 — Replica auth

Replica R không thể kết nối primary do `WRONGPASS`. Sửa `sentinel auth-pass` trên Sentinel có giải quyết trực tiếp không?

**Đáp án:** Không. Cần kiểm tra `masteruser`/`masterauth` trên replica và ACL user tương ứng ở primary.

### Bài 4 — Mật khẩu Redis đúng nhưng Java không tìm được master

Application có `app-redis` credential hợp lệ nhưng không kết nối được Sentinel vì `NOAUTH`. Lỗi ở đâu?

**Đáp án:** Đường Java → Sentinel thiếu Sentinel discovery credential hoặc chưa xác thực. Data credential không tự cấp quyền cho Sentinel port.

### Bài 5 — mTLS

Redis bật `tls-auth-clients yes`, Java có password đúng nhưng không có certificate client. Có thể `AUTH` trước để vượt không?

**Đáp án:** Không. TLS handshake phải thành công trước khi Redis xử lý lệnh AUTH/ACL.

### Bài 6 — TLS outbound của Sentinel

Sentinel có `tls-port 26379` nhưng không bật `tls-replication yes`. Có thể kết luận Sentinel đã dùng TLS cho Redis/peers chưa?

**Đáp án:** Không. Redis docs yêu cầu xét `tls-replication` cho các outbound links Sentinel.

### Bài 7 — Failover và SAN

Certificate R1 có SAN chỉ cho `redis-replica-1.internal` nhưng Sentinel trả IP `10.20.0.11` khi R1 được promote. Java kiểm tra hostname sẽ ra sao?

**Đáp án:** Có thể từ chối TLS vì certificate không có IP SAN tương ứng; sửa certificate/announce-hostnames/DNS.

### Bài 8 — ACL hello channel

Vì sao chỉ tài khoản Sentinel monitor được publish `__sentinel__:hello`?

**Đáp án:** Sentinel sử dụng thông tin HELLO để khám phá topology, không có xác thực độc lập cho nội dung. Quyền publish rộng có thể cho phép giả mạo thông tin discovery.

### Bài 9 — Nơi tạo ACL

Tạo `sentinel-discovery` trên primary P có tự tạo user trên S1/S2/S3 không?

**Đáp án:** Không. Redis data nodes và Sentinel endpoints có ACL riêng.

### Bài 10 — Hai bộ credential Jedis

Trong `RedisSentinelClient`, `clientConfig` và `sentinelClientConfig` dùng cho những endpoint nào?

**Đáp án:** `clientConfig` cho Redis data nodes; `sentinelClientConfig` cho Sentinels.

### Bài 11 — Password-only Sentinel

Vì sao các Sentinel dùng `requirepass` kiểu legacy thường phải có cùng password?

**Đáp án:** Mật khẩu `requirepass` dùng cho incoming client và cũng được Sentinel dùng để xác thực tới peer Sentinels.

### Bài 12 — ACL migration

Có nên `ACL SETUSER default off` trước khi các Sentinel peer đã chuyển sang user mesh mới không?

**Đáp án:** Không. Có thể làm mesh mất liên lạc; cần tạo/test user mới, chuyển kết nối, xác minh quorum rồi mới vô hiệu mode cũ.

### Bài 13 — TLS và mạng

Sentinel listener có `port 26379` và `tls-port 26380`. Có chắc mọi kết nối đã TLS không?

**Đáp án:** Không. `port 26379` vẫn tiếp nhận TCP plaintext; nếu yêu cầu TLS-only thì cần `port 0` và network policy phù hợp.

### Bài 14 — DNS sau failover

Vì sao cần kiểm tra tên host trả về bởi `SENTINEL get-master-addr-by-name`, không chỉ hostname đầu vào của ứng dụng?

**Đáp án:** Client sẽ kết nối **primary được Sentinel trả về**; hostname/IP đó phải resolve được và khớp certificate mới sau failover.

### Bài 15 — ACL LOG

Java đã auth vào Sentinel nhưng `SENTINEL replicas mymaster` trả `NOPERM`. Nên kiểm tra nguồn nào?

**Đáp án:** ACL trên Sentinel và `ACL LOG`/`ACL GETUSER` của user discovery. Không chỉnh ACL trên Redis primary để chữa quyền này.

### Bài 16 — Tính sẵn sàng

S1/S2/S3 đều có certificate/ACL tốt nhưng Redis data nodes chỉ cho Sentinel monitor trên P, không cho trên R. Khi failover có thể xảy ra gì?

**Đáp án:** Sentinel có thể không giám sát/quản lý replica đầy đủ hoặc không điều phối được khi R lên primary; cần cấu hình user monitor trên mọi node có thể đổi vai trò.

### Bài 17 — Rotation

Khi thay secret của Sentinel discovery, có bắt buộc thay mật khẩu Redis replication không?

**Đáp án:** Không. Đây là các danh tính/luồng riêng, nên rotation có thể độc lập, miễn client/reconnect được cập nhật đúng.

### Bài 18 — Source of truth

Sentinel đã failover thành công, có bảo đảm mọi write trước đó được giữ nguyên không?

**Đáp án:** Không. Replication Redis chủ yếu bất đồng bộ; bảo mật kết nối, quorum Sentinel và failover không đồng nghĩa zero-loss transaction.

## 23. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “Bảo mật port Redis 6379 là đã bảo mật Sentinel” | Sentinel `26379` là một endpoint khác |
| “Một password dùng cho tất cả kết nối là đơn giản nhất” | Tăng blast radius, khó least privilege và rotation |
| “`sentinel auth-user` là user client đăng nhập Sentinel” | Đó là user Sentinel dùng để đăng nhập **Redis data nodes** |
| “`sentinel sentinel-user` là user Redis primary” | Đó là user inter-Sentinel |
| “Replica dùng password của Sentinel monitor” | Replica dùng `masteruser/masterauth` riêng |
| “User ACL tạo trên Redis sẽ tự xuất hiện ở Sentinel” | Hai process có ACL độc lập |
| “Cấp `allchannels` cho app không sao” | Có thể mở quyền tới `__sentinel__:hello` và làm hỏng trust của discovery |
| “TLS thay thế ACL” | TLS bảo vệ đường truyền/peer, ACL kiểm soát lệnh/key/channel |
| “Bật `tls-port` là mọi link đã mã hóa” | Cần xét `port 0`, `tls-replication yes` và client TLS |
| “Có đúng CA là không cần hostname verification” | CA hợp lệ nhưng certificate không đúng endpoint vẫn nguy hiểm |
| “Sentinel trả IP nào thì TLS phải chấp nhận IP ấy” | Cert phải có SAN phù hợp hoặc announcement cần sửa |
| “Chỉ cần check PING là biết failover hoạt động” | Cần kiểm tra role, discovery, quorum, permission quản trị và reconnect |
| “Quay secret bằng cách đổi một node trước, rồi xóa user cũ ngay” | Có thể làm peer/discovery outage |
| “Đổi file cert thì connection cũ tự dùng cert mới” | Tùy reload/reconnect của Redis/client và phiên bản |
| “Sentinel quorum làm ghi Redis đồng bộ và không mất” | Sentinel điều phối failover; replication vẫn bất đồng bộ |

## 24. Checklist trước khi triển khai Sentinel bảo mật

- [ ] Liệt kê toàn bộ Redis data nodes, Sentinel instances, ports, DNS names và failure domains.
- [ ] Xác minh Redis/Sentinel version hỗ trợ ACL/TLS cần dùng.
- [ ] Có ít nhất ba Sentinel độc lập cho topology HA khi phù hợp.
- [ ] Tách danh tính Sentinel monitor, Sentinel mesh, application discovery, application data và replica replication.
- [ ] Tạo `redis-sentinel-monitor` đúng quyền trên mọi primary/replica, kể cả node có thể promote.
- [ ] Thiết lập `sentinel auth-user/auth-pass` theo **master group** trên tất cả Sentinel.
- [ ] Chỉ cho Sentinel monitor truy cập `__sentinel__:hello`; audit mọi user khác kể cả `default`.
- [ ] Định nghĩa và thử inter-Sentinel user `sentinel sentinel-user/pass` trước khi tắt default user.
- [ ] Có user `sentinel-discovery` quyền chỉ đọc topology, không có quyền FAILOVER/RESET/CONFIG/ACL admin.
- [ ] Đảm bảo `requirepass` legacy và ACL mode không bị pha trộn tùy tiện trên cùng mesh.
- [ ] Nếu có replica ACL, `masteruser/masterauth` và user `+psync +replconf +ping` hợp lệ sau failover.
- [ ] Giới hạn network tới port Redis/Sentinel bằng firewall/NetworkPolicy, không mở public.
- [ ] Bật TLS cho Redis data nodes, Sentinel listener và các outbound links bằng `tls-replication yes`.
- [ ] Nếu yêu cầu TLS-only, kiểm tra `port 0` và listener TLS thực sự.
- [ ] Nếu yêu cầu mTLS, mọi client/peer có cert/key hợp lệ và đúng CA.
- [ ] Cert/SAN khớp DNS/IP được Sentinel **thực sự announce**, kể cả primary mới.
- [ ] Kiểm tra `resolve-hostnames`/`announce-hostnames` và khả năng client xử lý hostname.
- [ ] Kiểm tra NAT/port mapping/announce-ip/announce-port và connect hai chiều giữa peers.
- [ ] Java có **hai Jedis client configs** riêng cho Sentinel và Redis, có truststore/keystore đúng.
- [ ] Kiểm thử ứng dụng sau failover, không chỉ kết nối tới primary ban đầu.
- [ ] Có secret manager và quy trình rotate user/password/certificate theo từng pha, có rollback.
- [ ] Không đặt password/private key trong Git, command-line logs, metrics hoặc artifact công khai.
- [ ] File `sentinel.conf` writable cho Sentinel nhưng được bảo vệ khỏi đọc bởi user không có quyền.
- [ ] ACL persistence qua file/runtime được kiểm tra sau restart và sau failover.
- [ ] Có giám sát auth errors, ACL denied, TLS handshake failures, certificate expiry và peer count/quorum.
- [ ] Có kiểm thử negative quyền discovery và quyền truy cập channel hello.
- [ ] Đã test TLS/ACL giữa S1/S2/S3, từ Sentinel tới P/R và từ app tới primary sau promote.
- [ ] Hiểu TLS/ACL bảo vệ kết nối **không** bảo đảm mọi write tồn tại qua failover.

**Ghi nhớ:** Redis Sentinel có **nhiều ranh giới tin cậy**. `sentinel auth-user/auth-pass` dùng cho Sentinel kết nối Redis data nodes; `sentinel sentinel-user/sentinel-pass` dùng cho các Sentinel xác thực lẫn nhau; ứng dụng cần **credential Sentinel discovery và credential Redis data riêng**; replica cần bộ replication credentials của nó. TLS phải được bật **trên mọi đường truyền**, đặc biệt `tls-replication yes`, và hostname/SAN phải còn đúng **sau khi đổi primary**. Quyền publish tới `__sentinel__:hello` cần khóa nghiêm ngặt. Cấu hình đạt yêu cầu không chỉ khi `PING` thành công, mà khi **discovery, failover, reconnect, ACL, TLS và quy trình rotation đều được kiểm thử**.

## Tài liệu tham khảo

- [Redis — High availability with Sentinel: authentication, ACL, peers, Docker và hostname](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis — TLS: port, certificates, replication và Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/)
- [Redis — ACL: users, key/channel permissions, persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis — AUTH: username/password trên connection](https://redis.io/docs/latest/commands/auth/)
- [Redis — ACL SETUSER: định nghĩa user và quyền](https://redis.io/docs/latest/commands/acl-setuser/)
- [Redis — ACL LOG: điều tra lệnh/channel bị từ chối](https://redis.io/docs/latest/commands/acl-log/)
- [Redis — SENTINEL get-master-addr-by-name](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/)
- [Redis — SENTINEL ckquorum](https://redis.io/docs/latest/commands/sentinel-ckquorum/)
- [Redis — Jedis Connect: RedisSentinelClient và cấu hình credential riêng](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Redis — Jedis TLS, truststore và keystore](https://redis.io/docs/latest/develop/clients/jedis/connect/#connect-to-your-production-redis-with-tls)
- [Jedis — TLS hostname verification khi nâng lên v8](https://redis.github.io/jedis/migration-guides/v7-to-v8/)
