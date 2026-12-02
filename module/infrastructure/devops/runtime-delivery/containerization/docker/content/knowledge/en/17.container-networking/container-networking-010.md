# Giới hạn của localhost trong từng không gian mạng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao `localhost`, `127.0.0.1` và `::1` chỉ tới **loopback của môi trường mạng đang thực thi chương trình**, không phải luôn là máy tính của người phát triển.
- Phân biệt network namespace của Docker host, từng container trên bridge network và trường hợp **chia sẻ network namespace** hoặc dùng `--network host`.
- Giải thích vì sao service chỉ lắng nghe `127.0.0.1` bên trong container thường **không thể được truy cập từ container khác hay qua port publishing**, trong khi `0.0.0.0` cho phép lắng nghe trên các địa chỉ IPv4 phù hợp.
- Dùng Docker user-defined bridge network và **DNS theo tên container/service** thay vì gọi `localhost` khi hai container cần giao tiếp.
- Phân biệt `EXPOSE`, `--publish`/`-p`, port của ứng dụng trong container, host port, địa chỉ bind của host và địa chỉ bind của server.
- Biết khi nào cần `host.docker.internal`, `host-gateway`, `network_mode: host` hoặc `network_mode: service:...`, đồng thời hiểu giới hạn nền tảng Docker Engine và Docker Desktop.
- Hoàn thành lab kiểm tra từ host, từ container client và từ chính container server; chẩn đoán sự cố DNS, bind address, publish port, firewall và runtime.

## 1. Câu hỏi nền tảng: “localhost của ai?”

Một lỗi phổ biến trong ứng dụng chạy Docker:

~~~text
DATABASE_URL=postgres://user:password@localhost:5432/app
~~~

Trên máy phát triển, cấu hình này có thể hoạt động khi Postgres là một tiến trình **trên chính máy đó**. Nhưng khi API được đóng gói thành container và database chạy **trong container khác**, `localhost:5432` ở bên trong container API trỏ về **container API**, không tự tìm container Postgres.

**Quy tắc ngắn gọn:** Địa chỉ loopback thuộc **network namespace của tiến trình tạo kết nối**. Một tên gọi giống nhau ở các môi trường khác nhau có thể trỏ đến các endpoint hoàn toàn khác nhau.

~~~mermaid
flowchart TD
    H["Docker host<br/>network namespace của host<br/>127.0.0.1"]
    A["Container api<br/>namespace A<br/>127.0.0.1"]
    D["Container db<br/>namespace B<br/>127.0.0.1"]
    N["User-defined bridge<br/>docker network"]
    H -->|"publish port (nếu cấu hình)"| A
    A <-->|"IP/DNS trên bridge<br/>api:PORT ↔ db:PORT"| N
    D <-->|"IP/DNS trên bridge"| N
    A -. "localhost trong api KHÔNG trỏ tới db" .-> D
~~~

Đường nối nét đứt trong sơ đồ chỉ sự **nhầm lẫn cần tránh**, không phải một tuyến truyền được Docker tự tạo.

## 2. Network namespace là gì?

Trên Linux, **network namespace** là cơ chế cô lập một phần ngăn xếp mạng, bao gồm các interface, địa chỉ IP, route và bảng socket/listen port tương ứng. Docker thường tạo một network namespace riêng cho mỗi container Linux khi dùng bridge network.

Một container có thể thấy:

- Interface loopback `lo` mang địa chỉ `127.0.0.1`, và `::1` khi IPv6 loopback được cấu hình.
- Interface kết nối vào Docker bridge, thường là `eth0` với một địa chỉ nội bộ.
- Route và cấu hình DNS do Docker/runtime cung cấp.
- Các socket mà tiến trình bên trong **chính namespace ấy** đã bind.

Container `api` và `db` có thể cùng dùng **cổng 8080** trong hai network namespace khác nhau mà không xung đột, bởi mỗi namespace có tập socket bind riêng.

### Network namespace khác các loại namespace khác

| Phạm vi | Cơ chế điển hình | Điều được tách |
| --- | --- | --- |
| Network | Network namespace | IP/interface/route/socket và loopback. |
| Process | PID namespace | Cách nhìn PID/tiến trình. |
| Filesystem/mount | Mount namespace | Các mount point và cách nhìn filesystem. |
| Hostname | UTS namespace | Hostname/domainname trong môi trường. |
| User identity | User namespace | Ánh xạ UID/GID và đặc quyền. |

Vì vậy **cùng host, cùng image hoặc cùng Docker network không đồng nghĩa cùng loopback**. Chỉ trong một cấu hình chủ động **chia sẻ network namespace** thì các tiến trình mới nhìn chung tập địa chỉ loopback và socket mạng.

## 3. `localhost`, `127.0.0.1`, `::1` và `0.0.0.0`

Những chuỗi này thường bị hiểu nhầm là tương đương:

| Giá trị | Loại | Ý nghĩa chính |
| --- | --- | --- |
| `localhost` | Hostname | Được phân giải theo cấu hình môi trường, thường thành `127.0.0.1` hoặc `::1`. |
| `127.0.0.1` | IPv4 loopback | Chỉ tới loopback trong network namespace hiện tại. |
| `127.0.0.0/8` | Dải IPv4 loopback | Dải địa chỉ loopback; `127.0.0.1` là địa chỉ thường dùng. |
| `::1` | IPv6 loopback | Chỉ tới loopback IPv6 trong namespace hiện tại nếu IPv6 có sẵn. |
| `0.0.0.0` | IPv4 wildcard bind | **Khi server bind**, nghĩa là lắng nghe trên mọi địa chỉ IPv4 local phù hợp của namespace đó. |
| `::` | IPv6 wildcard bind | Khi server bind, lắng nghe trên IPv6; khả năng nhận IPv4-mapped còn phụ thuộc socket option và OS. |

**Không dùng `0.0.0.0` như một “địa chỉ để client gọi”.** Nó có ý nghĩa quan trọng ở phía **server khi lắng nghe**, không phải tên của một dịch vụ khác.

### Một khác biệt về IPv6

Nếu client gọi `http://localhost:8080`, trình phân giải có thể thử `::1` trước `127.0.0.1`. Nếu server chỉ lắng nghe IPv4, client có thể gặp lỗi ở một lần thử hoặc fallback tùy thư viện. Khi chẩn đoán, thử đích rõ ràng:

~~~bash
curl -4 -v http://localhost:8080/
curl -6 -v http://localhost:8080/
curl -v http://127.0.0.1:8080/
~~~

Các ví dụ này chỉ có ý nghĩa khi **đang có server ở địa chỉ/cổng tương ứng**. `-6` có thể thất bại nếu namespace hoặc máy không hỗ trợ IPv6; đây không phải bằng chứng Docker network bị hỏng.

## 4. Nhìn từ ba vị trí: host, container A, container B

Giả sử Docker Engine Linux có hai container trên một user-defined bridge network:

~~~text
Host                     Container api                 Container db
localhost:18080           localhost:8080               localhost:5432
       |                        |                            |
       | -p 18080:8080          | API process                | PostgreSQL
       +----------------------> |                            |
                                +------ db:5432 -----------> |
~~~

| Nơi tạo kết nối | `localhost` trỏ tới | Để gọi database container khác |
| --- | --- | --- |
| Shell trên host chạy Engine | Loopback của host. | Qua port được publish lên host nếu có, hoặc tuyến khác được cấp phép. |
| Ứng dụng trong container `api` | Loopback riêng của `api`. | `db:5432` trên network dùng chung, nếu DNS và service được cấu hình đúng. |
| Tiến trình trong container `db` | Loopback riêng của `db`. | Dùng localhost khi gọi **dịch vụ chạy cùng network namespace db**. |
| Một container kiểm tra `curl` riêng | Loopback của chính container kiểm tra. | Tên DNS của container cần truy cập hoặc host gateway theo mục đích. |
| Trình duyệt người dùng | Loopback của máy chạy trình duyệt. | Địa chỉ public/domain/port của ứng dụng hoặc port đã được publish trên chính máy đó. |

Đặc biệt, JavaScript frontend chạy trong trình duyệt có thể gọi `http://localhost:3000` nhưng **localhost là máy của người đang mở trình duyệt**, không phải container đã phục vụ file HTML. Đây là một nguồn lỗi khác với backend gọi database trong Docker.

## 5. Server bind loopback và server bind mọi interface

Một service cần được truy cập **từ container khác** thường phải listen trên interface mà container khác có thể định tuyến tới.

So sánh hai lệnh Python:

~~~bash
# Lắng nghe CHỈ loopback bên trong container
python -m http.server 8080 --bind 127.0.0.1

# Lắng nghe trên các địa chỉ IPv4 local phù hợp của container
python -m http.server 8080 --bind 0.0.0.0
~~~

Nếu container có địa chỉ bridge giả định `172.20.0.3`:

- Server bind `127.0.0.1:8080`: kết nối **từ bên trong chính namespace đó** qua loopback thường được; kết nối tới `172.20.0.3:8080` thường không đến được socket ấy.
- Server bind `0.0.0.0:8080`: có thể nhận kết nối tới `127.0.0.1:8080` và `172.20.0.3:8080`, nếu mạng/firewall không ngăn.

Đây là lý do một ứng dụng development server có thể chạy được bằng `curl localhost` **trong container** nhưng host hoặc container khác không truy cập được, dù đã chỉ định port.

### Mặc định của các framework cần kiểm tra

Không tự giả định mọi web framework đều bind `0.0.0.0`. Nhiều development server chỉ bind loopback, một số công cụ yêu cầu cờ `--host 0.0.0.0`, cấu hình `listen_address` hoặc `HOST=0.0.0.0`. Hãy đọc cấu hình **ứng dụng thực tế**, không chỉ dòng `EXPOSE` trong Dockerfile.

**Cảnh báo bảo mật:** Bind `0.0.0.0` mở khả năng nhận kết nối trên interface container phù hợp; nó **không có nghĩa luôn phải publish ứng dụng ra Internet**. Dùng network segmentation, port mapping hạn chế, firewall và xác thực để xác định ai được phép kết nối.

## 6. `EXPOSE`, `--publish` và bind address là ba việc khác nhau

Dockerfile:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
~~~

`EXPOSE 8080` là **metadata** mô tả cổng dự kiến. Nó không bảo đảm một process đang listen, không tự publish port và không mở firewall.

Khi chạy:

~~~bash
docker run -d --name web-demo -p 127.0.0.1:18080:8080 my-web:1.0
~~~

Các thành phần có ý nghĩa khác nhau:

| Thành phần | Nơi áp dụng | Ý nghĩa |
| --- | --- | --- |
| `--bind 0.0.0.0` | Trong container | Process chấp nhận trên các IPv4 interface trong namespace container. |
| `8080` phía cuối `-p` | Cổng trong container | Port mà Docker chuyển tiếp đến, phải khớp cổng service listen. |
| `18080` | Cổng trên host | Port mà client trên host gọi. |
| `127.0.0.1` phía đầu `-p` | Địa chỉ bind ở phía host | Giới hạn host-side publish vào loopback host theo khả năng/phiên bản Engine. |
| `EXPOSE 8080` | Image metadata | Khai báo ý định, không tự tạo port forwarding. |

**Một host loopback mapping không sửa được server bind sai bên trong container.** Nếu web server chỉ listen `127.0.0.1` của container, Docker chuyển tiếp tới interface container thường vẫn không truy cập được service.

### `-p 8080:80` không tương đương `-p 127.0.0.1:8080:80`

~~~bash
# Thông thường publish lên các interface host theo chính sách Docker
docker run -p 8080:80 nginx:alpine

# Hạn chế host-side publish tới IPv4 loopback
docker run -p 127.0.0.1:8080:80 nginx:alpine
~~~

Với cấu hình không chỉ định host IP, Docker có thể publish ra nhiều interface host, tạo nguy cơ truy cập từ mạng bên ngoài. Khi chỉ làm lab, nên dùng `127.0.0.1:HOSTPORT:CONTAINERPORT` nếu mục tiêu chỉ là truy cập local.

**Chi tiết phiên bản:** Trong Docker Engine **trước 28.0.0**, tài liệu Docker cảnh báo một số trường hợp máy cùng lớp mạng L2 vẫn có thể tới port publish lên localhost. Đừng coi loopback binding là lớp bảo vệ duy nhất cho dữ liệu nhạy cảm; dùng Engine cập nhật và firewall phù hợp.

## 7. Kết nối giữa các container trên user-defined bridge

Mạng `bridge` do người dùng tạo cung cấp **DNS nội bộ theo tên container và network alias** giữa các container cùng network. Đây là cách thông thường để frontend/API/database giao tiếp trong một ứng dụng Docker đa container.

