# Giảm bề mặt tấn công từ cổng công bố, mạng và volume chia sẻ

Trong chương **Bảo mật runtime và giảm quyền của container**, bài học này trình bày cách thu hẹp những đường mà một container có thể dùng để giao tiếp với bên ngoài hoặc truy cập dữ liệu trên host. Ba vùng cần kiểm soát là cổng được publish, network mà service tham gia và volume/bind mount được gắn vào container.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Việc giới hạn cổng, mạng và dữ liệu mount giúp giảm khả năng truy cập trái phép, hạn chế lateral movement và giảm hậu quả khi một service bị xâm nhập.

## 1. Bề mặt tấn công của một ứng dụng container

Một container có thể có nhiều đường tương tác với hệ thống:

- Cổng ứng dụng được publish ra địa chỉ host, có thể truy cập từ LAN hoặc Internet.
- Các container khác có thể kết nối đến service qua network chung.
- Container có thể truy cập các file và thư mục được mount từ host hoặc volume dùng chung.
- Container có thể truy cập Docker socket, thiết bị host hoặc những endpoint quản trị nếu chúng được mount/cấp quyền.
- Ứng dụng có thể mở listener ngoài dự kiến hoặc kết nối ra ngoài đến dịch vụ khác.

Mỗi đường truy cập bổ sung làm tăng bề mặt cần bảo vệ. Ví dụ, một database chỉ cần được API truy cập không nên publish cổng database ra toàn bộ host network; một container chỉ cần đọc cấu hình không nên nhận bind mount read-write đến cả thư mục dự án hoặc thư mục home của người vận hành.

```mermaid
flowchart TB
    EXT[Client bên ngoài]
    HOST[Host firewall / published ports]
    FRONT[Frontend network]
    API[API container]
    BACK[Backend network]
    DB[Database container]
    VOL[(Database volume)]
    SENSITIVE[Host files / credentials]
    EXT --> HOST --> FRONT --> API
    API --> BACK --> DB
    DB --> VOL
    API -. mount không cần thiết .-> SENSITIVE
```

Thiết kế an toàn thường chỉ mở đường truy cập thật sự cần thiết: client vào frontend, API vào backend, database chỉ nhận kết nối từ service được phép và dữ liệu được mount với quyền tối thiểu.

## 2. Publish port: chỉ mở cổng cần thiết

### 2.1. Phân biệt cổng container và cổng host

Ứng dụng bên trong container lắng nghe trên một cổng, ví dụ `8080`. Docker có thể publish cổng đó ra host:

```bash
docker run -d \
  --name orders-api \
  -p 8080:8080 \
  example/orders-api:1.0
```

Cú pháp `HOST_PORT:CONTAINER_PORT` tạo ánh xạ từ cổng host 8080 đến cổng 8080 của container. Khi không chỉ định địa chỉ IP host, Docker thường publish trên mọi địa chỉ host phù hợp, bao gồm các interface mạng có thể truy cập từ bên ngoài.

Publish port không chỉ là khai báo cổng để tài liệu hóa. Nó tạo đường kết nối từ host đến container và có thể làm service tiếp cận được từ mạng mà host đang kết nối. Cần xác định ai thực sự cần truy cập cổng đó.

### 2.2. Bind vào loopback khi chỉ cần truy cập từ host

Nếu chỉ công cụ hoặc client chạy trên cùng host cần truy cập, bind cổng vào loopback:

```bash
docker run -d \
  --name orders-api \
  -p 127.0.0.1:8080:8080 \
  example/orders-api:1.0
```

Giờ cổng host chỉ được bind vào IPv4 loopback `127.0.0.1`. Client từ máy khác trong LAN không thể kết nối trực tiếp đến cổng đó qua địa chỉ LAN của host.

Nếu host dùng IPv6, cần xem xét cấu hình bind IPv6 loopback tương ứng và kiểm tra socket/firewall thực tế. Không nên giả định cấu hình IPv4 loopback tự động mô tả mọi đường IPv6 trên tất cả nền tảng.

### 2.3. Chỉ định địa chỉ interface cụ thể

Có thể bind vào một địa chỉ IP host cụ thể:

