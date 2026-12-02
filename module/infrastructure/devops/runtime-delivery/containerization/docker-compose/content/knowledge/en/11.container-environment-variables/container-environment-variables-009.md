# Nhận diện thay đổi biến cần tái tạo container thay vì chỉ restart

Giả sử bạn đổi `LOG_LEVEL=info` thành `LOG_LEVEL=debug` trong tệp môi trường của dự án, sau đó chạy `docker compose restart api`. Container được khởi động lại nhưng ứng dụng vẫn đọc `info`. Đây là hành vi bình thường: **biến môi trường được cố định trong cấu hình container tại thời điểm container được tạo**. Lệnh restart dừng rồi khởi động lại **chính container hiện có**, nên không nạp lại các giá trị mới từ Compose YAML, `.env` hoặc `env_file`.

Bài học thuộc chương **Biến môi trường container** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là biết khi nào thay đổi chỉ cần restart tiến trình, khi nào cần **recreate container** bằng Docker Compose, và khi nào phải **build lại image** trước khi recreate. Ta sẽ dựng một service nhỏ để tự kiểm chứng bằng cấu hình hiệu lực, ID container và giá trị môi trường bên trong, rồi áp dụng vào stack phát triển hoặc kiểm thử tích hợp có nhiều service, network, volume, secrets và healthcheck.

## 1. Biến môi trường gắn với lúc tạo container

Compose đọc cấu hình và kết hợp các nguồn giá trị để yêu cầu Docker Engine tạo container. Tại thời điểm **create**, Docker Engine lưu bộ biến môi trường trong cấu hình container. Khi khởi động, tiến trình chính nhận một môi trường được tạo từ bộ giá trị đó.

```text
compose.yaml + .env + env_file + biến shell
                  │
                  ▼
        docker compose config
         (cấu hình mong muốn)
                  │
                  ▼
       docker compose up -d
                  │ tạo container
                  ▼
          Container ID = A
          Config.Env = bản 1
                  │
        ┌─────────┴───────────┐
        │                     │
  docker compose          docker compose
  restart                 up -d (cấu hình đổi)
        │                     │
        ▼                     ▼
  Vẫn container A        Xóa/tạo lại theo
  Env vẫn bản 1          thay đổi cấu hình
                              │
                              ▼
                       Container ID = B
                       Config.Env = bản 2
```

Thực tế ứng dụng có thể đọc tệp cấu hình, database hoặc API mỗi khi khởi động; khi ấy một lần restart có thể khiến **dữ liệu được ứng dụng đọc lại** thay đổi. Nhưng điều đó không có nghĩa Docker đã đổi `Config.Env` của container. Nếu muốn thay **environment được khai báo trong Compose**, cần tạo container mới với cấu hình mới.

Ba khái niệm cần phân biệt:

- **Restart:** dừng và chạy lại container hiện tại; ID container và cấu hình môi trường của nó được giữ.
- **Recreate:** thay container cũ bằng container mới dựa trên cấu hình hiệu lực; container ID thay đổi và biến môi trường mới được áp dụng.
- **Rebuild:** thực thi Dockerfile để tạo phiên bản image mới. Đây là chuyện khác với cập nhật biến môi trường runtime; khi image đổi, container chạy image cũ vẫn cần được thay hoặc tạo lại để nhận image mới.

Docker Compose quản lý **service** như một mẫu định nghĩa; Docker Engine chạy các **container** được tạo từ mẫu đó tại một thời điểm. Sửa định nghĩa service trên đĩa không tự sửa cấu hình của những container đã được tạo trước đó.

## 2. Lệnh nào áp dụng cấu hình môi trường mới?

