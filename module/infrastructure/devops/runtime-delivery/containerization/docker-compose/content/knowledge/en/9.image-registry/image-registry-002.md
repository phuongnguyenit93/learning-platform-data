# Phân biệt tên image cục bộ với địa chỉ image trong registry

## 1. Vì sao cần phân biệt?

Trong Docker Compose, mỗi service thường chỉ định image cần chạy qua trường `image:`. Ví dụ:

```yaml
services:
  api:
    image: inventory-api:dev
  db:
    image: postgres:16
```

Tuy nhiên, nhìn vào một dòng `image:` chưa đủ để biết image đó **đã có trên máy**, **được tải từ registry nào**, hay **đã được publish để máy khác tải**. Một image có thể được build tại máy lập trình viên với tag `inventory-api:dev`. Cũng image ấy có thể được gắn thêm tag `registry.example.com/team/inventory-api:1.4.0` trên máy mà **chưa từng push** lên registry. Ngược lại, image `postgres:16` thường lấy từ Docker Hub nhưng sau khi pull, image cũng nằm trong kho image **cục bộ** của Docker Engine.

Hiểu đúng sự khác nhau giúp bạn:

- Chạy stack phát triển nhanh bằng image build tại máy, tránh vô tình kéo một image cùng tên từ registry.
- Đảm bảo job kiểm thử tích hợp dùng đúng image được build từ commit cần kiểm tra.
- Triển khai một máy chủ từ image đã phát hành và xác định được phiên bản.
- Chẩn đoán lỗi `pull access denied`, `manifest unknown`, `no such image`, sai registry hoặc thiếu quyền xác thực.
- Quản lý tag/digest, secrets và dữ liệu bền vững mà không nhầm **phân phối image** với **lưu dữ liệu bằng volume**.

Đây là bài thuộc chương **Image và registry** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm không phải chỉ học tên lệnh `pull` hay `push`, mà là biết **một tham chiếu image đang trỏ đến tên gì và Docker/Compose sẽ tìm image ấy ở đâu**.

> **Nguyên tắc cốt lõi:** *Tên image* là một tham chiếu; *image cục bộ* là dữ liệu đã nằm trong image store của một Docker Engine; *registry* là nơi phân phối image từ xa hoặc qua một dịch vụ registry. Việc đặt tên có chứa registry **không chứng minh** image đã được tải lên registry.

## 2. Ba khái niệm: image, image reference và registry

### 2.1. Image là nội dung chạy được, tag là tên trỏ đến nội dung

Docker image bao gồm metadata và các layer phục vụ tạo container. Khi xây dựng hoặc kéo image, Docker Engine lưu nội dung image trong kho cục bộ của engine/context đang sử dụng.

Một image có thể được truy cập qua **nhiều tag**:

```text
inventory-api:dev                          ─┐
inventory-api:review-42                    ─┼──> cùng một image ID (trên Engine này)
registry.example.com/team/inventory-api:v1 ─┘
```

Sơ đồ trên chỉ mô tả **một tình huống có thể xảy ra**: ba tag cục bộ cùng trỏ tới một image ID. Nó không có nghĩa rằng registry đã có phiên bản `v1`. Tag có thể được thêm bằng `docker image tag` mà không có hoạt động mạng nào.

Image ID (`docker image inspect --format '{{.Id}}' ...`) giúp nhận diện image trong Docker Engine. Tag là một tên tham chiếu và **có thể được gán lại** cho image khác. Vì vậy tag đơn lẻ, đặc biệt `latest`, không bảo đảm nội dung bất biến.

### 2.2. Registry là nơi lưu và phân phối image

Registry phục vụ các thao tác như:

- **Pull:** tải image từ registry về image store cục bộ.
- **Push:** tải nội dung image/tag từ image store cục bộ lên registry khi có quyền.
- **Resolve:** tìm manifest tương ứng tag hoặc digest.
- **Xác thực và phân quyền:** kiểm soát ai được đọc/ghi repository.

Docker Hub là registry mặc định cho nhiều tên image không ghi rõ host. Registry riêng có thể là registry nội bộ doanh nghiệp hoặc dịch vụ hosted, ví dụ `registry.example.com` hay `localhost:5000`.

**Registry không phải volume của container.** Registry phân phối **image**; named volume và bind mount quản lý **dữ liệu runtime**. Nếu PostgreSQL ghi database vào volume, push image PostgreSQL không mang theo dữ liệu database.

### 2.3. Local hay remote là trạng thái của một Engine và registry cụ thể

Trong ngữ cảnh một Docker Engine:

- `docker image ls` cho biết các image/tag đang có **cục bộ**.
- `docker pull <reference>` có thể làm một image từ registry xuất hiện cục bộ.
- `docker image tag <source> <target>` thêm/đổi **tham chiếu cục bộ**.
- `docker push <reference>` cố gắng publish image lên registry tương ứng.

Vì vậy **“tên image cục bộ”** thường chỉ một tag bạn tạo hoặc đang dùng trên Engine, như `inventory-api:dev`. **“Địa chỉ image trong registry”** là một image reference có đủ thông tin định vị repository ở một registry, như `registry.example.com/team/inventory-api:1.4.0`. Nhưng cả hai đều có thể được dùng làm **tag của image cục bộ**.