```bash
docker run -d \
  --name metrics \
  -p 192.0.2.10:9090:9090 \
  example/metrics:1.0
```

Ví dụ dùng địa chỉ minh họa `192.0.2.10`. Trong môi trường thật, địa chỉ phải thuộc host và gắn với interface dự kiến. Cách này giúp giới hạn interface nhận kết nối, nhưng firewall vẫn cần kiểm soát nguồn truy cập.

### 2.4. Không publish port nếu không cần

Các container cùng tham gia user-defined network có thể giao tiếp qua địa chỉ service và cổng container. Database không cần publish cổng ra host chỉ để API trong network gọi được.

Ví dụ:

```bash
docker network create backend
docker run -d --name db --network backend postgres:16
docker run --rm --network backend alpine:3.21 \
  sh -c 'nc -z db 5432'
```

Trong triển khai thực tế, API dùng hostname `db` và cổng `5432` trong network. Không cần `-p 5432:5432` nếu không có client bên ngoài cần truy cập database.

### 2.5. `EXPOSE` và Compose `expose` không phải firewall

Dockerfile `EXPOSE` mô tả cổng mà ứng dụng dự kiến lắng nghe. Nó không tự publish cổng ra host.

Compose `expose` cũng không tạo host port mapping:

```yaml
services:
  api:
    image: example/orders-api:1.0
    expose:
      - "8080"
```

Các service trên network phù hợp vẫn có thể kết nối đến cổng ứng dụng. `expose` không phải access control và không thay thế network segmentation hoặc firewall.

## 3. Hiểu tác động của host firewall và Docker networking

Khi publish port, Docker có thể cấu hình NAT, proxy hoặc quy tắc firewall tùy nền tảng và backend. Trên Linux, Docker thường quản lý các rule iptables hoặc nftables liên quan đến bridge và port publishing. Cách xử lý gói có thể khác so với một process thông thường tự bind socket trên host.

Các điểm cần nhớ:

- Không giả định mọi rule firewall do người quản trị thêm đều được áp dụng theo cùng thứ tự với rule Docker tạo.
- Không sửa trực tiếp các chain Docker quản lý nếu chưa hiểu cơ chế và quy trình persist của host.
- Kiểm tra port publishing bằng `docker port`, `docker inspect`, socket/listener và firewall rules trên host.
- Nếu cần giới hạn nguồn IP, cấu hình firewall ở lớp được Docker/network backend hỗ trợ và xác minh bằng kiểm thử từ máy nguồn thực tế.
- Không dựa riêng vào việc ẩn port khỏi tài liệu hoặc bỏ `EXPOSE` để bảo vệ service.

Ví dụ kiểm tra:

```bash
docker port orders-api
docker inspect orders-api --format '{{json .NetworkSettings.Ports}}'
```

Trên Linux host, có thể kiểm tra listener và rule bằng công cụ của distribution, chẳng hạn `ss`, `iptables` hoặc `nft`. Lệnh và output cụ thể phụ thuộc hệ thống firewall đang dùng.

## 4. Phân đoạn network theo luồng giao tiếp

### 4.1. User-defined network tạo ranh giới kết nối

Docker Compose thường tạo một network mặc định cho project. Các service cùng network có thể phân giải tên và kết nối đến nhau. Nếu mọi service đều nằm trên cùng một network, một service bị xâm nhập có thể có đường mạng đến nhiều service khác.

Có thể chia ứng dụng thành các vùng:

- `frontend`: nơi reverse proxy hoặc thành phần nhận traffic từ client.
- `backend`: nơi API giao tiếp với database và cache.
- `data`: network riêng cho các thành phần dữ liệu nếu cần tách tiếp.

Ví dụ:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend

  api:
    image: example/orders-api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

Proxy và API cùng tham gia `frontend`; API và database cùng tham gia `backend`. Database không tham gia frontend nên client ở frontend không có đường kết nối trực tiếp qua network đó đến database.

### 4.2. Service đa network là điểm nối giữa các vùng