| Lệnh hoặc thao tác | Có tạo container mới không? | Có áp dụng thay đổi `environment`/`env_file` không? | Dùng khi nào |
| --- | --- | --- | --- |
| `docker compose restart api` | **Không** | **Không** | Cần khởi động lại tiến trình với đúng cấu hình container đang có. |
| `docker restart <container>` | **Không** | **Không** | Restart container cụ thể ngoài lớp lệnh Compose. |
| `docker compose stop api` rồi `start api` | **Không** | **Không** | Tạm dừng, tiếp tục container hiện tại. |
| `docker compose up -d api` | **Có, nếu Compose phát hiện cấu hình hoặc image đã đổi** | **Có, khi container được recreate** | Đồng bộ trạng thái service với Compose file/biến hiện tại. |
| `docker compose up -d --force-recreate api` | **Có, kể cả khi cấu hình không đổi** | **Có** | Cần chắc chắn tạo lại container theo cấu hình hiệu lực. |
| `docker compose up -d --no-recreate api` | **Không recreate container đã tồn tại** | **Không** đối với container cũ | Cố ý giữ container hiện có; không phù hợp khi muốn nạp lại biến. |
| `docker compose down` rồi `up -d` | **Có** với container của project đã hạ | **Có** | Tạo lại stack toàn project; cần cân nhắc thời gian gián đoạn. |
| `docker compose run --rm -e KEY=value api ...` | **Tạo container một lần chạy** | Chỉ container mới của lệnh `run` | Chạy tác vụ/thử nghiệm tạm thời; không cập nhật service container đang chạy. |
| `docker compose build api` | **Không** tự thay container đang chạy | **Không** tự đổi runtime environment | Build image từ Dockerfile; phải thực hiện bước tạo lại container nếu muốn chạy image mới. |

Với Compose V2 hiện đại, `up` so sánh cấu hình/image mong muốn với trạng thái container đã tạo và thường recreate service khi phát hiện khác biệt. Nếu muốn tránh phụ thuộc vào việc Compose tự phát hiện thay đổi, `--force-recreate` là lựa chọn tường minh. Tùy quy mô stack, việc tạo lại container có thể khiến kết nối đang hoạt động gián đoạn; hãy cân nhắc healthcheck, dependencies, volume và thời điểm triển khai.

**Điểm dễ nhầm:** `docker compose restart` **không** có chức năng “đọc lại Compose file và cập nhật env”. Nó chỉ restart container. Lệnh `docker compose up -d` mới thực hiện việc đối chiếu cấu hình và tạo lại khi cần.

## 3. Xác định biến mới đến từ đâu

Trước khi recreate, hãy xác minh rằng giá trị mới thực sự nằm trong **cấu hình hiệu lực**:

| Nguồn | Vai trò | Một thay đổi có thể ảnh hưởng runtime khi nào? |
| --- | --- | --- |
| `.env` hoặc `docker compose --env-file ./lab.env` | Cung cấp giá trị để **nội suy** biểu thức như `${LOG_LEVEL}` trong Compose YAML | Khi biểu thức đó được dùng để tính `environment` hoặc một trường ảnh hưởng đến container; chỉ sửa một biến không được tham chiếu thì chưa chắc thay gì. |
| `services.api.env_file: ./runtime.env` | Đưa các biến trong tệp vào môi trường service | Khi Compose tạo/recreate container sau khi nội dung env file được thay đổi. |
| `services.api.environment` | Khai báo biến runtime trực tiếp, có thể nội suy từ nguồn Compose | Khi tạo/recreate container; với cùng tên biến, thường ưu tiên hơn giá trị từ `env_file` của service. |
| `ENV` trong Dockerfile | Đặt mặc định có trong image | Khi build lại image có giá trị `ENV` mới, rồi tạo container mới từ image mới; có thể bị `environment`/`env_file` ghi đè. |
| `ARG`/`build.args` | Tham số **build image** | Không tự trở thành biến runtime. Muốn thay artifact phải build lại; muốn đổi env runtime phải cấu hình riêng. |
| `docker compose run -e` | Ghi đè biến cho **container của một lệnh run** | Chỉ tác động đến container mới do lệnh đó tạo; không sửa service container đang chạy. |

