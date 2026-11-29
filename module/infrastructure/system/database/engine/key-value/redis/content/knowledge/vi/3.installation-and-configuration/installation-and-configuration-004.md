# Tệp redis.conf, tham số khởi động và thứ tự cấu hình

Sau khi cài Redis, bước tiếp theo là xác định **server sẽ chạy với cấu hình nào**. Cùng một Redis có thể chạy ở cổng 6379 hoặc một cổng khác, giới hạn bộ nhớ ở 128 MiB hoặc 1 GiB, bật/tắt AOF, chỉ cho phép kết nối từ máy cục bộ hoặc chấp nhận kết nối từ các mạng được cấp quyền. Những lựa chọn này được truyền qua **tệp `redis.conf`**, **tham số dòng lệnh khi khởi động** và, với những tham số hỗ trợ, **lệnh `CONFIG SET` lúc Redis đang chạy**.

Trong chương **Cài đặt và cấu hình** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`, hiểu cách cấu hình có hiệu lực là tiền đề để thực hành String, Hash, Set, Sorted Set, Streams, TTL, cache, Java client, giao dịch, persistence, replication, clustering và theo dõi hiệu năng. Một sai lệch nhỏ giữa cấu hình trên đĩa và cấu hình đang chạy có thể khiến cache bị loại bỏ sớm, Redis không nhận kết nối hoặc dữ liệu không phục hồi như dự kiến.

Mục tiêu của bài học là trả lời bốn câu hỏi: **Redis đọc cấu hình từ đâu, các cấu hình trùng nhau được xử lý thế nào, thay đổi khi đang chạy có tồn tại sau restart không, và làm sao kiểm tra giá trị thực tế?**

## 1. Ba con đường cấu hình Redis

| Cơ chế | Cách dùng | Thời điểm có hiệu lực | Điều cần nhớ |
| --- | --- | --- | --- |
| **Tệp cấu hình** | `redis-server /path/to/redis.conf` | Khi Redis khởi động và đọc tệp | Sửa tệp trên đĩa không tự động cập nhật server đang chạy |
| **Tham số khởi động** | `redis-server /path/to/redis.conf --port 6380` | Khi tiến trình khởi động | Tham số phía sau tệp được xử lý như cấu hình bổ sung và có thể ghi đè giá trị cùng loại trong tệp |
| **Cấu hình lúc chạy** | `redis-cli CONFIG SET maxmemory 256mb` | Ngay khi Redis chấp nhận lệnh | Chỉ áp dụng với tham số hỗ trợ cấu hình động; có thể mất khi restart nếu không ghi lại vào nguồn cấu hình |

Nếu không truyền tệp cấu hình, Redis dùng các giá trị mặc định của phiên bản đang chạy, có thể được thay bằng tham số dòng lệnh. Một số bản phân phối chạy Redis dưới systemd, container hoặc dịch vụ quản lý riêng; khi đó lệnh khởi động thực tế nằm trong service definition, entrypoint hoặc manifest. **Không được suy đoán tệp cấu hình nào đã được nạp chỉ từ việc máy có thư mục `/etc/redis`.**

```mermaid
flowchart TD
    D[Giá trị mặc định Redis] --> F[Tệp redis.conf được đọc theo thứ tự]
    F --> I[Các include tại vị trí xuất hiện]
    I --> A[Tham số dòng lệnh bổ sung]
    A --> E[Giá trị lúc server vừa khởi động]
    E --> R[CONFIG SET cho tham số hỗ trợ]
    R --> V[Giá trị hiệu lực khi Redis đang chạy]
```

Sơ đồ thể hiện luồng khái niệm. Các `include` được xử lý **ngay tại vị trí chúng xuất hiện** trong tệp, nên thứ tự đọc thực tế có thể xen kẽ giữa tệp chính và tệp phụ. Bảng thứ tự chi tiết ở phần 4 giải thích trường hợp bị ghi đè.

## 2. Cú pháp và cách tổ chức tệp redis.conf

`redis.conf` là tệp văn bản với các chỉ thị cấu hình, mỗi chỉ thị thường trên một dòng dưới dạng:

```text
ten-tham-so gia-tri
```

Dòng bắt đầu bằng `#` là chú thích. Một số giá trị chứa khoảng trắng cần được đặt trong dấu nháy theo cú pháp tham số tương ứng. Redis không đọc `redis.conf` như JSON hoặc YAML; không dùng dấu hai chấm sau tên tham số, ví dụ `port: 6379` là sai cú pháp.