API tham gia cả frontend và backend nên có thể nhận kết nối từ proxy và kết nối đến database. Nếu API bị xâm nhập, attacker có thể sử dụng các đường kết nối mà API được phép dùng ở cả hai network. Vì vậy, cần giảm quyền của chính API, giới hạn cổng lắng nghe và chỉ cho phép các luồng cần thiết.

Nếu một service không cần kết nối tới database, đừng thêm nó vào backend network. Nếu một worker chỉ cần queue và database, không cần đưa worker vào frontend network.

### 4.3. Network `internal`

`internal: true` tạo network cô lập với kết nối bên ngoài theo hành vi của Docker network driver. Thuộc tính này hữu ích cho vùng dữ liệu hoặc backend chỉ cần giao tiếp nội bộ.

Tuy nhiên, `internal` không phải firewall policy đầy đủ và không thay thế kiểm soát truy cập ở ứng dụng/database. Nếu service cần đồng thời backend nội bộ và egress ra ngoài, cần thiết kế các network riêng và xác minh route thực tế. Không thêm network ngoài chỉ để tiện nếu service không có nhu cầu đó.

### 4.4. Network mặc định và external network

Compose tạo network mặc định cho project nếu không khai báo network riêng. Điều này tiện cho ứng dụng nhỏ, nhưng với hệ thống cần phân đoạn rõ ràng, khai báo network tường minh sẽ giúp người đọc thấy service nào có thể giao tiếp.

External network có thể được nhiều Compose project dùng chung. Đây là ranh giới rộng hơn một project; chỉ kết nối service vào external network khi có nhu cầu rõ ràng và quản lý được các workload cùng tham gia.

## 5. Không dùng host network nếu không cần

Với host network mode, container dùng network namespace của host thay vì một network namespace bridge riêng. Điều này làm giảm mức cô lập mạng và có thể khiến ứng dụng mở listener trực tiếp trên host network.

Ví dụ Compose:

```yaml
services:
  monitor:
    image: example/monitor:1.0
    network_mode: host
```

Trong chế độ này, `ports` mapping không có ý nghĩa theo cách bridge publishing thông thường. Ứng dụng phải tự chọn cổng host và có thể xung đột với process khác. Chỉ dùng host networking khi có yêu cầu kỹ thuật cụ thể, đã hiểu tác động và đã kiểm soát firewall/listener.

## 6. Giảm rủi ro từ volume và bind mount chia sẻ

### 6.1. Mount đúng thư mục cần thiết

Bind mount cho container truy cập trực tiếp một đường dẫn host. Nếu mount cả thư mục home hoặc thư mục gốc của host, tiến trình container có thể tiếp cận nhiều file hơn yêu cầu.

Không nên:

```bash
docker run -d \
  --name risky-app \
  -v /:/host \
  example/app:1.0
```

Mount `/` làm lộ phần lớn filesystem host vào container. Một ứng dụng bị xâm nhập có thể đọc hoặc thay đổi file host trong phạm vi quyền mà mount và DAC/LSM cho phép.

Nên tạo thư mục chuyên biệt:

```bash
sudo install -d -o 10001 -g 10001 -m 0750 /srv/orders/uploads
docker run -d \
  --name orders-api \
  --mount type=bind,src=/srv/orders/uploads,dst=/app/uploads \
  example/orders-api:1.0
```

Chỉ thư mục upload được mount vào container. Owner, group và mode cần khớp với UID/GID mà ứng dụng sử dụng. Nếu ứng dụng chỉ đọc dữ liệu, dùng read-only mount.

### 6.2. Dùng read-only mount cho dữ liệu chỉ cần đọc

Bind mount có thể được gắn read-only:

```bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/app/config,readonly \
  example/orders-api:1.0
```

Trong Compose:

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Read-only mount ngăn container ghi qua mount đó, nhưng không ngăn đọc. Không mount secret vào container không cần secret; read-only không biến dữ liệu bí mật thành dữ liệu an toàn nếu service vẫn có quyền đọc.

### 6.3. Named volume thay cho bind mount host rộng

