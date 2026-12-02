# Khởi động `redis-server` và kiểm tra bằng `redis-cli`

## 1. Mục tiêu và mô hình thực hành

Redis là hệ thống dữ liệu khóa–giá trị thường được dùng cho cache, dữ liệu phiên, bộ đếm, hàng đợi và Streams. Trước khi thao tác với String, Hash, Set, Sorted Set, TTL, persistence hoặc kết nối từ Java, cần biết cách khởi động tiến trình Redis, kết nối đến đúng địa chỉ và kiểm tra được cả khả năng đọc lẫn ghi.

Sau bài này, bạn có thể:

1. Phân biệt chương trình máy chủ `redis-server` với công cụ khách `redis-cli`.
2. Khởi động một Redis dùng cho học tập qua terminal, dịch vụ hệ điều hành hoặc Docker.
3. Kết nối bằng `redis-cli`, dùng `PING`, `SET`, `GET`, `TTL` và xem các thông tin vận hành cơ bản.
4. Nhận diện lỗi sai host/port, trùng cổng, xác thực, TLS và cài đặt mạng.
5. Dừng đúng tiến trình Redis do mình khởi động mà không ảnh hưởng tới instance khác.

Trong mô hình này, **`redis-server` là tiến trình phục vụ dữ liệu**; **`redis-cli` là một client** gửi lệnh qua kết nối TCP hoặc Unix socket. Lệnh `PING` trả về `PONG` chứng tỏ client đã giao tiếp được với server và server có khả năng xử lý lệnh tại thời điểm đó, nhưng chưa chứng minh dữ liệu đã được lưu bền hoặc cấu hình đủ an toàn cho production.

~~~mermaid
flowchart LR
    A["Terminal A: redis-server"] --> R[("Redis instance")]
    B["Terminal B: redis-cli"] -->|"PING, SET, GET"| R
    R -->|"PONG, OK, value"| B
    J["Ứng dụng Java"] -->|"Redis client"| R
~~~

## 2. Chuẩn bị và chọn cổng phù hợp

Các ví dụ giả định đã có `redis-server` và `redis-cli` trong môi trường thực hành, hoặc đã có Docker và quyền chạy container. Kiểm tra sự tồn tại của binary:

~~~bash
redis-server --version
redis-cli --version
~~~

Hai lệnh trên **chỉ hiển thị phiên bản chương trình**, không chứng minh Redis đang chạy. Nếu nhận thông báo `command not found` hoặc `not recognized`, kiểm tra việc cài Redis và biến môi trường `PATH`; có thể sử dụng Docker để thực hành mà không cần cài hai binary lên máy host.

Trên Linux và macOS, có thể chạy binary trực tiếp khi đã cài. Trên Windows, có thể sử dụng **WSL** hoặc **Docker**; không nên mặc định rằng máy Windows có một bản `redis-server` gốc được hỗ trợ theo cách tương đương Linux.

Quy ước cổng sử dụng trong bài:

| Cách khởi động | Địa chỉ Redis mà client sử dụng | Mục đích |
|---|---|---|
| Chạy trực tiếp trong terminal | `127.0.0.1:6380` | Instance thực hành, tránh xung đột cổng 6379 |
| Dịch vụ được quản lý bởi hệ điều hành | Thường là `127.0.0.1:6379` nếu cấu hình mặc định của gói cài đặt | Dùng instance đã cài trên máy |
| Docker với ánh xạ cổng ở ví dụ dưới | `127.0.0.1:6381` trên host; `6379` trong container | Instance cô lập để thử lệnh |

**`6379` là cổng TCP thường dùng của Redis, không phải điều kiện bắt buộc.** Cần kiểm tra cổng thực sự được cấu hình và đang lắng nghe. Để tránh thao tác nhầm hệ thống đang phục vụ ứng dụng, hãy dùng instance riêng và prefix key `lab:startup:` trong ví dụ.

## 3. Cách 1 — Chạy `redis-server` trực tiếp ở terminal

### 3.1. Khởi động ở chế độ foreground

Trong **terminal A** trên máy có Redis, chạy:

~~~bash
redis-server --bind 127.0.0.1 --port 6380 --protected-mode yes
~~~

Ý nghĩa của các tùy chọn:

- `--bind 127.0.0.1`: chỉ lắng nghe trên địa chỉ loopback IPv4 của máy chạy Redis, phù hợp với thực hành một máy.
- `--port 6380`: chọn cổng riêng cho bài học.
- `--protected-mode yes`: giữ cơ chế bảo vệ bổ sung của Redis; đây không phải giải pháp thay thế xác thực, phân vùng mạng hay TLS khi triển khai thực tế.

Khi khởi động thành công, log thường có thông tin Redis sẵn sàng nhận kết nối và địa chỉ/cổng đang dùng. **Terminal A sẽ tiếp tục chạy tiến trình Redis**, nên mở **terminal B** để thực hiện lệnh kiểm tra. Chưa đóng terminal A trong khi còn thực hành.

Nếu gặp lỗi cổng đã được sử dụng (`Address already in use` hoặc tương tự), hãy kiểm tra instance hiện có hoặc chọn cổng khác rồi cập nhật `-p` trong mọi câu lệnh `redis-cli` phía sau. Không tùy tiện dừng tiến trình đang chạy chỉ để giải phóng cổng.

### 3.2. Khởi động từ tệp cấu hình

Redis cũng hỗ trợ đọc cấu hình từ file:

~~~bash
redis-server /path/to/redis.conf
~~~

Ví dụ các dòng cấu hình chính trong một file dành cho thực hành cục bộ:

~~~conf
bind 127.0.0.1
port 6380
protected-mode yes
daemonize no
~~~

Các dòng này có tác dụng tương ứng với lựa chọn ở phần 3.1; `daemonize no` giữ tiến trình ở foreground để quan sát log và dừng bằng terminal. File ví dụ cần tồn tại ở đường dẫn được truyền vào lệnh, còn các đường dẫn, quyền ghi và thiết lập lưu bền phải phù hợp với môi trường.

Không có nghĩa mọi instance mặc định sẽ dùng cùng bộ cấu hình: máy chủ do systemd quản lý, container và tiến trình chạy thủ công có thể nạp những file khác nhau. Đọc log lúc khởi động để biết cấu hình đang thực sự được dùng.

### 3.3. Dừng server đang chạy foreground

Với instance vừa khởi động trong terminal A, có thể nhấn **Ctrl+C** để yêu cầu tiến trình dừng theo đường xử lý tín hiệu của Redis. Quan sát log trước khi coi việc tắt đã hoàn tất. Cơ chế ghi RDB/AOF và những thao tác được thực hiện lúc tắt tùy thuộc cấu hình persistence.

Không nhầm việc đóng cửa sổ `redis-cli` với dừng server: `QUIT` hoặc Ctrl+C trong terminal B chỉ kết thúc phiên client; Redis ở terminal A vẫn chạy.

## 4. Cách 2 — Kiểm tra dịch vụ Redis do hệ điều hành quản lý

Trên các hệ Linux dùng systemd, nếu Redis đã được cài đặt thành dịch vụ, tên unit có thể là `redis-server` (phổ biến ở một số gói Debian/Ubuntu) hoặc `redis` tùy phân phối.

~~~bash
sudo systemctl start redis-server
sudo systemctl status redis-server --no-pager
~~~

Khi status hiển thị `active (running)`, đó là dấu hiệu dịch vụ đang hoạt động; vẫn cần dùng `redis-cli` kiểm tra cổng và phản hồi thực tế. Nếu báo `Unit redis-server.service not found`, kiểm tra tên service và cách Redis được cài đặt trong môi trường đó, thay vì lặp lại cùng lệnh.

Với instance dùng cổng 6379 trên loopback:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
~~~

Nếu bạn là người quản trị instance thử nghiệm và cần dừng đúng dịch vụ vừa khởi động, có thể dùng `sudo systemctl stop redis-server`. Không dùng lệnh này với dịch vụ đang phục vụ hệ thống khác.

**Phân biệt ba cách quản lý tiến trình:** terminal foreground được dừng tại terminal chạy nó; Redis chạy bởi systemd được quản lý bởi systemd; Redis trong Docker được quản lý bằng lệnh Docker. Không mặc định một lệnh dừng sẽ áp dụng cho mọi trường hợp.

## 5. Cách 3 — Khởi động Redis bằng Docker

Nếu có Docker, tạo container Redis thử nghiệm riêng. Ví dụ dùng tag `redis:7` để minh họa; khi triển khai lâu dài, nên chọn và cố định phiên bản image đã được kiểm thử.

~~~bash
docker run --rm -d --name redis-lab -p 127.0.0.1:6381:6379 redis:7
~~~

