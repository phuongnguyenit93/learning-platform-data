# Đặt hostname, nhãn và thông tin nhận diện container

Trong một Docker Engine, nhiều container có thể dùng cùng image, chạy cùng chương trình nhưng phục vụ những môi trường hoặc vai trò khác nhau. Để vận hành chính xác, cần phân biệt **container ID**, **tên container**, **hostname bên trong container**, **nhãn (labels)** và **tên dùng để tìm nhau qua mạng**. Những thông tin này giải quyết các nhu cầu khác nhau: xác định đúng đối tượng để quản trị, mô tả chức năng/nguồn gốc, định tuyến kết nối và liên kết log với bản triển khai.

Bài học thuộc chương **Cấu hình chạy** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Các khái niệm này bổ trợ cho kiến trúc Docker Engine, image, container, mạng, volume và các công cụ Dockerfile, BuildKit, Compose. Chúng cũng giúp quản lý nhiều phiên bản khi triển khai, lọc container để xử lý sự cố và gắn metadata phục vụ quan sát, quản lý tài nguyên và bảo mật chuỗi cung ứng.

## 1. Năm dạng thông tin nhận diện cần phân biệt

| Thuộc tính | Thuộc về đâu? | Thiết lập/tra cứu | Mục đích chính |
| --- | --- | --- | --- |
| **Container ID** | Đối tượng container do Docker Engine tạo | Tự sinh; `docker inspect --format '{{.Id}}' ...` | Nhận diện đối tượng chính xác trong Engine |
| **Container name** | Tên Docker quản lý container | `docker run --name ...`; `docker rename ...` | Gọi lệnh quản trị bằng tên dễ nhớ |
| **Hostname** | Tên nút máy mà tiến trình bên trong container nhìn thấy | `docker run --hostname ...`; `hostname` | Nhận diện môi trường chạy ở cấp hệ điều hành ứng dụng |
| **Container labels** | Metadata dạng khóa/giá trị gắn với container | `docker run --label ...`; `docker inspect` | Phân loại, tìm kiếm, quản trị và quan sát |
| **Network alias / service name** | Tên phân giải trong phạm vi mạng Docker được cấu hình | `--network-alias`, Compose service name, network aliases | Các container tìm đến nhau qua DNS/mạng |

Ngoài ra, **image name/tag/digest** chỉ gói image dùng để tạo container; chúng không phải tên riêng của một container đang chạy. Chẳng hạn, hai container `api-a` và `api-b` có thể cùng dùng `nginx:alpine`, nhưng sở hữu **hai container ID** và các hostname khác nhau.

```mermaid
flowchart LR
    IMG["Image nginx:alpine"] --> A["Container ID A"]
    IMG --> B["Container ID B"]
    A --> AN["Docker name: api-a"]
    A --> AH["Hostname: node-a"]
    A --> AL["Labels: team, env, role"]
    B --> BN["Docker name: api-b"]
    B --> BH["Hostname: node-b"]
    A --> NA["Docker network: tên / alias"]
    B --> NA
```

**Điểm cần ghi nhớ:** một tên Docker, một hostname và một tên DNS có thể tình cờ giống nhau, nhưng không nên coi chúng là một thuộc tính duy nhất.

## 2. Container ID: danh tính do Engine cấp

Khi tạo container, Docker sinh một ID đủ dài để nhận diện đối tượng. Trong kết quả `docker ps`, cột `CONTAINER ID` thường hiển thị **dạng rút gọn** để dễ đọc; `docker inspect` có thể hiển thị ID đầy đủ.

```bash
docker ps
docker ps -a

# Xem ID đầy đủ của container có tên app-demo
docker inspect --format '{{.Id}}' app-demo
```

Một số điểm quan trọng:

- ID thuộc về **đối tượng container**, không thuộc image. Một image có thể tạo nhiều container với ID khác nhau.
- `docker stop`, `docker start` và `docker restart` vẫn thao tác với **cùng đối tượng container** nên ID không đổi.
- Xóa container rồi tạo container mới, kể cả dùng lại **cùng tên và cùng image**, sẽ tạo **ID mới**.
- `docker rename` đổi tên mà không đổi ID.
- ID chỉ nên được so sánh trong bối cảnh Engine/container liên quan; không lấy vài ký tự đầu làm mã định danh nghiệp vụ lâu dài.

