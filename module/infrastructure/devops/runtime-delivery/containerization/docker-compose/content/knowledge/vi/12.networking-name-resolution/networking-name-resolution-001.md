# Hiểu default network và cơ chế kết nối giữa các service

Trong chương **Mạng và phân giải tên** của module **DEVOPS_DOCKER_COMPOSE**, một yêu cầu rất phổ biến là để API kết nối database, web kết nối backend hoặc worker kết nối Redis mà không phải biết trước địa chỉ IP của từng container. **Docker Compose tạo một mạng mặc định cho project và cung cấp khả năng phân giải tên service trên mạng đó.** Nhờ vậy, các thành phần của một stack có thể giao tiếp bằng những địa chỉ ổn định về mặt cấu hình như `db:5432` hoặc `cache:6379`, ngay cả khi container được tạo lại.

Bài học tập trung vào **default network**, DNS theo **tên service**, các điều kiện để hai container liên lạc và cách chẩn đoán lỗi kết nối. Mục tiêu là có thể tự dựng và kiểm tra một stack phát triển/kiểm thử tích hợp gồm nhiều service, sử dụng network, volume, environment và healthcheck đúng mục đích.

## 1. Default network là gì?

Khi một file `compose.yaml` có các service nhưng **không khai báo `networks` cho chúng**, Docker Compose tự tạo và gắn chúng vào **mạng mặc định** của project.

Ví dụ cấu hình tối giản:

```yaml
name: networking-lab

services:
  web:
    image: nginx:stable-alpine

  cache:
    image: redis:7-alpine
```

Khi chạy:

```bash
docker compose up -d
```

Compose thông thường sẽ tạo:

- Hai container cho service `web` và `cache`.
- Một network mặc định có tên dạng `networking-lab_default`.
- Mỗi container được gắn vào network đó và có địa chỉ IP nội bộ.
- DNS do Docker cung cấp trên network để các container cùng mạng phân giải tên `web` và `cache`.

Tên `networking-lab_default` là tên điển hình khi dùng `name: networking-lab` và không ghi đè tên network. Nếu project name hoặc cấu hình network thay đổi, tên tài nguyên cũng có thể khác.

```mermaid
flowchart TB
    H["Máy chạy Docker Engine"]
    subgraph P["Compose project: networking-lab"]
        subgraph N["networking-lab_default"]
            W["Service web / container Nginx :80"]
            C["Service cache / container Redis :6379"]
            T["Service toolbox / container Alpine"]
        end
    end
    H --> P
    T -->|"DNS: web → IP container web"| W
    T -->|"DNS: cache → IP container cache"| C
    W <-.->|"Có thể liên lạc nếu ứng dụng lắng nghe"| C
```

**Không cần tự tạo network bằng `docker network create` cho trường hợp này.** Compose quản lý network theo vòng đời project. Cấu hình network riêng chỉ cần thiết khi bạn muốn thay đổi cấu trúc kết nối, giới hạn service nhìn thấy nhau hoặc chia sẻ network có chủ đích.

### Default network không đồng nghĩa với mạng bridge mặc định của Docker

Compose thường tạo một **user-defined bridge network** cho project trên Docker Engine đơn máy. Đây **không phải** network có tên đúng bằng `bridge` được Docker tạo sẵn. User-defined bridge hỗ trợ khám phá dịch vụ qua DNS nội bộ theo tên; mạng `bridge` mặc định của Docker có hành vi khám phá tên khác, nên không nên đánh đồng.

## 2. Điều kiện để hai service giao tiếp bằng tên

Để một container gọi `http://web:80` hoặc kết nối `cache:6379`, cần đồng thời thỏa mãn:

1. **Có đường mạng chung:** container gọi và container đích cùng gắn vào ít nhất một Docker network phù hợp.
2. **Tên được phân giải trong phạm vi mạng:** Docker cung cấp tên service/alias trên mạng đó; kết quả trỏ tới endpoint đang tồn tại.
3. **Tiến trình phía đích đang lắng nghe:** web server phải lắng nghe cổng 80, Redis phải lắng nghe cổng 6379 trong container.
4. **Ứng dụng dùng đúng giao thức/cổng:** HTTP tới Nginx, giao thức Redis tới Redis; tên DNS chỉ giải quyết địa chỉ đích.
5. **Dịch vụ đủ sẵn sàng để trả lời:** DNS trả IP không chứng minh ứng dụng đã khởi động xong, được cấp secret đúng hoặc database đã nhận kết nối.

Trên cùng network, địa chỉ mà ứng dụng thường dùng có dạng:

| Từ container A gọi | Địa chỉ trong cấu hình ứng dụng | Ý nghĩa |
|---|---|---|
| API gọi PostgreSQL | `db:5432` | `db` là tên **service**, 5432 là cổng **trong container** PostgreSQL. |
| Worker gọi Redis | `cache:6379` | `cache` là tên service Redis trên network chung. |
| Toolbox gọi Nginx | `http://web:80` | HTTP tới tên service Nginx; port 80 là cổng container. |
| Trình duyệt trên host gọi Nginx | `http://localhost:8098` nếu publish cổng | Đây là địa chỉ **host**; cần khai báo `ports` tương ứng. |

Tránh dùng địa chỉ IP lấy từ `docker inspect` làm cấu hình cố định: khi container được tạo lại, IP có thể thay đổi trong khi **tên service vẫn là cách kết nối được Compose dự định hỗ trợ**.

## 3. Thực hành: dùng toolbox để kiểm tra DNS và kết nối

Ta sẽ dựng ba service trên default network:

- `web`: Nginx phục vụ HTTP qua cổng 80 nội bộ.
- `cache`: Redis có healthcheck và named volume `redis_data` để giữ dữ liệu.
- `toolbox`: Alpine chạy nền để bạn vào container và kiểm tra tên service bằng `nslookup` hoặc yêu cầu HTTP bằng `wget`.

### 3.1. Tạo file compose.yaml

Tạo thư mục riêng `networking-lab`, đặt file `compose.yaml` sau vào đó:

```yaml
name: networking-lab

services:
  web:
    image: nginx:stable-alpine

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  toolbox:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    depends_on:
      cache:
        condition: service_healthy

volumes:
  redis_data:
```

**Không có mục `networks:` ở cả cấp service lẫn cấp cao nhất.** Chính sự vắng mặt đó làm ba service được nối vào default network của project. Volume `redis_data` dành cho dữ liệu Redis; nó **không phải** network và không tham gia phân giải tên. Healthcheck `redis-cli ping` xác nhận Redis trả lời tại thời điểm kiểm tra.

`depends_on: condition: service_healthy` giúp Compose chờ `cache` healthy khi khởi tạo `toolbox`. Cơ chế này chỉ hỗ trợ điều kiện khởi động, không tự bảo đảm mọi kết nối sau đó luôn thành công; ứng dụng vẫn cần retry/backoff khi dependency mất kết nối.

### 3.2. Khởi động và xem tài nguyên

Tại thư mục chứa `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
docker network ls --filter "label=com.docker.compose.project=networking-lab"
```

Với cấu hình trên, bạn thường thấy network `networking-lab_default`. Để xem các endpoint container được gắn vào network:

```bash
docker network inspect networking-lab_default
```

Trong phần `Containers`, network có thể liệt kê các container của service `web`, `cache` và `toolbox`. Địa chỉ IP xuất hiện trong output chỉ dùng để **quan sát**; đừng sao chép thành cấu hình tĩnh trong ứng dụng.

### 3.3. Phân giải tên service từ toolbox

Chạy:

```bash
docker compose exec toolbox nslookup web
docker compose exec toolbox nslookup cache
```

Trong môi trường Docker Engine điển hình với user-defined bridge, Docker cung cấp DNS nội bộ cho container, thường qua địa chỉ `127.0.0.11` trong `/etc/resolv.conf`. Output `nslookup` sẽ cho thấy tên `web` hoặc `cache` được phân giải sang địa chỉ IP mạng Compose. Địa chỉ thực tế không cố định và có thể thay đổi sau khi container được tạo lại.

