# Tránh phụ thuộc vào thay đổi thủ công bên trong container đang chạy

## Mục tiêu và bối cảnh

Trong chương **Cấu hình chạy** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, các khái niệm Docker Engine, image, container, Dockerfile, BuildKit và Compose giúp chúng ta đóng gói và khởi chạy ứng dụng. Vấn đề thường gặp sau khi triển khai là: ứng dụng chỉ chạy được sau khi ai đó dùng `docker exec` để sửa file, cài gói, đổi quyền hoặc chép mã mới trực tiếp vào một container đang chạy. Nếu những thao tác đó không được chuyển thành cấu hình hoặc bản dựng chính thức, hệ thống có thể hỏng ở lần triển khai tiếp theo.

Module Docker còn yêu cầu kiểm soát tài nguyên, bảo mật chuỗi cung ứng và xử lý sự cố vận hành. Muốn đáp ứng các yêu cầu đó, mỗi container phải có thể được tạo lại từ **image, cấu hình và nguồn dữ liệu được quản lý**, thay vì phụ thuộc vào lịch sử thao tác trên một instance cụ thể.

Sau bài học, người học có thể:

1. Phân biệt image, writable layer, named volume, bind mount và cấu hình runtime.
2. Giải thích vì sao sửa file bằng `docker exec`, cài package lúc chạy hoặc `docker cp` có thể tạo **configuration drift**.
3. Phân biệt trạng thái sau `docker restart` và sau khi xóa, tạo lại container.
4. Chọn nơi quản lý đúng cho mã nguồn, dependency, tham số runtime, secret và dữ liệu bền vững.
5. Chuyển một hotfix thủ công thành Dockerfile/Compose có thể build, kiểm thử, triển khai lại và rollback.
6. Thu thập bằng chứng debug mà không biến thay đổi tạm thời thành phụ thuộc vận hành.

> **Nguyên tắc:** Nếu xóa container hiện tại rồi tạo container mới từ cùng bản phát hành, cấu hình đã công bố và storage được chỉ định mà ứng dụng không thể hoạt động tương đương, thì quy trình triển khai còn thiếu một phần trạng thái quan trọng.

## 1. Vì sao container có thể bị lệch khỏi image?

Image gồm các layer filesystem được tạo trong quá trình build. Khi Docker Engine tạo container, nó thường cung cấp **writable layer** riêng để tiến trình trong container ghi file. Một số đường dẫn có thể được mount từ bên ngoài, chẳng hạn Docker volume hoặc thư mục trên host.

```mermaid
flowchart TB
    SRC["Git / Dockerfile / lockfile"] --> BUILD["docker build / BuildKit"]
    BUILD --> IMG["Image được quản lý theo digest"]
    IMG --> A["Container A"]
    IMG --> B["Container B tạo mới"]
    A --> WA["Writable layer A<br/>chứa thay đổi thủ công"]
    B --> WB["Writable layer B<br/>bắt đầu từ image"]
    CONFIG["Compose / runtime config"] --> A
    CONFIG --> B
    STORE["Named volume / external storage"] --> A
    STORE --> B
```

Một chỉnh sửa trực tiếp vào `/etc/app/config.yml` hay `/app/server.js` thường đi vào writable layer **nếu đường dẫn không được mount**. Nó không tự cập nhật Dockerfile, image trong registry, Git hay cấu hình Compose.

| Thao tác | Container ID | Writable layer đang có | Hệ quả với sửa tay |
| --- | --- | --- | --- |
| `docker stop` rồi `docker start` | Giữ nguyên | Giữ nguyên | File đã sửa thường vẫn còn |
| `docker restart` | Giữ nguyên | Giữ nguyên | File đã sửa thường vẫn còn |
| `docker rm` rồi `docker run` lại | ID mới | Tạo từ image | Sửa tay ở lớp ghi cũ bị mất |
| `docker compose up` khi phải recreate | ID mới cho service được tạo lại | Tạo từ image | Sửa tay ở lớp ghi cũ bị mất |
| Chạy replica trên host khác | Instance mới | Không có layer cũ | Sửa tay ở container trước không đi theo |

Do đó, phát biểu “thay đổi trong container mất ngay khi restart” **không chính xác**: restart cùng container thường giữ writable layer. Chúng mất khi container bị **xóa và tạo mới**. Nếu một file nằm trên volume hoặc bind mount, thay đổi có thể sống qua recreate; lúc đó cần kiểm soát trạng thái của storage bên ngoài.

### 1.1. Configuration drift là gì?

**Configuration drift** là trạng thái thực tế của một instance khác với điều được mô tả bởi source, artifact và cấu hình triển khai được quản lý. Ví dụ, hai container cùng image tag nhưng container thứ nhất được cài thủ công thư viện `curl`, sửa cổng trong file config và `chown` một thư mục. Container thứ hai không có những sửa đổi đó. Hệ thống có vẻ đúng trên host thứ nhất nhưng không tái lập được trên host thứ hai.

