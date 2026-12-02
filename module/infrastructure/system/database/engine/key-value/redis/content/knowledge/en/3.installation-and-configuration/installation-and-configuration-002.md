# Cài đặt môi trường phát triển và chạy Redis bằng Docker

Trong phần **Cài đặt và cấu hình**, cách nhanh để học Redis là chạy một Redis server trong Docker, kết nối bằng `redis-cli` rồi thử thao tác với key, String, Hash, Set, Sorted Set, Stream và TTL. Cách này giúp dựng lại môi trường nhất quán trên Windows, macOS và Linux mà không phải cài Redis trực tiếp vào hệ điều hành của máy lập trình.

Bài học hướng dẫn hai cách khởi chạy **Redis standalone cho môi trường phát triển**: dùng `docker run` để thử nhanh và dùng **Docker Compose** để có cấu hình lặp lại, volume lưu dữ liệu và khả năng kiểm tra trạng thái. Các ví dụ chủ động giới hạn cổng Redis ở `127.0.0.1` trên máy phát triển. Những phần về giao dịch, lưu bền, replication, Redis Cluster và Java client sẽ có thể sử dụng cùng môi trường này làm nền tảng.

> **Phạm vi:** Đây là môi trường học tập và phát triển cục bộ, chạy một Redis instance. Docker Compose không tự biến instance này thành một Redis Cluster hoặc hệ thống có failover. Redis dùng giao thức riêng (RESP), không phải HTTP, nên không kiểm tra bằng cách mở `http://localhost:6379` trong trình duyệt.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Kiểm tra Docker Engine/Docker Desktop và lệnh Docker Compose đã sẵn sàng.
2. Kéo một image Redis có tag cụ thể, chạy Redis container và truy cập bằng `redis-cli`.
3. Hiểu sự khác nhau giữa **image**, **container**, **port mapping**, **volume** và **service Compose**.
4. Viết `compose.yaml` để chạy Redis với AOF, health check và named volume.
5. Kết nối ứng dụng trên host và ứng dụng trong cùng Compose network tới Redis bằng đúng host/port.
6. Dừng, khởi động lại, xem log và xác minh dữ liệu có còn sau khi tạo lại container.
7. Xử lý các lỗi phổ biến: Docker daemon chưa chạy, trùng cổng, nhầm `localhost`, Redis chưa sẵn sàng và mất dữ liệu do xóa volume.

## 2. Kiến trúc môi trường phát triển

```mermaid
flowchart LR
    Host["Máy phát triển<br/>Windows / macOS / Linux"]
    subgraph Docker["Docker Engine"]
        Redis["Redis container<br/>redis-server :6379"]
        Volume[("Named volume<br/>/data")]
        Redis <--> Volume
    end
    App["Ứng dụng Java trên host<br/>redis://127.0.0.1:6379"] -->|"Port mapping 127.0.0.1:6379"| Redis
    CLI["redis-cli qua docker exec"] --> Redis
```

Các thuật ngữ trong sơ đồ:

| Thành phần | Ý nghĩa trong bài |
| --- | --- |
| **Image** | Gói để tạo container, ví dụ `redis:7.4-alpine`. Image có tag xác định dòng phiên bản được chọn. |
| **Container** | Một bản chạy của image; ở đây chứa tiến trình `redis-server`. |
| **Host** | Máy hệ điều hành chạy Docker Desktop/Engine và công cụ lập trình của bạn. |
| **Container port** | Redis lắng nghe ở cổng `6379` bên trong container. |
| **Published host port** | Docker ánh xạ cổng của host đến cổng Redis trong container; ví dụ `127.0.0.1:6379:6379`. |
| **Volume** | Khu vực lưu dữ liệu do Docker quản lý; có thể sống tiếp sau khi container bị xóa. |
| **Compose service** | Khai báo một dịch vụ trong `compose.yaml` để Docker tạo/chạy container, mạng và volume theo cấu hình. |

Cùng một image có thể tạo nhiều container Redis, nhưng mỗi container cần tên, cổng host và tài nguyên phù hợp. Dữ liệu trong RAM của Redis không tự tồn tại mãi nếu container mất; muốn khôi phục sau khi dừng/tạo lại, cần **cơ chế lưu bền Redis** kết hợp **vị trí lưu tệp nằm trên volume**.

## 3. Chuẩn bị Docker và kiểm tra điều kiện

Cài đặt một trong các phương án phù hợp hệ điều hành:

- **Windows/macOS:** Docker Desktop cùng Docker Engine và Docker Compose đi kèm. Trên Windows, dùng chế độ Linux containers; Docker Desktop có thể cần WSL 2 hoặc nền ảo hóa phù hợp.
- **Linux:** Docker Engine và **Docker Compose plugin**. Tài khoản chạy lệnh phải có quyền sử dụng Docker daemon.
- **Mọi hệ điều hành:** Terminal như PowerShell, Terminal hoặc shell Linux; cần có kết nối tới registry để tải image lần đầu.