Chú ý hai lớp dễ nhầm:

1. `.env` ở thư mục dự án, hoặc nguồn `--env-file` của **CLI**, không tự động đưa mọi biến vào container. Biến chỉ vào runtime nếu được dùng bởi `environment`/`env_file` hoặc cơ chế runtime tương ứng.
2. `env_file:` nằm trong cấu hình **service**, dùng để nạp biến môi trường container. File này có thể được Compose đọc để tạo mô hình hiệu lực, nhưng thay nội dung file trên host không cập nhật bộ biến `Config.Env` trong container đã tồn tại.

Giá trị cuối cùng của một biến có thể do thứ tự ưu tiên quyết định: môi trường của image từ Dockerfile `ENV` thường là mặc định; `env_file` và `environment` của Compose ghi đè khi cùng tên; lệnh `run -e` lại có thể ghi đè cho container tạm do `run` tạo. Đừng chỉ xem một file và suy ra biến thực tế.

## 4. Phòng lab: restart vẫn dùng env cũ, recreate nhận env mới

Lab dùng Alpine để chạy một service `probe` và in ba biến môi trường. Nó không cần Dockerfile, cổng mạng công khai, registry riêng hay secrets thật. Bạn cần Docker Engine/Docker Desktop hoạt động và Docker Compose V2; base image `alpine:3.20` có thể cần pull nếu chưa có local.

Tạo thư mục thực hành riêng, bên trong có:

```text
env-recreate-lab/
├── compose.yaml
├── .env
└── runtime.env
```

### Bước 1 — Khai báo service và hai nguồn biến

Tệp `compose.yaml`:

```yaml
services:
  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 60; done"]
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-blue}"
      LOG_LEVEL: "${LOG_LEVEL:-warn}"
    healthcheck:
      test: ["CMD-SHELL", "test -n \"$$APP_MODE\""]
      interval: 10s
      timeout: 3s
      retries: 3
```

Tệp `.env` ban đầu:

```dotenv
APP_MODE=blue
LOG_LEVEL=warn
```

Tệp `runtime.env` ban đầu:

```dotenv
REPORT_FORMAT=plain
LOG_LEVEL=from-file
```

Service đặt `APP_MODE` và `LOG_LEVEL` qua `environment`, còn `REPORT_FORMAT` chỉ nằm trong `env_file`. Vì `LOG_LEVEL` xuất hiện ở cả hai nơi, giá trị từ `environment` là `warn` sẽ ưu tiên hơn `from-file`.

`healthcheck.test` dùng `$$APP_MODE` để giữ lại `$APP_MODE` cho shell **trong container**. Còn `${APP_MODE:-blue}` được Compose nội suy từ môi trường của CLI. Hai biểu thức cùng liên quan đến biến nhưng được giải quyết ở **hai thời điểm khác nhau**.

### Bước 2 — Đọc cấu hình hiệu lực trước khi chạy

Từ thư mục chứa ba tệp:

```bash
docker compose version
docker context show
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config --quiet
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config
```

Với Compose CLI hiện đại, output `config` sẽ cho thấy giá trị môi trường hiệu lực tương ứng `APP_MODE=blue`, `LOG_LEVEL=warn`, `REPORT_FORMAT=plain`, đồng thời cho phép kiểm tra healthcheck. `config --quiet` chỉ xác nhận cấu hình parse/validate được; nó không cho bạn biết biến có **đúng ý định** hay không.

**Trong lab chỉ dùng giá trị công khai.** Ở dự án thật, output `config` có thể bao gồm password/token từ `environment` hoặc `env_file`, nên không đưa toàn bộ output vào log CI, issue hoặc chat không được phân quyền.

