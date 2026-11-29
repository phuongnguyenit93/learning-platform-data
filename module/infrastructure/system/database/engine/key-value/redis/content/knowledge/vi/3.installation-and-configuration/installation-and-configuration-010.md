# Dừng, khởi động lại và xác minh cấu hình thực tế của Redis

Trong quá trình phát triển, bạn sẽ thường xuyên cần dừng Redis để bảo trì, khởi động lại sau khi sửa cấu hình, hoặc kiểm tra xem instance đã chạy với đúng tham số hay chưa. Việc sửa `redis.conf` hoặc `compose.yaml` **chưa chứng minh Redis đang sử dụng giá trị mới**. Phải phân biệt cấu hình được khai báo với cấu hình đang có hiệu lực trong tiến trình, rồi xác nhận lại sau khi restart.

Bài thuộc chương **Cài đặt và cấu hình** của mô-đun Redis, phục vụ việc thực hành String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Các ví dụ dùng Redis standalone cho môi trường phát triển; khi có replica, Sentinel hoặc Cluster, việc dừng một node còn ảnh hưởng đến chuyển vai trò, định tuyến và tính sẵn sàng.

> Các lệnh dừng/restart dưới đây tác động trực tiếp đến instance Redis được chỉ định. Chỉ chạy trên **instance thực hành** mà bạn có quyền quản lý. Trước khi dừng một môi trường có dữ liệu quan trọng, cần nắm rõ persistence, nơi lưu tệp và các ứng dụng đang kết nối.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dừng có kiểm soát**, **khởi động lại**, **tạo lại container** và **tắt đột ngột**.
2. Chọn cách dừng/restart Redis phù hợp khi chạy bằng `redis-server`, systemd, Docker hoặc Docker Compose.
3. Dùng `PING`, `INFO`, `CONFIG GET`, `ROLE` và kiểm tra Docker để xác minh **cấu hình thực tế**.
4. Giải thích vì sao thay đổi bằng `CONFIG SET` có thể mất sau restart và khi nào `CONFIG REWRITE` hữu ích.
5. Kiểm tra sự tồn tại của khóa, TTL và khả năng khôi phục dữ liệu sau restart theo chính sách RDB/AOF.
6. Chẩn đoán nguyên nhân Redis không lên, dùng sai cổng, cấu hình không được áp dụng hoặc dữ liệu biến mất.

## 2. Ba lớp trạng thái cần phân biệt

Khi nói “đã đổi cấu hình Redis”, hãy xác định bạn đổi **ở lớp nào**:

| Lớp | Ví dụ | Cách xác minh |
| --- | --- | --- |
| **Khai báo để khởi động** | `redis.conf`, các tham số `redis-server --maxmemory ...`, `compose.yaml` | Đọc cấu hình triển khai đã lưu; kiểm tra lệnh khởi động của dịch vụ/container |
| **Cấu hình đang hiệu lực (runtime)** | `maxmemory`, `appendonly`, `appendfsync`, `maxmemory-policy` | `CONFIG GET` tại đúng instance; kết hợp `INFO` |
| **Trạng thái dữ liệu và vận hành** | Khóa còn tồn tại không, role là primary/replica, RDB/AOF có thành công không | `GET`/`EXISTS`/`TTL`, `INFO persistence`, `INFO replication`, log |

```mermaid
flowchart TD
    Source["redis.conf / tham số khởi động / Compose"] --> Start["Tạo hoặc khởi động tiến trình Redis"]
    Start --> Runtime["Cấu hình đang có hiệu lực trong Redis"]
    Runtime -->|"CONFIG GET / INFO / ROLE"| Check["Quan sát và đối chiếu"]
    Change["CONFIG SET (với tham số hỗ trợ)"] --> Runtime
    Runtime -->|"Restart"| Gone["Thay đổi runtime có thể mất nếu không lưu lại vào nguồn khởi động"]
    Source -->|"Khởi động lần sau"| Gone
```

**Nguồn khởi động** và **runtime** có thể khác nhau. Ví dụ cấu hình Compose đặt `maxmemory 128mb`, sau đó bạn chạy `CONFIG SET maxmemory 192mb`: Redis dùng 192 MiB ngay lúc này. Nếu tạo lại tiến trình với cấu hình Compose cũ, nó trở về 128 MiB.

**Cấu hình runtime** và **trạng thái dữ liệu** cũng là hai khái niệm khác nhau. `appendonly yes` đang có hiệu lực không có nghĩa mọi ghi mới nhất đều đã bền vững trên đĩa; cần kiểm tra chính sách fsync và kết quả persistence.

## 3. Kiểm tra instance đích trước khi dừng

Một máy có thể chạy nhiều Redis instance hoặc nhiều container. Trước thao tác quản trị, hãy xác nhận đúng **host**, **port**, **vai trò** và **phương thức quản lý**.

