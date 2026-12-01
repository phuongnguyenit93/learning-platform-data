# Kéo image bằng pull và đọc chính sách pull của service

Trong chương **Image và registry** thuộc module **DEVOPS_DOCKER_COMPOSE**, ta cần phân biệt hai việc rất gần nhau nhưng có tác động khác nhau: **kéo image về Docker Engine** và **tạo/khởi động container từ image đó**. Docker Compose cho phép thực hiện thao tác đầu tiên bằng lệnh `docker compose pull`, đồng thời khai báo **`pull_policy` theo từng service** để xác định khi nào Compose nên tìm image mới từ registry.

Bài học này áp dụng cho stack phát triển hoặc kiểm thử tích hợp nhiều container, nơi service dùng chung network, database dùng volume bền vững, cấu hình đến từ biến môi trường/secret và healthcheck cho biết mức sẵn sàng. Việc chọn chính sách pull đúng giúp kiểm soát thời điểm truy cập registry, tính tái tạo của môi trường và hành vi khi máy không có kết nối mạng.

## 1. Image, registry và container là ba đối tượng khác nhau

- **Image** là gói bất biến theo nội dung, gồm các lớp filesystem và metadata để tạo container. Một tag như `postgres:16-alpine` có thể được cập nhật để trỏ tới nội dung image khác theo thời gian.
- **Registry** là nơi phân phối image, ví dụ Docker Hub hoặc private registry. Docker Engine phải có khả năng kết nối và có quyền truy cập nếu image là private.
- **Container** là thực thể được tạo từ image và được cấu hình với environment, network, volume, healthcheck, command... Một image trên host có thể được nhiều container cùng sử dụng.

Luồng thường gặp:

```mermaid
flowchart LR
    A["compose.yaml: image + pull_policy"] --> B["Docker Compose CLI"]
    B --> C{"Chính sách pull<br/>và image cache"}
    C -->|"Cần kéo image"| D["Registry"]
    D --> E["Image trong Docker Engine"]
    C -->|"Dùng image sẵn có"| E
    E --> F["docker compose up: tạo/chạy container"]
    F --> G["Service + network + volume + healthcheck"]
```

**`docker compose pull` không chạy container.** Lệnh này chuẩn bị image trên Docker Engine mà Compose đang kết nối tới. Muốn khởi chạy ứng dụng, vẫn dùng `docker compose up` hoặc `docker compose up -d`. Tương tự, kéo được image **không chứng minh** container sẽ khởi chạy thành công: cấu hình cổng, volume, secret, phụ thuộc hoặc healthcheck vẫn có thể lỗi.

### Nhìn vào một cấu hình tối thiểu

```yaml
services:
  web:
    image: nginx:stable-alpine
    pull_policy: missing
```

Ở đây:

- `image` là **tham chiếu image** mà Compose cần sử dụng cho service `web`.
- `pull_policy` mô tả **điều kiện lấy image** từ registry trong luồng xử lý có xét policy.
- Không có `build` nghĩa là Compose không được yêu cầu tự build image này từ Dockerfile.

`pull_policy` không phải giới hạn băng thông, không có nghĩa là chỉ download một số layer nhất định và không thay thế chính sách restart/healthcheck của container.

## 2. Lệnh docker compose pull dùng để làm gì?

### Cú pháp cơ bản

```bash
docker compose pull
docker compose pull web
docker compose pull db adminer
```

- `docker compose pull` yêu cầu chuẩn bị image cho các service được xét trong cấu hình Compose.
- `docker compose pull web` nhắm vào image của service `web`.
- `docker compose pull db adminer` nhắm vào hai service được chỉ rõ.

Lệnh hoạt động với **project, file Compose, biến môi trường, profile và Docker Engine** mà bạn đang chọn. Nếu chạy nhầm Docker context/Engine, image được kéo về một máy khác. Nếu image đã có trong cache thì hành vi truy vấn registry còn phụ thuộc chính sách và tùy chọn của lệnh; Docker có thể tái sử dụng các layer đã tải.

Một số tùy chọn thường hữu ích:

| Lệnh | Mục đích |
|---|---|
| `docker compose pull --quiet` | Giảm thông báo tiến độ khi kéo image. |
| `docker compose pull --policy missing` | Chỉ yêu cầu pull image chưa có cục bộ theo chính sách CLI `missing`. |
| `docker compose pull --policy always` | Yêu cầu kiểm tra/kéo image từ registry theo chính sách CLI `always`. |
| `docker compose pull --include-deps adminer` | Kéo cả image của dependency theo quan hệ service đã khai báo (nếu có). |
| `docker compose pull --ignore-buildable` | Bỏ qua service có thể build bằng cấu hình `build` khi thực hiện pull. |