### Bước 3 — Tạo container phiên bản đầu

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml up -d
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps -q probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml exec -T probe printenv APP_MODE LOG_LEVEL REPORT_FORMAT
```

Ba dòng cuối của lệnh `printenv` phải là:

```text
blue
warn
plain
```

Ghi lại **container ID** từ `ps -q probe` để so sánh. Lệnh `exec -T ... printenv` chạy một tiến trình tạm trong container đang hoạt động và in các biến mà tiến trình mới nhận được theo cấu hình container. Nó không mặc định đọc được những biến mà tiến trình ứng dụng đã tự sửa trong bộ nhớ của riêng mình sau lúc start.

### Bước 4 — Đổi cả `.env` và `runtime.env` trên host

Sửa tệp `.env` thành:

```dotenv
APP_MODE=green
LOG_LEVEL=debug
```

Sửa tệp `runtime.env` thành:

```dotenv
REPORT_FORMAT=json
LOG_LEVEL=from-file
```

Giữ nguyên `compose.yaml`. Sau đó chạy:

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config --quiet
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config
```

**Cấu hình mong muốn bây giờ là `APP_MODE=green`, `LOG_LEVEL=debug`, `REPORT_FORMAT=json`.** Nhưng container đang chạy được tạo **trước khi các tệp thay đổi**. Vì vậy đầu ra `config` mới và các biến của container cũ có thể khác nhau mà không phải Compose bị lỗi.

### Bước 5 — Thử restart: container ID và env không đổi

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml restart probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps -q probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml exec -T probe printenv APP_MODE LOG_LEVEL REPORT_FORMAT
```

Kỳ vọng:

```text
blue
warn
plain
```

Container ID vẫn bằng ID ghi ở bước 3 (nếu không có một thao tác độc lập nào khác đã recreate container). Restart khiến tiến trình chính chạy lại trong **container cũ**, không thay bộ biến môi trường được lưu trong container.

### Bước 6 — Dùng `up` để áp dụng cấu hình mới

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml up -d --no-deps probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps -q probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml exec -T probe printenv APP_MODE LOG_LEVEL REPORT_FORMAT
```

Kỳ vọng:

```text
green
debug
json
```

Với Compose V2 thông thường, `up` nhận ra cấu hình service đã thay đổi và **recreate** container. Lúc này ID container khác với ID ở bước 3; bộ biến môi trường mới được nạp khi tạo container mới. `--no-deps` ở lab chỉ giúp giới hạn thao tác vào service `probe`; service này không có dependency. Với stack thật, không nên bỏ qua các phụ thuộc khi chưa xác nhận chúng vẫn sẵn sàng.

Nếu lệnh `up` báo service không thay đổi nhưng bạn vẫn muốn ép tạo lại để xác minh, chạy:

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml up -d --force-recreate --no-deps probe
```

`--force-recreate` luôn tạo lại container được chọn, kể cả khi cấu hình không thay đổi. Nó hữu ích cho chẩn đoán hoặc thay đổi yêu cầu chắc chắn tạo container mới, nhưng vẫn có thể làm gián đoạn request đang chạy; dùng có kế hoạch trên môi trường chung.

### Bước 7 — Dọn lab

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml down
```

`down` dừng và xóa container/network của project. Trong lab này không khai báo named volume. Với dự án thực có database trong named volume, `down` thông thường **giữ volume**, còn `down --volumes` có thể xóa dữ liệu; không thêm tùy chọn xóa volume chỉ để nạp giá trị môi trường mới.

## 5. Phân biệt cấu hình mong muốn với trạng thái container thực tế

Có hai nguồn bằng chứng khác nhau:

1. **Cấu hình hiệu lực**: `docker compose config` cho biết Compose sẽ đọc những giá trị nào khi khởi tạo service theo tập tệp và biến **hiện tại**.
2. **Cấu hình đã ghi vào container**: `docker inspect` cho thấy những biến được lưu khi container **được tạo trước đây**; `docker compose exec ... printenv` cho thấy environment của tiến trình `exec` mới trong container đang chạy.