Named volume do Docker quản lý và thường phù hợp cho dữ liệu ứng dụng cần tồn tại qua việc recreate container:

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Named volume tách dữ liệu khỏi đường dẫn tùy ý trên host, nhưng không tự động tạo ranh giới quyền truy cập giữa mọi container. Nếu nhiều service cùng mount một volume read-write, mỗi service có thể đọc/ghi dữ liệu trong phạm vi quyền filesystem. Chỉ cấp volume cho service thực sự cần.

### 6.4. Không chia sẻ Docker socket

Docker socket như `/var/run/docker.sock` là một interface quản trị mạnh. Container có quyền truy cập socket có thể gửi lệnh đến Docker daemon; với daemon rootful, điều này thường tương đương khả năng yêu cầu daemon tạo container với quyền rất cao trên host.

Không mount Docker socket vào container chỉ để tiện triển khai hoặc giám sát. Nếu cần quản lý Docker từ container, dùng API proxy có kiểm soát quyền, socket proxy với allowlist endpoint, hoặc cơ chế triển khai bên ngoài container. Rootless daemon giảm phạm vi quyền của socket về tài khoản rootless nhưng quyền điều khiển daemon đó vẫn rất nhạy cảm.

## 7. SELinux, AppArmor và quyền file

Volume mount chịu nhiều lớp kiểm soát:

- DAC: UID/GID, mode và ACL của file.
- SELinux hoặc AppArmor: policy của host áp dụng cho tiến trình và file.
- Read-only mount: giới hạn ghi qua mount.
- User namespace mapping: thay đổi UID/GID mà host nhìn thấy.

Nếu Docker host bật SELinux, bind mount có thể cần relabel phù hợp bằng tùy chọn `:z` hoặc `:Z` trên Linux Docker Engine hỗ trợ. `:z` dành cho dữ liệu chia sẻ giữa nhiều container; `:Z` dành cho dữ liệu riêng của một container. Relabel thay đổi label trên host nên chỉ áp dụng cho thư mục chuyên biệt.