**Phân biệt hai nơi đặt policy:** `pull_policy:` nằm trong `compose.yaml` và thuộc **một service**; `--policy` là tùy chọn của **lần gọi `docker compose pull`**. Khi vận hành, cần đọc cả cấu hình lẫn tùy chọn CLI, thay vì chỉ nhìn một trong hai.

Lệnh `docker pull nginx:stable-alpine` của Docker Engine sẽ pull **một tham chiếu image** trực tiếp, không cần đọc file Compose. Ngược lại, `docker compose pull web` tìm tham chiếu image của **service `web`** trong cấu hình Compose hiện tại.

### Pull xong có làm thay đổi container đang chạy?

**Không tự động.** Chẳng hạn:

```bash
docker compose pull web
docker compose ps
```

Image cục bộ có thể đã cập nhật nhưng container `web` đang chạy vẫn là container được tạo từ image ở thời điểm trước. Để Compose đối chiếu cấu hình/image và tạo lại container nếu cần, dùng `docker compose up -d web`. Kiểm tra kỹ phiên bản image và trạng thái service sau thao tác; không mặc định “pull thành công” đồng nghĩa ứng dụng đã được nâng cấp.

## 3. Đọc pull_policy của từng service

Compose Specification hỗ trợ các lựa chọn sau; phiên bản Compose CLI đang dùng phải đủ mới để nhận diện các giá trị cụ thể.

| `pull_policy` | Ý nghĩa thực hành | Điểm cần chú ý |
|---|---|---|
| `always` | Yêu cầu Compose kéo/kiểm tra image ở registry mỗi lần policy được áp dụng. | Cần registry khả dụng và quyền truy cập; image/tag vẫn có thể giữ cùng nội dung nên không nhất thiết tải lại mọi byte. |
| `missing` hoặc `if_not_present` | Dùng image trong cache nếu có; kéo từ registry khi image chưa có. | **Ngoại lệ quan trọng:** image mang tag `latest` vẫn được pull theo quy tắc Compose, ngay cả khi policy là `missing`. |
| `never` | Không kéo image từ registry; chỉ sử dụng image đã có cục bộ. | Nếu image không có, quá trình chạy thất bại; thích hợp khi đã chuẩn bị cache và chủ động kiểm soát nguồn image. |
| `daily` | Kiểm tra/kéo lại image nếu lần pull trước đã quá khoảng một ngày. | Cần network/registry khi đến hạn. |
| `weekly` | Kiểm tra/kéo lại image nếu đã quá khoảng một tuần. | Thời điểm refresh phụ thuộc lịch sử pull trên môi trường đó. |
| `every_<duration>` | Chu kỳ tùy chọn, ví dụ `every_12h` hoặc `every_30m`. | Phải dùng cú pháp duration hợp lệ mà phiên bản Compose hỗ trợ. |
| `build` | Yêu cầu build image từ cấu hình `build`. | Đây là đường đi **build image**, không phải yêu cầu pull image ứng dụng từ registry. |

### Hai giá trị dễ nhầm nhất: missing và always

Giả sử service chỉ định `image: nginx:stable-alpine`:

- **`missing`**: nếu image có sẵn trên Engine, Compose có thể sử dụng bản đó thay vì truy cập registry. Vì tag có thể thay đổi, bản cục bộ không nhất thiết là nội dung mới nhất trên registry.
- **`always`**: Compose yêu cầu kiểm tra/kéo tham chiếu trên registry khi policy được áp dụng, có thể cập nhật image cục bộ nếu tag được chuyển tới digest mới. Việc này **không** buộc ứng dụng đang chạy tự cập nhật.

Nếu dùng `image: nginx:latest`, đừng suy luận `missing` luôn tránh truy cập mạng: tag `latest` được xử lý đặc biệt trong chính sách pull. Để môi trường có thể tái tạo, **không dựa vào `latest`** như một cách pin phiên bản.

### never không có nghĩa “dịch vụ luôn chạy”

`pull_policy: never` chỉ điều khiển việc **lấy image**. Nếu image thiếu ở Docker Engine đang dùng, Compose không thể tạo container từ image đó. Nếu image có sẵn nhưng ứng dụng không nhận được secret, cổng bị chiếm hoặc healthcheck thất bại, service vẫn có thể không hoạt động.

