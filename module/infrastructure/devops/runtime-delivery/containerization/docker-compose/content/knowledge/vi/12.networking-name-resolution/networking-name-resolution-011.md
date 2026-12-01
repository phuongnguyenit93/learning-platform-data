# Tránh cố định địa chỉ IP khi tên dịch vụ đã đáp ứng yêu cầu

Trong chương **Mạng và phân giải tên** của module **DEVOPS_DOCKER_COMPOSE**, một nguyên tắc quan trọng khi dựng ứng dụng nhiều container là: **kết nối tới service bằng tên logic trên Docker network, không ghi cứng địa chỉ IP của container vào cấu hình ứng dụng** nếu DNS service đã đáp ứng nhu cầu. Điều này làm stack phát triển và kiểm thử tích hợp dễ tái tạo hơn khi container được khởi động lại, tạo lại, thay đổi image hoặc di chuyển sang một project Compose khác.

Bài học giải thích vì sao IP container không phải định danh bền vững, Docker Compose cung cấp DNS theo tên service thế nào, khi nào tên service có thể dùng được, cách sửa cấu hình đang ghi cứng IP và cách chẩn đoán lỗi mà không cần tự thiết lập địa chỉ IP tĩnh.

**Sau bài học, bạn có thể:**

- Phân biệt **service name**, container ID, container IP, hostname, port nội bộ và port được publish ra host.
- Thay cấu hình kiểu `REDIS_HOST=172.20.0.5` bằng `REDIS_HOST=cache` khi hai service nằm trên network chung.
- Quan sát kết nối vẫn hoạt động **theo tên** sau khi container được tạo lại, dù IP thực tế có thể đổi.
- Hiểu giới hạn DNS theo network/project, vấn đề nhiều replica, cache DNS và kết nối TCP đang mở.
- Biết khi nào dùng tên service là đủ và khi nào việc cấp IP tĩnh có lý do đặc biệt, kèm rủi ro vận hành.

## 1. Vì sao hard-code IP container là một lỗi thiết kế phổ biến?

Giả sử một API được cấu hình:

```yaml
services:
  api:
    image: example.invalid/team/api:dev  # Chỉ minh họa, không dùng để chạy
    environment:
      REDIS_HOST: "172.20.0.5"
      REDIS_PORT: "6379"
```

Ở đây `172.20.0.5` được ghi cố định vào cấu hình ứng dụng. Nếu địa chỉ này là IP hiện tại của một container Redis, cấu hình **có thể hoạt động tạm thời** nhưng không mang ý nghĩa bền vững:

1. Khi `docker compose down` xóa container/network rồi `up -d` tạo lại, Docker có thể cấp dải mạng hoặc địa chỉ khác.
2. Khi `docker compose up -d --force-recreate cache` thay container, endpoint mạng cũ bị tháo ra; container mới có thể nhận IP khác.
3. Nếu thay project name hoặc chạy nhiều project cùng cấu hình, mỗi project thường có network riêng và tập IP khác nhau.
4. Khi scale service, tên logic có thể gắn với **nhiều endpoint**, không còn một địa chỉ IP duy nhất đại diện cho mọi instance.
5. IP hard-code khiến file cấu hình phụ thuộc vào trạng thái tạm thời của **một Docker Engine cụ thể**, làm CI và máy đồng đội khó tái tạo.

Cách cấu hình nên ưu tiên:

```yaml
services:
  api:
    image: example.invalid/team/api:dev  # Chỉ minh họa, không dùng để chạy
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"

  cache:
    image: redis:7-alpine
```

Cả `api` và `cache` không khai báo network riêng nên Compose nối chúng vào **default network** của cùng project. Ứng dụng trong `api` có thể kết nối tới `cache:6379`, với điều kiện có Redis đang lắng nghe ở cổng 6379. **`cache` là định danh logic theo cấu hình**, không phải giá trị suy ra từ IP đã cấp một lần.

> Hai đoạn YAML trên chỉ minh họa sự khác biệt trong cấu hình; image `example.invalid/team/api:dev` là tên giả, **không phải image có thể pull**. Bài thực hành chạy được ở phần tiếp theo dùng image Redis có thật.

## 2. DNS theo tên service hoạt động ra sao?

Khi bạn khai báo các service mà không chỉ định `networks:`, Compose tạo một **default network** cho project (thường là user-defined bridge network trên Docker Engine đơn máy). Các container cùng network đó có thể khám phá service khác qua **tên service**.

