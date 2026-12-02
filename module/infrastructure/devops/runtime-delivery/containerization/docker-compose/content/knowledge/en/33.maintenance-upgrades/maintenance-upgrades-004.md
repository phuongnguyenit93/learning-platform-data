# Rà soát cấu hình cũ khi chuyển từ docker-compose sang docker compose

Một ứng dụng đã được vận hành lâu năm có thể có file `docker-compose.yml`, script `docker-compose up -d`, cấu hình `version: "3.8"` và những lệnh CI dựa vào tên container kiểu `myproject_api_1`. Khi chuyển sang **Docker Compose V2** với lệnh `docker compose`, chỉ thay dấu gạch nối trong script thường **chưa đủ**: cách đọc mô hình, danh tính tài nguyên, image, biến môi trường và những giả định của các công cụ bên ngoài đều cần được rà soát.

Điều đáng lo nhất không phải thông báo cảnh báo cú pháp. Rủi ro lớn hơn là **khởi động một project khác, tạo named volume mới, thay nguồn bind mount hoặc vô tình xóa dữ liệu** trong lúc “nâng cấp Compose”. Bên cạnh đó, `docker compose pull` không tự thay container đang chạy; `restart` cũng không áp dụng image hoặc cấu hình mới. Một quy trình chuyển đổi an toàn vì vậy phải phân biệt **đổi CLI/định dạng mô hình**, **đổi bản image** và **thay đổi database/schema**.

Bài này thuộc chương **Bảo trì và nâng cấp** của module **DEVOPS_DOCKER_COMPOSE**, hướng đến việc khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, secrets và kiểm thử tích hợp có thể tái tạo. Ta sẽ so sánh Compose V1/V2, lập danh sách rủi ro khi chuyển, kiểm tra bằng `config` và thực hành một lab dùng **hai file cấu hình** (mẫu cũ và mẫu mới) cho cùng stack **Nginx + Alpine smoke test + named volume**. Lab giữ **project name cố định** để xác nhận dữ liệu không bị mất qua lần đổi file.

> **Phạm vi:** Compose V1 là chương trình standalone cũ, chủ yếu viết bằng Python, và không còn được Docker duy trì như dòng Compose hiện hành. Compose V2 là CLI plugin dùng dạng lệnh `docker compose`, đi theo **Compose Specification**. Tính năng và cờ cụ thể còn phụ thuộc bản plugin đang cài; không có bảo đảm rằng mọi file cũ đều tương thích 100% chỉ vì `docker compose config` trả về exit 0. Bài thực hành **không cần cài V1** và không chạy những thao tác phá dữ liệu production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện một workflow đang dùng `docker-compose` V1 standalone hay `docker compose` V2 plugin.
2. Giải thích vì sao trường `version:` ở cấp đầu file nay bị xem là **obsolete** và không còn chọn một schema Compose riêng như cách hiểu từ thời V1.
3. Phân biệt tên **project**, **service** và **container**; hiểu tác động của việc đổi dấu gạch dưới (`_`) sang dấu gạch nối (`-`) trong tên container được Compose sinh.
4. Rà soát các file `docker-compose.yml`, `compose.yaml`, `docker-compose.override.yml`, `compose.override.yaml`, các file `-f` và đường dẫn tương đối mà không nhầm thứ tự ghép.
5. Xác định trước những giá trị nội suy từ shell, `.env`, `--env-file`, `env_file:`, `COMPOSE_PROJECT_NAME` và `COMPOSE_PROFILES`.
6. Đánh giá lại `depends_on`, `healthcheck`, `ports`, `volumes`, `networks`, `secrets`, `deploy`, `profiles`, `build` và các trường kế thừa có thể gây drift.
7. Biết rằng `config --quiet` là kiểm tra **mô hình tĩnh**, còn kiểm tra trạng thái thực tế cần `ps`, logs, mount inspection và smoke/integration test.
8. Giữ lại đúng named volume, không tạo project dữ liệu mới ngoài ý muốn và không sử dụng `down -v` như một bước migration.
9. Thực hiện quy trình nâng cấp có kiểm soát: kiểm kê → chụp mốc/backup → chuẩn hóa model → dry-run → test → áp dụng → đối chiếu → rollback.
10. Tạo checklist chấp nhận thay đổi và runbook dành cho CI, development, staging hoặc single-host deployment.

**Chuẩn bị lab:** Docker Engine/Docker Desktop và Compose V2 plugin; quyền tải image `docker.io/library/nginx:stable-alpine`, `docker.io/library/alpine:3.20`; shell trên Linux/macOS/WSL hoặc PowerShell. Không cần Dockerfile, cơ sở dữ liệu hoặc mật khẩu. Lab mở HTTP tại `127.0.0.1:8096` và chỉ tạo named volume dữ liệu giả, có thể xóa khi xác nhận đúng project.

## 2. V1 và V2: thay lệnh, không chỉ thay tên file

### 2.1. Nhận diện chương trình đang chạy

| Nội dung | Compose V1 | Compose V2 |
| --- | --- | --- |
| Cách gọi thường gặp | `docker-compose up -d` | `docker compose up -d` |
| Phân phối | Chương trình standalone cũ | Plugin của Docker CLI |
| Trạng thái hỗ trợ | Dòng cũ, không còn được duy trì | Dòng Compose hiện hành được Docker phát triển |
| Mô hình YAML | Từng chịu ảnh hưởng mạnh của định dạng `version: "2.x"/"3.x"` | Dựa trên Compose Specification hiện hành |
| Tên container sinh tự động | Thường dùng `project_service_1` | Thường dùng `project-service-1` |
| Khả năng mở rộng lệnh | Phụ thuộc phiên bản V1 đã cài | Các cờ/tính năng mới hơn phụ thuộc phiên bản V2 plugin |
| Đối tượng thao tác | Docker Engine qua Compose | Docker Engine qua Docker CLI/plugin |

Kiểm tra thực tế:

```bash
docker compose version
docker version
```

Nếu máy có cả hai, có thể kiểm tra **chỉ phiên bản**, không tạo container:

```bash
docker-compose version
```

Lệnh `docker-compose` có thể không tồn tại; trên một số máy nó có thể là **wrapper/Compose Switch** chuyển sang V2 chứ không phải chương trình V1 thật. Vì vậy **không suy từ dấu gạch nối trong lệnh rằng đây chắc chắn là V1**; xem output phiên bản và cách nó được cài.

### 2.2. Bảng đổi lệnh cơ bản

| Thao tác | Dạng cũ thường gặp | Dạng V2 |
| --- | --- | --- |
| Kiểm tra config | `docker-compose config` | `docker compose config` |
| Khởi động stack | `docker-compose up -d` | `docker compose up -d` |
| Tải image | `docker-compose pull` | `docker compose pull` |
| Build service | `docker-compose build api` | `docker compose build api` |
| Xem service/container | `docker-compose ps` | `docker compose ps` |
| Xem logs | `docker-compose logs -f api` | `docker compose logs -f api` |
| Vào container | `docker-compose exec api sh` | `docker compose exec api sh` |
| Chạy one-off job | `docker-compose run --rm test` | `docker compose run --rm test` |
| Dừng và dọn stack | `docker-compose down` | `docker compose down` |

**Quan trọng:** bảng chỉ là chuyển đổi thao tác phổ biến. Không đảm bảo mọi **cờ dòng lệnh**, format output, exit code phụ, environment variable hoặc hành vi mặc định đều giống hệt. Các script parse output bằng `grep`/regex hoặc dùng cờ ít gặp phải được kiểm thử theo phiên bản V2 cụ thể.

### 2.3. Đổi CLI không có nghĩa đổi Docker Engine

Compose V2 kết nối tới Docker Engine theo Docker context/host được cấu hình. Trước khi dùng lệnh đụng dữ liệu:

```bash
docker context show
docker context ls
docker info
```

Nếu CLI bỗng trỏ đến **remote daemon** hoặc context Docker Desktop khác, bạn có thể thấy “project trống” và nghĩ đã mất dữ liệu. Thực ra named volume cũ còn nằm trên daemon khác. Đừng vội tạo database mới hoặc chạy cleanup; hãy xác nhận **daemon, project name và nguồn mount thực tế**.

