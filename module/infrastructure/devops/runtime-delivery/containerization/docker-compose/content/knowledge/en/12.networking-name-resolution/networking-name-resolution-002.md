# Sử dụng tên service để truy cập thay cho địa chỉ IP thay đổi

Trong Docker Compose, một ứng dụng nhiều container thường có các thành phần như `frontend`, `api`, `db` và `worker`. Một cách kết nối dễ sai là lấy địa chỉ IP của container database, ví dụ `172.20.0.3`, rồi ghi thẳng vào biến `DATABASE_HOST` của API. Cách đó có thể hoạt động hôm nay nhưng không bền vững: **khi Compose tạo lại container, địa chỉ IP của nó có thể thay đổi**.

Cách được khuyến nghị trong đa số stack Docker Compose là **kết nối bằng tên service trên một network mà hai container cùng tham gia**. Chẳng hạn API gọi PostgreSQL qua hostname `db` và cổng nội bộ `5432`, thay vì cố định IP container. Docker cung cấp cơ chế phân giải tên tương ứng trong các network do Docker quản lý, giúp ứng dụng không phụ thuộc vào địa chỉ IP cụ thể tại một thời điểm.

Bài học thuộc chương **Mạng và phân giải tên** của module **DEVOPS_DOCKER_COMPOSE**. Nội dung tập trung vào cách service discovery hoạt động, phân biệt DNS nội bộ và cổng công bố ra host, nhận diện tác động khi recreate container, thiết kế network, kiểm tra bằng một stack có thể chạy và xử lý lỗi kết nối. Những kiến thức này hỗ trợ dựng môi trường phát triển/kiểm thử tích hợp có thể tái tạo, cùng với volume, biến môi trường, healthcheck, dependency và secrets.

## 1. Sau bài học bạn làm được gì?

Bạn sẽ có thể:

1. Giải thích sự khác nhau giữa **tên service**, **tên container**, **IP container** và **địa chỉ trên máy host**.
2. Dùng hostname là **tên service** để gọi service khác qua mạng Compose chung.
3. Chọn **cổng bên trong container** thay vì nhầm với cổng được publish trên host.
4. Hiểu vì sao tạo lại container có thể đổi IP và vì sao client cần **kết nối lại, phân giải tên lại** khi mất kết nối.
5. Biết khi nào hai service **không thể** tìm nhau bằng tên do nằm trên network khác nhau.
6. Phân biệt DNS, khả năng kết nối TCP và trạng thái **healthy/readiness** khi chẩn đoán lỗi.
7. Chạy ví dụ Nginx + Python client, quan sát DNS và HTTP trước/sau khi recreate.

**Điều kiện thực hành:** đã cài Docker Engine/Docker Desktop và Docker Compose plugin, daemon đang chạy, có thể tải `nginx:stable-alpine` và `python:3.12-alpine` nếu image chưa được lưu trong máy. Các ví dụ dùng cú pháp `docker compose` (Compose plugin hiện đại).

## 2. Một service có tên ổn định, container có IP động

Xét một service trong `compose.yaml`:

```yaml
services:
  db:
    image: postgres:16-alpine
```

Ở đây, `db` là **tên service do người viết cấu hình**. Compose quản lý một hoặc nhiều container thuộc service đó. Khi container được tạo, Docker gắn nó vào network và cấp địa chỉ IP tùy theo cấu hình mạng.

Địa chỉ IP là thuộc tính của **điểm kết nối container tới network tại thời điểm hiện tại**, không phải một hợp đồng cố định mà ứng dụng nên lưu lâu dài. Khi container được tạo lại do thay image, thay cấu hình hoặc chủ động `--force-recreate`:

- Container cũ có thể bị dừng, tháo khỏi network và bị xóa.
- Một container mới tham gia network, có thể nhận **IP khác**.
- Tên service `db` vẫn được Compose/Docker dùng làm điểm phân giải tên trên network thích hợp.
- Các kết nối TCP đang mở tới container cũ có thể mất; ứng dụng cần cơ chế reconnect/retry.

**Lưu ý:** “IP có thể thay đổi” **không có nghĩa mọi lần recreate chắc chắn đổi IP**. Docker có thể cấp lại cùng IP tùy trạng thái cấp phát. Vì vậy, một lần quan sát IP không đổi **không bác bỏ** nguyên tắc tránh hard-code IP.

### 2.1. Bốn loại định danh cần phân biệt