Ví dụ một cấu hình **thực hành cục bộ** (chạy trực tiếp trên máy, Redis chỉ nghe loopback):

```conf
# redis.conf — ví dụ học tập trên máy cá nhân
bind 127.0.0.1
protected-mode yes
port 6379
daemonize no
loglevel notice

# Dùng Redis làm cache có thể tái tạo
maxmemory 128mb
maxmemory-policy allkeys-lru

# Tắt AOF để tập trung vào hành vi cache của ví dụ này
appendonly no
```

Những tham số quan trọng:

| Tham số | Ý nghĩa | Ghi chú vận hành |
| --- | --- | --- |
| `bind` | Địa chỉ IP mà Redis lắng nghe | `127.0.0.1` chỉ cho kết nối qua loopback của **môi trường mạng nơi Redis chạy**; trong container, đây là loopback của container |
| `port` | Cổng TCP lắng nghe | Thường thấy 6379; phải khớp với cổng ứng dụng Java và các health check |
| `protected-mode` | Chế độ bảo vệ trước truy cập từ mạng không được cấu hình an toàn | Giữ bật khi thực hành; **không coi đây là thay thế cho ACL, firewall hoặc TLS** |
| `daemonize` | Chạy Redis dưới dạng tiến trình nền khi bật | Trong container thường để `no` để tiến trình chính chạy foreground |
| `loglevel` | Mức độ chi tiết log | Cân nhắc `notice`, `verbose`, `warning`, `debug` theo nhu cầu và tác động |
| `maxmemory` | Giới hạn bộ nhớ dùng cho cơ chế quản lý bộ nhớ Redis | Ví dụ `128mb`; `0` nghĩa là không đặt giới hạn Redis bằng tham số này, không có nghĩa máy có RAM vô hạn |
| `maxmemory-policy` | Cách phản ứng khi vượt ngưỡng `maxmemory` | Cache có thể dùng `allkeys-lru`/`allkeys-lfu`; `noeviction` phù hợp khi không được tự loại khóa |
| `appendonly` | Bật/tắt ghi nhật ký AOF | Chọn theo yêu cầu mất dữ liệu chấp nhận được và chi phí ghi đĩa |
| `appendfsync` | Chính sách đồng bộ AOF xuống đĩa | Thường gặp `always`, `everysec`, `no`; mỗi chính sách có đánh đổi về hiệu năng và mất dữ liệu |
| `dir` | Thư mục làm việc chứa tệp dữ liệu persistence | Cần quyền ghi và nơi lưu trữ tồn tại sau khi container được tạo lại nếu muốn giữ dữ liệu |

**Không sao chép cấu hình cache này cho một Redis đang giữ dữ liệu nghiệp vụ duy nhất.** `allkeys-lru` có thể loại khóa chưa hết hạn khi thiếu bộ nhớ, còn `appendonly no` không cung cấp AOF. Với kho dữ liệu cần giữ bền, phải chọn chính sách eviction, persistence, backup và replication dựa trên yêu cầu khôi phục cụ thể.

### Nhóm tham số thường gặp khác

- **Kết nối:** `timeout`, `tcp-keepalive` và giới hạn client ảnh hưởng đến kết nối dài hạn của ứng dụng.
- **Lưu bền:** `save` định nghĩa các điều kiện tạo RDB snapshot; `appendonly` và `appendfsync` điều khiển AOF. Redis 7 trở lên có cơ chế AOF nhiều phần, nên cấu trúc tệp trên đĩa có thể khác mô hình một tệp AOF truyền thống.
- **Replication và Cluster:** `replicaof`, `masterauth`, `cluster-enabled` và các tham số liên quan cần được cấu hình theo topology. Không bật Redis Cluster chỉ bằng một cờ nếu chưa có kế hoạch slot, node và client hỗ trợ Cluster.
- **Bảo mật:** người dùng và quyền truy cập có thể được quản lý bằng ACL; TLS cần cấu hình riêng theo khả năng của Redis được cài đặt. Cấu hình xác thực cần tránh lưu bí mật lộ trong repository hoặc log.