Mở terminal, chạy:

```bash
docker --version
docker compose version
docker info
```

Điều kiện đạt:

- `docker --version` cho thấy Docker CLI có mặt.
- `docker compose version` trả phiên bản Compose plugin (khác lệnh legacy `docker-compose`).
- `docker info` lấy được thông tin từ **Docker daemon**, không báo lỗi kết nối engine.

Nếu `docker info` báo `Cannot connect to the Docker daemon`, hãy khởi động Docker Desktop/Engine và xác nhận phiên Docker đang dùng là Linux containers. Khi gặp lỗi quyền trên Linux, kiểm tra quyền truy cập Docker daemon theo hướng dẫn quản trị của môi trường; quyền này tương đương quyền thao tác rất cao trên máy, nên không tùy tiện cấp cho mọi tài khoản.

**Tài nguyên khởi đầu:** một Redis nhỏ cho thực hành thường không cần tài nguyên lớn, nhưng máy vẫn phải đủ RAM cho Docker, IDE Java và các dịch vụ khác. Đặt giới hạn bộ nhớ cần căn cứ tải thực tế; không nên lấy số liệu một bài thử nhỏ để suy ra cấu hình production.

## 4. Chọn image Redis và kiểm tra phiên bản

Ví dụ trong bài dùng tag minh họa `redis:7.4-alpine` từ image Redis trên Docker Hub. Dùng cùng một tag trong tất cả lệnh bên dưới để các kết quả nhất quán:

```bash
docker pull redis:7.4-alpine
docker image ls redis
```

Tag có phiên bản cụ thể giúp giảm thay đổi ngoài ý muốn so với `redis:latest`. Tuy nhiên, **tag vẫn có thể được cập nhật để phát hành bản vá**; nếu nhóm cần tái lập image chính xác tuyệt đối, hãy cố định **image digest** trong cấu hình đã được kiểm thử. Khi học với một phiên bản Redis khác, cập nhật tag, xác minh image có sẵn và đối chiếu tính năng với phiên bản đó.

Để xem thông tin Redis server được đóng gói trong image mà chưa chạy instance dài hạn:

```bash
docker run --rm redis:7.4-alpine redis-server --version
```

Tùy tag, Redis có thể khác nhau về tính năng, tùy chọn cấu hình, license và định dạng persistence. Những lệnh cơ bản `PING`, `GET`, `SET`, `HSET`, `SADD`, `ZADD` và `XADD` được dùng ở bài này thuộc nhóm lệnh nền tảng.

## 5. Cách 1 — Chạy Redis nhanh bằng `docker run`

### 5.1. Khởi động container

```bash
docker run --name redis-dev -d -p 127.0.0.1:6379:6379 redis:7.4-alpine
```

Giải thích:

- `--name redis-dev`: đặt tên container để dễ quản lý.
- `-d`: chạy container ở chế độ nền.
- `-p 127.0.0.1:6379:6379`: chỉ công bố cổng **6379 của host trên địa chỉ loopback** và chuyển đến cổng **6379 trong container**.
- `redis:7.4-alpine`: dùng image đã chọn.

Không thêm `-p 6379:6379` khi chỉ cần truy cập từ chính máy phát triển: trên một số cấu hình, nó có thể mở cổng trên tất cả địa chỉ mạng của host. Giới hạn host binding là lớp giảm rủi ro đơn giản cho môi trường cục bộ, nhưng không thay thế cơ chế kiểm soát truy cập khi dùng Redis trên mạng nhiều người.

Nếu `docker run` trả một container ID và không có lỗi, dùng:

```bash
docker ps
docker logs --tail 30 redis-dev
docker exec redis-dev redis-cli PING
```

Kết quả mong đợi:

```text
PONG
```

`PING` ở đây được thực hiện **bên trong container** qua `docker exec`, do đó không yêu cầu cài `redis-cli` trên máy host. `docker ps` hiển thị container đang chạy và cấu hình port mapping, trong khi `docker logs` giúp phát hiện Redis khởi động lỗi.

### 5.2. Mở Redis CLI và thao tác trực tiếp

Để sử dụng giao diện tương tác:

```bash
docker exec -it redis-dev redis-cli
```

Trong cửa sổ `redis-cli` xuất hiện, thử các lệnh:

```redis
PING
SET greeting "Xin chao Redis"
GET greeting
SET cache:product:9 "keyboard" EX 120
TTL cache:product:9
HSET user:42 name "Linh" tier "gold"
HGET user:42 name
SADD users:online 42 81 42
SCARD users:online
ZADD leaderboard:weekly 100 user:42 120 user:81
ZRANGE leaderboard:weekly 0 -1 WITHSCORES
XADD stream:orders * order_id o1001 event created
XRANGE stream:orders - +
TYPE user:42
DBSIZE
```

Giải thích nhanh:

- `SET`/`GET` thao tác giá trị String; `EX 120` đặt TTL **120 giây**, nên `TTL` sẽ thay đổi theo thời gian.
- `HSET`/`HGET` lưu và lấy field trong một Hash.
- `SADD` không chèn thành viên trùng lặp; `SCARD` trả số phần tử duy nhất.
- `ZADD` ghi điểm cho Sorted Set; `ZRANGE ... WITHSCORES` trả thành viên cùng score theo thứ tự tăng dần khi không có `REV`.
- `XADD` thêm bản ghi vào Stream, `XRANGE` đọc các bản ghi; dấu `*` yêu cầu Redis sinh ID.
- `TYPE` trả kiểu dữ liệu của khóa, còn `DBSIZE` trả số khóa trong database được chọn.

Sau khi thử, nhập `QUIT` để thoát. Trong chế độ tương tác, dấu nháy quanh chuỗi giúp Redis CLI phân biệt tham số có dấu cách; nếu chạy `XADD` trực tiếp từ shell thay vì ở CLI tương tác, hãy đặt dấu `*` trong dấu nháy để shell không xử lý ký tự đặc biệt.

### 5.3. Truy cập Redis từ host

Nếu host có cài `redis-cli`, thử:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
```

Ứng dụng Java chạy **trên host** cũng dùng địa chỉ `127.0.0.1:6379` hoặc URL `redis://127.0.0.1:6379`. Lệnh `docker exec ... PING` chứng minh Redis hoạt động bên trong container; kiểm tra từ host giúp xác nhận thêm **port mapping** và kết nối mạng.

Một URL Redis thông thường có dạng:

```text
redis://<host>:<port>
```

Redis dùng TCP/RESP, không có đường dẫn HTTP như `/api/cache`. Các thông tin về username, mật khẩu hoặc TLS chỉ cần cấu hình thêm khi Redis server thực tế có bật các cơ chế tương ứng.

### 5.4. Dừng, khởi động và dọn container chạy thử

```bash
docker stop redis-dev
docker start redis-dev
docker exec redis-dev redis-cli PING
```

`docker stop` dừng tiến trình Redis một cách có kiểm soát; `docker start` chạy lại **cùng container**. Với cấu hình `docker run` phía trên, Redis sử dụng các thiết lập lưu bền mặc định của image/Redis và ghi tệp vào filesystem của container nếu có. Không nên xem filesystem đó là nơi lưu dữ liệu dài hạn: **xóa và tạo mới container không bảo đảm giữ dữ liệu cũ**.

Khi đã hoàn tất Cách 1 và muốn chuyển sang Compose ở Cách 2, giải phóng tên container cùng cổng host bằng:

```bash
docker stop redis-dev
docker rm redis-dev
```

Hai lệnh này xóa **container thử nhanh** để tránh xung đột cổng `6379`. Nếu đang giữ dữ liệu cần dùng, hãy sao lưu hoặc xuất dữ liệu trước khi xóa; phần Compose bên dưới sẽ tạo một **named volume** dành riêng cho dữ liệu thực hành lâu dài hơn.

## 6. Cách 2 — Chạy bằng Docker Compose và lưu dữ liệu

Compose phù hợp khi muốn có một cấu hình có thể đưa vào repository học tập hoặc dùng chung trong nhóm. Thay vì phải nhớ một chuỗi tham số `docker run`, bạn khai báo service, network, port, volume và health check trong một tệp.

### 6.1. Tạo cấu trúc thư mục

Tạo một thư mục cho bài thực hành, ví dụ:

```text
redis-lab/
└── compose.yaml
```

Nội dung tệp `compose.yaml`:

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
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

volumes:
  redis_dev_data:
```

Ý nghĩa những cấu hình quan trọng:

| Thành phần | Vai trò |
| --- | --- |
| `services.redis` | Service Redis; Compose dùng tên `redis` để định danh service trong mạng Compose. |
| `image` | Lấy image Redis theo tag đã chọn. |
| `ports` | Cho phép ứng dụng trên host kết nối tới Redis qua `127.0.0.1:6379`. |
| `volumes: redis_dev_data:/data` | Mount named volume tại `/data`, vị trí Redis lưu các tệp persistence theo cấu hình trong ví dụ. |
| `command` | Chạy `redis-server` và bật AOF với chính sách `appendfsync everysec`. |
| `healthcheck` | Gọi `redis-cli ping` bên trong container theo chu kỳ để báo Redis có đang phản hồi hay không. |
| `volumes.redis_dev_data` | Khai báo named volume do Docker quản lý, dùng lại khi Compose tạo lại container. |

**AOF (Append Only File)** ghi lại những thay đổi cần thiết để phục hồi dữ liệu. `appendfsync everysec` hướng đến đồng bộ ra ổ đĩa khoảng mỗi giây; đây không phải cam kết dữ liệu của mọi lệnh vừa trả thành công đều đã được fsync. Redis còn có cơ chế RDB snapshot, và các tùy chọn cụ thể phụ thuộc phiên bản/cấu hình. Volume giữ **các tệp lưu bền**, còn AOF/RDB quyết định liệu có gì hữu ích được ghi vào đó để khôi phục.

### 6.2. Khởi động và xác minh

Mở terminal trong thư mục chứa `compose.yaml` rồi chạy:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 30 redis
docker compose exec redis redis-cli PING
```