| Loại | Ví dụ | Có nên dùng để service khác kết nối? |
| --- | --- | --- |
| **Tên service** | `db`, `api`, `web` | **Có**, khi hai service ở trên network chung và tên không mơ hồ |
| **Tên container** | Ví dụ `shop-db-1` | Không nên làm hợp đồng kết nối ứng dụng; phụ thuộc project/scale và cách Compose tạo tên |
| **IP container** | `172.20.0.3` | Không nên hard-code vì thay đổi theo vòng đời/network |
| **IP hoặc DNS của máy host** | `localhost:8080` trên host | Dùng khi client **ở ngoài Docker network** và service có cổng được publish phù hợp |

Tên service là định danh **logic**: ta vẫn gọi `db` dù instance cụ thể đã thay đổi. Tên container, ID container và IP là các chi tiết triển khai có thể thay đổi khi tái tạo hoặc scale.

## 3. Docker Compose phân giải tên service như thế nào?

Mặc định, khi chạy một project Compose có các service không khai báo network riêng, Compose sẽ thiết lập một **network mặc định riêng cho project** và kết nối các service của project vào đó. Trên network này, Docker cung cấp phân giải DNS cho tên service.

Ví dụ:

```yaml
name: store-demo

services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db

  db:
    image: postgres:16-alpine
```

Đây là ví dụ **cấu trúc để minh họa DNS**, chưa phải stack có thể chạy thật vì image `example/api:1.0` là tên giả định và PostgreSQL cần cấu hình khởi tạo phù hợp.

Với hai service cùng ở network mặc định:

1. Tiến trình trong container `api` yêu cầu phân giải hostname `db`.
2. Cơ chế DNS của Docker trên network trả về địa chỉ/địa chỉ các endpoint phù hợp của service `db`.
3. Client kết nối tới **IP hiện tại** trên **cổng container** mà database đang lắng nghe, chẳng hạn `5432`.
4. Khi `db` được tạo lại và IP thay đổi, lần phân giải tên sau có thể trả về endpoint mới.

Có thể hình dung:

```mermaid
flowchart LR
    A["api container"] -->|"tra cứu DNS: db"| D["Docker DNS trên network Compose"]
    D -->|"IP hiện tại của db"| A
    A -->|"TCP db:5432"| B["db container"]
    B -.->|"recreate: IP có thể đổi"| N["db container mới"]
    D -.->|"cập nhật endpoint"| N
```

**Điều kiện then chốt:** service cần **chia sẻ ít nhất một network** với phía gọi. Tên `db` không trở thành DNS công cộng trên Internet và không mặc nhiên truy cập được từ terminal của máy host.

### 3.1. Phạm vi của tên service

Docker DNS có tính chất **theo network**. Điều này dẫn tới các kết luận quan trọng:

- Hai service cùng project và cùng network mặc định thường có thể tìm nhau bằng tên service.
- Hai service cùng project nhưng được chỉ định vào **hai network không giao nhau** sẽ không có kết nối DNS/service discovery trực tiếp qua các network đó.
- Hai project Compose khác nhau thường có **network mặc định tách biệt**; service `db` của project A không tự xuất hiện trong network của project B.
- Nếu chủ động kết nối nhiều project vào cùng **external network**, tên/alias có thể được nhìn thấy qua network chung; khi đó cần tránh trùng tên và kiểm soát quyền truy cập.

Với các network bridge do Docker quản lý, Docker thường có DNS nhúng phục vụ name resolution. Bạn có thể bắt gặp địa chỉ resolver như `127.0.0.11` trong container, nhưng **không nên hard-code địa chỉ này** vào ứng dụng: chi tiết triển khai và môi trường Docker có thể khác nhau.

## 4. Kết nối bằng tên service và cổng container, không phải host port

Một lỗi rất phổ biến là nhầm ba dạng sau:

```text
http://localhost:8080    ← một client đang chạy trên máy host
http://web:80            ← một container khác cùng network Compose
http://172.20.0.3:80     ← IP container hiện tại, không nên cố định
```

Giả sử Nginx được khai báo:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Dòng `ports` có dạng `HOST_IP:HOST_PORT:CONTAINER_PORT`:

| Thành phần | Ý nghĩa |
| --- | --- |
| `127.0.0.1` | Chỉ publish trên interface loopback của **Docker host** trong cấu hình ví dụ |
| `8080` | Cổng mà client **trên host** dùng để vào Nginx |
| `80` | Cổng mà Nginx **trong container** lắng nghe |

Vì vậy:

- Từ **máy host**, mở `http://localhost:8080`.
- Từ **container `client` cùng network**, gọi `http://web:80/` (hoặc `http://web/` vì HTTP mặc định cổng 80).
- Từ **bên trong chính container `web`**, `http://127.0.0.1:80/` có thể gọi tiến trình Nginx của container đó.

Đừng gọi `http://localhost:8080` từ container `client` rồi mong đến được `web`. **`localhost` trong container là loopback của chính container đó**, không phải loopback của service khác hoặc mặc định là máy host.