Với Redis cục bộ lắng nghe trên cổng 6379, kiểm tra:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
```

Một số thông tin đáng chú ý:

- `PING` thường trả `PONG` khi Redis sẵn sàng phục vụ và client có quyền tương ứng.
- `INFO server` có `redis_version`, `process_id`, `run_id`, `uptime_in_seconds` và các thông tin khác tùy phiên bản. `run_id` thường đổi khi tiến trình Redis được khởi tạo lại, giúp phân biệt restart thật với một lần kết nối lại.
- `INFO replication` cho biết `role` (master/primary hoặc slave/replica theo tên trường, tùy phiên bản), số replica và một số trạng thái đồng bộ.
- `INFO persistence` cho biết trạng thái RDB/AOF, job lưu nền và kết quả ghi gần nhất.
- Nếu Redis bật ACL, mật khẩu hoặc TLS, cần cấu hình `redis-cli` phù hợp; lỗi xác thực không chứng minh server đã dừng.

Nếu Redis chạy trong Docker Compose, dùng:

```bash
docker compose ps
docker compose logs --tail 30 redis
docker compose exec redis redis-cli PING
```

Nếu chạy bằng `docker run`, đổi sang tên container đang dùng:

```bash
docker ps
docker logs --tail 30 redis-dev
docker exec redis-dev redis-cli PING
```

Hai nhóm lệnh này xác minh cả trạng thái **container** và mức sẵn sàng **bên trong Redis**. Trạng thái container “Up” chỉ nói tiến trình container đang chạy; không tự bảo đảm Redis đã hoàn tất khởi động hoặc khôi phục AOF/RDB.

## 4. Dừng Redis có kiểm soát

### 4.1. `SHUTDOWN` ở phía Redis

Redis có lệnh `SHUTDOWN` để đóng dịch vụ theo cơ chế kiểm soát của server:

```bash
# Chỉ chạy trên instance Redis thực hành cần dừng.
redis-cli -h 127.0.0.1 -p 6379 SHUTDOWN
```

Redis sẽ xử lý quy trình dừng phù hợp với chế độ persistence hiện tại. Kết nối có thể bị đóng thay vì nhận một chuỗi `OK`, bởi server đang tắt. Khi client thấy “connection closed” ngay sau lệnh `SHUTDOWN`, điều đó **chưa chắc** là lệnh thất bại; hãy kiểm tra tiến trình đã dừng và log.

Có hai tùy chọn cần hiểu rõ:

| Lệnh | Ý nghĩa chính | Dùng khi |
| --- | --- | --- |
| `SHUTDOWN` | Dừng theo hành vi lưu bền mặc định của Redis | Dừng bình thường, đã hiểu RDB/AOF đang cấu hình thế nào |
| `SHUTDOWN SAVE` | Yêu cầu thực hiện thao tác lưu RDB khi shutdown | Môi trường cần chủ động tạo snapshot trước khi dừng và có điều kiện lưu phù hợp |
| `SHUTDOWN NOSAVE` | Bỏ qua việc tạo snapshot RDB trong bước shutdown | Chỉ khi chủ động chấp nhận hệ quả; **không dùng để “chữa” lỗi mất dữ liệu** |

Các tùy chọn này không thay thế chiến lược AOF, backup hay khôi phục. Đặc biệt, `NOSAVE` không phải một lời cam kết về độ bền của những ghi đang nằm trong đường AOF. Trong môi trường có nhiều replica hoặc Cluster, không dùng `SHUTDOWN` tùy tiện trên primary đang phục vụ tải.

### 4.2. Dừng bằng trình quản lý dịch vụ

Nếu Redis được chạy dưới systemd trên Linux, tên unit có thể là `redis-server` hoặc `redis` tùy gói cài đặt. Ví dụ với unit `redis-server`:

```bash
sudo systemctl status redis-server
sudo systemctl stop redis-server
sudo systemctl status redis-server
```

systemd quản lý vòng đời tiến trình, nên dừng bằng `systemctl stop` thường là cách rõ ràng nhất khi Redis do systemd sở hữu. Redis sẽ nhận tín hiệu dừng theo cấu hình dịch vụ; cần kiểm tra log để xác nhận đã dừng sạch.

Nếu Redis được chạy thủ công từ terminal bằng `redis-server ...`, việc dừng cần tác động đến **đúng tiến trình**. Ưu tiên `redis-cli SHUTDOWN` với đúng host/port hoặc gửi tín hiệu kết thúc thông thường tới tiến trình đúng; tránh buộc kết thúc đột ngột.

### 4.3. Dừng container bằng Docker

Với container Redis tên `redis-dev`:

```bash
docker stop --time 30 redis-dev
docker ps -a
docker logs --tail 30 redis-dev
```

`docker stop` gửi tín hiệu dừng cho tiến trình chính của container và đợi đến thời hạn cho phép trước khi cưỡng chế kết thúc nếu tiến trình chưa thoát. `--time 30` ở đây cho phép tối đa khoảng 30 giây cho quá trình dừng có kiểm soát, hữu ích khi có công việc lưu bền cần hoàn tất. Giá trị thực tế phải phù hợp dataset, lưu trữ và môi trường.

Dùng Docker Compose:

```bash
docker compose stop redis
docker compose ps -a
docker compose logs --tail 30 redis
```

`docker compose stop` **giữ container**, network và named volume; không giống `docker compose down`, vốn loại bỏ container/network do Compose quản lý. Với một lab đang giữ dữ liệu trong named volume, `down` thông thường vẫn giữ named volume, còn `down --volumes` xóa cả volume được Compose quản lý.

> Nếu Redis được Docker hoặc Compose quản lý, nên quản lý dừng/restart qua Docker/Compose để tránh khó phân biệt giữa container được yêu cầu dừng, process tự thoát và chính sách tự khởi động lại. Không cần chạy liên tiếp cả `SHUTDOWN` và `docker stop` để dừng cùng một instance.

## 5. Khởi động lại: chọn đúng thao tác

“Restart” có thể chỉ một trong các hành động sau:

| Thao tác | Kết quả | Có đọc lại cấu hình mới không? | Dữ liệu còn lại phụ thuộc |
| --- | --- | --- | --- |
| `systemctl restart redis-server` | Dừng rồi khởi động lại service cùng unit | Có, theo cấu hình/unit được dùng cho lần start mới | Persistence và nơi lưu file |
| `docker restart redis-dev` | Restart **cùng container** | Dùng lại lệnh/cấu hình container khi được tạo | Persistence và filesystem/volume |
| `docker compose restart redis` | Restart **container đang có** của service | **Không áp dụng** các thay đổi định nghĩa service mới trong `compose.yaml` | Persistence và volume hiện tại |
| `docker compose up -d --force-recreate redis` | Tạo lại container theo định nghĩa Compose hiện tại | **Có**, với thay đổi đã lưu trong Compose | Persistence trên volume được giữ lại |
| `docker compose down` rồi `up -d` | Xóa rồi tạo lại container theo Compose hiện tại | **Có** | Named volume còn tồn tại và Redis đã lưu dữ liệu |

Điểm quan trọng: chỉnh `compose.yaml` rồi chạy `docker compose restart` **không đủ để áp dụng các thay đổi về `command`, port mapping hoặc volume** của container. Hãy dùng `docker compose up -d` (Compose có thể tự tạo lại service khi phát hiện cấu hình khác), hoặc `docker compose up -d --force-recreate redis` khi cần chắc chắn tạo container mới.

Ví dụ:

```bash
# Khi service Redis đã tồn tại và không thay đổi định nghĩa:
docker compose restart redis