Khi lưu log vận hành, có thể ghi **container ID + thời gian + Engine/context + service hoặc bản phát hành**. Chỉ ghi ID rút gọn mà thiếu thông tin môi trường có thể khó truy vết về sau, đặc biệt khi container thường xuyên được tạo lại.

### Phân biệt ID của container với ID/digest của image

```bash
docker inspect --format 'container_id={{.Id}} image_id={{.Image}}' app-demo
docker image inspect --format '{{.Id}}' nginx:alpine
```

Trường `.Image` ở object container thường chỉ image ID mà container dùng khi tạo. Trong khi đó `.Config.Image` biểu thị tham chiếu image gắn với cấu hình khởi tạo, ví dụ `nginx:alpine`. Image tag có thể được cập nhật để trỏ đến image mới, còn container hiện có không vì thế tự chuyển sang image mới.

## 3. Container name: tên quản trị trong Docker Engine

Container name là chuỗi tên Docker CLI và Docker Engine sử dụng để tham chiếu một container mà không cần gõ ID.

Ví dụ:

```bash
docker run -d --name api-gateway nginx:alpine
docker ps --filter "name=^/api-gateway$"
docker inspect --format '{{.Name}}' api-gateway
```

Trong `.Name` từ Docker inspect, tên thường có dấu `/` đứng trước, ví dụ `/api-gateway`. Đó là cách Docker trình bày trong kết quả API; khi dùng CLI, bạn nhập `api-gateway`.

Nếu không dùng `--name`, Docker thường tự cấp tên ngẫu nhiên dễ đọc. Tên tự cấp có thể thuận tiện cho thử nghiệm nhưng không nên dùng làm cơ sở cấu hình hệ thống cần dự đoán chính xác tên.

### Quy tắc về tên

- Trong một Docker Engine, hai container **không thể cùng sở hữu một container name** tại cùng thời điểm. Container đã dừng nhưng chưa xóa vẫn giữ tên.
- Có thể dùng container ID hoặc tên container trong nhiều lệnh như `docker logs`, `docker stop`, `docker exec` và `docker inspect`.
- Tên container thuộc phạm vi **Engine đang chọn**; hai Docker Engine khác nhau có thể đều có container tên `api-gateway`.
- Nên đặt tên ngắn, nhất quán, dễ tra cứu; tránh nhúng secret hoặc dữ liệu cá nhân vào tên.

Nếu tạo container mới trùng tên:

```text
Conflict. The container name "/api-gateway" is already in use ...
```

Giải pháp là kiểm tra container hiện có rồi quyết định dừng/xóa, đổi tên hoặc đặt tên khác. Không tự động `docker rm -f` nếu chưa đánh giá container hiện có đang được sử dụng cho công việc gì.

### Đổi tên container hiện có

```bash
docker rename api-gateway api-gateway-blue
docker inspect --format 'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' api-gateway-blue
```

`docker rename` đổi **tên quản trị**; nó **không tự thay container ID, hostname đã cấu hình hoặc labels**. Các hệ thống giám sát, cấu hình DNS hay phần mềm ngoài Docker dùng tên cũ có thể cần cập nhật. Không giả định đổi tên sẽ đổi toàn bộ cách ứng dụng được phát hiện trên mạng.

Việc đổi một thuộc tính nhận diện không đồng nghĩa phát hành phiên bản mới: Docker vẫn chạy cùng các tiến trình, image và cấu hình khác của container.

## 4. Hostname: tên mà tiến trình bên trong nhìn thấy

Trong Linux, hostname là thuộc tính thuộc phạm vi **UTS namespace**. Docker thường cung cấp UTS namespace riêng cho container và cho phép khai báo tên nút máy qua `--hostname` (`-h`).

```bash
docker run -d \
  --name reporting-api \
  --hostname report-node-01 \
  alpine:3.21 sleep 600

# Quan sát hostname từ bên trong container
docker exec reporting-api hostname

# Xem hostname trong cấu hình container do Docker lưu
docker inspect --format '{{.Config.Hostname}}' reporting-api
```

Trong ví dụ, lệnh `hostname` dự kiến in `report-node-01`. Nếu không chỉ định `--hostname`, Docker sẽ sử dụng giá trị mặc định do runtime thiết lập, thường liên quan đến ID rút gọn của container trên Linux; **không nên dựa vào hình thức mặc định này trong logic ứng dụng**.

