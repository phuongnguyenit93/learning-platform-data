# Đánh giá network_mode và giới hạn theo nền tảng

> **Chương:** Mạng và phân giải tên  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; xây dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo.

Trong đa số dự án Docker Compose, các service chỉ cần tham gia **mạng mặc định của project** là đã có thể gọi nhau bằng tên service, ví dụ API kết nối PostgreSQL tại `database:5432`. Tuy nhiên, khi cần cô lập một job, chạy một agent giám sát dùng chung cổng mạng với ứng dụng, hoặc tương tác trực tiếp với network stack của máy chạy Docker, bạn có thể gặp trường `network_mode`.

`network_mode` **không chỉ là cách chọn tên network**. Một số giá trị thay đổi cả **network namespace** mà container sử dụng: không có kết nối mạng (`none`), dùng namespace của host (`host`), hoặc dùng chung namespace với container/service khác (`container:...`, `service:...`). Lựa chọn này có ảnh hưởng đến DNS, `localhost`, IP, port publishing, mức cô lập, vòng đời và đặc biệt là tính tương thích giữa Linux Docker Engine, Docker Desktop, Windows containers và các môi trường rootless.

Bài học giúp bạn xác định **khi nào cần `network_mode` và khi nào nên dùng `networks`**, sau đó kiểm chứng bằng một stack Compose tự chứa, không yêu cầu quyền truy cập dịch vụ bên ngoài hay thông tin bí mật.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Giải thích mối quan hệ giữa **service name DNS**, **network**, **network namespace** và **host port mapping**.
2. Phân biệt các chế độ `none`, `host`, `bridge`, `service:<tên-service>` và `container:<tên-hoặc-ID>`.
3. Biết vì sao `network_mode` và `networks` không được khai báo đồng thời trong cùng service; vì sao `ports` không được dùng với host mode.
4. Dự đoán khả năng gọi `localhost`, tên service và host IP trong mỗi chế độ.
5. Đánh giá khác biệt nền tảng: Linux Engine, Docker Desktop trên macOS/Windows, Windows containers, rootless Docker và môi trường CI.
6. Kiểm tra network mode hiệu dụng với `docker compose config`, `docker inspect`, các phép thử DNS/TCP và log, không dựa vào IP động.
7. Quyết định cấu hình phù hợp cho API, database, sidecar, tác vụ batch hoặc kiểm thử tích hợp mà vẫn bảo toàn tính tái tạo.

**Chuẩn bị:** Docker Engine hoặc Docker Desktop và Docker Compose V2 đang hoạt động:

```bash
docker compose version
docker version
docker info
```

Khi đọc kết quả, chú ý **Server OS/daemon**, không chỉ hệ điều hành của terminal. Ví dụ, bạn mở PowerShell trên Windows nhưng Docker Desktop đang chạy **Linux containers** trong một môi trường Linux ảo hóa; các chế độ mạng của Linux container vẫn có những điều kiện triển khai riêng.

## 2. Ba khái niệm cần tách bạch

### 2.1. Network: môi trường kết nối giữa các container

Compose thường tạo một **user-defined network** cho project nếu bạn không khai báo `networks` hoặc `network_mode`. Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  database:
    image: postgres:16
    # Trích đoạn chỉ minh họa tên service;
    # PostgreSQL thực tế cần cấu hình khởi tạo hợp lệ.
```

Hai service sẽ được kết nối tới mạng mặc định của project. Tên `database` có thể được phân giải bằng DNS **từ container `api`** trên mạng đó. Địa chỉ IP của database có thể thay đổi khi container được recreate; ứng dụng nên kết nối theo tên service thay vì hard-code IP.

Trong thiết kế mạng chung, bạn có thể khai báo mạng riêng:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - internal

  database:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - internal

networks:
  internal: {}
```

Đây là cách Compose được khuyến nghị khi mục tiêu là **chia sẻ hoặc phân tách mạng** và tận dụng DNS theo tên service. Không cần `network_mode` cho trường hợp thông thường.

### 2.2. Network namespace: không gian giao diện, route và cổng

Một Linux network namespace chứa các giao diện mạng, địa chỉ, bảng route và không gian cổng mà process nhìn thấy. Hai container ở **hai namespace khác nhau** có thể cùng dùng `localhost:80` cho hai server khác nhau. Hai container **dùng chung network namespace** thì `127.0.0.1` và port listener thuộc cùng một không gian.

**Lưu ý:** Chia sẻ network namespace **không** có nghĩa mặc định chia sẻ filesystem, user, process namespace, hostname/UTS namespace, volume hoặc vòng đời container. Một sidecar có thể dùng chung cổng mạng với API nhưng vẫn là container có image và process riêng.

### 2.3. DNS service name khác host port

Giả sử service `web` chạy HTTP ở **container port 80**, được publish ra **host port 18090**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18090:80"
```

| Nơi gửi yêu cầu | Địa chỉ thường đúng | Lý do |
|---|---|---|
| Container khác **cùng Compose network** | `http://web:80` | DNS theo tên service, kết nối **container port** |
| Máy host có port mapping hoạt động | `http://127.0.0.1:18090` | Đi qua **published host port** |
| Chính container `web` | `http://127.0.0.1:80` | Loopback trong namespace của `web` |
| Container khác trên network mặc định | Không dùng `http://localhost:80` để gọi `web` | `localhost` trỏ về **container đang gọi**, không phải `web` |