~~~bash
docker network create app-net
docker run -d --name api --network app-net my-api:1.0
docker run -d --name db --network app-net postgres:18
~~~

Các tên image ở đây là **ví dụ kiến trúc**, không phải lab chạy nguyên xi: ứng dụng API và Postgres cần config/credential phù hợp. Trong container `api`, một connection string thông thường sẽ là:

~~~text
postgresql://appuser:<password-from-secret-store>@db:5432/appdb
~~~

Vì `db` là tên có thể được phân giải trên network dùng chung, không phải vì Docker đã khiến `localhost` của API trở thành loopback database.

### Cần publish port database không?

**Không bắt buộc** khi chỉ các container trên network chung cần kết nối database. Publish port là thao tác cho **host hoặc client bên ngoài** vào; container-to-container trên cùng bridge network thường gọi trực tiếp cổng trong container, ví dụ `db:5432`.

| Kết nối | Endpoint thường dùng | Có cần `-p` trên database? |
| --- | --- | --- |
| `api` → `db` cùng user-defined bridge | `db:5432` | Không. |
| Client trên host → `db` | `127.0.0.1:15432`, nếu publish 15432→5432 | Có, nếu truy cập trực tiếp từ host theo cách này. |
| Client từ host ngoài → database | Endpoint được cấp phép theo network policy | Phụ thuộc kiến trúc; tránh mở database công khai. |

### Default bridge khác user-defined bridge

Docker có network `bridge` mặc định, nhưng **khả năng DNS tự động theo tên container** được tài liệu khuyến nghị trên **user-defined bridge**. Không dựa vào `--link` cũ hoặc IP hardcode để xây dựng service discovery giữa container.

## 8. Docker Compose: dùng tên service thay vì localhost

Compose mặc định tạo một network riêng cho project và đăng ký tên service vào DNS nội bộ. Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    ports:
      - "127.0.0.1:18080:8080"

  db:
    image: postgres:18
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      # Ví dụ minh họa: dùng secret manager trong ứng dụng thực tế.
      POSTGRES_PASSWORD: local-lab-only
    volumes:
      - db_data:/var/lib/postgresql

volumes:
  db_data:
~~~

**Đây là cấu hình minh họa**, không phải cấu hình production hoàn chỉnh. `example/api:1.0` là placeholder, database cần chính sách secret, healthcheck, backup và xác minh đường dẫn dữ liệu theo biến thể image. Mục tiêu của đoạn Compose là chứng minh:

- Container `api` dùng `db:5432` để kết nối tới service database.
- Host dùng `127.0.0.1:18080` nếu muốn truy cập HTTP API được publish.
- `ports` trên API không tạo DNS nội bộ; DNS theo tên service đến từ network của Compose.
- Không cần `ports` trên `db` khi chỉ API dùng database.

### Host port và container port trong Compose

Ví dụ:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18081:80"
~~~

Trình duyệt trên host mở `http://127.0.0.1:18081`. Một container khác **cùng Compose network** gọi `http://web:80`. Gọi `http://web:18081` sai vì **18081 là host port**, không phải port lắng nghe mặc định của Nginx bên trong network.

### Khi service được recreate

Container có thể nhận IP mới, nhưng **tên service** vẫn được Compose duy trì. Vì vậy hãy đặt URL bằng hostname service, không ghi cứng `172.x.x.x`. Ứng dụng cần xử lý DNS re-resolution, timeout và reconnect khi connection cũ mất sau recreate.

## 9. Host gọi container: publish port là đường đi phổ biến

Sơ đồ yêu cầu từ host:

~~~mermaid
flowchart LR
    H["Host<br/>curl 127.0.0.1:18080"] --> P["Docker port publishing<br/>host 18080 → container 8080"]
    P --> C["Container web<br/>listen 0.0.0.0:8080"]
~~~

Ví dụ độc lập:

~~~bash
docker run -d --name sample-web \
  --publish 127.0.0.1:18080:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

Trên **Docker Engine local**:

~~~bash
docker port sample-web
curl -i http://127.0.0.1:18080/
docker logs --tail 20 sample-web
docker stop sample-web
docker rm sample-web
~~~

Ví dụ có thể trả một trang danh sách thư mục, không phải một ứng dụng thực. Nếu cổng host bị chiếm hoặc Engine trỏ remote, cần đổi cổng/địa chỉ cho đúng và kiểm chứng trước khi kết luận networking hỏng.

**Lưu ý quan trọng:** Với Docker context trỏ tới server từ xa, `-p 127.0.0.1:18080:8080` publish loopback trên **host của daemon**, không tự tunnel về laptop đang chạy Docker CLI.

## 10. Container gọi host: `host.docker.internal`

Một tình huống khác là **server thật đang chạy trên host**, còn client nằm trong container. Gọi `127.0.0.1` từ container sẽ tìm server trong chính container, nên thường thất bại.

Trên **Docker Desktop** chạy Linux containers, hostname đặc biệt:

~~~text
host.docker.internal
~~~

được Docker Desktop cung cấp để container có thể tìm endpoint nội bộ dùng để liên hệ host. Ví dụ khi một HTTP server trên host đang lắng nghe ở một địa chỉ host có thể truy cập:

~~~bash
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:8000/
~~~

**Cần có server thật ở cổng 8000 và host firewall cho phép.** Điều đáng chú ý:

- `host.docker.internal` trỏ tới endpoint host từ góc nhìn container, **không phải service container khác**.
- Nó không mặc định có trên mọi Docker Engine Linux hoặc môi trường container khác ngoài Docker Desktop.
- Một server trên host chỉ bind `127.0.0.1` có thể **không** chấp nhận kết nối qua địa chỉ internal host gateway, tùy cơ chế Desktop/OS. Kiểm tra địa chỉ listen và firewall trước khi đổi sang `0.0.0.0`.
- `gateway.docker.internal` trên Docker Desktop là hostname có ý nghĩa riêng đối với gateway của VM, không thể thay thế bất kỳ URL nào một cách tùy tiện.

### Linux Engine: `host-gateway` là một cách khác

Với Docker Engine Linux và phiên bản hỗ trợ, có thể khai báo host mapping tường minh:

~~~bash
docker run --rm \
  --add-host host.docker.internal:host-gateway \
  alpine:3.21 \
  wget -qO- http://host.docker.internal:8000/
~~~