Drift ảnh hưởng tới:

- **Tính tái tạo:** không thể dựng môi trường mới chỉ từ image và manifest.
- **Triển khai và rollback:** bản phát hành mới vô tình xóa hotfix, hoặc rollback không quay về cấu hình đã được kiểm duyệt.
- **Bảo mật:** gói được cài ngoài pipeline không qua kiểm tra phiên bản, SBOM, quét lỗ hổng và đánh giá quyền.
- **Xử lý sự cố:** thiếu bằng chứng ai đã thay gì, lúc nào, vì sao.
- **Tính sẵn sàng:** mất host hoặc container recreate có thể làm mất điều kiện cần để ứng dụng chạy.

## 2. Thí nghiệm: sửa file trong container đang chạy

Thực hiện trên **Docker Engine dùng để học**, có thể pull `nginx:stable-alpine`. Các tên container `rc10-*` và cổng loopback 18080 dành cho ví dụ; kiểm tra chúng chưa được dùng trước khi chạy.

```bash
# Tạo container từ image Nginx.
docker run -d --name rc10-drift \
  -p 127.0.0.1:18080:80 nginx:stable-alpine

# Quan sát trang có sẵn.
curl -fsS http://127.0.0.1:18080/ | head

# Sửa file HTML trực tiếp trong writable layer của container.
docker exec rc10-drift sh -c \
  'printf "%s\n" "<h1>MANUAL HOTFIX</h1>" > /usr/share/nginx/html/index.html'
curl -fsS http://127.0.0.1:18080/

# Docker ghi nhận những file đã thay đổi trong writable layer.
docker diff rc10-drift

# Restart CÙNG container: hotfix vẫn tồn tại.
docker restart rc10-drift
curl -fsS http://127.0.0.1:18080/

# Xóa và tạo container MỚI từ image đã có.
docker stop rc10-drift
docker rm rc10-drift
docker run -d --name rc10-drift \
  -p 127.0.0.1:18080:80 nginx:stable-alpine
curl -fsS http://127.0.0.1:18080/ | head

# Dọn container demo sau khi kiểm tra.
docker stop rc10-drift
docker rm rc10-drift
```

Kết quả dự kiến: sau `docker exec` và `docker restart`, trang hiển thị `MANUAL HOTFIX`. Sau khi `docker rm` và tạo lại, Nginx dùng lại nội dung từ image. Thay đổi đó chưa từng trở thành một phần của image.

Tag `stable-alpine` có thể được cập nhật theo thời gian. Trong thực hành ngắn, hai lần chạy dùng cùng image cục bộ; còn khi so sánh deployment thực tế, cần kiểm tra **image ID/digest**, vì cùng một tag không nhất thiết trỏ đến cùng nội dung ở các thời điểm khác nhau.

### 2.1. Quan sát container nhưng không nhầm với image

```bash
docker ps -a
docker inspect --format '{{.Image}}' <container-id>
docker inspect --format '{{json .Mounts}}' <container-id>
docker diff <container-id>
docker image inspect <image:tag>
```

`docker diff` liệt kê thay đổi filesystem ở writable layer; nó **không phản ánh nội dung thay đổi trong named volume/bind mount**. `docker image inspect` mô tả image, không chứng minh writable layer của từng container trùng với nội dung image.

Trước khi dùng lệnh có tác động, nên kiểm tra Docker context và host mục tiêu:

```bash
docker context show
docker info --format '{{.Name}}'
```

CLI có thể đang trỏ tới daemon từ xa qua context hoặc `DOCKER_HOST`; thao tác trong terminal hiện tại không bảo đảm bạn đang sửa đúng host dự định.

## 3. Các thay đổi thủ công thường tạo phụ thuộc ẩn

| Thao tác | Có thể chữa được điều gì trước mắt? | Rủi ro về sau | Nơi sửa phù hợp |
| --- | --- | --- | --- |
| `apk add`/`apt install` lúc chạy | Bổ sung một binary bị thiếu | Container mới không có package | Dockerfile và manifest dependency |
| Sửa `/etc/app/config.yml` bằng shell | Thay cấu hình của một instance | Không đi theo bản deploy mới | Config file có quản lý/Compose |
| `export APP_MODE=prod` trong `docker exec` | Đặt biến cho shell debug | Không đổi môi trường PID 1 | Khai báo env khi tạo container |
| `docker cp hotfix.jar container:/app/` | Chép nhanh artifact mới | Artifact mất khi recreate | Sửa source, build image mới |
| `chmod` hoặc `chown` | Chữa lỗi quyền một lần | Có thể mất hoặc sửa nhầm mount trên host | Dockerfile, UID/GID và quyền storage |
| Sửa Nginx config rồi reload | Cho instance hiện tại dùng rule mới | Replica/instance khác vẫn cũ | Git/config management và rollout |
| Ghi database vào writable layer | Có dữ liệu để ứng dụng chạy | Xóa container có thể xóa dữ liệu duy nhất | Volume, database và backup |
| Lưu token vào file trong container | Ứng dụng truy cập upstream | Khó xoay vòng, có nguy cơ lộ secret | Secret provider với quyền tối thiểu |