Kiểm tra HTTP thực sự hoạt động:

```bash
docker compose exec toolbox wget -qO- http://web:80
```

Kết quả thường là nội dung trang mặc định của Nginx. Lệnh này chứng minh **cả phân giải tên và kết nối tới ứng dụng**, mạnh hơn việc chỉ chạy `nslookup`.

Kiểm tra Redis bằng công cụ có sẵn trong image Redis:

```bash
docker compose exec cache redis-cli -h cache -p 6379 ping
```

Kết quả mong đợi là `PONG`. Lệnh này vẫn chạy **từ container cache**, nhưng cố ý kết nối qua tên service `cache` để kiểm tra kết nối mạng bằng hostname thay vì kết nối tới `localhost`. Muốn kiểm tra kết nối Redis từ một client thực sự ở service khác, client đó phải có công cụ/giao thức Redis tương thích; `wget` dùng HTTP nên không phải công cụ kiểm tra Redis.

### 3.4. Kiểm tra dữ liệu bền vững độc lập với DNS

Ghi một giá trị vào Redis:

```bash
docker compose exec cache redis-cli SET lesson:network ok
docker compose exec cache redis-cli GET lesson:network
```

Sau đó:

```bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:network
```

Giá trị `ok` vẫn tồn tại khi Redis dùng named volume `redis_data` và chế độ AOF đã bật. `down` thông thường dừng/xóa container và network do Compose quản lý nhưng **giữ named volume**. Điều này giúp môi trường phát triển/kiểm thử tích hợp có thể tái tạo stack mà không xóa mất dữ liệu cần giữ.

**Không dùng `docker compose down --volumes` nếu chưa sẵn sàng mất dữ liệu ở volume.**

## 4. Tên service khác IP, hostname và tên container

### Tên service là điểm kết nối được khuyến nghị

Trong ví dụ, `web` và `cache` là **tên service**, được khai báo trực tiếp dưới `services:`. DNS nội bộ cho phép một container **cùng network** dùng tên đó để tìm endpoint. Khi nâng cấp hoặc tái tạo service:

```bash
docker compose up -d --force-recreate web
docker compose exec toolbox nslookup web
docker compose exec toolbox wget -qO- http://web:80
```

Container `web` được tạo lại, địa chỉ IP **có thể** thay đổi; Docker cập nhật thông tin phân giải tên của service trên network. Vì vậy client nên **phân giải lại tên và xử lý kết nối bị ngắt**, không giữ IP cũ vĩnh viễn. `--force-recreate` có thể làm gián đoạn web trong bài thực hành, nên chỉ chạy ở môi trường thử nghiệm.

### So sánh bốn khái niệm

| Khái niệm | Vai trò | Có nên dùng làm địa chỉ service-to-service? |
|---|---|---|
| **Service name** (`web`, `cache`) | Tên logic trong file Compose; có thể phân giải trên network chung. | **Có**, là cách thông dụng và ổn định theo cấu hình. |
| **Container IP** | Địa chỉ endpoint do Docker cấp khi container gắn network. | **Không nên hard-code**, có thể đổi sau recreate. |
| **`hostname:`** | Đặt hostname bên trong container theo cấu hình. | Không nên coi là thay thế cho service DNS; muốn tên truy cập riêng hãy dùng network alias. |
| **`container_name:`** | Đặt tên Docker container tường minh. | Thường không cần; có thể gây xung đột tên và hạn chế scale service. |
| **Network alias** | Tên bổ sung dành cho endpoint/service trong phạm vi một network. | Dùng được khi có nhu cầu chính đáng; tránh alias trùng gây khó đoán đích. |

Nếu cần alias, có thể cấu hình cho một service trên một network cụ thể:

```yaml
services:
  db:
    image: postgres:16-alpine
    networks:
      backend:
        aliases:
          - postgres-internal

networks:
  backend:
```

