# Kiểm tra dịch vụ bằng `docker compose ps`, `logs` và yêu cầu truy cập thực tế

## Mục tiêu bài học

Sau khi dựng ứng dụng Compose đầu tiên, việc thấy lệnh `docker compose up -d` kết thúc thành công **chưa đủ để kết luận ứng dụng hoạt động đúng**. Bài này hướng dẫn xác minh theo ba lớp:

1. **Container và service:** `docker compose ps` cho biết từng container đã được tạo, đang chạy, đã thoát hay có trạng thái health như thế nào.
2. **Quá trình xử lý:** `docker compose logs` cho biết dịch vụ khởi động ra sao, có lỗi cấu hình, phụ thuộc hoặc kết nối nào xuất hiện.
3. **Kết quả từ người sử dụng:** yêu cầu HTTP bằng `curl` hoặc trình duyệt chứng minh cổng đã được publish, ứng dụng nhận request và trả về dữ liệu mong đợi.

Bạn cũng sẽ biết cách dùng `docker compose exec` để khoanh vùng lỗi kết nối nội bộ, hiểu giới hạn của healthcheck và lập quy trình kiểm tra có thể lặp lại trong môi trường phát triển hoặc kiểm thử tích hợp.

> Phạm vi thực hành: Docker Compose v2 (lệnh `docker compose`), Docker Engine đang chạy, máy có thể tải image từ registry. Lệnh ví dụ chạy tại thư mục chứa `compose.yaml`. Trên Windows PowerShell, có thể dùng `curl.exe` thay `curl` để tránh alias `curl` trong một số phiên bản PowerShell.

## 1. Dựng ứng dụng hai service có thể kiểm tra đầu cuối

Để việc kiểm tra có ý nghĩa, ta dùng một stack nhỏ gồm:

- **`web`:** Nginx nhận HTTP từ máy người dùng ở `127.0.0.1:8080`, có endpoint `/healthz` và chuyển tiếp yêu cầu `/` tới API.
- **`api`:** image `traefik/whoami` trả về thông tin request và hostname của container, giúp xác nhận request đã đi qua mạng nội bộ Compose.
- **`appnet`:** mạng riêng để `web` truy cập `api` bằng hostname `api`. Chỉ `web` publish cổng ra máy host.

~~~mermaid
flowchart LR
    Client["Trình duyệt / curl<br/>127.0.0.1:8080"] -->|"HTTP"| Web["web: Nginx<br/>cổng 80"]
    Web -->|"/healthz trả lời tại web"| Health["HTTP 200 ok"]
    Web -->|"/ chuyển tiếp tới api:80"| Api["api: whoami<br/>cổng 80"]
    Api -->|"Hostname + thông tin request"| Web
~~~

Tạo cấu trúc thư mục sau bằng trình soạn thảo hoặc terminal:

~~~text
first-compose-check/
├── compose.yaml
└── nginx/
    └── default.conf
~~~

### 1.1. Tệp `compose.yaml`

~~~yaml
name: first-compose-check

services:
  api:
    image: traefik/whoami:v1.11.0
    networks:
      - appnet

  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - appnet
    depends_on:
      api:
        condition: service_started
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

networks:
  appnet:
~~~

Giải thích các dòng quan trọng:

| Thành phần | Chức năng cần kiểm tra |
|---|---|
| `services.api`, `services.web` | Hai service có tên riêng để lọc bằng `ps` và `logs`. |
| `ports` | Máy host truy cập Nginx qua cổng 8080; phần `127.0.0.1` chỉ cho phép truy cập từ máy host. |
| `networks.appnet` | Nginx truy cập API qua `http://api:80` bằng DNS nội bộ; API không cần publish port. |
| `volumes` của `web` | Gắn file cấu hình Nginx từ host vào container ở chế độ chỉ đọc (`:ro`). Đây là **bind mount**, không phải named volume dữ liệu lâu dài. |
| `depends_on: condition: service_started` | Compose khởi động `api` trước `web` nhưng **chưa cam kết API đã sẵn sàng trả lời HTTP**. |
| `healthcheck` | Docker kiểm tra endpoint nội bộ `/healthz` để đánh giá sức khỏe riêng của Nginx. |
| `${WEB_PORT:-8080}` | Có thể thay cổng host bằng biến `WEB_PORT`; mặc định là 8080. |

