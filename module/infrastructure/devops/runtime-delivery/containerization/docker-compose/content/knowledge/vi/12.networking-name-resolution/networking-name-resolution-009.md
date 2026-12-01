# Truy cập dịch vụ trên host bằng cơ chế phù hợp với môi trường chạy

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt rõ **container truy cập dịch vụ chạy trên host** với **host truy cập dịch vụ chạy trong container**; giải thích tại sao hai hướng không dùng cùng một địa chỉ.
- Giải thích ý nghĩa của `localhost`/`127.0.0.1` trong mạng container thông thường và biết khi nào phải dùng **tên service**, `host.docker.internal`, địa chỉ host có thể truy cập hoặc `network_mode: host`.
- Chọn cách truy cập host phù hợp với Docker Desktop trên macOS/Windows, Docker Engine Linux, WSL 2, CI hoặc Docker daemon từ xa.
- Dùng `extra_hosts` với giá trị `host-gateway` khi cần trên Linux, hiểu sự khác biệt giữa **phân giải tên**, **định tuyến**, **địa chỉ lắng nghe** và **tường lửa**.
- Thực hành kiểm tra đường đi container → host và host → container bằng HTTP, `docker compose config`, `run`, `ps`, `port` và lệnh kiểm tra mạng.
- Nhận diện các rủi ro bảo mật khi mở dịch vụ host ra mọi giao diện, chia sẻ network namespace hoặc phụ thuộc vào IP hardcode.

Bài thuộc chương **Mạng và phân giải tên** của module **DEVOPS_DOCKER_COMPOSE**. Module này hướng dẫn sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố lúc chạy. Kết nối tới một dịch vụ **không chạy trong Compose** — ví dụ database local, mock HTTP server, máy chủ debug hoặc proxy trên host — là nhu cầu phổ biến, nhưng cách kết nối phụ thuộc nền tảng và nơi Docker daemon thực sự chạy.

## 1. Câu hỏi đầu tiên: ai đang kết nối tới ai?

Hãy xác định **nguồn kết nối** và **đích kết nối** trước khi chọn địa chỉ.

```text
                     MÁY HOST / HỆ ĐIỀU HÀNH
           +----------------------------------------+
           | Trình duyệt                 Mock API   |
           | curl http://localhost:8080  :8765      |
           |       |                        ^       |
           +-------|------------------------|-------+
                   |                        |
          A: host -> container      B: container -> host
                   |                        |
           +-------v------------------------|-------+
           |         Docker / Compose network       |
           |  [web :80]      [api] -------+         |
           |                  |                     |
           |                  +----> [db :5432]     |
           +----------------------------------------+
```

Có **ba** trường hợp khác nhau:

| Hướng | Ví dụ | Cơ chế ưu tiên |
| --- | --- | --- |
| **A. Host → container** | Mở Nginx trong container từ trình duyệt trên máy đang chạy Docker Desktop/Engine | Khai báo `ports: ["127.0.0.1:8080:80"]`; trên host truy cập `http://127.0.0.1:8080`. |
| **B. Container → host** | Container gọi mock API đang chạy trên máy phát triển, cổng 8765 | Docker Desktop: `host.docker.internal:8765`; Linux Engine: tên được ánh xạ bằng `extra_hosts` và `host-gateway` hoặc địa chỉ host có thể kết nối. |
| **C. Container → container** | API gọi PostgreSQL trong cùng network Compose | Dùng **tên service** và cổng nội bộ, ví dụ `db:5432`, không vòng qua host port. |

**Chọn hướng C khi cả hai thành phần đều chạy trong Compose.** Chọn hướng B khi dịch vụ đích thật sự là một tiến trình ở **ngoài container trên host**. Không đổi mọi kết nối sang `host.docker.internal` chỉ vì thấy `localhost` không hoạt động.

Nguồn: [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) và [Publishing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/).

## 2. `localhost` mang nghĩa khác nhau theo network namespace

Trong một container bình thường được gắn vào bridge network Compose:

- `127.0.0.1` hoặc `localhost` là **loopback của chính container đó**.
- `http://localhost:8765` từ container **không mặc nhiên** gọi được HTTP server trên máy host.
- `localhost` của container `api` cũng **không** phải container `db`; nếu cùng network, ứng dụng gọi `db:5432`.
- IP container có thể đổi sau khi recreate. Tên service thường ổn định trong phạm vi network mà các service cùng tham gia.

Ví dụ:

```yaml
services:
  api:
    image: example/api
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"

  db:
    image: postgres:16-alpine
```

Mô hình trên chỉ minh họa **DNS giữa hai service**; `example/api` và cấu hình PostgreSQL chưa đủ để tự chạy. Compose mặc định tạo một network cho project, và hai container cùng network có thể nhận diện nhau bằng tên service.

Lệnh kết nối đúng **từ trong API** là kết nối đến `db:5432`. Bạn không cần `ports: ["5432:5432"]` để hai container trao đổi trên cùng network. Nếu ứng dụng dùng `localhost:5432`, nó sẽ thử tìm PostgreSQL trong **chính container API**, không phải service `db`.

### 2.1. `ports` không giải quyết mọi hướng kết nối

`ports` xuất bản cổng của **container ra phía host**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

Giải thích `127.0.0.1:8080:80`:

- `127.0.0.1`: địa chỉ của **host** mà Docker bind cổng xuất bản.
- `8080`: cổng host.
- `80`: cổng mà Nginx lắng nghe trong container.

Với Docker daemon local và port đang rảnh, trình duyệt trên host dùng `http://127.0.0.1:8080`. Một container khác trên cùng network dùng `http://web:80`. **Không** dùng `web:8080` nếu `8080` chỉ là host port.

Nếu bỏ phần IP như `"8080:80"`, Docker thường xuất bản cổng lên mọi giao diện của host, có thể làm ứng dụng truy cập được từ các máy khác tùy tường lửa và môi trường. Với môi trường học tập/local, bind `127.0.0.1` thường an toàn hơn.

`expose: ["80"]` hoặc `EXPOSE 80` trong Dockerfile **không tương đương** xuất bản cổng ra host.

## 3. Cách chọn địa chỉ theo nền tảng

| Môi trường thực tế | Container gọi một dịch vụ nằm trên đâu? | Giải pháp bắt đầu | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Docker Desktop, Linux containers trên macOS** | Ứng dụng chạy trên macOS host | `host.docker.internal:<port>` | Host server có lắng nghe và cho phép kết nối từ Docker Desktop không? |
| **Docker Desktop, Linux containers trên Windows** | Ứng dụng chạy trên Windows host | `host.docker.internal:<port>` | Firewall, quyền ứng dụng, backend WSL 2/Hyper-V, địa chỉ bind. |
| **Bash trong WSL 2 nhưng dùng Docker Desktop integration** | Dịch vụ thực sự chạy trên **Windows host** | Thử `host.docker.internal:<port>` từ container | Docker Desktop là daemon đích? Dịch vụ Windows có cho kết nối không? |
| **Bash trong WSL 2, dịch vụ chạy trong distro WSL** | Ứng dụng trong WSL distro cụ thể | Không giả định DNS tới Windows host trỏ được vào mọi distro | Kiểm tra topology WSL/network mode; cân nhắc đưa dịch vụ vào Compose. |
| **Docker Engine native trên Linux** | Tiến trình chạy trên chính Linux host của daemon | Ánh xạ `host.docker.internal=host-gateway` qua `extra_hosts` | Host bind IP nào? Firewall cho phép traffic từ bridge? |
| **Docker Engine rootless hoặc network tùy biến** | Dịch vụ trên host của daemon | Cơ chế gateway/DNS được môi trường hỗ trợ, xác minh thực nghiệm | Không dựa vào IP `172.17.0.1` hoặc khả năng host-gateway giống mặc định. |
| **Remote Docker context / CI daemon từ xa** | Dịch vụ trên máy **chạy Docker daemon**, không phải laptop gọi CLI | DNS/IP của daemon host hoặc dịch vụ có thể truy cập từ daemon network | `host` có nghĩa ở máy nào? Firewall, VPN, port và route có đúng không? |
| **Windows containers** | Dịch vụ trên Windows host hoặc mạng doanh nghiệp | Cơ chế networking dành cho Windows containers | Không sao chép máy móc ví dụ Linux/host network. |

**Câu hỏi quyết định:** lệnh `docker context show` có thể đang trỏ tới local Docker Desktop, một Engine Linux trong VM hoặc máy chủ từ xa. **Máy chạy Docker CLI không luôn là máy chạy Docker daemon.** Do đó “host” trong cấu hình mạng cần được xác định theo topology thực tế, không chỉ theo nơi mở terminal.

Tài liệu Docker Desktop khuyến nghị `host.docker.internal` cho kết nối container → host trên Desktop; Docker Engine Linux có cơ chế `host-gateway` với `extra_hosts`. Các cơ chế này **không phải một tiêu chuẩn DNS chung cho mọi runtime container**.