Container cùng network `backend` có thể sử dụng tên `db` hoặc `postgres-internal`. Alias chỉ có ý nghĩa **trong network đó**. Nếu nhiều service/container cùng chia sẻ một alias, không nên dựa vào việc yêu cầu DNS sẽ trỏ đến endpoint cụ thể nào.

## 5. Phân biệt cổng nội bộ, ports, expose và localhost

### 5.1. Service-to-service dùng cổng container

Nginx trong ví dụ lắng nghe cổng 80 **bên trong container**. Từ toolbox, lệnh sau hoạt động dù service `web` không có `ports:`:

```bash
docker compose exec toolbox wget -qO- http://web:80
```

Tương tự, API có thể dùng `cache:6379` để kết nối Redis trên cùng network mà **không cần** mở cổng Redis ra máy host.

### 5.2. Publish port chỉ cần khi host hoặc bên ngoài cần truy cập

Nếu muốn mở Nginx từ trình duyệt **trên máy đang chạy Docker**, bổ sung trong service `web`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8098:80"
```

Sau khi áp dụng cấu hình bằng `docker compose up -d web`, trình duyệt trên host có thể truy cập `http://localhost:8098`. Với kết nối **từ toolbox** vẫn dùng `http://web:80`, **không** dùng cổng 8098. Cổng host là 8098, cổng container là 80; chúng phục vụ hai đường truy cập khác nhau.

Ánh xạ `127.0.0.1:8098:80` giới hạn publish trên loopback của host thay vì chủ động mở trên toàn bộ interface. Khi chạy Docker Engine ở máy khác, `localhost` của trình duyệt cũng có thể không phải là máy chứa Engine.

### 5.3. localhost trong container chỉ chính container đó

Từ `toolbox`:

- `http://localhost:80` tìm cổng 80 **trong chính container toolbox**, nên không phải địa chỉ Nginx.
- `http://web:80` tìm Nginx thông qua DNS service trên network Compose.
- `127.0.0.1` và `localhost` trong container không trỏ mặc định đến host Docker.

Có cơ chế truy cập host từ container tùy nền tảng như `host.docker.internal`, nhưng đây là bài toán **container-to-host**, khác với **service-to-service**; không cần dùng nó khi hai service cùng mạng Compose.

### 5.4. expose không thay thế ports và không phải tường lửa

`expose` mô tả cổng nội bộ mà service dự kiến sử dụng, nhưng **không publish cổng ra host**. Hai container trên cùng network vẫn có thể kết nối tới một cổng đang lắng nghe ngay cả khi không có mục `expose:` tương ứng. Việc thêm `expose` không tự tạo quy tắc chặn các cổng khác trên cùng network.

| Kết nối | Địa chỉ cần dùng | Có cần `ports` không? |
|---|---|---|
| Toolbox → Nginx cùng network | `http://web:80` | **Không** |
| Ứng dụng → Redis cùng network | `cache:6379` | **Không** |
| Trình duyệt trên host → Nginx | `http://localhost:8098` | **Có**, cần publish 8098:80 phù hợp |
| Toolbox → chính toolbox | `localhost:<port>` | Không; đây là loopback của toolbox |

## 6. Default network được cô lập theo project

Thông thường, mỗi project Compose có network mặc định riêng. Ví dụ nếu cùng file được chạy cho hai project `lab-a` và `lab-b`, các mạng mặc định sẽ có dạng:

- `lab-a_default`.
- `lab-b_default`.

Tên service `web` trong `lab-a` được phân giải trong **mạng của `lab-a`**; một container chỉ nằm trên `lab-b_default` không tự động nhìn thấy service `web` của `lab-a`. Đây là cách Compose giảm va chạm giữa các stack dev/test cùng Docker Engine.

**Phân lập theo project không phải cô lập tuyệt đối về mọi tài nguyên.** Nếu hai project cùng publish cổng host, dùng chung bind mount, truy cập cùng database ngoài Docker hoặc cùng được kết nối vào network external, chúng vẫn có thể ảnh hưởng lẫn nhau.