### daily, weekly và every_<duration> có phù hợp CI không?

Các policy theo thời gian giúp làm mới image định kỳ khi chạy Compose ở những môi trường dùng chung cache lâu dài. Trong CI cần kết quả có thể tái tạo, thời điểm lịch sử pull của từng runner có thể khác nhau; nên chủ động quyết định image nào cần kiểm tra/cập nhật, pin phiên bản hoặc digest và giữ quy tắc nhất quán giữa các job.

## 4. Thực hành: stack PostgreSQL + Adminer với hai chính sách pull

Ví dụ sau dùng:

- **`db`**: PostgreSQL với `pull_policy: missing` và named volume bền vững.
- **`adminer`**: giao diện quản trị với `pull_policy: always`.
- **`backend`**: network nội bộ cho hai service.
- **`db_password`**: secret được mount từ một file local; database đọc qua biến môi trường `POSTGRES_PASSWORD_FILE`.
- **Healthcheck** của `db` và `depends_on` để Adminer chờ DB sẵn sàng lúc khởi động.

### Bước 1. Tạo file compose.yaml

Trong thư mục thực hành, tạo file `compose.yaml`:

```yaml
name: image-pull-lab

services:
  db:
    image: postgres:16-alpine
    pull_policy: missing
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 12

  adminer:
    image: adminer:4
    pull_policy: always
    ports:
      - "127.0.0.1:8087:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data:

networks:
  backend:
```

Tạo thêm file `secrets/db_password.txt` có **một dòng mật khẩu mạnh** do bạn tự chọn; đặt đường dẫn tương đối so với `compose.yaml` và **không commit file bí mật vào Git**. Trong ví dụ này, `secrets` là file được Compose mount vào container, **không phải** cơ chế lưu trữ bí mật được mã hóa tự động trên host. Không dùng mật khẩu thật ở dữ liệu bài tập.

### Bước 2. Kiểm tra cấu hình và danh sách image

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --images
```

Kết quả `--services` cần có `db` và `adminer`; kết quả `--images` liệt kê các tham chiếu image mà Compose đã phân tích. `config --quiet` kiểm tra cú pháp/nội suy cấu hình, **không** kiểm tra khả năng pull image hay khởi động ứng dụng.

Tránh đăng toàn bộ output `docker compose config` lên log công khai nếu ứng dụng có `environment` chứa mật khẩu hoặc token.

### Bước 3. Pull image trước khi chạy stack

```bash
docker compose pull
docker compose images
```

`docker compose pull` có thể tải các image cần thiết; nếu image cục bộ đã tồn tại, một số lớp có thể được tái sử dụng. **`docker compose images` chủ yếu hiển thị image của các container do Compose tạo**; nếu bạn chưa từng chạy `up`, bảng này có thể trống dù `pull` đã thành công.

Để kiểm tra image có trong Docker Engine:

```bash
docker image ls postgres
docker image ls adminer
```

Không nên dựa vào một tên hiển thị duy nhất để khẳng định đó là image đã dùng trong container; khi phân tích lỗi nâng cấp, cần đối chiếu tag/digest và image ID thực tế.

### Bước 4. Khởi chạy và quan sát

```bash
docker compose up -d
docker compose ps --all
docker compose logs --tail=50 db
```

Sau khi DB healthy, mở `http://localhost:8087`, chọn PostgreSQL, server `db`, user `demo`, database `demo` và mật khẩu bạn đã tạo. Container Adminer truy cập database qua DNS service `db` trong network `backend`; không cần publish cổng PostgreSQL ra host.

Tại thời điểm `up` xử lý từng service:

- `db` có `pull_policy: missing` nên có thể dùng image đã có trên Engine.
- `adminer` có `pull_policy: always` nên Compose yêu cầu kiểm tra/pull image ở registry theo chính sách.
- `depends_on` chờ healthcheck ban đầu của DB; nó **không** bảo đảm kết nối DB luôn hoạt động về sau. Ứng dụng vẫn phải hỗ trợ retry/backoff.

Nếu bạn chạy `docker compose pull` trước đó, hoặc `up` không thay container vì image không đổi, hành vi tải dữ liệu thực tế có thể ít hơn dự kiến. Nên phân biệt **kiểm tra registry**, **tải image** và **tạo lại container**.

### Bước 5. Quan sát sự khác biệt khi chạy lại

