# Địa chỉ lắng nghe, cổng dịch vụ và protected mode trong Redis

> **Chương:** Cài đặt và cấu hình  
> **Phạm vi:** Redis Open Source chạy trên máy cá nhân, máy chủ Linux, container hoặc mạng riêng; các thiết lập `bind`, `port`, `protected-mode` và mối quan hệ với firewall, xác thực, TLS, Redis client. Các triển khai Redis Cloud/managed service có giao diện và quyền cấu hình khác nhau.

Redis là hệ thống dữ liệu khóa–giá trị thường được ứng dụng dùng làm cache, lưu session, bảng xếp hạng, hàng đợi và dữ liệu cần truy cập nhanh. Để ứng dụng Java hay một dịch vụ khác truy cập được Redis, trước tiên Redis phải **lắng nghe đúng địa chỉ IP và cổng**, đường mạng phải thông, rồi kết nối phải vượt qua các cơ chế bảo vệ. Cấu hình mạng sai có thể khiến ứng dụng không kết nối được; cấu hình quá rộng có thể làm dữ liệu và lệnh quản trị Redis bị truy cập ngoài dự kiến.

Kết thúc bài học, bạn có thể:

- Phân biệt **địa chỉ Redis lắng nghe**, **địa chỉ client kết nối** và **cổng dịch vụ**.
- Cấu hình Redis chỉ nhận kết nối local hoặc từ một mạng riêng được chọn.
- Giải thích protected mode hoạt động khi nào, tại sao nó không thay thế được firewall và xác thực.
- Đọc kết quả `CONFIG GET`, `PING`, trạng thái socket và thông báo lỗi để khoanh vùng sự cố kết nối.
- Nhận biết tác động của container, IPv4/IPv6, Redis Cluster và TLS đến địa chỉ/cổng kết nối.

## 1. Ba lớp cần phân biệt

Một kết nối Redis qua TCP có ba khía cạnh liên quan nhưng không đồng nhất:

| Khái niệm | Quyết định điều gì? | Ví dụ |
| --- | --- | --- |
| **Listening address** (`bind`) | Redis tạo socket TCP trên địa chỉ IP nào của **máy chạy Redis** | `127.0.0.1`, `10.20.0.15` |
| **Listening port** (`port`) | Redis nhận kết nối TCP thường trên số cổng nào | `6379`, `6380` |
| **Protected mode** (`protected-mode`) | Lớp bảo vệ mặc định để hạn chế truy vấn từ bên ngoài khi Redis có cấu hình không an toàn | `yes` hoặc `no` |

Ví dụ, một tiến trình Redis đang chạy ở máy có IP riêng `10.20.0.15` và cấu hình:

```conf
bind 127.0.0.1 10.20.0.15
port 6379
protected-mode yes
```

Nó có thể tạo socket tại **127.0.0.1:6379** và **10.20.0.15:6379** nếu các địa chỉ này tồn tại và cổng còn trống. Client cùng máy có thể kết nối bằng `127.0.0.1:6379`; client thuộc mạng riêng được cho phép có thể kết nối bằng `10.20.0.15:6379` nếu mạng và các lớp bảo vệ phía sau cho phép.

**`bind` nhận địa chỉ của server, không phải danh sách IP của client được phép.** Nếu muốn chỉ cho phép ứng dụng tại `10.20.0.30` kết nối, phải dùng firewall, security group, network policy hoặc cơ chế truy cập mạng phù hợp. Không viết `bind 10.20.0.30` trên máy Redis `10.20.0.15`, vì máy chủ không sở hữu địa chỉ đó.

### 1.1. Đường đi của một kết nối

```mermaid
flowchart TD
    A[Ứng dụng / redis-cli] --> B{DNS và đường mạng đến server?}
    B -->|Không| F1[Không định tuyến được hoặc timeout]
    B -->|Có| C{Redis có socket lắng nghe trên IP:port?}
    C -->|Không| F2[Connection refused hoặc timeout do lọc mạng]
    C -->|Có| D{Firewall / security group cho phép?}
    D -->|Không| F3[Connection timeout / blocked]
    D -->|Có| E{Yêu cầu TLS đúng cấu hình?}
    E -->|Không| F4[Lỗi bắt tay TLS / giao thức]
    E -->|Có| G{Protected mode cho phép truy vấn?}
    G -->|Không| F5[DENIED protected mode]
    G -->|Có| H{Xác thực và ACL hợp lệ?}
    H -->|Không| F6[NOAUTH / WRONGPASS / NOPERM]
    H -->|Có| I[Redis xử lý lệnh]
```