## 3. Khởi động Redis với tệp và tham số dòng lệnh

### Chạy Redis trực tiếp

Giả sử tệp `redis.conf` ở thư mục làm việc và Redis đã được cài trên máy:

```bash
# Dùng đúng tệp cấu hình
redis-server ./redis.conf

# Đọc tệp, sau đó ghi đè port và maxmemory cho lần khởi động này
redis-server ./redis.conf --port 6380 --maxmemory 256mb
```

Hai lệnh trên là **hai cách khởi động thay thế**; không chạy đồng thời khi chúng sử dụng chung một tài nguyên không cho phép chia sẻ. Lệnh thứ hai ghi đè `port 6379` và `maxmemory 128mb` trong tệp đã nêu. Nếu cùng một máy vẫn có Redis đang dùng cổng 6380, tiến trình mới sẽ không bind được cổng đó.

Khi chạy foreground với `daemonize no`, log xuất hiện trong terminal; có thể dùng Ctrl+C để dừng tiến trình thử nghiệm một cách bình thường. Nếu khởi động Redis qua systemd hoặc trình quản lý container, hãy quản lý vòng đời bằng công cụ tương ứng.

Redis cũng cho phép chạy bằng tham số mà không chỉ định tệp:

```bash
redis-server --port 6380 --maxmemory 128mb --maxmemory-policy allkeys-lru
```

Lúc này những tham số chưa được truyền vẫn lấy giá trị mặc định hoặc các giá trị do cơ chế khởi động khác cung cấp. Khi vận hành thực tế, cấu hình nên được lưu ở nơi có thể review và quản lý phiên bản, chẳng hạn một tệp hoặc manifest; tham số dòng lệnh có lợi cho bài kiểm tra ngắn và một số môi trường triển khai có cấu hình theo biến môi trường/manifest.

### Redis trong container

Một lệnh Docker tối giản để quan sát các tham số khởi động mà không công khai cổng Redis ra host:

```bash
docker run --name redis-config-lab --rm -d redis:7.4 redis-server --port 6379 --maxmemory 128mb --maxmemory-policy noeviction
docker exec redis-config-lab redis-cli PING
docker exec redis-config-lab redis-cli CONFIG GET maxmemory
docker exec redis-config-lab redis-cli CONFIG GET maxmemory-policy
docker stop redis-config-lab
```

Lệnh `PING` trả về `PONG` nếu server đã sẵn sàng. `maxmemory` được Redis trả về dưới dạng số byte (128 MiB = 134217728 byte), còn `maxmemory-policy` trả về `noeviction`. Container có thể cần vài giây để sẵn sàng sau lệnh khởi tạo; nếu `docker exec` báo container chưa chạy, kiểm tra `docker ps` và `docker logs redis-config-lab`.

Ví dụ này dùng `docker exec` nên không cần công khai cổng cho máy chủ hoặc dịch vụ Java bên ngoài container. Nếu ứng dụng Java phải kết nối qua mạng, cần cấu hình mạng, xác thực và phạm vi IP được phép trước khi mở cổng; `bind 127.0.0.1` **bên trong** container không tương đương với giới hạn cổng `127.0.0.1` **trên host**.

## 4. Thứ tự cấu hình: mặc định, include, dòng lệnh và runtime

Đối với **tham số nhận một giá trị** như `port`, `maxmemory` hay `loglevel`, giá trị được xử lý sau thường thay thế giá trị đã xử lý trước. Cần phân biệt thứ tự đọc lúc khởi động và cấu hình có thể thay đổi khi server đang chạy.

### 4.1. Tệp chính và chỉ thị include

Giả sử `redis.conf`:

```conf
port 6379
maxmemory 128mb
include /etc/redis/local.conf
maxmemory 192mb
```

Và `/etc/redis/local.conf`:

```conf
maxmemory 256mb
loglevel verbose
```