Hostname có thể xuất hiện trong log, prompt shell, đầu ra công cụ hệ điều hành hoặc ứng dụng muốn hiển thị thông tin về nút đang chạy. Tuy nhiên:

- Hostname **không phải container name**: `reporting-api` và `report-node-01` có nhiệm vụ khác nhau.
- Hostname **không phải image name** và không chỉ ra phiên bản image.
- Hostname **không tự là DNS công khai**, không đồng nghĩa một service khác ở bất kỳ mạng nào cũng có thể phân giải tên đó.
- Giá trị `.Config.Hostname` là cấu hình đã được ghi nhận; nếu ứng dụng có đủ quyền thay hostname trong UTS namespace khi đang chạy, kết quả `hostname` thực tế và cấu hình inspect có thể khác nhau.
- Đối với Linux container trên Docker Desktop, UTS namespace thuộc môi trường Linux của Engine, thường nằm trong Linux VM; không phải hostname hệ điều hành macOS/Windows của máy người dùng.

### Hostname và domain name khác nhau như thế nào?

Docker có thể nhận một domain name qua tùy chọn `--domainname` trong các cấu hình hỗ trợ. Tuy nhiên, **UTS domain name** của Linux không đồng nhất với việc đăng ký một bản ghi DNS có thể tìm được trên mạng. Muốn ứng dụng truy cập nhau bằng một hostname cụ thể, cần cấu hình Docker network, alias và/hoặc dịch vụ DNS phù hợp.

Ví dụ, đặt `--hostname api-node-1` không tạo ra bản ghi DNS toàn mạng như `api-node-1.example.com` trên DNS của tổ chức. Hệ thống cấp chứng chỉ TLS cũng cần tên miền được định nghĩa và xác minh riêng, không thể suy ra tính hợp lệ của chứng chỉ từ hostname trong container.

### Chia sẻ UTS namespace có làm hostname độc lập không?

Thông thường mỗi Linux container có UTS namespace riêng. Khi tùy chọn runtime cho phép chia sẻ namespace UTS, những tiến trình tham gia **cùng UTS namespace** có thể nhìn thấy cùng hostname. Điều này cho thấy hostname là thuộc tính của không gian kernel mà tiến trình sử dụng, chứ không phải một chuỗi tên được gắn riêng cho mọi process.

Đối với ứng dụng vận hành bình thường, nên để runtime quản lý UTS namespace và chỉ đặt hostname tường minh khi có nhu cầu; đừng cấp đặc quyền chỉ để thay hostname sau khi container đã chạy.

## 5. Labels: metadata có cấu trúc để phân loại và truy vấn

Docker labels là các cặp **`key=value`** (metadata kiểu chuỗi) có thể gắn với image, container và một số đối tượng Docker khác như network, volume. Với container, chúng hữu ích để mô tả team, môi trường, ứng dụng, thành phần, phiên bản triển khai hoặc mã tham chiếu phát hành.

Ví dụ tạo container với labels:

```bash
docker run -d \
  --name audit-worker \
  --hostname audit-node-1 \
  --label com.example.team=platform \
  --label com.example.environment=lab \
  --label com.example.component=worker \
  alpine:3.21 sleep 600
```

Các nhãn ở ví dụ là metadata tự chọn; chúng **không thay đổi quyền truy cập, không đặt CPU/memory limit và không tự cấu hình mạng**. Muốn dùng chúng cho automation, hệ thống hoặc script phải đọc và diễn giải nhãn theo quy ước đã thiết kế.

### Quy ước đặt khóa label

Trong môi trường nhiều nhóm, nên dùng tiền tố **reverse-DNS** do tổ chức quản lý để giảm xung đột khóa. Ví dụ:

```text
com.example.team=platform
com.example.environment=production
com.example.service=payment-api
com.example.owner=team-infra
```

Nên chọn khóa dễ hiểu, có danh mục giá trị nhất quán và phân biệt metadata khai báo với trạng thái động. Nhãn `com.example.environment=production` chỉ là khai báo; nó không xác minh container thực sự thuộc production nếu người tạo container có thể gán nhãn tùy ý.

Tránh dùng tiền tố `com.docker.*` hoặc `io.docker.*` cho nhãn tự tạo vì dành cho metadata mà Docker sử dụng. Khi dùng Compose, các khóa `com.docker.compose.*` được Compose quản lý. Các nhãn theo chuẩn OCI như `org.opencontainers.image.version` có mục đích mô tả artifact/image; không nên gán ý nghĩa chứng thực nguồn gốc cho một chuỗi do người dùng tự nhập.