# Khi đã chỉnh compose.yaml, muốn tạo lại container theo cấu hình mới:
docker compose up -d --force-recreate redis

# Xác minh container mới đang chạy:
docker compose ps
docker compose exec redis redis-cli PING
```

**Không thêm `--volumes` hoặc thao tác xóa named volume** vào quy trình cập nhật cấu hình nếu bạn cần giữ dữ liệu. Dù volume còn nguyên, dữ liệu có thể không khôi phục đủ nếu AOF/RDB không được bật hoặc ghi thành công.

### 5.1. Mối quan hệ giữa restart và thời gian sẵn sàng

Trong lúc Redis restart:

1. Các kết nối TCP hiện có bị ngắt; ứng dụng Java sẽ cần kết nối lại theo chính sách client.
2. Redis khởi tạo cấu hình, mở tệp persistence và có thể cần thời gian nạp RDB/AOF.
3. Client phải đợi Redis sẵn sàng nhận lệnh; container “running” không bảo đảm giai đoạn nạp dữ liệu đã xong.
4. Sau khi Redis trả `PONG`, cần kiểm tra tiếp cấu hình runtime, vai trò node và dữ liệu quan trọng.

Một ứng dụng dùng Lettuce hoặc Jedis phải quản lý timeout/reconnect và tránh lặp lại những lệnh ghi không idempotent một cách mù quáng. Ví dụ, tự gửi lại `INCR` khi không biết lần gửi trước có thực thi hay chưa có thể làm tăng bộ đếm hai lần.

## 6. Lab Docker Compose: restart và đối chiếu cấu hình

### 6.1. Tạo cấu hình khởi đầu

Ví dụ sau dùng image `redis:7.4-alpine` làm tag minh họa thống nhất cho lab. Khi dùng phiên bản khác, hãy chọn tag tồn tại và kiểm tra hỗ trợ tham số Redis của phiên bản đó.

Tạo tệp `compose.yaml` trong thư mục lab:

```yaml
services:
  redis:
    image: redis:7.4-alpine
    ports:
      - "127.0.0.1:6379:6379"
    volumes:
      - redis_dev_data:/data
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --appendfsync
      - everysec
      - --maxmemory
      - 128mb
      - --maxmemory-policy
      - allkeys-lru
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    stop_grace_period: 30s

volumes:
  redis_dev_data:
```

Những lựa chọn trong lab:

- Redis ở cổng **6379 nội bộ**, publish qua **127.0.0.1:6379** của host, không tự mở ra mọi địa chỉ mạng.
- Named volume `redis_dev_data` mount tại `/data` để lưu AOF/RDB theo cấu hình.
- AOF được bật với `appendonly yes` và `appendfsync everysec`.
- `maxmemory 128mb` và `maxmemory-policy allkeys-lru` đặt giới hạn/chính sách eviction để quan sát.
- `healthcheck` giúp Compose phản ánh khả năng phản hồi lệnh `PING`.
- `stop_grace_period` cho Redis một khoảng dừng có kiểm soát khi Compose ngừng container.

Lưu ý `maxmemory 128mb` **không có nghĩa container Docker chỉ được cấp đúng 128 MiB RAM**: giới hạn `maxmemory` được Redis dùng để quyết định chính sách bộ nhớ/eviction; tiến trình còn có overhead, buffer và các khoản bộ nhớ khác. Giới hạn bộ nhớ của container là một cấu hình Docker riêng.

### 6.2. Khởi chạy và lập đường cơ sở

Trong thư mục chứa `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli INFO server
```

Sau đó kiểm tra trực tiếp cấu hình Redis runtime:

```bash
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose exec redis redis-cli CONFIG GET maxmemory-policy
docker compose exec redis redis-cli CONFIG GET appendonly
docker compose exec redis redis-cli CONFIG GET appendfsync
docker compose exec redis redis-cli CONFIG GET dir
```

Kỳ vọng:

| Tham số | Giá trị hợp lý sau khởi chạy | Giải thích |
| --- | --- | --- |
| `maxmemory` | `134217728` | `128 × 1024 × 1024` byte; Redis thường hiển thị số byte |
| `maxmemory-policy` | `allkeys-lru` | Chính sách eviction được cấu hình |
| `appendonly` | `yes` | AOF đang bật |
| `appendfsync` | `everysec` | Chính sách đồng bộ AOF |
| `dir` | Thư mục dữ liệu Redis, dự kiến `/data` trong image dùng cho lab | Nơi Redis đặt các tệp dữ liệu theo cấu hình |

Giá trị trả về thực tế có thể khác nếu container/image/config đã bị sửa hoặc bạn đang kết nối nhầm instance. Trong trường hợp đó, **đừng kết luận ngay cấu hình Compose bị lỗi**: trước hết xác nhận đúng container và lệnh khởi động, kiểm tra log.

### 6.3. Thay đổi runtime rồi restart

Lệnh `CONFIG SET` thay đổi một số tham số **ngay trên instance đang chạy**, không sửa tệp `compose.yaml`:

```bash
docker compose exec redis redis-cli CONFIG SET maxmemory 192mb
docker compose exec redis redis-cli CONFIG GET maxmemory
```

Lúc này `maxmemory` dự kiến là `201326592` byte, tương ứng 192 MiB. Nếu `CONFIG SET` trả `OK` thì Redis đã chấp nhận thay đổi runtime của tham số đó.

Dừng và chạy lại service:

```bash
docker compose restart redis
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli CONFIG GET maxmemory
```

Kỳ vọng `maxmemory` trở về `134217728` byte vì Redis khởi động với tham số `--maxmemory 128mb` đã được khai báo trong định nghĩa container ban đầu. Đây là ví dụ rõ ràng cho việc **`CONFIG SET` không tự động làm thay đổi nguồn cấu hình được sử dụng ở lần start sau**.

### 6.4. Đổi cấu hình khai báo và áp dụng bằng recreate

Trong `compose.yaml`, thay mục:

```yaml
- --maxmemory
- 128mb
```

thành:

```yaml
- --maxmemory
- 256mb
```

Hai đoạn trên là ví dụ thay **hai phần tử** trong mảng `command`, không phải một tệp Compose độc lập.

Sau khi lưu tệp:

```bash
docker compose config
docker compose up -d --force-recreate redis
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli CONFIG GET maxmemory
```

Kỳ vọng `maxmemory` là `268435456` byte (256 MiB). Nếu chỉ chạy `docker compose restart redis` sau khi sửa Compose, container cũ vẫn dùng định nghĩa tạo container cũ nên thay đổi cấu hình service chưa được áp dụng.

Đối với named volume, thao tác recreate theo định nghĩa Compose thường vẫn gắn lại volume cũ. Kiểm tra dữ liệu sau đó bằng `GET`, `EXISTS` và `INFO persistence`; đừng suy ra dữ liệu còn nguyên chỉ từ việc volume có tên giống trước.

## 7. Xác minh cấu hình thực tế bằng `CONFIG GET` và `INFO`

### 7.1. Hai nhóm lệnh có vai trò khác nhau

- `CONFIG GET` đọc **tham số cấu hình đang có hiệu lực** của instance mà client kết nối.
- `INFO` trả các chỉ số **trạng thái vận hành và thống kê**, thường chia thành các nhóm `server`, `memory`, `persistence`, `clients`, `replication`, `keyspace`, `stats`.

Ví dụ:

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET databases
redis-cli CONFIG GET port

redis-cli INFO server
redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO keyspace
redis-cli INFO replication
```

Các lệnh dùng `redis-cli` trên host chỉ đúng khi host có CLI và Redis đang publish ra host/port tương ứng. Nếu dùng Docker Compose mà host không có CLI, thay `redis-cli ...` bằng `docker compose exec redis redis-cli ...`.

**Ví dụ đối chiếu:** nếu `CONFIG GET appendonly` trả `yes`, hãy kiểm tra `INFO persistence` xem AOF có đang hoạt động, lần ghi gần nhất có lỗi không và có công việc rewrite đang chạy không. Không thể dùng riêng `CONFIG GET appendonly` làm bằng chứng mọi ghi đã bền vững.

### 7.2. Bảng kiểm các thông số cấu hình quan trọng

| Muốn xác minh | Lệnh | Đọc kết quả thế nào |
| --- | --- | --- |
| Phiên bản và tiến trình | `INFO server` | `redis_version`, `run_id`, `uptime_in_seconds` |
| Dịch vụ còn phản hồi | `PING` | `PONG` khi quyền/đường kết nối phù hợp |
| Giới hạn bộ nhớ | `CONFIG GET maxmemory` | Giá trị byte; `0` thường nghĩa là không đặt giới hạn qua `maxmemory` |
| Chính sách eviction | `CONFIG GET maxmemory-policy` | `noeviction`, `allkeys-lru`, `allkeys-lfu`... |
| Bộ nhớ đang dùng | `INFO memory` | `used_memory`, `used_memory_human` và các chỉ số bổ trợ |
| AOF có bật không | `CONFIG GET appendonly` | `yes`/`no` |
| Chính sách fsync | `CONFIG GET appendfsync` | Thường `everysec`, `always` hoặc `no` |
| RDB snapshot được cấu hình ra sao | `CONFIG GET save` | Điều kiện snapshot theo số giây/thay đổi; rỗng khi vô hiệu hóa theo cấu hình |
| Kết quả BGSAVE/AOF | `INFO persistence` | `rdb_last_bgsave_status`, `aof_last_write_status` và trạng thái job (tùy phiên bản) |
| Vai trò và replica | `ROLE` hoặc `INFO replication` | Primary/replica, tình trạng đồng bộ |
| Database/khóa | `INFO keyspace`, `DBSIZE` | Thống kê keyspace hoặc số khóa trong database hiện được chọn của instance |
| Cổng Redis | `CONFIG GET port` | Cổng **nội bộ Redis** đang lắng nghe, khác với published port của Docker trên host |
| Trạng thái client | `INFO clients` | Số kết nối, client đang block và chỉ số liên quan |

Khi quan sát Redis Cluster, kết quả `CONFIG GET` hoặc `INFO` chỉ mô tả **node được hỏi**. Muốn khẳng định cấu hình thống nhất toàn Cluster, phải kiểm tra từng node có liên quan. Các replica cũng là instance riêng và có thông số runtime riêng.