Khi Redis đọc đến `include`, các dòng trong `local.conf` được xử lý tại đó. Sau khi quay về tệp chính, dòng `maxmemory 192mb` được xử lý sau cùng, nên **giá trị cuối của `maxmemory` là 192 MiB**. Trong ví dụ này `loglevel` là `verbose` và `port` là 6379.

Nếu chuyển dòng `include /etc/redis/local.conf` xuống **cuối** tệp chính, `maxmemory 256mb` trong tệp phụ sẽ có hiệu lực. Đây là cơ chế hữu ích để tạo cấu hình nền và cấu hình override cho từng môi trường, nhưng dễ gây nhầm nếu nhiều tệp cùng khai báo một tham số.

**Lưu ý:** không phải mọi chỉ thị đều là một giá trị đơn giản; có chỉ thị mang nhiều phần tử hoặc có quy tắc đặc biệt, chẳng hạn các quy tắc snapshot `save`. Vì vậy, không suy rộng máy móc quy tắc “dòng cuối thắng” sang mọi loại cấu hình. Khi dùng `include`, nên tránh khai báo trùng không cần thiết và xác minh giá trị bằng `CONFIG GET` sau khi khởi động.

### 4.2. Tham số CLI được xử lý sau tệp

Tiếp tục ví dụ, lệnh:

```bash
redis-server ./redis.conf --maxmemory 512mb --port 6380
```

sẽ dùng `maxmemory` 512 MiB và `port` 6380 khi khởi động (nếu đường dẫn `include` tồn tại và các cấu hình khác hợp lệ), dù tệp chính/tệp phụ đã có các giá trị khác. Đường dẫn tệp cấu hình là đối số vị trí; những `--ten-tham-so gia-tri` phía sau là cấu hình bổ sung.

### 4.3. CONFIG SET điều chỉnh giá trị đang chạy

Giả sử Redis đang chạy ở cổng 6380 và cấu hình ban đầu `maxmemory 512mb`:

```bash
redis-cli -p 6380 CONFIG GET maxmemory
redis-cli -p 6380 CONFIG SET maxmemory 256mb
redis-cli -p 6380 CONFIG GET maxmemory
```

Lệnh `CONFIG SET` phản hồi `OK` nếu thay đổi hợp lệ và người gọi được cấp quyền. Lần `CONFIG GET` sau phản ánh giá trị mới, thường hiển thị **268435456 byte** tương ứng 256 MiB. Redis không tự chỉnh sửa `redis.conf` sau một lệnh `CONFIG SET` đơn lẻ.

Không phải tham số nào cũng thay đổi được lúc chạy: một số cần restart hoặc có điều kiện đặc biệt. Cũng cần nhớ kết nối `redis-cli -p 6380` ở ví dụ này chỉ đúng khi Redis đang lắng nghe tại 6380, không phải vì mọi Redis đều dùng cổng đó.

### Bảng tổng hợp trường hợp ghi đè

| Tình huống | Giá trị có hiệu lực | Sau restart ra sao? |
| --- | --- | --- |
| Không có cấu hình riêng | Mặc định của Redis/version | Vẫn dùng mặc định của bản cài/khởi động hiện tại |
| `redis.conf` khai báo `maxmemory 128mb` | 128 MiB | Dùng lại nếu vẫn khởi động từ tệp đó |
| `include` khai báo giá trị khác sau dòng chính | Giá trị của dòng được xử lý sau cùng cho tham số đơn trị | Dùng lại theo thứ tự tệp khi khởi động |
| CLI `--maxmemory 512mb` cùng tệp | 512 MiB | Vẫn là 512 MiB nếu service tiếp tục dùng cùng CLI |
| Sau đó `CONFIG SET maxmemory 256mb` | 256 MiB trong tiến trình hiện tại | Có thể về 512 MiB khi restart nếu không lưu thay đổi vào nguồn cấu hình |
| Chạy `CONFIG REWRITE` thành công | Ghi lại nhiều giá trị cấu hình runtime vào tệp gốc | CLI hoặc include được xử lý sau vẫn có thể ghi đè khi khởi động lại |