`host-gateway` được daemon phân giải thành địa chỉ gateway theo cấu hình Docker/daemon; nó **không có nghĩa `127.0.0.1`**. Vì vậy host service phải listen trên địa chỉ thực tế mà container có thể đến và chính sách firewall cần cho phép.

Trong Compose:

~~~yaml
services:
  client:
    image: alpine:3.21
    command: ["sh", "-c", "wget -qO- http://host.docker.internal:8000/"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

Config này chỉ thích hợp khi Engine hỗ trợ `host-gateway` và host đang có server tương ứng. Trên Docker Desktop, hostname có thể đã được hỗ trợ sẵn; không nhất thiết cần thêm mapping.

**Khi hai container ở cùng network, hãy ưu tiên DNS tên service** thay vì vòng qua host-published port bằng `host.docker.internal`. Cách vòng qua host thường phức tạp hơn về firewall, port và cấu hình triển khai.

## 11. Ngoại lệ: `--network host`

Trên **Docker Engine Linux native**, container chạy với:

~~~bash
docker run --rm --network host alpine:3.21 \
  sh -c 'echo "host network mode"'
~~~

chia sẻ **network namespace của host** thay vì có namespace mạng bridge tách biệt. Khi đó, `127.0.0.1` ở trong container có ý nghĩa loopback host. Nhưng các hệ quả cần lưu ý:

- Port có thể xung đột trực tiếp với tiến trình khác ở host.
- `-p`/`--publish` không có ý nghĩa trong host network mode, thường bị bỏ qua/cảnh báo.
- Mức cô lập network thấp hơn bridge; một số ứng dụng cần quyền/network visibility đặc biệt.
- Container vẫn có thể tách biệt về mount/PID/user namespace; `--network host` không có nghĩa mọi namespace đều bị tắt.

**Docker Desktop:** Host networking được hỗ trợ dưới dạng **tính năng opt-in** trên Desktop phiên bản phù hợp (Docker Docs nêu từ 4.34). Tính năng này hoạt động ở **lớp TCP/UDP (layer 4)** và có giới hạn: không tương đương việc container có quyền truy cập trực tiếp mọi interface của macOS/Windows host hoặc mọi giao thức mạng tầng thấp như Linux native.

**Vì vậy không được viết quy tắc tuyệt đối** “`--network host` trên macOS/Windows giống hệt Linux native”. Kiểm tra phiên bản, setting của Desktop, Linux containers mode và chức năng cụ thể cần dùng. Nếu không thực sự cần host networking, user-defined bridge và publish port thường rõ ràng, dễ cô lập hơn.

## 12. Ngoại lệ khác: hai container chia sẻ cùng network namespace

Docker hỗ trợ `--network container:<container-id-or-name>` trong những cấu hình phù hợp. Container thứ hai dùng **network namespace của container thứ nhất**.

~~~text
Container api (network namespace X)
        ↑
        └── Container debug được tạo bằng --network container:api
            -> localhost của debug và api nằm trong namespace X
~~~

Ví dụ nếu `api` đang lắng nghe `127.0.0.1:8080`:

~~~bash
docker run --rm \
  --network container:api \
  alpine:3.21 wget -qO- http://127.0.0.1:8080/
~~~

Ở đây `api` chỉ là placeholder cho container thật đang chạy; các giới hạn runtime và lệnh tương ứng phải được đáp ứng.

Khi sử dụng chế độ chia sẻ namespace:

- Hai container nhìn chung loopback và các socket của network namespace đã chia sẻ.
- Chúng không thể tùy ý bind cùng một địa chỉ/cổng TCP đang bị process khác trong namespace đó sử dụng.
- Nhiều tham số networking (chẳng hạn publish cổng riêng cho container tham gia) không áp dụng như khi có namespace độc lập.
- Một container tham gia có thể là công cụ chẩn đoán/sidecar, nhưng cần hạn chế quyền và nguồn image được tin cậy.

Trong Docker Compose, `network_mode: "service:api"` là một cơ chế tương ứng để dùng namespace mạng của service khác trong cùng project. Đây là **ngoại lệ có chủ đích**; nó không xảy ra chỉ vì hai service nằm trên cùng Compose network.

## 13. `--network none`: localhost vẫn có ý nghĩa trong namespace cô lập

`none` là network driver dùng khi không muốn container được gắn các interface mạng thông thường:

~~~bash
docker run --rm --network none alpine:3.21 \
  sh -c 'cat /etc/hosts; echo "no external interface"'
~~~

Container vẫn có loopback theo ngữ nghĩa network namespace, nhưng không có kết nối bridge bên ngoài do Docker cấp. Do đó:

- Một tiến trình **bên trong cùng container** vẫn có thể giao tiếp qua local sockets/loopback.
- Không tự suy luận có quyền đến host, Internet hoặc container khác.
- Không dùng `--network none` cho API cần kết nối database container khác, trừ khi kiến trúc có một kênh khác được thiết kế rõ ràng.

`localhost` ở chế độ `none` không trỏ tới host. Nó vẫn thuộc network namespace của container; chỉ thiếu các tuyến mạng cần để liên hệ bên ngoài.

## 14. Lab chính: chứng minh ba kiểu địa chỉ với hai container

Bài thực hành chạy trên Docker Engine **Linux containers**, dùng `python:3.12-alpine` cho HTTP server và `alpine:3.21` làm client. Không cần tạo Dockerfile hay sửa file trong workspace.

**Phạm vi:** Chỉ làm trên Engine local/lab được cấp quyền. Nếu Docker context là remote/production, đổi về Engine thử nghiệm trước. Các lệnh nhiều dòng là Bash/Zsh; người dùng PowerShell có thể viết thành một dòng.

### Bước 1 — Kiểm tra tài nguyên trước khi tạo

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker network ls --filter name=localhost010-net
docker ps -a --filter name=localhost010-
~~~

Nếu tên network/container đã tồn tại và không thuộc lab của bạn, **chọn tiền tố khác cho tất cả tên**; không xóa công việc của người khác. Các cổng host `18080` và `18081` phải còn trống nếu làm phần publish.

### Bước 2 — Tạo một user-defined bridge network

~~~bash
docker network create localhost010-net
docker network inspect localhost010-net
~~~

Docker Engine tạo network bridge và cấp địa chỉ khi container tham gia. Không cần tự chỉ định subnet/IP để học `localhost`.

### Bước 3 — Tạo container server listen trên mọi IPv4 interface

~~~bash
docker run -d --name localhost010-api \
  --network localhost010-net \
  python:3.12-alpine sh -c \
  'printf "hello-from-api\n" > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp'
~~~

Kiểm tra:

~~~bash
docker ps --filter name=localhost010-api
docker logs --tail 20 localhost010-api
docker inspect --format '{{json .NetworkSettings.Networks}}' localhost010-api
~~~

Server listen `0.0.0.0:8080` **trong namespace của localhost010-api**, sẵn sàng cho các container ở network `localhost010-net` truy cập theo tên.

Nếu `docker run -d` trả container ID nhưng tiến trình thoát ngay, xem `docker ps -a` và logs trước khi thử client. Server mới khởi động có thể cần một lúc để sẵn sàng.

### Bước 4 — Từ container client, gọi đúng tên server

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 wget -qO- http://localhost010-api:8080/
~~~

Kết quả kỳ vọng:

~~~text
hello-from-api
~~~

Vì hai container cùng user-defined bridge, DNS nội bộ phân giải `localhost010-api` sang địa chỉ của server. Chúng giao tiếp qua **container port 8080**, không cần `-p` trên server.

### Bước 5 — Từ client, cố tình gọi sai localhost

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 sh -c \
  'if wget -T 3 -qO- http://127.0.0.1:8080/; then echo "UNEXPECTED: client loopback has a server"; else echo "EXPECTED: localhost belongs to client"; fi'
~~~

Kết quả kỳ vọng là:

~~~text
EXPECTED: localhost belongs to client
~~~

Bạn có thể thấy thêm thông báo `connection refused` từ `wget`. **Đây là lỗi được cố ý tạo ra trong lab**, minh họa rằng container client không chạy server ở `127.0.0.1:8080` dù server khác ở cùng network.

### Bước 6 — Xem container tự gọi localhost của chính nó

~~~bash
docker exec localhost010-api python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode().strip())'
~~~