### 7.3. Đừng in bí mật vào log/terminal dùng chung

`CONFIG GET` có thể đọc các tùy chọn quản trị. Không cần truy vấn hoặc công bố cấu hình chứa credential để kiểm tra các tham số thông thường. Tài khoản được quản lý bằng ACL nên được cấp quyền cấu hình chỉ khi cần thiết.

Nếu `CONFIG GET` trả lỗi `NOPERM`, đó có thể là chính sách ACL. Lỗi này khác với Redis không chạy hoặc tham số không tồn tại; cần cấp quyền phù hợp theo quy trình quản trị thay vì vô hiệu hóa bảo vệ.

## 8. `CONFIG SET`, `CONFIG REWRITE` và giới hạn của việc lưu cấu hình

### 8.1. Thay đổi động bằng `CONFIG SET`

Một số tham số Redis có thể được cập nhật khi server đang chạy:

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG SET maxmemory 192mb
redis-cli CONFIG GET maxmemory
```

Không phải mọi cấu hình đều có thể thay đổi nóng. Redis có thể từ chối các tham số không hỗ trợ thay đổi runtime, tham số sai hoặc lệnh bị ACL chặn. Khi sửa thông số quan trọng như giới hạn bộ nhớ hay persistence, cần đánh giá hiệu ứng ngay lập tức đối với dữ liệu và độ trễ.

### 8.2. `CONFIG REWRITE` làm gì?

Nếu Redis được khởi động từ một tệp cấu hình có thể ghi, `CONFIG REWRITE` cố gắng ghi các giá trị cấu hình runtime được hỗ trợ trở lại **tệp cấu hình mà Redis đã dùng lúc khởi động**:

```bash
# Chỉ dùng khi đã xác nhận tệp cấu hình là nguồn cần lưu và Redis có quyền ghi.
redis-cli CONFIG REWRITE
```

Nhưng cần hiểu những giới hạn:

1. Nếu Redis được chạy **không có tệp redis.conf để rewrite**, lệnh có thể thất bại.
2. Nếu tệp được mount chỉ đọc hoặc quyền filesystem không cho phép ghi, rewrite sẽ thất bại.
3. Nếu Redis khởi chạy bằng **tham số dòng lệnh ghi đè** tệp cấu hình, tham số đó vẫn có thể thắng ở lần khởi động kế tiếp.
4. Việc rewrite trên một container có filesystem không được lưu bền không đảm bảo tệp tồn tại sau **recreate**.
5. Trong môi trường quản lý cấu hình qua Git, Compose, Helm hoặc tự động hóa, thay đổi file runtime bằng `CONFIG REWRITE` có thể gây lệch với nguồn cấu hình được quản lý; cần cập nhật nguồn khai báo thích hợp.

Với Compose của lab này, các tham số chính nằm ngay trong `command`. Cách lưu thay đổi lâu dài là **sửa `compose.yaml`**, sau đó recreate service và xác minh `CONFIG GET`. Không dựa vào `CONFIG REWRITE` để sửa các tham số đã được truyền qua command line.

### 8.3. Thứ tự kiểm tra khi cấu hình “không ăn”

Khi thấy một tham số khác giá trị mong muốn, lần lượt kiểm tra:

1. Client có kết nối **đúng instance** không? Cổng host, container service và tên node có đúng?
2. Lệnh đang chạy là `redis-server` với những tham số nào? Có truyền tệp `redis.conf` hay chỉ dùng command line?
3. Tệp cấu hình có thực sự được mount vào container và được Redis nạp không?
4. Có tham số dòng lệnh ghi đè nội dung trong tệp không?
5. Bạn đã **restart đúng tiến trình** hay chỉ restart client?
6. Với Compose, bạn đã **recreate** sau khi chỉnh định nghĩa service chưa?
7. `CONFIG SET` có đang tạo ra thay đổi runtime mà nguồn khởi động chưa được cập nhật không?

Đối chiếu kết quả bằng `CONFIG GET`, `INFO server`, lệnh khởi động container và log startup; khi trả lời được từng câu hỏi này thường tìm ra nguyên nhân mà không cần “thử restart nhiều lần”.

## 9. Dữ liệu trước và sau restart: cách kiểm chứng đúng

Redis thường giữ dữ liệu đang hoạt động trong RAM. Dừng và khởi động lại có thể giữ hoặc làm mất các cập nhật tùy vào **cấu hình persistence**, việc dừng sạch hay đột ngột, tệp lưu trữ còn nguyên hay không, và thời điểm khôi phục.

### 9.1. Viết bộ khóa kiểm tra

Trên instance lab:

```bash
redis-cli SET demo:restart:note "giu-lai"
redis-cli SET demo:restart:ttl "het-han-sau-300s" EX 300
redis-cli HSET demo:restart:user name "Linh" level "gold"
redis-cli GET demo:restart:note
redis-cli HGET demo:restart:user name
redis-cli TTL demo:restart:ttl
redis-cli INFO persistence
```

Nếu dùng Compose, các lệnh tương ứng có thể chạy qua:

```bash
docker compose exec redis redis-cli SET demo:restart:note "giu-lai"
docker compose exec redis redis-cli HSET demo:restart:user name "Linh"
docker compose exec redis redis-cli GET demo:restart:note
```

Sau khi restart **theo quy trình có kiểm soát**, xác minh:

```bash
redis-cli PING
redis-cli GET demo:restart:note
redis-cli HGET demo:restart:user name
redis-cli EXISTS demo:restart:ttl
redis-cli TTL demo:restart:ttl
redis-cli INFO persistence
```

Khi AOF/RDB và volume hoạt động đúng, những khóa không TTL như `demo:restart:note` và `demo:restart:user` **có thể được khôi phục**. Không sử dụng khóa có TTL làm phép thử duy nhất: Redis lưu thông tin hết hạn và khóa `demo:restart:ttl` có thể hết hạn trong thời gian dịch vụ dừng.

Nếu lệnh kiểm tra không trả giá trị mong muốn, hãy xem trạng thái persistence, nơi lưu `dir`, volume, log loading và đường truy cập instance. Không kết luận ngay Redis đã “xóa dữ liệu”.

### 9.2. RDB và AOF có ngữ nghĩa khác nhau

| Cơ chế | Vai trò khi restart | Điều cần ghi nhớ |
| --- | --- | --- |
| **RDB** | Redis có thể nạp snapshot gần nhất từ tệp RDB | Các cập nhật xảy ra sau snapshot chưa được ghi lại có thể mất khi sự cố |
| **AOF** | Redis có thể đọc lại nhật ký AOF để tái tạo trạng thái | Khả năng mất ghi phụ thuộc `appendfsync`, trạng thái đĩa và cách dừng |
| **Không có persistence** | Dữ liệu RAM không được lưu để tải lại sau khi tiến trình kết thúc | Không kỳ vọng khôi phục khóa chỉ nhờ restart |
| **Docker volume** | Giữ các tệp RDB/AOF khi container bị xóa/tạo lại | Volume không tự biến dữ liệu RAM thành dữ liệu bền |
| **Replication** | Đồng bộ dữ liệu giữa primary và replica | Không thay thế backup; bản sao có thể trễ và lỗi/xóa nhầm cũng có thể được sao chép |

Khi AOF và RDB cùng được cấu hình, Redis thường ưu tiên AOF để phục hồi nếu AOF hợp lệ và được dùng theo chế độ khởi động đó. Chi tiết định dạng tệp và quy trình rewrite thay đổi theo phiên bản. Muốn chứng minh tính bền vững với lỗi đột ngột phải thiết kế thử nghiệm phù hợp, không chỉ thử `docker compose restart` trong điều kiện bình thường.

### 9.3. Bộ nhớ và dữ liệu “không giữ được” qua restart

Ngoài tập khóa còn trong RAM, Redis có những trạng thái gắn với kết nối và vòng đời tiến trình:

- Các kết nối client và transaction chưa hoàn tất không tiếp tục nguyên trạng sau restart.
- Subscriber Pub/Sub phải kết nối và subscribe lại; thông báo Pub/Sub đã bỏ lỡ không được tự động phát lại.
- Lua script cache và các trạng thái không được persistence bảo đảm có thể phải nạp/thiết lập lại tùy phiên bản.
- Một bộ khóa được ghi vào Redis **không có persistence** không được bảo đảm tồn tại sau khi Redis ngừng tiến trình.
- Với hệ thống có replica hoặc Cluster, vai trò và topology có thể thay đổi sau sự cố/failover.

Ứng dụng Java cần thiết kế hoạt động sau reconnect, khôi phục subscription hoặc khởi tạo dữ liệu phù hợp với loại trạng thái đã sử dụng.

## 10. Phân biệt stop, restart, recreate và kill

```mermaid
flowchart TD
    Running["Redis đang chạy"] -->|"docker stop / systemctl stop / SHUTDOWN"| Stop["Dừng có kiểm soát"]
    Running -->|"Mất nguồn / SIGKILL / crash"| Crash["Dừng bất thường"]
    Stop -->|"start / restart"| Boot["Tạo tiến trình Redis mới"]
    Crash -->|"khởi động lại"| Boot
    Boot --> Load["Nạp RDB/AOF nếu được cấu hình"]
    Load --> Ready["PING, CONFIG GET, INFO và kiểm tra khóa"]
