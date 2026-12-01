# Phân giải tên container và network alias trong mạng hỗ trợ DNS

Trong chương **Mạng container, DNS và công bố dịch vụ**, bài học này giải thích cách các container tìm thấy nhau bằng tên trên những network có hỗ trợ DNS của Docker. Nội dung tập trung vào tên container, tên service, network alias, phạm vi của alias và cách kiểm tra khi phân giải tên không hoạt động.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Khi triển khai nhiều dịch vụ, DNS nội bộ giúp ứng dụng kết nối với nhau bằng tên ổn định thay vì phụ thuộc vào địa chỉ IP có thể thay đổi khi container được tạo lại.

## 1. Vì sao cần phân giải tên container?

Một ứng dụng thường gồm nhiều thành phần, chẳng hạn API, database, cache và message broker. Các thành phần này cần giao tiếp qua mạng. Nếu cấu hình ứng dụng bằng IP của container, cấu hình có thể nhanh chóng lỗi thời vì địa chỉ IP thường được cấp động khi container kết nối vào network.

Ví dụ, API cần kết nối database. Nếu cấu hình trực tiếp `172.20.0.4`, khi database bị tạo lại và nhận IP khác, API vẫn cố kết nối đến địa chỉ cũ. Việc dùng tên như `database` cho phép Docker phân giải tên sang địa chỉ hiện tại trong network phù hợp.

DNS nội bộ cung cấp các lợi ích:

- Dịch vụ có thể tìm nhau bằng tên dễ nhớ.
- Container có thể được thay thế và nhận IP mới mà cấu hình ứng dụng vẫn giữ nguyên.
- Một service có thể được gọi bằng tên service hoặc alias đã khai báo.
- Network tạo ranh giới kết nối; chỉ các container cùng tham gia network phù hợp mới có thể sử dụng DNS nội bộ của network đó.
- Ứng dụng có thể tách cấu hình địa chỉ dịch vụ khỏi vòng đời của từng container instance.

Tên DNS là điểm truy cập logic. Nó không có nghĩa địa chỉ IP luôn cố định, cũng không thay thế cơ chế retry, health check hoặc quản lý kết nối của ứng dụng.

## 2. DNS nội bộ trên Docker network

Docker cung cấp DNS service discovery cho các user-defined network. Trên Linux Docker Engine, các container kết nối vào user-defined bridge network có thể phân giải tên container và network alias thông qua DNS tích hợp của Docker. Các overlay network cũng hỗ trợ service discovery trong những chế độ triển khai phù hợp.

Với container Linux kết nối vào user-defined network, Docker thường cấu hình resolver nội bộ tại `127.0.0.11`. Resolver này xử lý tên container, service hoặc alias trong phạm vi network và chuyển tiếp truy vấn DNS bên ngoài theo cấu hình của host.

```mermaid
flowchart LR
    API[Container API]
    DNS[Docker embedded DNS]
    DB[Container database]
    CACHE[Container cache]
    EXT[DNS bên ngoài]
    API -->|Tra cứu database| DNS
    DNS -->|Địa chỉ trong network| DB
    API -->|Tra cứu cache| DNS
    DNS -->|Địa chỉ trong network| CACHE
    API -->|Tên miền Internet| DNS
    DNS -->|Forward query| EXT
```

Khi API truy vấn `database`, resolver Docker tìm endpoint phù hợp trong network mà API đang tham gia. Khi API truy vấn một tên miền bên ngoài, Docker có thể chuyển tiếp truy vấn đến DNS upstream đã cấu hình.

### 2.1. User-defined bridge network và default bridge

Không phải mọi Docker network đều có cùng hành vi DNS.

| Loại network | Phân giải tên container |
|---|---|
| User-defined bridge | Hỗ trợ phân giải tên container và network alias giữa các container cùng network |
| Default `bridge` | Không cung cấp cơ chế DNS tự động theo tên container như user-defined bridge; cơ chế `--link` cũ không nên dùng cho thiết kế mới |
| User-defined overlay | Hỗ trợ service discovery giữa các workload tham gia overlay theo cấu hình Docker Swarm |
| Host network | Container dùng network namespace của host; không có DNS service discovery riêng của bridge network |

Với ứng dụng mới, nên tạo user-defined network thay vì dựa vào default bridge. Network do người dùng tạo giúp quản lý phạm vi kết nối và DNS theo nhóm dịch vụ.

## 3. Tên container và network alias