### 1.2. Tệp `nginx/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    access_log /dev/stdout;
    error_log /dev/stderr warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        proxy_pass http://api:80;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

`location = /healthz` trả lời trực tiếp từ Nginx. Còn `location /` gửi request tới `api`. Hai đường dẫn này rất hữu ích để phân biệt **Nginx vẫn hoạt động** với **toàn bộ chuỗi web → API hoạt động**.

Lưu ý: nếu `./nginx/default.conf` chưa tồn tại hoặc bị tạo nhầm thành thư mục, Docker có thể báo lỗi mount và container `web` không khởi động. Hãy tạo đúng **tệp** trước khi chạy.

## 2. Bước đầu: xem trạng thái bằng `docker compose ps`

Tại thư mục `first-compose-check/`, chạy:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

- `docker compose config` hiển thị bản cấu hình sau nội suy biến và kiểm tra cấu trúc Compose.
- `docker compose up -d` tạo mạng, tải image nếu cần và chạy service ở nền.
- `docker compose ps` hiển thị các container của project, trạng thái và cổng đã publish.

Ví dụ về **dạng** kết quả (tên container và cột hiển thị có thể khác theo phiên bản Compose):

~~~text
NAME                        SERVICE   STATUS              PORTS
first-compose-check-api-1   api       Up                  80/tcp
first-compose-check-web-1   web       Up (healthy)        127.0.0.1:8080->80/tcp
~~~

### Cách đọc các tín hiệu

| Thông tin trong `ps` | Ý nghĩa | Điều chưa thể kết luận |
|---|---|---|
| `Up` hoặc `running` | Tiến trình chính của container đang chạy. | Endpoint HTTP có thực sự trả lời hay không. |
| `Up (starting)` | Container có healthcheck, còn ở giai đoạn khởi động/đánh giá. | Chưa đủ cơ sở kết luận service hỏng. |
| `Up (healthy)` | Healthcheck khai báo đã thành công. | Các service phụ thuộc cũng khỏe hoặc nghiệp vụ đầu cuối chạy đúng. |
| `Up (unhealthy)` | Các lần thử healthcheck đã thất bại theo ngưỡng. | Nguyên nhân cụ thể; cần đọc logs và thử request. |
| `Exited (1)` hoặc mã khác | Tiến trình trong container đã kết thúc. | Phải đọc log để biết lỗi, mã thoát chỉ là đầu mối. |
| `127.0.0.1:8080->80/tcp` | Cổng 8080 trên host chuyển vào cổng 80 của `web`. | Đường dẫn HTTP mong đợi có trả về đúng dữ liệu hay không. |

Các lệnh điều tra tiếp theo:

~~~bash
docker compose ps -a
docker compose ps web
docker compose ps api
docker compose port web 80
~~~

`ps -a` bao gồm cả container đã thoát, hữu ích khi service biến mất khỏi `ps` mặc định. `docker compose port web 80` cho biết địa chỉ/cổng host thực tế đã gắn với cổng 80 của `web`.

**Phân biệt:** Với ví dụ trên, chỉ `web` được publish cổng. `api` có thể hiện `80/tcp` trong kết quả nhưng đó **không phải** cổng 80 đã mở trên host. Không thể kiểm tra API từ host bằng `http://127.0.0.1:80` trừ khi bạn chủ động khai báo port mapping.

## 3. Bước thứ hai: đọc logs để hiểu chuyện gì xảy ra

Dùng `logs` cho cả stack, theo service hoặc theo khung thời gian:

~~~bash
docker compose logs --tail=50
docker compose logs --tail=100 --timestamps web
docker compose logs --tail=100 --timestamps api
docker compose logs -f --tail=20 web api
~~~

- `--tail=50` hoặc `--tail=100` lấy các dòng gần nhất, tránh bị ngợp khi log dài.
- `--timestamps` thêm dấu thời gian để đối chiếu với lúc gửi request.
- `logs web` chỉ xem container thuộc service `web`; `logs api` chỉ xem `api`.
- `-f` theo dõi log mới liên tục. Nhấn `Ctrl+C` chỉ dừng việc xem log, **không dừng stack**.

Thông thường Nginx ghi thông tin khởi động, request vào **stdout** và lỗi vào **stderr**; Compose thu thập các luồng đó. Khi bạn gọi `/` hoặc `/healthz`, access log của `web` sẽ xuất hiện nếu cấu hình đang dùng đúng file ở trên.

Ví dụ rút gọn về access log (giá trị thời gian/IP có thể khác):

~~~text
web-1 | 172.XX.0.1 - - [..] "GET /healthz HTTP/1.1" 200 ...
web-1 | 172.XX.0.1 - - [..] "GET / HTTP/1.1" 200 ...
~~~

Nếu log `web` báo `host not found in upstream "api"`, hãy kiểm tra service `api` và mạng `appnet`. Nếu log báo `connect() failed ... while connecting to upstream`, Nginx đã nhận request nhưng không kết nối được tới tiến trình API tại địa chỉ cấu hình. Nếu log `api` cho thấy process thoát, lỗi cần xử lý nằm ở API trước tiên.

Một service có thể không in gì khi chạy bình thường; **log trống không tự chứng minh service lỗi**. Ngược lại, một dòng `listening` hoặc `started` cũng chưa chứng minh người dùng truy cập được ứng dụng. Cần đối chiếu với request thực tế.

## 4. Bước thứ ba: gửi yêu cầu HTTP thật

### 4.1. Kiểm tra Nginx bằng endpoint health

Trên máy host, thử:

~~~bash
curl -i http://127.0.0.1:8080/healthz
~~~

Kết quả mong đợi có dạng:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
...

ok
~~~

`-i` cho hiển thị cả HTTP response headers và body. Nếu dùng PowerShell có alias `curl`, chạy:

~~~powershell
curl.exe -i http://127.0.0.1:8080/healthz
~~~

Trạng thái `200` và body `ok` chứng minh rằng kết nối từ host tới Nginx qua port mapping hoạt động, đồng thời location `/healthz` trả lời đúng. Đây là phép thử cục bộ của **`web`**; nó chưa đi qua `api`.

Nếu đổi `WEB_PORT`, ví dụ tạo file `.env` với `WEB_PORT=8081` rồi chạy `docker compose up -d`, hãy đổi URL trong lệnh `curl` thành `http://127.0.0.1:8081/healthz`. Dùng `docker compose port web 80` để biết cổng đang publish, thay vì đoán.

### 4.2. Kiểm tra đường đi từ host qua web đến API

~~~bash
curl -i http://127.0.0.1:8080/
~~~

Kết quả mong đợi:

- Mã trạng thái HTTP `200 OK`.
- Body có thông tin do service `api` cung cấp, chẳng hạn dòng `Hostname: ...` và các thông tin request. Nội dung cụ thể thay đổi theo container.
- Log Nginx có request `GET / ... 200` tương ứng.

Bạn cũng có thể mở `http://127.0.0.1:8080/` trong trình duyệt. Cần nhìn **nội dung trả về** để xác minh API, không chỉ thấy trang đã tải. Với endpoint API của ứng dụng khác, thành công có thể là `201`, `204` hoặc response JSON đúng schema thay vì luôn là `200`.

**Vì sao cần cả hai URL?**