Đây là nền tảng để hiểu tại sao `network_mode: "service:web"` làm thay đổi ý nghĩa của `localhost`.

## 3. Các giá trị phổ biến của `network_mode`

Theo Compose Specification, `network_mode` có thể xác định chế độ mạng của container/service, với các dạng phổ biến:

| Cấu hình | Network namespace được sử dụng | Đặc điểm |
|---|---|---|
| **Không khai báo `network_mode`** | Namespace riêng, nối mạng mặc định hoặc các mạng trong `networks` | Lựa chọn mặc định tốt cho đa số ứng dụng nhiều service |
| `network_mode: "none"` | Namespace mạng riêng nhưng không có kết nối ngoài thông thường | Phù hợp với tác vụ không cần mạng |
| `network_mode: "host"` | Network stack của host **nếu daemon/nền tảng hỗ trợ** | Không có cô lập network namespace kiểu bridge; không dùng published `ports` |
| `network_mode: "bridge"` | Mạng bridge mặc định của Docker Engine, chủ yếu trên Linux | Không tương đương user-defined Compose network; DNS tên service không tự có như mạng tùy chỉnh |
| `network_mode: "service:web"` | Chia sẻ namespace mạng với container của service `web` | Sidecar có thể dùng `127.0.0.1` để kết nối `web` |
| `network_mode: "container:<name-or-id>"` | Chia sẻ namespace với container cụ thể có sẵn | Phụ thuộc danh tính/vòng đời container; thường kém tái tạo hơn tham chiếu service |

Khi gặp chuỗi khác như tên network tùy chỉnh, đừng cho rằng mọi daemon hỗ trợ nó như một chế độ. Với Compose, **`networks` mới là cách khai báo tham gia user-defined network theo tên một cách rõ ràng và có tính di động**.

### 3.1. Không dùng `network_mode` và `networks` cùng lúc

Ví dụ **sai mô hình Compose**:

```yaml
services:
  probe:
    image: alpine:3.20
    network_mode: "none"
    networks:
      - internal

networks:
  internal: {}
```

`network_mode` đã xác định một cách sử dụng namespace mạng, nên Compose **không cho phép** service cùng khai báo `networks`. Đây là cấu hình cần sửa về mặt mô hình, không phải một lựa chọn có thể trộn để “ưu tiên network mode”.

Nếu muốn service kết nối mạng `internal` và có DNS theo tên service, **bỏ `network_mode`**. Nếu cần `none`, **bỏ `networks`** và chấp nhận không có network connectivity qua Compose.

## 4. Chế độ mặc định và `bridge`: đừng nhầm hai kiểu bridge

### 4.1. Mạng mặc định của một Compose project

Khi không khai báo network, Compose tạo network mặc định riêng cho project. Đây thường là **user-defined bridge network** với Linux containers, hỗ trợ DNS giữa các service dùng chung network:

```yaml
name: example-net

services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  db:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

Trong stack ví dụ, `api` có thể phân giải `db`. Cơ chế DNS của Docker sử dụng service/container names và network aliases; khi service được thay thế, ứng dụng nên tra cứu lại theo tên thay vì giữ IP cũ vô thời hạn. Nếu hai service không cùng một mạng và không có tuyến kết nối phù hợp, DNS theo tên giữa chúng không tự hoạt động.

### 4.2. `network_mode: "bridge"` có ý nghĩa khác

Trên Linux Docker Engine, chuỗi `bridge` thường nói đến **default bridge network của Docker daemon** (mạng bridge có sẵn), không phải user-defined network mà Compose tạo cho từng project. Các container chỉ ở default bridge không nhận **service-name DNS tự động** theo cơ chế user-defined network như ở trên.

Đừng cấu hình:

```yaml
services:
  api:
    image: alpine:3.20
    network_mode: "bridge"
    command: ["sleep", "3600"]
```

rồi kỳ vọng `api` tự phân giải được mọi service khác trong project bằng tên. Chọn cấu hình mặc định của Compose hoặc `networks` tường minh sẽ dễ kiểm soát DNS, phân đoạn mạng và vòng đời hơn.

**Cảnh báo nền tảng:** Tên driver và network mode trên Windows containers không nhất thiết trùng với Linux bridge. Không sử dụng `bridge` như một cấu hình “chạy giống nhau ở mọi nơi”.

## 5. `network_mode: "none"`: không kết nối mạng, không đồng nghĩa sandbox tuyệt đối

`none` đặt container vào một network namespace không có các kết nối mạng thông thường tới Compose network, Internet hoặc dịch vụ khác. Trên Linux thường còn loopback `lo` cho giao tiếp nội bộ cùng namespace.

```yaml
services:
  offline-task:
    image: alpine:3.20
    network_mode: "none"
    command: ["sh", "-c", "echo 'offline task finished'"]