Trong lệnh này:

- `--name redis-lab` đặt tên container để dễ kiểm tra.
- `-d` chạy container ở chế độ nền; `--rm` tự xóa container khi dừng.
- `-p 127.0.0.1:6381:6379` ánh xạ **cổng 6381 trên loopback của host** đến **cổng 6379 bên trong container**; không công bố cổng host ra tất cả địa chỉ mạng.
- `redis:7` là tên image/tag của ví dụ. Lệnh có thể tải image từ registry nếu máy chưa có.

Kiểm tra container và xem log:

~~~bash
docker ps --filter name=redis-lab
docker logs --tail 30 redis-lab
~~~

Cách kiểm tra ít phụ thuộc cấu hình host nhất là gọi `redis-cli` **bên trong container**:

~~~bash
docker exec redis-lab redis-cli PING
~~~

Kết quả kỳ vọng: `PONG`. Nếu máy host có `redis-cli` và container cho phép kết nối qua cổng ánh xạ, có thể kiểm tra từ host:

~~~bash
redis-cli -h 127.0.0.1 -p 6381 PING
~~~

Nếu gọi từ host thất bại nhưng `docker exec` trả `PONG`, hãy kiểm tra port mapping, cấu hình bind/protected mode hoặc ACL của Redis trong container, cũng như firewall và cách Docker kết nối trên hệ điều hành đang dùng. Đừng tự động tắt `protected-mode` hoặc mở cổng ra mạng công cộng để khắc phục.

Dừng **đúng container thử nghiệm** khi hoàn tất:

~~~bash
docker stop redis-lab
~~~

Ví dụ không gắn volume dữ liệu, và `--rm` sẽ xóa container khi dừng. Vì vậy, **không sử dụng container ví dụ này để chứa dữ liệu cần giữ lại**. Lưu bền dữ liệu cho Docker Redis đòi hỏi cấu hình RDB/AOF và volume phù hợp; nội dung đó thuộc phần persistence của Redis.

## 6. Kiểm tra nhanh bằng `redis-cli`

### 6.1. Kết nối và `PING`

Giả sử bạn chọn **cách 1** ở cổng 6380, trong **terminal B**:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 PING
~~~

Đầu ra mong đợi:

~~~text
PONG
~~~

Tham số:

- `-h 127.0.0.1` chỉ địa chỉ host của Redis.
- `-p 6380` chỉ cổng TCP của Redis.
- `PING` là lệnh được gửi tới Redis. Có thể viết chữ thường, ví dụ `ping`.

**Nếu dùng systemd hoặc Docker, thay cổng bằng cổng thực tế** đã chọn ở phần 4 hoặc 5. Với lệnh `redis-cli` không có `-h` hay `-p`, công cụ thường thử loopback và cổng 6379; điều này dễ làm bạn kiểm tra nhầm một instance khác.

### 6.2. Xác minh cả ghi, đọc và TTL

Chỉ nhận được `PONG` chưa đủ xác minh đường đọc/ghi dữ liệu. Thử một key riêng, có thời gian sống ngắn:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 SET lab:startup:message hello EX 60
redis-cli -h 127.0.0.1 -p 6380 GET lab:startup:message
redis-cli -h 127.0.0.1 -p 6380 TTL lab:startup:message
redis-cli -h 127.0.0.1 -p 6380 DEL lab:startup:message
redis-cli -h 127.0.0.1 -p 6380 EXISTS lab:startup:message
~~~

| Lệnh | Ý nghĩa | Kết quả thường thấy |
|---|---|---|
| `SET ... hello EX 60` | Ghi String với thời gian sống 60 giây | `OK` |
| `GET ...` | Đọc giá trị vừa ghi | `"hello"` hoặc `hello` tùy chế độ hiển thị |
| `TTL ...` | Đọc số giây còn lại | Số giây không âm nếu key chưa hết hạn |
| `DEL ...` | Xóa key | `(integer) 1` khi key vẫn tồn tại |
| `EXISTS ...` | Kiểm tra key sau khi xóa | `(integer) 0` |

Thời gian giữa các lệnh là yếu tố quan trọng: nếu key hết hạn trước khi `GET` hoặc `DEL`, kết quả sẽ khác ví dụ. `TTL` có thể trả `-1` nếu key tồn tại nhưng không có thời gian hết hạn, hoặc `-2` khi key không tồn tại. Không xem việc `TTL` thay đổi từng giây là lỗi Redis.