| Trường hợp | `GET /healthz` | `GET /` | Diễn giải |
|---|---|---|---|
| Stack hoạt động đúng | `200` | `200`, body từ `api` | Cả Nginx, port mapping và kết nối nội bộ web → API hoạt động. |
| API tắt hoặc chưa sẵn sàng | Có thể vẫn `200` | Thường `502 Bad Gateway` | Nginx tự khỏe nhưng chuỗi nghiệp vụ bị đứt tại upstream. |
| Web chưa chạy hoặc mapping sai | Không kết nối được | Không kết nối được | Chưa tới tầng HTTP xử lý ứng dụng. |
| Sai đường dẫn hoặc cấu hình route | Có thể `200` | Có thể `404` hoặc nội dung không mong đợi | HTTP đã có phản hồi nhưng route/ứng dụng chưa đúng. |

**Phân biệt lỗi kết nối với mã HTTP:** `curl: (7) Failed to connect` cho biết không kết nối TCP tới endpoint; `HTTP/1.1 502 Bad Gateway` cho biết máy khách đã nhận phản hồi HTTP từ Nginx nhưng upstream có vấn đề. Hai tình huống cần hướng điều tra khác nhau.

## 5. Khoanh vùng vấn đề mạng và service nội bộ

Khi host truy cập `/healthz` thành công nhưng `/` trả lỗi, kiểm tra từ **bên trong container `web`**:

~~~bash
docker compose exec web nginx -t
docker compose exec web wget -qO- http://api:80/
docker compose logs --tail=50 api web
~~~

- `nginx -t` kiểm tra cú pháp và khả năng tải cấu hình Nginx trong container đang chạy.
- `wget -qO- http://api:80/` gửi request qua mạng Compose từ `web` tới `api`, không đi qua port mapping host. Image `nginx:1.27-alpine` có BusyBox `wget` phục vụ phép thử này.
- `logs` giúp đối chiếu lỗi mà Nginx và API ghi lại trong cùng lần thử.

Nếu request **từ `web` tới `api`** thành công nhưng request **từ host tới `web`** thất bại, ưu tiên kiểm tra cổng publish, địa chỉ bind, công cụ HTTP trên host hoặc Nginx proxy config. Nếu request nội bộ cũng thất bại, ưu tiên kiểm tra `docker compose ps -a` cho `api`, DNS service `api`, mạng chung và service có thực sự lắng nghe trên port 80.

Docker Compose tự cung cấp DNS service trong các mạng chung; `api` không cần `ports` để `web` gọi được. Hostname `api` chỉ có ý nghĩa trong mạng Compose (hoặc nơi được cấu hình DNS tương ứng), không mặc nhiên phân giải được từ máy host.

### Quy trình chẩn đoán theo thứ tự

~~~mermaid
flowchart TD
    Start["docker compose up -d"] --> Ps["docker compose ps -a"]
    Ps --> Running{"web và api còn chạy?"}
    Running -->|Không| Logs["Đọc logs service lỗi<br/>sửa nguyên nhân khởi động"]
    Running -->|Có| Health["curl /healthz trên host"]
    Health --> Reach{"Có HTTP 200 và body ok?"}
    Reach -->|Không| Port["Kiểm tra port web 80,<br/>logs web, nginx -t"]
    Reach -->|Có| Request["curl / trên host"]
    Request --> Result{"Có phản hồi API đúng?"}
    Result -->|Có| Pass["Kiểm tra đầu cuối PASS"]
    Result -->|Không| Internal["exec web wget http://api:80/<br/>xem logs web và api"]
~~~

Đọc sơ đồ từ trên xuống: kết luận tại mỗi bước phải dựa trên **quan sát cụ thể**, không dựa vào việc `up -d` trả về exit code 0.

## 6. Tình huống thường gặp và hướng xử lý