Thử:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 adminer
```

Sau đó, chỉ pull image của Adminer:

```bash
docker compose pull adminer
```

Lệnh cuối không làm Adminer “restart” ngay. Khi muốn chạy image mới, hãy dùng quy trình cập nhật riêng, chẳng hạn `docker compose up -d adminer`, rồi kiểm tra service và thử lại chức năng truy cập DB.

Khi xong, tháo stack nhưng **giữ volume dữ liệu**:

```bash
docker compose down
```

**Không dùng `docker compose down --volumes`** nếu muốn giữ database trong named volume `db_data`. Image cục bộ không bị `down` thông thường xóa; lần chạy sau có thể tái sử dụng image/volume theo policy.

## 5. So sánh policy theo một số tình huống

| Tình huống | Chính sách/lệnh phù hợp để cân nhắc | Hệ quả cần chấp nhận |
|---|---|---|
| Dev thường xuyên chạy một image đã pin tag, muốn tiết kiệm truy cập registry | `pull_policy: missing` | Có thể chạy image cục bộ cũ nếu tag ở registry đã thay đổi. |
| Muốn kiểm tra bản mới của một tag có thể thay đổi | `pull_policy: always` hoặc lệnh pull tường minh | Phụ thuộc registry/network; sau pull vẫn phải kiểm tra cập nhật container. |
| Môi trường air-gapped hoặc chạy offline sau khi preload image | `pull_policy: never` | Nếu image chưa có trên **đúng Engine**, lệnh khởi chạy thất bại. |
| Máy dev dùng cache lâu, muốn refresh định kỳ | `daily`, `weekly`, `every_12h` | Lịch sử pull làm thời điểm refresh khác nhau giữa các máy. |
| Ứng dụng tự build từ Dockerfile trong repo | `build:` và policy `build` khi phù hợp | Đường đi là build local; các base image của Dockerfile có quy tắc pull riêng. |
| CI yêu cầu cùng một artefact qua test/staging/prod | Image tham chiếu bằng digest và quy trình promote được kiểm soát | Nội dung image ổn định hơn tag động; phải chọn đúng kiến trúc/nền tảng cần chạy. |

**Đừng chọn `always` như một cách thay thế pin phiên bản.** Ví dụ `image: myapp:stable` có thể trỏ tới digest khác vào ngày hôm sau dù YAML không đổi. Trong khi đó, một tham chiếu theo digest cố định trỏ tới nội dung cụ thể, giúp giảm sự phụ thuộc vào thời điểm registry cập nhật tag.

## 6. Tag, digest và tính tái tạo

### Tag dễ đọc nhưng có thể thay đổi

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4
    pull_policy: always
```

`:1.4` là tag; registry **có thể** được phép đẩy bản image khác lên cùng tag. Chính sách `always` khiến Compose kiểm tra registry, nhưng không bảo đảm mọi lần chạy của pipeline dùng chính xác cùng một nội dung.

### Digest xác định nội dung image

Một tham chiếu digest có dạng:

```text
registry.example.com/team/api@sha256:<digest-64-ky-tu-hex-thuc-te>
```

Dòng trên là **mẫu cú pháp**, chưa phải một image reference có thể chạy. Phải thay phần trong dấu ngoặc nhọn bằng digest thực đã lấy từ registry. Digest hỗ trợ triển khai cùng một nội dung image giữa các môi trường. Với image đa kiến trúc, cần hiểu khác biệt giữa digest của manifest list/image index và digest của manifest theo kiến trúc cụ thể.

Các lưu ý khi chuẩn hóa CI:

1. Build image từ source và gán tag thuận tiện cho con người.
2. Push image vào registry và ghi nhận digest đã phát hành.
3. Dùng chính digest đó trong cấu hình triển khai hoặc cơ chế quản lý phiên bản image.
4. Kiểm tra kiến trúc `platform` và quyền pull trên từng Docker Engine/runner.
5. Dùng `docker compose up -d` để áp dụng cấu hình/image cần chạy, theo dõi service, log và healthcheck sau cập nhật.

## 7. Có cả image và build thì pull_policy nói gì?

Một service có thể vừa khai báo image đích vừa khai báo cách build:

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    build:
      context: .
      dockerfile: Dockerfile
    pull_policy: build