Nếu muốn chạy đồng thời **hai bản sao** của ví dụ thực hành mà không xung đột cổng host, hãy dùng cấu hình **không có `ports`** như ở mục 3 và chạy:

```bash
docker compose -p lab-a up -d
docker compose -p lab-b up -d

docker network ls --filter "label=com.docker.compose.project=lab-a"
docker network ls --filter "label=com.docker.compose.project=lab-b"
```

Kiểm tra Redis ở mỗi project:

```bash
docker compose -p lab-a exec cache redis-cli SET project:marker A
docker compose -p lab-b exec cache redis-cli GET project:marker
```

Với volume mới của `lab-b`, kết quả `GET` thường là `(nil)`; mỗi project có named volume riêng mang tiền tố project theo quy tắc đặt tên mặc định. Điều đó cho thấy việc chia tách network **và** volume của Compose. Để dọn hai project, dùng đúng `-p` tương ứng:

```bash
docker compose -p lab-a down
docker compose -p lab-b down
```

Lệnh `down` không xóa named volume mặc định. Nếu trong một lần chạy khác bạn đã thêm `ports: "127.0.0.1:8098:80"`, project thứ hai cần đổi hoặc bỏ cổng host để không xung đột.

## 7. Khi cần tách mạng: frontend và backend

Với các ứng dụng có nhiều thành phần, bạn có thể **không muốn tất cả service ở cùng một network**. Ví dụ Nginx phục vụ giao diện, Redis chạy ở mạng backend, còn một service tích hợp cần truy cập cả hai.

Ví dụ **cấu hình thay thế độc lập**, không chồng thêm vào file ở mục 3:

```yaml
name: segmented-lab

services:
  web:
    image: nginx:stable-alpine
    networks:
      - frontend

  cache:
    image: redis:7-alpine
    networks:
      - backend

  toolbox:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    networks:
      - frontend
      - backend

networks:
  frontend:
  backend:
```

Khi một service khai báo `networks:` tường minh, Compose nối service đó vào **những mạng được liệt kê**; không tự bổ sung default network cho service. Trong ví dụ này:

- `web` chỉ nằm trên `frontend`.
- `cache` chỉ nằm trên `backend`.
- `toolbox` ở **cả hai**, nên có thể phân giải và truy cập service `web` và `cache`.
- `web` và `cache` **không có network chung**, nên không thể dựa vào DNS/service name trực tiếp giữa chúng trong cấu hình này.

```mermaid
flowchart LR
    subgraph FE["frontend network"]
        WEB["web"]
        TB1["toolbox"]
    end
    subgraph BE["backend network"]
        CACHE["cache"]
        TB2["toolbox"]
    end
    TB1 --- TB2
    TB1 --> WEB
    TB2 --> CACHE
    WEB -. "Không chung network" .- CACHE
```

Để kiểm tra:

```bash
docker compose up -d
docker compose exec toolbox nslookup web
docker compose exec toolbox nslookup cache
docker compose exec toolbox wget -qO- http://web:80
docker compose down
```

Bạn không cần tự cấp IP tĩnh hay tùy chỉnh DNS để có được cấu trúc này. Khi service phải dùng một network **external** đã được quản trị sẵn, có thể khai báo `external: true`, nhưng phải đảm bảo network tồn tại và hiểu rằng `docker compose down` không xóa tài nguyên external. Chia sẻ external network giữa các project cũng mở rộng phạm vi kết nối/khám phá tên, cần kiểm soát alias và quyền truy cập phù hợp.

## 8. DNS tìm được tên không có nghĩa ứng dụng sẵn sàng

Các hiện tượng sau là **ba lớp khác nhau**:

1. **Phân giải DNS**: `nslookup cache` trả về một hoặc nhiều địa chỉ.
2. **Kết nối TCP tới cổng**: tiến trình đích có đang lắng nghe tại `cache:6379` không?
3. **Ứng dụng xử lý yêu cầu**: Redis có trả `PONG`, database có chấp nhận xác thực, API có chạy xong migration và trả kết quả hợp lệ không?