### Đọc và lọc bằng label

```bash
# Xem toàn bộ label của một container dưới dạng JSON
docker inspect --format '{{json .Config.Labels}}' audit-worker

# Liệt kê container có nhãn môi trường khớp chính xác
docker ps -a --filter "label=com.example.environment=lab"

# Chọn container có khóa nhãn, bất kể giá trị
docker ps -a --filter "label=com.example.team"

# Hiển thị ID, tên và các nhãn để đối chiếu
docker ps -a --format "table {{.ID}}\t{{.Names}}\t{{.Labels}}"
```

`docker ps` mặc định chỉ liệt kê container đang chạy. Thêm `-a` nếu cần tìm cả container đã dừng; nếu không, bạn có thể kết luận sai rằng nhãn không tồn tại.

Docker filter labels giúp chọn tập đối tượng từ **Engine hiện được CLI kết nối**. Cùng nhãn có thể tồn tại ở nhiều Engine. Vì vậy, việc lọc theo nhãn là hỗ trợ quản trị, không thay thế kiểm tra Docker context và container ID trước khi thực hiện thao tác có ảnh hưởng.

### Tạo label từ file

Khi có nhiều nhãn dùng chung, Docker CLI hỗ trợ `--label-file`. Ví dụ tệp `labels.txt`:

```text
com.example.team=platform
com.example.environment=lab
com.example.component=batch
```

Dùng:

```bash
docker run -d \
  --name batch-worker \
  --label-file labels.txt \
  alpine:3.21 sleep 600
```

Tệp trên được Docker CLI đọc ở **máy chạy CLI** khi tạo container. Các giá trị trong file sẽ trở thành metadata container và có thể được xem bằng lệnh inspect; không lưu mật khẩu hoặc token trong label file dùng theo cách này.

### Có thể sửa labels của một container đang chạy không?

Các nhãn container thuộc metadata được thiết lập khi **tạo container**. Docker CLI không cung cấp cơ chế chung `docker update --label` để sửa những nhãn này trên object đang tồn tại. Nếu cần thay `team`, `environment` hoặc phiên bản metadata theo quy trình quản lý, thông thường phải **tạo container mới** với cấu hình mong muốn.

`docker rename` không đổi labels; `docker restart` cũng không đọc lại labels từ Dockerfile hoặc Compose config mới. Trong quy trình triển khai, hãy cập nhật mô tả nguồn rồi tạo lại container khi cần.

## 6. Phân biệt image labels và container labels

Dockerfile có chỉ thị `LABEL` để thêm metadata vào **image**:

```dockerfile
FROM alpine:3.21

LABEL org.opencontainers.image.title="example-worker" \
      org.opencontainers.image.version="1.0.0" \
      com.example.team="platform"

CMD ["sleep", "600"]
```

Khi build, các label này trở thành phần metadata của image:

```bash
docker build -t example-worker:1.0 .
docker image inspect --format '{{json .Config.Labels}}' example-worker:1.0
```

Khi một container được tạo từ image, các image labels thường có trong cấu hình label của container; có thể bổ sung hoặc ghi đè giá trị cùng khóa thông qua `docker run --label` khi tạo container. Cần phân biệt:

| Vị trí | Lệnh thao tác | Vòng đời |
| --- | --- | --- |
| **Image label** | Dockerfile `LABEL`; `docker image inspect` | Gắn với một image đã build; thay đổi nguồn cần build image mới |
| **Container label** | `docker run --label` hoặc `--label-file`; `docker inspect` | Gắn với container khi tạo; tạo lại container nếu muốn đổi metadata |
| **Compose service labels** | `services.<name>.labels` trong `compose.yaml` | Dùng để tạo metadata container khi Compose tạo service |
| **Compose deployment labels** | `services.<name>.deploy.labels` (khi có ngữ cảnh hỗ trợ) | Phục vụ cấp service của nền tảng triển khai; không đồng nghĩa label của container trong mọi cơ chế |

`LABEL` **không đặt hostname**, **không đổi container name** và **không mã hóa bảo mật image**. Các khóa OCI hoặc nhãn nội bộ có thể hỗ trợ truy vết source/version, nhưng nguồn gốc đáng tin cậy còn cần biện pháp khác như chữ ký artifact, SBOM, kiểm tra digest và chính sách registry.