```

Với `pull_policy: build`, ý định là **build image từ context Dockerfile** khi Compose cần xử lý image service, kể cả khi image tag tương ứng đã tồn tại. Các lệnh hữu ích:

```bash
docker compose build api
docker compose up -d --build api
```

Các lệnh trên là ví dụ cho project **thực sự có Dockerfile**. Chúng không thể chạy với stack PostgreSQL/Adminer ở mục 4 vì stack đó không có `build:`.

Nếu khai báo **cả `image` và `build` nhưng không chỉ rõ `pull_policy`**, Compose Build Specification có quy tắc về thứ tự thử pull/build; vì vậy không nên mặc định rằng Compose lúc nào cũng build source mới. Muốn kiểm soát kết quả, hãy chỉ định policy rõ ràng hoặc gọi lệnh build/pull có chủ đích.

**Phân biệt quan trọng:** `docker compose pull` không biên dịch source code thành image. Nếu service có `build:` và image trên registry không có, một lệnh pull có thể báo không tìm thấy image; `--ignore-buildable` giúp bỏ qua service dạng này khi chuẩn bị image từ registry.

Ngoài ra, build Dockerfile cũng có thể tải **base image** (ví dụ từ dòng `FROM`). Đây là thao tác khác với `pull_policy` dành cho image kết quả của service Compose.

## 8. Registry riêng, xác thực và secrets

Ví dụ private image:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4
    pull_policy: missing
```

Khi pull image riêng tư, Docker client/Engine cần thông tin đăng nhập phù hợp với registry và tài khoản có quyền đọc repository. Một quy trình có thể là:

```bash
docker login registry.example.com
docker compose pull api
```

Dùng cơ chế đăng nhập an toàn của môi trường; trong CI, ưu tiên credential tạm thời và lệnh nhập password qua stdin hoặc trình quản lý credential phù hợp. **Không đặt token trực tiếp vào `compose.yaml`, image reference, Git hoặc log**.

**Secret của ứng dụng khác credential pull image.** Khai báo `secrets:` trong Compose giúp đưa secret tới container sau khi chạy; nó không tự cấp quyền cho Docker Engine tải private image từ registry. Tương tự, `environment:` dùng để cấu hình tiến trình container, không thay thế cơ chế xác thực registry.

Khi nhận thông báo `pull access denied`, `unauthorized` hoặc `manifest unknown`, hãy kiểm tra **tên image, tag/digest, registry endpoint và quyền truy cập** trước khi sửa network, volume hay healthcheck của ứng dụng.

## 9. Các lỗi pull thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
|---|---|---|
| `pull access denied` / `unauthorized` | Private registry, thiếu đăng nhập hoặc không đủ quyền; cũng có thể nhập sai tên repo. | Kiểm tra đầy đủ image reference và quyền; đăng nhập đúng registry. |
| `manifest unknown` / `not found` | Tag/digest không tồn tại ở registry hoặc tên repo sai. | Đối chiếu tag/digest đã phát hành, tránh đoán tag. |
| `no matching manifest for ...` | Image không hỗ trợ kiến trúc/OS của Docker Engine hoặc `platform` yêu cầu. | Xác nhận nền tảng host và các manifest kiến trúc do registry cung cấp. |
| `i/o timeout` / lỗi TLS / rate limit | Network, proxy, chứng chỉ, DNS hoặc giới hạn registry. | Kiểm tra đường mạng tới registry, cấu hình chứng chỉ/proxy và chính sách rate limit. |
| `pull_policy: never` nhưng `up` báo thiếu image | Cache của Engine hiện tại không có tham chiếu image cần dùng. | Pre-pull/preload đúng image vào **đúng Engine**, hoặc đổi policy có chủ đích. |
| `docker compose pull` thành công nhưng service vẫn chạy image cũ | Container đã tạo từ image trước đó không bị pull tự động thay thế. | Kiểm tra thông tin container rồi dùng `docker compose up -d SERVICE` để áp dụng cập nhật khi cần. |
| `up` vẫn lỗi dù image đã pull | Cổng bị chiếm, secret thiếu, volume permission, env sai, healthcheck fail... | Kiểm tra `docker compose ps --all` và `docker compose logs SERVICE`; pull chỉ giải quyết bước chuẩn bị image. |

Bộ lệnh chẩn đoán:

```bash
docker compose config --quiet
docker compose config --images
docker compose pull db
docker image ls postgres
docker compose ps --all
docker compose logs --tail=100 db
```

Các lệnh `ps`/`logs` chỉ có dữ liệu của container đã được tạo. Nếu `pull` thất bại trước `up`, ưu tiên lỗi của registry/network/image reference; đừng chờ healthcheck của container chưa hề tồn tại.