`depends_on` và healthcheck có thể giúp trì hoãn bước khởi động phụ thuộc; chúng không đảm bảo ứng dụng luôn có kết nối thông suốt sau đó. Khi container bị restart/recreate, địa chỉ IP và kết nối TCP đang mở có thể thay đổi hoặc bị đóng. Ứng dụng nên phân giải lại tên, thiết lập kết nối mới và retry/backoff theo ngữ cảnh.

Với service có nhiều replica, một tên service có thể đại diện cho nhiều endpoint; không nên giả định DNS luôn trả **một IP duy nhất** hoặc tạo cơ chế cân bằng tải hoàn chỉnh cho ứng dụng. Khi thiết kế hệ thống nhiều replica, phải xét công cụ điều phối, cân bằng tải, trạng thái phiên và cổng host. Đặc biệt, publish **một cổng host cố định** có thể gây xung đột nếu bạn scale nhiều container của cùng service trên một Engine.

## 9. Chẩn đoán lỗi tên service và kết nối

| Hiện tượng | Kiểm tra đầu tiên | Hướng suy luận |
|---|---|---|
| `nslookup web` báo không tìm thấy tên | Container gọi và service `web` có network chung không? Tên service có đúng không? | Xem `docker compose config --services` và `docker network inspect`. |
| DNS trả IP nhưng `wget http://web:80` lỗi | Nginx đã chạy/sẵn sàng và lắng nghe cổng 80 chưa? | Xem `docker compose ps --all`, `docker compose logs web`. |
| Container gọi `localhost:6379` không đến được Redis | `localhost` là container gọi, không phải service `cache`. | Dùng hostname `cache` và cổng container `6379`. |
| Trình duyệt host không vào được `web` | Service chưa publish cổng host hay publish nhầm địa chỉ/cổng? | Thêm `ports` phù hợp rồi dùng địa chỉ/cổng host. |
| Tên service cũ vẫn được dùng sau khi đổi cấu hình | Ứng dụng đang hard-code tên hoặc dùng container cũ/orphan? | Kiểm tra cấu hình hiệu lực, project label, container hiện có. |
| Tên đúng nhưng kết nối lỗi ngắt quãng | Container recreate, process restart, healthcheck fail, dependency timeout? | Xem logs/healthcheck, dùng retry và kết nối lại theo tên. |
| Project A không phân giải được service project B | Hai project nằm trên default network riêng. | Chia sẻ một network có chủ đích nếu thật sự cần, hoặc sử dụng điểm truy cập rõ ràng. |
| DNS tốt nhưng service từ chối truy cập | Authentication/secret, giao thức, ACL, quyền của database? | Kiểm tra ứng dụng và cấu hình bảo mật; DNS không thay thế xác thực. |

Chuỗi kiểm tra thực tế trong project `networking-lab`:

```bash
docker compose config --quiet
docker compose config --services
docker compose ps --all
docker network ls --filter "label=com.docker.compose.project=networking-lab"
docker network inspect networking-lab_default
docker compose exec toolbox nslookup web
docker compose exec toolbox wget -qO- http://web:80
docker compose logs --tail=100 web
docker compose logs --tail=100 cache
```

Nếu `toolbox` không chạy, lệnh `exec` sẽ thất bại; trước hết dùng `ps --all` và `logs` để xác định có phải `cache` chưa đạt `healthy` khiến điều kiện `depends_on` chưa được thỏa mãn. Việc biết DNS service **không** giải quyết lỗi healthcheck hoặc secret của chính ứng dụng.

## 10. Liên hệ với biến môi trường, secrets và dữ liệu bền vững

Địa chỉ service thường được truyền qua biến môi trường thay vì ghi cứng trong source:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    command: ["sh", "-c", "sleep 3600"]

  cache:
    image: redis:7-alpine