### 4.1. Có cần `ports` để hai container gọi nhau?

**Không.** Nếu `web` lắng nghe cổng `80` trên interface phù hợp và `client` ở cùng network, `client` có thể gọi `http://web:80/` **ngay cả khi `web` không khai báo `ports`**.

`ports` dùng để **publish cổng từ container ra ngoài Docker network**, ví dụ cho trình duyệt trên host hoặc công cụ kiểm thử chạy ngoài stack. Nó không tạo tên service, không bắt buộc cho traffic nội bộ và không thay thế việc hai service phải ở network chung.

`expose:` cũng không phải là điều kiện để service khác truy cập một cổng đang được ứng dụng lắng nghe trên cùng network. Nó dùng để mô tả các cổng được cung cấp ở mức cấu hình; điều quan trọng thực tế là **tiến trình lắng nghe đúng cổng, đúng interface và kết nối mạng cho phép**.

### 4.2. Nếu ứng dụng chỉ bind vào 127.0.0.1 trong container?

Giả sử API có cổng `3000` nhưng server chỉ chạy:

```text
Listening on 127.0.0.1:3000
```

Một container khác gọi `http://api:3000` có thể bị `connection refused` dù DNS của `api` phân giải đúng. Nguyên nhân là tiến trình API chỉ lắng nghe trên **loopback của container API**, không lắng nghe trên endpoint mạng mà container khác truy cập.

Trong môi trường container, web server thường cần bind `0.0.0.0` (hoặc địa chỉ interface phù hợp), ví dụ:

```text
Listening on 0.0.0.0:3000
```

**Chỉ bind `0.0.0.0` không tự publish cổng ra host.** Việc client ngoài Docker network truy cập được hay không còn phụ thuộc `ports`, chính sách network và firewall. Việc phục vụ traffic cũng cần cơ chế xác thực/phân quyền khi thích hợp; DNS service name không phải lớp bảo mật.

## 5. Bài thực hành: Nginx và Python client truy cập bằng `web`

Bài thực hành sử dụng **hai service**, một Nginx phục vụ HTTP và một Python client kiểm tra DNS/HTTP. Client không cần biết IP cụ thể của Nginx; ta sẽ thử trước và sau khi tạo lại container web.

### 5.1. Tạo tệp Compose

Tạo thư mục `compose-dns-lab`, rồi tạo tệp `compose.yaml`:

```yaml
name: compose-dns-lab

services:
  web:
    image: nginx:stable-alpine
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: python:3.12-alpine
    profiles:
      - tools
    networks:
      - backend
    depends_on:
      web:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import socket
        import urllib.request

        name = "web"
        addresses = sorted({
            item[4][0] for item in socket.getaddrinfo(
                name, 80, type=socket.SOCK_STREAM
            )
        })
        print("DNS web =", addresses)

        with urllib.request.urlopen("http://web:80/", timeout=5) as response:
            print("HTTP status =", response.status)

networks:
  backend:
```

Giải thích cấu hình:

- `web` và `client` tham gia cùng network `backend`. Compose thường đặt tên network Docker thực tế theo project, ví dụ `compose-dns-lab_backend`.
- `web` **không khai báo `ports`**, vì trong bài này chỉ có client **nội bộ** cần truy cập Nginx.
- Healthcheck `web` gọi `127.0.0.1` **bên trong chính container Nginx**. Nó kiểm tra HTTP của Nginx, không liên quan tới loopback của Python client.
- `client` sử dụng `profiles: [tools]` nên không cần chạy nền như một service thường trực; ta gọi nó đích danh bằng `docker compose run`.
- `client.depends_on.web.condition: service_healthy` yêu cầu Compose chuẩn bị và đợi Nginx healthy **khi khởi động client theo quan hệ phụ thuộc**.
- Python `socket.getaddrinfo("web", 80)` hiển thị địa chỉ DNS trả về tại thời điểm gọi; `urllib.request.urlopen("http://web:80/")` kiểm tra kết nối HTTP thực tế.
- Không có địa chỉ IP cứng trong cấu hình client.

**Vì sao không in một IP cố định trong đáp án?** Subnet và IP do Docker chọn phụ thuộc những network đã tồn tại trên máy; mọi ví dụ `172.x.y.z` chỉ nên coi là minh họa.

### 5.2. Xác minh và dựng Nginx

Mở terminal tại thư mục `compose-dns-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d web
docker compose ps
```

Chờ trạng thái của `web` chuyển sang `healthy`. Nếu image chưa có trên máy, Docker có thể cần tải từ registry. Không có cổng host được publish trong bài, nên **không mong `http://localhost:8080` trên host hoạt động** ở bước này.