Với BuildKit, có thể truyền phiên bản hay revision từ pipeline build theo cách được kiểm soát, rồi thêm vào image metadata. Các thông tin đó là dữ liệu phục vụ truy vết, không nên chứa bí mật.

## 7. Tên mạng, network alias và service discovery

Docker network quyết định hai container có thể giao tiếp và phân giải tên nhau như thế nào. Việc đặt hostname chỉ ảnh hưởng tên trong môi trường hệ điều hành của container; việc tìm container khác qua tên thuộc **hạ tầng mạng và DNS**.

### Trên user-defined bridge network

Các container trên cùng một **user-defined bridge network** thường có thể phân giải tên container/alias bằng Docker embedded DNS. Ví dụ:

```bash
docker network create app-net

docker run -d \
  --name api-backend \
  --hostname node-a \
  --network app-net \
  --network-alias internal-api \
  alpine:3.21 sleep 600

docker run -d \
  --name caller \
  --network app-net \
  alpine:3.21 sleep 600

# Từ container caller, tra cứu tên trên mạng app-net
docker exec caller nslookup api-backend
docker exec caller nslookup internal-api
```

Trong ví dụ:

- `api-backend` là tên container do Docker quản lý.
- `node-a` là hostname mà tiến trình bên trong `api-backend` nhìn thấy.
- `internal-api` là **network alias** được cấu hình để các container cùng mạng có thể truy vấn.
- `caller` chỉ cần tên Docker hoặc alias phù hợp trong mạng; ứng dụng không cần biết ID container dài.

Mạng bridge mặc định (`bridge`) và mạng bridge **do người dùng tạo** có hành vi phân giải tên khác nhau; không nên suy luận ví dụ service discovery này sẽ hoạt động hệt trên mọi chế độ mạng. Docker có thể cho một container tham gia nhiều mạng và mang alias khác nhau trên từng mạng. Một alias được dùng chung cho nhiều container cũng có thể trả về nhiều địa chỉ; không coi kết quả là ổn định theo thứ tự.

### Hostname không phải một hợp đồng DNS

Nếu có yêu cầu một service gọi API bằng `internal-api`, hãy cấu hình alias hoặc dùng tên service do Compose quản lý. Đừng chỉ đặt `--hostname internal-api` rồi giả định mọi container hoặc client ngoài Docker đều truy cập được bằng tên đó.

Địa chỉ IP container có thể đổi khi tạo lại container. Đối với dịch vụ lâu dài, nên dựa vào **tên service/alias ổn định**, healthcheck, service discovery và cơ chế cân bằng tải phù hợp thay vì ghi cứng IP vào code.

## 8. Cấu hình trong Docker Compose

Compose quản lý nhiều container theo service và project. Các thuộc tính dưới đây minh họa sự khác biệt giữa hostname, labels và network alias:

```yaml
services:
  api:
    image: nginx:alpine
    hostname: api-node-1
    labels:
      com.example.team: "platform"
      com.example.environment: "lab"
      com.example.component: "api"
    networks:
      app:
        aliases:
          - internal-api

  worker:
    image: alpine:3.21
    command: ["sleep", "600"]
    labels:
      com.example.team: "platform"
      com.example.environment: "lab"
      com.example.component: "worker"
    networks:
      - app

networks:
  app: {}
```

Ý nghĩa của từng thành phần:

| Cấu hình | Phạm vi tác dụng |
| --- | --- |
| `services.api.hostname` | Hostname bên trong container API |
| `services.api.labels` | Labels trên container được Compose tạo cho service API |
| `services.api.networks.app.aliases` | Tên `internal-api` có thể phân giải trong mạng `app` tương ứng |
| `services.worker.command` | Lệnh chính để giữ worker minh họa chạy; không phải thông tin nhận diện |
| Service name `api` | Tên logic để Compose quản lý và để service khác tìm đến qua DNS trong mạng Compose |
| `com.docker.compose.project`, `com.docker.compose.service` | Metadata do Compose tự quản lý để liên kết container với project/service |

Để chạy trong thư mục chứa `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec api hostname
docker compose exec worker nslookup api
docker compose exec worker nslookup internal-api
docker compose down
```

`docker compose config` giúp xem cấu hình Compose đã được hợp nhất và nội suy trước khi tạo container. `docker compose down` dừng/xóa các container và mạng do project tạo theo quy tắc Compose; trong ví dụ không cần volume lâu dài. Chỉ chạy `down` với project thực hành mà bạn quản lý.