### 3.1. Tên container

Khi tạo container, có thể đặt tên bằng `--name`:

```bash
docker run -d --name orders-db --network app-net postgres:16
```

Tên `orders-db` là định danh container trong Docker Engine. Trên user-defined network `app-net`, các container khác cùng network có thể dùng tên này để phân giải địa chỉ container.

Tên container phải duy nhất trong phạm vi Docker daemon. Nếu tạo container mới với cùng tên trong khi container cũ vẫn tồn tại, Docker sẽ báo xung đột tên. Sau khi xóa container cũ, có thể tạo container mới với cùng tên.

### 3.2. Network alias

Network alias là tên bổ sung được gắn cho một endpoint của container trên một network cụ thể. Alias giúp tách tên dịch vụ mà client sử dụng khỏi tên instance hoặc tên container.

Ví dụ:

```bash
docker run -d \
  --name orders-db-instance-1 \
  --network app-net \
  --network-alias database \
  postgres:16
```

Container có tên `orders-db-instance-1`, nhưng trên network `app-net`, các container khác có thể tra cứu tên `database`. Alias `database` không đổi tên container trong Docker Engine; nó là một tên bổ sung dùng cho DNS trong network đã gắn alias.

Một container có thể có nhiều alias trên cùng network:

```bash
docker run -d \
  --name orders-db-instance-1 \
  --network app-net \
  --network-alias database \
  --network-alias orders-store \
  postgres:16
```

Client trong `app-net` có thể sử dụng `database` hoặc `orders-store` để tìm endpoint đó. Alias chỉ có hiệu lực trong phạm vi network được khai báo; container ở network khác không tự động phân giải được tên này.

### 3.3. Gắn alias sau khi container đã chạy

Có thể kết nối một container vào network và đặt alias bằng `docker network connect`:

```bash
docker network connect \
  --alias database \
  app-net \
  orders-db-instance-1
```

Lệnh này kết nối container vào `app-net` và đăng ký alias `database` trên network đó. Nếu container đã ở trong network, không thể thêm lại cùng một kết nối như thể đây là một thao tác cập nhật độc lập; hãy kiểm tra trạng thái bằng `docker network inspect` và điều chỉnh theo vòng đời kết nối.

Để bỏ kết nối khỏi network:

```bash
docker network disconnect app-net orders-db-instance-1
```

Khi endpoint bị ngắt khỏi network hoặc container bị xóa, bản ghi DNS tương ứng sẽ không còn được cung cấp như endpoint đang tham gia network đó. Client có thể vẫn giữ kết quả cũ trong DNS cache hoặc connection pool trong một khoảng thời gian, nên ứng dụng cần xử lý lỗi kết nối và tra cứu lại.

## 4. Phạm vi của network alias

Alias gắn với một endpoint trên một network, không phải tên toàn cục của Docker host. Nếu một container tham gia hai network, nó có thể có các alias khác nhau trên từng network.

```bash
docker network create frontend-net
docker network create backend-net

docker run -d --name api \
  --network frontend-net \
  --network-alias public-api \
  example/api:1.0

docker network connect \
  --alias orders-api \
  backend-net api
```

Trong ví dụ, container `api` có alias `public-api` trên `frontend-net` và alias `orders-api` trên `backend-net`. Một container chỉ tham gia `frontend-net` không thể dùng alias `orders-api` trên `backend-net` để tìm `api`.

Việc tham gia chung network cũng là một phần của ranh giới bảo mật. Không nên kết nối tất cả container vào một network duy nhất nếu các nhóm dịch vụ cần được cô lập. Hãy tạo network theo nhu cầu giao tiếp, ví dụ frontend và backend, rồi chỉ kết nối container vào những network cần thiết.

## 5. Phân giải tên trong Docker Compose

Docker Compose tạo network cho ứng dụng và cung cấp DNS service discovery dựa trên tên service. Các service trong cùng network có thể giao tiếp bằng tên khai báo dưới `services`.

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    networks:
      - backend

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    networks:
      backend:
        aliases:
          - database

networks:
  backend:
    driver: bridge