Sơ đồ là **mô hình chẩn đoán theo lớp**, không khẳng định thứ tự thực thi nội bộ tuyệt đối của Redis, TLS và hệ điều hành. Điều quan trọng là: thấy cổng đang mở chưa có nghĩa đã được phép gửi lệnh Redis.

## 2. `bind`: Redis lắng nghe ở địa chỉ nào?

Địa chỉ trong `bind` quyết định những giao diện mạng mà Redis cố gắng tạo socket. Các giá trị thường gặp:

| Địa chỉ | Ý nghĩa | Tình huống |
| --- | --- | --- |
| `127.0.0.1` | Loopback IPv4, truy cập từ cùng không gian mạng của tiến trình Redis | Phát triển local, Redis và ứng dụng chạy cùng host |
| `::1` | Loopback IPv6 | Client kết nối qua IPv6 trên cùng host |
| `10.20.0.15` | Một IP riêng thuộc giao diện mạng của máy chủ | Dịch vụ cần truy cập Redis qua mạng riêng |
| `0.0.0.0` | Mọi địa chỉ IPv4 khả dụng của tiến trình | Chỉ khi thực sự cần lắng nghe mọi giao diện và đã giới hạn truy cập bằng lớp mạng |
| `::` | Mọi địa chỉ IPv6 tương ứng | Phải kiểm tra cả chính sách truy cập IPv6 |

Ví dụ chỉ cho truy cập qua loopback IPv4:

```conf
bind 127.0.0.1
port 6379
protected-mode yes
```

Ví dụ ứng dụng ở mạng riêng cần truy cập Redis:

```conf
bind 127.0.0.1 10.20.0.15
port 6379
protected-mode yes
```

Chỉ dùng địa chỉ `10.20.0.15` khi **máy chạy Redis thực sự có IP đó**. Trên host có hai giao diện, bind vào một địa chỉ giới hạn socket tới đúng giao diện tương ứng; nếu host đổi IP, cấu hình có thể cần cập nhật. Trong một số bản Redis, cấu hình mẫu sử dụng dạng `bind 127.0.0.1 -::1`, dấu `-` chỉ ra địa chỉ IPv6 tùy chọn: Redis có thể tiếp tục nếu địa chỉ tùy chọn không khả dụng. Để dùng cú pháp này, phải kiểm tra file cấu hình của đúng phiên bản đang chạy.

**Không mặc định coi việc xóa dòng `bind` là đồng nghĩa với chỉ lắng nghe local.** Khi không có ràng buộc `bind`, Redis có thể lắng nghe trên nhiều giao diện; protected mode có thể vẫn chặn truy vấn bên ngoài trong một số điều kiện. Tập socket thực tế phải được xác minh từ tiến trình đang chạy và công cụ hệ điều hành.

### 2.1. `localhost` là local của tiến trình nào?

`127.0.0.1` trong ứng dụng Java trỏ đến **chính máy hoặc network namespace nơi Java chạy**:

- Nếu Redis và ứng dụng chạy trực tiếp trên cùng máy, `127.0.0.1` thường phù hợp.
- Nếu Java nằm trong container riêng còn Redis nằm trên host hay container khác, `127.0.0.1` của Java **không** trỏ đến Redis bên ngoài container đó.
- Nếu Java và Redis là các Pod khác nhau trên Kubernetes, client thường truy cập qua DNS của Service và cổng Service; Redis phải lắng nghe trên giao diện phù hợp bên trong Pod.
- Nếu Redis chỉ bind vào `127.0.0.1` **bên trong container riêng**, việc publish cổng ở host chưa chắc giúp container khác truy cập được tiến trình đó.

Đừng suy địa chỉ từ tên host. Hãy xác định container/host/Pod nào chạy Redis, giao diện nào có IP, địa chỉ nào được định tuyến từ client và chính sách mạng nào áp dụng.

## 3. `port`: cổng TCP của Redis

Mặc định, Redis Open Source thường dùng cổng **6379** cho kết nối client TCP không mã hóa (trừ khi cấu hình hoặc dịch vụ triển khai thay đổi). Bạn có thể chọn cổng khác, ví dụ:

```conf
bind 127.0.0.1
port 6380
protected-mode yes
```

Một client đang kết nối đến `127.0.0.1:6379` sẽ không tự động tìm thấy server đã chuyển sang `6380`. Khi đổi cổng phải cập nhật đúng endpoint trong `redis-cli`, cấu hình ứng dụng Java, health check, firewall và phương thức publish cổng của container.

Trong file cấu hình Redis:

```conf
port 0
```

giúp vô hiệu hóa cổng TCP **không TLS**. Đây không nhất thiết là tắt mọi kết nối Redis: Redis có thể vẫn hoạt động qua Unix socket hoặc cổng TLS nếu cấu hình tương ứng. Giá trị `port 0` hữu ích trong một số triển khai TLS-only hoặc Unix-socket-only, nhưng cần xác minh đường truy cập quản trị trước khi áp dụng.

### 3.1. Phân biệt cổng Redis, TLS, Sentinel và Cluster

| Loại kết nối | Cổng điển hình | Ghi chú |
| --- | --- | --- |
| Redis client TCP thường | `6379` | Có thể đổi bằng `port` |
| Redis client TLS | Theo cấu hình `tls-port` | Không có nghĩa mọi Redis đều bật TLS sẵn; TLS yêu cầu chứng chỉ và hỗ trợ phù hợp |
| Redis Sentinel | `26379` | Cổng mặc định của tiến trình Sentinel, không phải cổng client của Redis data node |
| Redis Cluster bus | Thường là cổng client + `10000` (ví dụ `16379`) | Dành cho các nút cluster trao đổi nội bộ; có thể cấu hình khác theo phiên bản |

Khi triển khai Redis Cluster, mở cổng client thôi có thể chưa đủ để các nút trao đổi trạng thái. Ngược lại, **không mở cluster bus hoặc Sentinel ra Internet** chỉ vì ứng dụng đang kết nối cổng 6379. Cần thiết kế cho đúng loại lưu lượng và phạm vi mạng.

### 3.2. Vì sao đổi cổng không phải cơ chế bảo mật?

Chuyển từ `6379` sang cổng khác có thể giúp tránh xung đột dịch vụ và đáp ứng yêu cầu vận hành. Nó không xác thực client, không mã hóa dữ liệu và không tạo giới hạn địa chỉ truy cập. Người quét mạng vẫn có thể tìm thấy cổng đang mở. Việc bảo vệ cần dựa trên phạm vi lắng nghe, chính sách mạng, ACL và TLS khi phù hợp.

## 4. `protected-mode`: mục đích và điều kiện kích hoạt

Redis có **protected mode** từ Redis 3.2, với cấu hình thường gặp:

```conf
protected-mode yes
```

Mục đích của cơ chế này là giảm nguy cơ một Redis chạy với cấu hình mặc định thiếu bảo vệ bị truy cập từ máy khác. Theo tài liệu Redis, trường hợp tiêu biểu dẫn tới chế độ chặn là **không chỉ định `bind` hạn chế giao diện**, **default user không có mật khẩu** và **protected mode bật**. Redis chỉ xử lý truy vấn từ địa chỉ loopback (`127.0.0.1` hoặc `::1`) trong trường hợp đó; client từ máy khác có thể nhận lỗi `DENIED Redis is running in protected mode...` rồi bị ngắt kết nối.

Đây là **cơ chế phòng vệ cuối cùng cho cấu hình mặc định**, không phải danh sách địa chỉ được phép, không mã hóa lưu lượng, cũng không thay thế xác thực. Nếu bạn chủ động cấu hình Redis bind vào giao diện mạng rộng hoặc cấu hình xác thực, hành vi hạn chế kết nối của protected mode có thể thay đổi. Vì vậy **giữ `protected-mode yes` không bảo đảm một Redis bind trên địa chỉ công cộng được an toàn**.

### 4.1. Bảng tình huống cần nhớ

| Tình huống | Điều thường xảy ra | Kết luận vận hành |
| --- | --- | --- |
| `bind 127.0.0.1`, `port 6379` | Socket chỉ nhận kết nối loopback IPv4 | Phù hợp khi chỉ truy cập trên cùng host |
| Không giới hạn bind, protected mode bật, default user không mật khẩu | Redis có thể chấp nhận TCP từ ngoài nhưng trả `DENIED` cho truy vấn | Cần cấu hình chặt lại, không xem `DENIED` là giải pháp triển khai |
| `bind` vào IP riêng/công khai và `protected-mode yes` | Redis có thể xử lý client ngoài loopback tùy cấu hình và ACL | Bắt buộc bảo vệ bằng firewall, xác thực và TLS thích hợp |
| `protected-mode no` và lắng nghe rộng mà không có xác thực | Có nguy cơ truy cập và thực thi lệnh trái phép | Cấu hình nguy hiểm, tuyệt đối không dùng cho Redis có đường truy cập không tin cậy |
| Có ACL/password nhưng client không gửi thông tin đúng | Có thể nhận `NOAUTH` hoặc `WRONGPASS` | Kiểm tra danh tính và quyền ACL, không nới mạng bừa bãi |