Từ bài kiểm tra này, có thể xác nhận client kết nối đến server, Redis chấp nhận ghi và đọc một String, cũng như cơ chế TTL cơ bản hoạt động. Nó vẫn không thay thế kiểm tra quyền truy cập, giám sát hiệu năng hay phục hồi dữ liệu.

### 6.3. Dùng chế độ tương tác

Không cần mở kết nối mới cho mỗi lệnh. Khởi chạy `redis-cli` không kèm lệnh Redis để vào chế độ tương tác:

~~~bash
redis-cli -h 127.0.0.1 -p 6380
~~~

Ví dụ một phiên thao tác:

~~~text
127.0.0.1:6380> PING
PONG
127.0.0.1:6380> SET lab:startup:counter 10 EX 60
OK
127.0.0.1:6380> INCR lab:startup:counter
(integer) 11
127.0.0.1:6380> GET lab:startup:counter
"11"
127.0.0.1:6380> DEL lab:startup:counter
(integer) 1
127.0.0.1:6380> QUIT
~~~

`INCR` cho thấy Redis nhận biết số nguyên biểu diễn bằng String và có thể tăng giá trị theo thao tác nguyên tử trên một key. Prompt hiển thị có thể khác theo phiên bản và môi trường; nội dung chính cần đối chiếu là phản hồi của server. Lệnh `QUIT` chỉ kết thúc phiên tương tác.

### 6.4. Phân biệt quyền truy cập và kết quả nghiệp vụ

Không phải mọi lệnh hợp lệ đều được phép trên mọi Redis. Ví dụ, người dùng ứng dụng có thể được cấp quyền `GET` và `SET` nhưng không được xem `CONFIG` hoặc `INFO`. Phản hồi `NOPERM` cho biết cần kiểm tra ACL đang áp dụng, chứ không nhất thiết Redis bị lỗi.

Trong ứng dụng Java, các thao tác tương ứng có thể được gửi bằng Lettuce, Jedis hoặc một Redis client khác. **Host, port, TLS, user, database và timeout trong cấu hình Java phải trỏ đến đúng instance** vừa được xác minh bằng `redis-cli`; nếu hai client dùng host/port khác nhau, kết quả thử nghiệm trên CLI không xác nhận ứng dụng đang dùng cùng Redis.

## 7. Kiểm tra thông tin server sau khi kết nối

### 7.1. Đọc các nhóm chỉ số cơ bản

Với quyền thích hợp, dùng:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 INFO server
redis-cli -h 127.0.0.1 -p 6380 INFO clients
redis-cli -h 127.0.0.1 -p 6380 INFO memory
redis-cli -h 127.0.0.1 -p 6380 INFO persistence
redis-cli -h 127.0.0.1 -p 6380 INFO replication
~~~

| Nhóm | Trường gợi ý quan sát | Ý nghĩa |
|---|---|---|
| `INFO server` | `redis_version`, `redis_mode`, `tcp_port`, `uptime_in_seconds` | Biết phiên bản, chế độ vận hành, cổng và thời gian hoạt động |
| `INFO clients` | `connected_clients`, `blocked_clients` | Số client kết nối và số client đang chờ các lệnh blocking |
| `INFO memory` | `used_memory_human`, `used_memory_peak_human` | Mức sử dụng bộ nhớ hiện tại và đỉnh ghi nhận |
| `INFO persistence` | trạng thái RDB/AOF | Gợi ý tình trạng của cơ chế lưu bền nếu được bật |
| `INFO replication` | `role` và thông tin replica | Xác định vai trò primary/replica và trạng thái replication |

Để biết server có đáp ứng thao tác thông thường, cũng có thể thử:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 DBSIZE
redis-cli -h 127.0.0.1 -p 6380 ROLE
~~~

`DBSIZE` trả số lượng key trong logical database hiện chọn, không phải số lượng key trên tất cả database và không biểu thị sức khỏe của Redis. `ROLE` cho biết vai trò replication của Redis hiện tại; cách diễn giải chi tiết phụ thuộc chế độ vận hành.

### 7.2. Kiểm tra đúng instance và database

Nếu lệnh `PING` thành công nhưng ứng dụng không nhìn thấy key, hãy kiểm tra:

1. `redis-cli` và ứng dụng có dùng cùng **host, port, TLS và ACL user** hay không.
2. Hai bên có kết nối tới cùng Redis instance, hoặc cùng cụm/node theo kiến trúc đang triển khai hay không.
3. Trong Redis standalone, có chọn cùng **logical database** hay không; mặc định thường là database `0`.
4. Key có prefix khác, bị xóa, bị eviction hoặc hết TTL hay không.

Với Redis standalone, có thể chọn database bằng tùy chọn `-n`:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 -n 0 PING
~~~

**Redis Cluster chỉ hỗ trợ database 0 và không hỗ trợ `SELECT` để đổi logical database.** Vì vậy đừng dùng `-n 1` làm cách kiểm tra trên Redis Cluster. Khi dùng cluster, cần cấu hình Redis client hỗ trợ theo dõi chuyển hướng và mô hình địa chỉ phù hợp.

### 7.3. Đo nhanh độ trễ quan sát từ client

Nếu đã xác nhận server hoạt động nhưng thao tác vẫn chậm, có thể dùng chế độ theo dõi vòng khứ hồi:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 --latency
~~~

Lệnh chạy liên tục cho đến khi nhấn **Ctrl+C**; số đo bao gồm đường gửi nhận và xếp hàng, **không chỉ thời gian thực thi một lệnh** trên server. Để phân tích sâu, kết hợp chỉ số p95/p99 tại ứng dụng, `SLOWLOG` và trạng thái hệ thống. Không nhầm kiểm tra `PING` một lần với kiểm tra hiệu năng hoặc tính sẵn sàng theo thời gian.

## 8. Kết nối khi Redis có xác thực hoặc TLS

Các lệnh không mật khẩu ở những phần trước chỉ dành cho môi trường học tập hoặc instance đã được cấu hình cho phép tương ứng. Hệ thống thực tế có thể bật ACL, xác thực và TLS.

Với Redis có ACL, có thể nhập mật khẩu qua prompt của `redis-cli`:

~~~bash
redis-cli -h 127.0.0.1 -p 6380 --user app-user --askpass PING
~~~

CLI sẽ yêu cầu mật khẩu. Chỉ dùng tài khoản có quyền cần thiết; tên `app-user` ở đây là ví dụ và phải thay bằng ACL user thực tế. Ưu tiên cách hỏi mật khẩu tương tác thay vì đặt mật khẩu trực tiếp sau `-a` hoặc nhúng mật khẩu vào URI/lịch sử shell.

Nếu endpoint sử dụng TLS và có CA được tin cậy:

~~~bash
redis-cli --tls -h redis.example.internal -p 6380 --cacert /path/to/ca.pem --user app-user --askpass PING
~~~

Host, cổng và tệp CA ở đây **là giá trị minh họa**, phải thay theo hạ tầng thực tế. Một số hệ thống còn yêu cầu client certificate và private key; khi đó cần cấu hình `--cert`, `--key` tương ứng. Kết nối TCP không TLS tới cổng chỉ chấp nhận TLS có thể bị đóng hoặc timeout.

Đối với Redis triển khai trong mạng, cần kiểm soát bind/firewall, ACL, TLS và mạng nội bộ theo kiến trúc. Không vô hiệu `protected-mode` hay mở `0.0.0.0:6379` ra Internet chỉ để vượt lỗi kết nối.

## 9. Các lỗi thường gặp và cách xác định nguyên nhân

| Biểu hiện | Nguyên nhân có thể | Kiểm tra tiếp |
|---|---|---|
| `redis-server: command not found` hoặc `redis-cli: command not found` | Chưa có binary hoặc `PATH` chưa đúng | Xác nhận cài đặt, dùng đường dẫn binary đúng hoặc Docker |
| Log Redis báo `Address already in use` | Cổng đã có tiến trình khác lắng nghe | Kiểm tra cổng, PID, cấu hình; chọn cổng trống cho lab |
| `Could not connect ... Connection refused` | Không có tiến trình lắng nghe tại host:port, hoặc bind không phù hợp | Xem log server, xác minh cổng, Docker mapping và địa chỉ gọi |
| Kết nối bị treo hoặc timeout | Lỗi đường mạng, firewall, cổng TLS/TCP khác nhau hoặc server quá tải | Xác nhận tuyến mạng, dịch vụ lắng nghe, chế độ TLS và chỉ số server |
| `NOAUTH Authentication required` | Server yêu cầu xác thực | Dùng đúng ACL user/mật khẩu theo cấu hình |
| `WRONGPASS` hoặc `NOPERM` | Sai thông tin xác thực hoặc thiếu quyền lệnh | Kiểm tra user, quyền ACL và chính sách truy cập |
| `DENIED Redis is running in protected mode` | Cấu hình bảo vệ từ chối kết nối bên ngoài | Kiểm tra bind/mạng và triển khai xác thực an toàn |
| `PING` thành công nhưng `GET` trả nil | Sai instance/database/key hoặc key đã hết TTL | Đối chiếu host/port, database, key prefix và TTL |
| Docker container chạy nhưng host không kết nối được | Port mapping, cơ chế mạng hoặc cấu hình Redis bên trong container | Thử `docker exec ... redis-cli PING`, xem `docker ps` và log |