Ví dụ một thư mục cấu hình chỉ đọc, chia sẻ giữa service được phép:

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - ./shared-config:/app/config:ro,z
```

Hỗ trợ và hành vi relabel phụ thuộc Docker Engine, host SELinux policy và Compose implementation. Không dùng `:z`/`:Z` như cách thay thế permission; cả DAC và MAC vẫn phải cho phép.

## 8. Kết hợp port, network và volume trong Compose

Ví dụ dưới đây chỉ publish reverse proxy trên loopback host; API và database không publish cổng. API tham gia frontend/backend, database chỉ tham gia backend và dùng named volume riêng.

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - type: bind
        source: ./proxy/nginx.conf
        target: /etc/nginx/nginx.conf
        read_only: true
    networks:
      - frontend
    depends_on:
      - api

  api:
    image: example/orders-api:1.0
    expose:
      - "8080"
    networks:
      - frontend
      - backend
    volumes:
      - type: volume
        source: uploads
        target: /app/uploads

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db-password
    secrets:
      - db-password
    networks:
      - backend
    volumes:
      - type: volume
        source: db-data
        target: /var/lib/postgresql/data

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true

volumes:
  uploads:
  db-data:

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Trong ví dụ:

- Chỉ `proxy` publish cổng host, và cổng chỉ bind vào loopback.
- `api` không publish port; proxy truy cập API qua frontend network.
- `db` không tham gia frontend network và không publish port.
- Backend network được đánh dấu internal.
- File Nginx config được mount read-only.
- Upload và database data dùng named volumes.
- Secret database chỉ được cấp cho service database.

Nếu proxy cần được truy cập từ máy khác, thay loopback bằng địa chỉ interface phù hợp và thiết lập firewall/ingress policy rõ ràng. Không mở cổng rộng hơn chỉ vì muốn kiểm tra nhanh.

Lưu ý: `depends_on` dạng ngắn kiểm soát thứ tự khởi động chứ không chứng minh API đã sẵn sàng. Trong môi trường thật, dùng healthcheck và retry ở ứng dụng theo nhu cầu. Ví dụ trên tập trung vào cấu trúc bảo mật mạng và storage; cần bổ sung healthcheck, cấu hình TLS, resource limits và non-root user theo yêu cầu triển khai.

## 9. Threat model: nếu một service bị xâm nhập

Hãy giả định một service có thể bị khai thác do lỗ hổng ứng dụng, dependency hoặc cấu hình. Sau đó xem attacker có thể đi đến đâu.

| Cấu hình | Khả năng sau khi service bị xâm nhập | Cách giảm thiểu |
|---|---|---|
| Publish database port ra mọi interface | Client ngoài host có thể thử kết nối trực tiếp database | Không publish nếu không cần; bind loopback hoặc giới hạn nguồn qua firewall |
| Tất cả service cùng một network | Service bị xâm nhập có thể thử kết nối đến nhiều service khác | Chia frontend/backend/data networks theo luồng cần thiết |
| Bind mount thư mục home read-write | Attacker có thể đọc hoặc sửa file mà user host cho phép | Không mount home; mount thư mục con chuyên biệt và read-only khi có thể |
| Mount Docker socket | Attacker có thể điều khiển Docker daemon và yêu cầu tạo workload khác | Không mount socket; dùng API proxy/automation có quyền giới hạn |
| Mọi service cùng mount volume read-write | Service bị xâm nhập có thể sửa dữ liệu chung | Chỉ cấp volume cho consumer cần thiết, dùng read-only cho consumer chỉ đọc |
| Dùng host network | Service có thể mở listener trực tiếp trên host network | Dùng bridge network và publish cổng tối thiểu |
| Mount cấu hình/secret rộng cho mọi service | Một service bị xâm nhập có thể lấy credential của service khác | Cấp secret theo service, giới hạn path và permission |

Phân đoạn mạng và volume không ngăn được mọi cuộc tấn công. Chúng giới hạn những đường mà attacker có thể sử dụng sau khi đã chiếm được một thành phần.

## 10. Kiểm tra cấu hình và quan sát runtime

Trước khi chạy Compose:

```bash
docker compose config
docker compose config --services
```

Kiểm tra service nào publish port:

```bash
docker compose ps
docker port <container-name>
```

Kiểm tra network membership:

```bash
docker network ls
docker network inspect <network-name>
```

Kiểm tra mount của container:

```bash
docker inspect <container-name> --format '{{json .Mounts}}'
```

Kiểm tra process user và capabilities khi cần:

```bash
docker exec <container-name> id
docker exec <container-name> sh -c 'grep CapEff /proc/1/status'
```

Tên container và network thực tế phụ thuộc Compose project name. Dùng `docker compose ps`, `docker network ls` và `docker inspect` để lấy tên đúng thay vì đoán.

Output của `docker compose config` hoặc `docker inspect` có thể chứa environment values, mount paths hoặc thông tin nhạy cảm. Chỉ chia sẻ phần đã lọc và được phép công khai.

### 10.1. Kiểm tra từ bên ngoài

Thử kết nối port từ host và một máy khác trong mạng được phép để xác nhận bind address và firewall. Việc truy cập được từ localhost không chứng minh cổng đã được mở ra LAN; ngược lại, việc cổng không truy cập được từ LAN cũng không chứng minh service không có listener nội bộ.

Kiểm tra từ đúng network bằng container chẩn đoán để xác định service nội bộ có thể kết nối đến nhau hay không. Không dùng container chẩn đoán có quyền cao hoặc mount host rộng nếu không cần.

## 11. Lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Service chỉ cần local nhưng máy khác truy cập được | Port publish không chỉ định host IP, nên bind trên mọi interface | Bind vào `127.0.0.1` hoặc interface cụ thể và kiểm tra IPv6/firewall |
| Database không publish nhưng API không kết nối được | Hai service không có network chung hoặc sai hostname/port | Kiểm tra network membership và dùng service name/alias |
| Nghĩ `expose` chặn client khác | Nhầm metadata cổng với access control | Dùng network segmentation và firewall; `expose` không phải firewall |
| Container đọc được file host ngoài dự kiến | Bind mount quá rộng hoặc mount read-write | Thu hẹp source path, dùng read-only và bỏ mount không cần |
| API sửa được config host | Config mount đang read-write | Đặt `read_only: true` hoặc `:ro` |
| Service bị xâm nhập có thể đọc dữ liệu service khác | Chia sẻ volume hoặc secret quá rộng | Cấp từng volume/secret theo service và quyền tối thiểu |
| SELinux từ chối bind mount | Label file không phù hợp với container policy | Kiểm tra context và dùng relabel phù hợp trên thư mục chuyên biệt |
| Port vẫn mở sau khi bỏ EXPOSE | Port publishing được cấu hình ở runtime/Compose | Kiểm tra `ports`, Docker inspect và listener thực tế |
| Compose service dùng host network ngoài dự kiến | `network_mode: host` được khai báo hoặc override | Kiểm tra Compose model và loại bỏ host mode nếu không cần |

## 12. Thực hành: thu hẹp cổng, network và volume

### 12.1. Tạo cấu trúc thư mục lab

```bash
mkdir -p lab/proxy lab/config lab/data
```

Đặt file cấu hình reverse proxy không chứa secret trong `lab/proxy`. Dùng dữ liệu thử nghiệm trong `lab/data`.

### 12.2. Khai báo Compose file

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend
    volumes:
      - type: bind
        source: ./lab/proxy
        target: /etc/nginx/conf.d
        read_only: true

  app:
    image: nginx:alpine
    expose:
      - "80"
    networks:
      - frontend
      - backend
    volumes:
      - app-data:/usr/share/nginx/html

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep infinity"]
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true

volumes:
  app-data:
```