Điểm dễ nhầm: **`DENIED`, `NOAUTH`, `Connection refused` là ba loại lỗi khác nhau.** Chúng xảy ra ở các lớp khác nhau nên cách sửa cũng khác nhau.

### 4.2. Protected mode không phải cơ chế xác thực

Redis mặc định trước khi cấu hình ACL thường có user `default` ở trạng thái cho phép truy cập không cần mật khẩu. Trong Redis 6 trở lên, ACL cho phép khai báo người dùng, mật khẩu và các quyền đọc/ghi trên nhóm lệnh hoặc tập key. Cơ chế `requirepass` vẫn tồn tại để tương thích nhưng là cách đặt mật khẩu cho `default` user; với nhiều dịch vụ, ACL theo từng user dễ áp dụng nguyên tắc ít quyền hơn.

Ví dụ minh họa ý tưởng trong một **ACL file được quản lý an toàn**:

```text
user default off
user app on >REPLACE_WITH_UNIQUE_RANDOM_PASSWORD ~app:* +@read +@write -@dangerous +ping
```

Quy tắc mẫu chỉ là điểm khởi đầu: cần kiểm tra chính xác tập lệnh ứng dụng sử dụng, các lệnh kết nối, quyền trên key/channel, hành vi của client và chính sách lưu secrets. Dòng `>...` trong ACL file chứa mật khẩu ở dạng văn bản; không commit mật khẩu thật vào repository hoặc đưa vào log. ACL cũng **không** mã hóa gói tin trên mạng: trong môi trường truyền qua mạng không hoàn toàn tin cậy, cần TLS.

### 4.3. Những thao tác cấu hình có thể gây nguy hiểm

Các hướng dẫn trên mạng đôi khi đề xuất tắt protected mode để “sửa” lỗi `DENIED`:

```conf
# Ví dụ lựa chọn rủi ro, KHÔNG khuyến nghị cho môi trường có truy cập mạng:
protected-mode no
```

Lệnh đó có thể làm giảm một lớp kiểm soát. Nếu client bên ngoài không kết nối được, cần tìm nguyên nhân theo lớp: địa chỉ bind, đường mạng, firewall, TLS và xác thực. **Không tự động tắt protected mode hoặc bind `0.0.0.0` trên máy có thể truy cập từ mạng công cộng.**

## 5. Hai cấu hình mẫu theo nhu cầu

### 5.1. Môi trường phát triển local

Khi cả Redis và ứng dụng chạy trên cùng máy, ta có thể tạo `redis.conf` riêng với nội dung:

```conf
# Redis chỉ nhận TCP trên loopback IPv4.
bind 127.0.0.1
port 6379
protected-mode yes
```

Khởi động Redis với file cấu hình đó, ví dụ trên hệ thống có `redis-server`:

```bash
redis-server /duong-dan-den/redis.conf
```

Và kiểm tra từ cùng host:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
```

Khi kết nối và xác thực được phép, Redis trả về `PONG`. Đây là kiểu triển khai thích hợp cho thử nghiệm lệnh String, Hash, Set, Sorted Set, Streams, TTL hoặc chương trình Java chạy cùng host.

Nếu hệ thống có Redis đang phục vụ người dùng, **không khởi động thêm một tiến trình chiếm cùng cổng**. Hãy dùng một instance thử nghiệm tách biệt ở cổng khác theo phần thực hành.

### 5.2. Ứng dụng truy cập Redis từ máy khác trong mạng riêng

Giả sử:

```text
Redis server:  10.20.0.15
Java service:  10.20.0.30
Mạng:         private network / VLAN / VPC
Port TCP:     6379
```

Cấu hình Redis minh họa:

```conf
bind 127.0.0.1 10.20.0.15
port 6379
protected-mode yes