### Có nên đặt `container_name` trong Compose?

Có thể khai báo:

```yaml
services:
  api:
    image: nginx:alpine
    container_name: my-fixed-api
```

Tuy nhiên `container_name` buộc tên đối tượng Docker cố định, dễ xung đột với project khác hoặc phiên chạy cũ, và **hạn chế khả năng scale nhiều bản sao cùng service bằng Compose**. Nếu muốn triển khai nhiều replica của `api`, thường nên bỏ `container_name`, để Compose đặt tên container riêng cho từng bản sao và sử dụng **service name** để kết nối.

`hostname` cũng không nên cố gắng thay service discovery: một service có nhiều container có thể cần tên hostname khác nhau để quan sát, trong khi các client vẫn gọi một tên service logic chung.

## 9. Thực hành trọn quy trình với Docker CLI

Bài tập này cho thấy container ID, tên, hostname, labels và network alias thay đổi ra sao. Các lệnh dài dùng cú pháp tiếp dòng Bash/sh; với PowerShell có thể gộp thành một dòng hoặc điều chỉnh ký tự tiếp dòng theo PowerShell. Yêu cầu: Docker Engine hoặc Docker Desktop đang chạy, có quyền tạo container/network và có thể tải image `alpine:3.21`.

Các tên `identity-lab-net`, `identity-api`, `identity-api-renamed` và `identity-client` dành riêng cho bài tập. Trước khi chạy, kiểm tra không có container hay network quan trọng cùng tên.

### Bước 1 — Tạo mạng và container có danh tính tường minh

```bash
docker network create identity-lab-net

docker run -d \
  --name identity-api \
  --hostname api-node-01 \
  --network identity-lab-net \
  --network-alias api-endpoint \
  --label com.example.team=platform \
  --label com.example.environment=training \
  --label com.example.role=api \
  alpine:3.21 sleep 600

docker run -d \
  --name identity-client \
  --network identity-lab-net \
  alpine:3.21 sleep 600
```

Không dùng `-p` trong bài tập, vì chỉ cần kiểm tra giao tiếp giữa hai container trong cùng mạng. Mỗi container chạy `sleep 600` để tồn tại đủ lâu cho thực hành; nếu hết 600 giây và container đã `exited`, cần tạo lại container thử nghiệm theo nhu cầu.

### Bước 2 — Quan sát từng loại thông tin

```bash
docker ps --filter "name=identity-"
docker exec identity-api hostname

docker inspect --format \
  'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' \
  identity-api

docker inspect --format '{{json .Config.Labels}}' identity-api

docker ps --filter "label=com.example.environment=training"
```

Kết quả kỳ vọng:

- `docker exec identity-api hostname` in `api-node-01`.
- Docker inspect cho biết ID đầy đủ, tên `/identity-api` và hostname `api-node-01`.
- Labels hiển thị ba khóa tự tạo của bài tập (và có thể có image labels đi kèm).
- Bộ lọc môi trường `training` tìm ra `identity-api`; `identity-client` không có nhãn này do bạn chưa gán.

### Bước 3 — Phân biệt hostname và tên DNS/alias

```bash
docker exec identity-client nslookup identity-api
docker exec identity-client nslookup api-endpoint
docker exec identity-api hostname
```

Trên user-defined bridge network, Docker DNS thường phân giải `identity-api` và `api-endpoint` đến địa chỉ container API trong mạng. Trong khi đó hostname nội bộ vẫn là `api-node-01`. Đây là hai cơ chế liên quan nhưng độc lập về mục đích.

Nếu `nslookup` không sẵn trong image được chọn, dùng một công cụ DNS tương đương trên container client phù hợp. Không thay kết quả bài tập bằng giả định rằng đặt hostname đồng nghĩa đăng ký DNS toàn mạng.

### Bước 4 — Đổi tên, dừng và chạy lại

Ghi nhớ ID, sau đó đổi tên:

```bash
docker inspect --format '{{.Id}}' identity-api

docker rename identity-api identity-api-renamed

docker inspect --format \
  'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' \
  identity-api-renamed

docker exec identity-api-renamed hostname
docker inspect --format '{{json .Config.Labels}}' identity-api-renamed
```

Bạn sẽ thấy ID và hostname không đổi, nhãn còn nguyên, chỉ tên quản trị khác trước. Khi cần truy cập qua mạng sau khi đổi tên, phải kiểm tra bản ghi DNS/alias thực tế thay vì dựa vào tên quản trị cũ.