Ở một dự án thực, có thể dùng:

```bash
docker compose -p <project> -f compose.yaml config --quiet
docker compose -p <project> -f compose.yaml config
docker compose -p <project> -f compose.yaml ps -q <service>

# Thay CONTAINER_ID bằng ID thực lấy từ lệnh ps -q
docker inspect CONTAINER_ID --format '{{json .Config.Env}}'
```

Các chuỗi `<project>`, `<service>`, `CONTAINER_ID` trong đoạn trên là chỗ điền thông tin thực tế, không phải lệnh có thể dán nguyên xi. Khi đọc `docker inspect`, nhớ rằng `Config.Env` có thể chứa bí mật, URL kết nối và thông tin nội bộ; chỉ xem trên terminal có quyền và tránh sao chép vào log công khai.

Trong hệ thống thực, một ứng dụng có thể thay đổi biến cục bộ của tiến trình khi đang chạy hoặc đọc file cấu hình mới; `docker compose exec printenv` không bắt buộc hiển thị những thay đổi nội bộ của tiến trình PID 1. Để kiểm chứng **ứng dụng đã nhận cấu hình mới**, ngoài container env còn phải quan sát logs, healthcheck hoặc hành vi ứng dụng tương ứng.

### Dấu hiệu cho thấy cần recreate

| Quan sát | Diễn giải | Hành động |
| --- | --- | --- |
| `config` có `APP_MODE=green` nhưng `exec printenv` vẫn là `blue` | Cấu hình mong muốn đã đổi nhưng container cũ chưa được thay | `docker compose up -d <service>`; nếu cần bảo đảm tạo mới, dùng `--force-recreate`. |
| `config` vẫn là `blue` sau khi sửa `.env` | Biến shell, `--env-file`, đường dẫn/tập file hoặc giá trị mặc định có thể đang ưu tiên | Sửa nguồn giá trị/biểu thức trước; recreate lúc này chỉ nạp lại `blue`. |
| Container ID không đổi sau `restart` | Đúng hành vi restart | Nếu muốn áp dụng environment mới, dùng `up` để recreate. |
| Container ID đổi nhưng biến vẫn cũ | Service đã recreate nhưng cấu hình hiệu lực chưa chứa giá trị mới, hoặc đang xem sai project/context | Đối chiếu `docker context show`, `-p`, `-f`, nguồn biến và `config`. |
| `config` và `inspect` khớp nhưng ứng dụng vẫn hành xử như cũ | App có cache riêng, cần đọc lại cấu hình hoặc đang kết nối dịch vụ sai | Kiểm tra entrypoint, logs, healthcheck và mã ứng dụng. |

## 6. Những thay đổi có thể chỉ restart, những thay đổi cần rebuild

Không phải mọi thay đổi liên quan đến cấu hình đều nằm trong biến environment.

| Thay đổi | Restart container hiện tại có đủ không? | Cách xử lý phù hợp |
| --- | --- | --- |
| Thay `environment.LOG_LEVEL` trong Compose | **Không** | Recreate service bằng `up`. |
| Thay giá trị có hiệu lực trong `env_file` của service | **Không** | Recreate service bằng `up` hoặc `--force-recreate`. |
| Thay `.env` nhưng biến mới chỉ tham gia `build.args` | **Không** | Build lại image nếu arg được Dockerfile sử dụng, rồi recreate container chạy image mới. |
| Thay `ENV` trong Dockerfile | **Không** | Build lại image, rồi tạo lại container từ image mới, trừ khi biến bị cấu hình runtime ghi đè. |
| Thay cấu hình file được bind mount mà ứng dụng **đọc khi start** | **Có thể** | Restart đủ nếu ứng dụng đọc lại file đó và không cần đổi mount/Config.Env. |
| Thay nội dung một file mounted được ứng dụng **hot reload** | **Có thể không cần restart** | Tùy cơ chế hot reload của ứng dụng; kiểm tra hành vi thật. |
| Thay `volumes`, `ports`, `networks` hay `user` trong Compose | **Không** | Recreate để Docker cấp lại mount/network/quyền theo cấu hình mới. |
| Đổi tham chiếu image và muốn chạy bản mới | **Không** | Pull/build image đúng và recreate container; chú ý migration dữ liệu. |