Hãy nhớ: **thứ tự khởi động** và **trạng thái runtime** là hai điều khác nhau. Cấu hình hiệu lực cần được kiểm tra trên tiến trình Redis thực sự đang phục vụ request.

## 5. CONFIG GET, CONFIG SET và CONFIG REWRITE

Redis cung cấp một nhóm lệnh để xem và điều chỉnh một số tham số:

```redis
CONFIG GET port
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET appendonly
CONFIG GET save
CONFIG GET loglevel
```

Các lệnh này phản ánh cấu hình **đang chạy** của server mà client kết nối tới. Chúng có thể bị giới hạn bởi ACL hoặc chính sách vận hành, nên khi gặp lỗi quyền truy cập cần kiểm tra quyền của user Redis; không mở quyền quản trị chỉ để ứng dụng nghiệp vụ đọc/ghi dữ liệu thông thường.

Một thay đổi thử nghiệm có thể thực hiện như sau:

```redis
CONFIG SET loglevel verbose
CONFIG GET loglevel
CONFIG SET loglevel notice
CONFIG GET loglevel
```

Phải chọn một tham số được hỗ trợ cập nhật động. Thay đổi `maxmemory-policy` hoặc `maxmemory` trên server có dữ liệu thật có thể tác động ngay đến hành vi ghi/eviction, nên cần kiểm chứng trên môi trường thử nghiệm trước.

### CONFIG REWRITE làm gì?

`CONFIG REWRITE` yêu cầu Redis ghi lại cấu hình runtime vào **tệp cấu hình gốc**, thường để các thay đổi qua `CONFIG SET` tồn tại qua lần khởi động sau:

```redis
CONFIG REWRITE
```

Giới hạn cần biết:

1. Server phải được khởi động với tệp cấu hình phù hợp để rewrite; nếu không có tệp gốc, việc rewrite có thể không thực hiện được.
2. Tiến trình Redis phải có quyền ghi tệp/thư mục liên quan. Với ConfigMap hoặc bind mount `:ro` trong container, `CONFIG REWRITE` thường thất bại vì tệp là read-only.
3. Chỉ thị `include` không được Redis tự quản lý lại như các tham số thông thường. Nếu tệp phụ được đọc sau và khai báo trùng, nó có thể tiếp tục ghi đè giá trị đã rewrite ở lần restart tiếp theo.
4. Nếu khi khởi động service luôn truyền tham số CLI ghi đè, cấu hình trong tệp được rewrite có thể **không phải giá trị cuối sau restart**. Ví dụ, `--maxmemory 512mb` vẫn có thể ghi đè giá trị vừa được ghi trong `redis.conf`.
5. `CONFIG REWRITE` không phải là một lần backup dữ liệu Redis. Nó chỉ xử lý **cấu hình**, không bảo vệ tập dữ liệu khỏi mất mát.

Trong hệ thống cấu hình bằng Git, Docker Compose, Kubernetes hay automation, cách quản lý thường hợp lý là sửa **nguồn cấu hình được quản lý**, review thay đổi và thực hiện restart/rollout có kiểm soát. `CONFIG SET` phù hợp để điều chỉnh tạm thời hoặc thay đổi nóng có kế hoạch; không nên để trạng thái runtime trôi xa khỏi manifest mà đội vận hành đang quản lý.

## 6. Một bài lab với redis.conf và Docker Compose

Để thực hành mà không ảnh hưởng Redis đang dùng trên máy, tạo một thư mục thử nghiệm riêng chứa hai tệp `redis.conf` và `compose.yaml` như các ví dụ dưới đây. Đây là nội dung **để người học tự tạo trong thư mục lab**, không phải tệp nằm sẵn trong repository của mô-đun.

Tệp `redis.conf`:

```conf
# Chỉ thực hành bằng docker compose exec trong container
bind 127.0.0.1
protected-mode yes
port 6379
daemonize no
loglevel notice

dir /data
appendonly yes
appendfsync everysec

maxmemory 128mb
maxmemory-policy noeviction
```

Tệp `compose.yaml`:

```yaml
services:
  redis:
    image: redis:7.4
    command: ["redis-server", "/usr/local/etc/redis/redis.conf"]
    volumes:
      - ./redis.conf:/usr/local/etc/redis/redis.conf:ro
      - redis-config-data:/data

volumes:
  redis-config-data:
```

Không có `ports` nên Redis không được publish trực tiếp ra host. Vì `bind 127.0.0.1` áp dụng cho loopback **bên trong container**, ví dụ truy cập Redis qua `docker compose exec` và không dành cho Java chạy trên host. Với môi trường thực có ứng dụng ở container khác, cần cấu hình mạng, ACL, xác thực và TLS theo topology; không chỉ mở `bind 0.0.0.0` để giải quyết lỗi kết nối.

Tại thư mục chứa hai tệp, chạy:

```bash
docker compose up -d
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose exec redis redis-cli CONFIG GET appendonly
docker compose exec redis redis-cli SET lab:setup:message hello
docker compose exec redis redis-cli GET lab:setup:message
```

Đầu ra dự kiến:

- `PING` trả về `PONG` sau khi Redis sẵn sàng.
- `CONFIG GET maxmemory` trả về `134217728` byte và `CONFIG GET appendonly` trả về `yes`.
- `GET lab:setup:message` trả về `hello`.

Để kiểm tra tham số CLI có thể ghi đè tệp, sửa `command` trong `compose.yaml` thành:

```yaml
command: ["redis-server", "/usr/local/etc/redis/redis.conf", "--maxmemory", "256mb"]
```

Sau đó tạo lại container để áp dụng lệnh khởi động mới:

```bash
docker compose up -d --force-recreate
docker compose exec redis redis-cli CONFIG GET maxmemory
```

Kết quả `maxmemory` dự kiến là `268435456` byte. Tệp trên host vẫn ghi `maxmemory 128mb`, nhưng đối số `--maxmemory 256mb` được xử lý sau. Nếu tiếp tục chạy:

```bash
docker compose exec redis redis-cli CONFIG SET maxmemory 64mb
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose up -d --force-recreate
docker compose exec redis redis-cli CONFIG GET maxmemory
```

thì lần đọc trước khi tạo lại container dự kiến là `67108864` byte (64 MiB), còn lần đọc sau là `268435456` byte (256 MiB): thay đổi runtime chưa được lưu vào nguồn cấu hình. Lệnh `CONFIG REWRITE` không phù hợp với tệp được mount `:ro` và không phải cách cập nhật file `compose.yaml`.

Khi dừng lab, dùng `docker compose down`. Named volume `redis-config-data` vẫn còn để có thể thử khôi phục AOF. Chỉ khi đã chắc chắn không cần dữ liệu lab, có thể xóa volume bằng `docker compose down -v`; thao tác này xóa cả dữ liệu lưu trong volume của project Compose.

## 7. Cấu hình bảo mật, lưu bền và bộ nhớ theo mục đích sử dụng

Một Redis chỉ lưu cache có thể chọn giới hạn bộ nhớ rõ ràng, chính sách eviction và persistence tối giản. Một Redis chứa trạng thái phiên hoặc thông điệp có thể cần chính sách khác. Việc cấu hình phải khớp với hậu quả khi khóa bị mất.

| Mục đích | Tham số cần chú ý | Sai lầm thường gặp |
| --- | --- | --- |
| Cache có thể tái tạo | `maxmemory`, `maxmemory-policy`, TTL từng khóa | Tin rằng TTL sẽ bảo đảm Redis không bao giờ dùng quá nhiều RAM |
| Dữ liệu quan trọng cần phục hồi | `appendonly`, `appendfsync`, `save`, `dir`, volume/backup | Bật AOF rồi coi như không thể mất dữ liệu trong mọi sự cố |
| Kết nối Java từ dịch vụ khác | `bind`, `port`, ACL, TLS, firewall, timeout | Mở toàn mạng để sửa `Connection refused` |
| Replica/HA | `replicaof`, cấu hình xác thực giữa node, Sentinel/Cluster | Cho rằng replication bất đồng bộ bảo đảm giữ lại mọi ghi |
| Giám sát và troubleshooting | `loglevel`, `INFO`, `SLOWLOG`, latency monitoring | Bật log `debug` kéo dài mà không tính chi phí |