```

| Tình huống | Hành vi điển hình | Rủi ro cần đánh giá |
| --- | --- | --- |
| `docker compose stop redis` | Dừng container/service nhưng giữ container và volume | Mất kết nối tạm thời; cần đợi shutdown hoàn tất |
| `docker compose restart redis` | Stop/start container cũ | Cấu hình Compose mới chưa được áp dụng |
| `docker compose up -d --force-recreate redis` | Tạo lại container theo cấu hình Compose đã lưu | Filesystem riêng của container bị thay; cần volume cho dữ liệu |
| `docker compose down` | Xóa container/network, giữ named volume theo mặc định | Tất cả kết nối đến service bị ngắt; data phụ thuộc persistence/volume |
| `docker compose down --volumes` | Xóa thêm named volume được quản lý | **Mất dữ liệu trên volume** nếu không có bản sao |
| `docker kill redis-dev` | Buộc dừng tiến trình container ngay | Không có thời gian dừng sạch, có thể mất ghi chưa bền |
| Host/máy ảo crash | Redis không thực hiện shutdown có kiểm soát | Khả năng khôi phục phụ thuộc RDB/AOF và lưu trữ |

`docker kill`, `kill -9` và các cách ép tiến trình thoát không nên là lựa chọn mặc định cho bảo trì. Lưu ý `docker stop` cũng có thể cưỡng chế dừng nếu hết thời gian chờ; đặt grace period phù hợp và đọc log shutdown khi cần.

## 11. Xác minh sau restart theo từng lớp

### 11.1. Lớp tiến trình và kết nối

```bash
docker compose ps
docker compose logs --tail 50 redis
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli INFO server
```

Kỳ vọng service được khởi động, Redis trả `PONG` và `INFO server` cung cấp thông tin instance. Có thể ghi lại `run_id` trước/sau để xác nhận Redis thực sự chạy tiến trình mới. Với service systemd, dùng `systemctl status` và log của unit tương ứng.

### 11.2. Lớp cấu hình

```bash
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose exec redis redis-cli CONFIG GET maxmemory-policy
docker compose exec redis redis-cli CONFIG GET appendonly
docker compose exec redis redis-cli CONFIG GET appendfsync
docker compose exec redis redis-cli CONFIG GET dir
```

Đối chiếu giá trị **thực nhận** với mục tiêu trong Compose/config đã sửa. Đây là bằng chứng mạnh hơn việc chỉ mở file và đọc nội dung.

### 11.3. Lớp dữ liệu và lưu bền

```bash
docker compose exec redis redis-cli INFO persistence
docker compose exec redis redis-cli INFO keyspace
docker compose exec redis redis-cli GET demo:restart:note
docker compose exec redis redis-cli HGET demo:restart:user name
docker compose exec redis redis-cli TTL demo:restart:ttl
```

`INFO keyspace` thống kê khóa theo database logic có dữ liệu. `TTL` có thể trả `-2` nếu khóa không còn tồn tại và `-1` nếu tồn tại nhưng không có TTL. Nếu kiểm tra replica, xác định nó đã đồng bộ hoàn tất trước khi dùng kết quả để khẳng định về dữ liệu của primary.

### 11.4. Lớp ứng dụng

Ứng dụng Java phải kết nối được từ **đúng nơi nó chạy**:

- Java trên host dùng host/port mà Docker đã publish, ví dụ `127.0.0.1:6379`.
- Java chạy trong cùng Compose network dùng tên service và cổng nội bộ, ví dụ `redis:6379`.
- Khi Redis bật ACL/TLS, client phải dùng thiết lập tương ứng.

Ngoài `PING`, hãy thực hiện một truy vấn đọc/ghi nhỏ giống luồng nghiệp vụ thực tế. Một instance trả `PONG` nhưng ứng dụng dùng sai database, sai key prefix hoặc sai authentication vẫn có thể hoạt động không đúng.

## 12. Lỗi thường gặp khi dừng, restart và xác minh

| Hiện tượng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `PING` thất bại ngay sau restart | Redis vẫn đang khởi động/nạp AOF, container chưa chạy hoặc sai host/port | Xem `docker compose ps`, log, healthcheck; thử đúng endpoint sau khi server sẵn sàng |
| `CONFIG GET` không đổi sau khi sửa Compose | Dùng `docker compose restart` cho container cũ | Chạy `docker compose up -d --force-recreate redis` rồi readback |
| `CONFIG SET` đúng nhưng restart lại mất | Thay đổi chỉ ở runtime, nguồn khởi động giữ nguyên | Sửa `redis.conf`/Compose/command theo quy trình triển khai rồi restart/recreate |
| `CONFIG REWRITE` báo lỗi | Không có tệp cấu hình để rewrite, tệp read-only, quyền không đủ | Xác nhận nguồn cấu hình; cập nhật tệp quản lý thay vì cố rewrite |
| `CONFIG GET maxmemory` khác kỳ vọng | Đang truy cập nhầm instance hoặc tham số dòng lệnh ghi đè | Kiểm tra cổng, container, `INFO server` và cấu hình command |
| `NOAUTH` hoặc `NOPERM` | Client chưa xác thực hoặc thiếu quyền ACL | Kiểm tra credential/quyền theo quản trị; không tắt bảo vệ tùy tiện |
| Dữ liệu biến mất sau recreate | Không bật persistence, mount sai đường dẫn hoặc xóa volume | Xem `INFO persistence`, `dir`, định nghĩa volume và log load |
| Khóa có TTL biến mất sau restart | TTL hết hạn trong thời gian Redis dừng | Kiểm tra `TTL` trước/sau; thử bằng khóa **không có TTL** để đánh giá persistence |
| Redis không shutdown hoàn chỉnh | Job persistence hoặc I/O mất thời gian hơn grace period | Tăng grace period có cơ sở; xem log, disk I/O, free space và trạng thái persistence |
| Container chạy nhưng Redis không trả lời | Lỗi cấu hình, nạp dữ liệu chưa xong hoặc tiến trình Redis lỗi | Kiểm tra log startup, trạng thái process và healthcheck |
| Đọc từ replica khác kết quả vừa ghi | Replication bất đồng bộ hoặc failover chưa ổn định | Xem `INFO replication`, chọn nguồn đọc phù hợp và thiết kế nhất quán |
| Sau restart client Java liên tục timeout | Kết nối cũ bị ngắt, endpoint đổi hoặc retry không phù hợp | Kiểm tra hostname/port, health, timeout, reconnect và số lượng kết nối |

Không nên xử lý lỗi bằng cách xóa dữ liệu hoặc tắt cơ chế bảo vệ. Ưu tiên kiểm tra bằng chứng từ process, log, config runtime và tệp persistence.

## 13. Checklist vận hành cho một lần thay đổi cấu hình

Giả sử muốn chuyển `maxmemory` từ 128 MiB lên 256 MiB ở Redis dev trong Docker Compose.

**Trước khi thay đổi:**

1. Xác định service/container, Redis version, role và người dùng đang kết nối.
2. Lưu lại `CONFIG GET maxmemory`, `CONFIG GET appendonly`, `INFO persistence` và dữ liệu mẫu không TTL.
3. Kiểm tra named volume đang mount đúng đường dẫn dữ liệu Redis.
4. Xem quy trình dừng và thời gian cần cho persistence; bảo đảm ứng dụng có thể reconnect.

**Thực hiện thay đổi:**

1. Sửa tham số `--maxmemory 256mb` trong `compose.yaml`.
2. Chạy `docker compose config` để phát hiện lỗi khai báo.
3. Chạy `docker compose up -d --force-recreate redis` để áp dụng định nghĩa mới.
4. Kiểm tra `docker compose ps` và log khởi động.

**Nghiệm thu:**

1. `PING` trả `PONG`; `INFO server` cho thấy instance chạy bình thường.
2. `CONFIG GET maxmemory` trả `268435456` byte.
3. `CONFIG GET appendonly` và `INFO persistence` phản ánh chính sách persistence mong muốn.
4. Khóa kiểm tra không TTL đã được khôi phục theo cơ chế lưu bền.
5. Ứng dụng Java kết nối và thực hiện được thao tác nghiệp vụ mẫu; đo lại độ trễ nếu có thay đổi liên quan memory/persistence.

Checklist này cũng áp dụng cho việc sửa `appendfsync` hoặc chính sách eviction, nhưng **tác động của từng tham số khác nhau**. Ví dụ, thay đổi eviction policy có thể khiến Redis loại bỏ khóa dưới áp lực bộ nhớ; thay đổi persistence có thể tạo công việc ghi đĩa và ảnh hưởng latency.

## 14. Câu hỏi vận dụng

**Câu 1.** Bạn sửa `compose.yaml` từ `--maxmemory 128mb` thành `--maxmemory 256mb`, chạy `docker compose restart redis` và thấy `CONFIG GET maxmemory` vẫn là `134217728`. Vì sao?

**Đáp án:** `restart` dùng lại container cũ và tham số tạo container cũ. Cần tạo lại container theo định nghĩa Compose mới, ví dụ `docker compose up -d --force-recreate redis`, rồi xác minh runtime.

**Câu 2.** Redis đang chạy báo `CONFIG GET appendonly` là `yes`. Có thể khẳng định mọi ghi nhận được `OK` đều đã xuống đĩa không?

**Đáp án:** Không. Phải xét `appendfsync`, tình trạng AOF và trạng thái đồng bộ. `everysec` là chính sách thông thường chứ không tạo bảo đảm bền vững ngay cho mọi lệnh.

**Câu 3.** Sau restart, khóa `demo:restart:ttl` biến mất nhưng khóa `demo:restart:note` vẫn còn. Đây có phải lỗi lưu bền không?

**Đáp án:** Chưa chắc. Khóa đầu có TTL và có thể hết hạn khi Redis tắt; khóa thứ hai không TTL. Hãy đối chiếu thời gian sống, log và trạng thái persistence.

**Câu 4.** Một client gửi `SHUTDOWN` rồi nhận “connection closed”. Bước tiếp theo là gì?

**Đáp án:** Kiểm tra Redis đã dừng chưa bằng process/container state, lệnh `PING` và log. Server đóng kết nối lúc shutdown có thể là hành vi dự kiến.

**Câu 5.** `CONFIG SET maxmemory 192mb` trả `OK`, nhưng `CONFIG REWRITE` trả lỗi. Nên làm gì?

**Đáp án:** Kiểm tra Redis có được khởi chạy bằng tệp `redis.conf` có thể ghi hay không. Với Compose quản lý tham số qua `command`, hãy cập nhật `compose.yaml` rồi recreate; đừng mặc định runtime change đã bền qua restart.

**Câu 6.** Sau `docker compose up -d --force-recreate redis`, service báo Up nhưng ứng dụng Java chưa truy cập được. Cần kiểm tra gì?

**Đáp án:** Kiểm tra Redis đang nạp dữ liệu hay đã sẵn sàng qua `redis-cli PING`, log và healthcheck; sau đó xác nhận địa chỉ/port, authentication và cơ chế reconnect của Java.

**Câu 7.** Nếu Redis Cluster có ba primary và ba replica, bạn chạy `CONFIG GET maxmemory` tại một node. Có thể kết luận mọi node có cùng cấu hình đó không?

**Đáp án:** Không. `CONFIG GET` phản ánh instance được truy vấn. Cần xác minh từng node có liên quan, nhất là khi cấu hình được triển khai riêng theo node.

## 15. Ghi nhớ

- **Dừng có kiểm soát** cho Redis cơ hội kết thúc công việc cần thiết; dừng cưỡng bức có thể bỏ qua các bước đó. Restart luôn làm gián đoạn kết nối hiện có.
- **`docker compose restart` khởi động lại container cũ; `docker compose up -d --force-recreate` tạo container theo cấu hình mới**. Hai thao tác không tương đương khi sửa Compose.
- **`CONFIG GET` và `INFO` là bằng chứng cấu hình/trạng thái thực tế** trên instance đã kết nối. Chỉ đọc `redis.conf` hoặc `compose.yaml` là chưa đủ.
- **`CONFIG SET` thay đổi runtime**, còn việc giữ thay đổi sau restart phụ thuộc nguồn cấu hình. `CONFIG REWRITE` chỉ có ý nghĩa trong điều kiện phù hợp và không thay thế cập nhật khai báo do Compose/automation quản lý.
- **Redis persistence và Docker volume giải quyết hai phần khác nhau**: ghi trạng thái ra tệp và giữ tệp giữa các vòng đời container. TTL vẫn chạy theo thời gian thực, kể cả khi server dừng.
- **Nghiệm thu restart ở cả ba lớp:** tiến trình/kết nối sẵn sàng, cấu hình runtime đúng, và dữ liệu/nghiệp vụ phục hồi như mong đợi.

Khi thực hiện được quy trình trên một instance Redis dev, bạn đã có nền tảng đáng tin cậy để thay đổi cấu hình cache, TTL, AOF/RDB, giao dịch và kiểm tra hành vi Java client. Với replication hoặc Cluster, bổ sung bước kiểm tra role, đồng bộ và định tuyến cho từng node trước khi đánh giá hệ thống đã hoạt động bình thường.