```

Những trường hợp phù hợp:

- Tác vụ xử lý file đầu vào đã có trong image hoặc volume, không cần gọi dịch vụ bên ngoài.
- Một bước phân tích offline trong CI nhằm giảm đường kết nối ra mạng.
- Kiểm tra ứng dụng có vô tình phụ thuộc network hay không, khi quy trình cho phép thử nghiệm như vậy.

**Giới hạn quan trọng:**

- `none` không cho phép container gọi `database`, `cache` hay registry từ runtime bằng mạng bình thường. `depends_on` chỉ điều phối vòng đời, không tạo tuyến kết nối.
- Container **vẫn có thể đọc/ghi file** trong volume và bind mount, vẫn có CPU/RAM/process và quyền khác mà bạn cấp. Đây không phải cơ chế cách ly dữ liệu tuyệt đối.
- Nếu chương trình cần DNS, xác thực remote, cập nhật package hoặc gọi license server khi chạy, nó có thể thất bại.
- Build image là một giai đoạn khác: đặt `network_mode: "none"` cho **runtime service** không tự chứng minh các lệnh `RUN` trong quá trình **build** cũng bị cô lập mạng; build có cơ chế network riêng.

Việc `/etc/resolv.conf` vẫn tồn tại không chứng minh container có thể kết nối DNS; phải kiểm tra network mode và một phép thử phù hợp. Không nên dựa vào kết quả DNS cache để kết luận container có kết nối ra ngoài.

## 6. `network_mode: "host"`: đánh đổi cô lập để dùng network stack host

### 6.1. Trên Linux Docker Engine

Khi Docker Engine trên Linux hỗ trợ host networking, container dùng **cùng network namespace với host**:

```yaml
services:
  telemetry:
    image: alpine:3.20
    network_mode: "host"
    command: ["sleep", "3600"]
```

Ví dụ trên chỉ minh họa chế độ, không mở listener. Nếu một chương trình trong container host mode lắng nghe TCP port `9090` trên giao diện được phép, cổng đó thuộc trực tiếp network stack host — không cần và **không thể dùng cơ chế publish host port** như ở bridge mode.

Hệ quả:

- `127.0.0.1` trong container host mode trỏ về loopback của host **trong môi trường Linux Engine tương ứng**, không phải loopback một container bridge.
- Cổng mà ứng dụng bind có thể xung đột trực tiếp với process/container host mode khác trên host.
- Tường lửa, quy tắc bind address và quyền truy cập host network cần được xét như khi triển khai process trên host.
- Không có IP container bridge riêng cho service đó, và không tự động tham gia Compose user-defined network để phân giải `api`/`database` bằng cơ chế DNS service thông thường.
- Chia sẻ network namespace **không có nghĩa** chia sẻ mọi namespace khác hay có quyền root host; nhưng làm giảm một lớp cô lập mạng quan trọng.

### 6.2. `host` không kết hợp với `ports`

**Không viết:**

```yaml
services:
  web:
    image: nginx:alpine
    network_mode: "host"
    ports:
      - "18090:80"
```

Port publishing chỉ có ý nghĩa khi Docker phải nối **host port** tới **container port** ở network namespace khác. Với host networking, cấu hình `ports` là không tương thích và có thể bị Compose/daemon từ chối. Bỏ `ports`; nếu thật sự chạy host mode, cấu hình chương trình lắng nghe **cổng host mong muốn** bằng tùy chọn ứng dụng.

Ví dụ, Nginx image mặc định thường lắng nghe `80`. Đổi Compose port mapping thành `18090:80` sẽ **không** làm Nginx host mode tự lắng nghe `18090`. Bạn phải thay cấu hình Nginx, đồng thời kiểm tra cổng đó có bị chiếm hay không.

### 6.3. Docker Desktop trên Windows/macOS không phải Linux host network truyền thống

Trên Docker Desktop, Linux containers hoạt động trong môi trường Linux ảo hóa. Khái niệm “host” của Linux Engine **không nên được suy một cách máy móc** thành toàn bộ network stack của Windows/macOS. Docker Desktop các bản hỗ trợ host networking (từ dòng 4.34 với tính năng cần được bật theo thiết lập tương ứng) cung cấp cơ chế trao đổi TCP/UDP ở lớp mạng phù hợp, nhưng **có giới hạn** so với việc chia sẻ network namespace host của một Docker Engine Linux chạy trực tiếp.

Trước khi sử dụng `network_mode: host` trên Desktop:

1. Kiểm tra phiên bản và tính năng **host networking** đã được bật trên Docker Desktop.
2. Xác nhận đang chạy **Linux containers** và tính năng hỗ trợ với cấu hình bảo mật hiện tại.
3. Đọc giới hạn của Desktop cho các kết nối TCP/UDP, việc bind một địa chỉ IP cụ thể và khả năng truy cập giao diện mạng host; đừng kỳ vọng có quyền thao tác trực tiếp mọi interface/route của Windows hoặc macOS.
4. Thử trên chính máy đích và kiểm tra cổng/bind address, không dựa vào việc ví dụ chạy được trên native Linux.

Các tính năng cô lập nâng cao của Desktop có thể không tương thích với host networking; tài liệu phiên bản Docker Desktop đang sử dụng là nguồn cần xác minh khi thiết kế môi trường.

### 6.4. Windows containers và rootless Docker

- **Windows containers:** dùng network stack/driver của Windows như NAT/transparent/l2bridge trong những môi trường được hỗ trợ. Không giả định `network_mode: host` của Linux có sẵn hoặc `bridge` có cùng ý nghĩa. Cần kiểm tra phiên bản Windows, chế độ container, mạng của Docker daemon và tài liệu Windows container networking.
- **Rootless Docker:** daemon và các thành phần mạng hoạt động trong bối cảnh user/network namespace khác so với Docker Engine rootful. Một chế độ mang tên `host` có thể **không tương đương** quyền truy cập network stack của physical host theo cách bạn kỳ vọng. Cần kiểm chứng kết nối thực tế, cách publish port và những giới hạn của rootless networking.
- **Remote Docker context/CI:** host là máy/daemon **chạy container**, không nhất thiết là laptop đang gõ lệnh. `localhost` từ host mode của một remote daemon không tự trỏ về laptop của người sử dụng Docker CLI.

**Khuyến nghị:** Khi mục tiêu chỉ là cho một container bridge kết nối tới dịch vụ chạy trên máy phát triển, trước hết đánh giá hostname `host.docker.internal` trên Docker Desktop hoặc cấu hình `host-gateway` có chủ đích với Linux Engine, thay vì chuyển toàn bộ service sang host mode. Những cơ chế này có điều kiện nền tảng và **không** phải tên DNS Compose dành cho các service.

## 7. `network_mode: "service:<tên>"`: sidecar dùng chung mạng với service khác

Đây là trường hợp thường gây nhầm lẫn nhất. Giả sử một sidecar cần kiểm tra HTTP endpoint của `web` bằng `127.0.0.1:80`. Bạn có thể khai báo:

```yaml
services:
  web:
    image: nginx:alpine

  sidecar:
    image: alpine:3.20
    network_mode: "service:web"
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_started
```

Compose sẽ cấu hình sidecar dùng **network namespace của container thuộc service `web`**. Khi `web` lắng nghe cổng 80 trên interface phù hợp, tiến trình trong `sidecar` có thể kết nối `http://127.0.0.1:80`. Hai process chạy trong container khác nhau nhưng nhìn thấy **cùng không gian IP/port**.