## 3. Rà soát file YAML trước khi đổi

### 3.1. Tên file cũ vẫn có thể được chấp nhận

Các tên thường gặp:

- `docker-compose.yml` hoặc `docker-compose.yaml`: tên phổ biến của workflow cũ.
- `compose.yaml` hoặc `compose.yml`: cách đặt tên Compose mới được ưu tiên.
- `docker-compose.override.yml` và `compose.override.yaml`: file bổ sung cho môi trường cục bộ trong một số quy trình.
- `compose.dev.yaml`, `compose.prod.yaml`, `ci.yaml`: overlay được chọn qua `-f` hoặc biến môi trường.

V2 vẫn có khả năng đọc các tên file cũ quen thuộc. **Không cần rename tất cả trước khi kiểm tra hành vi.** Nếu trong cùng thư mục có **cả tên mới và tên cũ**, cần biết Compose đang chọn file nào theo thứ tự tìm kiếm hoặc dùng `-f` tường minh để tránh trường hợp chạy nhầm file.

Ví dụ lệnh minh bạch:

```bash
docker compose \
  -f docker-compose.yml \
  -f compose.prod.yaml \
  config --quiet
```

Trước khi chạy trên production, phải kiểm tra cả hai file **thực sự tồn tại**, được ghép theo đúng thứ tự và chính sách path/biến có phù hợp.

### 3.2. Trường version: obsolete nhưng không tự thay cấu trúc

File V1 thường thấy:

```yaml
version: "3.8"

services:
  api:
    image: example/api:1.0
```

File theo Compose Specification có thể viết:

```yaml
services:
  api:
    image: example/api:1.0
```

Trong Compose V2 hiện hành, trường top-level `version:` là **obsolete/informative** và có thể bị cảnh báo khi parse; nó **không còn quyết định “dùng schema 3.8”**. Cách xử lý thường là bỏ trường đó **sau khi đã kiểm tra toàn model**, chứ không thay mọi cấu hình vì thấy số `3.8`.

**Không nhầm**:

- `version: "3.8"` ở root Compose YAML → legacy Compose file format marker.
- Tag image `postgres:16-alpine` → phiên bản image/service, **không phải** phiên bản Compose.
- `docker compose version` → phiên bản CLI plugin.
- API version của Docker Engine → bề mặt giao tiếp tới daemon.

Việc xóa `version` **không tự sửa** `depends_on` sai, secret bị lộ, `deploy` không được thực thi như kỳ vọng, hoặc source mount trỏ nhầm path.

### 3.3. Top-level name đặt project một cách có chủ đích

Compose V2 hỗ trợ top-level `name:`:

```yaml
name: inventory-app

services:
  api:
    image: example/api:1.0
```

Đây là lựa chọn hữu ích khi project name đã được định nghĩa chính thức. Nhưng việc thêm `name: inventory-app` vào một cấu hình đang chạy dưới tên project khác có thể tạo **tập container/network/volume mới** khi không dùng `-p` override. Trước khi thêm, hãy tìm tên project cũ từ lệnh deploy/CI/label và quyết định giữ nguyên hay đổi có kế hoạch.

## 4. Project name và tên container: rủi ro lớn nhất khi migration

### 4.1. Quy tắc chọn project name

Trong V2, các nguồn thường được ưu tiên theo thứ tự:

1. Tùy chọn CLI `-p PROJECT`.
2. Biến `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` trong Compose model (với nhiều `-f`, giá trị hợp lệ từ cấu hình cuối theo quy tắc merge).
4. Tên thư mục project, với chi tiết tùy cách chọn file/project directory.
5. Tên thư mục làm việc trong trường hợp không có file được chỉ định theo cách thông thường.

**Giữ ổn định project name** là biện pháp đơn giản nhất để tránh vô tình đổi tên các tài nguyên do Compose quản lý:

```bash
docker compose -p inventory-prod -f compose.yaml ps -a
```

Khi chạy CI song song, mỗi run nên dùng **project name riêng**. Khi chuyển **một stack production đã có dữ liệu**, lại cần giữ **đúng project name hiện tại** trừ khi có kế hoạch di chuyển dữ liệu.

### 4.2. Tên tài nguyên khác nhau ra sao?

Ví dụ project `inventory-prod`, service `api`:

```text
Compose V1 thường thấy: inventory-prod_api_1
Compose V2 thường thấy: inventory-prod-api-1
Service DNS trên network: api
Named volume mặc định: inventory-prod_dbdata
```

Đây là ví dụ về **quy ước tên được tạo**, không phải cam kết mọi tài nguyên đều có tên chính xác như dòng minh họa. Docker labels, project name, top-level `volumes.*.name`, `external: true`, container rename và phiên bản công cụ có thể làm tên thực tế khác.

**Ảnh hưởng vận hành:**

- Script gọi `docker exec inventory-prod_api_1 ...` có thể hỏng sau migration.
- Monitor, log collector hoặc allowlist dựa vào tên chứa dấu `_` có thể không tìm thấy container mới.
- Quy tắc mạng dùng hostname chứa dấu `_` không thân thiện với quy tắc DNS hostname; V2 thường dùng dấu `-`.
- Nếu đổi project name ngoài ý muốn, network/volume theo project có thể mang tên khác; database nhìn như “mới tinh”.

**Ưu tiên service DNS** (ví dụ `http://api:8000` từ container cùng network), Compose CLI có `-p/-f` rõ ràng, hoặc Docker labels để tìm container thay vì hard-code tên tự sinh.

### 4.3. Cờ compatibility không phải chiến lược dài hạn

Một số bản Compose V2 có tùy chọn compatibility như `--compatibility` hoặc biến `COMPOSE_COMPATIBILITY` để hỗ trợ một phần hành vi cũ, bao gồm naming trong những tình huống phù hợp. Nhưng:

- Phạm vi/cách hoạt động phụ thuộc phiên bản plugin.
- Không bảo đảm giữ nguyên mọi sự khác biệt V1/V2.
- Không khắc phục thay đổi project name, image, volume source hoặc logic ứng dụng.
- Có thể làm debt kéo dài nếu toàn bộ scripts vẫn phụ thuộc tên container cụ thể.

Giải pháp bền vững là **loại bỏ giả định container name khỏi automation** hoặc thay bằng service discovery/labels/Compose commands. Chỉ dùng compatibility như biện pháp chuyển tiếp **sau khi xác minh hỗ trợ** và có kế hoạch loại bỏ.

### 4.4. container_name không giải quyết bài toán scale

```yaml
services:
  api:
    image: example/api:1.0
    container_name: fixed-api
```

Với `container_name` cố định, Compose không thể scale service thành nhiều container cùng một tên. Đừng thêm `container_name` cho mọi service chỉ để “giữ được tên V1”; đây là thay đổi kiến trúc gây giới hạn và có thể đụng tên với project khác.

## 5. Volumes, networks và dữ liệu bền vững: kiểm kê trước khi thao tác

Trong migration thực tế, điều cần bảo vệ là **state**, không phải các container có thể tạo lại.

### 5.1. Phân biệt source nào được Compose quản lý

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db-data:/var/lib/postgresql/data
      - ./config/postgres.conf:/etc/postgresql/postgres.conf:ro

volumes:
  db-data:
```

- `db-data` là **named volume logical source**; tên tài nguyên thực thường có prefix project.
- `./config/postgres.conf` là **bind source** trên host/daemon, chịu quy tắc relative path.
- Thư mục dữ liệu của database **không phải** môi trường có thể xóa rồi tự khôi phục khi image vừa cập nhật.
- `docker compose down` thông thường dọn container/network nhưng giữ named volume; `down -v` có thể **xóa named volume**.

### 5.2. Việc thay project name có thể giống như “mất dữ liệu”

Ví dụ một project cũ dùng:

```text
oldproject_db-data
```

Sau khi chạy V2 với project name mới, Compose có thể tạo:

```text
newproject_db-data
```

DB mới thấy data directory trống và tự khởi tạo cluster khác. Dữ liệu cũ **có thể vẫn tồn tại trong volume cũ**, chỉ là container mới đang mount volume khác. **Đừng chạy `down -v`, `volume prune` hoặc backup/restore tùy tiện** khi chưa tìm được volume thực.

Để quan sát project và volume trước khi migration:

```bash
docker compose -p oldproject -f docker-compose.yml ps -a
docker volume ls
docker network ls
```

Với container ID thực tế, có thể xem mounts:

```bash
docker inspect <DB_CONTAINER_ID> \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'
```

**Không đoán** mount source từ đường dẫn trong YAML khi đang có dữ liệu thật; hãy đối chiếu cả cấu hình và container thực tế.

### 5.3. External volume và tên tường minh

```yaml
volumes:
  shared-db:
    external: true
    name: company-db-data