Kết quả kỳ vọng:

~~~text
hello-from-api
~~~

So sánh Bước 5 và Bước 6: chuỗi `127.0.0.1:8080` giống nhau, nhưng **chủ thể gọi nằm ở hai network namespace khác nhau**.

## 15. Lab mở rộng: server bind `127.0.0.1` ngay trong container

### Bước 1 — Tạo container server thứ hai chỉ listen loopback

~~~bash
docker run -d --name localhost010-loopback \
  --network localhost010-net \
  --publish 127.0.0.1:18081:8081 \
  python:3.12-alpine sh -c \
  'printf "loopback-only\n" > /tmp/index.html; exec python -m http.server 8081 --bind 127.0.0.1 --directory /tmp'
~~~

Server có port publish `18081→8081`, nhưng **chỉ bind `127.0.0.1:8081` bên trong container**.

### Bước 2 — Tự gọi trong chính namespace server

~~~bash
docker exec localhost010-loopback python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8081/").read().decode().strip())'
~~~

Kết quả:

~~~text
loopback-only
~~~

### Bước 3 — Thử từ container khác theo DNS

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 sh -c \
  'if wget -T 3 -qO- http://localhost010-loopback:8081/; then echo UNEXPECTED; else echo EXPECTED-UNREACHABLE; fi'
~~~

Kết quả kỳ vọng là `EXPECTED-UNREACHABLE`. Server không listen trên địa chỉ bridge của nó.

### Bước 4 — Thử từ host qua cổng đã publish

Trên Docker Engine **local**:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18081/
~~~

Kết nối thường thất bại dù `docker port localhost010-loopback` báo có mapping. Nguyên nhân là **socket server bind sai interface trong namespace container**, không phải Docker quên tạo host port mapping.

**Bài học:** `-p` không sửa ứng dụng chỉ lắng nghe loopback trong container. Muốn client bên ngoài namespace truy cập, hãy cấu hình server listen địa chỉ interface container phù hợp, thường là `0.0.0.0` cho IPv4, và giới hạn truy cập bằng network/port policies.

## 16. Lab publish đúng cách: so sánh host và network nội bộ

### Bước 1 — Tạo một server khác có host port mapping

~~~bash
docker run -d --name localhost010-pub \
  --network localhost010-net \
  --publish 127.0.0.1:18080:8080 \
  python:3.12-alpine sh -c \
  'printf "published-server\n" > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp'
~~~

### Bước 2 — Từ host

~~~bash
docker port localhost010-pub
curl -i http://127.0.0.1:18080/
~~~

Nội dung phản hồi kỳ vọng là `published-server`.

### Bước 3 — Từ container client

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 wget -qO- http://localhost010-pub:8080/
~~~

Container client không cần biết host port 18080: nó gọi trực tiếp **service name + container port 8080**. Đây là cách giảm phụ thuộc vào port mapping khác nhau giữa laptop, CI và staging.

### Bước 4 — Kiểm chứng hai đường đi độc lập

| Nơi phát request | URL | Cơ chế |
| --- | --- | --- |
| Host local | `http://127.0.0.1:18080/` | Host loopback → Docker port forwarding → container port 8080. |
| Container cùng network | `http://localhost010-pub:8080/` | Embedded DNS → địa chỉ bridge container → port 8080. |
| Container client gọi localhost | `http://127.0.0.1:8080/` | Vẫn là loopback riêng của client; không tới server. |

Nếu Docker Engine nằm trên remote host, dòng đầu phải được kiểm tra **từ đúng host đó**, không phải từ laptop chạy Docker CLI.

## 17. Lab nâng cao: chia sẻ network namespace để localhost hoạt động

Chỉ thực hiện khi `localhost010-api` từ lab chính vẫn đang chạy:

~~~bash
docker run --rm \
  --network container:localhost010-api \
  alpine:3.21 wget -qO- http://127.0.0.1:8080/
~~~

Kết quả mong đợi:

~~~text
hello-from-api
~~~

Đây là **ngoại lệ được tạo có chủ đích**: container Alpine giờ dùng chung network namespace của `localhost010-api`, nên `127.0.0.1:8080` thật sự chỉ tới server của namespace chung.

So sánh:

| Cách chạy container client | Có chung Docker network? | Có chung network namespace? | `localhost` của client gọi API? |
| --- | --- | --- | --- |
| `--network localhost010-net` | Có. | **Không.** | Không. |
| `--network container:localhost010-api` | Dùng network stack của API. | **Có.** | Có, nếu API đang listen loopback/cổng tương ứng. |