- `docker compose config` kiểm tra và hiển thị cấu hình Compose đã được xử lý.
- `docker compose up -d` tạo network, volume và container khi cần, sau đó chạy nền.
- `docker compose ps` hiển thị trạng thái service, cổng và health.
- `docker compose logs --tail 30 redis` xem log service Redis.
- `docker compose exec redis redis-cli PING` gửi `PING` từ container đang chạy.

Nếu health check chưa chuyển `healthy` ngay khi khởi động, kiểm tra log và thử lại sau khi Redis đã khởi động xong. Health check `PING` chỉ xác nhận Redis trả lời lệnh tại thời điểm kiểm tra; nó không bảo đảm hệ thống đã đạt tất cả yêu cầu vận hành, an toàn dữ liệu hay sẵn sàng xử lý mọi nghiệp vụ.

### 6.3. Kiểm tra dữ liệu còn sau khi tạo lại container

Chạy trong thư mục Compose:

```bash
docker compose exec redis redis-cli SET demo:persist "hello" 
docker compose exec redis redis-cli GET demo:persist
docker compose down
docker compose up -d
docker compose exec redis redis-cli GET demo:persist
```

Kết quả `GET` sau khi chạy lại **dự kiến** là `"hello"` trong trường hợp Redis kết thúc bình thường, dữ liệu đã được ghi bền phù hợp và named volume vẫn tồn tại.

Hãy hiểu rõ hai lớp khác nhau:

1. **Redis persistence:** Redis ghi dữ liệu ra AOF/RDB theo cấu hình.
2. **Docker volume:** Docker giữ các tệp đó khi container bị tạo lại.

`docker compose down` mặc định xóa container và network của project nhưng **giữ lại named volumes** đã khai báo. Vì vậy lần `up` tiếp theo có thể mount cùng volume để Redis tải lại dữ liệu. Ngược lại, khi dùng:

```bash
# Chỉ thực hiện nếu chủ động muốn xóa dữ liệu thực hành.
docker compose down --volumes
```

Compose sẽ xóa cả named volume thuộc project và **mất dữ liệu Redis nằm trong volume đó** nếu chưa có bản sao ở nơi khác. Đây là lệnh đặt lại lab, không phải lệnh dừng thông thường.

### 6.4. Xem log và theo dõi tài nguyên

```bash
docker compose logs -f redis
docker compose stats redis
docker compose exec redis redis-cli INFO memory
docker compose exec redis redis-cli INFO persistence
docker compose exec redis redis-cli INFO server
```

`logs -f` theo dõi log cho tới khi bạn dừng việc xem bằng `Ctrl+C`. `INFO memory` phản ánh bộ nhớ Redis, `INFO persistence` báo trạng thái lưu bền và `INFO server` cho biết phiên bản Redis đang chạy. `docker compose stats` cho thấy mức dùng tài nguyên ở container. Kết hợp hai nguồn số liệu để hiểu mức tải RAM/CPU của instance.

## 7. Kết nối ứng dụng Java: host và container có địa chỉ khác nhau

Địa chỉ để kết nối Redis phụ thuộc **ứng dụng Java chạy ở đâu**.

| Ứng dụng Java chạy ở đâu? | Redis host | Cổng Redis | URL thường dùng |
| --- | --- | --- | --- |
| Trực tiếp trên máy phát triển | `127.0.0.1` hoặc `localhost` | `6379` (host port) | `redis://127.0.0.1:6379` |
| Trong một service khác **cùng mạng Compose** | `redis` | `6379` (container port) | `redis://redis:6379` |
| Trong một container **khác mạng Compose** | Không thể mặc định dùng `redis` | Phụ thuộc cấu hình mạng | Cần kết nối hai service vào một network phù hợp hoặc cấu hình endpoint chủ đích |

**Lỗi phổ biến:** Java chạy trong container và dùng `localhost:6379`. Khi đó `localhost` chỉ **chính container Java**, không phải container Redis. Trong mạng Compose, service Redis được phân giải bằng tên `redis` nhờ DNS nội bộ của Docker.

### 7.1. Ví dụ client Java với Lettuce