```mermaid
flowchart LR
    A["client container"] -->|"DNS tra tên cache"| D["Docker DNS trên network"]
    D -->|"Endpoint hiện tại của cache"| B["cache container: Redis :6379"]
    B --- V[("Named volume: redis_data")]
    subgraph N["Compose project: ip-free-lab / default network"]
        A
        D
        B
    end
    X["IP cũ: có thể hết hiệu lực sau recreate"] -.->|"Không nên cấu hình cố định"| B
```

Về mặt vận hành:

- **Project name** xác định phạm vi tài nguyên Compose. Network mặc định thường có tên dạng `<project>_default`.
- **Service name** như `cache` là một tên để các container cùng network phân giải. Docker duy trì thông tin kết nối giữa tên và endpoint hiện có.
- **Container IP** là địa chỉ mạng hiện được Docker cấp cho một endpoint. IP đó **không phải hợp đồng ổn định** qua những lần tạo lại container.
- **Container ID** và tên container (thường dạng `<project>-<service>-1`) là danh tính của container cụ thể, không nên dùng làm địa chỉ phụ thuộc lâu dài.
- **DNS chỉ giúp tìm địa chỉ**, không chứng minh ứng dụng đã healthy, đã xác thực được bằng secret hay có thể phục vụ yêu cầu nghiệp vụ.

User-defined bridge network của Compose khác với network `bridge` mặc định có sẵn của Docker; trong trường hợp thông thường, DNS nội bộ của Docker cho phép các container trên network Compose tra tên service mà không cần sửa `/etc/hosts` thủ công.

### Cần phân biệt tên service với hostname

`hostname:` đặt hostname nhìn từ trong container; `container_name:` đặt tên đối tượng Docker container. Cả hai không thay thế vai trò chính của **service name trên network**, và cố định `container_name` có thể gây xung đột hoặc ngăn scale service theo cách Compose thông thường. Nếu cần một tên bổ sung, bạn có thể sử dụng **network alias**, nhưng alias cũng bị giới hạn trong network tương ứng.

## 3. Ví dụ chạy được: Redis server và Redis client trong hai container

Ta dựng stack gồm hai service:

- `cache`: Redis lắng nghe cổng 6379 bên trong container, bật AOF để ghi dữ liệu xuống named volume `redis_data` và có healthcheck.
- `client`: một container dùng image Redis để có sẵn `redis-cli`, nhưng **không chạy Redis server**; nó được giữ sống để thử DNS/kết nối từ một container khác.
- Hai service **không khai báo `networks:`**, nên tự động cùng tham gia default network của project `ip-free-lab`.

### 3.1. Cấu hình compose.yaml

Tạo thư mục `ip-free-lab`, đặt file `compose.yaml`:

```yaml
name: ip-free-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: redis:7-alpine
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy

volumes:
  redis_data:
```

Các điểm cần chú ý:

| Thành phần | Vai trò |
|---|---|
| `name: ip-free-lab` | Định danh project, giúp đặt tên network và volume mặc định. |
| Không có `networks:` | Hai service cùng tham gia default network của project. |
| `REDIS_HOST: cache` | Cấu hình endpoint Redis theo **tên service** thay vì IP. |
| `REDIS_PORT: "6379"` | Port **bên trong** container Redis; không phải cổng host. |
| Không có `ports:` | Redis không được publish ra host; container cùng mạng vẫn có thể kết nối. |
| `redis_data:/data` | Named volume giữ dữ liệu Redis khi container được tái tạo. |
| `healthcheck` | Redis báo `healthy` khi trả lời `PING`; đây là tín hiệu kỹ thuật, không phải kiểm thử toàn bộ nghiệp vụ. |
| `depends_on: condition: service_healthy` | Compose chờ `cache` healthy lúc khởi tạo `client`. Không thay thế retry khi Redis mất kết nối về sau. |

Ví dụ dùng Redis không đặt mật khẩu để đơn giản hóa thao tác **trên máy thực hành cô lập**. Không dùng cấu hình Redis không xác thực này như dịch vụ có thể truy cập từ mạng không tin cậy. Với ứng dụng thực, cần xem xét authentication, network segmentation và secrets.

### 3.2. Khởi động và kiểm tra tên service