Trên Linux, có thể xem cổng nào đang lắng nghe bằng:

~~~bash
ss -ltn
~~~

Trên Windows PowerShell, có thể kiểm tra cổng host bằng:

~~~powershell
Get-NetTCPConnection -LocalPort 6380 -ErrorAction SilentlyContinue
~~~

Hai lệnh trên giúp quan sát socket nhưng cần đối chiếu thêm tiến trình, quyền truy cập và trạng thái Docker. Đừng suy từ việc cổng đang mở rằng đó chính xác là Redis instance được mong đợi.

### Quy trình chẩn đoán từng bước

~~~mermaid
flowchart TD
    A["Gọi redis-cli PING"] --> B{"Có PONG?"}
    B -- "Có" --> C["Thử SET / GET / TTL bằng key lab"]
    C --> D{"Đọc ghi đúng?"}
    D -- "Có" --> E["Xem INFO và kiểm tra ứng dụng dùng đúng endpoint"]
    D -- "Không" --> F["Xem ACL, database, TTL và key prefix"]
    B -- "Không" --> G{"Kết nối TCP được?"}
    G -- "Không" --> H["Kiểm tra process, bind, host:port, Docker và firewall"]
    G -- "Có" --> I["Kiểm tra xác thực, TLS và phản hồi lỗi"]
~~~

## 10. Bài thực hành củng cố

**Bài 1 — Xác nhận hai terminal độc lập.** Khởi động Redis tại `127.0.0.1:6380` trong terminal A; từ terminal B thực hiện `PING`, `SET` và `GET`. Khi Redis vẫn chạy, đóng phiên `redis-cli`, mở lại và xác nhận server vẫn phản hồi.

**Bài 2 — Quan sát TTL.** Ghi `SET lab:startup:ttl demo EX 15`, đọc `TTL` nhiều lần trong khoảng 15 giây và dùng `GET` sau khi hết hạn. Giải thích giá trị `-2` so với `-1` của `TTL`.

**Bài 3 — Phân biệt cổng.** Nếu đang dùng Redis ở 6380, thử `redis-cli -h 127.0.0.1 -p 6382 PING` khi không có Redis nào ở 6382. So sánh thông báo kết nối thất bại với phản hồi `PONG` ở cổng đúng. Không sử dụng cổng đang thuộc ứng dụng khác để thử nghiệm.

**Bài 4 — Quan sát vòng đời.** Kiểm tra `INFO server` để đọc `tcp_port` và `uptime_in_seconds`. Dừng đúng instance thử nghiệm theo cách đã khởi động, sau đó chạy lại `PING` và giải thích vì sao không còn phản hồi.

## 11. Checklist hoàn tất bài học

- [ ] Biết nơi Redis đang chạy: tiến trình foreground, systemd hay container.
- [ ] Biết host/port chính xác và có thể chạy `redis-cli ... PING` nhận `PONG`.
- [ ] Ghi, đọc, kiểm tra TTL và xóa được key có prefix thử nghiệm.
- [ ] Xem được thông tin phiên bản, cổng, client và role khi được phân quyền.
- [ ] Phân biệt lỗi kết nối, lỗi ACL/TLS và lỗi truy vấn sai database/key.
- [ ] Dừng đúng Redis thử nghiệm theo cách khởi động và hiểu giới hạn lưu bền của môi trường.

**Ghi nhớ:** `redis-server` tạo ra dịch vụ Redis; `redis-cli` chỉ là một trong các client dùng để kiểm tra và gửi lệnh. Muốn kết luận một instance hoạt động đúng, cần kiểm tra địa chỉ kết nối, phản hồi `PING`, thao tác đọc/ghi, thời gian sống của dữ liệu và cấu hình triển khai thực tế.