Lettuce là một Redis client thường gặp trong hệ sinh thái Java. Khi dự án đã có dependency `lettuce-core` tương thích, có thể dùng ví dụ tối giản sau:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisLocalCheck {
    public static void main(String[] args) {
        String redisUrl = System.getenv().getOrDefault(
            "REDIS_URL", "redis://127.0.0.1:6379"
        );

        RedisClient client = RedisClient.create(redisUrl);
        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            RedisCommands<String, String> commands = conn.sync();
            commands.setex("demo:java:message", 60, "Redis is ready");
            System.out.println(commands.get("demo:java:message"));
        } finally {
            client.shutdown();
        }
    }
}
```

Chạy Java trên host với URL mặc định hoặc khai báo biến môi trường `REDIS_URL` trước khi khởi động ứng dụng. Nếu Java và Redis đều chạy trong cùng một Compose project, đặt `REDIS_URL=redis://redis:6379` cho service Java. Thư viện cụ thể, quản lý pool/kết nối, retry, serialization và cấu hình Spring Boot sẽ được bàn sâu hơn ở phần Java client; ở bước cài đặt, trước tiên cần xác minh đúng host/port.

### 7.2. Ví dụ hai service trong Compose

Đoạn sau chỉ minh họa cách một service Java sẽ tham chiếu Redis, **không phải tệp Compose hoàn chỉnh có thể chạy ngay** nếu chưa có image Java của dự án:

```yaml
services:
  app:
    # image hoặc build cần trỏ tới ứng dụng Java thực tế
    environment:
      REDIS_URL: redis://redis:6379
    depends_on:
      redis:
        condition: service_healthy

  redis:
    # Khai báo image, ports, volumes và healthcheck như ở phần trước
```

`depends_on: condition: service_healthy` giúp Compose chờ healthcheck của Redis thành công trước khi bắt đầu phụ thuộc theo hỗ trợ của phiên bản Compose. Nó **không bảo đảm** Redis sẽ luôn sẵn sàng trong suốt vòng đời ứng dụng. Client Java vẫn cần quản lý lỗi kết nối, timeout và retry hợp lý.

## 8. Cấu hình Redis trong môi trường Docker

### 8.1. Cấu hình thông qua tham số `redis-server`

Compose ở phần 6 đã dùng:

```yaml
command:
  - redis-server
  - --appendonly
  - "yes"
  - --appendfsync
  - everysec
```

Bạn có thể khai báo các tùy chọn Redis khác theo yêu cầu lab. Ví dụ, muốn xây dựng bài thực hành eviction với bộ nhớ giới hạn:

```yaml
command:
  - redis-server
  - --appendonly
  - "yes"
  - --appendfsync
  - everysec
  - --maxmemory
  - 256mb
  - --maxmemory-policy
  - allkeys-lru
```

Đây là **ví dụ thay thế phần `command`**, không phải một service mới. `maxmemory 256mb` giới hạn dung lượng Redis dùng cho mục đích chính sách bộ nhớ; `allkeys-lru` cho phép chọn khóa để loại bỏ khi đạt ngưỡng theo thuật toán gần đúng. Cần hiểu Redis có thêm các khoản bộ nhớ ngoài dữ liệu được tính vào eviction và container cũng có chi phí bộ nhớ riêng. Không đặt eviction policy cho dữ liệu nghiệp vụ quan trọng mà không kiểm tra khả năng mất khóa.

### 8.2. Cấu hình bằng tệp `redis.conf`

Khi nhiều tham số hơn, có thể tạo một tệp cấu hình Redis riêng trong thư mục lab. Ví dụ:

```text
redis-lab/
├── compose.yaml
└── redis.conf
```

`redis.conf` mẫu dành cho lab:

```conf
port 6379
appendonly yes
appendfsync everysec
loglevel notice
```

Trong service Redis của `compose.yaml`, thay `command` và thêm bind mount tương ứng:

```yaml
services:
  redis:
    image: redis:7.4-alpine
    ports:
      - "127.0.0.1:6379:6379"
    volumes:
      - redis_dev_data:/data
      - ./redis.conf:/usr/local/etc/redis/redis.conf:ro
    command: ["redis-server", "/usr/local/etc/redis/redis.conf"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_dev_data:
```

`:ro` mount tệp ở chế độ chỉ đọc. Tệp cấu hình **phải tồn tại** tại đường dẫn đã chọn trước khi khởi chạy. Đối với nhiều hệ điều hành, cách dùng đường dẫn tương đối cùng thư mục Compose giúp hạn chế khác biệt cú pháp host path.

Phân biệt:

- `bind` của **Redis** quyết định địa chỉ Redis lắng nghe **bên trong container**.
- `ports: "127.0.0.1:6379:6379"` của **Docker** quyết định địa chỉ/cổng Redis được **publish trên host**.

Nếu đặt `bind 127.0.0.1` bên trong `redis.conf` khi muốn kết nối tới Redis thông qua port mapping, Redis có thể chỉ lắng nghe loopback **nội bộ container**, dẫn tới thất bại kết nối từ host hoặc container khác. Hãy xác định ranh giới mạng trước khi thay đổi `bind`.

## 9. Nguyên tắc kết nối an toàn khi thực hành

Redis không phải một HTTP service có màn hình đăng nhập mặc định. Redis không nên được publish không kiểm soát lên mạng công cộng.