Kiểm tra trực tiếp bên trong Nginx:

```bash
docker compose exec web wget -q -O - http://127.0.0.1/
```

Kết quả thường là HTML mặc định của Nginx, bởi lệnh chạy **trong container `web`** và truy cập Nginx qua loopback nội bộ.

### 5.3. Gọi HTTP qua tên service, không cần IP

Chạy container client một lần:

```bash
docker compose run --rm client
```

Kết quả dự kiến gần giống:

```text
DNS web = ['172.xx.xx.xx']
HTTP status = 200
```

IP hiển thị là **giá trị quan sát tại máy của bạn**, không phải giá trị phải chép vào code. Dòng quan trọng là HTTP status 200 từ URL `http://web:80/`.

`docker compose run --rm client` tạo một container một lần theo service `client` rồi xóa sau khi lệnh hoàn thành. Dù `client` thuộc profile `tools`, việc gọi **đích danh** service này vẫn phù hợp; Compose xử lý dependency `web` theo cấu hình nếu cần.

Nếu muốn chỉ xem DNS mà không gửi HTTP, có thể gọi lệnh Python riêng:

```bash
docker compose run --rm client python -c "import socket; print(socket.gethostbyname('web'))"
```

Dòng này ghi đè `command` của service `client` cho container one-off. Nó vẫn sử dụng network `backend` và có thể phân giải tên `web`. Khi service có nhiều endpoint/replica, một lệnh `gethostbyname` đơn lẻ có thể chỉ hiển thị **một** kết quả, vì vậy không dùng nó để suy luận đầy đủ cách phân phối lưu lượng.

### 5.4. Tạo lại Nginx, quan sát DNS thay vì giả định IP bất biến

Chạy:

```bash
docker compose up -d --force-recreate web
docker compose ps
docker compose run --rm client
```

Mục đích của `--force-recreate` là buộc tạo một container `web` mới ngay cả khi image và cấu hình không thay đổi. Python client mới tra cứu lại hostname `web` và kết nối HTTP qua service name.

So sánh dòng `DNS web = ...` của hai lần chạy:

- Nếu IP **khác**, bạn đã trực tiếp quan sát được lợi ích của tên service: code client vẫn gọi `web` và không phải sửa cấu hình.
- Nếu IP **giống**, đó cũng là kết quả hợp lệ do Docker có thể cấp lại cùng địa chỉ. Điều cần kiểm tra là kết nối bằng tên service vẫn hoạt động sau khi recreate.
- Container web thường có **container ID mới**, dù tên service `web` không đổi.

Có thể kiểm tra ID của container web:

```bash
docker compose ps -q web
```

Không cần lấy ID rồi hard-code vào ứng dụng; ID chỉ có ích khi kiểm tra vòng đời/debug.

**Tính nhất quán khi recreate:** Kết nối tới container cũ có thể bị ngắt trong thời gian chuyển đổi. Một client chạy lâu có thể vẫn giữ connection pool hoặc cache DNS cũ; nó cần logic retry, đóng kết nối hỏng và tra cứu lại tên khi thích hợp. DNS service discovery giúp xác định endpoint mới nhưng **không tự bảo đảm zero downtime**.

### 5.5. Bật cổng trên host nếu muốn kiểm thử từ trình duyệt

Nếu cần truy cập Nginx từ host, bổ sung dưới service `web`:

```yaml
    ports:
      - "127.0.0.1:8080:80"
```

Đây chỉ là **đoạn cần chèn**, không phải một tệp Compose độc lập. Sau đó:

```bash
docker compose config --quiet
docker compose up -d web
```

- Trình duyệt **trên host**: `http://localhost:8080/`.
- Python **trong container client**: vẫn dùng `http://web:80/`, **không** chuyển sang `web:8080`.
- Nếu cổng `8080` trên host đã bị chiếm, thay cổng host (ví dụ `8081:80`), còn cổng container `80` và URL `http://web:80/` không đổi.

### 5.6. Dọn môi trường

```bash
docker compose down
```

Bài này không có database hay named volume. Với stack thực tế chứa PostgreSQL trên named volume, `docker compose down` thông thường vẫn giữ named volume; **không dùng `down -v` nếu chưa chủ động chấp nhận xóa dữ liệu**.

## 6. Network riêng và phạm vi phân giải tên

Khi muốn phân tách web public và database private, có thể dùng hai network:

```yaml
name: layered-app

services:
  frontend:
    image: nginx:stable-alpine
    networks:
      - frontend_net

  api:
    image: alpine:3.20
    command: ["sleep", "infinity"]
    networks:
      - frontend_net
      - backend_net

  db:
    image: redis:7-alpine
    networks:
      - backend_net

networks:
  frontend_net:
  backend_net:
```