| Triệu chứng | Kiểm tra đầu tiên | Cách xử lý phù hợp |
|---|---|---|
| `docker compose up -d` báo lỗi không bind được cổng 8080 | `docker compose port web 80` và thông báo lỗi khi khởi động | Đổi `WEB_PORT` sang cổng trống hoặc dừng tiến trình đang chiếm cổng. |
| `web` hiển thị `Exited` hoặc không xuất hiện | `docker compose ps -a`, `docker compose logs web` | Xác minh file `nginx/default.conf` tồn tại, đúng kiểu file và cấu hình Nginx hợp lệ. |
| `web` ở `Up (unhealthy)` | `docker compose logs web`, gọi `/healthz` | Kiểm tra healthcheck, cổng nội bộ 80 và endpoint thực có trả lời `200` hay không. |
| `/healthz` thành công nhưng `/` trả `502` | `docker compose logs web api` | Kiểm tra `api` còn chạy, cấu hình `proxy_pass http://api:80` và `wget` từ `web` tới `api`. |
| `curl` báo `Connection refused` | `docker compose ps`, `docker compose port web 80` | Xem web còn chạy không và URL host/port đã đúng chưa. |
| Kết quả là `404` hoặc trang không mong đợi | `curl -i` và `docker compose exec web nginx -t` | Kiểm tra đường dẫn request, routing và file config thật đang được mount vào Nginx. |
| Không thấy log của API dù gọi `/` | `docker compose logs web` rồi kiểm tra body response | Không phải mọi image đều ghi access log mỗi request; ưu tiên bằng chứng phản hồi và lỗi liên quan. |
| Đổi `compose.yaml` rồi `restart` nhưng port/biến vẫn cũ | `docker compose config`, `docker compose ps` | Chạy `docker compose up -d` để Compose áp dụng thay đổi có thể cần tạo lại container. |

### Thứ tự khởi động không đồng nghĩa ứng dụng sẵn sàng

Trong ví dụ, `depends_on.api.condition: service_started` chỉ yêu cầu container API được bắt đầu trước Nginx; nó không chờ API có thể trả lời HTTP. Healthcheck `web` chỉ gọi `/healthz` trong Nginx, nên `web` hoàn toàn có thể ở trạng thái `healthy` khi `api` không hoạt động.

Ở hệ thống thực tế, nếu cần chờ một dependency, hãy khai báo `healthcheck` phù hợp cho dependency đó, rồi dùng `depends_on: condition: service_healthy` khi khởi tạo. Dù vậy, các service vẫn cần timeout/retry vì dependency có thể mất kết nối **sau khi** hệ thống khởi động. Lệnh `ps` và healthcheck là tín hiệu vận hành, còn request nghiệp vụ là bằng chứng đầu cuối.

## 7. Vận dụng khi stack có database, volume, biến môi trường và secret

Trong ứng dụng đầu tiên ở trên chưa có database, secret hay named volume. Khi mở rộng Compose thành stack phát triển/kiểm thử tích hợp, giữ nguyên quy trình `ps → logs → request` và bổ sung phép kiểm tra tương ứng:

| Thành phần được thêm | Bằng chứng cần kiểm tra |
|---|---|
| Database | Service `db` đang chạy/healthy, log khởi tạo không có lỗi, và ứng dụng thực hiện **một truy vấn hoặc thao tác ghi/đọc thật** thành công. |
| Named volume lưu DB | Tạo dữ liệu thử, chạy `docker compose down` rồi `up -d`, xác nhận dữ liệu còn. **Không chạy `down -v`** nếu muốn giữ volume. |
| Biến môi trường | Dùng `docker compose config` kiểm tra giá trị nội suy cần thiết; lưu ý `.env` của Compose khác `env_file` truyền biến vào container. Không in secret ra terminal khi kiểm tra. |
| Secret gắn dạng file | Kiểm tra service được cấp đúng secret, đường dẫn file tồn tại và ứng dụng có quyền đọc; tránh hiển thị nội dung mật khẩu trong logs, lệnh test hoặc hình chụp màn hình. |
| Cache hoặc message queue | Service đang chạy chỉ là điều kiện đầu; kiểm tra lệnh `PING`, publish/consume hoặc một hành vi ứng dụng thực sự phụ thuộc vào service đó. |