Đối với **lab dùng riêng trên một máy**:

- Dùng `127.0.0.1:6379:6379` thay vì mặc định mở mọi giao diện mạng của host.
- Không lưu mật khẩu hoặc khóa bí mật trong dữ liệu ví dụ dùng chung; các khóa như `demo:...` chỉ chứa dữ liệu giả.
- Chỉ kết nối các container cùng network khi có nhu cầu, vì những container trong cùng mạng có thể truy cập service theo quy tắc Docker networking.
- Không coi port binding là phương án phân quyền cho nhiều người dùng hay các môi trường production.

Đối với môi trường dùng chung hoặc triển khai thực tế, phải có kiểm soát mạng phù hợp, xác thực (ACL/credential) và cân nhắc TLS khi truyền qua mạng không tin cậy. Cấu hình credential cần theo cơ chế quản lý bí mật của hệ thống, tránh commit mật khẩu vào `compose.yaml` hoặc lộ trên command line.

Một chi tiết dễ nhầm là **image Redis chính thức không tự động bật mật khẩu chỉ vì bạn đặt biến môi trường `REDIS_PASSWORD`**. Nếu muốn xác thực, phải cấu hình Redis thực sự (ví dụ ACL hoặc thiết lập xác thực thích hợp) và đồng bộ cấu hình client. Không tùy tiện tắt `protected-mode` để chữa lỗi kết nối trước khi xác định nguyên nhân mạng.

## 10. Vòng đời dữ liệu: RAM, AOF, RDB và Docker volume

Redis là hệ thống lưu dữ liệu đang hoạt động chủ yếu trong RAM. Khi có sự cố hoặc restart, khả năng khôi phục phụ thuộc cơ chế persistence đang bật:

| Thành phần | Có tác dụng gì? | Không tự đảm bảo điều gì? |
| --- | --- | --- |
| **RAM của container/host** | Giữ dữ liệu đang hoạt động khi Redis chạy | Dữ liệu vẫn còn sau khi tiến trình dừng đột ngột |
| **RDB snapshot** | Lưu ảnh chụp dữ liệu vào tệp theo điều kiện/cấu hình | Ghi lại chính xác mọi cập nhật sau snapshot |
| **AOF** | Ghi các thay đổi để có thể phục hồi theo chính sách ghi/đồng bộ | Mọi thao tác vừa trả `OK` đều đã bền vững trên đĩa |
| **Docker named volume** | Giữ tệp persistence qua vòng đời của container | Redis tự ghi dữ liệu vào tệp nếu persistence chưa được bật/cấu hình đúng |
| **Backup ra nơi khác** | Giúp phục hồi khi hỏng/xóa nhầm volume hoặc máy host | Tự khôi phục nếu không kiểm thử quy trình restore |

Trong lab Compose ở phần 6, `appendonly yes` cho phép Redis ghi AOF xuống thư mục `/data` trên volume. Sau khi `docker compose down` bình thường và `up` lại, Redis có thể khôi phục dữ liệu từ tệp còn nguyên vẹn. Nếu host/volume bị xóa, Docker volume không còn giúp phục hồi. Đối với hệ thống thật, hãy thiết kế backup riêng và kiểm thử khôi phục.

`docker compose stop`, `docker compose start`, `docker compose restart` thường quản lý vòng đời container hiện có. `docker compose down` xóa container/network nhưng giữ named volume theo mặc định. `docker compose down --volumes` xóa cả volume do Compose quản lý. **Không dùng `--volumes` nếu cần giữ dữ liệu.**

## 11. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `docker: command not found` | Docker CLI chưa cài hoặc chưa nằm trong PATH | Kiểm tra cài đặt Docker phù hợp hệ điều hành rồi mở terminal mới |
| `Cannot connect to the Docker daemon` | Docker Engine/Desktop chưa chạy hoặc CLI không truy cập được daemon | Khởi động Engine/Desktop, kiểm tra `docker info` và quyền kết nối |
| `docker compose` không nhận lệnh | Thiếu Compose plugin, phiên bản Docker quá cũ | Cài/cập nhật Compose plugin, chạy `docker compose version` |
| Image pull thất bại | Mạng, registry, proxy hoặc tag không tồn tại | Thử `docker pull redis:7.4-alpine`, kiểm tra kết nối và tag |
| `port is already allocated` / `address already in use` | Port `6379` trên host đã bị chiếm | `docker ps`, kiểm tra service Redis khác hoặc đổi host port thành `6380` |
| `Connection refused` | Container chưa chạy, Redis chưa sẵn sàng hoặc địa chỉ/cổng sai | `docker compose ps`, `logs`, `docker compose exec redis redis-cli PING`, kiểm tra port mapping |
| Java trong container không kết nối được qua `localhost` | `localhost` trỏ đến container Java | Dùng hostname service `redis` trong cùng network Compose |
| `NOAUTH Authentication required` | Redis bật xác thực nhưng client chưa cung cấp credential | Kiểm tra cấu hình Redis và credential của client; không tắt xác thực tùy tiện |
| `DENIED Redis is running in protected mode` | Redis từ chối truy cập theo protected mode/network | Kiểm tra địa chỉ bind, topology và chính sách truy cập trước khi sửa cấu hình |
| `MISCONF` hoặc log có lỗi ghi persistence | Redis không ghi được RDB/AOF, thiếu quyền hoặc hết dung lượng | Xem `logs`, `INFO persistence`, dung lượng volume và quyền truy cập |
| Đã xóa container rồi thấy mất dữ liệu | Chưa cấu hình persistence/volume hoặc xóa luôn volume | Dùng named volume + AOF/RDB và quy trình backup; phân biệt `down` với `down --volumes` |
| `docker compose up` nhưng healthcheck lỗi | Redis chưa sẵn sàng hoặc lệnh kiểm tra không thành công | Kiểm tra `docker compose ps` và `logs`; chạy `redis-cli PING` trực tiếp trong service |