Ví dụ này minh họa **topology network**; container `api` chỉ giữ tiến trình ngủ để dễ quan sát kết nối, không phải API nghiệp vụ hoàn chỉnh. Nó có thể dùng làm lab đọc sơ đồ nhưng không chứng minh Redis đã được xác thực hoặc bảo vệ an toàn.

```mermaid
flowchart LR
    subgraph FN["frontend_net"]
      F["frontend"] --- A["api"]
    end
    subgraph BN["backend_net"]
      A2["api"] --- D["db"]
    end
    A --- A2
```

Ý nghĩa:

- `frontend` và `api` chia sẻ `frontend_net` nên có thể tìm nhau bằng tên service trên network này.
- `api` và `db` chia sẻ `backend_net` nên API có thể gọi Redis bằng `db:6379`.
- `frontend` **không cùng network với `db`**, vì thế không có kết nối/service discovery trực tiếp qua các network Compose đã khai báo.
- `api` nằm trên **hai network**, làm cầu nối ở **tầng ứng dụng** nếu nó nhận request từ frontend rồi truy cập database. Việc container tham gia hai network **không tự biến nó thành router chuyển tiếp mọi gói**.

Tách network giúp giảm bề mặt kết nối không cần thiết, nhưng **network segmentation không thay thế xác thực, phân quyền và secrets**. Một service được phép kết nối Redis vẫn phải tuân thủ chính sách truy cập dữ liệu phù hợp.

### 6.1. Tên service khác project có tự truy cập được không?

Thông thường **không**, vì hai project Compose dùng mạng mặc định khác nhau, chẳng hạn `projectA_default` và `projectB_default`. Cùng đặt tên service `db` ở hai project không khiến chúng tự nhìn thấy nhau.

Nếu cần giao tiếp xuyên project, có thể chủ động dùng **external network** đã tồn tại và gắn các service cần thiết vào mạng chung. Khi đó:

- Giới hạn service nào thực sự được tham gia network chung.
- Chọn tên hoặc alias rõ ràng để tránh va chạm với các service từ project khác.
- Không coi tên service trên shared network là định danh bảo mật; quyền kết nối phải được kiểm soát bổ sung.
- Không giả định network external được Compose tạo hộ nếu chưa có; thường cần chuẩn bị tài nguyên trước bằng Docker/network provisioning.

## 7. Network alias, hostname và container_name: dùng khi nào?

Tên service thường đủ dùng. Compose cũng hỗ trợ **alias theo network**:

```yaml
services:
  web:
    image: nginx:stable-alpine
    networks:
      backend:
        aliases:
          - public-site

networks:
  backend:
```

Container khác cùng network `backend` có thể dùng tên service `web` hoặc alias `public-site`. Alias hữu ích khi cần một tên logic bổ sung trong quá trình chuyển đổi ứng dụng hoặc khi nhiều thành phần cần một cách gọi ổn định.

**Cảnh báo:** Alias có phạm vi network; nếu nhiều container/service chia sẻ **cùng một alias**, việc tên đó phân giải tới endpoint nào không nên được coi là xác định. Đừng dùng alias trùng nhau để triển khai phân phối tải có bảo đảm nếu chưa hiểu cách nền tảng DNS và client xử lý nhiều kết quả.

Phân biệt:

| Khai báo | Nó thay đổi điều gì? | Có phải cách tốt nhất để tránh IP thay đổi? |
| --- | --- | --- |
| **Tên service** dưới `services:` | Định danh logic của service trên network Compose | **Đúng, lựa chọn mặc định** |
| `networks.<network>.aliases` | Thêm tên phân giải theo network | Dùng khi có nhu cầu đặt tên bổ sung |
| `hostname:` | Đặt hostname mà container tự nhận biết | Không thay thế nguyên tắc kết nối qua tên service trên shared network |
| `container_name:` | Cố định tên container Docker | Thường **không cần**; có thể hạn chế scale service nhiều replica |
| `extra_hosts:` | Thêm ánh xạ tên → IP tĩnh vào cấu hình hosts của container | Không phù hợp cho service Compose có IP thay đổi; mapping dễ lỗi thời |
| `ipv4_address:` cùng IPAM phù hợp | Yêu cầu IP cố định trên một network cấu hình cụ thể | Dùng trong trường hợp đặc biệt, đánh đổi khả năng tái tạo/scale và độ linh hoạt |

Không dùng `extra_hosts` với IP lấy từ `docker inspect` làm giải pháp mặc định cho việc phân giải service. Cách đó biến thông tin động thành cấu hình tĩnh và sẽ hỏng khi vòng đời container thay đổi.