```

Trong ví dụ:

- Compose tạo user-defined network `backend`.
- Service `api` và `db` cùng kết nối vào network này.
- Tên service `db` được dùng làm tên DNS nội bộ.
- Alias bổ sung `database` cũng trỏ đến endpoint của service `db` trong network `backend`.
- API dùng `DB_HOST=database`, không cần biết IP của container database.

Trong Compose, tên service thường là lựa chọn tốt để các service gọi nhau. Không cần đặt `container_name` chỉ để có một tên DNS dễ nhớ; `container_name` có thể hạn chế khả năng scale service thành nhiều container. Nếu cần tên tương thích khác, khai báo network alias rõ ràng.

### 5.1. Alias trong nhiều network

Một service có thể tham gia nhiều network và có alias riêng theo network:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      frontend:
        aliases:
          - orders-api
      backend:
        aliases:
          - api-internal

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    networks:
      - backend

networks:
  frontend:
  backend:
```

Container thuộc service `api` có alias `orders-api` trên network `frontend` và `api-internal` trên network `backend`. Service `db` chỉ tham gia `backend`; do đó các container ở `frontend` không tự động truy cập được database qua DNS hoặc network đó.

### 5.2. Tên service ổn định khi container được tạo lại

Compose có thể thay thế container khi cấu hình hoặc image thay đổi. Container mới có thể nhận IP khác, nhưng tên service vẫn giữ nguyên trong cấu hình. Client tiếp tục sử dụng tên service và DNS cung cấp địa chỉ endpoint hiện tại.

Điều này không có nghĩa kết nối TCP đang mở sẽ tự chuyển sang container mới. Khi database hoặc API được recreate, connection cũ có thể bị reset. Ứng dụng cần reconnect, retry có backoff và xử lý trạng thái dịch vụ chưa sẵn sàng.

## 6. Thực hành: tạo network và phân giải alias

Bài thực hành dùng hai container đơn giản để quan sát DNS trên user-defined bridge network.

### 6.1. Tạo network

```bash
docker network create demo-net
```

Kiểm tra network:

```bash
docker network inspect demo-net
```

### 6.2. Chạy container có alias

```bash
docker run -d \
  --name web-one \
  --network demo-net \
  --network-alias frontend \
  nginx:alpine
```

Container có tên `web-one` và alias `frontend` trên `demo-net`.

### 6.3. Tra cứu tên từ container khác

Chạy BusyBox trên cùng network và tra cứu cả tên container lẫn alias:

```bash
docker run --rm \
  --network demo-net \
  busybox:1.36 nslookup web-one

docker run --rm \
  --network demo-net \
  busybox:1.36 nslookup frontend
```

Cả hai truy vấn đều có thể trả về địa chỉ IP của endpoint `web-one` trên `demo-net`. Image BusyBox được dùng vì có công cụ `nslookup` sẵn có trong ví dụ này; các image ứng dụng tối giản khác có thể không cài công cụ DNS.

### 6.4. Kiểm tra tên từ network khác

Tạo network thứ hai:

```bash
docker network create isolated-net
```

Tra cứu alias từ container chỉ tham gia network `isolated-net`:

```bash
docker run --rm \
  --network isolated-net \
  busybox:1.36 nslookup frontend
```

Truy vấn này không tìm được alias `frontend` của `web-one` vì container tra cứu không tham gia `demo-net`. Đây là cách quan sát phạm vi network của DNS alias.

### 6.5. Dọn dẹp

```bash
docker rm -f web-one
docker network rm demo-net isolated-net
```

Chỉ xóa network sau khi các container không còn kết nối vào network đó.

## 7. Nhiều container dùng chung một alias

Docker cho phép nhiều endpoint trên cùng network dùng cùng một alias. Điều này có thể hữu ích khi một tên logic đại diện cho nhiều instance của cùng một thành phần.

Ví dụ:

```bash
docker run -d --name web-a \
  --network demo-net \
  --network-alias web \
  nginx:alpine

docker run -d --name web-b \
  --network demo-net \
  --network-alias web \
  nginx:alpine
```

Các container khác trên `demo-net` có thể tra cứu alias `web`. Khi alias được chia sẻ bởi nhiều endpoint, Docker không bảo đảm client luôn nhận một container cụ thể. Không nên dựa vào thứ tự trả về hoặc xem alias trùng như một cơ chế load balancing đầy đủ.

Nếu cần phân phối tải và kiểm tra sức khỏe instance, hãy sử dụng reverse proxy, load balancer hoặc nền tảng điều phối có service discovery phù hợp. Network alias chỉ cung cấp tên để tìm endpoint; nó không tự thực hiện health check, cân bằng tải theo trạng thái hay quản lý phiên.