## 3. Cấu trúc tên image và cách Docker chọn registry

Mẫu tham chiếu thông dụng:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG][@DIGEST]
```

Các thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `REGISTRY_HOST[:PORT]` | Địa chỉ registry; có thể kèm cổng | `registry.example.com`, `localhost:5000` |
| `NAMESPACE` | Tổ chức, tài khoản hoặc đường dẫn trong registry | `team`, `platform/backend` |
| `REPOSITORY` | Tên repository image | `api`, `inventory-api` |
| `TAG` | Nhãn phiên bản; có thể thay đổi nội dung đích theo thời gian | `dev`, `1.4.0`, `main-a12bc34` |
| `DIGEST` | Tham chiếu nội dung bằng digest của manifest | `sha256:<giá-trị-digest-thật>` |

Giữa `TAG` và `DIGEST`, hãy dùng **digest thật do registry cung cấp** khi cần cố định nội dung. Cụm `<giá-trị-digest-thật>` ở bảng là ký hiệu giải thích, không phải chuỗi chạy được.

### 3.1. Tên không có host registry rõ ràng

| Reference gõ vào lệnh | Cách hiểu khi phải pull từ registry mặc định |
| --- | --- |
| `nginx` | `docker.io/library/nginx:latest` |
| `nginx:stable-alpine` | `docker.io/library/nginx:stable-alpine` |
| `redis:7-alpine` | `docker.io/library/redis:7-alpine` |
| `team/inventory-api:1.4.0` | `docker.io/team/inventory-api:1.4.0` |
| `inventory-api:dev` | Nếu cần pull mà không có cấu hình khác, tên này cũng được hiểu trong ngữ cảnh registry mặc định |

**Điểm dễ nhầm:** dấu `/` không tự chứng minh tên đứng trước nó là **registry host**. `team/inventory-api` có thể là repository trong namespace `team` trên Docker Hub. Để chỉ một registry riêng, phần đầu thường là **hostname có dấu chấm**, **hostname có cổng** hoặc tên đặc biệt `localhost`.

### 3.2. Tên có host registry rõ ràng

```text
registry.example.com/team/inventory-api:1.4.0
registry.example.com:5000/team/inventory-api:1.4.0
localhost:5000/demo-api:dev
127.0.0.1:5000/team/api:review
```

Ở các ví dụ này, phần đầu được hiểu là host registry. `registry.example.com` chỉ là **địa chỉ minh họa** trong tài liệu: không có nghĩa dịch vụ đó tồn tại, có image cần tải hoặc bạn đã có quyền.

Khi khai báo `image:`, hãy dùng **image reference**, không viết URL trang web hoặc endpoint API:

```yaml
services:
  api:
    # ĐÚNG: tham chiếu image cho registry giả định
    image: registry.example.com/team/inventory-api:1.4.0
```

```yaml
services:
  api:
    # SAI: image reference không bắt đầu bằng https://
    image: https://registry.example.com/team/inventory-api:1.4.0
```

Docker client giao tiếp với registry bằng giao thức tương ứng ở cấp công cụ; cú pháp `image:` **không** chứa `https://` hay đường dẫn API `/v2/`.

### 3.3. Quy tắc định danh cần chú ý

Tên repository Docker thường dùng **chữ thường**, các đoạn đường dẫn và ký tự hợp lệ theo quy tắc image reference. Tag có quy tắc riêng và có thể chứa ký tự khác repository. Tên registry có thể cần cấu hình chứng chỉ TLS, DNS, xác thực hoặc chính sách mạng phù hợp. Việc hợp lệ về **cú pháp** không đồng nghĩa registry sẽ chấp nhận **kết nối**.

## 4. Tag, image ID và registry digest khác nhau thế nào?

| Khái niệm | Ví dụ | Đặc tính cần nhớ |
| --- | --- | --- |
| Image tag cục bộ | `inventory-api:dev` | Tên tham chiếu trong image store; có thể gắn lại |
| Tag có registry | `registry.example.com/team/api:1.4.0` | Chỉ rõ nơi pull/push theo tên; có thể tồn tại cục bộ trước khi push |
| Docker image ID | `sha256:...` trong `docker image inspect` | Định danh image cục bộ; không đồng nhất mặc nhiên với digest manifest trên registry |
| Registry digest | `repo@sha256:<manifest-digest>` | Chỉ định manifest bằng digest; thích hợp khi cần tham chiếu ổn định |
| `latest` | `nginx:latest` | Là tag thông thường với tên đặc biệt; **không đảm bảo** luôn là bản mới hoặc an toàn nhất |

Ví dụ một phát hành:

```text
registry.example.com/team/api:1.4.0
registry.example.com/team/api@sha256:<digest-do-registry-cung-cap>
```

Với pull theo **tag**, giá trị mà tag chỉ đến có thể được cập nhật trên registry, khiến hai máy pull ở thời điểm khác nhau nhận nội dung khác nhau. Với pull theo **digest**, client yêu cầu manifest cụ thể; đó là cách tăng tính tái lập của bản triển khai. Digest có thể mô tả manifest cho một nền tảng cụ thể hoặc manifest index đa kiến trúc; việc so sánh image ID cục bộ với registry digest cần phân biệt hai loại đối tượng này.