### 7.1. Nếu scale một service nhiều container?

Ví dụ:

```bash
docker compose up -d --scale web=2 web
```

Khi service có nhiều replica và không bị cản bởi cấu hình như `container_name` hoặc cổng host cố định không thể dùng chung, DNS/service discovery có thể liên quan đến **nhiều endpoint**. **Đừng giả định** mỗi tên service luôn chỉ có một IP hoặc DNS sẽ cung cấp bảo đảm cân bằng tải, health routing và phiên kết nối theo đúng kỳ vọng ứng dụng.

Client phải xử lý nhiều kết quả DNS, thiết lập lại kết nối khi endpoint mất và có retry hợp lý. Với traffic production cần cân bằng tải, kiểm tra sức khỏe và zero-downtime rollout chặt chẽ, hãy dùng reverse proxy/load balancer hoặc nền tảng orchestration thích hợp.

**Không chạy trực tiếp lệnh scale lên hai replica trong lab trước khi xem lại cấu hình** nếu service có publish một cổng host cố định, vì các container có thể xung đột binding.

## 8. depends_on và healthcheck không phải là DNS

Ba câu hỏi hay bị nhập làm một:

1. **DNS:** hostname `db` có phân giải trên network của client không?
2. **TCP/HTTP:** tiến trình có lắng nghe cổng phù hợp và chấp nhận kết nối không?
3. **Readiness:** dịch vụ đã sẵn sàng xử lý thao tác ứng dụng thực tế chưa?

Một hostname được phân giải đúng **không chứng minh** database đã chấp nhận đăng nhập. Tương tự, `depends_on` không làm tên service trở nên phân giải được nếu hai service bị tách khỏi nhau bằng cấu hình network.

Ví dụ:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
    networks:
      - backend

networks:
  backend:
```

Đây là ví dụ **mô tả phụ thuộc**, chưa runnable độc lập: image API chỉ là placeholder và PostgreSQL vẫn cần các biến khởi tạo thích hợp. Với Compose, `$$` trong chuỗi healthcheck giúp chuyển dấu `$` cho shell chạy **bên trong container**, không nội suy thành biến trên host.

Ý nghĩa:

- `networks: [backend]` tạo **điều kiện kết nối và name resolution** giữa hai service.
- `depends_on: db: condition: service_healthy` yêu cầu Compose chờ `db` báo healthy trước khi khởi động `api` khi điều phối phụ thuộc.
- `healthcheck` là phép thử sức khỏe do người viết định nghĩa.
- Ứng dụng API vẫn cần **timeout, retry, reconnect và xử lý lỗi** nếu PostgreSQL ngừng hoạt động sau đó.

**Không hard-code IP để “né” DNS khi gặp lỗi readiness.** Nếu `db` đã phân giải nhưng kết nối bị từ chối, cần kiểm tra tiến trình, port, healthcheck, credential và logs; thay hostname bằng IP không chữa được việc database chưa sẵn sàng.

## 9. Chẩn đoán sự cố theo từng tầng

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra có hệ thống |
| --- | --- | --- |
| `Name or service not known`, `no such host` | Sai tên service, container không cùng network, service/endpoint chưa sẵn sàng | Kiểm tra `services:`, `networks:`, trạng thái container, thử phân giải bằng Python |
| Tên `db` hoạt động từ `api` nhưng không hoạt động từ host | Docker service DNS thuộc network container, không phải DNS của máy host | Từ host dùng địa chỉ/cổng publish; từ container dùng service name |
| `Connection refused` đến `web:80` | DNS có thể đúng, nhưng server chưa chạy hoặc không lắng nghe interface/cổng | Kiểm tra `ps`, `logs`, port nội bộ và bind address |
| HTTP từ host ở `localhost:8080` lỗi | Chưa publish cổng, sai host port hoặc port đang bị chiếm | Xem `ports`, `docker compose ps` và trạng thái Docker host |
| Client gọi `web:8080` nhưng container chỉ lắng nghe `80` | Nhầm host published port với container port | Từ client cùng network dùng `web:80` |
| IP đã thay đổi sau recreate, kết nối cũ hỏng | Client giữ socket/pool hoặc cache DNS endpoint cũ | Retry với giới hạn, đóng kết nối hỏng, phân giải lại tên |
| `depends_on` đã cấu hình nhưng API vẫn lỗi DB | Startup order không đồng nghĩa readiness, hoặc lỗi credential/schema | Healthcheck, retry, DB logs, migration, secret |
| `web` hoạt động ở network A nhưng không truy cập được từ B | Không có shared network | Gắn hai service vào network chung cần thiết; không mở rộng quyền truy cập tùy tiện |
| Alias trả về endpoint ngoài dự kiến | Alias trùng giữa nhiều service/container | Dùng alias duy nhất theo network và kiểm tra topology |
| Service chạy nhưng `503` hoặc `404` | DNS/network có thể đã đúng; lỗi ở routing hay nghiệp vụ ứng dụng | Xem log, URL, route, backend health và proxy config |

### 9.1. Bộ lệnh kiểm tra an toàn cho lab

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --tail=50 web
docker compose run --rm client
```