Không dùng namespace sharing như cách “sửa nhanh mọi vấn đề localhost” trong production: nó thay đổi phạm vi cô lập và cách quản lý port/process giữa các container. Với service thông thường, DNS tên service trên network riêng dễ vận hành hơn.

## 18. Dọn đúng tài nguyên của bài thực hành

Các container chạy nền của lab:

~~~bash
docker ps -a --filter name=localhost010-
docker network inspect localhost010-net
~~~

Nếu đã tạo đủ ba server và xác nhận **chúng thực sự thuộc bài lab**, dừng/xóa:

~~~bash
docker stop localhost010-api localhost010-loopback localhost010-pub
docker rm localhost010-api localhost010-loopback localhost010-pub
docker network rm localhost010-net
~~~

Nếu chỉ hoàn thành một phần, chỉ xóa những tài nguyên mình **đã thực sự tạo**. Docker có thể từ chối xóa network khi container còn kết nối; khi đó kiểm tra endpoint/container, không cưỡng ép dọn mạng dùng chung.

**Không cần `docker system prune`**. Cũng không cần xóa image `alpine`/`python` vì image có thể được nhiều bài lab hoặc workload khác sử dụng.

## 19. Chẩn đoán bằng Docker CLI theo từng tầng

Một quy trình kiểm tra hiệu quả nên bắt đầu **từ bên trong container phát request** thay vì chỉ thử host.

### 19.1. Xác nhận Docker Engine/context

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
~~~

Nếu remote context, cả port publish và network thuộc remote daemon. Không tự giả định `localhost` của laptop là localhost của Engine.

### 19.2. Xác nhận service vẫn chạy

~~~bash
docker ps -a
docker logs --tail 40 TEN_CONTAINER
docker container inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' TEN_CONTAINER
~~~

Thay `TEN_CONTAINER` bằng tên hợp lệ. `docker run -d` trả ID không bảo đảm server đã ready; xem log và kiểm tra bằng request thực.

### 19.3. Xác nhận listen address, port và network

~~~bash
docker container inspect --format 'Ports={{json .NetworkSettings.Ports}}' TEN_CONTAINER
docker container inspect --format 'Networks={{json .NetworkSettings.Networks}}' TEN_CONTAINER
docker network inspect TEN_NETWORK
docker port TEN_CONTAINER
~~~

`docker port` chỉ cho biết **host mapping**, không chứng minh process đang listen đúng port bên trong. Tùy base image, `ss`/`netstat` có thể không có sẵn; dùng log, công cụ debug tạm hoặc một client HTTP thích hợp.

### 19.4. Kiểm tra DNS và kết nối từ đúng nơi

Trên user-defined bridge có server tên `api` và port 8080:

~~~bash
docker run --rm --network TEN_NETWORK \
  alpine:3.21 sh -c 'cat /etc/resolv.conf; wget -T 3 -S -O - http://api:8080/'
~~~

Đây là **mẫu**: thay network/tên service. Nếu DNS tên không phân giải, kiểm tra container có cùng network không, tên/alias có đúng không. Nếu DNS phân giải nhưng kết nối từ chối, tập trung vào **server listen address/port và trạng thái tiến trình**.

### 19.5. Kiểm tra host publishing khi cần

~~~bash
docker port TEN_CONTAINER
curl -v http://127.0.0.1:HOST_PORT/
~~~

`HOST_PORT` là placeholder, không phải chuỗi để chạy nguyên xi. Chỉ test từ host có mapping hoặc một client mạng được cấp quyền. Với Docker Desktop, proxy/VPN/firewall/backend có thể bổ sung yếu tố; với remote Engine, loopback laptop không tự liên quan mapping trên remote.

## 20. Diễn giải lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm chứng và xử lý |
| --- | --- | --- |
| API báo `connection refused 127.0.0.1:5432` nhưng database container chạy | API gọi loopback của chính API. | Dùng `db:5432` trên Compose/user-defined network; kiểm tra network chung và cấu hình DB. |
| Từ chính container curl localhost thành công, từ container khác thất bại | Server chỉ bind `127.0.0.1` trong container. | Kiểm tra listen address; bind interface container phù hợp. |
| `docker port` có mapping nhưng host curl thất bại | Process không listen, sai container port hoặc container chưa ready. | `docker logs`, test trong container và qua DNS nội bộ trước. |
| Host truy cập được `localhost:18080`, container khác gọi `localhost:18080` thất bại | Localhost trong container không phải host. | Dùng tên service/port container, hoặc host gateway khi thực sự cần host. |
| `Could not resolve host: db` | Không cùng user-defined network, sai service name/alias hoặc DNS lỗi. | `docker network inspect`, Compose config, kiểm tra tên và namespace. |
| Gọi `db:15432` không được dù host dùng cổng 15432 | 15432 là **host port**, còn database trong container listen 5432. | Container-to-container dùng `db:5432`. |
| `host.docker.internal` không phân giải trên Linux Engine | Không phải môi trường có hostname Desktop tích hợp. | Dùng `--add-host host.docker.internal:host-gateway` nếu Engine hỗ trợ. |
| `host.docker.internal` phân giải nhưng kết nối bị từ chối | Host server chỉ bind loopback không tương thích đường tới gateway, firewall chặn hoặc sai port. | Kiểm tra host listen interface và firewall/route; không mở mọi interface tùy tiện. |
| `docker run --network host -p ...` không có mapping | Host mode không dùng `-p` như bridge mode. | Dùng cổng mà app tự listen, kiểm tra xung đột port và platform support. |
| `--network host` trên Docker Desktop không hoạt động như Linux native | Tính năng chưa bật/không hỗ trợ hoặc giới hạn L4. | Kiểm tra Desktop version/settings và loại workload; cân nhắc bridge. |
| Hai container cùng network nhưng localhost vẫn tách biệt | “Cùng network” không phải “cùng network namespace”. | Dùng DNS tên service; chỉ dùng namespace sharing khi kiến trúc yêu cầu. |
| Browser của người dùng gọi `localhost` nhưng API production không được tìm thấy | Localhost trong browser là máy của người dùng. | Dùng domain/API URL phù hợp, reverse proxy và chính sách CORS/TLS. |
| `localhost` đôi khi lỗi nhưng `127.0.0.1` chạy | DNS chọn IPv6 `::1` trong khi service chỉ bind IPv4 hoặc ngược lại. | Kiểm tra `curl -4`/`curl -6`, listen socket và IPv6 config. |
| Port publish ra ngoài LAN ngoài ý muốn | Dùng `-p 8080:80` mà không chỉ định host IP, firewall/policy chưa phù hợp. | Bind host loopback khi chỉ dùng local; kiểm tra network exposure. |
| `--network none` không gọi được DNS/Internet | Container không có tuyến/interface bridge ra ngoài. | Dùng network phù hợp nếu ứng dụng thực sự cần kết nối. |
| Lệnh `curl localhost` trên laptop không tới remote container | Docker context trỏ tới daemon từ xa; publish ở remote host. | Dùng endpoint remote được cấp phép hoặc tunnel phù hợp của hạ tầng. |