Đừng tự tạo chuỗi digest giả rồi mong Docker chấp nhận. Hãy lấy digest đã xuất bản từ nguồn registry hoặc công cụ kiểm tra manifest đáng tin cậy.

## 5. Thực hành nhỏ: một image, nhiều tên cục bộ

Chỉ cần Docker Engine hoạt động và có thể pull image Nginx:

```bash
# Tải image có tham chiếu đầy đủ từ Docker Hub
docker pull docker.io/library/nginx:stable-alpine

# Gắn thêm một tên phù hợp cho môi trường phát triển
docker image tag docker.io/library/nginx:stable-alpine demo-nginx:dev

# Xem hai tag đang có trên Engine
docker image ls nginx
docker image ls demo-nginx

# So sánh ID của hai tên
docker image inspect --format '{{.Id}}' docker.io/library/nginx:stable-alpine
docker image inspect --format '{{.Id}}' demo-nginx:dev
```

Hai lệnh inspect cuối thường trả **cùng image ID**, vì `docker image tag` vừa gắn thêm tên cho image Nginx đã tải. Từ đó rút ra:

1. `demo-nginx:dev` là **tên image có sẵn cục bộ** sau thao tác tag.
2. Bạn chưa build image mới; `tag` không tạo ứng dụng mới hoặc biến đổi layer.
3. Bạn **chưa push** `demo-nginx:dev` lên bất kỳ registry nào.
4. Việc pull Nginx từ Docker Hub làm Nginx hiện diện **cục bộ**; “được tải từ registry” và “đang có trên máy” không loại trừ nhau.

### 5.1. Gắn tên chứa registry mà không push

```bash
# Chỉ tạo thêm alias cục bộ trông như địa chỉ registry
docker image tag demo-nginx:dev \
  registry.example.com/training/demo-nginx:1.0.0

docker image ls registry.example.com/training/demo-nginx
docker image inspect --format '{{.Id}}' \
  registry.example.com/training/demo-nginx:1.0.0
```

Tag mới cũng thường trỏ đến **cùng image ID**. Nhưng registry `registry.example.com` ở ví dụ này chưa nhận dữ liệu: không có lệnh `push` nào chạy và địa chỉ chỉ mang tính minh họa.

> **Bẫy quan trọng:** Thấy `registry.example.com/team/api:1.0` trong `docker image ls` chứng minh **Engine đang có tag đó**, không chứng minh registry hiện có repository/tag tương ứng. Một máy khác sẽ không thể pull chỉ dựa vào việc bạn đã tạo tag trên máy mình.

## 6. Compose dùng `image:` để tìm nguồn chạy service

Trong Compose, cấu hình:

```yaml
services:
  api:
    image: demo-api:dev
```

có nghĩa service `api` cần image có reference `demo-api:dev`. Compose và Docker Engine sẽ tìm hoặc chuẩn bị image đó theo trạng thái cục bộ, cách khai báo `build:` và chính sách pull. **Tên ngắn không phải một chỉ thị “chỉ được dùng local”**: nếu image thiếu và chính sách cho phép, Docker có thể cố kéo reference đó từ registry mặc định.

Để tránh mơ hồ, hiểu ba cơ chế:

| Thuộc tính / lệnh | Vai trò | Trường hợp sử dụng |
| --- | --- | --- |
| `image:` | Đặt tên/tham chiếu image service cần dùng | Local alias hoặc registry-qualified reference |
| `build:` | Mô tả cách tạo image từ nguồn/Dockerfile | Phát triển, build ứng dụng riêng |
| `pull_policy: never` | Không tự pull image cho service; yêu cầu image đã có cục bộ | Lab/offline/local image đã tạo |
| `pull_policy: missing` | Dùng image cục bộ nếu có; nếu thiếu thì thử pull theo reference | Image được cache và có trên registry |
| `pull_policy: always` | Yêu cầu pull từ registry khi khởi chạy theo chính sách | Muốn kiểm tra/tag từ registry cho lần chạy |
| `pull_policy: build` | Yêu cầu build image; phải có khai báo `build:` phù hợp | Muốn build từ source đã thay đổi |
| `docker compose pull` | Pull image của các service từ registry theo cấu hình/lựa chọn lệnh | Chuẩn bị image trước `up` |
| `docker compose build` | Build các service có `build:` | Tạo image ứng dụng từ mã nguồn |
| `docker compose up` | Tạo/chạy hoặc cập nhật container theo cấu hình và image có hiệu lực | Áp dụng stack sau pull/build |

Các phiên bản Compose có thể bổ sung biến thể `pull_policy`, nhưng bốn giá trị trong bảng đủ để phân biệt tình huống cục bộ, registry và build. **Đừng thêm `pull_policy: build` vào service chỉ có `image:` mà không có `build:`**, vì không có nguồn Dockerfile để Compose tự build.

### 6.1. Image chỉ có `image:`

```yaml
services:
  web:
    image: demo-nginx:dev
    pull_policy: never
```

Cấu hình này yêu cầu `demo-nginx:dev` đã có trong image store của Engine hiện tại. Nếu chạy trên runner CI mới chưa có image đó, Compose sẽ không tự tìm nó ở registry. Bạn phải build, load hoặc pull image bằng một bước phù hợp trước khi chạy.