## 8. Phân biệt DNS alias với các cơ chế khác

| Cơ chế | Chức năng | Đặc điểm |
|---|---|---|
| Container name | Định danh container trong Docker và có thể dùng làm tên trên user-defined network | Gắn với vòng đời instance |
| Network alias | Tên bổ sung của endpoint trên một network | Phạm vi theo network, có thể thay đổi theo kết nối |
| Compose service name | Tên service được Compose cung cấp qua DNS trên network chung | Ổn định hơn tên/IP của từng container instance |
| `extra_hosts` | Thêm ánh xạ tên–IP tĩnh vào hosts file của container | Không tự cập nhật khi IP endpoint thay đổi |
| `ports` / publish port | Công bố cổng container ra host hoặc địa chỉ host | Không tạo DNS alias nội bộ |
| `host.docker.internal` | Tên đặc biệt thường dùng từ container Docker Desktop để truy cập host | Không phải alias của một container khác |

### 8.1. `extra_hosts` không phải service discovery động

Compose hỗ trợ `extra_hosts` để thêm ánh xạ tĩnh vào hosts file:

```yaml
services:
  api:
    image: example/orders-api:1.0
    extra_hosts:
      - "legacy-db=192.0.2.20"
```

Đây là ánh xạ cố định theo cấu hình, không tự theo dõi IP khi container đích được tạo lại. Với dịch vụ container trên cùng user-defined network, nên dùng service name hoặc network alias thay vì hardcode IP trong `extra_hosts`.

### 8.2. Publish port không cần cho giao tiếp nội bộ cùng network

Hai container cùng network có thể giao tiếp trực tiếp qua địa chỉ và cổng mà ứng dụng lắng nghe bên trong container. Không cần publish cổng ra host chỉ để container khác truy cập.

Ví dụ, API kết nối database qua `database:5432` trong network chung. Publish `-p 5432:5432` chỉ cần khi một client bên ngoài network, chẳng hạn công cụ trên host, cần truy cập database qua host port và chính sách triển khai cho phép.

## 9. Phạm vi DNS, cache và khả năng kết nối

### 9.1. Tên chỉ phân giải trong network phù hợp

Container cần tham gia network có endpoint hoặc alias tương ứng. Nếu hai container không cùng network, việc biết tên của nhau không tự tạo kết nối. Cần kiểm tra cả DNS và network membership.

Một container tham gia nhiều network có thể có nhiều địa chỉ IP, mỗi địa chỉ gắn với một network. Tên được phân giải trong network của client đến endpoint phù hợp với network đó; không nên giả định mọi client luôn nhận cùng một IP.

### 9.2. DNS cache và IP thay đổi

Ứng dụng, runtime hoặc thư viện DNS có thể cache kết quả phân giải. Khi container được recreate, DNS nội bộ có thể cập nhật endpoint nhưng client vẫn giữ IP cũ cho đến khi cache hết hạn hoặc ứng dụng tra cứu lại.

Vì vậy:

- Dùng tên service hoặc alias thay vì lưu IP container lâu dài.
- Thiết kế client có khả năng reconnect khi connection bị reset.
- Không giả định một truy vấn DNS chỉ chạy đúng một lần khi process khởi động.
- Chọn timeout và retry có backoff để tránh tạo tải lớn khi dịch vụ chưa sẵn sàng.
- Phân biệt lỗi DNS (không tìm được tên) với lỗi TCP (đã có IP nhưng không kết nối được cổng).

### 9.3. DNS không chứng minh dịch vụ đã sẵn sàng

Tên phân giải thành công chỉ cho biết có bản ghi endpoint phù hợp. Nó không chứng minh ứng dụng đã hoàn tất khởi động, database đã chấp nhận kết nối hay health check đang thành công.

Compose có thể dùng healthcheck và điều kiện phụ thuộc để điều phối thứ tự khởi động ở mức phù hợp, nhưng ứng dụng vẫn nên retry kết nối. Các dịch vụ có thể restart hoặc tạm thời không sẵn sàng sau khi đã khởi động.

## 10. Kiểm tra cấu hình network và DNS

Các lệnh sau giúp xác định container đang tham gia network nào và alias nào được khai báo.

Liệt kê network:

```bash
docker network ls
```

Xem chi tiết network:

```bash
docker network inspect app-net
```

Xem cấu hình network của container:

```bash
docker inspect orders-api \
  --format '{{json .NetworkSettings.Networks}}'
```