### 11.1. Nếu cổng 6379 đã có dịch vụ khác

Trong `compose.yaml` thay:

```yaml
ports:
  - "127.0.0.1:6380:6379"
```

Redis **vẫn nghe 6379 trong container**, nhưng ứng dụng chạy trên host phải dùng `127.0.0.1:6380`:

```bash
redis-cli -h 127.0.0.1 -p 6380 PING
```

Ứng dụng trong cùng Compose network vẫn dùng `redis:6379`. Đổi host port không thay đổi port nội bộ hoặc định tuyến Docker DNS của service.

### 11.2. Quy trình kiểm tra theo thứ tự

Khi ứng dụng không thể kết nối:

1. Xác nhận Docker Engine hoạt động bằng `docker info`.
2. Xác nhận Redis container đang chạy bằng `docker compose ps` (hoặc `docker ps` ở Cách 1).
3. Đọc `docker compose logs --tail 50 redis` để phát hiện lỗi startup, tệp cấu hình, volume hoặc persistence.
4. Thử `docker compose exec redis redis-cli PING` để kiểm tra **bên trong** container.
5. Kiểm tra địa chỉ nguồn: ứng dụng trên host dùng host port; ứng dụng cùng Compose network dùng `redis:6379`.
6. Nếu đã bật ACL/TLS, xác minh các thiết lập client tương ứng; sau đó mới tìm nguyên nhân ở firewall, route hoặc network.
7. Khi vấn đề là độ trễ thay vì lỗi kết nối, xem `INFO clients`, `INFO memory`, `SLOWLOG` và chỉ số container để phân biệt network với lệnh nặng.

Làm theo thứ tự này giúp tránh thay đổi những cấu hình không liên quan khi vấn đề thực chất là service chưa sẵn sàng hoặc dùng sai hostname.

## 12. Bài thực hành hoàn chỉnh

**Bối cảnh:** cần một Redis local để ứng dụng Java lưu cache sản phẩm, hồ sơ người dùng, tập người online và stream sự kiện. Bạn muốn có thể hạ/tạo lại container mà vẫn giữ một số dữ liệu thực hành.

**Bước 1.** Tạo `compose.yaml` như ở phần 6 và chạy:

```bash
docker compose config
docker compose up -d
docker compose exec redis redis-cli PING
```

**Bước 2.** Ghi dữ liệu mẫu:

```bash
docker compose exec redis redis-cli SET cache:product:9 keyboard EX 300
docker compose exec redis redis-cli HSET user:42 name Linh tier gold
docker compose exec redis redis-cli SADD users:online 42 81
docker compose exec redis redis-cli ZADD leaderboard:weekly 100 user:42 150 user:81
docker compose exec redis redis-cli XADD stream:orders '*' order_id o1001 event created
```

**Bước 3.** Kiểm tra dữ liệu và TTL:

```bash
docker compose exec redis redis-cli GET cache:product:9
docker compose exec redis redis-cli HGET user:42 name
docker compose exec redis redis-cli SCARD users:online
docker compose exec redis redis-cli ZRANGE leaderboard:weekly 0 -1 WITHSCORES
docker compose exec redis redis-cli XRANGE stream:orders - +
docker compose exec redis redis-cli TTL cache:product:9
docker compose exec redis redis-cli INFO persistence
```

**Bước 4.** Thử tạo lại container có giữ volume:

```bash
docker compose down
docker compose up -d
docker compose exec redis redis-cli HGET user:42 name
docker compose exec redis redis-cli SCARD users:online
```

Hai lệnh `HGET` và `SCARD` sử dụng dữ liệu không có TTL trong ví dụ, vì vậy phù hợp để kiểm tra persistence qua thao tác restart; khóa cache có thể hết hạn nếu bạn chờ quá 300 giây. Sau khi xác minh, bạn có thể tiếp tục kết nối Java trên host bằng `redis://127.0.0.1:6379`.