```

`external: true` nghĩa là Compose tham chiếu tới volume đã tồn tại, **không tạo** và không tự xóa nó bằng `down -v`. Trái lại, nếu đổi từ named volume project-scoped sang external với tên cố định, bạn đang đổi **nguồn dữ liệu được mount**. Cần có bước di chuyển/backup/restore và kiểm tra quyền, không chỉ sửa YAML.

Một cùng tên external volume có thể bị nhiều project dùng chung và gây xung đột dữ liệu. External cũng **không tự bảo đảm** volume hỗ trợ nhiều host hoặc nhiều writer an toàn.

### 5.4. Mạng nội bộ và service name

Compose vẫn cung cấp DNS service discovery trên project network. Các client nên gọi `db:5432` hoặc `api:8000` thay vì IP container hay tên container tự sinh.

Rà soát:

- `networks:` mặc định và mạng custom, `external: true` nếu dùng chung.
- `aliases:` bị trùng tên giữa service hoặc giữa project.
- `network_mode: host`, `links:`, `external_links:` kế thừa có thể gây phụ thuộc vào host/network.
- Firewall, published ports và chỗ kết thúc TLS.
- IP/hostname hard-code trong script cũ, healthcheck, Nginx upstream hoặc monitoring.

Đừng thay `container_name` hoặc service DNS chỉ để khớp output của một lệnh `ps`.

## 6. Ghép nhiều file và đường dẫn tương đối

Trong nhiều dự án cũ, một stack được dựng bằng:

```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Khi chuyển, cần giữ **thứ tự -f**:

```bash
docker compose \
  -f docker-compose.yml \
  -f docker-compose.prod.yml \
  config --quiet
```

### 6.1. Không phải mọi kiểu YAML ghép theo cùng quy tắc

| Kiểu dữ liệu Compose | Quy tắc thường gặp | Điều dễ gây drift |
| --- | --- | --- |
| Giá trị đơn (*scalar*) | Giá trị trong file sau ghi đè trước | `image`, `restart`, `read_only` bị đổi |
| Mapping | Merge theo key/đệ quy tùy schema | `environment`, `labels` có key mới/cũ |
| Sequence | Thường cộng thêm, có ngoại lệ | Hai bộ `ports`/`dns`/mounts có thể cùng tồn tại |
| `command`, `entrypoint`, `healthcheck.test` | Có ngữ nghĩa thay thế chuyên biệt | Command không ghép hai phần như list thường |
| `ports` | Có quy tắc nhận diện tài nguyên riêng | Published port cũ có thể không bị “thay” như kỳ vọng |
| `volumes` trong service | Target mount là thành phần quan trọng của merge | Thay source cùng target có thể làm DB trỏ sang dữ liệu khác |
| `!reset`, `!override` | Tag Compose hỗ trợ ở những version tương ứng | Không nên dùng nếu plugin bản đích chưa hỗ trợ |

**Không đoán merge từ cách trình bày YAML.** Kiểm tra **model đã ghép** bằng `docker compose config` và đặc biệt rà soát `ports`/`volumes`/`command`/`healthcheck`.

### 6.2. Đường dẫn source được tính theo cấu hình cơ sở

Khi dùng nhiều `-f` thông thường, các đường dẫn tương đối được diễn giải theo **file Compose cơ sở/đầu tiên** theo quy tắc Compose, không nhất thiết theo chính overlay đã chứa dòng mount đó. Vì vậy di chuyển file từ `deploy/` về root hoặc đảo thứ tự `-f` có thể làm bind source/build context khác.

Ví dụ:

```text
repo/
├── compose.yaml
├── deploy/
│   └── prod.yaml
└── source/
```

Nếu `prod.yaml` khai `./source:/app`, bạn không nên tự hiểu đó là `repo/deploy/source` khi `compose.yaml` là file cơ sở. Hãy xem output đã chuẩn hóa và chạy test mount. Với tính năng `include` hiện đại, quy tắc xử lý path có thể khác với `-f` merge cổ điển; cần xem tài liệu/tối thiểu phiên bản plugin trước khi thay cơ chế kế thừa.

### 6.3. Đổi tên file và thứ tự auto-discovery

Nếu vừa giữ `docker-compose.yml` vừa thêm `compose.yaml`:

- Một lần `docker compose up` không có `-f` có thể chọn file khác với script cũ.
- Một file override được tự động phát hiện có thể khác tên bạn tưởng.
- CI dùng `COMPOSE_FILE` hoặc nhiều `-f` có thể không dùng file mới.

**Cách giảm rủi ro:** trong giai đoạn migration, gọi `-f` **tường minh** trong runbook/CI, chỉ xóa/rename file cũ sau khi kiểm tra tất cả môi trường và update automation.

## 7. Nội suy biến: .env không phải env_file

Đây là một nguyên nhân gây lỗi “config pass nhưng dịch vụ kết nối sai DB”.

### 7.1. Biến để nội suy Compose model

```yaml
services:
  api:
    image: "example/api:${API_TAG:-1.0}"
    ports:
      - "${HOST_PORT:-8080}:8000"
```

Compose nội suy `API_TAG`, `HOST_PORT` ở thời điểm đọc model, từ các nguồn environment/`.env`/`--env-file` theo quy tắc của CLI. Lưu ý host port nội suy có thể mở rộng giao diện mạng theo cấu hình, nên **không xuất bản host port tùy tiện**.

### 7.2. env_file truyền biến vào container

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./config/api.env
```

`env_file:` cấp biến **cho container của service**; nó không đồng nghĩa mọi key trong file đó tự được dùng để nội suy toàn bộ model Compose. Ngược lại, `.env` dùng cho interpolation **không nhất thiết tự xuất hiện trong container** trừ khi được khai qua `environment` hoặc `env_file`.

| Cơ chế | Mục đích chính | Bẫy |
| --- | --- | --- |
| Shell environment | Nguồn biến ưu tiên trong nhiều tình huống interpolation | CI có thể override `.env` ngoài ý muốn |
| `.env` trong workflow Compose | Nội suy model/CLI và project settings | Không tự là secret manager |
| `docker compose --env-file FILE` | Chọn file interpolation/env CLI theo cách hỗ trợ | Path/file được đọc tùy cwd/project context |
| `services.api.environment` | Khai biến runtime vào container | Giá trị nhạy cảm có thể lộ qua config/inspect |
| `services.api.env_file` | Đưa file env vào container | Không đương nhiên thay `--env-file` |
| `COMPOSE_PROJECT_NAME` | Định danh project khi gọi Compose | Có thể vô tình đổi tên volumes/network |
| `COMPOSE_PROFILES` | Chọn optional services theo profile | CI/test có thể bật thêm tool/DB migration job |

### 7.3. Dấu $$ khi shell cần nội suy bên trong container

Nếu viết script vào Compose YAML:

```yaml
services:
  worker:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        echo "Container PID: $$"
        echo "VALUE=$$MY_RUNTIME_VAR"