### 3.1. `docker exec` tạo tiến trình mới, không đổi môi trường của tiến trình chính

Ví dụ sau chỉ gán biến cho tiến trình `env` được chạy bởi `docker exec`:

```bash
docker exec -e APP_FEATURE=enabled <container-id> env
```

Nó không thêm biến vào tiến trình ứng dụng đã chạy từ trước. Tương tự, lệnh `export APP_FEATURE=enabled` trong một shell mới không thay đổi biến môi trường của PID 1. Muốn áp dụng cấu hình runtime, cần truyền biến khi tạo tiến trình/container rồi tạo lại workload theo phương thức được hỗ trợ.

`docker compose restart` khởi động lại container đang tồn tại và **không áp dụng các thay đổi trong `compose.yaml`**, ví dụ một biến môi trường mới. Thông thường cần `docker compose up -d` để Compose áp dụng cấu hình hiện tại và recreate service khi cần.

### 3.2. `docker commit` là công cụ snapshot, không phải nguồn build có thể kiểm toán

```bash
# Ví dụ cú pháp, không dùng làm quy trình phát hành thông thường.
docker commit <container-id> local/debug-snapshot:incident-123
```

`docker commit` tạo image từ những thay đổi filesystem có thể commit của container, nhưng **không đưa dữ liệu mounted volumes vào image**. Nó cũng không tạo ra Dockerfile mô tả vì sao package được cài, lệnh build nào đã chạy, dependency lấy từ đâu và đã kiểm thử ra sao. Image commit có thể vô tình chứa secret đã ghi trong writable layer.

Đối với điều tra sự cố, snapshot có thể hữu ích nếu được quản lý như artifact nhạy cảm có thời hạn. Về lâu dài, phải truy nguyên thay đổi, cập nhật source/Dockerfile/config, build qua pipeline và triển khai bản phát hành đã kiểm tra.

## 4. Phân loại đúng loại trạng thái

Từ góc nhìn vận hành, không phải mọi thứ đều nên đưa vào image. Mỗi loại thông tin cần một nguồn quản lý phù hợp.

| Loại trạng thái | Nguồn quản lý | Nguyên tắc |
| --- | --- | --- |
| Mã nguồn, binary, thư viện | Git, Dockerfile, BuildKit, image và registry | Đóng gói trong artifact được kiểm tra |
| Lệnh khởi động, port, user, CPU/RAM, network | Dockerfile, Compose/orchestrator | Mô tả khi tạo container; theo dõi thay đổi |
| Cấu hình ứng dụng không nhạy cảm | Env, file config, Compose `configs` | Quản lý theo môi trường và phiên bản |
| Mật khẩu, token, private key | Secret manager, Compose secrets với kiểm soát quyền | Cấp quyền theo nhu cầu; có quy trình rotate |
| Database, uploads và dữ liệu nghiệp vụ | Named volume, storage ngoài, database | Sao lưu, thử restore, kiểm soát quyền |
| File tạm, cache có thể làm mới | Writable layer, tmpfs hoặc cache volume | Chấp nhận mất khi recreate nếu đã thiết kế |
| Log, trace, crash dump | Log collector, metrics và artifact storage | Thu ra ngoài trước khi container bị xóa |

### 4.1. Dependency thuộc về bước build

Nếu ứng dụng Python thực sự cần `ffmpeg` tại runtime, thay vì mỗi lần chạy đều `docker exec apt install ffmpeg`, hãy đưa dependency vào Dockerfile:

```dockerfile
FROM python:3.13-slim
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "main.py"]
```

Đây là ví dụ minh họa, yêu cầu dự án có `requirements.txt` và `main.py`. Trong production cần khóa dependency, kiểm tra base image, chạy tiến trình ít quyền, quét lỗ hổng và cập nhật bảo mật. Lợi ích của Dockerfile là **mọi container của cùng bản build có cùng dependency từ image**, không cần người vận hành cài bổ sung khi chạy.

Để kiểm soát chuỗi cung ứng, có thể pin base image theo digest đã xác minh, khóa phiên bản thư viện, tạo SBOM và ghi nhận nguồn gốc build. Cài gói trực tiếp trong container đang chạy bỏ qua phần lớn những bước đó.