Đối với kiểm thử tích hợp tự động, có thể đưa các bước kiểm tra vào script: `docker compose up -d`, chờ healthcheck hoặc retry request HTTP đến khi đạt điều kiện, chạy test, sau đó `docker compose down` trong khối dọn dẹp. Nếu cần giữ log khi test lỗi, thu `docker compose ps -a` và `docker compose logs` **trước** khi `down`. Không coi một lệnh `sleep` cố định là bằng chứng ứng dụng đã sẵn sàng.

## 8. Thực hành có tiêu chí đạt rõ ràng

### Bài A — Xác nhận ba lớp

Chạy tuần tự:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=30 web api
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
docker compose logs --tail=30 web
~~~

**Đạt** khi `web` và `api` đang chạy; `web` có trạng thái `healthy` sau giai đoạn khởi động; `/healthz` trả `200` với `ok`; request `/` trả body thông tin từ `api`; log `web` ghi nhận các request tương ứng. Trong lúc healthcheck còn `starting`, hãy kiểm tra lại sau một vài chu kỳ healthcheck.

### Bài B — Tạo lỗi có kiểm soát

Trong môi trường lab này, chạy:

~~~bash
docker compose stop api
docker compose ps -a
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
docker compose logs --tail=30 web api
~~~

Quan sát: `web` vẫn có thể `healthy` và `/healthz` vẫn `200`, trong khi `/` không còn trả lời đúng từ API (thường `502`). Điều này chứng minh tại sao chỉ kiểm tra `ps` hoặc một healthcheck đơn lẻ chưa đủ.

Khôi phục API và thử lại:

~~~bash
docker compose start api
docker compose ps
curl -i http://127.0.0.1:8080/
~~~

### Bài C — Kiểm tra khi thay đổi cổng

Thay `WEB_PORT` thành `8081` qua biến môi trường hoặc file `.env`, sau đó:

~~~bash
docker compose config
docker compose up -d
docker compose port web 80
~~~

Dùng URL đúng theo cổng mới trong `curl` hoặc trình duyệt. So sánh với kết quả khi vẫn dùng URL cũ. Mục tiêu là hiểu lỗi **không truy cập được cổng** có thể độc lập với trạng thái tiến trình trong container.

### Dọn dẹp sau thực hành

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container/network của project; trong ví dụ không có named volume. Nếu sau này thêm database với named volume, `down` thường giữ volume còn `down -v` sẽ xóa volume do project quản lý.

## Câu hỏi tự kiểm tra

1. `docker compose up -d` chạy thành công và `ps` cho thấy `web` đang `Up`. Có thể kết luận người dùng truy cập được trang chưa? Cần kiểm tra gì tiếp?
2. Vì sao `/healthz` trả `200` nhưng `/` vẫn có thể trả `502`?
3. Làm sao chứng minh service `web` kết nối được tới `api` khi `api` không publish bất kỳ cổng nào ra host?
4. Nếu request trên host báo `Connection refused`, bạn sẽ kiểm tra `ps`, `port` và `logs` theo thứ tự nào?
5. Khi thêm MariaDB vào stack, một lần `ps` báo `healthy` có đủ xác nhận dữ liệu được lưu bền vững sau khi tạo lại container không? Bạn sẽ thiết kế phép thử gì?

**Ghi nhớ:** `docker compose ps` mô tả **trạng thái container**, `docker compose logs` cung cấp **dấu vết xử lý**, còn HTTP request và thao tác nghiệp vụ thực tế xác minh **khả năng sử dụng ứng dụng**. Kết hợp cả ba mới cho kết quả kiểm tra đáng tin cậy đối với một stack Compose.