```

Đoạn này **chỉ minh họa escaping**. Trong Compose, `$$` giúp truyền một dấu `$` đến command bên trong container, thay vì để Compose nội suy trước. Nếu cần một literal `$$` sau khi Compose xử lý, phải tính đến cả shell expansion; tốt nhất kiểm chứng với `config` và một job disposable.

**Đừng đăng `docker compose config` ra log công khai**: output có thể chứa password/token đã được nội suy. Dùng `config --quiet` cho kiểm tra cú pháp trên CI và chỉ xuất mô hình đầy đủ vào nơi được kiểm soát khi cần so sánh.

## 8. Rà soát từng nhóm thuộc tính dịch vụ

### 8.1. Checklist tương thích và hệ quả vận hành

| Trường/cơ chế | Vấn đề cần kiểm tra khi sang V2 |
| --- | --- |
| `services.*.image` | Repository/tag/digest có đổi? Image có thực sự được pull và container được recreate chưa? |
| `services.*.build` | Build context/path, Dockerfile, BuildKit, cache và base image khác V1 ra sao? |
| `container_name` | Ràng buộc scale; xung đột trên host, phụ thuộc tên cố định |
| `hostname`/`domainname` | Ứng dụng có dựa tên host cụ thể thay vì service DNS? |
| `command`/`entrypoint` | Shell vs exec-form, quoting, env interpolation, executable path |
| `environment`/`env_file` | Thứ tự ưu tiên, escaping, giá trị rỗng/undefined, file relative paths |
| `ports`/`expose` | Host port collision, bind host IP, target port và service DNS |
| `volumes`/`tmpfs` | Named/anonymous/bind, source/target, RO/RW, external, owner/permission |
| `networks` | Default network, custom aliases, external resources và service discovery |
| `depends_on` | **Thứ tự khởi động** khác **đợi ứng dụng ready**; xem long syntax và healthcheck |
| `healthcheck` | Câu lệnh probe có tool trong image không? `CMD`/`CMD-SHELL`, timing, healthy/unhealthy |
| `restart` | Engine restart policy cho container; không tự restart chỉ vì healthcheck unhealthy |
| `profiles` | Optional services có bị bỏ qua hoặc vô tình chạy trong môi trường khác? |
| `secrets`/`configs` | File-backed mounts, permission, ownership, lifecycle và tránh lộ giá trị |
| `deploy` | Một số thuộc tính chỉ được hỗ trợ theo bối cảnh; đừng suy Swarm = local Compose |
| `links`/`external_links`/`volumes_from` | Khả năng tương thích cũ và lý do còn dùng; thay bằng network/volume hiện đại khi phù hợp |
| `privileged`/`cap_add`/`security_opt` | Quyền có bị mở rộng sau migration? Không “sửa nhanh” bằng privileged |
| `logging` | Driver/rotation có áp dụng trên daemon không; tên log stream có đổi? |
| `platform` | Multi-arch manifests, CPU khác trên CI runners, image pull/build đúng kiến trúc |
| `develop`/`watch`/`include` | Chỉ dùng sau khi xác nhận phiên bản V2 hỗ trợ; không tự động có trong V1 |

### 8.2. depends_on không tự bảo đảm readiness

Legacy:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
  db:
    image: postgres:16-alpine
```

Short form `depends_on` chủ yếu quy định dependency và startup ordering; **không bảo đảm** PostgreSQL nhận query nghiệp vụ ngay lập tức. V2 hỗ trợ long syntax với điều kiện như:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Đây là snippet minh họa, không phải lab runnable đầy đủ:** image API và secret file cần được cung cấp. Long syntax hữu ích khi startup cần chờ dependency healthy, nhưng:

- Healthcheck `pg_isready` chỉ cho biết PostgreSQL sẵn sàng theo probe, không chứng minh bảng/schema đã migrate.
- `depends_on` không thay retry/reconnect khi DB lỗi **sau lúc API đã chạy**.
- Docker Engine không tự restart container chỉ vì healthcheck chuyển `unhealthy`.
- Một số file cũ theo schema/version V1 có các hạn chế khác nhau với long syntax; đừng chuyển một lúc quá nhiều semantics mà không test.

### 8.3. deploy không đồng nghĩa luôn có scheduler

Một file cũ có thể khai:

```yaml
services:
  api:
    image: example/api:1.0
    deploy:
      replicas: 3
      resources:
        limits:
          memory: 512M
```

Thuộc tính `deploy` xuất phát từ ngữ cảnh triển khai dịch vụ và **không phải lời hứa** rằng Compose local, Swarm và Kubernetes sẽ vận hành y hệt. Một số thuộc tính được hỗ trợ trong local Compose V2 và có thể phụ thuộc version/Engine. Hãy kiểm tra:

- Replica thực tế qua `docker compose ps -a`.
- Memory/CPU limits thực thi qua `docker inspect` và `docker stats`.
- Host ports/cùng `container_name` có ngăn scale không?
- Tài nguyên có được xử lý theo mỗi container hay toàn service?
- File này được dùng với `docker compose up` hay `docker stack deploy`?

**Đừng chuyển tác vụ Swarm trực tiếp sang Compose local chỉ bằng sửa tên lệnh.** `docker stack deploy` là cơ chế khác, không hỗ trợ mọi trường Compose theo cùng cách; cần kế hoạch riêng.

### 8.4. Profiles có thể khiến một service biến mất hoặc chạy ngoài ý muốn

```yaml
services:
  api:
    image: example/api:1.0

  migrate:
    image: example/api:1.0
    profiles: ["tools"]
    command: ["sh", "-c", "echo migration-placeholder"]
```

Một service có profile chỉ chạy khi profile được kích hoạt hoặc **được gọi đích danh** theo semantics Compose. CI V1 cũ có thể không sử dụng profiles, còn V2 pipeline bật `COMPOSE_PROFILES=tools` ngoài ý muốn có thể chạy thêm job.

**Không đặt migration job hoặc tool có đặc quyền vào startup mặc định**. Rà soát tất cả profiles, thứ tự `-f` overlays và các lệnh `up`/`run` trong CI.

### 8.5. Build và pull khác nhau

- `docker compose pull api` tải **image đã khai** khi thích hợp, nhưng không tự build lại Dockerfile.
- `docker compose build --pull api` cố lấy base images phù hợp cho build, **không tự sửa bản pin digest cũ** trong Dockerfile.
- `docker compose up -d --build api` build lại khi cần và áp dụng service, nhưng không đồng nghĩa image đã qua security gate.
- `docker compose restart api` **không áp dụng cấu hình/image mới** chỉ vì file YAML hay registry tag đã đổi.
- Khi image/container thay đổi, `up` có thể **recreate** container. Phải có kế hoạch với các service có state và những request đang xử lý.

Khi thay V1 bằng V2, đối chiếu image ID/digest và build configuration thật thay vì chỉ xem “container running”.

## 9. Quy trình migration an toàn cho một stack có dữ liệu

### 9.1. Trước khi thay đổi: kiểm kê mọi ràng buộc

1. **Danh tính:** Docker context, hostname/daemon, project name đang dùng, Compose version V1 hiện hữu và V2 đích.
2. **Nguồn model:** file chính, overrides, thứ tự `-f`, `COMPOSE_FILE`, `--project-directory`, CLI flags.
3. **Runtime:** service/container hiện tại, image ID/digests, labels, published ports, networks, mount sources.
4. **State:** named/external volumes, bind paths, database và file uploads, vị trí backup.
5. **Env/secrets:** shell variables, `.env`, `env_file`, secret files và quyền truy cập.
6. **Dependencies:** healthcheck/startup, migrations, queue/cache/network aliases, external services.
7. **Automation:** CI, Makefile, systemd, cron, deployment scripts, monitoring, log collector, scripts parse tên container.
8. **Chấp nhận rủi ro:** cửa sổ bảo trì, RTO/RPO, owner, khả năng restore và rollback.

Các lệnh chỉ đọc minh họa, **chọn đúng project/file**:

```bash
docker context show
docker compose version
docker compose -p <PROJECT_CU> -f docker-compose.yml ps -a
docker compose -p <PROJECT_CU> -f docker-compose.yml config --quiet
docker volume ls
docker network ls
```

Các chuỗi `<PROJECT_CU>` là placeholder, không phải đối số có thể paste nguyên vào shell. Khi tham chiếu project đang chạy bằng V1, có thể dùng câu lệnh `docker-compose ps` chỉ khi V1 thực sự còn được cài, nhưng không nên phụ thuộc việc cài lại một chương trình đã không còn được duy trì.

### 9.2. Backup và thời điểm bảo trì

Với database:

- Có bản backup **nhất quán theo công cụ DB**; PostgreSQL thường dùng `pg_dump`/`pg_basebackup` theo nhu cầu, không copy PGDATA nóng tùy ý.
- Đã thử restore ở nơi khác và biết thời gian/khối lượng dữ liệu mất tối đa.
- Có snapshot/backup file upload và secret/config theo chính sách.
- Không dựa vào `docker volume ls` như bằng chứng đã backup.
- Không thực hiện đổi project/volume source cùng lúc với nâng DB major nếu không thật sự cần thiết.

**Tách phạm vi:** ở lần migration CLI đầu, cố gắng **giữ nguyên image version, database schema, volume source và service topology**, chỉ sửa những yếu tố bắt buộc để tương thích. Các lần nâng dependency/image diễn ra ở change riêng sẽ dễ điều tra và rollback hơn.

### 9.3. Hai vòng kiểm tra: model và runtime

```mermaid
flowchart TD
  A["Inventory: daemon/project/volumes/images"] --> B["Backup + checkpoint + change review"]
  B --> C["Chuẩn hóa file cho V2"]
  C --> D["docker compose config --quiet"]
  D --> E["So sánh model/ports/mounts/env/depends_on"]
  E --> F["Staging: up/recreate theo project an toàn"]
  F --> G["Healthcheck + smoke/integration tests"]
  G --> H{"Có đúng state và hành vi?"}
  H -->|Có| I["Triển khai có kiểm soát + ghi bằng chứng"]
  H -->|Không| J["Chặn cutover / rollback có kế hoạch"]
```

**config PASS** chứng minh mô hình được Compose V2 parse và normalize theo khả năng của plugin; nó **không chứng minh** image có tồn tại, mount được vào đúng host, database schema tương thích hoặc test nghiệp vụ đạt.

## 10. Lab runnable: hai file YAML cũ/mới, cùng project và named volume

Lab được thiết kế để **thấy được** những điều migration cần giữ:

- File `legacy.yml` mô phỏng thói quen V1 với `version: "3.8"`.
- File `compose.yaml` theo Compose V2 bỏ `version`, thêm top-level `name`.
- Cả hai khai **cùng service**, named volume `app-data` và bind `site/index.html`.
- Tất cả lệnh khởi động dùng `-p compose-migrate-lab` để giữ project name cố định.
- Sau khi chuyển từ `-f legacy.yml` sang `-f compose.yaml`, file marker trong named volume **phải còn nguyên**.
- Không cần cài V1: chúng ta dùng V2 để đọc file legacy trước, qua đó kiểm chứng bước chuyển model an toàn. Điều này **không thay thế** kiểm tra sự khác biệt runtime thật giữa V1 và V2 trên production.

### 10.1. Cấu trúc thư mục

```text
compose-migrate-lab/
├── legacy.yml
├── compose.yaml
└── site/
    └── index.html
```

Tạo thư mục `compose-migrate-lab/site` và đứng tại `compose-migrate-lab` trước khi chạy lệnh.

Tệp `site/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Compose migration lab</title>
</head>
<body>
  <h1>compose-migrate-lab</h1>
  <p>Nội dung tĩnh phục vụ kiểm tra nguồn bind mount.</p>
</body>
</html>
```

Không có secret/API token. Thư mục `site` sẽ được mount read-only vào Nginx.

### 10.2. File legacy.yml — mô hình kiểu cũ

```yaml
version: "3.8"

services:
  web:
    image: docker.io/library/nginx:stable-alpine
    ports:
      - "127.0.0.1:8096:80"
    volumes:
      - app-data:/data
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    restart: unless-stopped

  check:
    image: docker.io/library/alpine:3.20
    depends_on:
      - web
    command:
      - sh
      - -ec
      - "wget -q -O - http://web:80/ | grep -F compose-migrate-lab"

volumes:
  app-data:
```

**Chú ý:** `version: "3.8"` là ví dụ marker của YAML legacy. Compose V2 có thể hiển thị cảnh báo obsolete; đó là tín hiệu cần bỏ sau khi kiểm tra, không phải lý do xóa cả file hay volume. `check` là một **one-off smoke test**, chỉ được gọi bằng `run --rm check` trong hướng dẫn, không cần chạy nền cùng `web`.

### 10.3. File compose.yaml — mô hình theo Compose Specification

```yaml
name: compose-migrate-lab

services:
  web:
    image: docker.io/library/nginx:stable-alpine
    ports:
      - "127.0.0.1:8096:80"
    volumes:
      - app-data:/data
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    restart: unless-stopped

  check:
    image: docker.io/library/alpine:3.20
    depends_on:
      - web
    command:
      - sh
      - -ec
      - "wget -q -O - http://web:80/ | grep -F compose-migrate-lab"

volumes:
  app-data:
```

Hai file cố ý giữ **mọi thuộc tính service/volume giống nhau**. Khác biệt có chủ đích là bỏ `version` obsolete và thêm top-level `name`. Vì các lệnh đều có `-p compose-migrate-lab`, project name thực tế không đổi.

**Tại sao không đổi thành healthcheck-dependent `depends_on` ngay?** Đó là **thay đổi hành vi**, nên giữ thành một PR khác sau khi migration cơ sở PASS. Tách vấn đề giúp biết lỗi do CLI hay do cấu hình readiness mới.

### 10.4. Preflight: kiểm tra cả hai model nhưng chưa chạy container

Trong thư mục lab:

```bash
docker compose version
docker context show

docker compose -p compose-migrate-lab -f legacy.yml config --quiet
docker compose -p compose-migrate-lab -f compose.yaml config --quiet

docker compose -p compose-migrate-lab -f legacy.yml config --services
docker compose -p compose-migrate-lab -f compose.yaml config --services
```

Kỳ vọng danh sách service tương ứng:

```text
web
check
```

Thứ tự in có thể khác. `--quiet` không in một model có environment/secret vào logs; lệnh chỉ kiểm tra tính hợp lệ của cấu hình. Đây là bước **static**, chưa chứng minh port 8096 rảnh hoặc image tải được.

Nếu plugin quá cũ không hiểu `name:`, hoặc Docker Engine không hoạt động, ghi rõ version/tool và điều chỉnh môi trường; **không xóa trường tùy tiện rồi kết luận migration thành công**.

### 10.5. Chạy stack theo file legacy bằng Compose V2

```bash
docker compose -p compose-migrate-lab -f legacy.yml up -d --wait web
docker compose -p compose-migrate-lab -f legacy.yml ps
```

Nếu `--wait` không có trong phiên bản V2 đang dùng, dùng `up -d web` rồi kiểm tra `ps` và healthcheck theo cách được hỗ trợ. Khi web healthy:

```bash
docker compose -p compose-migrate-lab -f legacy.yml run --rm check
```

Kết quả smoke test sẽ chứa:

```text
<h1>compose-migrate-lab</h1>
```

Nếu Nginx chưa sẵn sàng, dùng `ps`/`logs web` và kiểm tra bind `site/index.html` đúng là file. Không xóa volume để xử lý lỗi HTML.

### 10.6. Viết marker vào named volume của project

Tạo một tệp trạng thái **giả** trong `app-data`:

```bash
docker compose -p compose-migrate-lab -f legacy.yml \
  exec web sh -ec 'printf "migration-marker\n" > /data/marker.txt'

docker compose -p compose-migrate-lab -f legacy.yml \
  exec web cat /data/marker.txt
```

Kỳ vọng:

```text
migration-marker
```

Ta không dùng file PostgreSQL hoặc secret để demo. Marker ở named volume để kiểm chứng **giữ source dữ liệu**; image Nginx không có nhiệm vụ quản lý trạng thái nghiệp vụ trong lab.

Kiểm tra volume được tạo:

```bash
docker volume ls
```

Với project name đã chỉ định, volume mặc định thường có tên dạng `compose-migrate-lab_app-data`. Đừng hard-code tên này vào hệ thống production; với dữ liệu thật cần đối chiếu labels/mount source được Docker report.

### 10.7. Chuyển sang compose.yaml nhưng giữ -p

Không chạy `down -v` và cũng không cần tạo project mới. Chỉ đổi **file config được dùng**:

```bash
docker compose -p compose-migrate-lab -f compose.yaml up -d --wait web

docker compose -p compose-migrate-lab -f compose.yaml \
  exec web cat /data/marker.txt

docker compose -p compose-migrate-lab -f compose.yaml \
  run --rm check

docker compose -p compose-migrate-lab -f compose.yaml ps
```