### 4.2. Tham số runtime phải được khai báo

Ví dụ với một image ứng dụng giả định có khả năng đọc `APP_MODE` và lắng nghe `8080`:

```bash
docker run -d --name api-demo \
  -e APP_MODE=production \
  --memory=512m --cpus=1 \
  -p 127.0.0.1:18080:8080 \
  example/api:1.0.0
```

Biến môi trường, port mapping, mounts và nhiều thuộc tính khác được xác định khi **tạo** container. `docker update` chỉ cho phép chỉnh một số giới hạn tài nguyên và chính sách phù hợp; không có lệnh chung để thay toàn bộ image, biến môi trường hoặc port mapping của container cũ. Muốn thay các thuộc tính đó, thường phải tạo lại container từ cấu hình mới.

Nên mô tả chúng trong Compose hoặc manifest triển khai có quản lý để tránh phải chép tham số từ lịch sử terminal của một cá nhân.

### 4.3. File cấu hình, mount và vòng đời ứng dụng

- **Đóng file vào image:** phù hợp với cấu hình gắn chặt với một bản phát hành và giống nhau ở mọi instance.
- **Bind mount chỉ đọc:** phù hợp khi nguồn cấu hình nằm trên host và được quản lý riêng, nhưng làm deployment phụ thuộc vào sự tồn tại/quyền của file host.
- **Compose `configs`:** cung cấp cách khai báo config cho service. Với Compose local, config từ `file:` thường có nguồn trên host; nó không tự tạo kho cấu hình tập trung.
- **Named volume:** phù hợp với dữ liệu cần tồn tại sau khi container bị xóa; không phải nơi mặc định để giữ bản vá code hoặc config không có version.
- **`tmpfs`:** thích hợp với scratch file hoặc dữ liệu tạm không cần bền vững.

Khi mount một volume lên đường dẫn vốn có file trong image, nội dung image có thể bị che đi trong lúc mount. Với volume rỗng, Docker có quy tắc sao chép dữ liệu khởi tạo theo cấu hình mount; không nên dùng hành vi này như công cụ migration hoặc versioning cho dữ liệu nghiệp vụ.

## 5. Chuyển bản sửa thủ công thành một build có thể tái tạo

Ở thí nghiệm Nginx, thay vì `docker exec` để ghi HTML, hãy quản lý nội dung trang cùng Dockerfile trong một thư mục source.

### 5.1. Cấu trúc dự án

```text
runtime-config-demo/
├── Dockerfile
├── compose.yaml
└── site/
    └── index.html
```

**`site/index.html`:**

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Managed release</title></head>
  <body><h1>Trang được tạo từ source</h1></body>
</html>
```

**`Dockerfile`:**

```dockerfile
FROM nginx:stable-alpine
COPY site/index.html /usr/share/nginx/html/index.html
```

**`compose.yaml`:**

```yaml
services:
  web:
    build:
      context: .
    image: local/runtime-config-demo:1.0
    ports:
      - "127.0.0.1:18081:80"
    restart: unless-stopped
```

Ở đây `COPY` đưa file vào **image trong lúc build**. Cấu hình `build` mô tả nguồn build, `image` đặt tên artifact, `ports` và `restart` khai báo cách container được tạo. Trong production, nên tách pipeline build và pipeline deploy: CI build, kiểm thử, scan, xuất image đã được định danh bằng digest; môi trường chạy sử dụng đúng artifact đã duyệt.

### 5.2. Build, triển khai, thay đổi và recreate

Chạy từ thư mục `runtime-config-demo/`:

```bash
docker compose config
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:18081/
```

Kết quả là trang **“Trang được tạo từ source”**. Khi cần sửa nội dung, hãy sửa file `site/index.html` và commit thay đổi theo quy trình Git, rồi chạy:

```bash
docker compose up -d --build --force-recreate web
curl -fsS http://127.0.0.1:18081/
```

`--build` yêu cầu build trước khi chạy; `--force-recreate` minh họa rõ việc tạo container mới, kể cả khi Compose không phát hiện thay đổi. Với service production, phải đánh giá thời gian gián đoạn và chọn chiến lược rollout phù hợp thay vì ép recreate vô điều kiện.

Sau bài thực hành:

```bash
docker compose down
```

Với mẫu này, không cần volume lưu HTML vì nội dung được quản lý trong image. `docker compose down` xóa các container/network của project theo quy tắc Compose; mặc định không xóa named volumes. Không thêm `-v` vào lệnh teardown một project đang có dữ liệu quan trọng nếu chưa xác định tác động.

### 5.3. Vì sao `restart` không áp dụng cấu hình mới?

Giả sử service sau có trong Compose:

```yaml
services:
  worker:
    image: example/worker:1.0
    environment:
      LOG_LEVEL: info