Nếu ứng dụng đọc file cấu hình từ bind mount ngay khi nhận tín hiệu reload hoặc tự theo dõi thay đổi file, bạn có thể cập nhật **nội dung file** mà không recreate container. Nhưng **tên mount, điểm mount, biến môi trường dùng để chỉ vị trí file** vẫn thuộc cấu hình container và thường cần recreate khi thay đổi.

Ví dụ với một container có `ENV APP_MODE=production` được đóng trong image: nếu đổi Dockerfile thành `ENV APP_MODE=staging` mà không build lại, `docker compose up` không thể tự tạo ra nội dung image mới. Ngược lại, nếu Compose đang đặt `environment.APP_MODE=local`, giá trị runtime `local` vẫn ưu tiên dù bạn đã build image có mặc định mới.

## 7. Cẩn thận với `run -e`, `exec` và export biến trong shell

Một số lệnh cho cảm giác như đã “sửa biến” nhưng thực tế không đổi service:

```bash
# Chỉ tạo một container tạm, không sửa container service đang chạy
docker compose -p <project> -f compose.yaml run --rm -e APP_MODE=temporary <service> printenv APP_MODE

# Chỉ đặt biến trong tiến trình shell do exec tạo
docker compose -p <project> -f compose.yaml exec -T <service> sh -c 'APP_MODE=temporary; export APP_MODE; printenv APP_MODE'
```

Trong hai ví dụ, giá trị `temporary` chỉ có phạm vi trong container một lần chạy hoặc trong shell được `exec` tạo ra. Nó **không** cập nhật `Config.Env`, không sửa Compose YAML và không làm PID 1 của container đang chạy nhận environment mới. Trong lab thực tế, thay `<project>`/`<service>` bằng tên đúng. Nếu cần thay runtime env của service, sửa cấu hình nguồn và recreate.

Đối với service có nhiều replica, `docker compose exec` thường nhắm một container/replica theo lựa chọn; kiểm tra `ps` và lựa chọn replica khi cần. Thay cấu hình cần được áp dụng cho **tất cả** replica liên quan, không chỉ một lần `exec` vào một container.

## 8. Tác động khi recreate stack nhiều service

Recreate là thao tác bình thường của Compose nhưng có ảnh hưởng thực tế:

- **Kết nối và request:** container cũ có thể bị dừng, kết nối đang mở bị ngắt. Với API/worker, cần kế hoạch cập nhật và retry; Compose local không tự cung cấp mọi tính năng zero-downtime orchestration.
- **Network:** tên service vẫn giúp container mới tham gia network Compose theo cấu hình, nhưng địa chỉ IP container có thể đổi. Ứng dụng khác nên kết nối qua tên service và có cơ chế kết nối lại.
- **Volume và dữ liệu:** named volume/bind mount thường tồn tại độc lập với container và được gắn lại khi recreate theo cùng cấu hình. Dữ liệu chỉ ở lớp ghi của container cũ sẽ mất khi container đó bị xóa; cần dùng volume hoặc backup cho dữ liệu quan trọng.
- **Healthcheck và phụ thuộc:** tạo lại database có thể làm API tạm thời mất kết nối. `depends_on` không thay cho retry logic ứng dụng; dùng healthcheck và điều kiện sẵn sàng phù hợp. Khi thay config từng service, xem lại những service phụ thuộc.
- **Secrets:** biến môi trường có thể lộ qua `inspect`, `exec` và output `config`. Dữ liệu nhạy cảm nên được quản lý bằng secret store/cơ chế Compose secrets phù hợp; thay secret bằng file mount có thể có cơ chế cập nhật khác với biến môi trường, nhưng ứng dụng vẫn cần nạp giá trị mới.
- **Image:** thay biến runtime không cần build lại image; thay build arg/Dockerfile có thể yêu cầu build mới. Không xóa image hay volume cũ trước khi biết khả năng rollback và bảo toàn dữ liệu.