Đặc biệt, `maxmemory-policy allkeys-lru` cho phép Redis loại khóa đang tồn tại để nhường bộ nhớ khi đạt giới hạn, ngay cả khi chúng còn TTL. Ngược lại, `noeviction` khiến một số lệnh ghi cần thêm bộ nhớ có thể trả lỗi khi đạt giới hạn. Không nên gộp cache dễ loại bỏ và dữ liệu phải giữ bền vào một Redis có chính sách bộ nhớ không phù hợp.

Tương tự, `appendonly yes` cùng `appendfsync everysec` cung cấp cách phục hồi tốt hơn so với không bật persistence cho nhiều workload, nhưng một số ghi gần sự cố vẫn có thể chưa được đồng bộ đầy đủ xuống đĩa. Backup, kiểm thử phục hồi và hiểu giới hạn của hệ thống lưu trữ vẫn cần thiết.

Đối với Redis tiếp xúc mạng production, cần xác định ranh giới truy cập bằng network policy/firewall, dùng ACL với quyền tối thiểu và TLS khi cần bảo vệ đường truyền. Không đặt mật khẩu mẫu hoặc `requirepass` yếu vào repository. Lệnh `CONFIG SET` và `CONFIG REWRITE` là thao tác quản trị, không phải quyền thường cấp cho user của Java application.

## 8. Kiểm tra cấu hình nào đang thực sự được dùng

Khi cấu hình “không có tác dụng”, hãy kiểm tra theo trình tự thay vì sửa thử nhiều nơi:

1. **Xác nhận đúng Redis instance.** Kiểm tra host, cổng, container/pod và vai trò primary hay replica; đừng nhầm một server khác cùng máy.
2. **Kiểm tra lệnh khởi động thực tế.** Với Docker xem `docker compose config`, `docker inspect` hoặc manifest; với dịch vụ hệ điều hành xem cấu hình service. Đường dẫn tệp và CLI flags ở đây quyết định server đọc gì.
3. **Đọc giá trị runtime.** Dùng `CONFIG GET ten-tham-so` trên đúng instance để thấy hiệu lực hiện tại; với port có thể kiểm tra `CONFIG GET port`.
4. **Xác định nguồn override.** Dò thứ tự các dòng trùng trong `redis.conf`, vị trí `include`, flags sau tệp và thay đổi qua `CONFIG SET`.
5. **Kiểm tra quyền và restart.** Sửa tệp đơn thuần không cập nhật server đang chạy; tệp read-only có thể ngăn `CONFIG REWRITE`.
6. **Kiểm chứng hành vi.** Với `maxmemory` đo bộ nhớ, eviction và lỗi ghi; với persistence thử restart sạch rồi đánh giá thêm kế hoạch backup và phục hồi sau sự cố thực tế.

Một số lệnh kiểm tra khi đã kết nối với Redis:

```redis
PING
CONFIG GET port
CONFIG GET bind
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET appendonly
INFO server
INFO memory
INFO persistence
INFO clients
```

`INFO server` có thể cung cấp thông tin về cấu hình/tiến trình đã khởi động, trong đó có đường dẫn tệp cấu hình khi khả dụng. `INFO memory` và `INFO persistence` giúp kiểm tra tác động vận hành, nhưng chúng **không thay thế** việc xem lệnh khởi động và các giá trị từ `CONFIG GET`.

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Khởi động thất bại, báo không mở được tệp | Đường dẫn `redis.conf` sai hoặc không có quyền đọc | Kiểm tra path trong service/Compose, mount và log |
| Sửa `redis.conf` nhưng `CONFIG GET` không đổi | Redis chưa restart hoặc runtime vẫn khác tệp | Kiểm tra tiến trình và thứ tự nguồn cấu hình |
| Restart xong giá trị lại khác dự kiến | Tham số CLI hoặc `include` ghi đè; chưa lưu `CONFIG SET` | Đối chiếu flags, các tệp và giá trị hiệu lực |
| `CONFIG SET` trả lỗi | Tham số không đổi động được, giá trị không hợp lệ hoặc user không đủ quyền | Đọc thông báo lỗi, kiểm tra tài liệu tham số và ACL |
| `CONFIG REWRITE` trả lỗi | Không khởi động từ tệp, không có quyền ghi hoặc mount read-only | Kiểm tra nguồn cấu hình và quyền file |
| Ứng dụng Java không kết nối được | Redis không lắng nghe IP/cổng cần thiết hoặc bị firewall/ACL/TLS chặn | Kiểm tra `bind`, `port`, sơ đồ mạng, log và thông tin client |
| Redis báo lỗi ghi khi đầy bộ nhớ | `maxmemory` và `noeviction` hoặc dữ liệu lớn | Kiểm tra `INFO memory`, `maxmemory-policy`, tăng trưởng khóa |
| Khởi động lại bị mất dữ liệu | Persistence chưa bật/chưa ghi ổn định hoặc volume tạm | Kiểm tra `INFO persistence`, `appendonly`, `save` và nơi lưu dữ liệu |