Tiếp tục:

```bash
docker stop identity-api-renamed
docker start identity-api-renamed

docker inspect --format \
  'id={{.Id}} name={{.Name}} hostname={{.Config.Hostname}}' \
  identity-api-renamed
```

Sau `stop`/`start`, container vẫn giữ ID, tên, cấu hình hostname và labels. Tên, ID và nhãn chỉ thay đổi theo cơ chế được thiết kế, không tự thay mỗi lần ứng dụng khởi động lại.

### Bước 5 — Dọn dẹp tài nguyên của bài tập

```bash
docker rm -f identity-client identity-api-renamed
docker network rm identity-lab-net
```

Lệnh `rm -f` chỉ nên áp dụng cho **đúng hai container thử nghiệm**. Nếu đã đổi tên khác so với hướng dẫn, hãy xác minh bằng `docker ps -a` và xóa đúng đối tượng; không dùng câu lệnh xóa hàng loạt theo một bộ lọc label trong môi trường có dữ liệu thật.

## 10. Chẩn đoán khi thông tin nhận diện không đúng như mong đợi

| Hiện tượng | Nguyên nhân khả dĩ | Cách xác minh và xử lý |
| --- | --- | --- |
| `docker run --name ...` báo tên đã tồn tại | Container khác, kể cả container đang `exited`, còn giữ tên | `docker ps -a`; tìm đúng ID, đổi tên hoặc xử lý vòng đời theo quy trình |
| `docker exec NAME hostname` trả tên khác `NAME` | Container name và hostname là hai thuộc tính độc lập | `docker inspect --format '{{.Config.Hostname}}' NAME` |
| `docker ps --filter label=...` không thấy container | Filter chọn nhầm Engine, khóa/giá trị sai, container dừng hoặc label không được gán khi tạo | `docker context show`, `docker ps -a`, inspect `.Config.Labels` |
| Đổi hostname nhưng ứng dụng khác không truy cập được bằng hostname đó | Hostname không tự đăng ký bản ghi DNS trên mọi mạng | Kiểm tra user-defined network, service name và `--network-alias` |
| Trùng `container_name` khi chạy hai project Compose | Container name có phạm vi duy nhất trên cùng Engine | Để Compose tự đặt tên theo project/service |
| `docker restart` vẫn báo label cũ | Labels được gắn khi tạo container; restart không cập nhật metadata mới | Cập nhật cấu hình và tạo lại container |
| Xóa/tạo lại container làm ID thay đổi | Container mới là một object khác | Dùng service identity/labels để nhóm triển khai, ID để theo dõi instance |
| Container có label `production` nhưng thực tế nằm ở test | Label là metadata do người tạo khai báo | Đối chiếu context, Engine, pipeline và quyền thực tế |
| Hai Docker Engine cùng có container tên `api` | Tên chỉ duy nhất trong phạm vi từng Engine | Luôn xác nhận Docker context/daemon trước thao tác |
| Image label được sửa trong Dockerfile nhưng container cũ không đổi | Container cũ không được tự tạo lại sau khi build image mới | Build rồi triển khai container mới theo phiên bản mong muốn |

**Ví dụ phân tích:** nếu đội vận hành thấy log ghi `host=api-node-01`, họ chưa thể biết đó là container nào trên toàn hệ thống. Cần bổ sung Engine hoặc cluster, service/project, container ID, thời gian ghi log và metadata phiên bản. Container name/hostname riêng lẻ không đủ để truy vết qua nhiều lần triển khai.

### Các lệnh đọc nhanh khi điều tra

```bash
docker context show
docker ps -a
docker inspect --format '{{.Id}}' identity-api
docker inspect --format '{{.Name}}' identity-api
docker inspect --format '{{.Config.Hostname}}' identity-api
docker inspect --format '{{json .Config.Labels}}' identity-api
docker inspect --format '{{json .NetworkSettings.Networks}}' identity-api
```

Thay `identity-api` bằng **tên hoặc ID container có thật**; các lệnh đọc có thể thất bại nếu container đã bị xóa hoặc tên đã được đổi. `docker inspect` phản ánh metadata và network của object mà daemon quản lý, còn lệnh `hostname` chạy trong container cho thấy giá trị kernel mà tiến trình đang nhìn thấy.