### Chọn nguyên nhân theo loại lỗi

- **DNS error** (`name not resolved`): nghĩ tới tên service/network/alias trước.
- **Connection refused**: đã có đường tới đích nhưng không có socket nhận ở IP/port đó hoặc chính sách phản hồi từ chối; kiểm tra bind và cổng.
- **Timeout**: có thể do route, firewall, network policy, service không phản hồi hoặc proxy; cần đối chiếu từ từng điểm truy cập.
- **HTTP 404/500**: TCP đã kết nối tới một web server, nhưng ứng dụng/path/dependency có lỗi; không phải mặc định là vấn đề `localhost`.
- **TLS/certificate error**: kiểm tra hostname, CA và endpoint thực tế; không dùng HTTP/insecure mode để né cảnh báo trong production.

## 21. Case study: API và PostgreSQL chạy Compose nhưng không kết nối được

Một dự án Compose có hai service `api` và `db`. Lập trình viên dùng connection string trên host:

~~~text
postgresql://app:***@localhost:5432/appdb
~~~

Sau khi chuyển API vào container, log báo:

~~~text
connect ECONNREFUSED 127.0.0.1:5432
~~~

**Phân tích:**

1. Chuỗi `localhost` được client PostgreSQL bên trong **container API** phân giải thành loopback API.
2. PostgreSQL chạy **trong container db khác**, không có process Postgres ở loopback API.
3. Nếu hai service cùng Compose default network, tên `db` được DNS nội bộ đăng ký.
4. Vì vậy host database mà API cần gọi là `db`, với **container port 5432**, không phải host port.

**Sửa cấu hình ứng dụng** (ví dụ):

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
  db:
    image: postgres:18
    environment:
      POSTGRES_PASSWORD: use-a-secret-in-real-deployments
~~~

Đây là ví dụ giải thích networking, **không phải hệ thống production**. Ngoài hostname, API còn phải xử lý credentials an toàn, database readiness, migration, retry/backoff và volume/backup nếu dữ liệu quan trọng.

**Bằng chứng cần thu thập:** `docker compose config`, danh sách service/network, log DB, kết quả DNS lookup từ API, lệnh test TCP tới `db:5432` và kiểm tra user/password. Sửa `localhost` không tự giải quyết lỗi database chưa ready hoặc xác thực sai.

## 22. Case study: web frontend chạy container nhưng trình duyệt không gọi được API

Giả sử một frontend được build và phục vụ qua Nginx container. Trong mã JavaScript phía browser:

~~~javascript
fetch("http://localhost:8080/api/items")
  .then((response) => response.json())
  .then((items) => console.log(items));
~~~

Ứng dụng mở thành công khi chạy browser ngay trên máy phát triển có một API ở port 8080. Nhưng khi người dùng truy cập từ máy khác, request `localhost:8080` đi tới **máy người dùng**, không phải host chạy Nginx hoặc container API.

**Cách thiết kế thường dùng:**

- Cấu hình API URL là một domain/endpoint mà **browser người dùng** có thể truy cập.
- Hoặc phục vụ API qua cùng origin/reverse proxy và dùng relative path như `/api/items`.
- Dùng HTTPS/TLS, authentication và cấu hình CORS phù hợp với kiến trúc.
- Phân biệt rõ cấu hình **frontend code chạy trong browser** với cấu hình **backend process chạy trong container**.

Một reverse proxy có thể chuyển `/api` sang `api:8080` **ở bên trong Compose network**, còn browser chỉ cần gọi `https://app.example.org/api/...`. Tên `api` thuộc DNS nội bộ Docker và thường không được browser người dùng phân giải trực tiếp.

## 23. An toàn mạng: localhost không thay thế phân đoạn và xác thực

Một số nguyên tắc vận hành quan trọng:

- **Bind host port vào loopback** khi chỉ cần truy cập từ chính máy lab; nếu cần người dùng từ xa, thiết kế reverse proxy/TLS và firewall.
- **Không publish database không cần thiết**; service-to-service trong network riêng thường dùng container port.
- **Không coi bridge network là ranh giới bảo mật tuyệt đối**: kiểm soát network membership, service credentials, firewall và chính sách truy cập.
- **Không dùng `--network host` chỉ để tránh sửa URL**: host networking giảm cô lập, có thể tạo xung đột port và khác biệt nền tảng.
- **Không dùng `host.docker.internal` làm hostname mặc định của container-to-container**: phụ thuộc môi trường host và thường tạo vòng qua port publishing không cần thiết.
- **Không đưa secret thật vào ví dụ Compose/URL trong repository**: dùng secret store, Docker secrets hoặc cơ chế phù hợp khi triển khai.
- **Không tắt firewall/TLS/SELinux/đặc quyền host để sửa “connection refused”** nếu chưa kiểm tra process listen và đích gọi.
- **Không tin duy nhất vào `EXPOSE` hoặc trạng thái `Up`**: thực hiện request từ đúng vị trí mạng, đọc log và kiểm chứng identity của endpoint.

**Ghi chú về Docker Engine cũ:** Một số phiên bản trước 28.0.0 có hành vi làm các host cùng mạng L2 có thể truy cập port publish lên loopback. Với dữ liệu nhạy cảm, cần cập nhật Engine và có nhiều lớp kiểm soát, không chỉ dựa vào chuỗi `127.0.0.1` trong `-p`.

## 24. Bài tập tự đánh giá

**Câu 1.** Hai container A và B cùng network `app-net`. Trong A, `curl 127.0.0.1:8080` có tự gọi web server ở B không?

*Gợi ý:* Không. Localhost của A là loopback A. Dùng hostname B/port container trên network.