Khi có nhiều Redis node, cần đối chiếu cấu hình **từng node**. Một thay đổi `CONFIG SET` trên một node không tự trở thành cấu hình đồng nhất của toàn bộ deployment. Nếu triển khai Redis Cluster hoặc Sentinel, phải quản lý cấu hình phân tán và trình tự rollout một cách nhất quán.

## 9. Bài tập vận dụng

**Bài tập 1 — Dự đoán thứ tự cấu hình.** Cho `redis.conf`:

```conf
port 6379
maxmemory 64mb
include /etc/redis/extra.conf
maxmemory 128mb
```

Tệp `extra.conf` chứa `maxmemory 256mb`. Redis được chạy bằng:

```bash
redis-server ./redis.conf --maxmemory 512mb --port 6380
```

Sau khởi động, quản trị viên thực thi `CONFIG SET maxmemory 96mb`. Hãy trả lời: giá trị của `port` và `maxmemory` ngay sau khởi động là gì, ngay sau `CONFIG SET` là gì, và sau restart với cùng lệnh CLI nhưng không chạy `CONFIG REWRITE` là gì? Giải thích theo **thứ tự được xử lý**, không chỉ học thuộc tên lệnh.

**Bài tập 2 — Cấu hình Redis cache.** Bạn xây API Java có PostgreSQL làm nguồn dữ liệu chính, Redis chỉ cache JSON sản phẩm trong 5 phút. Chọn `maxmemory`, `maxmemory-policy` và TTL; nêu cách xử lý cache miss, eviction, mất Redis và quá nhiều yêu cầu cùng nạp một khóa.

**Bài tập 3 — Cấu hình Redis giữ dữ liệu cần phục hồi.** Dữ liệu được ghi vào Redis không thể tái tạo hoàn toàn từ database. So sánh bật RDB, AOF, replication và backup; đề xuất cơ chế kiểm tra phục hồi. Giải thích vì sao bật AOF hoặc có replica vẫn không đảm bảo không mất bất kỳ ghi nào.

**Bài tập 4 — Chẩn đoán cấu hình sai.** Một Java client bị `Connection refused` sau khi team đổi cổng từ 6379 sang 6380 trong tệp, nhưng `CONFIG GET port` vẫn trả 6379. Hãy liệt kê các bước kiểm tra: đúng server, sửa tệp nào, đã restart chưa, flags từ service/Compose có ghi đè không, và client đã dùng host/port chính xác chưa.

**Ghi nhớ:** Giá trị cấu hình hiệu lực của Redis được hình thành từ **mặc định → các dòng trong tệp (kể cả include theo vị trí) → tham số khởi động → thay đổi runtime**. `CONFIG GET` giúp kiểm tra giá trị đang chạy; `CONFIG SET` thay đổi các tham số được hỗ trợ; `CONFIG REWRITE` có thể lưu lại vào tệp gốc nhưng không tự sửa nguồn cấu hình do Docker Compose/Kubernetes/automation quản lý. Muốn hệ thống Redis an toàn, ổn định và có thể phục hồi, phải hiểu cả **thứ tự ghi đè** lẫn **vòng đời cấu hình sau restart**.