Với stack có service `api`, `worker` và `db`, hãy xác định biến nào thuộc service nào. Thay `LOG_LEVEL` của `api` không phải lý do recreate `db` và làm gián đoạn database. Lệnh `up -d --no-deps api` có thể giúp giới hạn thao tác khi dependencies vẫn đang chạy và thỏa điều kiện. Không áp dụng `--no-deps` máy móc nếu service yêu cầu khởi tạo phụ thuộc mới.

## 9. Khoanh vùng sự cố và quy trình cập nhật trong CI

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra hoặc xử lý |
| --- | --- | --- |
| Đổi `.env` rồi `restart` nhưng env không đổi | Container được restart, chưa được recreate | Xem `config`, chạy `up -d` cho service cần thay. |
| Đã `up -d` nhưng env vẫn là giá trị trước | Shell có biến cùng tên ưu tiên, dùng nhầm `--env-file`, file `-f` hoặc context | In tên/tập tệp sử dụng, kiểm tra `docker compose config` trong môi trường an toàn. |
| Chỉnh `runtime.env` nhưng `config` không đổi | Service không dùng `env_file` đó, đường dẫn sai, hoặc `environment` đang ghi đè cùng tên | Xem cấu hình hiệu lực và thứ tự ưu tiên, kiểm tra tên biến đúng. |
| Image mới build nhưng container vẫn dùng image cũ | Chưa recreate container hoặc đang xem project khác | Kiểm tra `docker compose ps`, ID/image và chạy `up -d --build` khi phù hợp. |
| Sau recreate mất tệp ghi khi chạy | Dữ liệu chỉ nằm trong lớp ghi container, không được mount | Di chuyển dữ liệu cần giữ sang volume/bind mount và chuẩn bị backup trước khi thay đổi. |
| Env đúng nhưng healthcheck không healthy | Giá trị mới khiến ứng dụng lỗi hoặc healthcheck kiểm tra sai | Xem `ps`, `logs`, kiểm tra điều kiện truy cập dependency. |
| Container khác đột ngột bị restart | Chạy `down/up` toàn project hoặc thay đổi phụ thuộc rộng | Giới hạn service mục tiêu, review kế hoạch deploy và lệnh Compose thực tế. |
| CI chạy được còn máy local không | Khác biến shell, Compose CLI, image, Docker context hoặc env source | Ghi nhận phiên bản CLI, nguồn nội suy, project/context, đối chiếu cấu hình hiệu lực. |

Một quy trình thay biến runtime an toàn cho môi trường phát triển/kiểm thử:

1. Xác nhận **Docker context, project name và tập Compose file** mà bạn định thay.
2. Sửa `environment` hoặc `env_file` đúng service; kiểm tra `.env`/`--env-file` chỉ cung cấp giá trị nội suy khi có tham chiếu.
3. Chạy `docker compose ... config --quiet`, sau đó review những giá trị **không nhạy cảm** trong cấu hình hiệu lực.
4. Ghi nhận container ID và trạng thái trước thay đổi; xác định service nào phải recreate và những phụ thuộc cần được giữ hoạt động.
5. Chạy `docker compose ... up -d <service>`; khi cần chắc chắn tạo mới, cân nhắc `--force-recreate`; chỉ dùng `--build` nếu image thực sự cần build lại.
6. Xác minh container ID, biến runtime không nhạy cảm, healthcheck, logs và hành vi ứng dụng. Nếu không đúng, xem lại nguồn biến và khả năng rollback.
7. Dọn tài nguyên theo phạm vi project; **không dùng `down --volumes`** chỉ vì muốn reload environment.