## 10. Quy trình làm việc trong môi trường dev và CI

Đối với stack tích hợp, có thể tách bước **chuẩn bị image** và **khởi chạy**:

```bash
docker compose config --quiet
docker compose pull
docker compose up -d
docker compose ps --all
# Chạy kiểm thử tích hợp của dự án và xác nhận healthcheck tại đây.
docker compose down
```

Mẫu trên là minh họa; hệ thống CI cần bảo đảm bước cleanup chạy kể cả khi kiểm thử thất bại và nên dùng project name riêng khi nhiều job chạy đồng thời. Không tự ý thêm `down --volumes` nếu cần giữ dữ liệu thử nghiệm. Nếu CI build image từ source, hãy có bước build riêng và dùng `--ignore-buildable` khi cần pull các dependency từ registry.

Trường hợp chạy offline hoặc trên máy đã preload image, policy `never` có thể phù hợp. Nhưng image phải tồn tại trên **Engine mà lệnh Compose đang kết nối**, đúng tên/tag/digest và kiến trúc. “Tôi đã pull trên laptop” không giúp một Docker Engine remote tự có image đó.

Khi cần cập nhật image trong sản phẩm thật, hãy kiểm tra cả **tính tương thích ứng dụng với dữ liệu trên volume**, migration database, cách xoay secret và khả năng rollback. Pull thành công chỉ là bước đầu của quy trình triển khai.

## 11. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Quan sát pull và up:** Dùng stack PostgreSQL/Adminer ở mục 4, chạy `docker compose pull`, sau đó `docker image ls postgres` và `docker image ls adminer`. Giải thích vì sao image có thể đã có mà `docker compose ps` vẫn chưa hiện container khi bạn chưa chạy `up`.

**Bài 2 — Đọc chính sách:** Service `db` dùng `missing` và `adminer` dùng `always`. Nếu cùng hai image đã có trong cache, service nào yêu cầu kiểm tra registry khi `up` xử lý chính sách? Nếu tag `db` là `latest`, điều gì thay đổi ở quy tắc `missing`?

**Bài 3 — Chuẩn bị cho môi trường offline:** Chuyển `pull_policy` của cả hai service thành `never`, bảo đảm image đã có sẵn rồi chạy `up -d`. Thử trên Engine mới chưa có image (trong môi trường thử nghiệm riêng): vì sao lệnh không thể tự tải image? Sau thực hành, khôi phục policy phù hợp.

**Bài 4 — Container không tự cập nhật:** Giả sử image của `adminer:4` trên registry đổi digest sau lần chạy đầu. Vì sao `docker compose pull adminer` không đủ để thay container đang chạy? Nêu bước tiếp theo và cách xác minh.

**Bài 5 — Service có build:** Một `api` có `build: .` và `image: registry.example.com/team/api:dev`. Bạn muốn image luôn được build từ source đang checkout. Nên chọn policy và lệnh nào? Tại sao `docker compose pull` không thực hiện được mục tiêu này?

**Bài 6 — Lỗi registry:** CI báo `unauthorized` khi pull private image, nhưng service có `secrets:` chứa API key. Giải thích vì sao secret runtime không tự giải quyết lỗi pull và những thông tin nào cần kiểm tra.

## 12. Ghi nhớ

- **`docker compose pull` chuẩn bị image, không khởi động hay tự thay container đang chạy.** `docker compose up -d` mới tạo/khởi động và có thể tái tạo service theo cấu hình/image.
- **`image` chỉ rõ image cần dùng; `pull_policy` quyết định khi nào Compose xét việc kéo image của service.** `missing` ưu tiên cache (với ngoại lệ `latest`), `always` kiểm tra registry, `never` chỉ dùng cache; `daily`/`weekly`/`every_<duration>` kiểm soát theo thời gian.
- **`build` là đường đi tạo image từ source**; nếu có cả `image` lẫn `build`, hãy đọc hoặc khai báo chính sách rõ ràng, không suy đoán thứ tự hoạt động.
- **Tag có thể thay đổi, digest giúp cố định nội dung.** Trong CI, cần dùng cùng image, đúng Engine/kiến trúc và quy trình kiểm tra sau cập nhật.
- **Pull và runtime là hai lớp khác nhau**: registry credential dùng để lấy image; Compose secrets, network, volume, environment và healthcheck phục vụ container khi chạy.