```

Thay `LOG_LEVEL: info` thành `LOG_LEVEL: debug` rồi chạy:

```bash
docker compose restart worker
```

Lệnh trên khởi động lại **container cũ** và không áp dụng phần cấu hình vừa sửa trong `compose.yaml`. Cách thông thường để áp dụng trạng thái khai báo mới là:

```bash
docker compose config
docker compose up -d worker
```

Compose sẽ kiểm tra cấu hình và image để quyết định tạo lại container khi cần. Nếu cần chắc chắn thử recreate thì có thể dùng `--force-recreate`. Không dùng `--no-deps` nếu dependency của service chưa sẵn sàng. Đối với biến môi trường gốc của ứng dụng, việc tạo container mới với giá trị mới thường là bắt buộc.

### 5.4. Phát hành theo digest thay vì hotfix mỗi replica

Một image có thể được gán nhiều tag và tag có thể đổi nội dung. Bản phát hành đáng tin cậy cần ghi lại **digest thực tế**, tham chiếu tới commit, tập dependency và bản cấu hình đã triển khai. Trong quy trình triển khai nhiều host:

1. Build cùng một artifact từ source được duyệt.
2. Chạy test và kiểm tra bảo mật; ghi nhận SBOM/provenance khi có yêu cầu.
3. Push image vào registry với quyền truy cập được quản lý.
4. Triển khai cùng digest lên các host/replica.
5. Kiểm tra sức khỏe thực tế, log, metric và chức năng nghiệp vụ.
6. Rollback image và config theo bản phát hành, có quy trình riêng cho database migration.

Không thực hiện `docker exec` và cài package riêng trên mỗi replica để “đồng bộ”, vì lúc đó không có nguồn chính thức nào ghi lại chính xác kết quả cuối cùng.

## 6. Khai báo cấu hình theo môi trường và bảo vệ secret

Một ứng dụng có thể chạy cùng image ở development, staging và production nhưng nhận **giá trị cấu hình khác nhau** tại thời điểm tạo container. Với image API giả định biết đọc `APP_MODE`, `LOG_LEVEL`, `DB_PASSWORD_FILE`, Compose có thể mô tả như sau:

```yaml
# compose.yaml - image minh họa cần thay bằng image thật
services:
  api:
    image: example/api:1.0.0
    environment:
      APP_MODE: ${APP_MODE:-production}
      LOG_LEVEL: ${LOG_LEVEL:-info}
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - appdata:/var/lib/myapp
    restart: unless-stopped

volumes:
  appdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong mẫu này:

- `${APP_MODE:-production}` là cú pháp **interpolation của Compose**. Giá trị có thể đến từ môi trường shell hoặc tệp `.env` mà Compose dùng để nội suy; Compose tạo container với giá trị đã giải quyết.
- Biến `DB_PASSWORD_FILE` là quy ước **ứng dụng cụ thể phải hỗ trợ**. Docker Engine không tự hiểu mọi biến có hậu tố `_FILE`.
- `secrets` cấp file cho container ở `/run/secrets/db_password`; trong Compose cục bộ, file nguồn nằm trên host. Cơ chế này không tự đồng nghĩa một secret manager mã hóa tập trung.
- `appdata` giữ dữ liệu tách khỏi writable layer của container, nhưng volume không tự backup hay replicate.
- Không commit `./secrets/db_password.txt` và không đặt mật khẩu thô trong `environment`; hạn chế quyền file, quản lý thời gian sống và quy trình xoay vòng.

Sau khi thay giá trị môi trường trong nguồn cấu hình được quản lý, kiểm tra Compose rồi tạo lại service theo phương thức được phép:

```bash
docker compose config
docker compose up -d api
```

**Cẩn trọng với đầu ra:** `docker compose config` có thể hiển thị giá trị môi trường nhạy cảm trong một số kiểu cấu hình; không đưa toàn bộ kết quả lên CI log công khai. `docker inspect` cũng có thể lộ env cho người có quyền đọc Docker daemon. Secret còn có thể rò qua log ứng dụng, command-line và artifact, nên cần kiểm soát ở các lớp tương ứng.

### 6.1. Cập nhật bind mount có làm ứng dụng tự reload?

Không có bảo đảm chung. File được bind mount có thể thay đổi trên host và nhìn thấy trong container, nhưng ứng dụng có thể chỉ đọc config **một lần lúc khởi động**. Nginx hỗ trợ kiểm tra cấu hình và reload theo cơ chế riêng; ứng dụng khác có thể dùng `SIGHUP`, HTTP management endpoint hoặc bắt buộc restart.

Quy trình đúng là **sửa nguồn cấu hình được quản lý → validate → reload/rollout có kiểm soát → kiểm tra hành vi**. Việc có thể chỉnh file live không có nghĩa mọi người được phép bypass review và quản lý phiên bản.