### 6.2. Build tại chỗ nhưng vẫn đặt tên image

Giả sử dự án có Dockerfile hợp lệ trong thư mục `./api`:

```yaml
services:
  api:
    build:
      context: ./api
    image: inventory-api:dev
    pull_policy: build
```

Trong ví dụ này, `image: inventory-api:dev` là **tên tag cho image được build**, còn `build.context` mới cho biết nguồn xây dựng. `pull_policy: build` diễn đạt ý định ưu tiên build từ mã nguồn của project.

Nếu khai báo đồng thời `build` và `image` nhưng không đặt `pull_policy`, hành vi lựa chọn pull/build tuân theo quy tắc Build Specification của Compose và có thể thử tìm image từ registry trước khi build nếu không tìm thấy. Khi cần kết quả build từ commit hiện tại, hãy dùng chính sách build rõ ràng hoặc lệnh build có chủ đích, sau đó kiểm tra image ID.

### 6.3. Image đã phát hành trong registry

```yaml
services:
  api:
    image: registry.example.com/team/inventory-api:1.4.0
    pull_policy: missing
```

Ở môi trường cần phân phối image cho nhiều host, reference có host registry rõ ràng giúp mọi máy biết nơi tìm image. Nhưng `pull_policy: missing` vẫn có thể dùng **tag đang cache** trên Engine mà không hỏi registry, ngay cả khi ai đó đã ghi đè tag từ xa. Muốn triển khai một nội dung chính xác, dùng version/digest được kiểm soát, quy trình pull rõ ràng và kiểm tra artifact phát hành.

### 6.4. `pull` chưa đồng nghĩa container được cập nhật

Giả sử service `api` đang chạy. Bạn thực hiện:

```bash
docker compose pull api
docker compose up -d api
```

`pull` chuẩn bị image; `up` mới so sánh và có thể tạo lại container để áp dụng image hoặc cấu hình khác. Chỉ chạy `docker compose pull` **không thay thế** container hiện đang chạy.

Tương tự, việc sửa tag image trong YAML mà chỉ chạy `docker compose restart` không bảo đảm container nhận image mới; cần `up` để Compose xét lại cấu hình.

## 7. Lab Compose hai service: local alias và image từ Docker Hub

Ta sẽ dùng đúng local alias `demo-nginx:dev` đã tạo ở phần 5 làm service web và một image Redis từ Docker Hub làm service lưu dữ liệu thử nghiệm. Lab minh họa đồng thời image, service, network, volume, biến môi trường, healthcheck và cách quan sát stack.

### 7.1. Điều kiện

- Docker Engine và Docker Compose V2 hoạt động.
- Đã chạy `docker pull docker.io/library/nginx:stable-alpine` và `docker image tag ... demo-nginx:dev` theo phần 5 **trên đúng Docker Engine/context** sẽ chạy Compose.
- Máy có thể pull `docker.io/library/redis:7-alpine`.
- Cổng `127.0.0.1:8088` chưa bị ứng dụng khác sử dụng.
- Tạo thư mục riêng, ví dụ `image-registry-lab/`, và lưu file `compose.yaml` bên dưới.

```yaml
name: image-registry-lab

services:
  web:
    image: demo-nginx:dev
    pull_policy: never
    ports:
      - "127.0.0.1:8088:80"
    networks:
      - internal
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  cache:
    image: docker.io/library/redis:7-alpine
    pull_policy: missing
    command: ["redis-server", "--appendonly", "yes"]
    environment:
      LAB_ENV: development
    volumes:
      - cache_data:/data
    networks:
      - internal
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  internal:

volumes:
  cache_data:
```

**Điều cần nhận biết:**

1. `web` dùng **tag cục bộ** `demo-nginx:dev` với `pull_policy: never`. Nếu tag không tồn tại trong Engine, lệnh `up` phải thất bại thay vì âm thầm tải tag cùng tên từ Docker Hub.
2. `cache` dùng **reference chỉ rõ Docker Hub**, và chính sách `missing` cho phép tải image nếu Engine chưa có.
3. Tên service (`web`, `cache`) độc lập với tên image (`demo-nginx`, `redis`). Các service nằm trong network `internal` và có thể phân giải nhau theo tên service.
4. Redis lưu dữ liệu trong named volume `cache_data`. Thay image hoặc tạo lại container theo `up` không tự xóa named volume.
5. Healthcheck xác minh Nginx trả HTTP và Redis trả `PONG`. Hai healthcheck giúp quan sát readiness cơ bản; không thay thế kiểm thử ứng dụng thực tế.
6. `LAB_ENV` là biến môi trường minh họa cho service Redis. Nó **không thay đổi địa chỉ registry** và không tự tạo tag image mới.

### 7.2. Chạy và kiểm tra

```bash
# Kiểm tra YAML đã nội suy trước khi chạy
docker compose -p image-ref-lab config --quiet

# Dựng stack, chờ running/healthy
docker compose -p image-ref-lab up -d --wait

# Xem container và image thực tế của project
docker compose -p image-ref-lab ps
docker compose -p image-ref-lab images

# Gọi web trên loopback của host
curl -sS http://127.0.0.1:8088/

# Đọc và ghi một dữ liệu thử nghiệm của Redis
docker compose -p image-ref-lab exec -T cache redis-cli SET tutorial:key persisted
docker compose -p image-ref-lab exec -T cache redis-cli GET tutorial:key
```