Tại đúng thư mục có `compose.yaml`, chạy:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
```

Đợi `cache` healthy và `client` running. Từ container `client`, xác minh biến cấu hình:

```bash
docker compose exec client printenv REDIS_HOST
docker compose exec client printenv REDIS_PORT
```

Kết quả mong đợi là `cache` và `6379`. Tiếp theo, kiểm tra kết nối thực sự bằng giao thức Redis:

```bash
docker compose exec client redis-cli -h cache -p 6379 PING
```

Kết quả thành công là `PONG`. Đây là phép thử **từ container client sang container cache**: lệnh không cần biết IP hiện tại của `cache`.

Nếu image cung cấp tiện ích `nslookup` của BusyBox, bạn có thể xem kết quả tra DNS:

```bash
docker compose exec client nslookup cache
```

Phần trả lời thường gồm một hoặc nhiều địa chỉ IP của endpoint trên network. Địa chỉ nào xuất hiện là **thông tin quan sát tại thời điểm đó**, không nên sao chép vào `REDIS_HOST`.

> Nếu image được thay thế bằng một image tối giản không có `nslookup`, đây là hạn chế của **công cụ trong container**, không tự chứng minh Docker DNS hỏng. Bài kiểm tra `redis-cli -h cache ... PING` vẫn giúp xác định kết nối ứng dụng đang hoạt động.

### 3.3. Quan sát network và địa chỉ được cấp

Xem network mà Compose tạo:

```bash
docker network ls --filter "label=com.docker.compose.project=ip-free-lab"
docker network inspect ip-free-lab_default
```

Trong kết quả `docker network inspect`, tìm phần endpoint/container và các địa chỉ được gắn cho `cache`, `client`. Các địa chỉ đó phụ thuộc vào Engine và có thể khác với máy khác.

Có thể kiểm tra cấu hình service hiệu lực:

```bash
docker compose config --services
docker compose ps --all
```

Đừng nhầm IP nhìn thấy từ `inspect` với địa chỉ nên lưu trong code hoặc file `.env`. **DNS service mới là lớp trừu tượng hợp lý** cho ứng dụng cùng network.

## 4. Tạo lại container để quan sát vì sao tên service tốt hơn IP

Một bài tập có giá trị là thay container Redis mà **giữ tên service**. Trong môi trường thực hành, chạy:

```bash
docker compose up -d --force-recreate cache
docker compose ps --all
docker compose exec client redis-cli -h cache -p 6379 PING
```

Kết quả mong đợi sau khi Redis hoàn tất khởi động là `PONG`. Nếu gọi quá sớm, có thể thấy lỗi kết nối tạm thời; hãy chờ container Redis ready và thử lại. Dùng:

```bash
docker compose logs --tail=50 cache
docker compose ps --all
docker network inspect ip-free-lab_default
```

### Điều gì thay đổi và điều gì ổn định?

- Container `cache` được **tái tạo**, nên container ID thay đổi.
- Địa chỉ IP **có thể** thay đổi; Docker cũng có thể cấp lại cùng địa chỉ trong một số lần thử. Không nên viết bài test đòi IP bắt buộc phải khác.
- Tên service `cache` trong cấu hình vẫn giữ nguyên. Docker quản lý thông tin DNS liên quan đến endpoint hiện đang gắn trên network.
- Named volume `redis_data` vẫn được gắn vào `/data` của Redis, nên dữ liệu được lưu trên volume không phụ thuộc IP/container ID.
- Kết nối TCP đang mở tới container cũ có thể bị đóng. DNS **không tự sửa socket đã mất**; ứng dụng phải reconnect và thường cần retry/backoff.

Nếu một client giữ cache DNS hoặc cache IP quá lâu, nó có thể tiếp tục thử kết nối tới endpoint cũ. Vì vậy, khuyến nghị **dùng hostname service** cần đi cùng với **phân giải lại tên và chính sách kết nối lại** phù hợp trong thư viện client.

### Kiểm chứng dữ liệu bền vững

Ghi dữ liệu trước khi tạo lại container:

```bash
docker compose exec client redis-cli -h cache SET lesson:marker retained
docker compose exec client redis-cli -h cache GET lesson:marker
```

Sau đó chạy:

```bash
docker compose up -d --force-recreate cache
docker compose exec client redis-cli -h cache GET lesson:marker
```

Nếu Redis đã sẵn sàng và quá trình dừng diễn ra bình thường, giá trị vẫn là `"retained"` do AOF lưu trong named volume. Dữ liệu này tồn tại nhờ **volume**, không phải nhờ tên service. Trong ứng dụng cần mức bảo toàn dữ liệu cao hơn, vẫn phải xem xét cơ chế flush, backup và recovery của database.

## 5. localhost, IP host và published port không thay thế service DNS

Một lỗi phổ biến khác là cấu hình trong container:

```dotenv
REDIS_HOST=localhost
REDIS_PORT=6379
```

Nếu các biến này được cấp cho `client` ở ví dụ, `localhost` hoặc `127.0.0.1` sẽ trỏ tới **chính container client**. Redis server lại nằm trong container `cache`, nên kết nối tới `localhost:6379` thường thất bại.

Sửa thành:

```dotenv
REDIS_HOST=cache
REDIS_PORT=6379
```

| Vị trí gọi | Hostname/cổng nên dùng | Cần publish cổng không? |
|---|---|---|
| Container `client` → Redis `cache` cùng network | `cache:6379` | **Không** |
| Container API → PostgreSQL `db` cùng network | `db:5432` | **Không** |
| Trình duyệt trên host → web service | `localhost:8080` nếu cấu hình host port 8080 | **Có**, nếu truy cập trực tiếp từ host |
| Tiến trình trong container → chính container đó | `localhost:<cổng-nội-bộ>` | Không |
| Container → service ở project khác trên network tách biệt | Tên service thường **không tự phân giải** | Cần thiết kế network chung hoặc một endpoint được công bố phù hợp |

Ví dụ nếu muốn host truy cập Redis phục vụ mục đích debug **chỉ trên máy cá nhân**, có thể bổ sung vào service `cache`:

```yaml
services:
  cache:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6380:6379"