## 7. Dữ liệu có trạng thái và quyền ghi

Không được nhầm “không sửa file thủ công trong container” với “không cho ứng dụng ghi dữ liệu”. Nhiều ứng dụng cần ghi database, upload, session hoặc cache. Chúng cần **storage thích hợp**, với vòng đời tách biệt với container.

| Đường ghi | Điều gì xảy ra khi recreate? | Cách dùng phù hợp |
| --- | --- | --- |
| Writable layer | Mất theo container cũ | File tạm có thể bỏ |
| Named volume | Dữ liệu thường còn trên host/storage đó | Database, uploads, dữ liệu phải giữ |
| Bind mount | File còn trên host tương ứng | File cấu hình hoặc dữ liệu host có quản lý |
| `tmpfs` | Dữ liệu tạm mất khi dỡ mount/dừng | Scratch tạm hoặc dữ liệu ngắn hạn |
| Database/storage bên ngoài | Tồn tại theo cơ chế của dịch vụ đó | Dữ liệu nhiều instance, yêu cầu RPO/RTO |

Volume được giữ qua recreate không đồng nghĩa có backup. Phải xác định RPO/RTO, lưu bản backup độc lập, bảo vệ quyền và thử restore định kỳ. Nếu người vận hành sửa sai dữ liệu trong volume, tạo lại container **không hoàn nguyên** dữ liệu đó.

### 7.1. Khi chạy root filesystem chỉ đọc

Các cấu hình như `--read-only` hoặc `read_only: true` làm các thao tác sửa file/package vào root filesystem thất bại, trừ những vùng ghi được cấp riêng. Đây có thể là lớp hardening hữu ích. Nếu ứng dụng cần ghi tạm, hãy cấp `tmpfs` hoặc mount đúng vị trí cần ghi, thay vì bỏ hardening để tiếp tục cài package bằng tay:

```yaml
services:
  worker:
    image: example/worker:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,size=64m
```

Ví dụ chỉ chạy được nếu image `worker` không cần ghi vào các đường dẫn khác. Cần thử tải và quan sát lỗi quyền/đĩa; không phải mọi image đều hỗ trợ root filesystem chỉ đọc.

### 7.2. Sửa `chown` trên volume có thể tác động host

Nếu đường dẫn là bind mount hoặc named volume, chạy `chown -R` bên trong container rootful có thể đổi quyền file ở storage bên ngoài. **Ảnh hưởng này có thể còn ngay cả khi container bị xóa.** Trước khi chữa lỗi permission, xem UID/GID của ứng dụng, `USER` trong Dockerfile, quyền host, user namespace/rootless mode và cách khởi tạo ownership. Dùng script migration quyền có phạm vi hẹp nếu cần, thay vì `chmod 777` hoặc chạy toàn bộ ứng dụng bằng root.

## 8. Quy trình chuyển một hotfix khẩn cấp thành sửa lỗi chính thức

Trong một sự cố thực tế, đôi khi nhóm vận hành phải thao tác trực tiếp để tạm phục hồi dịch vụ. Nếu chính sách tổ chức cho phép, hãy xem đó là giải pháp khẩn cấp **có thời hạn**, sau đó chuẩn hóa như một thay đổi có thể kiểm chứng.

```mermaid
flowchart TD
    A["Phát hiện lỗi, sửa tạm"] --> B["Ghi lại host/context, ID,<br/>image digest và thao tác"]
    B --> C["Xác định nguyên nhân gốc"]
    C --> D["Sửa source, Dockerfile,<br/>Compose hoặc secret provider"]
    D --> E["Review, build, test,<br/>scan và phát hành image"]
    E --> F["Recreate container từ bản mới"]
    F --> G{"Kiểm chứng nghiệp vụ<br/>và dữ liệu"}
    G -- "Đạt" --> H["Kết thúc sự cố và giám sát"]
    G -- "Chưa đạt" --> I["Rollback có kiểm soát<br/>và điều tra tiếp"]
```

Các bước vận hành:

1. **Ghi nhận hiện trạng:** thời gian, host, Docker context, container ID, image digest, mount, nguyên nhân thay đổi, người thực hiện và output của thao tác.
2. **Tìm chính xác phần lệch:** dùng `docker diff` cho writable layer, so sánh file trên mount với config nguồn, kiểm tra env/service spec và log.
3. **Phân loại thay đổi:** dependency/code → build; env/mount/resource → Compose/orchestrator; secret → secret manager; dữ liệu → DB/storage và migration.
4. **Tạo bản sửa có kiểm soát:** bổ sung test hồi quy, review code/config, kiểm tra tác động bảo mật.
5. **Phát hành:** tạo image và cấu hình mới, ghi nhận digest và các bằng chứng cần thiết.
6. **Thử recreate sạch:** triển khai trên môi trường test/staging; không chạy lại một lệnh sửa thủ công nào sau khi container tạo.
7. **Triển khai và rollback:** giám sát chức năng, log, metric, lỗi, tài nguyên và khả năng trở về bản phát hành cũ nếu cần.