Nguồn: [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/), [Docker Desktop FAQ](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/general/) và [Compose networking](https://docs.docker.com/compose/how-tos/networking/).

## 4. Docker Desktop: dùng `host.docker.internal`

Trên Docker Desktop cho Linux containers, tên DNS đặc biệt **`host.docker.internal`** được cung cấp để container có thể tìm địa chỉ nội bộ thích hợp của host, thay vì hardcode một IP có thể đổi khi đổi Wi-Fi, VPN hoặc khởi động lại Docker Desktop.

Ví dụ ứng dụng API trong container phải gọi mock server ở host port 8765:

```yaml
services:
  api:
    image: example/api
    environment:
      MOCK_BASE_URL: "http://host.docker.internal:8765"
```

Ứng dụng `example/api` là minh họa: tiến trình trong image phải **thực sự đọc** `MOCK_BASE_URL` và gọi HTTP theo thiết kế của nó. Chỉ đặt biến môi trường không tự phát sinh request, không tự mở mạng.

### 4.1. Vì sao không dùng IP của Docker bridge trên Desktop?

Docker Desktop chạy Linux containers trong môi trường ảo hóa/mạng do Desktop quản lý. Địa chỉ gateway bridge trong VM **không nhất thiết là địa chỉ host macOS/Windows** mà bạn muốn truy cập. Hardcode `172.17.0.1` hoặc IP mạng private được thấy trong container thường thiếu tính di động, nhất là khi đổi version, VPN, WSL 2, network hoặc context.

`host.docker.internal` được thiết kế cho tình huống phát triển này; nó khác `gateway.docker.internal` (tên đặc biệt liên quan gateway của VM trên Docker Desktop). Hai tên không nên dùng hoán đổi nếu mục tiêu là dịch vụ thực trên host.

### 4.2. Có cần `extra_hosts` trên Desktop không?

Với Linux containers trên Docker Desktop được cấu hình bình thường, **không cần** `extra_hosts` để tạo tên `host.docker.internal`: Docker Desktop đã cung cấp tên này. Đừng thêm mapping IP cố định để “sửa” DNS vì có thể ghi đè cơ chế động.

Tài liệu Docker Compose cũng mô tả `host-gateway` và có thể dùng mapping nếu muốn một cấu hình gần giống giữa các môi trường, nhưng **không nên giả định điều đó cần thiết** trên Desktop. Hãy kiểm tra từ trong container trước khi thêm cấu hình.

### 4.3. Dịch vụ host vẫn phải thực sự nhận kết nối

Tên DNS phân giải được **không đồng nghĩa** HTTP server đã mở cổng. Kiểm tra:

1. Dịch vụ host có chạy và đúng port?
2. Dịch vụ có bind vào địa chỉ cho kết nối từ Docker Desktop không?
3. Host firewall, VPN, endpoint security hoặc proxy có chặn?
4. Có yêu cầu TLS, hostname ảo, authentication hoặc proxy đặc biệt không?

Một dịch vụ chỉ bind vào `127.0.0.1` trên host có thể hoạt động qua cơ chế forwarding của một số thiết lập Docker Desktop, nhưng **không nên suy ra điều tương tự trên Linux Engine native**. Nếu thất bại, kiểm tra bind address, port và khả năng kết nối bằng HTTP/TCP thực, không chỉ DNS.

## 5. Docker Engine Linux: `extra_hosts` với `host-gateway`

Trên Docker Engine Linux native, tên `host.docker.internal` không phải lúc nào cũng được cung cấp tự động như Docker Desktop. Compose cho phép khai báo thêm tên host vào cấu hình container:

```yaml
services:
  api:
    image: example/api
    extra_hosts:
      - "host.docker.internal=host-gateway"
    environment:
      MOCK_BASE_URL: "http://host.docker.internal:8765"
```

Ở đây:

- `extra_hosts` tạo mapping tên → IP trong hosts file của container, thường là `/etc/hosts` trên Linux.
- `host-gateway` là một **giá trị đặc biệt do Docker Engine xử lý**, không phải chuỗi hostname thông thường. Với thiết lập Linux mặc định, nó trỏ đến IP host trên default bridge (hoặc IP gateway được daemon cấu hình).
- `host.docker.internal` là nhãn bạn chọn cho ứng dụng; `extra_hosts` cho container biết IP đích ứng với nhãn đó.
- Cách viết `host.docker.internal=host-gateway` là cú pháp ngắn được Compose hỗ trợ; các ví dụ cũ thường dùng dấu hai chấm `host.docker.internal:host-gateway`.

**Điều cơ bản:** mapping tên thành IP **chỉ giải quyết bước tìm địa chỉ**. Nó **không** mở port, không khởi động HTTP server, không thay firewall và không bảo đảm service host đang lắng nghe trên giao diện mà container có thể tới.

### 5.1. Tại sao host service chỉ bind `127.0.0.1` thường không truy cập được trên Linux bridge?

Giả sử trên Linux host, HTTP server chỉ nghe:

```text
127.0.0.1:8765
```

Container trong bridge network gọi `host.docker.internal:8765`, tên được ánh xạ thành IP gateway của host **khác 127.0.0.1**. Gói tin đi đến IP gateway này, nhưng server **chỉ nghe tại loopback** nên có thể trả `connection refused` dù DNS/mapping hoàn toàn đúng.

Để thực sự nhận kết nối trên Linux Engine, có thể:

- Cấu hình server **bind đúng địa chỉ host có thể được container truy cập**, ví dụ địa chỉ gateway bridge tương ứng; kết hợp rule firewall giới hạn nguồn từ mạng container.
- Trong **lab ngắn và cách ly**, nếu không thể chọn gateway interface, bind tạm `0.0.0.0` nhưng phải hiểu điều này nghe **mọi giao diện IPv4** và có thể mở cho máy khác ngoài Docker; giới hạn bằng host firewall, không chạy với nội dung nhạy cảm, dừng ngay sau thử nghiệm.
- Nếu chỉ muốn một service trên host giao tiếp riêng với một container tool trên Linux và chấp nhận hệ quả bảo mật, cân nhắc `network_mode: host` (phần 7).

Đừng đổi host server sang `0.0.0.0` trong môi trường production chỉ để “cho container gọi được” mà chưa đánh giá exposure, TLS, authentication, firewall và phân đoạn mạng.

### 5.2. Vì sao không nên hardcode `172.17.0.1`?

Một số hướng dẫn lấy `172.17.0.1` — IP phổ biến của `docker0` khi Docker Engine Linux dùng bridge mặc định. Nhưng:

- Subnet gateway có thể được cấu hình lại; mạng user-defined thường có gateway khác.
- Docker rootless, Desktop, VM và remote daemon có topology khác.
- Docker context có thể trỏ sang daemon khác với host bạn đang nghĩ tới.
- Network với `internal: true` có thể không có đường đi đến host qua gateway như mạng bình thường.

`host-gateway` giảm việc hardcode IP, nhưng vẫn **phải kiểm tra kết nối thực tế**. Khi một dịch vụ được đưa vào Compose, tên service như `db` thường là giải pháp dễ tái tạo hơn truy cập qua host gateway.

Nguồn: [Compose networking — Custom DNS with extra_hosts](https://docs.docker.com/compose/how-tos/networking/) và [extra_hosts trong Compose Specification](https://docs.docker.com/reference/compose-file/services/#extra_hosts).

## 6. WSL 2, CI và remote context: xác định đúng “host”

### 6.1. WSL 2 với Docker Desktop

Trên Windows, người phát triển có thể mở Bash trong WSL 2 nhưng dùng Docker daemon của **Docker Desktop** thông qua tích hợp WSL. Khi đó:

- Container Linux thường dùng cơ chế DNS đặc biệt của Docker Desktop để tìm **Windows host**.
- Một HTTP server **chạy trong một distro WSL khác** không tự động trở thành “dịch vụ của Windows host” có thể truy cập với cùng địa chỉ và port.
- Network của WSL 2 phụ thuộc chế độ NAT/mirrored networking, Windows firewall, phiên bản WSL và chính sách máy.
- Nếu chủ động chạy Docker Engine **bên trong chính WSL distro**, không qua Docker Desktop, đây có thể là trường hợp **Linux Engine** theo mục 5.

Vì vậy đừng bắt đầu bằng cách sửa IP thủ công trong `/etc/hosts`. Trước tiên kiểm tra Docker context/daemon, dịch vụ nằm ở Windows hay WSL, sau đó test từ **bên trong container**. Nếu có thể, đưa mock service vào cùng Compose network và sử dụng tên service để loại bỏ phụ thuộc vào host.

### 6.2. Docker context từ xa

Giả sử bạn chạy `docker compose` trên laptop nhưng `docker context show` đang dùng Engine trên server `ci-runner-02`.

Trong trường hợp đó:

- `network_mode: host` (nếu hỗ trợ) chia sẻ mạng của **server chạy daemon**, không phải laptop.
- Mapping `host-gateway` trỏ về host/gateway theo **daemon remote**.
- `127.0.0.1` trong container bridge vẫn là **container**, không phải laptop.
- Dịch vụ `http://localhost:8765` đang chạy trên laptop sẽ **không tự động** được expose cho remote container.

Để remote container gọi dịch vụ trên laptop, cần mạng có thể định tuyến đến laptop, VPN/SSH tunnel/proxy đã được phê duyệt hoặc chạy dịch vụ test trên chính runner/Compose project. Không mặc định laptop có IP công khai hoặc mở firewall để phục vụ CI.

### 6.3. CI và integration test

Đối với CI:

1. Nếu mock API/Redis/PostgreSQL có thể chạy như một **service Compose**, hãy khai báo nó trong YAML và gọi qua **tên service**. Cách này dễ tái tạo nhất.
2. Nếu bắt buộc dùng dịch vụ chạy sẵn trên runner host, xác định host của **daemon thật** và cấu hình truy cập phù hợp; không lấy IP/mapping được lưu từ laptop developer.
3. Tách giá trị endpoint theo môi trường bằng biến không bí mật, ví dụ `HOST_API_URL`; xác minh endpoint khi test.
4. Dùng healthcheck/retry ở lớp ứng dụng nếu dịch vụ host cần thời gian khởi động. Compose `depends_on` không quản lý được một tiến trình ngoài project theo cùng cách với service Compose.
5. Không để mock host server mở cổng không cần thiết trên runner chia sẻ.

Ví dụ dịch vụ nhận endpoint qua biến:

```yaml
services:
  worker:
    image: example/worker
    environment:
      HOST_API_URL: "${HOST_API_URL:-http://host.docker.internal:8765}"
```

`example/worker` chỉ là image minh họa và không tự chạy được nếu không tồn tại. Việc cấp biến `HOST_API_URL` cũng chỉ có tác dụng nếu ứng dụng đọc và sử dụng nó.

## 7. `network_mode: host` là ngoại lệ, không phải giải pháp mặc định

Một lựa chọn trên **Docker Engine Linux** là để container dùng networking của host:

```yaml
services:
  probe:
    image: alpine:3.20
    network_mode: host
    command: ["wget", "-T", "5", "-qO-", "http://127.0.0.1:8765/health.txt"]
```

Trong chế độ host network của Linux Engine:

- Container không có network namespace riêng; `127.0.0.1` có thể tham chiếu loopback của **Docker daemon host**.
- **Không** sử dụng `ports` để ánh xạ; port publishing bị bỏ qua vì container dùng trực tiếp mạng host.
- Tên DNS service của network Compose thông thường **không hoạt động theo cơ chế bridge** trong service sử dụng host mode.
- Container có khả năng truy cập tài nguyên mạng của host rộng hơn; đây là thay đổi đáng kể về biên bảo mật.
- Không kết hợp `network_mode: host` với `networks:` của cùng service, vì hai cấu hình mâu thuẫn.

**Docker Desktop** có hỗ trợ host networking kể từ **4.34**, nhưng cần bật tính năng trong Settings; hỗ trợ trên Desktop có giới hạn ở lớp TCP/UDP và Linux containers, không đồng nhất mọi hành vi mạng cấp thấp với Linux Engine native. Không dùng host networking cho Windows containers theo hướng dẫn này.

**Khi nên cân nhắc:** công cụ kiểm tra mạng hệ thống, yêu cầu đặc biệt về port hoặc bài lab khép kín. Với ứng dụng đa service phát triển thông thường, bridge network + service DNS + cấu hình host endpoint tường minh dễ cô lập và quản lý hơn.

Nguồn: [Host network driver](https://docs.docker.com/engine/network/drivers/host/).

## 8. Bài thực hành: kiểm chứng container → host và host → container

Bài lab này dùng **HTTP server cực nhỏ trên host** và một container Alpine để thử kết nối. Nó tránh mật khẩu, không cần database và có thể chạy trên Docker Desktop hoặc Linux Engine với hai cấu hình mạng khác nhau.

### 8.1. Điều kiện và lưu ý bảo mật

Chuẩn bị Docker CLI có Compose plugin, Docker Engine/ Desktop hoạt động và có thể tải image `alpine:3.20` và `nginx:alpine`. Trên host cần Python 3 hoặc một HTTP server tương đương.

Dành riêng một thư mục chỉ chứa dữ liệu demo. **Không** chạy HTTP server từ thư mục home, thư mục dự án có `.env`/secret hay vùng chứa dữ liệu nội bộ: Python HTTP server phục vụ các file có trong thư mục được chọn.

Khi lab yêu cầu server bind `0.0.0.0`, đó là cấu hình minh họa để hỗ trợ Linux bridge, **không phải mặc định an toàn cho mọi máy**. Trên máy có mạng doanh nghiệp/LAN công cộng, ưu tiên bind **đúng IP host gateway** có thể truy cập từ container, chỉ mở firewall cho traffic test; nếu không kiểm soát được exposure, không chạy phần host HTTP server và chỉ làm bước kiểm tra tĩnh.

### 8.2. Tạo cấu trúc tệp thực hành

```text
host-access-lab/
├── compose.yaml
├── compose.linux.yaml
└── host-contents/
    └── health.txt
```

Tệp `host-contents/health.txt` chỉ có một dòng:

```text
host-service-ok
```

Tệp `compose.yaml`:

```yaml
name: host-access-lab

services:
  probe:
    image: alpine:3.20
    command:
      - wget
      - -T
      - "5"
      - -qO-
      - http://host.docker.internal:8765/health.txt
    networks:
      - lab_net

  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8089:80"
    networks:
      - lab_net

networks:
  lab_net:
```

Tệp `compose.linux.yaml` dành cho Linux Engine native:

```yaml
services:
  probe:
    extra_hosts:
      - "host.docker.internal=host-gateway"
```

Dù khai báo một network cho cả `probe` và `web`, hai đường truy cập vẫn khác:

- `probe` gọi **dịch vụ HTTP trên host** qua `host.docker.internal:8765`.
- Trình duyệt/HTTP client **trên host** gọi `web` qua `127.0.0.1:8089`.
- Nếu `probe` gọi `web`, nó nên dùng `http://web:80` qua `lab_net`.

### 8.3. Khởi động HTTP server trên host

Mở terminal đầu tiên tại **thư mục `host-contents`**, nơi chỉ có `health.txt`:

```bash
# Linux/macOS/WSL khi Python 3 khả dụng:
python3 -m http.server 8765 --bind 0.0.0.0
```

Trên Windows PowerShell, nếu Python được cài bằng Python Launcher:

```powershell
py -3 -m http.server 8765 --bind 0.0.0.0
```

**Cảnh báo:** `0.0.0.0` nghe trên mọi interface IPv4 của host. Chỉ dùng trên mạng lab được bảo vệ; bảo đảm không có file nhạy cảm trong thư mục này, giới hạn bằng firewall, và dừng bằng Ctrl+C sau phép thử. Trên **Linux Engine**, có thể thay `0.0.0.0` bằng **IP host gateway cụ thể** nếu đã xác minh interface; đó là lựa chọn an toàn hơn khi cần giới hạn giao diện lắng nghe.

Trong terminal thứ hai, xác minh HTTP server từ chính host:

```bash
curl http://127.0.0.1:8765/health.txt
```

Trên PowerShell dùng `curl.exe` nếu muốn đảm bảo gọi đúng executable HTTP client, thay vì alias:

```powershell
curl.exe http://127.0.0.1:8765/health.txt
```

Kỳ vọng:

```text
host-service-ok
```

Nếu từ host còn chưa truy cập được, hãy xử lý HTTP server/port/firewall trước, chưa cần thay cấu hình Compose.

### 8.4. Kiểm tra tĩnh bằng `docker compose config`

Chạy từ thư mục `host-access-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Kỳ vọng có hai service `probe` và `web`.

Với Linux Engine native:

```bash
docker compose -f compose.yaml -f compose.linux.yaml config --quiet
docker compose -f compose.yaml -f compose.linux.yaml config
```

Trong model sau merge của `probe`, hãy tìm `extra_hosts` gắn `host.docker.internal` với `host-gateway`. `config` chỉ xác minh **cấu hình được hiểu**, không chứng minh container thực sự truy cập host; phải thử runtime ở bước tiếp theo.

### 8.5. Docker Desktop: thử từ container về host

Với Docker Desktop đang chạy Linux containers:

```bash
docker compose run --rm probe
```

Kỳ vọng stdout có:

```text
host-service-ok
```

Không cần `compose.linux.yaml` vì Docker Desktop thường có sẵn DNS cho `host.docker.internal`.

Nếu báo lỗi, giữ nguyên file gốc và kiểm tra lần lượt HTTP server, port 8765, DNS, firewall/proxy và Docker context. Không nên thêm IP `172.17.0.1` ngẫu nhiên vào YAML chỉ để thử.

### 8.6. Docker Engine Linux: thử với host-gateway

Với Engine Linux native:

```bash
docker compose \
  -f compose.yaml \
  -f compose.linux.yaml \
  run --rm probe
```

Kỳ vọng cũng là `host-service-ok`. Nếu tên đã được ánh xạ nhưng HTTP vẫn lỗi, khả năng thường gặp là server chỉ bind `127.0.0.1`, firewall chặn traffic từ container network hoặc daemon chạy trong topology khác. Không kết luận DNS hỏng khi chỉ thấy `connection refused`.

Có thể xem mapping trong container Linux qua:

```bash
docker compose \
  -f compose.yaml \
  -f compose.linux.yaml \
  run --rm probe cat /etc/hosts
```

Tìm dòng chứa `host.docker.internal`. **Lưu ý:** mục `extra_hosts` được viết vào `/etc/hosts`, không phải nhất thiết là bản ghi DNS truyền thống. Vì vậy một phép thử `nslookup` riêng lẻ có thể không phản ánh chính xác cơ chế ánh xạ này.

### 8.7. Đảo chiều: host truy cập container Nginx

Từ thư mục `host-access-lab`, chạy:

```bash
docker compose up -d web
docker compose ps
docker compose port web 80
```

Trong terminal host:

```bash
curl http://127.0.0.1:8089/
```

Kỳ vọng HTML của trang mặc định Nginx nếu image có thể chạy bình thường. Điều này chứng minh **host → container thông qua `ports`**, khác hoàn toàn kết nối `probe → host`.

Thử thêm **container → container** khi `web` đang chạy:

```bash
docker compose run --rm probe wget -qO- http://web:80
```

Kỳ vọng nhận được HTML từ Nginx qua tên service `web` trên `lab_net`. Trong trường hợp này không cần host port 8089 hoặc `host.docker.internal`. Nếu chạy lab trên Linux Engine với file `compose.linux.yaml`, có thể thêm cùng `-f compose.yaml -f compose.linux.yaml`, nhưng không cần thiết cho đường đi `probe → web`.

### 8.8. Dọn tài nguyên

Trong thư mục lab:

```bash
docker compose down
```

Nếu trước đó dùng `docker compose -f compose.yaml -f compose.linux.yaml` cho một stack lâu dài, hãy dùng **cùng tập file và project name** khi dừng/dọn; bài này chạy `probe` dạng `run --rm` nên container thử sẽ tự xóa. Dừng Python HTTP server trên host bằng **Ctrl+C** trong terminal đầu tiên.

Lab không tạo named volume chứa dữ liệu lâu dài. Khi chuyển sang ứng dụng thật có PostgreSQL/Redis volume, không chạy `down -v` chỉ để giải quyết lỗi mạng.

## 9. Phân tích lỗi theo từng lớp: DNS, route, cổng và ứng dụng

Không có một loại “lỗi kết nối host” duy nhất. Kiểm tra đúng lớp giúp tránh sửa sai cấu hình.

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `bad address`, `Name or service not known` cho `host.docker.internal` | Tên chưa được cung cấp trên Linux Engine; dùng sai Docker daemon hoặc tên bị ghi đè. | Xem `docker context show`, `extra_hosts` trong `config` và `/etc/hosts` ở container Linux. |
| `nslookup` không tìm thấy host nhưng `/etc/hosts` có mapping | `extra_hosts` không nhất thiết tạo bản ghi DNS; `nslookup` thường truy vấn DNS riêng. | Kiểm tra kết nối TCP/HTTP thực tế; dùng công cụ đọc hosts hoặc resolver phù hợp với image. |
| DNS đúng nhưng `connection refused` | Không có tiến trình lắng nghe ở IP:port, server chỉ bind loopback hoặc port sai. | Kiểm tra host server đang chạy, bind address/port, và thử từ host trước. |
| `connection timed out` | Firewall, route, VPN, bridge isolation hoặc remote daemon không có đường đi. | Kiểm tra route/topology, firewall trên daemon host, proxy và network của container. |
| Từ host truy cập `localhost:8765` được nhưng container không được | Loopback của host khác loopback của container; trên Linux host server có thể chỉ bind `127.0.0.1`. | Dùng host alias/gateway phù hợp và lắng nghe ở interface có thể truy cập, hạn chế bằng firewall. |
| Docker Desktop dùng `172.17.0.1` không truy cập được host | Địa chỉ thuộc VM/bridge chứ không phải host mong muốn. | Dùng `host.docker.internal` và xác minh HTTP từ container. |
| Từ container gọi `localhost:8089` không đến Nginx | `8089` là cổng host, `localhost` là loopback container. | Nếu cùng Compose network, dùng `web:80`. |
| Từ host gọi `web:80` không resolve | DNS tên service chỉ nằm trong network Compose của container. | Dùng host port được publish: `127.0.0.1:8089` trên host local. |
| `docker compose port web 80` in địa chỉ/cổng khác | Project, file, host port hoặc mapping runtime khác dự kiến. | Xem `docker compose ps`, `config`, `-p`, `-f` và Docker context. |
| Container không ra ngoài được khi network `internal: true` | Network bị cấu hình cô lập khỏi kết nối bên ngoài. | Xem `networks` thực tế; chỉ mở đường cần thiết theo chính sách, không loại bỏ isolation bừa bãi. |
| WSL 2 gọi Windows server được nhưng không gọi dịch vụ trong distro WSL khác | Hai đích là hai namespace/topology khác nhau. | Xác định service chạy ở Windows hay WSL; test đường đi cụ thể, cân nhắc container hóa dependency. |
| CI dùng remote Engine không gọi được mock API trên laptop | “Host” của Docker daemon là runner server, không phải laptop người viết. | Đưa mock vào Compose, runner host hoặc endpoint mạng được phê duyệt. |
| `network_mode: host` kết nối được nhưng `ports` không hoạt động | Host networking bỏ qua port mapping. | Không kết hợp `ports` với host mode; đánh giá lại security và thiết kế network. |
| HTTP trả 401/403/404 dù TCP kết nối thành công | Request đã tới service nhưng sai authentication, path hoặc host header. | Kiểm tra ứng dụng, URL, HTTPS, token và routing; không cần sửa DNS nếu TCP/HTTP đã tới đích. |

### 9.1. Thứ tự chẩn đoán đề xuất

1. **Xác định mục tiêu**: service chạy trên host nào, port nào, HTTP/TCP/UDP nào?
2. **Xác định nguồn**: container nào, network Compose nào, Docker context/daemon nào?
3. **Kiểm tra host service**: tiến trình chạy, bind đúng IP và port, đã test từ chính host.
4. **Kiểm tra phân giải tên**: Desktop `host.docker.internal` hoặc Linux `extra_hosts`/`host-gateway`.
5. **Kiểm tra kết nối end-to-end** từ container bằng HTTP/TCP, không chỉ ping hoặc nslookup.
6. **Kiểm tra firewall/route/VPN/proxy/TLS**, đặc biệt trên WSL, Desktop hoặc remote daemon.
7. **Kiểm tra log ứng dụng**: phân biệt lỗi mạng với authentication, healthcheck, dữ liệu hay logic nghiệp vụ.

Trong container tối giản, có thể không có `curl`, `ping`, `getent` hoặc `ip`. Đừng kết luận mạng hỏng chỉ vì lệnh chẩn đoán **không tồn tại**. Có thể dùng một debug container tạm trên cùng network có công cụ phù hợp, hoặc các applet `wget`/`cat` có sẵn như trong bài lab.

## 10. Thiết kế cho ứng dụng DevOps thực tế

Xét một dự án gồm API, PostgreSQL và một service nhận webhook test:

```yaml
services:
  api:
    image: example/api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      WEBHOOK_TARGET: "${WEBHOOK_TARGET:-http://host.docker.internal:8765}"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Ví dụ này là **mô hình minh họa**, chưa đủ để chạy vì `example/api` giả định và file secret phải được cung cấp. Nó tách hai nhu cầu:

- `DB_HOST=db`: API nối tới **service PostgreSQL trong Compose** bằng tên `db`, không qua host.
- `WEBHOOK_TARGET`: API có thể gọi **một dịch vụ host bên ngoài project** ở môi trường phát triển. Trên Linux Engine có thể cần thêm `extra_hosts`; với CI/production nên đặt một endpoint mạng rõ ràng hoặc container hóa mock service.

Cũng cần nhớ:

- Database cần lưu dữ liệu bền vững trong volume, không phụ thuộc host port được publish.
- Mật khẩu DB là **runtime secret**, không đưa vào URL webhook hoặc log kết nối.
- `depends_on.condition: service_healthy` hỗ trợ chờ database lúc khởi động, nhưng **không giám sát được dịch vụ webhook chạy ngoài Compose** và không thay logic retry.
- Không bắt buộc phải công bố port PostgreSQL lên host nếu chỉ API trong cùng network dùng nó.
- Không đặt `internal: true` cho network duy nhất của API nếu API bắt buộc kết nối tới host và chưa có thiết kế đường đi thay thế; việc cách ly cần đi cùng nhu cầu egress.

### 10.1. So sánh các chiến lược

| Chiến lược | Ưu điểm | Hạn chế | Khuyến nghị |
| --- | --- | --- | --- |
| Dịch vụ phụ thuộc cũng chạy trong Compose | Service discovery ổn định, CI tái tạo tốt, không cần host port nội bộ. | Cần đóng gói/điều phối thêm service. | **Ưu tiên** cho dev và kiểm thử tích hợp nhiều service. |
| `host.docker.internal` trên Docker Desktop | Dễ dùng cho mock/IDE/debug server trên host. | Phụ thuộc Desktop và tính sẵn sàng của host service. | Tốt cho local dev trên Desktop. |
| `extra_hosts: host-gateway` trên Linux | Tránh hardcode gateway IP, minh bạch trong Compose. | Cần kiểm tra bind/firewall và daemon/network mode. | Tốt cho Linux dev/test khi dependency nằm trên daemon host. |
| DNS/IP endpoint được quản lý bên ngoài | Có thể dùng qua nhiều Docker daemon và môi trường. | Cần routing/TLS/auth và quản lý DNS. | Phù hợp dịch vụ thực sự bên ngoài Compose. |
| `network_mode: host` | Truy cập stack mạng host trực tiếp trong phạm vi hỗ trợ. | Giảm isolation, không có `ports`/DNS Compose bridge như bình thường, kém di động. | Ngoại lệ có đánh giá kỹ thuật và bảo mật. |

## 11. Bài tập tự đánh giá

### Tình huống 1 — API container gọi server trên macOS host

Một nhà phát triển dùng Docker Desktop trên macOS. Mock server chạy ở cổng 9000 của máy. API trong Compose gọi `http://localhost:9000` và bị `connection refused`.

**Hỏi:** Sửa endpoint thế nào? Có cần `ports` trong service API không?

**Đáp án:** Trong API dùng `http://host.docker.internal:9000`, xác minh mock server đang lắng nghe và firewall cho phép. Không cần `ports` để API **đi ra** host; `ports` dùng cho hướng host **đi vào** container.

### Tình huống 2 — Linux có mapping nhưng vẫn lỗi

Linux Engine đã có:

```yaml
extra_hosts:
  - "host.docker.internal=host-gateway"
```

`/etc/hosts` của container chứa mapping đúng, nhưng gọi `http://host.docker.internal:9000` bị từ chối. Server host chỉ bind `127.0.0.1:9000`.

**Hỏi:** Lỗi DNS hay lắng nghe? Giải pháp an toàn là gì?

**Đáp án:** Mapping tên đã hoạt động; server chỉ nghe loopback, không nghe IP gateway mà container đang kết nối. Ưu tiên bind server vào **đúng interface host mà container tới được** và hạn chế bằng firewall/authentication. Nếu chỉ lab cách ly có thể dùng `0.0.0.0` tạm thời; không biến nó thành cấu hình production mặc định.

### Tình huống 3 — Sai hướng kết nối

Có `web` là Nginx port container 80, publish host `127.0.0.1:8089:80`. Từ container `worker` trên cùng network, người học dùng `http://localhost:8089`.

**Hỏi:** Địa chỉ đúng là gì?

**Đáp án:** Từ `worker` gọi `http://web:80` qua Compose service DNS. Còn trình duyệt trên host local gọi `http://127.0.0.1:8089`.

### Tình huống 4 — CI dùng remote daemon

Laptop chạy Docker CLI kết nối tới remote Linux Engine. Một mock server đang chạy trên laptop port 8765. CI container có mapping `host-gateway` nhưng không gọi được mock.

**Hỏi:** Vì sao?

**Đáp án:** `host-gateway` mô tả host/gateway của **remote Docker daemon**, không biến laptop thành host của container. Đưa mock lên remote runner, khai báo nó thành service Compose, hoặc dùng tuyến mạng/đường hầm đã được phê duyệt và kiểm thử.

### Tình huống 5 — Có nên dùng host network?

Một service cần nói chuyện với PostgreSQL trong Compose nhưng nhóm định đổi `network_mode: host` để “khỏi phải cấu hình DNS”.

**Đáp án:** Không nên. Đây là kết nối container → container; dùng tên service `db` trên bridge network là lựa chọn phù hợp. Host networking làm thay đổi cách ly mạng, không dùng `ports` theo cách cũ và không còn service discovery Compose bridge thông thường cho service sử dụng host mode.

### Checklist hoàn thành

- Tôi biết xác định **đúng hướng truy cập** trước khi chọn `localhost`, `ports`, tên service hoặc `host.docker.internal`.
- Tôi dùng tên service cho kết nối container → container cùng network.
- Tôi hiểu Desktop cung cấp `host.docker.internal`, còn Linux Engine có thể cần `extra_hosts` với `host-gateway`.
- Tôi kiểm tra **bind address, port, firewall, route và Docker context**, không chỉ sự tồn tại của bản ghi DNS.
- Tôi biết WSL 2, remote daemon và Windows containers không thể áp dụng nguyên xi mọi hướng dẫn cho Linux bridge.
- Tôi phân biệt host networking với bridge networking, hiểu khi nào `ports` không còn tác dụng.
- Tôi có thể xác minh bằng `docker compose config` và kết nối HTTP/TCP thực, rồi dọn đúng project mà không động đến volume dữ liệu thật.

## Tài liệu tham khảo

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — network mặc định, service DNS, custom networks, `extra_hosts` và `host-gateway`.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/) — kiến trúc mạng, tên đặc biệt và lưu ý với host.
- [Docker Docs — Docker Desktop FAQ: Connect from container to host](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/general/) — khuyến nghị `host.docker.internal`.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/) — host namespace, port mapping và giới hạn Desktop/Windows containers.
- [Docker Docs — Publishing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/) — `HOST_IP:HOST_PORT:CONTAINER_PORT` và phạm vi exposure.
- [Docker Docs — extra_hosts](https://docs.docker.com/reference/compose-file/services/#extra_hosts) — ánh xạ hostname cho container.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/) — bridge isolation, default gateway và DNS của user-defined networks.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/) và [config](https://docs.docker.com/reference/cli/docker/compose/config/) — xác minh mapping và cấu hình trước runtime.