```

Sau khi áp dụng thay đổi, client **trên host** có thể dùng cổng 6380, còn container `client` trên network Compose vẫn dùng `cache:6379`. Cổng host `6380` không phải cổng mà các container nội bộ phải gọi.

**Không cần publish Redis/PostgreSQL ra host chỉ để các service trong cùng Compose giao tiếp với nhau.** Việc publish database ra địa chỉ ngoài loopback có thể mở rộng bề mặt tấn công; trong môi trường thực, kiểm soát firewall, authentication và secret phù hợp. `expose:` nếu có chỉ mô tả cổng nội bộ, không phải tường lửa và không phải ánh xạ port ra host.

## 6. Phạm vi DNS: cùng network mới nhìn thấy tên nhau

Tên service được phân giải **theo network**, không phải một sổ địa chỉ toàn cục cho mọi container trên mọi Engine.

### 6.1. Hai project có default network riêng

Giả sử bạn chạy cùng cấu hình dưới hai project khác nhau:

```bash
docker compose -p env-a up -d
docker compose -p env-b up -d
```

Trong cấu hình thông thường, mỗi project có network mặc định và volume riêng theo tên project, chẳng hạn `env-a_default` và `env-b_default`. Container `client` của `env-a` tra `cache` sẽ hướng đến service `cache` trong **network của env-a**, không tự nhìn thấy container Redis ở `env-b`.

Lưu ý: hai project cùng Docker Engine vẫn có thể xung đột nếu bạn publish **cùng cổng host** hoặc khai báo tài nguyên external/tên cố định dùng chung. Ví dụ chính của bài không publish cổng nên có thể dùng để so sánh hai project mà không có xung đột port.

Dọn đúng project sau bài tập:

```bash
docker compose -p env-a down
docker compose -p env-b down
```

Project mặc định `ip-free-lab` nếu đã được tạo trước đó là một project khác, cần dọn riêng bằng `docker compose down` theo đúng cấu hình/project name.

### 6.2. Nếu service không có network chung

Ví dụ độc lập về phân đoạn network:

```yaml
name: network-groups

services:
  frontend:
    image: nginx:stable-alpine
    networks:
      - public_net

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    networks:
      - data_net

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - public_net
      - data_net

networks:
  public_net:
  data_net:
```

- `frontend` chỉ nằm trên `public_net`.
- `db` chỉ nằm trên `data_net`.
- `api` nằm trên **cả hai network**, nên có thể dùng tên service khi kết nối tới các service tương ứng.
- `frontend` và `db` **không có network chung**, nên không thể mặc định giao tiếp trực tiếp qua service DNS giữa chúng.

Đây là sơ đồ mạng minh họa, không phải một ứng dụng frontend/API hoàn chỉnh. Mật khẩu mẫu chỉ dành cho lab cô lập; với hệ thống thật phải dùng secrets và quyền truy cập phù hợp.

Khi một service có khai báo `networks:` tường minh, Compose nối nó vào **những network đã chỉ định**, không tự thêm default network như khi không khai báo. Nếu muốn API kết nối DB bằng tên `db`, API phải có network chung với DB. Đừng thay lỗi thiếu network bằng cách cố gắng lấy rồi hard-code IP của DB.

### 6.3. Network alias và external network

Khi cần một hostname khác tên service, có thể đặt alias trên network:

```yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - redis-internal

networks:
  backend:
```

Các container cùng network `backend` có thể dùng `cache` hoặc `redis-internal`. Alias là định danh **trong network**, không được bảo đảm là tên duy nhất trên toàn Engine; nếu nhiều endpoint có cùng alias, việc tên phân giải tới endpoint nào có thể không xác định.

Network `external: true` cho phép những project được cấu hình cùng tham gia một network tồn tại sẵn; điều này mở rộng phạm vi khám phá và kết nối. Chỉ làm như vậy khi có chủ đích, hiểu rõ vấn đề trùng alias/service name và ranh giới bảo mật. `docker compose down` không xóa các network external được khai báo.

## 7. Nhiều replica: vì sao hard-code một IP càng không phù hợp?

Trong một hệ thống, một service có thể chạy nhiều container/replica để thử tải hoặc tăng năng lực xử lý. Khi đó tên service có thể liên quan tới **nhiều địa chỉ IP endpoint** trên network:

```mermaid
flowchart LR
    C["Client"] -->|"Tên service worker"| D["Docker DNS / các endpoint worker"]
    D --> W1["worker replica 1"]
    D --> W2["worker replica 2"]
    D --> W3["worker replica 3"]
```

Ghi cứng `172.20.0.5` là gắn ứng dụng với **một replica cụ thể** và không phản ánh các replica khác. Tuy nhiên, không nên suy luận rằng **DNS một mình là một load balancer đầy đủ**: cách client chọn địa chỉ, cache DNS, duy trì kết nối, retry và điều phối replica đều ảnh hưởng phân phối lưu lượng.

Ở Compose đơn máy, nếu service có nhiều replica thì việc publish **cùng một cổng host cố định** cho mỗi container có thể xung đột. Muốn triển khai cân bằng tải thực tế, cần thiết kế thêm reverse proxy/load balancer, chính sách kết nối và khả năng chịu lỗi phù hợp; đó là bài toán khác với chỉ thay IP bằng hostname.

**Tóm lại:** Tên service giải quyết việc nhận diện logic; nó không bảo đảm tự động health-aware routing, session persistence hay failover ở cấp ứng dụng.

## 8. Chẩn đoán: lỗi DNS, lỗi TCP và lỗi ứng dụng không giống nhau

Khi kết nối tới `cache` thất bại, hãy xác định **lớp nào** có vấn đề:

| Hiện tượng | Khả năng thường gặp | Cách kiểm tra |
|---|---|---|
| `nslookup cache` không trả địa chỉ | Sai tên service, container không cùng network, project khác hoặc endpoint chưa tồn tại. | `docker compose config --services`; `docker network inspect`. |
| DNS trả IP nhưng `redis-cli` báo connection refused | Redis chưa lắng nghe, service đang khởi động/dừng, hoặc cổng không đúng. | `docker compose ps --all`; `docker compose logs cache`; healthcheck. |
| Sau recreate, một client cũ tiếp tục lỗi | Socket TCP cũ đã đóng hoặc client cache IP/DNS quá lâu. | Retry bằng kết nối mới, kiểm tra DNS và hành vi reconnect của client library. |
| Container dùng `localhost:6379` nhưng Redis ở service khác | `localhost` đang trỏ tới container gọi. | Dùng `cache:6379` trên network chung. |
| DNS và TCP tốt nhưng ứng dụng báo xác thực thất bại | Sai credential, cấu hình bảo mật hoặc quyền. | Kiểm tra secret, cấu hình ứng dụng và log bảo mật; **không** in mật khẩu ra log. |
| Kết nối tới đúng tên nhưng sai môi trường | Nhiều project, network external dùng chung, alias trùng, cấu hình project name không thống nhất. | Kiểm tra Docker context, project label, network và alias. |
| Host không vào được Redis bằng `localhost:6379` | Service không publish port, hoặc host port khác container port. | Kiểm tra `docker compose ps` và `ports`; chỉ publish khi thực sự cần. |
| `nslookup` không tồn tại | Image thiếu tiện ích chẩn đoán. | Dùng image toolbox phù hợp hoặc kiểm tra kết nối bằng client ứng dụng có sẵn. |

### Quy trình kiểm tra trong lab

```bash
# 1. Xác minh cấu hình và trạng thái.
docker compose config --quiet
docker compose config --services
docker compose ps --all