### 7.1. Hệ quả về localhost, port và địa chỉ IP

```text
Project Compose
   |
   +-- web container
   |    +-- Network namespace N
   |    +-- Nginx lắng nghe 0.0.0.0:80
   |    +-- Có thể publish host 18090 -> N:80
   |
   +-- sidecar container
        +-- network_mode: service:web
        +-- DÙNG CHUNG Network namespace N
        +-- wget http://127.0.0.1:80 -> Nginx của web
        +-- KHÔNG có network namespace/IP/port độc lập
```

- `localhost` của sidecar và `localhost` của web thuộc **cùng namespace mạng**.
- Chương trình bên trong hai container có thể va chạm khi cùng cố bind một cổng TCP/UDP ở cùng địa chỉ.
- **Port publishing phải được thiết kế trên service sở hữu namespace** (ở đây là `web`). Không cố dùng `ports` riêng trên sidecar chia sẻ namespace; Docker không hỗ trợ publish port cho container ở chế độ dùng chung namespace kiểu `container:...`.
- Sidecar **không khai báo `networks` riêng** vì đã dùng `network_mode`. Nếu web tham gia nhiều network, sidecar chia sẻ network stack hiện có của web chứ không tự tạo tập network attachment khác.
- Sharing network namespace không có nghĩa là các container tự chia sẻ filesystem. Nếu muốn chia sẻ file/log/socket nằm trong filesystem, cần mount volume hoặc cơ chế IPC phù hợp theo mục đích.

### 7.2. Thứ tự khởi động và vòng đời service sở hữu

Để sidecar có thể tham chiếu tới namespace của `web`, container `web` phải được tạo/chạy trong điều kiện phù hợp. `depends_on` giúp Compose sắp xếp thứ tự; nếu sidecar cần endpoint đã sẵn sàng, xem xét `condition: service_healthy` kèm healthcheck thực tế của `web`.

**Nhưng `depends_on` không bảo đảm ổn định vĩnh viễn.** Nếu `web` được recreate, network namespace cũ có thể không còn là namespace hiện hành của web mới. Một sidecar đang sống có thể còn gắn với namespace của container web cũ hoặc mất khả năng dùng dịch vụ như mong đợi; bạn cần quản lý **recreate/restart phối hợp** và kiểm tra runtime sau mỗi lần thay thế owner.

Vì cơ chế tham chiếu tên service sẽ quy về container cụ thể, không nên giả định `network_mode: "service:web"` hoạt động rõ ràng trong mọi kịch bản **web có nhiều replicas**, thay đổi số replica hoặc deploy phân tán. Mẫu sidecar này phù hợp nhất với quan hệ **một-một**, được kiểm soát vòng đời rõ ràng.

### 7.3. Khi nào nên dùng?

- Agent giám sát/kiểm thử cần gọi endpoint chỉ bind vào loopback bên trong namespace của ứng dụng.
- Sidecar hỗ trợ tác vụ cần cùng không gian cổng/IP với process chính.
- Kịch bản mô phỏng mô hình sidecar trong môi trường test, với giới hạn của Docker Compose single-host.