# Cần tạo và quản lý ACL file với user/mật khẩu/quyền phù hợp.
aclfile /etc/redis/users.acl
```

Những điều kiện để cấu hình này thực sự phù hợp vận hành:

1. Server Redis sở hữu IP `10.20.0.15`; cấu hình file và chứng chỉ nếu có phải thuộc đúng máy/instance.
2. Firewall/security group trên Redis cho phép **đúng các IP hoặc subnet ứng dụng đáng tin cậy** đi đến TCP `6379`; chặn nguồn khác.
3. ACL file tồn tại, được bảo vệ quyền đọc và có cấu hình user hoạt động đúng với quyền ứng dụng cần. Chỉ bật `aclfile` khi sẵn sàng cung cấp file hợp lệ.
4. Nếu dữ liệu đi qua môi trường cần mã hóa truyền tải, dùng Redis TLS hoặc kênh mã hóa được quản trị phù hợp, thay vì gửi password hoặc dữ liệu nhạy cảm qua TCP thuần.
5. Redis có cơ chế bảo vệ vận hành khác như giới hạn bộ nhớ, lưu bền, sao lưu, giám sát và phân quyền người vận hành theo yêu cầu hệ thống.

Trên máy Java, endpoint để client kết nối là `10.20.0.15:6379`, **không phải** `127.0.0.1:6379`. Khi có ACL, client phải gửi user/password chính xác. Không ghi user/password thật trong ví dụ cấu hình chung; sử dụng secret manager hoặc biến môi trường được kiểm soát phù hợp với hạ tầng.

### 5.3. Nếu cần TLS

Redis có hỗ trợ TLS trong các bản build/bản phân phối được cấu hình phù hợp. Các tham số liên quan thường gồm `tls-port`, `tls-cert-file`, `tls-key-file`, `tls-ca-cert-file`, `tls-auth-clients`. Có thể tắt cổng TCP không mã hóa bằng `port 0` khi đã thiết lập một endpoint TLS đúng cách:

```conf
bind 10.20.0.15
port 0
tls-port 6380
tls-cert-file /etc/redis/tls/server.crt
tls-key-file /etc/redis/tls/server.key
tls-ca-cert-file /etc/redis/tls/ca.crt
protected-mode yes
```

Đây là **khung tham số**, chưa phải cấu hình production hoàn chỉnh: cần quyết định xác thực bằng chứng chỉ client hay ACL, cấu hình `tls-auth-clients`, cấp phát/chuyển đổi chứng chỉ, quyền trên khóa riêng, xác minh tên chứng chỉ, chính sách mạng và khả năng TLS của Redis client. Đặc biệt, `port 0` làm client TCP thuần tại cổng cũ không thể kết nối.

## 6. Quan sát cấu hình có hiệu lực

Đọc `redis.conf` giúp biết người triển khai **dự định** gì. Nhưng Redis có thể được khởi động bằng file khác, override từ dòng lệnh, hoặc một số tham số đã được thay đổi trong runtime. Hãy kiểm tra giá trị thực tế ngay trên tiến trình cần chẩn đoán.

### 6.1. Kiểm tra bằng `redis-cli`

Từ một host được phép kết nối và với tài khoản có quyền đọc cấu hình:

```redis
CONFIG GET bind
CONFIG GET port
CONFIG GET protected-mode
CONFIG GET tls-port
```

Các lệnh `CONFIG GET` đọc giá trị Redis đang sử dụng; nếu ACL hạn chế lệnh quản trị, cần tài khoản vận hành có quyền phù hợp. Tránh đưa thông tin nhạy cảm từ toàn bộ cấu hình hoặc ACL vào log/báo cáo công khai. Không nên dùng `CONFIG SET` để thay đổi tham số mạng một cách ngẫu hứng: có tham số chỉ đổi lúc khởi động, hoặc cần kế hoạch restart và cập nhật các client, firewall, health check. Một thay đổi runtime thành công cũng chưa chắc được lưu bền cho lần khởi động sau nếu không đồng bộ cấu hình.

### 6.2. Kiểm tra socket từ hệ điều hành

Trên Linux, có thể sử dụng:

```bash
ss -lntp | grep 6379
```

Ví dụ kết quả có thể là:

```text
LISTEN 0 511 127.0.0.1:6379 0.0.0.0:*
```

Điều đó chỉ ra tiến trình đang lắng nghe trên loopback IPv4. Nếu thấy `0.0.0.0:6379` hoặc `[::]:6379`, cần kiểm tra vì socket có thể tiếp nhận kết nối trên nhiều giao diện hơn. **Trạng thái LISTEN chưa chứng minh được firewall, protected mode hay ACL cho phép truy vấn.**

Trên Windows PowerShell, một cách xem listener là:

```powershell
Get-NetTCPConnection -LocalPort 6379 -State Listen
```

Với Docker hoặc Kubernetes, kiểm tra cả listener **bên trong container/Pod** lẫn cấu hình chuyển tiếp cổng/Service ở bên ngoài. Lệnh `docker ps` cho biết port mapping nhưng không thay thế kiểm tra bind thực tế trong tiến trình Redis.

### 6.3. Kiểm tra kết nối chủ động

Từ host Redis (local):

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
```