Xem DNS resolver trong container nếu image có shell:

```bash
docker exec orders-api cat /etc/resolv.conf
```

Kiểm tra phân giải tên:

```bash
docker exec orders-api getent hosts database
```

Nếu image không có `getent`, `nslookup`, `dig` hoặc shell, có thể chạy một container chẩn đoán tạm thời trên cùng network:

```bash
docker run --rm --network app-net busybox:1.36 nslookup database
```

Container chẩn đoán phải tham gia đúng network cần kiểm tra. Nếu chạy nó trên network khác, kết quả không phản ánh DNS của network ứng dụng.

## 11. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không phân giải được tên container | Container không cùng user-defined network hoặc dùng default bridge | Kiểm tra `docker network inspect` và network membership của hai container |
| Tên container phân giải được nhưng alias không được | Alias chưa gắn vào network mà client đang dùng | Kiểm tra `--network-alias`, `docker network connect --alias` và network scope |
| Alias hoạt động trên network này nhưng không hoạt động ở network khác | Alias chỉ có hiệu lực trên network được khai báo | Kết nối client vào đúng network hoặc khai báo alias trên network cần dùng |
| Tên phân giải ra IP cũ sau khi recreate | Client hoặc thư viện DNS cache kết quả cũ | Kiểm tra DNS cache, reconnect và tra cứu lại tên |
| DNS phân giải thành công nhưng kết nối bị từ chối | Ứng dụng chưa lắng nghe, sai port hoặc bind sai interface | Kiểm tra log, health, port lắng nghe và cấu hình ứng dụng |
| Container gọi `localhost` nhưng không đến được service khác | `localhost` trỏ đến chính container hiện tại | Dùng service name hoặc network alias của container đích |
| Hai endpoint cùng alias nhưng client kết nối instance không mong muốn | Alias được chia sẻ và DNS không bảo đảm endpoint cụ thể | Dùng service discovery/load balancer phù hợp hoặc alias riêng |
| Compose service không tìm thấy nhau | Hai service không cùng network hoặc tên service/alias sai | Kiểm tra `networks` trong Compose và tên khai báo dưới `services` |
| `extra_hosts` vẫn trỏ IP cũ | Hosts mapping là tĩnh | Chuyển sang DNS service discovery trên user-defined network |

Khi chẩn đoán, hãy đi theo thứ tự: kiểm tra container đang chạy, xác nhận hai endpoint cùng network, kiểm tra tên/alias, thử DNS query từ đúng network, rồi mới kiểm tra cổng và trạng thái ứng dụng. Cách này giúp tách lỗi phân giải tên khỏi lỗi kết nối hoặc lỗi ứng dụng.

## 12. Nguyên tắc thiết kế tên dịch vụ

- Chọn tên ngắn, rõ nghĩa theo vai trò như `database`, `cache`, `orders-api`.
- Dùng Compose service name làm tên mặc định khi các thành phần được quản lý bằng Compose.
- Chỉ thêm network alias khi cần tên tương thích hoặc tên logic khác với tên service/container.
- Giữ alias trong phạm vi network cần thiết; không gắn mọi alias vào mọi network.
- Tránh phụ thuộc IP container vì IP có thể thay đổi sau recreate hoặc reconnect.
- Không dùng `extra_hosts` cho địa chỉ động nếu có thể dùng DNS nội bộ.
- Không xem alias là load balancer hoặc health check.
- Thiết kế ứng dụng có retry, timeout và reconnect khi DNS hoặc endpoint thay đổi.
- Không publish port nếu chỉ cần giao tiếp nội bộ giữa các container cùng network.

## 13. Kết luận

Trong user-defined network có hỗ trợ DNS, Docker cho phép các container tìm nhau bằng container name và network alias. Alias là tên bổ sung gắn với endpoint trên một network cụ thể; một container có thể có alias khác nhau trên nhiều network. Docker Compose còn cung cấp DNS service discovery bằng tên service, giúp client tiếp tục sử dụng tên ổn định khi container instance được thay thế.

Để phân giải tên hoạt động đúng, các container phải tham gia network phù hợp, alias phải được khai báo đúng phạm vi và ứng dụng cần xử lý việc IP hoặc endpoint thay đổi. DNS giúp tìm địa chỉ dịch vụ; network membership kiểm soát phạm vi kết nối; health check, retry và load balancing vẫn là những trách nhiệm riêng trong thiết kế vận hành.