Nếu chỉ cần `api` gọi `database:5432`, **đừng dùng `service:database`**. Hai container trên cùng user-defined Compose network đã có DNS service và khả năng kết nối mà vẫn giữ namespace độc lập.

## 8. `network_mode: "container:<name-or-id>"`: chia sẻ theo container cụ thể

Ví dụ:

```yaml
services:
  inspector:
    image: alpine:3.20
    network_mode: "container:existing-target"
    command: ["sleep", "3600"]
```

`existing-target` trong ví dụ là **tên container có thật**, không phải tự động hiểu là service Compose. Docker phải tìm được container đó để dùng network namespace; nếu chưa có hoặc không tương thích, container inspector có thể không tạo/chạy được.

So sánh:

| Tiêu chí | `service:web` | `container:existing-target` |
|---|---|---|
| Cách tham chiếu | Theo **tên service Compose** | Theo **container name hoặc ID** |
| Tính tái tạo trong project | Tốt hơn khi Compose quản lý owner và thứ tự phụ thuộc | Dễ lỗi khi tên/ID thay đổi, owner do hệ thống khác quản lý |
| Vòng đời khi owner recreate | Cần điều phối sidecar/owner | Càng phải chú ý container cụ thể đã bị thay thế |
| DNS service và port publishing | Dùng namespace owner, không tạo network riêng | Tương tự, dùng namespace của container được chỉ định |

Đừng dùng `container:<name>` để thay cho DNS khi chỉ muốn hai service nói chuyện với nhau. Cơ chế này phù hợp cho các trường hợp cần **chia sẻ network namespace thực sự** và bạn có thể kiểm soát danh tính container.

## 9. Ma trận chọn cấu hình theo mục tiêu

| Mục tiêu | Cấu hình nên xét trước | Tại sao |
|---|---|---|
| API gọi PostgreSQL/Redis theo service name | Bỏ `network_mode`, dùng network mặc định hoặc `networks` | DNS theo service name, namespace độc lập, dễ scale |
| Frontend cần giao tiếp API trên một network riêng | Khai báo `networks` rõ ràng | Kiểm soát thành viên mạng và alias |
| Job chỉ xử lý dữ liệu offline, không cần network | `network_mode: "none"` | Giảm khả năng kết nối từ runtime |
| Sidecar cần truy cập listener loopback của một service | `network_mode: "service:web"` | Chia sẻ namespace, `localhost` cùng một nơi |
| Công cụ phụ thuộc network stack host Linux | `network_mode: "host"` khi môi trường hỗ trợ | Không đi qua bridge/NAT của Docker; phải đánh giá bảo mật và cổng |
| Cần vào mạng của container cụ thể do hệ khác quản lý | `network_mode: "container:<id/name>"` | Chia sẻ namespace của target cố định |
| Container cần truy cập dịch vụ trên máy phát triển | Xem `host.docker.internal` hoặc host gateway được hỗ trợ | Thường ít đặc biệt hơn host mode, không phá mạng Compose |
| Tách mạng public/private giữa các service | `networks` với các network và `internal` nếu phù hợp | Rõ luồng kết nối; `network_mode` không thay thế phân đoạn mạng |

**Đánh đổi quan trọng:** `host` và các chế độ chia sẻ namespace làm giảm sự độc lập của mạng/cổng. Chúng **không phải lựa chọn mặc định để “chạy nhanh hơn”** hay biện pháp chữa mọi lỗi DNS. Đối với phần lớn stack phát triển và kiểm thử, user-defined Compose network là dễ duy trì và tái tạo nhất.

## 10. Bài lab: phân biệt DNS, localhost chung và none

Bài thực hành dùng **Linux containers** với image `nginx:alpine` và `alpine:3.20`. Không yêu cầu cấu hình host mode nên phù hợp với nhiều môi trường Docker Engine/Desktop có hỗ trợ Linux containers. Không sử dụng mật khẩu, token hay dữ liệu bền vững.

### 10.1. Tạo tệp `compose.yaml`

Tạo thư mục `compose-network-mode-lab` và trong đó tạo file:

```yaml
name: network-mode-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18090:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 8

  client:
    image: alpine:3.20
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_healthy
    # Không có network_mode -> cùng mạng mặc định với web.

  sidecar:
    image: alpine:3.20
    command: ["sleep", "3600"]
    network_mode: "service:web"
    depends_on:
      web:
        condition: service_healthy
    # Không có networks/ports riêng.

  isolated:
    image: alpine:3.20
    command: ["sleep", "3600"]
    network_mode: "none"
```

**Bốn đối tượng khác nhau:**

- `web`: Nginx phục vụ HTTP ở port 80 và publish qua host loopback `18090`.
- `client`: container namespace riêng nhưng cùng **default Compose network**, gọi `web` bằng DNS tên service.
- `sidecar`: container namespace mạng **dùng chung với `web`**, gọi Nginx bằng `127.0.0.1:80`.
- `isolated`: không tham gia mạng Compose; dùng `none` để quan sát mức kết nối.