Trên Windows PowerShell cũ, `curl` có thể là alias của `Invoke-WebRequest`; sử dụng `curl.exe` nếu cần output giống CLI curl.

Kết quả mong đợi: `web` trả trang Nginx mặc định, Redis trả `OK` rồi `persisted`. `docker compose images` hiển thị image dùng bởi các container của project; `docker image ls` liệt kê tag cục bộ của toàn Engine. **Hai lệnh này không phải truy vấn danh mục image đang tồn tại trên registry từ xa**.

### 7.3. Thay tag cục bộ thành tên có registry mà không push

Ở phần 5.1, bạn đã tạo local alias:

```text
registry.example.com/training/demo-nginx:1.0.0
```

Để so sánh, tạo thêm `compose.registry-ref.yaml`:

```yaml
services:
  web:
    image: registry.example.com/training/demo-nginx:1.0.0
    pull_policy: never
```

Chạy với **cả hai file**:

```bash
docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml config

docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml up -d --wait

docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml images

docker image inspect --format '{{.Id}}' demo-nginx:dev
docker image inspect --format '{{.Id}}' \
  registry.example.com/training/demo-nginx:1.0.0
```

Hai reference vẫn có cùng image ID trong lab. Vì `pull_policy: never`, Compose **không cần kết nối** `registry.example.com` để chạy `web`: nó chỉ sử dụng tag cục bộ được tạo trước đó. Cấu hình `image` của `web` đã thay đổi nên Compose có thể tạo lại container, dù nội dung image giống nhau. Đây là bằng chứng thực nghiệm rằng **“địa chỉ chứa registry” chưa đồng nghĩa “vừa pull từ registry”**.

Lúc này project chạy với cấu hình đã ghép. Khi kiểm tra log hoặc thực hiện `down`, tiếp tục cung cấp đúng `-p` và bộ `-f`:

```bash
docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml ps

docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml down
```

`down` mặc định giữ named volume. Chỉ nếu muốn **xóa hoàn toàn dữ liệu lab**, chạy `down --volumes` với đúng project và bộ file; không dùng thao tác đó cho dữ liệu phát triển quan trọng hoặc production.

### 7.4. Nếu tag cục bộ thiếu thì sao?

Không cần thực sự xóa image để hiểu kết quả. Hãy hình dung chạy file `compose.yaml` trên một Engine **chưa** có `demo-nginx:dev`:

| Cấu hình | Engine có image? | Hành vi mong đợi |
| --- | --- | --- |
| `image: demo-nginx:dev`, `pull_policy: never` | Có | Dùng image cục bộ |
| `image: demo-nginx:dev`, `pull_policy: never` | Không | Báo không tìm thấy image cục bộ; **không pull** |
| `image: redis:7-alpine`, `pull_policy: missing` | Có | Thường dùng image đã cache |
| `image: redis:7-alpine`, `pull_policy: missing` | Không | Thử pull từ Docker Hub |
| `image: registry.example.com/team/api:1.0`, `pull_policy: always` | Bất kỳ | Thử lấy image từ registry được chỉ định; có thể thất bại nếu thiếu quyền/tên/registry |
| Có `build:` và `pull_policy: build` | Không cần image đã có | Build từ source được khai báo |

Không xóa image đang được project khác sử dụng chỉ để làm thí nghiệm. Nếu muốn kiểm tra trường hợp image thiếu, hãy dùng Engine hoặc môi trường lab độc lập và một tên image thử nghiệm riêng.

## 8. Từ máy phát triển đến registry: tag không phải push

Giả sử image ứng dụng được build từ Dockerfile:

```bash
# Minh họa: chỉ chạy trong thư mục thực sự có Dockerfile
docker build -t inventory-api:dev .

# Gắn tag đích cho registry của tổ chức
docker image tag inventory-api:dev \
  registry.example.com/team/inventory-api:1.4.0

# Xác nhận local tag tồn tại
docker image ls inventory-api
docker image ls registry.example.com/team/inventory-api
```

Đến đây image **vẫn chỉ có trên Engine nơi bạn build**, trừ khi bạn đã thực hiện push ở một bước khác. Để publish, phải thay `registry.example.com` bằng registry thật, có đường mạng và quyền ghi thích hợp:

```bash
# Ví dụ quy trình với registry thật đã được cấu hình
docker login registry.example.com
docker push registry.example.com/team/inventory-api:1.4.0
```

**Các lệnh có host `registry.example.com` ở trên chỉ mô tả quy trình**, không nên chạy nguyên văn với một registry không tồn tại. Khi làm việc thực tế, Docker client/CI cần nguồn credentials có quyền tối thiểu phù hợp; ưu tiên cơ chế đăng nhập an toàn như token qua input bảo mật thay vì đưa mật khẩu vào command line, Git hoặc log.

Máy triển khai có thể lấy image **sau khi push thành công**:

```bash
docker pull registry.example.com/team/inventory-api:1.4.0
```

Luồng phân phối:

```mermaid
flowchart LR
    SRC["Mã nguồn + Dockerfile"] --> BUILD["docker build<br/>inventory-api:dev"]
    BUILD --> STORE["Image store cục bộ"]
    STORE --> TAG["docker image tag<br/>registry.example.com/team/api:1.4"]
    TAG --> LOCAL["Tag mới vẫn nằm cục bộ"]
    LOCAL --> PUSH["docker push"]
    PUSH --> REG["Registry thật"]
    REG --> PULL["docker pull từ host khác"]
    PULL --> HOST["Image store trên host đích"]
    HOST --> UP["docker compose up"]
```

**Tách rõ ba bước:** `tag` đặt tên đích; `push` xuất bản; `pull` đưa nội dung từ registry về Engine khác. `docker compose up` tạo/chạy **container** từ image đã được lựa chọn theo chính sách.

## 9. Chọn chiến lược image theo môi trường Compose

| Bối cảnh | Reference tiêu biểu | Cách chuẩn bị | Điều cần bảo đảm |
| --- | --- | --- | --- |
| Phát triển cục bộ | `inventory-api:dev` | `build:` hoặc `docker compose build` | Đúng source/Dockerfile, không vô tình lấy image cùng tên từ registry |
| Kiểm thử tích hợp trên CI | `registry.example.com/team/api:commit-a12bc34` hoặc image build trong job | Build từ commit, test, dùng đúng image ID/tag của lượt chạy | Kết quả tái tạo được, project name riêng, database/volume thử nghiệm riêng |
| Triển khai một máy chủ | `registry.example.com/team/api:1.4.0` hoặc reference theo digest | Pull artifact đã kiểm thử, `up -d` | Có kế hoạch rollout/rollback, secrets, backup và healthcheck |
| Môi trường không có mạng registry | Image đã `load`/build trước, `pull_policy: never` | Chuẩn bị image trên đúng Engine | Không phụ thuộc pull tại thời điểm khởi tạo |

### 9.1. Phát triển

Để lặp lại vòng sửa mã → build → chạy, có thể khai báo:

```yaml
services:
  api:
    build:
      context: ./api
    image: inventory-api:dev
    pull_policy: build
    environment:
      APP_ENV: development
```

Image có tag cục bộ rõ ràng, Compose build từ mã nguồn. Khi chỉnh Dockerfile hoặc dependency, lệnh build lại giúp tránh chạy nhầm nội dung cũ. Bind mount/hot reload là cơ chế phát triển độc lập với cách chọn image, tùy ứng dụng.

### 9.2. Kiểm thử tích hợp

CI nên giữ **mối liên hệ giữa commit, image và kết quả test**. Một cách là build image từ commit, chạy integration test bằng Compose, rồi chỉ publish artifact đã được kiểm thử. Nếu runner khác cần pull image, publish bằng tag bất biến theo quy ước tổ chức hoặc digest; đừng dựa riêng vào `latest`.

Đồng thời:

- Dùng `-p` riêng cho mỗi job để cô lập container/network/volume.
- Tránh `container_name` và host port cố định khi nhiều job chạy song song.
- Đợi service phụ thuộc bằng healthcheck và kiểm soát kết quả test qua exit code.
- Dọn đúng volume **thử nghiệm** sau khi lưu log/báo cáo; tránh dùng chung dữ liệu production.

### 9.3. Triển khai một máy chủ

Ở host triển khai, cấu hình có thể nhận image reference qua biến môi trường:

```yaml
services:
  api:
    image: ${APP_IMAGE:?Can_cung_cap_APP_IMAGE}
    restart: unless-stopped
    environment:
      APP_ENV: production
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 5
```

Đây là **mẫu minh họa**: image API thật phải có executable `/app/healthcheck` hoặc bạn phải thay lệnh test phù hợp. `APP_IMAGE` phải được cấp bằng tag hoặc digest hợp lệ của artifact đã phát hành, không phải giá trị ví dụ không tồn tại.

Quy trình triển khai thường gồm:

1. Xác nhận image reference, quyền registry và bản phát hành cần triển khai.
2. `docker compose config --quiet` để kiểm tra biến nội suy; tránh công khai `config` nếu có secrets.
3. `docker compose pull` nếu image được lấy từ registry, sau đó `docker compose up -d --wait` để áp dụng.
4. Kiểm tra log, healthcheck và smoke test từ đường truy cập thật.
5. Có backup/restore dữ liệu volume, phương án rollback image và đánh giá tương thích migration.

Việc pin image không tự đảm bảo **high availability**: trên một host, sự cố host vẫn có thể làm toàn bộ stack dừng. Image và registry giải quyết phân phối artifact; volumes, secrets, healthcheck và kế hoạch khôi phục giải quyết những mối quan tâm vận hành khác.

## 10. Những hiểu nhầm thường gặp