```

Hai service trên cùng default network nên ứng dụng `api` có thể dùng `REDIS_HOST=cache` và `REDIS_PORT=6379` để mở kết nối tới Redis (ví dụ chỉ khai báo cấu hình; image Alpine ở đây **không tự có một ứng dụng Redis client**). Đây là cách giữ địa chỉ logic ổn định khi IP container thay đổi.

Tuy nhiên, **cùng network không có nghĩa an toàn hoặc được ủy quyền truy cập**. DNS chỉ tìm điểm đến. Với database, API hoặc message broker cần bảo vệ dữ liệu, vẫn phải dùng credential/secret và giới hạn quyền phù hợp. Secret dùng file mount hoặc cơ chế được quản lý không bị thay thế bằng DNS. Không nên publish các cổng nội bộ như PostgreSQL/Redis ra host chỉ để các service trong Compose giao tiếp với nhau.

Dữ liệu bền vững lại là một khái niệm khác: named volume giữ file/database qua quá trình tái tạo container; network giữ kết nối logic giữa các service. Khi `docker compose down` rồi `up -d`, Compose có thể tạo lại network/container mới, nhưng service vẫn tìm nhau bằng **tên**, còn volume vẫn có thể giữ dữ liệu. Đây là hai nền tảng độc lập giúp một môi trường tích hợp có thể tái tạo.

## 11. Bài thực hành tự kiểm tra

**Bài 1 — Nhận diện default network.** Với file `compose.yaml` ở mục 3, chạy `docker compose up -d` rồi `docker network ls`. Vì sao xuất hiện `networking-lab_default` dù không khai báo `networks:`?

**Bài 2 — DNS và kết nối thực tế.** Chạy `nslookup web` và `wget -qO- http://web:80` từ toolbox. Kết quả của hai lệnh kiểm tra các lớp khác nhau thế nào? Tại sao không cần `ports` để toolbox gọi được Nginx?

**Bài 3 — localhost và cổng host.** Nếu publish `127.0.0.1:8098:80`, phân biệt `http://localhost:8098` trong trình duyệt host với `http://web:80` từ toolbox. Vì sao `http://localhost:8098` bên trong toolbox không phải cách gọi Nginx?

**Bài 4 — Container được tạo lại.** Chạy `docker compose up -d --force-recreate web` trong lab và kiểm tra lại `nslookup web`, `wget`. Vì sao client nên dùng hostname service và kết nối lại khi socket cũ bị đóng thay vì hard-code IP?

**Bài 5 — Tách mạng.** Với cấu hình `segmented-lab` ở mục 7, vì sao toolbox phân giải được cả `web` và `cache` nhưng `web` không có khả năng kết nối trực tiếp tới `cache` qua network chung?

**Bài 6 — Dữ liệu và DNS.** Ghi `lesson:network=ok` vào Redis, chạy `down` rồi `up -d`. Giải thích vì sao dữ liệu còn tồn tại khi network và container được tạo lại. Điều gì xảy ra nếu chủ động dùng `down --volumes`?

**Bài 7 — Lỗi connection refused.** `nslookup cache` thành công nhưng client vẫn bị từ chối kết nối. Liệt kê ít nhất ba nguyên nhân có thể xảy ra và các lệnh Compose cần dùng để kiểm tra.

## 12. Ghi nhớ

- **Default network** được Compose tự tạo cho các service không khai báo `networks:`; thông thường là user-defined bridge network có tên dạng `<project>_default`.
- **Tên service** là địa chỉ logic để giao tiếp trong cùng network: `db:5432`, `cache:6379`, `http://web:80`. Tránh hard-code IP container.
- **`localhost` trong container chỉ chính container đó**; còn `ports` publish cổng ra host và **không bắt buộc** cho kết nối service-to-service.
- **DNS được giới hạn bởi network membership**. Hai project có default network riêng; khi tách frontend/backend cần cấu hình rõ service nào tham gia mạng nào.
- **DNS, kết nối TCP và readiness là ba việc khác nhau**. Healthcheck, retry/backoff, secrets và named volume tiếp tục cần thiết để vận hành stack nhiều container một cách tin cậy.