Nếu port `18090` trên máy đã bị chiếm, đổi sang host port còn trống **trong cấu hình `web.ports`**, không đổi port 80 mà Nginx lắng nghe trong container.

### 10.2. Kiểm tra model và khởi động

Trong thư mục chứa `compose.yaml`:

```bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
```

`docker compose config --quiet` giúp bắt lỗi mô hình như khai báo đồng thời `networks` và `network_mode` trên một service. `up -d` tạo container; `depends_on.condition: service_healthy` yêu cầu `web` được đánh giá healthy trước khi phụ thuộc khởi động.

Nếu image Nginx sử dụng biến thể tối giản không có công cụ `wget`, healthcheck minh họa có thể thất bại vì **công cụ không tồn tại** chứ không phải mạng lỗi. Với các tag đã thay thế hoặc image riêng, hãy điều chỉnh healthcheck theo công cụ thực có trong image.

### 10.3. Kiểm tra DNS theo tên service từ `client`

```bash
docker compose exec -T client sh -c 'wget -T 3 -q -O /dev/null http://web/ && echo "SERVICE_DNS_AND_HTTP_OK"'
```

Kỳ vọng `SERVICE_DNS_AND_HTTP_OK`: `client` phân giải tên `web` trên network mặc định, sau đó kết nối container port 80.

Thử tiếp:

```bash
docker compose exec -T client sh -c 'if wget -T 2 -q -O /dev/null http://127.0.0.1/; then echo "UNEXPECTED_LOCAL_SERVER"; else echo "LOCALHOST_IS_CLIENT"; fi'
```

Kỳ vọng `LOCALHOST_IS_CLIENT` vì container `client` **không** chạy Nginx ở loopback của chính nó. Kết quả phụ thuộc việc không có chương trình khác lắng nghe port 80 trong client; đó là điều kiện của bài lab.

### 10.4. Kiểm tra loopback dùng chung từ `sidecar`

```bash
docker compose exec -T sidecar sh -c 'wget -T 3 -q -O /dev/null http://127.0.0.1/ && echo "SHARED_LOOPBACK_OK"'
```

Kỳ vọng `SHARED_LOOPBACK_OK`: trong chế độ `service:web`, `127.0.0.1:80` là cùng network namespace mà Nginx đang lắng nghe. Đây là bằng chứng phân biệt rõ nhất với `client`.

**Đừng diễn giải sai:** `sidecar` không tự trở thành process trong container `web` và không tự chia sẻ filesystem của `web`. Thao tác `docker compose exec sidecar ...` vẫn chạy chương trình trong container sidecar.

### 10.5. Kiểm tra `none`

```bash
docker compose exec -T isolated sh -c 'if wget -T 2 -q -O /dev/null http://web/; then echo "UNEXPECTED_CONNECTED"; else echo "ISOLATED_FROM_COMPOSE_NETWORK"; fi'
```

Kỳ vọng `ISOLATED_FROM_COMPOSE_NETWORK` vì `isolated` không tham gia Compose network và không có đường kết nối phù hợp. Phép thử được thiết kế để **không đòi kết nối Internet**; nó chỉ thử tới `web` của project.

Có thể quan sát route trong môi trường Linux:

```bash
docker compose exec -T isolated sh -c 'cat /proc/net/route'
```

Ở `none`, bạn không kỳ vọng có route tới mạng Compose như ở `client`; chi tiết hiển thị có thể khác theo kernel và môi trường. Đọc route chỉ hỗ trợ chẩn đoán, không thay thế kiểm tra dịch vụ cụ thể.

### 10.6. Xem network mode thực tế của từng container

Lấy ID từng container:

```bash
docker compose ps -q web
docker compose ps -q client
docker compose ps -q sidecar
docker compose ps -q isolated
```

Thay `CONTAINER_ID` trong lệnh sau bằng một ID vừa lấy:

```bash
docker inspect --format '{{.HostConfig.NetworkMode}}' CONTAINER_ID
```

Kỳ vọng:

- `isolated` hiện `none`.
- `web` và `client` hiện network gắn với project.
- `sidecar` có thể hiện `container:<ID-của-web>` trong metadata Docker, vì Compose đã phân giải tham chiếu `service:web` thành container cụ thể. **Không** bắt buộc output inspect giữ nguyên chuỗi YAML `service:web`.

Với service đang dùng Compose network thông thường, xem thêm:

```bash
docker compose ps
docker network ls
```

Không suy từ tên network một cách cứng nhắc: Compose project name có thể làm tiền tố thay đổi và network ID/IP có thể thay khi recreate.

### 10.7. Kiểm tra published host port và dọn dẹp

```bash
docker compose port web 80
```

Trên máy host, gọi URL tương ứng nếu port mapping hoạt động:

```bash
curl -I http://127.0.0.1:18090
```

Trên PowerShell dùng `curl.exe -I http://127.0.0.1:18090` để tránh alias `curl` trong một số phiên bản.

Cuối cùng:

```bash
docker compose down
```

`down` dừng/xóa container và các network của project do Compose quản lý. Bài lab không cần volume bền vững; trên dự án có database, không tự thêm `--volumes` vì dữ liệu có thể cần được giữ lại.

## 11. Quy trình chẩn đoán khi “không kết nối được”