**Kết quả mong đợi:**

- Web chạy/healthy theo Compose V2.
- `/data/marker.txt` vẫn chứa `migration-marker`.
- Smoke test vẫn trả nội dung từ `site/index.html`.
- Volume source không bị thay chỉ vì đổi `-f legacy.yml` thành `-f compose.yaml` khi project name và volume declaration được giữ.

Tùy Compose version và cách xác định khác biệt cấu hình, container có thể được giữ hoặc recreate. Đây **không phải thất bại** nếu trạng thái hợp lệ và dữ liệu còn. Điều quan trọng là **không mất dữ liệu, đúng service, đúng image, đúng network và smoke PASS**.

### 10.8. Xác minh mount thật của web

Lấy container ID:

```bash
docker compose -p compose-migrate-lab -f compose.yaml ps -q web
```

Với ID thật:

```bash
docker inspect <WEB_CONTAINER_ID> \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'
```

Kỳ vọng có một named volume tại `/data` và một bind mount read-only tại `/usr/share/nginx/html/index.html`. So với thông tin nguồn trước migration để biết **volume có thực sự là cùng resource**.

Lệnh `docker compose config` có thể xác minh khai báo nhưng **Docker inspect là bằng chứng runtime** về mount thực tế. Không dán nguyên Docker inspect output của ứng dụng có password ra kênh không được phép; chỉ chia sẻ các trường đã rà soát.

### 10.9. Chẩn đoán nếu marker biến mất

Đừng chạy `down -v` ngay. Kiểm tra lần lượt:

1. Có đang kết nối đúng Docker context/daemon không?
2. `-p compose-migrate-lab` có được dùng **ở cả hai lệnh** không?
3. Service có mount `app-data:/data` ở cả hai file không?
4. Dòng `volumes:` ở root có bị đổi `name`/`external`/driver không?
5. Volume cũ còn trong `docker volume ls` không?
6. Có thao tác cleanup nào xóa volume trước đó không?
7. Có vào nhầm container/project khi chạy `exec` không?

Nếu sai project/volume, sửa lại tham chiếu **một cách có kiểm soát**; không ghi thêm dữ liệu thật vào volume “trống” mới trước khi xác định nguyên nhân.

### 10.10. Dọn lab an toàn

Giữ named volume để lần sau kiểm chứng:

```bash
docker compose -p compose-migrate-lab -f compose.yaml down
```

Chỉ khi chắc chắn đây là **project test disposable** và không cần file marker:

```bash
# CẢNH BÁO: xóa named volume thuộc project lab.
docker compose -p compose-migrate-lab -f compose.yaml down -v
```

**Không mang `down -v` vào runbook chuyển V1 → V2 của production.** Nếu là stack có PostgreSQL, Redis, RabbitMQ hoặc uploads, xóa named volume có thể xóa trạng thái nghiệp vụ.

## 11. Những điều lab chưa chứng minh

Lab cung cấp một baseline có thể chạy được, nhưng không thể thay thế toàn bộ kiểm thử migration production:

- Dùng V2 để đọc `legacy.yml` **không phải** chạy V1 thật, vì vậy không tái hiện mọi khác biệt của một phiên bản V1 cũ.
- Một Nginx test trên named volume không chứng minh database nâng major, migrations hoặc file locking hoạt động.
- `config --quiet` không kiểm tra giá trị secret thực tế, backup, external network hay healthcheck nghiệp vụ.
- Giữ project name giúp giảm rủi ro đổi source, nhưng không bảo đảm tất cả external/bind volume đều trỏ cùng nơi nếu YAML đã thay.
- Lab không chạy `docker stack deploy` hoặc orchestrator đa host.
- Không có live traffic, rolling update, HA hoặc load balancing; Compose trên một host vẫn có single point of failure cấp host.
- Những cờ V2 mới như `--wait`, `watch` hoặc tag merge đặc biệt có thể không tồn tại ở plugin phiên bản cũ; cần xác định minimum version.

**Đánh giá đúng mức:** lab giúp chứng minh **không phát sinh project/volume mới ngoài ý muốn khi chuyển model với cùng tên project**, chứ không phải “V1 và V2 luôn tương đương”.

## 12. Chuyển scripts và CI/CD: rà soát mọi chỗ gọi Compose

Tìm những giả định cũ trong Makefile, scripts, systemd, cron, CI pipelines hoặc deployment docs **trong phạm vi được phép của dự án**:

| Mẫu cũ thường thấy | Điều cần sửa/kiểm tra |
| --- | --- |
| `docker-compose up -d` | Chuyển `docker compose up -d`, xác nhận plugin được cài ở runner |
| `docker-compose -f ...` | Giữ đúng thứ tự file và project name |
| Hard-code `project_api_1` | Dùng `docker compose ps -q api`, labels hoặc service DNS |
| Parse output `docker-compose ps` bằng regex | Output V2 có thể khác; kiểm tra exit codes và thông tin có cấu trúc khi phù hợp |
| `docker-compose exec -T db ...` | Xác nhận stdin/TTY và binary-safe redirect trên shell CI |
| `docker-compose config > env.log` | Có thể lộ secrets; quản lý log/artifact an toàn |
| `docker-compose pull && restart` | Restart không tự áp image mới; cần up/recreate có kiểm soát |
| `COMPOSE_PROJECT_NAME` trong CI | Bảo đảm project mỗi job khác nhau hoặc cố định với production theo chủ đích |
| `COMPOSE_FILE` | Chọn đúng file mới/override; không vô tình đổi thứ tự |
| `COMPOSE_HTTP_TIMEOUT` và biến tool-specific cũ | Kiểm tra còn được V2 dùng không; không giả định mọi biến V1 có hiệu lực |
| Alias shell tự định nghĩa `docker-compose` | Đừng phụ thuộc alias không tồn tại trong CI runner |
| Script chờ bằng `sleep 10` | Thay bằng healthcheck/smoke và retry có giới hạn |
| Cleanup `down -v` hoặc global prune | Bỏ khỏi production hoặc chỉ áp dụng trên project test được phép xóa |
| Image build từ local source | Dùng V2 build/test và đối chiếu artifact digest thay vì chỉ pull |

### 12.1. Cấu hình version trong CI

Một pipeline nên **ghi lại** phiên bản Docker/Compose mà nó thực sự dùng:

```bash
docker version
docker compose version
docker context show
docker compose config --quiet
```

Đừng cài lẫn một bản `docker-compose` Python standalone không còn được duy trì rồi hy vọng CI sẽ dùng bản mới. Với runner tự quản lý, cần quy trình **pin/mirror/update phiên bản plugin V2** phù hợp chính sách tổ chức.

### 12.2. Mẫu preflight shell POSIX cho project đã xác định

Đây là **skeleton**, thay đúng đường dẫn và project; không chạy bản này trên production nếu chưa nhập biến:

```bash
#!/bin/sh
set -eu

PROJECT="inventory-prod"
BASE="compose.yaml"
OVERLAY="compose.prod.yaml"

docker compose version
docker context show
docker compose -p "$PROJECT" \
  -f "$BASE" -f "$OVERLAY" config --quiet

# Sau preflight cần review model và backup/maintenance gate.
# Chỉ áp dụng khi được phê duyệt:
# docker compose -p "$PROJECT" -f "$BASE" -f "$OVERLAY" up -d
```

Dùng `set -eu` giúp script dừng khi có lỗi thông thường hoặc biến chưa khai, nhưng **không thay** các gate dữ liệu/bảo mật. Khi dùng shell pipeline hoặc background process phức tạp, cần thiết kế giữ exit status đúng. Không nên coi preflight này là triển khai tự động hoàn chỉnh.

## 13. Quy trình rollout và rollback trên host đang chạy

### 13.1. Trước rollout

- Chốt cửa sổ bảo trì hoặc phương án không gián đoạn có kiểm chứng.
- Ghi lại Compose plugin version, Docker context, project, file list và image digests cũ.
- Chụp mount source/volume names, backup/restore DB và các tệp quan trọng.
- Đảm bảo file Compose mới và env/secrets mới được review.
- Chạy `config --quiet` và so sánh normalized model theo các trường rủi ro.
- Test trên staging với **data được phép dùng**, không dùng trực tiếp backup nhạy cảm ở nơi không bảo vệ.
- Chuẩn bị rollback file/CLI/image và migration schema tương thích.