**Giới hạn:** rollback image/config không thể tự đảo ngược một migration dữ liệu không tương thích hoặc lệnh xóa nhầm trong database. Thay đổi dữ liệu cần kế hoạch migration, backup và khôi phục riêng.

## 9. Quan sát và debug mà không tạo phụ thuộc mới

`docker exec` là công cụ hợp lệ cho việc chẩn đoán. Điểm phân biệt là **đọc trạng thái** hay **sửa trạng thái mà không ghi nhận trong nguồn triển khai**.

```bash
docker ps -a
docker logs --since=15m <container-id>
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' <container-id>
docker inspect --format '{{.Image}}' <container-id>
docker inspect --format '{{json .Mounts}}' <container-id>
docker diff <container-id>
docker stats --no-stream
docker compose ps
docker compose logs --tail=100
```

Đây là những lệnh hữu ích để quan sát. `docker inspect` và log có thể chứa giá trị nhạy cảm; chỉ chia sẻ sau khi loại bỏ secret. Một image distroless có thể không có shell, `cat` hay package manager; đó là lựa chọn thiết kế image, không phải lỗi Docker.

Nếu cần giữ một file debug trước khi container được thay thế:

```bash
# Chỉ chạy khi file thực sự tồn tại và được phép sao chép.
docker cp <container-id>:/tmp/trace.txt ./trace.txt
```

File đích nằm trên **máy chạy Docker CLI**. Kiểm tra quyền đọc, dữ liệu nhạy cảm và thời gian lưu artifact. Với container chạy `--rm`, nếu tiến trình đã kết thúc thì container có thể đã bị xóa; log/artifact cần được thu ra ngoài **trước đó**.

Ứng dụng có khả năng quan sát tốt sẽ xuất stdout/stderr, metric, trace và artifact theo cách được quản lý. Nhờ vậy vẫn có thể điều tra lỗi khi container bị recreate hoặc host không còn.

## 10. Các tình huống thường gặp

| Tình huống | Cách làm thiếu bền vững | Cách làm có thể tái tạo |
| --- | --- | --- |
| Production thiếu thư viện hệ thống | `docker exec -u 0 ... apt install` từng replica | Sửa Dockerfile, test, build và rollout image |
| API dùng sai URL database | Vào container chỉnh file config | Sửa Compose/config source, tạo lại service |
| Replica A chạy được, replica B lỗi | Copy file giữa hai container | So sánh digest/env/mount rồi sửa nguồn chung |
| Nginx cần reverse proxy rule mới | Sửa `default.conf` trực tiếp | Quản lý file trong Git/config, validate, reload/rollout |
| Không ghi được vào volume | `chmod 777` hoặc chạy root | Giải quyết UID/GID, quyền storage và user namespace |
| Chứng chỉ hết hạn | `docker cp` private key vào một container | Cấp/rotate từ secret provider có quản lý |
| Job chỉ chạy sau khi cài tiện ích tay | `apk add` trước mỗi lần chạy | Thêm dependency thật sự cần vào image |
| Điều tra lỗi khó tái hiện | Giữ vô hạn một container đã hotfix | Thu log/trace/artifact, tạo môi trường debug có hạn |

### Tình huống phân tích: cùng image tag, khác hành vi giữa hai host

Hai host được cấu hình để chạy cùng image tag cho một service xử lý tài liệu. Host A từng được người vận hành `docker exec` để cài công cụ xử lý PDF và sửa file YAML. Host B vừa được tạo lại nên lỗi vì không có công cụ ấy.

Để xử lý đúng, nhóm cần:

1. Xác minh **image digest** thực tế trên mỗi host, vì tag có thể đã trỏ sang bản khác.
2. Đối chiếu cấu hình runtime, network, env, mount, secret, quyền và giới hạn tài nguyên.
3. Kiểm tra `docker diff` và lịch sử thao tác host A để xác định phần drift.
4. Đưa công cụ cần thiết vào Dockerfile; đưa YAML vào nguồn cấu hình được quản lý.
5. Build image mới, triển khai cùng digest lên cả hai host và chạy bài test nghiệp vụ.

Chỉ khi **cả hai chạy đúng sau recreate**, không cần lệnh sửa tay bổ sung, nhóm mới có bằng chứng đã loại bỏ phụ thuộc ngầm. Trạng thái `running` của container không đủ để chứng minh nghiệp vụ hoạt động đúng.

## 11. Bài thực hành có tiêu chí kiểm chứng