Với DNS nội bộ, ưu tiên **kiểm thử từ một container cùng network** thay vì suy luận từ lệnh `ping web` trên máy host. Trong bài, Python dùng chuẩn thư viện `socket.getaddrinfo` và `urllib.request` nên không cần cài `dig`, `nslookup` hay `curl` trong image client.

Để xem network mà service được gắn vào, có thể quan sát Docker network khi cần:

```bash
docker network ls
docker network inspect compose-dns-lab_backend
```

Tên `compose-dns-lab_backend` là tên dự kiến theo project trong ví dụ, có thể khác nếu đổi tên project hoặc có cấu hình `networks.*.name`. Lệnh `network inspect` có thể in các thông tin hạ tầng của container, nên **không tùy tiện đăng nguyên output lên issue công khai**.

### 9.2. Khi nào nên nghi ứng dụng thay vì DNS?

Nếu client phân giải thành công `web` và mở được kết nối TCP nhưng nhận `401`, `404` hoặc `500`, phần lớn vấn đề đã chuyển sang **authentication, HTTP routing hoặc ứng dụng**. Tương tự, kết nối tới PostgreSQL thành công nhưng bị `password authentication failed` cho thấy DNS/TCP đã đi đủ xa để database xử lý xác thực; cần xem credentials hoặc quyền, không thay service name bằng IP.

Với lỗi timeout, cả network lẫn ứng dụng đều có thể là nguyên nhân. Hãy kết hợp DNS lookup, kiểm tra cổng đích, logs của service, healthcheck và chính sách network thay vì đoán dựa trên một thông báo.

## 10. Thực hành mở rộng: service name, dữ liệu và secrets trong stack nhiều container

Một ứng dụng gồm `api` và `db` thường cần khai báo các giá trị như:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - backend

  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend

networks:
  backend:

volumes:
  pgdata:
```

Ví dụ minh họa **kết nối và mount**, không chạy độc lập vì thiếu cấu hình khởi tạo PostgreSQL và image API thực tế.

Từ ví dụ này, hãy rút ra những ranh giới riêng biệt:

- `DB_HOST=db`: chỉ tên **service**, không chứa IP container.
- `DB_PORT=5432`: chỉ **cổng bên trong container database** trên network chung, không cần publish database ra host.
- `pgdata`: named volume giữ dữ liệu database qua các lần thay container; nó **không quyết định IP hay DNS**.
- `networks: [backend]`: bảo đảm hai service được gắn vào cùng network; không thay thế xác thực DB.
- Credential/secret: cần cung cấp bằng cơ chế an toàn tương ứng; **không đưa mật khẩu vào hostname, query string hoặc log**.
- `depends_on`/healthcheck: bổ sung điều phối khởi động nếu cần, nhưng ứng dụng vẫn phải retry khi mất kết nối.

Nếu đội phát triển muốn database không truy cập từ bên ngoài Docker host, thường **không cần khai báo `ports` cho `db`**. API vẫn truy cập bằng `db:5432` nội bộ. Nếu môi trường kiểm thử cần truy cập DB từ host, chỉ publish cổng có chủ đích và giới hạn interface/quyền; đó là nhu cầu riêng với service discovery.

## 11. Bài tập tự kiểm tra

**Câu 1.** Compose có hai service `api` và `db` trên cùng network. `db` vừa được recreate và nhận IP mới. API nên dùng `db:5432` hay IP cũ để kết nối?

**Đáp án:** Dùng `db:5432`. Tên service là định danh ổn định hơn IP container. API vẫn cần retry/reconnect nếu kết nối cũ bị ngắt trong lúc chuyển đổi.

**Câu 2.** Service `web` có `ports: ["127.0.0.1:8080:80"]`. Client là một container cùng network. URL nào đúng: `http://web:8080/`, `http://localhost:8080/` hay `http://web:80/`?

**Đáp án:** `http://web:80/`. Cổng `8080` là cổng publish trên host; `localhost` trong client là loopback của chính client.

**Câu 3.** Bỏ hẳn `ports` khỏi service Nginx nhưng giữ hai service cùng network. Python client còn truy cập được `http://web:80/` không?

**Đáp án:** Có, nếu Nginx đang lắng nghe đúng cổng/interface và network cho phép. `ports` chỉ cần khi publish ra host, không bắt buộc cho traffic container-to-container.