# 2. Xem network và endpoint.
docker network ls --filter "label=com.docker.compose.project=ip-free-lab"
docker network inspect ip-free-lab_default

# 3. Thử DNS / kết nối từ container client.
docker compose exec client nslookup cache
docker compose exec client redis-cli -h cache -p 6379 PING

# 4. Xem sức khỏe và lỗi ứng dụng.
docker compose logs --tail=100 cache
docker compose logs --tail=100 client
```

Nếu `client` chưa chạy vì `cache` chưa healthy, hãy xử lý lỗi Redis/volume trước khi kết luận DNS có vấn đề. Khi dùng một Docker Engine remote, cần kiểm tra đúng context, vì mạng và IP quan sát trên laptop không nhất thiết là mạng của Engine đang chạy project.

### Cách xử lý khi sửa cấu hình endpoint

Giả sử trước đó service có `REDIS_HOST=172.20.0.5`, sau khi sửa thành `REDIS_HOST=cache` trong `compose.yaml`, chạy:

```bash
docker compose config --quiet
docker compose up -d
docker compose exec client printenv REDIS_HOST
docker compose exec client redis-cli -h cache PING
```

`docker compose up -d` giúp Compose so khớp và tạo lại container nếu cấu hình đã thay đổi. **`docker compose restart` chỉ khởi động lại container hiện có**, không phải cách chắc chắn để cập nhật environment được khai báo lúc tạo container.

## 9. Khi nào địa chỉ IP tĩnh thực sự có lý do?

Không phải mọi địa chỉ IP tĩnh đều sai. Có trường hợp hệ thống bên ngoài yêu cầu một IP cố định, ví dụ thiết bị legacy chỉ hỗ trợ allowlist IP hoặc giải pháp mạng cần một địa chỉ được cấp theo IPAM định sẵn. Tuy vậy, trước khi chọn IP tĩnh cho container, hãy hỏi:

1. **Có thể dùng service DNS hoặc DNS/endpoint ổn định ở bên ngoài không?** Nếu có, thường dễ vận hành hơn.
2. **Yêu cầu là địa chỉ của container hay địa chỉ mạng đối ngoại?** Static IP nội bộ của container không tự giải quyết yêu cầu về IP nguồn/đích ổn định của host khi truy cập hệ thống bên ngoài.
3. **Ai quản lý dải IP và tránh xung đột?** Cần IPAM/subnet, không được tùy tiện lấy một IP đang thấy trong `inspect` rồi “pin” lại.
4. **Khi scale/migrate/CI trên Engine khác thì sao?** IP tĩnh làm giảm tính linh hoạt và dễ xung đột với network khác.
5. **Có kiểm soát bảo mật và vận hành phù hợp không?** DNS, firewall, secrets, TLS, healthcheck và giám sát vẫn cần thiết.

Compose có cấu hình nâng cao như `ipv4_address` với network được thiết kế và cấu hình IPAM phù hợp. Đó là **ngoại lệ có chủ đích**, không nên dùng để sửa nhanh lỗi phân giải tên do service ở sai network.

## 10. Checklist thay IP hard-code bằng tên service

Khi chuyển một stack sang cấu hình có thể tái tạo, hãy đi theo thứ tự:

| Bước | Việc cần xác nhận | Ví dụ |
|---|---|---|
| 1 | Endpoint đích là **service cùng Compose** hay dịch vụ bên ngoài? | Redis trong stack → `cache`; SaaS bên ngoài → DNS công khai/endpoint được cấp. |
| 2 | Hai container có **network chung** không? | Cả `client` và `cache` trên default network. |
| 3 | Tên service viết đúng như YAML chưa? | `cache` chứ không phải tên image `redis` hoặc tên thư mục. |
| 4 | Dùng **cổng container** hay cổng publish trên host? | `cache:6379`, không phải host port `6380`. |
| 5 | Biến môi trường có được truyền vào **đúng container** không? | `REDIS_HOST: cache` dưới `environment:` của client. |
| 6 | Service đích có healthy/lắng nghe không? | `redis-cli PING`, `ps --all`, log và healthcheck. |
| 7 | Ứng dụng có reconnect/retry khi endpoint thay đổi không? | Kết nối mới sau khi `cache` recreate. |
| 8 | Dữ liệu và secrets được quản lý độc lập với IP chưa? | Named volume `redis_data`, credential riêng và không log secret. |

Một địa chỉ logic ổn định là nền tảng tốt cho Compose, nhưng **kết nối được hay không còn phụ thuộc network, port, readiness và bảo mật**.

## 11. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Chỉ ra lỗi thiết kế.** Một ứng dụng sử dụng `CACHE_HOST=172.20.0.5` lấy từ `docker inspect`. Sau `down` rồi `up -d`, kết nối thất bại. Nêu ít nhất ba lý do IP này không phù hợp để lưu cố định, và đề xuất hostname thay thế.

**Bài 2 — Kết nối đúng từ container khác.** Chạy `docker compose up -d` với `ip-free-lab`, sau đó `docker compose exec client redis-cli -h cache -p 6379 PING`. Vì sao không cần publish Redis ra host? Nếu đổi thành `localhost` trong client, lệnh có thể lỗi như thế nào?

**Bài 3 — Recreate không làm thay tên service.** Ghi key `lesson:marker`, chạy `docker compose up -d --force-recreate cache` rồi thử GET từ client. Phân biệt thay đổi của container ID, IP có thể thay đổi, hostname service và named volume. Vì sao không bắt buộc quan sát IP khác sau recreate?

**Bài 4 — Tách project.** Khởi động hai project bằng `-p env-a` và `-p env-b` với file không có published port. Vì sao cùng hostname `cache` có thể trỏ tới endpoint khác nhau tùy network của container gọi? Kiểm tra bằng cách nào?

**Bài 5 — DNS chưa đủ.** `nslookup cache` thành công nhưng Redis client báo connection refused. Hãy phân biệt DNS, TCP và readiness; đề xuất trình tự chẩn đoán với `ps`, `logs` và healthcheck.

**Bài 6 — Scale và reconnect.** Vì sao cố định một IP không biểu diễn tốt service có nhiều replica? DNS có tự đảm bảo cân bằng tải và phục hồi mọi socket cũ không? Kiến trúc ứng dụng cần bổ sung những cơ chế nào?

**Bài 7 — Ngoại lệ hợp lý.** Hãy nêu một trường hợp cần IP tĩnh vì yêu cầu tích hợp thực sự. Bạn phải xác nhận subnet, IPAM, môi trường triển khai và khả năng dùng DNS/endpoint thay thế ra sao trước khi chọn `ipv4_address`?

### Dọn tài nguyên sau thực hành

Tại thư mục ví dụ và đúng project được dùng:

```bash
docker compose down
```

Lệnh trên giữ named volume theo mặc định. Nếu đã thực hành thêm `env-a` hoặc `env-b`, dọn riêng bằng `docker compose -p env-a down` và `docker compose -p env-b down`. **Chỉ dùng `down --volumes` khi chắc chắn muốn xóa dữ liệu Redis** trên các named volume thuộc phạm vi lệnh.

## 12. Ghi nhớ

- **Đừng hard-code IP container** chỉ vì `docker inspect` cho thấy một địa chỉ đang hoạt động. IP có thể thay đổi khi recreate, thay project/network hoặc scale.
- **Ưu tiên tên service** như `cache:6379`, `db:5432` cho các container có network chung. Docker DNS quản lý endpoint hiện có, không cần sửa `/etc/hosts` thủ công.
- **Dùng cổng container khi gọi service nội bộ**; `localhost` bên trong container là chính container đó, không phải service khác hay host.
- **Tên service là định danh logic, không phải cam kết sẵn sàng**. Hãy thiết kế healthcheck, retry/reconnect, DNS refresh và authentication/secrets phù hợp.
- **Static IP là ngoại lệ cần thiết kế**, không phải cách mặc định để dựng stack dev/CI có thể tái tạo; network segmentation và dữ liệu bền vững vẫn phải được quản lý độc lập.