**Câu 2.** Vì sao server bind `127.0.0.1:8080` trong container có thể chạy được với `docker exec CONTAINER curl localhost:8080` nhưng host `curl localhost:18080` thất bại dù đã `-p 18080:8080`?

*Gợi ý:* Docker port publishing chuyển tới interface/địa chỉ container, không biến socket chỉ bind container-loopback thành socket trên bridge interface.

**Câu 3.** `EXPOSE 5432` có tự khiến database accessible từ laptop không?

*Gợi ý:* Không. Đây là metadata của image; cần service listen và con đường network được cho phép.

**Câu 4.** Trong Compose, service `api` muốn gọi `db` đang listen 5432 và host đã publish `15432:5432`. API nên dùng cổng nào?

*Gợi ý:* `db:5432` vì giao tiếp trực tiếp trong Compose network, không dùng host port 15432.

**Câu 5.** `host.docker.internal` dùng khi nào?

*Gợi ý:* Khi container cần gọi **service thực sự chạy trên host**, không phải service container khác; điều kiện phụ thuộc Desktop hoặc host-gateway.

**Câu 6.** `host.docker.internal` trên Linux Engine được thêm bằng `host-gateway` có đồng nghĩa `127.0.0.1` của host không?

*Gợi ý:* Không. Nó thường ánh xạ địa chỉ gateway được Engine cấu hình; host service phải listen ở địa chỉ phù hợp.

**Câu 7.** Với `--network host` trên Docker Engine Linux, `localhost` có trỏ đến cùng namespace với host không? Và `-p` có còn cần không?

*Gợi ý:* Có chung network namespace; `-p` không cần/hữu dụng như bridge mode.

**Câu 8.** Vì sao không thể áp dụng mọi đặc tính Linux native host networking cho Docker Desktop?

*Gợi ý:* Docker Desktop có cơ chế tích hợp với host OS/VM, tính năng opt-in và giới hạn layer 4/TCP/UDP.

**Câu 9.** Hai container cùng user-defined network có thể cùng listen port 8080 không?

*Gợi ý:* Có, nếu có network namespace riêng; chỉ trùng **host published port** hoặc cùng namespace mới có thể gây tranh chấp socket.

**Câu 10.** Một người dùng ở máy B mở trang web từ server A rồi JavaScript gọi `http://localhost:8080`. Địa chỉ đó thuộc máy nào?

*Gợi ý:* Máy B (trình duyệt), không phải server A hoặc container API ở A.

**Câu 11.** `curl http://localhost:8080` báo lỗi nhưng `curl http://127.0.0.1:8080` chạy. Bạn nên kiểm tra gì?

*Gợi ý:* `localhost` có thể ưu tiên `::1`, còn server chỉ listen IPv4; kiểm tra resolver/IPv6.

**Câu 12.** Một service ghi `DB_HOST=localhost` vẫn hoạt động khi được đóng gói trong cùng một Pod/sidecar dùng chung namespace với database. Có mâu thuẫn với quy tắc Docker không?

*Gợi ý:* Không. Quy tắc dựa vào **network namespace**, không dựa vào số container. Nếu hai process cố ý chia sẻ namespace thì localhost có thể kết nối.

## 25. Checklist chẩn đoán nhanh trước khi sửa ứng dụng

- [ ] Biết request được tạo **trên host, trong container nào hay trong browser người dùng**.
- [ ] Xác định Docker context/Engine và Docker Desktop/Linux native đang dùng.
- [ ] Xác định tiến trình đích: **cùng namespace**, **container khác**, hay **host**.
- [ ] Phân biệt hostname `localhost` với địa chỉ bridge và tên service nội bộ.
- [ ] Kiểm tra service có đang listen không, ở **IP nào và port nào**.
- [ ] Nếu container-to-container, chúng có **chung user-defined network** và DNS tên/alias đúng không?
- [ ] Nếu host-to-container, `-p` có đúng **host IP:host port:container port** và Engine đúng máy không?
- [ ] Nếu container-to-host, có `host.docker.internal`/`host-gateway` thích hợp và firewall/listen address cho phép không?
- [ ] Nếu dùng `--network host` hoặc namespace sharing, đã hiểu đây là **ngoại lệ** với hạn chế nền tảng chưa?
- [ ] Kiểm tra thử `127.0.0.1` so với `::1` khi `localhost` thất bại không ổn định.
- [ ] Đọc logs và thực hiện request từ **đúng namespace của client**.
- [ ] Kiểm tra rủi ro công khai port/credential trước khi mở rộng bind address hay quyền mạng.

## 26. Tổng kết

**Giới hạn của `localhost` không dựa vào tên container hay tên máy, mà dựa vào network namespace của process tạo kết nối.** Trong mô hình Docker bridge thông thường, mỗi container có loopback riêng; các container cùng network giao tiếp bằng IP/DNS nội bộ chứ không dùng `localhost` của nhau. Host muốn vào container thường dùng port publishing; container muốn gọi service chạy trên host có thể cần `host.docker.internal` hoặc host gateway đúng nền tảng.

Những ngoại lệ như **host networking** và **chia sẻ network namespace** phải được cấu hình chủ động, không phát sinh chỉ vì các service cùng Compose project. Hãy luôn tự hỏi: **ai gọi → gọi ai → ở network namespace nào → tên/IP phân giải ra sao → service bind ở đâu → port được định tuyến như thế nào**. Trả lời tuần tự những câu hỏi này giúp giải quyết phần lớn lỗi Docker networking mà không cần dùng `--privileged`, mở port bừa bãi hoặc bỏ qua chính sách bảo mật.

## Tài liệu tham khảo chính thức

- [Docker Docs — Container networking](https://docs.docker.com/engine/network/): tổng quan network namespace, drivers và kết nối container.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge và DNS theo tên container.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host bind, publish và cảnh báo về loopback trên Engine cũ.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): Linux host network và các giới hạn trên Docker Desktop.
- [Docker Docs — None network driver](https://docs.docker.com/engine/network/drivers/none/): container không kết nối mạng ngoài.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): DNS service, container port và host port.
- [Docker Docs — Docker Desktop networking how-tos](https://docs.docker.com/desktop/features/networking/networking-how-tos/): `host.docker.internal`, gateway và kết nối tới host.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): luồng publish port và network trong Desktop.
- [Docker Docs — docker run](https://docs.docker.com/reference/cli/docker/container/run/): `--network`, `--publish` và network mode.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `network_mode`, `ports` và service config.