### 11.1. Bắt đầu từ model, không bắt đầu từ ping

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --tail=100
```

Kiểm tra:

1. Service đang dùng `network_mode` hay `networks`? Có trường nào trái schema không?
2. Service nguồn và đích có **cùng network** không, hay có chủ đích dùng `service:<name>` để chia sẻ namespace?
3. Process đích thật sự lắng nghe port nào? Nó bind vào `127.0.0.1` hay `0.0.0.0` trong namespace nào?
4. Client cần gọi **service name + container port** hay **host address + published port**?
5. Service phụ thuộc đã ready chưa? Healthcheck có ý nghĩa không?
6. Daemon và hệ điều hành container là gì? Chế độ `host`/`bridge` có được nền tảng hỗ trợ?

**`ping` không phải phép thử HTTP hoặc TCP đầy đủ.** ICMP có thể bị chặn hoặc công cụ ping không tồn tại trong image tối giản. Ưu tiên phép thử ở port/giao thức thực của ứng dụng với `curl`, `wget`, `nc` hoặc công cụ phù hợp hiện có trong image.

### 11.2. Phân biệt DNS, tuyến mạng và ứng dụng

| Triệu chứng | Hướng suy luận | Cách kiểm chứng |
|---|---|---|
| `Could not resolve host: database` | Sai tên DNS, không cùng network, dùng host/none/default bridge không có DNS service | Kiểm tra `networks`/`network_mode` và tên service; test phân giải từ container nguồn |
| `Connection refused` | Đích đã phân giải và tới được nhưng không có listener trên IP/port tương ứng, hoặc bị từ chối | Kiểm tra port thực, bind address, process và healthcheck |
| `Connection timed out` | Không tới được đích, firewall/routing hoặc dịch vụ không phản hồi | Kiểm tra network attachment, route, policy và endpoint |
| `localhost` chạy trong web nhưng thất bại trong client | Mỗi container trên mạng thường có namespace riêng | Dùng `web:PORT` từ client thay vì `localhost` |
| `localhost` chạy từ sidecar nhưng không từ client | Sidecar có `network_mode: service:web` | Đây có thể là hành vi đúng; xem namespace owner |
| Cổng host không như ý ở `host` mode | `ports` không dùng được với host namespace | Sửa cổng listener của ứng dụng hoặc trở lại bridge mode và publish port |
| `port is already allocated` | Hai process cùng dùng cổng host hoặc cùng network namespace | Kiểm tra listener, published ports và các service host/sidecar |
| `network_mode: host` hoạt động Linux nhưng lỗi trên Desktop/Windows | Tính năng/daemon OS khác nhau | Kiểm tra chế độ container, phiên bản Desktop/Engine, cấu hình host networking |
| `network_mode: service:web` lỗi sau recreate owner | Sidecar còn tham chiếu namespace cũ hoặc thứ tự recreate không khớp | Phối hợp tạo lại sidecar sau owner, kiểm tra `docker inspect` |
| `none` có file `/etc/resolv.conf` nhưng không gọi được dịch vụ | File DNS tồn tại không đảm bảo có đường mạng | Kiểm tra mode, route và thử kết nối đúng ứng dụng |

### 11.3. Host networking và bảo mật

Nếu buộc dùng `host`:

- Xác định cổng, bind address, firewall, chính sách truy cập và process khác trên host trước khi triển khai.
- Không giả định app chỉ nghe `127.0.0.1`; có thể đang bind `0.0.0.0` và trở nên truy cập được qua nhiều interface hơn dự kiến.
- Không tự suy rằng host mode trên Docker Desktop hoặc rootless giống native Linux; kiểm tra kết quả trên mục tiêu thực.
- Không cấp thêm `privileged`, `cap_add: NET_ADMIN` hoặc mounts nhạy cảm chỉ để “sửa” lỗi mạng mà chưa hiểu nguyên nhân. Những thay đổi này mở rộng khả năng can thiệp hệ thống và không giải quyết DNS service sai.
- Với CI có nhiều job chung daemon, host port collision có thể khiến build/test không tái tạo được. User-defined network và published port có kiểm soát thường phù hợp hơn.

## 12. Các hiểu lầm thường gặp

### 12.1. “Chỉ cần `depends_on` thì ping tên service sẽ được”

Sai. `depends_on` điều phối thứ tự/điều kiện khởi động, không tự thêm network attachment, không sửa `none` hay biến host namespace thành Compose network. Hai service phải có **khả năng kết nối mạng phù hợp**; sau đó mới xét readiness.

### 12.2. “`network_mode: host` là cách giúp mọi service resolve tên nhau”

Sai. Host mode dùng network stack host, không tự động tham gia user-defined Compose network hoặc có service-name DNS như container trên mạng Compose. Nó có thể làm lỗi DNS theo tên service trở nên khó hiểu hơn.

### 12.3. “`ports` là yêu cầu để các container gọi nhau”

Sai. Container trên cùng user-defined network thường kết nối thẳng vào **container port** bằng tên service. `ports` chỉ cần khi publish port ra host hoặc một phía bên ngoài network. Mở port không tự nối hai service ở hai network khác nhau.

### 12.4. “Sidecar dùng `service:web` thì có thể xem là một container”

Sai. Chỉ **network namespace** được dùng chung. Sidecar và web vẫn là container riêng; có thể có image, process, filesystem, lifecycle và healthcheck riêng. Nếu owner bị thay thế, cần xem lại mối liên kết namespace của sidecar.

### 12.5. “`network_mode: none` đã đảm bảo môi trường an toàn tuyệt đối”

Sai. Nó chỉ giới hạn kết nối mạng thông thường của runtime container. Volume, bind mount, quyền filesystem, secrets, khả năng của process và các giao diện IPC khác vẫn cần được đánh giá riêng.

### 12.6. “Thấy Docker Desktop chạy host mode là có thể triển khai giống hệt lên Windows containers”

Sai. Docker Desktop chạy Linux containers và Windows containers là các môi trường khác nhau. Kiểm tra **OS của daemon/container**, tính năng networking và hạn chế phiên bản trước khi chọn giải pháp.

## 13. Checklist lựa chọn network_mode

- [ ] Tôi đã xác định **nhu cầu thực**: giao tiếp service thông thường, network isolation, host networking hay dùng chung namespace.
- [ ] Nếu chỉ cần service gọi nhau bằng tên, tôi ưu tiên network mặc định hoặc `networks` tường minh, không dùng `network_mode`.
- [ ] Tôi không khai báo đồng thời `network_mode` và `networks` trên một service.
- [ ] Với `none`, ứng dụng và healthcheck không yêu cầu network ngoài namespace; đã kiểm tra volume và quyền riêng.
- [ ] Với `host`, nền tảng/daemon hỗ trợ, không dùng `ports` và đã đánh giá bind address, port collision, firewall và bảo mật.
- [ ] Với `service:<name>` hoặc `container:<id/name>`, tôi hiểu localhost/port được chia sẻ nhưng filesystem, PID và lifecycle không tự chia sẻ.
- [ ] Tôi đã kiểm soát thứ tự khởi động và recreate owner/sidecar, không giả định tự phục hồi hoàn toàn khi owner thay đổi.
- [ ] Tôi không phụ thuộc vào IP container cố định hay khả năng DNS của default Docker bridge.
- [ ] Tôi đã kiểm tra môi trường Linux Engine, Desktop, Windows containers hoặc rootless đúng với nơi triển khai.
- [ ] Tôi dùng `docker compose config --quiet`, `docker inspect` và phép thử TCP/HTTP cụ thể thay vì chỉ ping.
- [ ] Tôi không dùng host mode hoặc cấp thêm quyền quá mức để che một lỗi DNS, port hoặc healthcheck đơn giản.
- [ ] Tôi đã giữ cách deploy/test dễ tái tạo giữa máy local, CI và môi trường tích hợp.

**Câu hỏi tự kiểm tra**

1. Vì sao kết nối TCP tới `database:5432` có thể hoạt động từ service `api` trên mạng mặc định nhưng kết nối tới `localhost:5432` trong chính `api` lại không tới PostgreSQL của `database`?
2. Khi nào `network_mode: "none"` phù hợp và vì sao nó không tự làm sạch hay bảo vệ dữ liệu trên named volume?
3. Tại sao `network_mode: "host"` không nên đi cùng `ports`? Nếu muốn đổi cổng, cần sửa ở đâu?
4. Vì sao `network_mode: "bridge"` không tương đương với Compose user-defined network về khả năng phân giải tên service?
5. Với `sidecar` có `network_mode: "service:web"`, `127.0.0.1:80` sẽ trỏ vào không gian cổng của container nào? Filesystem của sidecar có tự trở thành filesystem của web không?
6. Khi web bị recreate mà sidecar vẫn chạy, nên kiểm tra vấn đề gì trước khi tin rằng sidecar vẫn kết nối đúng?
7. Điều kiện nào cần kiểm tra khi một cấu hình `host` chạy trên Linux Engine nhưng không chạy trên Docker Desktop?
8. Bạn muốn API gọi database trong CI bằng tên service và container port: chọn `network_mode` hay `networks`, và vì sao?

## Tài liệu tham khảo chính thức

- [Compose file reference — services: network_mode](https://docs.docker.com/reference/compose-file/services/#network_mode)
- [Compose file reference — services: networks](https://docs.docker.com/reference/compose-file/services/#networks)
- [Compose file reference — networks](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Engine — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker Engine — Host network driver](https://docs.docker.com/engine/network/drivers/host/)
- [Docker Engine — None network driver](https://docs.docker.com/engine/network/drivers/none/)
- [Docker Desktop — Host networking](https://docs.docker.com/engine/network/drivers/host/#docker-desktop)
- [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Engine — Networking with Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/container-networking/architecture)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)

**Ghi nhớ:** `network_mode` quyết định **container dùng network namespace nào**, không chỉ chọn một tên network. Đối với kết nối đa service thông thường, hãy dùng **Compose network + DNS tên service**. Chỉ chuyển sang `none`, `host` hoặc chia sẻ namespace khi có nhu cầu rõ ràng, đã đánh giá cổng, DNS, vòng đời, mức cô lập và khả năng hỗ trợ trên chính nền tảng chạy container.