### 13.2. Khi triển khai

Ưu tiên thay ít thứ nhất có thể:

1. Đổi nơi gọi CLI trong runbook/script sang `docker compose`.
2. Giữ project name qua `-p` hoặc cơ chế đã thống nhất.
3. Giữ nguyên volume/external/bind sources.
4. Giữ image digests/tags đã được phê duyệt.
5. Áp dụng `up -d` cho service theo kế hoạch, theo dõi container nào bị recreate.
6. Đọc logs/healthcheck và chạy smoke/integration tests.
7. Kiểm tra DB connections, data integrity, volume mounts và external consumers.
8. Chỉ dọn orphan sau khi **đối chiếu từng container còn cần hay không**.

Ví dụ lệnh áp dụng **cần thay đúng project/file**:

```bash
docker compose -p inventory-prod -f compose.yaml \
  up -d

docker compose -p inventory-prod -f compose.yaml ps -a
docker compose -p inventory-prod -f compose.yaml logs --tail=100
```

Nếu ứng dụng dùng DB migration, không chạy migration tool mặc định cùng `up` nếu chưa thiết kế idempotency/ordering và recovery. **Không đổi CLI và nâng DB major cùng lúc** trừ khi có quy trình thay đổi được kiểm thử riêng.

### 13.3. Rollback phải xét dữ liệu

Một rollback có thể cần:

- Đưa file Compose/config và image reference về bản đã được phê duyệt.
- Recreate container từ image cũ tương thích.
- Phục hồi project name/network/volume mapping trước đó.
- Điều chỉnh script/monitoring phụ thuộc tên container mới.
- Xử lý schema/DB migration riêng; **downgrade binary không tự rollback database**.
- Đọc logs/smoke test và ghi lại dữ liệu nào đã thay sau mốc backup.

**Đừng dùng `down -v` như nút rollback.** Nó có thể xóa dữ liệu mà không khôi phục được phiên bản trước.

## 14. Bảng lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `docker compose` không nhận | V2 plugin chưa cài hoặc PATH/context sai | Cài/khai báo plugin theo nền tảng; kiểm tra `docker compose version` |
| `docker-compose` vẫn chạy nhưng báo V2 | Wrapper/Compose Switch hoặc binary mới | Xem version và binary, không đoán theo cú pháp lệnh |
| Cảnh báo `version is obsolete` | File chứa top-level `version:` | Bỏ sau khi review model, không sửa hàng loạt tùy tiện |
| Tên container đổi dấu `_` thành `-` | V2 naming convention khác | Sửa scripts/monitoring, dùng service DNS/labels |
| Project “mất” sau chuyển | Khác project name hoặc Docker context | Xác minh `-p`, context, volumes và labels trước khi tạo mới |
| Database khởi tạo trống | Mount nhầm named volume/project hoặc external source | Điều tra mount source thực; không xóa volume cũ |
| Service không chạy dù model có | Profiles thay đổi/defaults khác | Xem profiles và lệnh được gọi, CI env |
| Docker port đã dùng | Host port của service/project khác | Xem published ports, không chạy song song trên cùng IP/port |
| `config --quiet` PASS nhưng app lỗi | Sai env/secret, image, network hoặc DB schema | Logs, health, smoke/integration tests |
| `depends_on` rồi app vẫn không kết nối DB | Dependency start không đảm bảo readiness | Healthcheck + retry logic trong app |
| `restart` không cập nhật image | Restart giữ container cũ | Pull/build rồi `up`/recreate theo kế hoạch |
| V2 CLI không nhận cờ cũ | Khác phiên bản/feature | Đọc `docker compose COMMAND --help` và cập nhật scripts |
| Bind source đổi path | Đổi file cơ sở/-f order/project-directory | Xem normalized config và mount thực |
| Duplicate ports/mounts từ overrides | Merge rules không phải replace đơn giản | Kiểm tra `config`, điều chỉnh overlay, plugin version |
| `deploy.replicas` hoặc memory limit không như kỳ vọng | Tùy runtime/Engine/Compose version | Kiểm tra số container và Docker inspect |
| Container không scale | `container_name` hoặc host port cố định | Bỏ tên cố định, dùng proxy/port plan |
| Test có service thiếu | Profile không bật hoặc lệnh chỉ target một service | Xác minh CLI `--profile`/`run`/`up` |
| Nginx upstream DNS sai | Hard-code tên container V1/IP cũ | Dùng service DNS, kiểm tra network |
| Job CI làm xóa dữ liệu | Cleanup dùng `down -v` hoặc sai project | Dừng rollout, xác nhận backup/restore, giới hạn cleanup |
| Monitoring không thấy service | Label/container name/format output đổi | Dùng Docker labels, service identity và kiểm tra collection |

### 14.1. Thứ tự điều tra khi không thấy dữ liệu cũ

1. Dừng thao tác ghi vào database “trống” vừa tạo nếu có nguy cơ làm sai dữ liệu.
2. Xác nhận Docker daemon/context và host có đúng không.
3. Xác nhận project name cũ bằng lệnh deploy/labels.
4. So sánh `docker volume ls` với source named/external mà container thực mount.
5. Kiểm tra đường dẫn bind, tương quan first `-f` file và project directory.
6. Kiểm tra scripts `docker compose down -v` hoặc prune có chạy không.
7. Kiểm tra backup và khả năng restore, **không xóa nhầm volume cũ**.
8. Chỉ sau khi tìm đúng nguồn, khôi phục kết nối/app theo quy trình có kiểm chứng.

## 15. Câu hỏi tự kiểm tra kèm đáp án

**Câu 1.** Vì sao đổi `docker-compose` sang `docker compose` không thể coi là refactor thuần văn bản?

**Đáp án:** V1/V2 có khác biệt về CLI plugin, Compose Specification, project/container naming, merge/config normalization và hành vi runtime. Cần review model/tài nguyên/automation, không chỉ thay chuỗi.

**Câu 2.** Trường `version: "3.8"` trong V2 có còn chọn schema riêng không?

**Đáp án:** Không. Top-level `version` nay obsolete và có thể cảnh báo; V2 dựa vào Compose Specification.

**Câu 3.** Có bắt buộc rename `docker-compose.yml` thành `compose.yaml` ngay ngày đầu không?

**Đáp án:** Không. V2 vẫn có thể đọc tên cũ; nên giữ `-f` tường minh trong migration và đổi tên sau khi test đủ.

**Câu 4.** V1 thường tạo `project_api_1`; V2 có thể tạo gì?

**Đáp án:** Thường `project-api-1`. Automation không nên phụ thuộc chuỗi tên tự sinh; dùng Compose commands, service DNS hoặc labels.

**Câu 5.** Vì sao `container_name` cố định không phải lời giải tốt cho naming migration?

**Đáp án:** Có thể đụng tên giữa project và ngăn scale nhiều replica của service.

**Câu 6.** Nếu project name thay đổi, named volume có thể xảy ra điều gì?

**Đáp án:** Compose có thể tham chiếu hoặc tạo volume mới có prefix project khác; DB tưởng mất dữ liệu dù volume cũ vẫn tồn tại.

**Câu 7.** `docker compose down` có xóa named volume mặc định không?

**Đáp án:** Thông thường không. `down -v` có thể xóa named volumes thuộc project; đừng dùng khi migration production.

**Câu 8.** `docker compose config --quiet` PASS có chứng minh PostgreSQL đã phục hồi dữ liệu cũ không?

**Đáp án:** Không. Nó chỉ kiểm tra model tĩnh; cần kiểm mount/runtime và query/restore verification.

**Câu 9.** File `.env` và service `env_file:` có hoàn toàn cùng mục đích không?

**Đáp án:** Không. `.env` thường phục vụ CLI/model interpolation; `env_file:` truyền biến runtime vào container của service.

**Câu 10.** Khi dùng `-f base.yml -f prod.yml`, thứ tự có quan trọng không?