| Nhận định / hiện tượng | Phân tích đúng | Cách xử lý |
| --- | --- | --- |
| “Tên `my-api:dev` chắc chắn chỉ ở local.” | Tên ngắn có thể được tìm ở registry mặc định khi chính sách cho phép và image không có cục bộ. | Dùng `pull_policy: never` khi cần bắt buộc local; chuẩn bị image trước. |
| “Có `registry.example.com/...` trong `docker image ls` nghĩa là đã push.” | `docker image tag` tự tạo tên có registry trên Engine mà không upload. | Xác thực push thành công và quyền truy cập từ host khác. |
| “`docker image ls` hiển thị toàn bộ tag trên registry.” | Lệnh này liệt kê image/tag trong image store cục bộ của Docker Engine. | Sử dụng registry API/UI/công cụ manifest nếu cần kiểm tra repository từ xa. |
| “Đổi tên tag làm image code thay đổi.” | `docker image tag` chỉ gắn thêm tên cho image hiện có. | Build lại từ source khi nội dung cần thay đổi. |
| “`latest` luôn mới nhất.” | `latest` là một tag có thể trỏ đến bất kỳ phiên bản nào. | Dùng version/tag kiểm soát hoặc digest cho môi trường cần tái lập. |
| “Image ID và digest registry luôn giống nhau.” | Image ID và manifest digest có thể đại diện cho đối tượng khác nhau. | So sánh đúng loại digest/manifest, platform và image metadata. |
| “Chạy `docker compose pull` là đã update app.” | Pull chỉ chuẩn bị image; container hiện có vẫn chạy image trước khi được tạo lại. | Dùng `up -d` sau pull và xác minh container/ứng dụng. |
| “Compose lỗi `pull access denied` nghĩa là Dockerfile sai.” | Có thể sai tên namespace, registry, credentials hoặc tag không tồn tại. | Kiểm tra reference, `docker login`, quyền đọc repository và chính sách pull/build. |
| “`docker compose build` có thể build mọi service.” | Chỉ service khai báo `build:` phù hợp mới có nguồn để build. | Thêm Dockerfile/context hoặc dùng image từ registry. |
| “Hai image khác tag sẽ có dữ liệu database riêng.” | Tag image không phân chia dữ liệu runtime; volume do cấu hình quyết định. | Dùng project/volume riêng, backup và kiểm soát `down --volumes`. |
| “Dùng địa chỉ registry là đủ để bảo mật image.” | Cần xác thực, TLS, quyền truy cập, kiểm tra provenance/signature và quản lý secrets theo yêu cầu. | Thiết kế chính sách registry, không ghi credentials thật vào YAML/Git. |

## 11. Quy trình chẩn đoán khi Compose không tìm thấy image

Thực hiện theo thứ tự:

1. **Xem reference hiệu lực:** giá trị `image:` sau nội suy và ghép file là gì? Có nhầm registry, namespace, tag hoặc digest không?
2. **Kiểm tra Engine/context:** bạn build/pull trên cùng Docker Engine đang chạy Compose chưa? Đổi Docker context có thể khiến image cục bộ “biến mất” khỏi góc nhìn của lệnh.
3. **Xem image cục bộ:** dùng `docker image ls` hoặc `docker image inspect <reference>`. Tag có thật không?
4. **Xem chính sách:** `pull_policy: never` đòi image có sẵn; `missing` có thể pull; `always` yêu cầu truy cập registry; `build` cần Dockerfile/context.
5. **Xem quyền registry:** DNS, TLS, authentication, quyền pull và tag có tồn tại không?
6. **Quan sát container:** nếu pull/build thành công nhưng service vẫn lỗi, vấn đề có thể nằm ở command, environment, healthcheck, network, secret hoặc volume.

Các lệnh hỗ trợ:

```bash
# Lệnh chạy trong thư mục có compose.yaml
docker compose -p image-ref-lab config
docker compose -p image-ref-lab images
docker compose -p image-ref-lab ps -a
docker compose -p image-ref-lab logs --tail=100 web

# Kho image cục bộ trên Engine hiện tại
docker image ls
docker image inspect demo-nginx:dev

# Xem Docker client đang hướng tới Engine/context nào
docker context show
```

`config` có thể in giá trị biến đã được nội suy; không chia sẻ output chứa password hoặc token. `docker compose images` chỉ hữu ích khi project đã có container tương ứng; nếu không thấy image trong lệnh này, không tự kết luận registry không có image.

## 12. Bài tập tự kiểm tra

### Bài 1. Local tag hay registry?

Một developer chạy:

```bash
docker build -t billing-api:dev .
docker image tag billing-api:dev registry.example.com/team/billing-api:2.0.0
```

Họ nói: “Image đã nằm trên registry vì tên có `registry.example.com`.” Nhận định này đúng không?

**Gợi ý đáp án:** Sai. Hai thao tác trên chỉ build và tag **cục bộ**. Cần đăng nhập registry thật nếu yêu cầu, rồi `docker push registry.example.com/team/billing-api:2.0.0` và xác minh kết quả; host khác chỉ pull được khi registry đã có image và có quyền đọc.

### Bài 2. Hai reference cùng image ID

`docker image inspect` của `demo-nginx:dev` và `registry.example.com/training/demo-nginx:1.0.0` trả cùng image ID. Điều đó chứng minh gì và **không chứng minh** điều gì?

**Gợi ý đáp án:** Chứng minh hai reference hiện trỏ đến cùng image trong **image store cục bộ đang kiểm tra**. Không chứng minh image đã push hoặc hai tag trên registry từ xa đang trỏ đến cùng manifest.

