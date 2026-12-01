# Giới hạn địa chỉ bind trên host theo phạm vi truy cập cần thiết

Trong chương **Cổng và truy cập**, khi Docker Compose đưa một ứng dụng ra ngoài container, câu hỏi quan trọng không chỉ là **“mở cổng nào?”** mà còn là **“cho phép truy cập tới cổng đó qua địa chỉ nào của máy host?”**. Một dòng `ports: ["8080:80"]` có thể khiến ứng dụng được publish trên nhiều giao diện mạng của host, dù người viết chỉ định dùng nó trên laptop để phát triển.

Biết **giới hạn địa chỉ bind trên host** giúp giảm bề mặt truy cập ngoài ý muốn: giao diện quản trị và database chỉ cần dùng trên máy cá nhân thì không nên tự xuất hiện trên mạng LAN hoặc mạng công cộng; dịch vụ thật sự phải phục vụ người dùng từ xa thì cần thiết kế địa chỉ bind, firewall, TLS và xác thực phù hợp. Bài này giải thích ý nghĩa của `127.0.0.1`, `0.0.0.0`, địa chỉ LAN và IPv6 trong `ports` của Compose, kèm lab nhiều container có **PostgreSQL, Adminer và một container kiểm tra kết nối**.

## 1. Ba nơi khác nhau: host, container và máy truy cập

Một ứng dụng trong container thường có **cổng nội bộ**; khi cần người bên ngoài container truy cập, Docker có thể **publish** cổng đó lên một địa chỉ/cổng của máy chạy Docker Engine.

Ví dụ:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

Ý nghĩa:

- `80` ở cuối là **cổng đích trong container `web`**.
- `8080` ở giữa là **cổng được publish trên host**.
- `127.0.0.1` ở đầu là **địa chỉ bind trên host**, không phải địa chỉ bind của tiến trình Nginx trong container.
- Máy host có thể truy cập `http://127.0.0.1:8080` trong điều kiện Docker port forwarding hoạt động.
- Container khác cùng Docker network thường truy cập trực tiếp bằng `web:80`, **không** qua `127.0.0.1:8080` của host.

~~~mermaid
flowchart LR
    PC["Trình duyệt trên host"]
    L["Host 127.0.0.1:8080<br/>Cổng được publish"]
    R["Máy khác trên mạng LAN"]
    subgraph N["Docker network của project"]
        W["Container web<br/>cổng 80"]
        C["Container client<br/>gọi web:80"]
    end
    PC -->|"HTTP 127.0.0.1:8080"| L
    L -->|"Chuyển tiếp tới cổng 80"| W
    C -->|"DNS service web:80"| W
    R -.->|"Không đi qua bind loopback theo cấu hình thông thường"| L
~~~

**Cốt lõi:** địa chỉ bind quyết định **đầu vào được publish trên host**, không thay đổi tên service trong Docker DNS và không tự tạo một biên an ninh tuyệt đối cho mọi cấu hình mạng.

### Hai câu hỏi cần trả lời trước khi thêm `ports`

1. **Ai cần sử dụng dịch vụ?** Chỉ ứng dụng/container khác, chỉ người dùng trên host, một nhóm máy LAN, hay người dùng bên ngoài qua reverse proxy?
2. **Họ cần đến cổng nào?** Giao tiếp container–container dùng **cổng nội bộ và tên service**; giao tiếp từ host hoặc bên ngoài thường đi qua **cổng publish** hoặc một gateway/proxy có chủ đích.

Nếu dịch vụ chỉ dành cho container cùng network, thường **không cần khai báo `ports`**.

## 2. Đọc cú pháp `ports` dạng ngắn

Compose thường dùng:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

Cách ghi tổng quát cho TCP trong ví dụ đơn giản:

~~~text
[HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

Chuỗi trên là dạng mô tả cú pháp, không phải giá trị để dán nguyên vào YAML. Những cấu hình thường gặp:

| Cú pháp `ports` | Địa chỉ/cổng host | Cổng container | Phạm vi dự kiến |
| --- | --- | --- | --- |
| `"127.0.0.1:8080:80"` | IPv4 loopback `127.0.0.1:8080` | `80/tcp` | Dùng trực tiếp trên host; không chủ ý mở qua LAN. |
| `"8080:80"` | Không khai báo host IP, dùng địa chỉ bind mặc định của Docker/bridge | `80/tcp` | Có thể nhận kết nối qua nhiều giao diện host; phải kiểm soát mạng. |
| `"0.0.0.0:8080:80"` | Tất cả địa chỉ **IPv4** của host | `80/tcp` | Có thể truy cập qua các giao diện IPv4 nếu route/firewall cho phép. |
| `"192.168.1.10:8080:80"` | Địa chỉ IPv4 host cụ thể, nếu host thực sự có IP ấy | `80/tcp` | Bind vào IP được chọn, **không tự giới hạn theo danh sách máy khách**. |
| `"127.0.0.1:5433:5432"` | Host loopback `5433` | `5432/tcp` | Ví dụ DB chỉ cần truy cập cục bộ để debug. |
| `"127.0.0.1:5353:53/udp"` | Loopback `5353/udp` | `53/udp` | Ví dụ phân biệt giao thức UDP với TCP. |

**Đặt chuỗi port trong dấu nháy.** YAML có cú pháp `:` và các kiểu số, nên viết `"8080:80"` thay vì dựa vào cách parser suy kiểu. Việc đặt cổng là **thuộc tính của một service cụ thể** trong `compose.yaml`, không phải thuộc tính mặc định cho mọi service.

### Nếu bỏ `HOST_IP` thì có nghĩa gì?

Với cấu hình Docker Engine thường gặp, `"8080:80"` khiến cổng được publish trên **mọi địa chỉ host thích hợp**, thường gồm các giao diện IPv4 và có thể cả IPv6 tùy daemon/network settings. Đây **không phải** cách viết tương đương `"127.0.0.1:8080:80"`.

Khi không cần truy cập từ máy khác, **ghi rõ `127.0.0.1`** thường an toàn hơn việc bỏ trống host IP. Ngược lại, khi muốn phục vụ máy khác, không thể chỉ đổi sang `0.0.0.0` rồi coi bảo mật đã được xử lý; cần đánh giá xác thực, firewall, TLS, network perimeter và chính sách của ứng dụng.

## 3. `127.0.0.1`, `0.0.0.0` và IP LAN khác nhau như thế nào?

### Bind vào `127.0.0.1`: chỉ có nhu cầu cục bộ

~~~yaml
ports:
  - "127.0.0.1:8080:8080"
~~~

Đây là cấu hình hợp lý cho trang quản trị dùng trên máy cá nhân. Một ứng dụng trên **chính host** gọi `http://127.0.0.1:8080`; một máy khác thường không thể kết nối trực tiếp qua địa chỉ LAN của host tới cổng đó.

Nhưng lưu ý:

- Mọi tiến trình/người dùng có thể truy cập loopback **trên cùng host**, tùy hệ điều hành và quyền, vẫn có khả năng mở dịch vụ. Loopback bind **không thay thế xác thực**.
- Docker Desktop có lớp chuyển tiếp cổng giữa host và VM; cách kiểm tra có thể khác Docker Engine thuần Linux.
- Trong các phiên bản Docker Engine cũ (trước **28.0.0**), có những trường hợp cổng publish vào localhost vẫn có thể bị máy khác trên cùng miền mạng lớp 2 truy cập. Vì thế nên cập nhật Engine và xác minh thực tế nếu tính cô lập là yêu cầu bảo mật quan trọng.
- Chính sách routing, proxy, đường hầm SSH hoặc ứng dụng khác trên host có thể mở thêm đường truy cập; khi cần an toàn cao, đánh giá **toàn bộ đường đi**, không chỉ một chuỗi port.

### Bind vào `0.0.0.0`: cho phép qua các giao diện IPv4 phù hợp

~~~yaml
ports:
  - "0.0.0.0:8080:8080"
~~~

`0.0.0.0` ở vị trí host bind biểu thị **mọi địa chỉ IPv4 của host** theo cấu hình mạng có hiệu lực. Nó không phải địa chỉ để người dùng khác gõ vào trình duyệt: người dùng từ xa phải kết nối tới **IP hoặc DNS thật của host**, ví dụ `http://192.168.1.10:8080` nếu IP ấy thuộc máy host và đường mạng cho phép.

Lưu ý bảo mật:

- Khả năng truy cập còn phụ thuộc host firewall, firewall mạng, routing, VPN, chính sách Docker và container/service thực tế.
- Trên một VM/cloud, địa chỉ có thể được NAT qua public IP hoặc load balancer: bind tất cả địa chỉ có thể khiến dịch vụ tiếp cận ngoài phạm vi dự định.
- Chỉ mở rộng địa chỉ bind khi thật sự cần, ưu tiên reverse proxy có xác thực/TLS cho giao diện web công khai.

### Bind vào IP LAN cụ thể

~~~yaml
ports:
  - "192.168.1.10:8080:8080"
~~~

Đây là **IP ví dụ**, không phải địa chỉ có sẵn trên mọi máy. Bạn phải dùng IP đang tồn tại trên host, và Docker có thể từ chối tạo mapping nếu không bind được địa chỉ/cổng đó.

Một hiểu nhầm cần tránh: bind vào một **địa chỉ IP** chưa chắc giới hạn truy cập chỉ qua **một giao diện vật lý** hay chỉ từ **một nhóm máy khách**. Trong một số cấu hình IP forwarding/routing của Docker Engine, request có thể đi vào từ một giao diện khác nhưng vẫn tới được địa chỉ host đã bind. Muốn giới hạn **ai** được kết nối, hãy dùng firewall/ACL/segmentation và xác thực phù hợp, không chỉ dựa vào host IP.

### IPv4 và IPv6 cần quyết định riêng

- `127.0.0.1` là loopback **IPv4**.
- `::1` là loopback **IPv6**.
- `0.0.0.0` là wildcard **IPv4**; `::` là wildcard **IPv6**.

Dạng ngắn có host IPv6 cần đặt địa chỉ trong ngoặc vuông, chẳng hạn `"[::1]:8080:8080"` trên hệ thống hỗ trợ bind IPv6. Khả năng publish IPv6 còn phụ thuộc Docker daemon, network, hệ điều hành và phiên bản. **Không suy luận IPv6 tự được khóa chỉ vì đã kiểm tra kết nối IPv4**, đặc biệt khi dùng cú pháp không ghi rõ host IP.

Nếu có nhu cầu IPv4-only qua loopback, khai báo `127.0.0.1` cụ thể và kiểm tra cả `localhost`/`::1` nếu máy ứng dụng sử dụng IPv6. Với hệ thống công khai, nên lập rõ chính sách cả IPv4 lẫn IPv6.

## 4. Cú pháp `ports` dạng dài: làm rõ host_ip, target và published

Compose cho phép khai báo một port dưới dạng mapping trong list:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
~~~

Các trường có ý nghĩa riêng:

| Trường | Vai trò |
| --- | --- |
| `target` | Cổng đích **trong container**, ví dụ integer `80`. |
| `published` | Cổng **trên host**, thường biểu diễn bằng string `"8080"`. |
| `host_ip` | Địa chỉ **trên host** để bind port được publish. |
| `protocol` | Giao thức `tcp` hoặc `udp` theo nhu cầu; mặc định thường là TCP. |
| `mode` | Chế độ publish có liên quan ở một số môi trường triển khai (ví dụ ingress/host trong Swarm); không phải cờ bảo mật thay cho host IP. |

Dạng dài ở trên và dạng ngắn `"127.0.0.1:8080:80"` thể hiện cùng mục đích publish một cổng TCP qua loopback của host.

**Không nhầm `host_ip` với địa chỉ mà web server bind bên trong container.** Một web server chỉ lắng nghe `127.0.0.1:80` trong **container** có thể không nhận được traffic chuyển từ interface Docker dù `host_ip` đúng. Server trong container thường cần lắng nghe `0.0.0.0:80` hoặc địa chỉ container phù hợp nếu muốn được truy cập qua mạng Docker.

### Khi nào dùng dạng dài?

Dạng ngắn tiện cho lab. Dạng dài phù hợp khi cần review bảo mật, nhiều port, nhiều giao thức hoặc muốn tách rõ `host_ip`, `target` và `published`. Khi một service có cổng quản trị và cổng ứng dụng, việc nhìn rõ các trường giúp tránh vô tình public cổng quản trị.

~~~yaml
services:
  app:
    image: example/app:1.0
    ports:
      - target: 8080
        published: "8080"
        host_ip: "0.0.0.0"
        protocol: tcp
      - target: 9090
        published: "9090"
        host_ip: "127.0.0.1"
        protocol: tcp
~~~

Đây là ví dụ **cú pháp**, giả định image thật có tiến trình lắng nghe trên cả hai cổng. Cổng ứng dụng `8080` phục vụ bên ngoài, cổng quản trị/metrics `9090` chỉ publish qua loopback. Trong hệ thống thật, không dựa vào phân tách cổng mà bỏ qua auth/TLS khi cần.

## 5. Không phải service nào cũng nên có `ports`

Trong một stack nhiều container, có thể phân loại theo **nhu cầu truy cập thực sự**:

| Loại service | Ai cần truy cập? | Cách cấu hình thường phù hợp |
| --- | --- | --- |
| Database PostgreSQL | API, worker trong Compose network | **Không publish** `5432` ra host nếu không cần. |
| Redis/cache | Chỉ các service backend | Không khai báo `ports`; dùng hostname service và cổng nội bộ. |
| Adminer, pgAdmin, trang quản trị dev | Developer trên host | `"127.0.0.1:8080:8080"` hoặc SSH tunnel. |
| API phục vụ frontend cùng Docker network | Frontend nội bộ | Không nhất thiết có `ports`; frontend dùng `api:8000`. |
| API cần kiểm thử bằng browser/curl từ host | Developer trên host | Publish qua `127.0.0.1`. |
| Reverse proxy/web thật sự phục vụ từ mạng khác | Người dùng có quyền | Publish theo địa chỉ mong muốn, kiểm soát firewall/TLS/auth. |
| Metrics/diagnostic endpoint | Agent monitoring được cấp quyền | Ưu tiên network nội bộ hoặc loopback/tunnel, tránh publish rộng. |

### `expose` không phải publish

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

`expose` mô tả cổng dành cho giao tiếp nội bộ; nó **không** mở cổng ra host. Các container cùng user-defined network thường vẫn có thể kết nối tới cổng đang lắng nghe **ngay cả khi không có `expose`**. Tương tự, `EXPOSE 8000` trong Dockerfile chỉ là metadata; không tự biến thành host port.

**Quy tắc ưu tiên:** nếu container A cần gọi container B, dùng **tên service B và cổng nội bộ**; đừng publish B chỉ vì A không kết nối được qua `localhost`. Hãy sửa hostname, network hoặc địa chỉ listen của ứng dụng trước.

## 6. Lab thực hành: Adminer chỉ trên loopback, PostgreSQL không publish

Ta dựng stack ba service:

- `db`: PostgreSQL trên network nội bộ, password lấy từ secret file, dùng named volume giữ dữ liệu; healthcheck giúp kiểm tra DB sẵn sàng.
- `adminer`: web quản trị DB, publish cổng **chỉ qua loopback host**; truy cập PostgreSQL bằng hostname `db` trên Docker network.
- `probe`: container curl chạy **theo yêu cầu**, để chứng minh container cùng network truy cập Adminer bằng `adminer:8080` mà **không cần đi qua host port**.

Đây là lab dành cho máy phát triển riêng. Không dùng cấu hình như một hệ thống production hoặc mở Adminer ra mạng ngoài khi chưa có các lớp bảo vệ phù hợp.

### 6.1. Cấu trúc thư mục

~~~text
bind-scope-lab/
├── compose.yaml
├── .env
└── secrets/
    └── db_password.txt
~~~

Cần Docker Engine/Docker Desktop và Docker Compose CLI v2. Tạo `secrets/db_password.txt` chứa **một mật khẩu mạnh trên một dòng**. Không commit file này vào Git; thêm thư mục `secrets/` vào `.gitignore`, quản lý quyền truy cập file và không in mật khẩu trong log.

`.env`:

~~~dotenv
ADMINER_PORT=8080
~~~

Đây là nguồn **nội suy Compose**, không tự đưa `ADMINER_PORT` vào container. Nếu cổng `8080` đã được sử dụng trên host, có thể thay bằng `8081` rồi áp dụng lại cấu hình.

### 6.2. `compose.yaml` hoàn chỉnh

~~~yaml
name: bind-scope-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "demo"
      POSTGRES_DB: "demo_db"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: "db"
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

  probe:
    image: curlimages/curl:8.11.1
    profiles:
      - tools
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Giải thích từng lựa chọn liên quan truy cập:**

| Cấu hình | Kết quả mong muốn |
| --- | --- |
| `db` không có `ports` | Không tạo host port mapping `5432` cho DB; Adminer vẫn dùng `db:5432` trên backend. |
| `adminer.ports: "127.0.0.1:8080:8080"` sau nội suy | Trình duyệt trên host truy cập Adminer qua loopback `8080`. |
| `adminer.networks: [backend]` | Adminer tìm được `db` bằng Docker DNS. |
| `ADMINER_DEFAULT_SERVER: "db"` | Tên server mặc định trong giao diện Adminer; không phải URL của host. |
| `depends_on.db.condition: service_healthy` | Compose chờ DB healthy khi khởi động Adminer theo mô hình phụ thuộc. |
| `probe.profiles: [tools]` | Không cần giữ container probe chạy liên tục; có thể gọi `docker compose run --rm probe ...` theo nhu cầu. |
| `db_data` | Lưu dữ liệu PostgreSQL ngoài writable layer của container. |
| `POSTGRES_PASSWORD_FILE` + `db_password` secret | DB đọc mật khẩu từ file được cấp vào container, không viết giá trị mật khẩu vào YAML. |

`$$POSTGRES_USER` và `$$POSTGRES_DB` trong healthcheck trì hoãn dấu `$` để shell **bên trong container DB** mở rộng biến khi chạy. Đó là vấn đề nội suy, không phải cách chọn địa chỉ bind.

### 6.3. Đọc cấu hình trước khi chạy

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

Trong đầu ra `config`, tìm `services.adminer.ports`. Compose có thể chuẩn hóa cú pháp ngắn thành dạng dài, ví dụ với ý nghĩa:

~~~yaml
ports:
  - target: 8080
    published: "8080"
    host_ip: 127.0.0.1
    protocol: tcp
~~~

Đồng thời xác nhận **`db` không có `ports`**. `docker compose config` chỉ phân tích/nội suy mô hình; chưa mở cổng và chưa tạo container. Đừng dùng nó làm bằng chứng rằng firewall hoặc network đang cho phép/từ chối kết nối thực tế.

### 6.4. Khởi động hai service chính

~~~bash
docker compose up -d --wait db adminer
docker compose ps -a
docker compose port adminer 8080
~~~

`up -d --wait` tạo/khởi động các service và đợi running/healthy theo khả năng healthcheck. Nếu Compose CLI không hỗ trợ `--wait`, dùng `docker compose up -d db adminer` rồi theo dõi `ps` và `logs`. Khi image chưa có sẵn, Engine có thể cần tải từ registry.

`docker compose port adminer 8080` sẽ cho thấy host endpoint thực tế, ví dụ `127.0.0.1:8080`. Chỉ số `8080` cuối của lệnh là **cổng của container**, không phải cổng published. Nếu `ADMINER_PORT=8081` thì lệnh vẫn dùng `adminer 8080` nhưng kết quả published sẽ là `127.0.0.1:8081`.

### 6.5. Kiểm tra từ host: loopback hoạt động

Trên máy đang chạy Docker Engine/Docker Desktop với port forwarding phù hợp:

~~~bash
curl -I http://127.0.0.1:8080/
docker compose ps
docker compose logs --tail=40 adminer
~~~

Nếu `ADMINER_PORT` khác `8080`, dùng cổng được trả bởi `docker compose port adminer 8080`. Với Adminer, lệnh HTTP HEAD có thể trả 200 hoặc mã chuyển hướng hợp lệ; quan trọng là nhận được **HTTP response từ ứng dụng**, không phải lỗi connect timeout/refused.

Mở **http://127.0.0.1:8080** trong trình duyệt. Trong Adminer, chọn PostgreSQL, server `db`, user `demo`, database `demo_db` và mật khẩu trong file secret. Không chia sẻ mật khẩu hoặc ảnh chụp màn hình chứa thông tin nhạy cảm.

**Vì sao dùng `127.0.0.1` thay vì `0.0.0.0` trong trình duyệt?** `0.0.0.0` là **địa chỉ wildcard để bind**, không phải endpoint dành cho máy khách. Hãy dùng địa chỉ thực có thể đến được từ nơi chạy trình duyệt.

### 6.6. Kiểm tra từ container: dùng tên service, không dùng cổng host

Service `probe` chỉ bật khi chạy tường minh:

~~~bash
docker compose run --rm probe -I http://adminer:8080/
~~~

Lệnh tạo một container probe tạm thời trên network `backend` và dùng chương trình curl từ image để gọi **`adminer:8080`**. Đầu ra thường là HTTP headers từ Adminer. Đây là **container–container traffic**: không cần đi qua `127.0.0.1:8080` của host.

So sánh với phép thử cố tình sai:

~~~bash
docker compose run --rm probe --max-time 3 -v http://127.0.0.1:8080/
~~~

Lệnh này dự kiến thất bại vì `127.0.0.1` của **probe container** không phải loopback của host và không phải Adminer. Thất bại là kết quả mong đợi của bài học.

**Nếu test curl bị ảnh hưởng proxy môi trường**, có thể thêm tham số `--noproxy '*'` trước URL. Không nên kết luận “bind không an toàn” chỉ từ một kết quả curl bị chuyển qua proxy.

### 6.7. PostgreSQL không cần publish port để Adminer sử dụng

Kiểm tra:

~~~bash
docker compose exec db pg_isready -U demo -d demo_db
docker compose ps -a
docker compose logs --tail=50 db
~~~

`pg_isready` chạy trong container DB; việc không có `ports: ["5432:5432"]` **không ảnh hưởng** kết nối từ Adminer cùng network backend. Adminer sử dụng hostname `db` và cổng PostgreSQL nội bộ `5432`.

Để xác minh DB không publish cổng, đọc cột `PORTS` của `docker compose ps` và `docker compose config`. Có thể thấy thông tin cổng nội bộ được image expose hoặc network metadata, nhưng **không có host port mapping** cho DB. Đừng nhầm trạng thái “container có cổng nội bộ 5432” với “host đã mở 5432”.

## 7. Thử mở rộng bind để thấy khác biệt — rồi hoàn nguyên

Thí nghiệm này **không bắt buộc** và chỉ nên thực hiện trên môi trường lab/tài nguyên đáng tin cậy. Nếu đang dùng máy công ty hoặc kết nối mạng công cộng, không publish giao diện quản trị ra LAN mà chưa được phép và kiểm soát truy cập.

Ban đầu:

~~~yaml
ports:
  - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
~~~

Nếu thay bằng:

~~~yaml
ports:
  - "0.0.0.0:${ADMINER_PORT:-8080}:8080"
~~~

rồi chạy `docker compose up -d adminer`, Compose sẽ áp dụng mapping mới, thường bằng cách tạo lại container Adminer. Một máy khác trong **mạng được phép và có route tới host** *có thể* truy cập bằng IP thật của host, ví dụ `http://192.168.1.10:8080`. Đây là **khả năng có điều kiện**, không phải cam kết rằng LAN sẽ kết nối được: còn phụ thuộc host firewall, Docker/network mode, VM/desktop forwarding và policy của mạng.

Trước khi thử, xác định địa chỉ IP thực của host theo cách phù hợp với hệ điều hành. Đừng dùng IP `192.168.1.10` nếu nó không thuộc máy của bạn. Không thực hiện thí nghiệm trên dịch vụ chứa dữ liệu thật hoặc endpoint quản trị không được bảo vệ.

Sau khi quan sát, **hoàn nguyên ngay**:

~~~yaml
ports:
  - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
~~~

Áp dụng lại:

~~~bash
docker compose up -d adminer
docker compose port adminer 8080
~~~

**Quan trọng:** `docker compose restart adminer` chỉ restart container cũ; thay đổi `ports`/`host_ip` là thay đổi cấu hình khi tạo container, nên cần `up` để Compose có thể **tạo lại container**. `docker compose config` cho biết trạng thái mong muốn, còn `ps`/`port`/`inspect` mới giúp quan sát trạng thái runtime.

## 8. Phân biệt host bind với địa chỉ lắng nghe trong container

Giả sử server bên trong container có thể bind hai cách:

~~~bash
python -m http.server 8000 --bind 127.0.0.1
~~~

hoặc:

~~~bash
python -m http.server 8000 --bind 0.0.0.0
~~~

Lệnh đầu chỉ lắng nghe loopback **của container**. Lệnh thứ hai lắng nghe các giao diện IPv4 của container. Với cùng Compose mapping:

~~~yaml
ports:
  - "127.0.0.1:8080:8000"
~~~

host có khả năng truy cập ứng dụng qua cổng publish khi tiến trình lắng nghe trên interface container mà Docker đưa lưu lượng đến, thường là `0.0.0.0:8000`. Nếu server chỉ bind `127.0.0.1:8000` **bên trong container**, kết nối tới IP mạng Docker của container có thể bị refused mặc dù `docker compose ps` cho thấy mapping host port tồn tại.

| Nơi đặt bind | `127.0.0.1` nghĩa là gì? | Ví dụ |
| --- | --- | --- |
| Compose `ports` → `host_ip` | Loopback **của host** | Chỉ publish Adminer qua `127.0.0.1:8080` host. |
| Lệnh server trong container | Loopback **của container** | Python chỉ nhận kết nối từ chính container khi bind `127.0.0.1:8000`. |
| Máy khách trên host | Loopback của **máy khách là host** | `curl http://127.0.0.1:8080`. |
| Máy khách trong container khác | Loopback **của container máy khách** | Không dùng `localhost` để gọi Adminer; dùng `adminer:8080`. |

**Thực tế cần cả hai cấu hình đúng:** server trong container lắng nghe trên địa chỉ phù hợp; Compose publish đúng host IP/cổng; mạng và firewall cho phép các luồng được chủ ý thiết kế. Đổi một trong hai lớp không tự sửa mọi lỗi kết nối.

## 9. Kiểm tra chính xác host IP, host port và network

Khi vận hành nhiều project Compose, không nên chỉ nhìn dòng YAML rồi giả định Docker Engine đã áp dụng thay đổi. Một quy trình kiểm chứng phù hợp:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose port adminer 8080
docker compose logs --tail=50 adminer
docker network ls --filter "label=com.docker.compose.project=bind-scope-lab"
~~~

`docker compose port adminer 8080` là cách ngắn gọn xem endpoint host thực của một cổng được publish. Trong `docker compose ps`, đọc cột `PORTS` để phân biệt container port và host port.

Nếu cần inspect cấp Docker Engine, trước tiên lấy ID:

~~~bash
docker compose ps -q adminer
~~~

Sau đó dùng ID thật được in ra:

~~~bash
docker container inspect <CONTAINER_ID>
~~~

Trong JSON inspect, tìm:

- `HostConfig.PortBindings`: ánh xạ `HostIp` và `HostPort` mà container được yêu cầu publish.
- `NetworkSettings.Ports`: thông tin port mapping theo trạng thái container.
- `Config.ExposedPorts`: các cổng khai báo cho container, **không đồng nghĩa** mọi cổng ấy được publish.
- `NetworkSettings.Networks`: các network mà container tham gia.
- `Config.Labels`: nhận diện project/service Compose nếu cần khoanh đúng đối tượng.

`<CONTAINER_ID>` là chỗ giữ chỗ, không phải lệnh shell đầy đủ: thay bằng ID thực nhận từ `docker compose ps -q adminer`. Không nên đoán tên container nếu có `container_name` hoặc project name đã được override.

### Kiểm tra từ nơi truy cập thật sự

Một endpoint có thể chạy được từ host nhưng không chạy được từ laptop/điện thoại khác. Điều đó có thể **đúng theo yêu cầu** nếu chỉ bind `127.0.0.1`.

Khi có nhu cầu LAN thật và đã được phép, hãy kiểm tra từ một **máy khách ở mạng mục tiêu** bằng IP/DNS thật của host, đồng thời đánh giá firewall. Không kết luận an toàn chỉ vì một máy thử không kết nối được; cấu hình IPv6, routing khác hoặc ingress proxy có thể tạo đường đi khác.

## 10. Nguyên tắc bảo mật khi chọn phạm vi bind

**Giới hạn bind IP chỉ là một lớp trong thiết kế truy cập**. Đối với API hoặc giao diện quản trị, cần kết hợp:

1. **Thu hẹp nơi publish:** nếu chỉ dùng trên host, chọn `127.0.0.1`; nếu chỉ dùng giữa container, **không publish**.
2. **Phân đoạn network:** database/cache ở network backend riêng, không mặc định cho mọi service tham gia.
3. **Dùng xác thực và phân quyền:** trang Adminer, API nội bộ và công cụ quản trị không nên dựa hoàn toàn vào việc “khó truy cập từ ngoài”.
4. **Dùng TLS/reverse proxy khi có lưu lượng ngoài host:** không đưa thông tin đăng nhập qua HTTP công khai.
5. **Kiểm tra firewall và chính sách Docker:** Docker Engine có thể tạo NAT/forwarding rules, và một số cấu hình firewall của host không chặn Docker-published ports như người vận hành dự đoán. Dùng cơ chế firewall được Docker/nền tảng hỗ trợ và thử từ phía máy khách thật.
6. **Theo dõi IPv6, VM và remote Engine:** một port bind nhìn cục bộ trên một máy có thể khác khi daemon ở nơi khác hoặc có lớp forwarding.
7. **Giữ secret và dữ liệu tách khỏi port:** file secret, environment, named volume đều cần bảo vệ riêng; bind loopback không làm chúng tự an toàn.
8. **Xác nhận sau thay đổi:** dùng `config`, `ps`, `port`, `inspect` và kiểm tra kết nối phù hợp trước khi công bố endpoint.

### Truy cập Adminer từ xa mà không mở rộng `ports`?

Trong môi trường cần xem database ở máy chủ từ xa, một lựa chọn là **SSH port forwarding** tới loopback của host chạy Adminer, thay vì publish Adminer trên tất cả giao diện.

Ví dụ ý tưởng, khi có quyền SSH đến server và Adminer chỉ bind `127.0.0.1:8080` trên server:

~~~bash
ssh -L 18080:127.0.0.1:8080 user@server.example.com
~~~

Sau khi thiết lập tunnel, mở `http://127.0.0.1:18080` trên máy khách. `server.example.com` và `user` là giá trị minh họa, phải thay bằng địa chỉ/tài khoản được cấp phép. Cần chính sách SSH phù hợp; tunnel không thay thế việc bảo vệ Adminer hoặc quyền truy cập DB. Với Docker Engine đặt từ xa, hãy phân biệt tunnel tới server với Docker context đang điều khiển daemon nào.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Host truy cập `127.0.0.1:8080` được nhưng máy LAN không được | Đã bind loopback — có thể **đúng mục đích** | Xác nhận phạm vi truy cập cần thiết trước khi đổi cấu hình. |
| Service bị mở ra LAN dù chỉ định phát triển local | Dùng `"8080:8080"` hoặc `"0.0.0.0:8080:8080"` | Chỉ định `127.0.0.1` rõ ràng; xác minh IPv4/IPv6. |
| `docker compose up` báo port already allocated | Cổng host đã bị tiến trình/container khác chiếm trên địa chỉ/giao thức liên quan | Đổi `ADMINER_PORT`, kiểm tra container/process sử dụng cổng và mapping thực. |
| Đã sửa `ports` nhưng `ps` vẫn báo host IP/cổng cũ | Chỉ gọi `restart` hoặc container chưa được tạo lại | Chạy `docker compose up -d adminer` rồi xem `port`/`inspect`. |
| Trình duyệt mở `0.0.0.0:8080` gây khó hiểu | Dùng địa chỉ wildcard như endpoint máy khách | Dùng `127.0.0.1` trên host hoặc IP/DNS host thật ở máy khác. |
| Container cùng network không gọi được `localhost:8080` | `localhost` là container đang gọi | Dùng `adminer:8080` thay cho địa chỉ publish host. |
| Host port đã publish nhưng request bị refused/timeout | Server trong container chỉ bind loopback, chưa chạy hoặc sai container port | Xem log, listen address và `docker compose ps`. |
| `db:5432` hoạt động từ Adminer nhưng host không mở được `5432` | DB không publish ra host — đúng thiết kế nội bộ | Không cần thêm `ports` nếu không có yêu cầu truy cập từ host. |
| Bind IP LAN cụ thể bị lỗi | IP ấy không thuộc host hoặc không bind được | Xác minh IP host thật, giao diện và cấu hình Docker daemon. |
| Chỉ hạn chế host_ip nhưng khách qua route khác vẫn tới được | Routing/forwarding cho phép đi đến IP đã bind | Dùng firewall/ACL thực sự, không coi IP bind là client allowlist. |
| IPv4 bị giới hạn nhưng endpoint vẫn thấy qua IPv6 | IPv6 publish/daemon/gateway khác dự kiến | Kiểm tra cả hai họ địa chỉ và cấu hình network. |
| Kết nối chạy trên Docker Desktop nhưng không giống Linux server | Khác biệt VM forwarding, rootless/daemon/network settings | Kiểm tra trên nền tảng triển khai thật; không suy từ kết quả một host. |
| DB healthy nhưng không đăng nhập được | Sai credential hoặc database, không phải port bind | Kiểm tra service DNS, secret, log và dữ liệu trong named volume. |

**Quy trình gỡ lỗi theo lớp:** kiểm tra cấu hình sau nội suy → xác nhận container/host port thực → xác nhận tiến trình bên trong lắng nghe → kiểm tra DNS/network container → thử từ đúng máy khách → kiểm tra firewall/TLS/auth. Không mở rộng `0.0.0.0` một cách máy móc để “sửa” mọi lỗi kết nối.

## 12. Bài tập thực hành

**Bài 1 — Dự đoán phạm vi.** Với bốn cấu hình `"127.0.0.1:8080:80"`, `"8080:80"`, `"0.0.0.0:8080:80"` và `"192.168.1.10:8080:80"`, chỉ ra host IP, host port, container port và khả năng truy cập từ host/LAN. Giải thích vì sao IP LAN không phải danh sách máy khách được phép.

**Bài 2 — Chuyển cú pháp.** Viết lại `"127.0.0.1:8080:8080"` sang dạng dài gồm `target`, `published`, `host_ip` và `protocol`. Giải thích kiểu YAML của từng giá trị và vì sao cần quote string port mapping.

**Bài 3 — Giới hạn Adminer.** Dựng lab ở mục 6, chạy `docker compose config`, `up -d --wait db adminer`, `docker compose port adminer 8080` và `curl -I http://127.0.0.1:8080/`. Đối chiếu host IP/cổng dự kiến với cổng thực.

**Bài 4 — Không publish PostgreSQL.** Xác nhận service `db` không có host port mapping `5432` nhưng đăng nhập được từ Adminer qua `db:5432`. Giải thích vì sao không cần khai báo `ports` trên DB.

**Bài 5 — Từ container tới container.** Chạy `docker compose run --rm probe -I http://adminer:8080/` rồi thử `http://127.0.0.1:8080/` từ probe. Vì sao chỉ URL đầu phù hợp? Vẽ đường đi của request.

**Bài 6 — Thay cổng host.** Đổi `ADMINER_PORT=8081` trong `.env`. Chạy `docker compose config` rồi thử `docker compose restart adminer`. Sau đó chạy `up -d adminer`. Cách nào áp dụng mapping mới và cổng container thay đổi hay không?

**Bài 7 — Đánh giá nhu cầu LAN.** Một đồng đội đề nghị đổi Adminer sang `0.0.0.0:8080:8080` để truy cập từ máy khác. Hãy đưa ra các câu hỏi đánh giá: có thực sự cần không, endpoint có auth/TLS không, mạng và firewall ra sao, có thể dùng SSH tunnel hay không? Nêu lý do không mặc định chấp nhận yêu cầu.

**Bài 8 — Phân biệt hai bind.** Một web server trong container chỉ nghe `127.0.0.1:8000`; Compose publish `127.0.0.1:8080:8000`. Vì sao vẫn có thể bị refused từ host? Cần sửa chỗ nào của tiến trình web bên trong container?

**Bài 9 — IP LAN và IPv6.** Giải thích vì sao `192.168.1.10` chỉ là ví dụ, không thể dùng khi host không có IP này. Nếu chỉ test IPv4, bạn còn cần kiểm tra gì về IPv6, Docker Desktop/remote Engine và routing?

**Bài 10 — Giữ dữ liệu và bảo mật.** Chạy `docker compose down` rồi `up` lại. Tại sao named volume PostgreSQL vẫn còn? `down --volumes` có rủi ro gì? Secret file có bị `docker compose push` hoặc `down` tự xóa hay không?

**Tiêu chí đạt:** bạn biết chọn địa chỉ host bind theo phạm vi người dùng thật sự, viết đúng `ports` ngắn/dài, phân biệt host port với cổng container và địa chỉ listen của ứng dụng, chủ động giữ database/cache nội bộ không publish, xác minh bằng `config`/`ps`/`port`/`inspect`, và không coi loopback binding là lớp bảo vệ duy nhất.

## Ghi nhớ

**`ports` không chỉ quyết định cổng, mà còn quyết định địa chỉ trên host được dùng để publish dịch vụ.** Với nhu cầu chỉ truy cập từ host, hãy ưu tiên bind rõ `127.0.0.1`; với nhu cầu chỉ giữa các container, thường **không cần publish port**; với dịch vụ phải phục vụ qua mạng khác, chọn địa chỉ bind phù hợp và bổ sung firewall, TLS, xác thực cùng giám sát. `0.0.0.0` và việc bỏ host IP có thể mở phạm vi rộng hơn dự kiến. Luôn phân biệt **host bind** với **địa chỉ listen trong container**, **cổng host** với **cổng nội bộ**, và xác nhận bằng lệnh Docker Compose lẫn kiểm tra từ đúng nơi truy cập.