### 12.3. Kiểm tra mô hình

```bash
docker compose config
docker compose up -d
docker compose ps
```

Kiểm tra proxy chỉ publish trên loopback và app không publish host port. Xem network membership của từng service và xác nhận worker chỉ tham gia backend.

### 12.4. Dọn dẹp

```bash
docker compose down
```

Lệnh này giữ named volume mặc định. Nếu muốn xóa dữ liệu lab, xác nhận đúng project và volume trước khi dùng `docker compose down -v`. Không dùng lệnh xóa volume cho dữ liệu cần giữ.

## 13. Checklist giảm bề mặt tấn công

- Chỉ publish cổng mà client thực sự cần.
- Bind vào loopback hoặc interface cụ thể khi không cần truy cập từ mọi mạng.
- Dùng firewall/ingress policy để giới hạn nguồn truy cập; xác minh rule với Docker networking.
- Không publish database, cache hoặc admin port nếu chỉ service nội bộ cần truy cập.
- Chia network theo luồng frontend, backend và data.
- Không dùng host network nếu không có yêu cầu đặc biệt.
- Không xem `EXPOSE` hoặc Compose `expose` là cơ chế bảo vệ.
- Mount đúng thư mục cần thiết; tránh mount `/`, home, SSH keys hoặc Docker socket.
- Dùng read-only mount cho config và dữ liệu chỉ đọc.
- Cấp named volume riêng cho service cần dữ liệu; tránh chia sẻ read-write rộng.
- Cấp secret theo service và dùng file/secret provider phù hợp.
- Kiểm tra UID/GID, DAC và SELinux/AppArmor khi bind mount.
- Xác minh cấu hình thực tế bằng `docker compose config`, `docker inspect`, `docker port` và `docker network inspect`.
- Định kỳ kiểm tra lại các port, network và mount sau mỗi thay đổi triển khai.

## 14. Kết luận

Giảm bề mặt tấn công của container bắt đầu bằng việc chỉ mở những cổng cần thiết, giới hạn địa chỉ host nhận kết nối, chia network theo luồng giao tiếp và cấp volume/mount theo quyền tối thiểu. Port publishing tạo đường từ host đến container; network membership quyết định service nào có thể giao tiếp; volume mount quyết định dữ liệu host hoặc dữ liệu bền vững nào được đưa vào container.

Kết hợp loopback binding, firewall, user-defined network segmentation, internal network, read-only bind mount, named volume riêng và kiểm soát secret giúp hạn chế lateral movement và truy cập dữ liệu ngoài ý muốn. Cần kiểm tra cấu hình runtime thực tế thay vì chỉ dựa vào Compose YAML, vì Docker Engine và host firewall quyết định cách các đường kết nối được triển khai trên hệ thống.