### Bài 3. Vì sao CI báo không tìm thấy image?

Máy developer có `inventory-api:dev` nên `docker compose up` chạy thành công. CI runner mới dùng:

```yaml
services:
  api:
    image: inventory-api:dev
    pull_policy: never
```

Nhưng CI báo image không tồn tại. Hãy nêu hai cách xử lý.

**Gợi ý đáp án:** Runner là Engine khác, không có image cục bộ. Có thể (1) build image từ Dockerfile trong chính job CI và dùng `build:`/`pull_policy: build`; hoặc (2) pull/load image đã được xuất bản hoặc chuyển giao trước đó, dùng reference phù hợp và quyền registry, rồi chạy Compose.

### Bài 4. Một tên thiếu registry

Hai reference `team/api:1.0` và `registry.internal.example/team/api:1.0` có cùng ý nghĩa không?

**Gợi ý đáp án:** Không. Khi cần pull, `team/api:1.0` thường được hiểu là repository `team/api` tại Docker Hub mặc định. Reference thứ hai chỉ rõ registry host `registry.internal.example`. Tên và nguồn phân phối khác nhau dù repository/tag giống ở phần sau.

### Bài 5. Tag và digest

Hai máy triển khai lần lượt pull `registry.example.com/team/api:latest` vào thứ Hai và thứ Sáu. Có bảo đảm nhận nội dung giống nhau không? Nếu cần định danh artifact ổn định, nên làm gì?

**Gợi ý đáp án:** Không, tag có thể được cập nhật giữa hai thời điểm. Sử dụng tag phát hành được quản trị chặt hoặc digest manifest đã xác minh; lưu dấu artifact/commit và kiểm tra image sau pull.

### Bài 6. Image và volume

Nhóm cập nhật `postgres:16` sang một tag PostgreSQL khác trong Compose, sau đó muốn dùng `down --volumes` để “làm sạch image cũ”. Hãy chỉ ra rủi ro.

**Gợi ý đáp án:** `down --volumes` ảnh hưởng **volume dữ liệu runtime**, không phải cách xóa image cũ; có thể gây mất database. Nâng cấp PostgreSQL còn cần quy trình tương thích dữ liệu/migration/backup. Dọn image và dữ liệu phải là hai quyết định riêng.

### Bài 7. Chọn `pull_policy`

Chọn một chính sách hợp lý cho từng yêu cầu:

1. Lab offline đã tạo image bằng `docker image tag` và muốn chắc chắn không truy cập registry.
2. Service phụ thuộc Redis có thể sử dụng image cục bộ, nếu thiếu thì tải từ Docker Hub.
3. Service ứng dụng có `build: ./api` và luôn muốn build từ mã nguồn hiện tại.
4. Host cần yêu cầu kiểm tra/pull image từ registry ở lần triển khai.

**Gợi ý đáp án:** (1) `never`; (2) `missing`; (3) `build`; (4) `always` kết hợp reference/version/digest và quy trình phát hành phù hợp. Trong mọi trường hợp, thử nghiệm thực tế và xem image ID/healthcheck để xác minh nội dung đã chạy.

## 13. Checklist trước khi dùng image trong Compose

- [ ] Tôi phân biệt **image local đã có trên Engine** với **tham chiếu đến repository trong registry**.
- [ ] Tôi biết khi nào reference thiếu host sẽ được hiểu theo registry mặc định.
- [ ] Tôi không viết `https://` vào trường `image:`.
- [ ] Tôi hiểu `docker image tag` chỉ tạo tên cục bộ; `push` mới publish và `pull` mới tải từ registry.
- [ ] Tôi chọn `image:`, `build:` và `pull_policy` đúng theo môi trường phát triển, CI hoặc triển khai.
- [ ] Tôi kiểm tra Docker context và image/tag cục bộ khi Compose báo không tìm thấy image.
- [ ] Tôi không đánh đồng image ID với manifest digest hoặc coi tag `latest` là bất biến.
- [ ] Tôi giữ tag/commit/digest artifact đã được kiểm thử để có thể tái tạo và rollback.
- [ ] Tôi bảo vệ thông tin đăng nhập registry, biến môi trường và secrets khỏi Git, log và output công khai.
- [ ] Tôi hiểu cập nhật image không tự xóa/migrate dữ liệu volume; đã có backup và kế hoạch phục hồi khi dữ liệu quan trọng.
- [ ] Tôi dùng cùng project name/bộ file Compose khi `up`, `ps`, `logs` và `down` để không thao tác nhầm stack.

**Ghi nhớ:** `inventory-api:dev` và `registry.example.com/team/inventory-api:1.4.0` đều là **image reference**. Tên có registry cho biết nơi Docker sẽ tìm repository khi phải trao đổi với registry; nó **không bảo đảm** image đã được push. Muốn biết image có trên máy, kiểm tra image store; muốn phân phối, dùng build/tag/push/pull đúng quy trình; muốn Compose chạy image đúng, kiểm soát `image`, `build`, `pull_policy` và phiên bản/digest. Những phân biệt này giúp stack đa container tái tạo được ở máy phát triển, CI và máy chủ triển khai.