**Đáp án:** Có. File sau có thể override hoặc merge với file trước theo quy tắc field, và đường dẫn relative có ngữ nghĩa theo file cơ sở.

**Câu 11.** Vì sao đổi vị trí overlay có thể làm bind mount trỏ sai?

**Đáp án:** Với multi-file merge thông thường, relative paths dựa vào Compose base file/project directory; chuyển file/đổi thứ tự có thể đổi đường dẫn được resolve.

**Câu 12.** `depends_on: [db]` có bảo đảm DB query ứng dụng được ngay không?

**Đáp án:** Không. Nó liên quan thứ tự/dependency startup, không bảo đảm readiness nghiệp vụ.

**Câu 13.** `healthcheck` unhealthy có tự làm Docker restart container không?

**Đáp án:** Không chỉ vì unhealthy; restart policy thường dựa vòng đời process/container. Cần monitoring và cơ chế phục hồi đúng.

**Câu 14.** `docker compose pull web` đã tải image mới; chỉ chạy `restart web` đủ chưa?

**Đáp án:** Chưa. Restart không thay image của container; cần `up`/recreate sau khi phê duyệt bản mới.

**Câu 15.** `docker compose build --pull api` có tự sửa `FROM ...@sha256:<old>` không?

**Đáp án:** Không. Pin digest cần thay có chủ đích, rebuild và kiểm thử.

**Câu 16.** Dùng `--compatibility` đã bảo đảm V2 tương đương mọi hành vi V1 chưa?

**Đáp án:** Chưa. Nó chỉ hỗ trợ một phần trong các bản có tính năng đó; cần test project/resources/automation.

**Câu 17.** `deploy:` có hoạt động giống nhau giữa Compose local và Swarm không?

**Đáp án:** Không mặc nhiên. Một số trường được hỗ trợ tùy runtime/phiên bản; phải kiểm tra replica/limits thực tế.

**Câu 18.** Vì sao lệnh `docker-compose version` chưa đủ kết luận đang dùng V1?

**Đáp án:** Nó có thể trỏ đến wrapper/Compose Switch hoặc binary khác, cần đọc version output và cách cài.

**Câu 19.** Tại sao migration CLI và nâng PostgreSQL major nên tách ra?

**Đáp án:** Hai thay đổi có nguyên nhân lỗi/rollback khác nhau; tách chúng giúp giảm rủi ro và xác định nguồn sự cố.

**Câu 20.** Khi đánh giá migration thành công, bằng chứng quan trọng nào ngoài `config PASS`?

**Đáp án:** Đúng project/daemon, đúng volume/mount source, image và runtime state, healthcheck, smoke/integration tests, dữ liệu bền vững còn nguyên và rollback path đã kiểm tra.

## 16. Checklist trước khi phê duyệt PR chuyển Compose V1 → V2

### CLI và tài nguyên

- [ ] Có phiên bản Docker Engine và Compose V2 plugin mục tiêu.
- [ ] Không còn gọi nhầm một binary V1 hết hỗ trợ trong CI/runner.
- [ ] Các scripts, aliases, Makefile/systemd và tài liệu đã được rà soát.
- [ ] Tên project cũ được xác minh; không thay vô tình khi đổi file/cwd.
- [ ] Docker context/daemon đích đúng; có quyền vận hành phù hợp.
- [ ] Container-name dependencies được sửa sang service DNS/labels/Compose.
- [ ] Không thêm `container_name` cố định cho service cần scale.
- [ ] Các volumes/network/bind sources được đối chiếu từ runtime hiện tại.
- [ ] Không dùng `down -v` hoặc global prune để “dọn migration”.

### Cấu hình YAML

- [ ] Tên Compose file, override files, thứ tự `-f` và path cơ sở rõ ràng.
- [ ] Trường `version:` legacy được bỏ khi thích hợp sau review, không làm mất fields.
- [ ] Top-level `name:` nếu có khớp với project name dự định.
- [ ] Đã kiểm tra `config --quiet` với đúng env/flags/profiles.
- [ ] Đã review model merged cho `ports`, `volumes`, `command`, `healthcheck`.
- [ ] Đã phân biệt `.env`/`--env-file`/`env_file`/`environment`.
- [ ] Không in secrets vào CI logs hoặc public artifact qua `config`.
- [ ] `depends_on`/`healthcheck` được kiểm tra đúng ngữ nghĩa.
- [ ] `deploy`/resource constraints/replicas được xác minh ở runtime.
- [ ] `profiles`/optional tools không vô tình bật trong production.
- [ ] Build contexts, image sources/digests và platform được đối chiếu.
- [ ] Những trường mới như `include`/`develop`/`!override` chỉ dùng khi plugin được pin đúng phiên bản.

### Nâng cấp, dữ liệu và phục hồi

- [ ] Data services được sao lưu bằng công cụ nhất quán và đã thử restore.
- [ ] Image/DB/schema upgrade được tách khỏi CLI migration nếu có thể.
- [ ] Có staging test dùng đúng project/resource mapping mô phỏng production.
- [ ] Có bảo trì/rollout plan phù hợp tải và thời gian gián đoạn.
- [ ] Các container bị recreate, host ports và external dependencies được dự kiến.
- [ ] Smoke/integration tests đi qua frontend/API/DB/queue theo nhu cầu.
- [ ] Có bằng chứng named volume và file uploads vẫn là nguồn dữ liệu cũ.
- [ ] Script monitoring/log collector không phụ thuộc tên V1 hoặc output format cũ.
- [ ] Có rollback plan cho model/image và riêng cho DB migration.
- [ ] Có người chịu trách nhiệm phê duyệt, log thay đổi và điều kiện dừng rollout.

## 17. Tổng kết

- **Compose V2 dùng `docker compose`** và mô hình theo Compose Specification; `docker-compose` kiểu standalone V1 là dòng cũ không còn được duy trì.
- **Top-level `version:` là obsolete** trong V2. Bỏ nó để loại cảnh báo sau khi kiểm tra, nhưng không coi đó là toàn bộ migration.
- **Tên project là định danh quan trọng.** Đổi project name có thể làm Compose dùng volumes/networks khác; giữ tên qua `-p` khi chuyển một stack có state.
- **Tên container tự sinh có thể chuyển từ `_` sang `-`.** Thay các script hard-code tên bằng service DNS, labels hoặc Compose CLI; không mặc định dùng `container_name`.
- **Đường dẫn và thứ tự ghép `-f` quan trọng.** Model merge không đơn thuần là “file sau thay toàn bộ file trước”.
- **`.env` và `env_file` có vai trò khác nhau**, cũng như image pull, build, restart và up/recreate là các thao tác khác nhau.
- **Healthcheck không là failover**, `depends_on` không thay xử lý dependency lỗi về sau và `deploy` không đồng nghĩa mọi orchestrator có hành vi giống nhau.
- **`config --quiet` chỉ xác nhận model tĩnh.** Phải kiểm tra container mounts, project/volume, image, health, logs và smoke/integration tests.
- **Không dùng `down -v`, `prune` hoặc đổi external volume tùy tiện** khi nâng Compose cho hệ thống có PostgreSQL, Redis, RabbitMQ hay file upload.
- **Migration an toàn là từng bước, có bằng chứng và rollback**. Giữ image/data topology cố định trước, xử lý nâng database/ứng dụng trong các change có kiểm thử riêng.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Migrate from Docker Compose V1 to V2](https://docs.docker.com/compose/releases/migrate/)
- [Docker Docs — Compose Specification](https://docs.docker.com/reference/compose-file/)
- [Docker Docs — Compose file: Version and name](https://docs.docker.com/reference/compose-file/version-and-name/)
- [Docker Docs — Control project names](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Docs — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Docs — Environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Using profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Compose production](https://docs.docker.com/compose/how-tos/production/)

Câu hỏi quan trọng nhất khi chuyển từ `docker-compose` sang `docker compose` không phải **“CLI mới có chạy không?”** mà là **“CLI mới đang điều khiển đúng Docker Engine, đúng project, đúng service, đúng image và đặc biệt đúng nguồn dữ liệu cũ không?”**. Khi trả lời được bằng preflight, model review, mount inspection và smoke/restore tests, việc nâng Compose mới có thể được xem là một thay đổi bảo trì có kiểm soát.