**Môi trường:** Máy Docker Engine và Compose V2 dùng cho học tập, có thể pull `nginx:stable-alpine`. Không thực hiện trên daemon production; kiểm tra tên demo và cổng trước khi chạy.

### Phần A — Chứng minh drift

1. Chạy `rc10-drift` như mục 2 và ghi lại HTTP response ban đầu.
2. Sửa file HTML qua `docker exec`, đọc `docker diff` và xác minh trang mới.
3. `docker restart`, quan sát nội dung sửa tay còn nguyên.
4. `docker stop`/`docker rm`/`docker run` để tạo lại; xác nhận hotfix mất.
5. Giải thích vì sao những quan sát này khác nhau giữa `restart` và `recreate`.

### Phần B — Chuyển vào Dockerfile và Compose

1. Tạo đúng ba file `site/index.html`, `Dockerfile`, `compose.yaml` trong mục 5.
2. Chạy `docker compose config`, `docker compose up -d --build`, truy cập `127.0.0.1:18081`.
3. Thay tiêu đề HTML trong source rồi chạy `docker compose up -d --build --force-recreate web`.
4. Xác minh container mới vẫn cung cấp nội dung được khai báo; không dùng `docker exec` sửa file.
5. Teardown project demo bằng `docker compose down`.

### Phần C — Thiết kế cách sửa một lỗi production giả định

Ứng dụng Java cần thêm thư viện hệ thống, hiện chỉ chạy sau khi operator vào từng container cài thủ công. Hãy trả lời:

- Dependency nên được cài vào stage nào trong Dockerfile, và có thể bỏ khỏi runtime stage nếu không cần không?
- Cần khóa những phiên bản nào để tạo lại cùng artifact sau một tháng?
- Pipeline cần lưu bằng chứng gì: test, scan, digest, log và ngày phát hành?
- Cấu hình môi trường và secret nên được cấp bằng cách nào để không chép thủ công vào container?
- Kiểm tra nào chứng minh release mới có thể chạy sau khi toàn bộ container được recreate?

### Bảng tự đánh giá

| Nội dung | Bằng chứng đạt |
| --- | --- |
| Hiểu writable layer | Sửa tay còn sau restart, mất sau recreate |
| Phát hiện drift | Có output `docker diff`, inspect, digest và nguồn cấu hình |
| Build có thể lặp lại | File sửa nằm trong source/Dockerfile được quản lý |
| Triển khai khai báo | Compose dựng lại service mà không cần hotfix |
| Quản lý dữ liệu | Phân biệt đúng image, config, secret, volume và backup |
| Khôi phục | Có chiến lược test, rollout, rollback và thu log/artifact |

## 12. Kết luận thực hành

Thay đổi thủ công trong container có thể hỗ trợ điều tra và khôi phục khẩn cấp, nhưng không nên là một **bước bắt buộc** để dịch vụ hoạt động. Đối với hành vi cần giữ, hãy đặt nguyên nhân và bản sửa vào đúng nguồn: source/Dockerfile/build artifact, Compose/runtime config, secret provider hoặc storage bền vững.

Tiêu chí tốt nhất là tạo mới một container từ **image digest, cấu hình, quyền và nguồn dữ liệu đã được công bố**, rồi kiểm chứng ứng dụng hoạt động mà không cần một lệnh `docker exec` chữa lỗi nào. Đó là nền tảng để triển khai lặp lại, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và phục hồi khi một host hoặc container bị thay thế.

## Tài liệu tham khảo

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/) và [Volumes](https://docs.docker.com/engine/storage/volumes/): writable layer, volume và vòng đời dữ liệu.
- [Docker Docs — `docker container exec`](https://docs.docker.com/reference/cli/docker/container/exec/): tiến trình được tạo qua `exec` và tùy chọn môi trường.
- [Docker Docs — `docker container diff`](https://docs.docker.com/reference/cli/docker/container/diff/): theo dõi thay đổi filesystem trong container.
- [Docker Docs — `docker container cp`](https://docs.docker.com/reference/cli/docker/container/cp/) và [`docker container commit`](https://docs.docker.com/reference/cli/docker/container/commit/): sao chép, commit và giới hạn của các công cụ debug.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) và [Build best practices](https://docs.docker.com/build/building/best-practices/): mô tả dependency và cách tạo image có thể kiểm chứng.
- [Docker Docs — Compose `up`](https://docs.docker.com/reference/cli/docker/compose/up/) và [Compose `restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): áp dụng cấu hình, recreate và restart.
- [Docker Docs — Environment variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/), [Compose configs](https://docs.docker.com/compose/how-tos/use-configs/) và [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): cấu hình và secret theo môi trường.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) và [Build secrets](https://docs.docker.com/build/building/secrets/): tách thành phần build/runtime và kiểm soát bí mật trong quá trình build.