**Câu 4.** Hai service thuộc cùng project nhưng một service chỉ ở `frontend_net`, service còn lại chỉ ở `backend_net`. Có thể mặc định dùng tên service để kết nối trực tiếp không?

**Đáp án:** Không. Phân giải tên và kết nối có phạm vi network; phải chia sẻ ít nhất một network phù hợp. Cùng project **không** tự bảo đảm các service được gắn network giống nhau khi đã cấu hình tách mạng tường minh.

**Câu 5.** Bạn chạy `docker compose up -d --force-recreate web` nhưng IP mới vẫn giống IP cũ. Có cần chuyển sang dùng IP cố định không?

**Đáp án:** Không. Docker có thể cấp lại cùng IP, nhưng không cam kết duy trì IP qua các lần thay container. Cứ dùng hostname là tên service.

**Câu 6.** API phân giải được `db` nhưng log báo `connection refused`. Có nên dùng `extra_hosts` ánh xạ `db` sang IP vừa tìm được không?

**Đáp án:** Không nên. Nếu tên đã phân giải, hãy kiểm tra tiến trình DB đang chạy, bind address, cổng nội bộ, healthcheck và thời điểm kết nối. Ánh xạ IP tĩnh dễ lỗi thời và không giải quyết việc server chưa lắng nghe.

**Câu 7.** Compose `depends_on: db: condition: service_healthy` có giúp API tự kết nối lại nếu database restart sau một giờ không?

**Đáp án:** Không. Điều kiện này hỗ trợ điều phối lúc khởi động; ứng dụng phải có timeout, retry và kết nối lại khi dịch vụ mất kết nối sau đó.

**Câu 8.** Tại sao không thể lấy địa chỉ IP của `db` một lần bằng `docker inspect` rồi đưa vào `DATABASE_HOST` cho mọi CI run?

**Đáp án:** Vì mỗi CI run/project có thể tạo network và container khác nhau, địa chỉ IP được cấp động và có thể thay đổi khi recreate. Tên service trên network đúng mới là hợp đồng kết nối phù hợp.

**Câu 9.** Khi có hai project Compose đều có service tên `db`, một service ở project A có tự truy cập DB project B bằng `db` không?

**Đáp án:** Thông thường không, vì chúng ở các network mặc định khác nhau. Muốn kết nối xuyên project cần cấu hình network chung hoặc điểm truy cập ngoài đã kiểm soát; phải tránh trùng tên trên shared network.

**Câu 10.** Nếu client nhận HTTP 404 từ `http://web:80/missing`, điều đó nói gì về DNS?

**Đáp án:** Nó cho thấy client đã đi đủ xa tới server HTTP để nhận response 404; không nên mặc định quy lỗi cho DNS. Cần kiểm tra đường dẫn, route hoặc cấu hình ứng dụng/proxy.

## 12. Tóm tắt

- **Đặt tên service trong `services:` và sử dụng tên ấy làm hostname** từ container khác trên network Compose chung, ví dụ `db:5432` hoặc `http://web:80/`.
- **Không hard-code IP container**: IP có thể thay đổi khi recreate, scale hoặc thay network, còn tên service có thể tiếp tục được phân giải đến endpoint hiện tại.
- **Phân biệt host port và container port**: `127.0.0.1:8080:80` phục vụ đường truy cập từ host; giữa container dùng tên service và cổng **80**.
- **`localhost` luôn phải được hiểu theo vị trí của tiến trình gọi**: trong mỗi container, nó trỏ về chính container đó.
- **DNS theo phạm vi network**: cùng project chưa đủ nếu bạn gắn các service vào những network tách biệt; alias cũng có phạm vi network.
- **DNS không đồng nghĩa readiness**: phân giải tên đúng chưa đủ, ứng dụng phải lắng nghe đúng interface/cổng, healthy và có logic retry.
- **Mạng, volume, biến môi trường, secrets và dependency là các trách nhiệm riêng**. Dùng tên service giúp kết nối linh hoạt nhưng không tự thay thế phân quyền, dữ liệu bền vững hay bảo vệ credential.

### Tài liệu chính thức để tham khảo thêm

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Networks top-level element](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — Services: networks and aliases](https://docs.docker.com/reference/compose-file/services/#networks)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)

Trong một stack có thể tái tạo, **tên service mô tả nơi cần kết nối, còn Docker tự quản lý endpoint mạng hiện tại**. Khi nắm rõ khác biệt đó, bạn có thể thay image, tạo lại container, tách network và chạy kiểm thử tích hợp mà không cần cập nhật thủ công những địa chỉ IP dễ lỗi thời.