Trong CI, có thể thêm bước `docker compose config --quiet` để bắt lỗi cấu hình trước khi chạy stack. Khi cần assert giá trị runtime, chọn biến **kiểm thử không nhạy cảm**; không in toàn bộ env hoặc `docker inspect` vào log. Với production, ưu tiên một cách triển khai có khả năng rollback và theo dõi thời điểm các container được recreate.

## 10. Checklist và câu hỏi tự kiểm tra

- [ ] Biết biến môi trường được lưu vào cấu hình container lúc **create**, không được Compose nạp lại khi `restart`.
- [ ] Phân biệt restart, recreate và rebuild, cả về lệnh Docker lẫn ảnh hưởng tới container ID/image.
- [ ] Biết `.env` là nguồn nội suy và `env_file` cấp biến runtime cho service.
- [ ] Biết `environment` có thể ghi đè giá trị cùng tên trong `env_file` hoặc Dockerfile `ENV`.
- [ ] Biết dùng `docker compose config` để xem cấu hình mong muốn và `exec printenv`/`inspect` để xem trạng thái container hiện tại.
- [ ] Có thể giải thích vì sao `up -d` áp dụng thay đổi env còn `restart` thì không.
- [ ] Biết trường hợp sử dụng `--force-recreate`, `--no-recreate`, `--no-deps` và `--build`.
- [ ] Không coi `run -e` hoặc `exec export` là thao tác thay cấu hình của service đang chạy.
- [ ] Biết recreate có thể làm đổi IP/container ID và làm mất dữ liệu chỉ lưu trong lớp ghi container.
- [ ] Biết bảo vệ secrets trong env/config/log và xác minh healthcheck sau thay đổi.

**Câu hỏi 1:** Bạn thay `LOG_LEVEL=info` bằng `LOG_LEVEL=debug` trong `env_file` và chạy `docker compose restart api`. Vì sao logs vẫn cho thấy `info`? **Vì container cũ vẫn giữ environment được lưu lúc tạo.** Hãy xác minh nguồn biến trong `config` rồi dùng `up` để recreate service.

**Câu hỏi 2:** Một biến được đổi trong `.env` nhưng không được tham chiếu ở Compose YAML hay nguồn cấp env khác. Có bắt buộc recreate không? **Không phải vì thay đổi đó**: `.env` không tự đẩy mọi biến vào container; cần xem cấu hình hiệu lực có đổi hay không.

**Câu hỏi 3:** Sau khi đổi Dockerfile `ENV APP_MODE=green`, bạn chỉ chạy `docker compose restart api`. Container có dùng giá trị mới không? **Không**. Phải build lại image theo Dockerfile mới và tạo lại container từ image đó; nếu `environment.APP_MODE` ghi đè, giá trị ghi đè mới là giá trị runtime.

**Câu hỏi 4:** `docker compose up -d --force-recreate api` có nguy cơ gì với database nếu service ghi dữ liệu vào lớp ghi container? **Dữ liệu ngoài mount có thể mất khi container cũ bị xóa.** Cần dùng named volume/bind mount và có backup cho dữ liệu quan trọng, đồng thời kiểm tra phạm vi service phụ thuộc.

Khi biến môi trường của Compose thay đổi, phép kiểm chứng đáng tin cậy là **cấu hình hiệu lực mới → container được tạo lại → environment thực tế và hành vi ứng dụng được xác nhận**. Restart chỉ phù hợp khi bạn thực sự muốn chạy lại tiến trình với cấu hình hiện có. Phân biệt đúng ba bước restart, recreate và rebuild sẽ giúp thay đổi cấu hình nhiều container an toàn, tái tạo được và ít gián đoạn hơn.