Từ host ứng dụng ở mạng riêng (nếu server cho phép và kết nối không yêu cầu TLS):

```bash
redis-cli -h 10.20.0.15 -p 6379 PING
```

Nếu Redis yêu cầu ACL/password, cần chỉ định username và nhập mật khẩu qua cơ chế an toàn, ví dụ với phiên bản `redis-cli` hỗ trợ `--askpass`:

```bash
redis-cli -h 10.20.0.15 -p 6379 --user app --askpass PING
```

Trong môi trường TLS, phải thêm đúng tùy chọn TLS và CA/chứng chỉ phù hợp, đồng thời kết nối đến cổng TLS đã cấu hình. Việc viết mật khẩu trực tiếp vào câu lệnh `--pass` hoặc `-a` có nguy cơ lộ qua lịch sử shell và thông tin tiến trình, nên tránh trong hướng dẫn vận hành thông thường.

## 7. Chẩn đoán sự cố theo thông báo nhận được

| Triệu chứng | Khả năng thường gặp | Kiểm tra ưu tiên |
| --- | --- | --- |
| `Connection refused` / `ECONNREFUSED` | Chưa có tiến trình nghe IP:port, Redis chưa chạy, bind không đúng hoặc chủ động từ chối TCP | Địa chỉ/cổng trong client, `ss` hoặc `Get-NetTCPConnection`, tiến trình Redis |
| `Connection timed out` | Không tới được server, firewall/security group lọc, sai route, NAT hoặc network policy | Routing, DNS, IP, security group/firewall, port mapping |
| `DENIED Redis is running in protected mode` | Truy vấn bị protected mode chặn khi kết nối ngoài loopback | `bind`, `protected-mode`, trạng thái default user; thiết kế quyền truy cập an toàn |
| `NOAUTH Authentication required` | Server yêu cầu xác thực, client chưa xác thực | User/password, cơ chế ACL và cấu hình client |
| `WRONGPASS` / `NOPERM` | Sai thông tin xác thực hoặc đã đăng nhập nhưng thiếu quyền | ACL user, quyền lệnh/key, secret đang dùng |
| TLS handshake/protocol error | Client và server khác chế độ TLS hoặc chứng chỉ/CA không khớp | `port`, `tls-port`, TLS flag, CA, chứng chỉ, hostname |
| Kết nối local được nhưng từ container/host khác không được | Hiểu sai `localhost`, bind loopback, NAT, publish port, network namespace | Endpoint theo góc nhìn client và socket thực tế của Redis |
| Redis chạy rồi nhưng `Address already in use` khi khởi động lần nữa | Một tiến trình đã dùng cùng IP:port | Xác định tiến trình sở hữu socket trước khi đổi cổng hoặc dừng dịch vụ |

Giả sử lập trình viên chạy `redis-cli -h 10.20.0.15 -p 6379 PING` và nhận `DENIED`. Việc kết nối TCP đã đạt đến Redis: tập trung xử lý protected mode và cấu hình truy cập hợp lệ. Ngược lại, nếu nhận `Connection refused`, chưa nên đổi password hay tắt protected mode, vì vấn đề có thể đang nằm ở listener hoặc kết nối TCP.

### 7.1. Khi `redis-cli PING` khác kết quả từ Java

Nếu `redis-cli` chạy trên server trả `PONG` nhưng Jedis/Lettuce trong một container lại timeout, hai client **không ở cùng điểm xuất phát mạng**. Một kiểm tra có giá trị phải được thực hiện từ chính môi trường nơi ứng dụng chạy, với cùng hostname, port, TLS và danh tính xác thực.

Ví dụ Jedis khi Redis và ứng dụng Java chạy cùng host và Redis chưa yêu cầu ACL:

```java
import redis.clients.jedis.JedisPooled;

public class RedisConnectivityCheck {
    public static void main(String[] args) {
        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            System.out.println(redis.ping()); // PONG nếu kết nối thành công
        }
    }
}
```

Đây là ví dụ tối giản để hiểu `host`/`port`. Trong hệ thống thật, client nên được cấu hình timeouts, TLS, ACL và pooling theo môi trường, qua cấu hình/secret an toàn thay vì hard-code thông tin nhạy cảm. Đối với Redis Cluster, client cần biết cách phân giải và truy cập những địa chỉ nút mà cluster quảng bá, không chỉ một endpoint đầu tiên.

## 8. Tác động của Docker, Kubernetes và NAT

Một mô hình phổ biến:

```text
Laptop/Host (127.0.0.1:6379)
        |
        | Host port mapping hoặc port-forward
        v
Container/Pod (IP nội bộ:6379)
        |
        v
Tiến trình Redis bind trong network namespace của container/Pod
```

Phải phân biệt **ba nơi cấu hình**:

1. `bind`/`port` của Redis: socket của tiến trình ở bên trong container/Pod.
2. Port mapping hoặc Service: định tuyến lưu lượng từ host/mạng tới container/Pod.
3. Firewall/network policy: client nào được đi qua đường định tuyến đó.

Nếu Redis bind chỉ `127.0.0.1` bên trong container, nó thường không tiếp nhận gói tin gửi đến IP nội bộ của container từ một network namespace khác. Nếu Redis bind `0.0.0.0` bên trong container, socket mở trên nhiều giao diện của container; lúc đó **host port binding, Docker/Kubernetes network policy và ACL** quyết định ai có đường truy cập. Không suy luận Redis an toàn chỉ từ việc container “chạy local” trên laptop: tham số publish mặc định có thể mở cổng host rộng hơn dự định.

Trong Kubernetes, Service có thể chọn `ClusterIP`, `NodePort` hoặc `LoadBalancer`; thay đổi kiểu Service làm thay đổi mặt phẳng truy cập dù file cấu hình Redis không đổi. Với workload nội bộ, ưu tiên endpoint nội bộ và cơ chế network policy phù hợp. Redis Cluster hoặc Sentinel còn cần xem riêng các cổng giao tiếp giữa nút.

## 9. Bài thực hành: kiểm tra listener trên instance Redis riêng

Mục tiêu: xác nhận `bind 127.0.0.1` và `port 6380`, kiểm tra cấu hình runtime, phân biệt listener với quyền truy vấn. Thực hành trên một Redis **tách biệt**, chỉ dành cho môi trường học; không sửa hay restart Redis production.

Tạo file `redis-network-lab.conf` trong một thư mục thử nghiệm do bạn quản lý:

```conf
bind 127.0.0.1
port 6380
protected-mode yes
daemonize no

# Bài thực hành không cần ghi dữ liệu xuống đĩa.
save ""
appendonly no
```

Mở terminal thứ nhất:

```bash
redis-server ./redis-network-lab.conf
```

Nếu `6380` đang được sử dụng, chọn một cổng chưa dùng và cập nhật đồng nhất ở file/lệnh bên dưới. Mở terminal thứ hai trên cùng máy:

```bash
redis-cli -h 127.0.0.1 -p 6380 PING
redis-cli -h 127.0.0.1 -p 6380 CONFIG GET bind
redis-cli -h 127.0.0.1 -p 6380 CONFIG GET port
redis-cli -h 127.0.0.1 -p 6380 CONFIG GET protected-mode
```

Kết quả mong đợi gồm `PONG`, địa chỉ `127.0.0.1`, cổng `6380` và `protected-mode` = `yes`. Kiểm tra listener trên hệ điều hành; trên Linux:

```bash
ss -lntp | grep 6380
```

Tự trả lời các câu hỏi:

1. Tại sao client từ máy khác không truy cập được `127.0.0.1:6380` của máy Redis, dù service đang chạy?
2. Nếu đổi cổng trong `redis-network-lab.conf` sang `6381` nhưng quên đổi `redis-cli`, lỗi nào có khả năng xuất hiện?
3. Tại sao `protected-mode yes` vẫn được giữ khi đã bind loopback? Nó có thay cho firewall/ACL nếu sau này mở thêm interface riêng không?
4. Nếu ứng dụng Java chạy trong container khác, `127.0.0.1:6380` trong Java đang trỏ đến đâu?
5. Nếu đổi `bind` sang IP riêng và client nhận `NOAUTH`, điều đó cho biết bước nào đã tiến triển hơn so với `Connection refused`?

Kết thúc bài thực hành, dừng **đúng tiến trình Redis thử nghiệm** từ terminal thứ nhất bằng tổ hợp phím ngắt thông thường (ví dụ `Ctrl+C`). Không dùng `FLUSHALL`, `SHUTDOWN` qua một endpoint không kiểm tra hay dừng Redis đang phục vụ ứng dụng thật.

## 10. Quy trình triển khai và kiểm tra trước khi mở truy cập

Một cách triển khai nhất quán giúp tránh việc mở cổng vội vàng sau khi thấy timeout:

| Bước | Hành động | Tiêu chí xác nhận |
| --- | --- | --- |
| 1. Xác định client | Ghi rõ ứng dụng nào cần kết nối, từ host/Pod/subnet nào | Có danh sách nguồn tin cậy |
| 2. Chọn endpoint | Xác định IP máy Redis, `bind` và `port` | Socket chỉ trên giao diện cần thiết |
| 3. Giới hạn mạng | Cấu hình firewall/security group/network policy | Các nguồn không tin cậy không truy cập được cổng |
| 4. Xác thực | Cấu hình ACL ít quyền; lưu mật khẩu trong secret store | Client hợp lệ dùng được đúng các lệnh/key cần thiết |
| 5. Bảo vệ truyền tải | Thiết lập TLS/kênh bảo mật nếu lưu lượng cần mã hóa | Client xác minh được server và bắt tay thành công |
| 6. Áp dụng cấu hình | Khởi động/restart có kiểm soát theo môi trường | Redis đang dùng đúng cấu hình và cổng mong đợi |
| 7. Kiểm chứng hai phía | Thử từ client hợp lệ và một vị trí không được phép | Cho phép đúng nguồn, chặn đúng nguồn, xác thực hoạt động |
| 8. Giám sát | Theo dõi lỗi kết nối, số client, log và metric Redis | Phát hiện thay đổi hành vi sau triển khai |

Lưu ý: Redis có thể dùng cổng không TLS (`port`), cổng TLS (`tls-port`) và Unix socket theo các thiết lập riêng. Khi cấu hình persistence, replication, Sentinel hoặc clustering, hãy tính cả endpoint và quyền kết nối giữa các thành phần, nhưng giữ nguyên nguyên tắc: **chỉ mở những đường truy cập thật sự cần thiết và kiểm chứng từ góc nhìn của client**.

## 11. Câu hỏi tự đánh giá

**Câu 1.** `bind 127.0.0.1` và `bind 0.0.0.0` khác nhau thế nào? Cấu hình nào phù hợp với Redis chỉ dùng bởi một tiến trình Java trên cùng host?

**Câu 2.** Server Redis có IP `10.20.0.15`, còn ứng dụng Java có IP `10.20.0.30`. Nếu muốn hai máy liên lạc, `bind` nên dùng địa chỉ của máy nào? Làm gì để chỉ client tin cậy truy cập được?

**Câu 3.** Một client nhận `DENIED Redis is running in protected mode`. Thông báo này khác gì với `Connection refused` và `NOAUTH`?

**Câu 4.** Có thể thay đổi Redis sang cổng `6380` để bảo vệ dữ liệu thay cho ACL/TLS hay không? Vì sao?

**Câu 5.** Trong Docker, tại sao publish `6379:6379` không tự động làm Redis bind loopback bên trong container trở thành endpoint cho container khác? Những lớp cấu hình cần xem là gì?

**Câu 6.** Khi cấu hình `port 0` đồng thời `tls-port 6380`, client thường kết nối kiểu nào? Cần chuẩn bị những gì trước khi áp dụng?

**Gợi ý trả lời:** (1) Loopback IPv4 và mọi giao diện IPv4; local dùng `127.0.0.1`. (2) IP của **server**, cộng firewall/ACL và TLS phù hợp. (3) Protected mode từ chối xử lý truy vấn, TCP không mở/không tới được, và chưa xác thực. (4) Không, đổi cổng không xác thực hay mã hóa. (5) Network namespace, Redis listener, port mapping/Service và chính sách mạng là các lớp riêng. (6) Kết nối TLS tại cổng 6380, yêu cầu Redis có TLS, chứng chỉ phù hợp, kiểm soát client và kế hoạch cập nhật cấu hình.

## Tài liệu tham khảo

- [Redis Security — network security, protected mode, authentication và TLS](https://redis.io/docs/latest/management/security/)
- [Redis Configuration — file `redis.conf`, tham số khởi động và cấu hình runtime](https://redis.io/docs/latest/management/config/)
- [Redis ACL — users và quyền truy cập](https://redis.io/docs/latest/management/security/acl/)
- [Redis `CONFIG GET`](https://redis.io/docs/latest/commands/config-get/)
- [Redis `CONFIG SET`](https://redis.io/docs/latest/commands/config-set/)
- [Redis: lỗi `DENIED` do protected mode](https://redis.io/docs/latest/develop/reference/errors/common/denied/)

Các ví dụ cấu hình sử dụng Redis Open Source theo nguyên lý chung; cú pháp, mặc định, quyền chỉnh sửa và giao thức khả dụng có thể khác theo phiên bản Redis, bản phân phối và dịch vụ Redis được quản lý. Khi triển khai, hãy đối chiếu phiên bản thực tế và kiểm tra kết nối từ đúng môi trường ứng dụng.