**Bước 5.** Khi không cần Redis chạy, dừng mà vẫn giữ dữ liệu:

```bash
docker compose stop
```

Khởi động lại bằng `docker compose start` hoặc `docker compose up -d`. Trước khi kết thúc lab, hãy phân biệt mục tiêu dừng dịch vụ, xóa container và đặt lại hoàn toàn dữ liệu.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Image Redis khác gì container Redis?

**Đáp án:** Image là gói được dùng để tạo các container. Container là một bản chạy riêng, có tiến trình Redis, cấu hình, trạng thái runtime và tài nguyên của nó.

**Câu 2.** Vì sao `docker exec redis-dev redis-cli PING` trả `PONG` nhưng Java chạy trên host vẫn không kết nối được?

**Đáp án:** Lệnh `docker exec` chỉ kiểm tra bên trong container. Cần kiểm tra port mapping, host port, Redis có lắng nghe trên giao diện phù hợp hay không và cấu hình client/firewall.

**Câu 3.** Vì sao Compose nên dùng `ports: "127.0.0.1:6379:6379"` trong lab máy cá nhân?

**Đáp án:** Để chỉ publish cổng ở loopback của host, giảm khả năng service bị truy cập trực tiếp từ thiết bị khác trong mạng. Với môi trường dùng chung còn cần xác thực và bảo vệ mạng.

**Câu 4.** Vì sao đặt `REDIS_PASSWORD` trong `environment` của service Redis không đủ để tự bật mật khẩu?

**Đáp án:** Image Redis chính thức không mặc định diễn giải biến này thành thiết lập xác thực; Redis phải được cấu hình ACL hoặc cơ chế authentication thực sự.

**Câu 5.** `docker compose down` và `docker compose down --volumes` khác nhau thế nào?

**Đáp án:** `down` xóa container/network thuộc project nhưng thường giữ named volumes, còn `down --volumes` xóa thêm các volume mà Compose quản lý và làm mất dữ liệu Redis được lưu trong đó.

**Câu 6.** Java chạy trong service `app` cùng Compose project có service `redis`. Nên dùng `redis://localhost:6379` hay `redis://redis:6379`?

**Đáp án:** Dùng `redis://redis:6379`. `localhost` bên trong container Java trỏ về chính container Java.

**Câu 7.** Đã dùng volume nhưng chưa bật AOF hoặc RDB phù hợp. Có thể bảo đảm dữ liệu sau khi xóa và tạo lại container không?

**Đáp án:** Không. Volume chỉ giữ tệp; Redis phải thực sự ghi dữ liệu xuống tệp persistence. Cần cấu hình và kiểm tra khả năng khôi phục theo cơ chế đã chọn.

**Câu 8.** Redis đang chạy nhưng `INFO memory` cho thấy sử dụng RAM tăng nhiều. Bước tiếp theo hợp lý là gì?

**Đáp án:** Kiểm tra số lượng/kích thước khóa, TTL, các cấu trúc dữ liệu tăng trưởng, chính sách `maxmemory` và eviction, đồng thời xem `docker compose stats` để đánh giá tài nguyên container. Không mặc định tăng RAM hoặc restart như cách giải quyết lâu dài.

## 14. Ghi nhớ trước khi học phần tiếp theo

- **`docker run`** thích hợp kiểm tra nhanh Redis; **Docker Compose** phù hợp tạo môi trường phát triển có cấu hình nhất quán.
- **Đúng địa chỉ kết nối** là điều kiện đầu tiên: host dùng `127.0.0.1` và published port; container trong cùng Compose network dùng tên service và container port.
- **Port mapping, AOF/RDB và named volume** giải quyết những vấn đề khác nhau: kết nối mạng, lưu bền dữ liệu và vòng đời tệp.
- **Không mở Redis không có kiểm soát ra mạng công cộng**. Hạn chế port trên loopback cho lab cục bộ và dùng xác thực, ACL, TLS cùng kiểm soát mạng theo yêu cầu khi triển khai thực tế.
- Sau khi Redis chạy, **`PING`, `INFO`, `TYPE`, `TTL`, `SLOWLOG` và log Docker** là điểm khởi đầu để hiểu kết nối, dữ liệu, bộ nhớ và hiệu năng.
- Standalone là nền để thực hành cache, giao dịch, các cấu trúc String/Hash/Set/Sorted Set/Stream. Replication và Cluster yêu cầu nhiều instance và cấu hình riêng, không tự xuất hiện từ một container Redis đơn lẻ.

Môi trường Redis local đã được thiết lập bằng cách này có thể dùng lại trong các bài thực hành Java client, thiết kế khóa, cache, TTL, lưu bền và chẩn đoán hiệu năng; khi chuyển sang môi trường chia sẻ hoặc production, cần bổ sung các yêu cầu về sẵn sàng, sao lưu, quan sát hệ thống và bảo mật tương ứng.