## 11. Quy ước danh tính và metadata khi vận hành

Đối với một hệ thống có nhiều ứng dụng, môi trường và pipeline, nên thiết kế một **quy ước đặt tên và gắn labels** trước khi triển khai hàng loạt.

Ví dụ bộ metadata có thể gồm:

| Thuộc tính | Giá trị minh họa | Giá trị sử dụng |
| --- | --- | --- |
| `com.example.service` | `orders-api` | Liên kết instance với dịch vụ |
| `com.example.environment` | `staging` | Phân loại môi trường |
| `com.example.team` | `platform` | Đơn vị sở hữu |
| `com.example.release` | `2026.11.30-rc1` | Nhóm theo đợt triển khai |
| `org.opencontainers.image.revision` | Mã commit phát hành | Truy vết nguồn bản dựng nếu được cấp từ pipeline đáng tin |
| Container ID | Docker tự cấp | Nhận diện instance chính xác |
| Hostname | `orders-node-2` | Giá trị ứng dụng hiển thị trong container |
| Compose service | `api` | Tên logic để các container trong project kết nối |

Những khóa trên chỉ là ví dụ quy ước. Các lựa chọn thực tế cần phù hợp hệ thống logging, registry, CI/CD và cơ chế điều phối đang sử dụng. Không đặt dữ liệu bí mật, token, mật khẩu, khóa riêng hoặc thông tin cá nhân vào labels, hostname hay container name: các trường này có thể xuất hiện trong `docker inspect`, báo cáo vận hành và hệ thống giám sát.

Labels có thể giúp tìm đúng nhóm instance, nhưng **không nên dùng nhãn tự khai báo làm bằng chứng tin cậy về quyền truy cập hoặc nguồn gốc image**. Với bảo mật chuỗi cung ứng, hãy đối chiếu image digest, nguồn registry, chữ ký, chứng thực build và chính sách cấp quyền. Với kiểm soát tài nguyên, dùng cgroups và cấu hình `--cpus`, `--memory` hoặc tùy chọn Compose phù hợp; label chỉ mô tả chứ không áp giới hạn.

Khi tự động hóa, hạn chế dựa vào tên ngẫu nhiên hoặc ID rút gọn; ưu tiên một tên logic ổn định để định tuyến như Compose service, còn container ID để theo dấu từng instance. Trước khi dừng/xóa, lọc theo nhãn xong vẫn phải đối chiếu **context, danh sách ID và phạm vi ảnh hưởng**.

## 12. Câu hỏi tự kiểm tra

1. Container ID và tên container khác nhau thế nào về cách tạo, khả năng thay đổi và phạm vi duy nhất?
2. Một image `nginx:alpine` có thể tạo hai container khác nhau về hostname, tên và labels không? Vì sao?
3. Sau khi `docker rename` một container, những thuộc tính nào dự kiến giữ nguyên?
4. `--hostname web-01` có tự tạo bản ghi DNS công khai để client bên ngoài Docker tìm thấy container không?
5. Vì sao tên container và `--network-alias` thường hữu ích hơn IP tĩnh cho các container trên user-defined network?
6. `docker ps` và `docker ps -a` khác nhau thế nào khi lọc container theo label?
7. Label được khai báo trong Dockerfile khác label của container ở đâu? Thay Dockerfile LABEL có cập nhật container cũ không?
8. Vì sao `docker restart` không phải cách sửa một nhãn hoặc image version đã thay trong cấu hình?
9. Trong Compose, vì sao `container_name` cố định có thể gây khó khăn khi scale service?
10. Tại sao không được dùng `com.example.environment=production` làm bằng chứng duy nhất rằng container đang chạy trong production?
11. Nếu ứng dụng ghi hostname vào log, cần thêm thông tin gì để truy vết instance sau nhiều lần triển khai?
12. Khi thấy lỗi trùng container name, vì sao phải kiểm tra daemon/context trước khi xóa container cũ?

**Ghi nhớ:** **container ID** nhận diện đối tượng Docker chính xác; **container name** giúp quản trị; **hostname** là tên mà tiến trình nhìn thấy trong môi trường chạy; **labels** mô tả và phân loại metadata; còn **service name/network alias** giúp các container tìm nhau trên mạng đã cấu hình. Kết hợp đúng các thuộc tính này giúp triển khai nhất quán, quan sát rõ ràng và tránh thao tác nhầm khi vận hành Docker.
