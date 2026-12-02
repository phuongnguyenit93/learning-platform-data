# Phân biệt docker compose up, start, restart và run

Một dự án Docker Compose đã được khởi chạy hôm qua. Hôm nay bạn sửa `compose.yaml` để đổi biến môi trường, rồi gõ `docker compose restart`. Container khởi động lại, nhưng ứng dụng vẫn thấy giá trị cũ. Một đồng nghiệp gõ `docker compose start` trên máy mới và nhận thông báo không có container nào để khởi động. Một người khác thử `docker compose run web`, thấy lệnh chạy được nhưng cổng HTTP vốn khai báo trong service lại không được publish ra host.

Cả bốn lệnh **`docker compose up`, `start`, `restart` và `run`** đều liên quan đến việc đưa tiến trình trong container vào trạng thái chạy. Tuy nhiên, chúng **không có cùng mục đích và không tác động giống nhau lên mô hình Compose, container hiện có, cấu hình đã đổi, cổng mạng hoặc dữ liệu**.

Bài thuộc chương **Vận hành Compose** của module Docker. Trọng tâm là nắm vòng đời service, phân biệt thao tác bảo đảm trạng thái mong muốn với thao tác lên container đang tồn tại, chạy tác vụ một lần đúng cách, kiểm soát restart, mount/volume và giới hạn tác động khi triển khai hoặc xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn đúng `up`, `start`, `restart` hoặc `run` theo tình huống, không dựa vào việc tên lệnh đều có nghĩa “chạy”.
2. Giải thích sự khác biệt giữa **service** trong file Compose, **container đã được tạo**, **image** và **one-off container**.
3. Biết khi nào `up` tạo mới, khởi chạy hoặc **recreate** service container; cách dùng `-d`, `--build`, `--no-recreate` và `--force-recreate` hợp lý.
4. Hiểu `start` chỉ khởi động container đã tồn tại, trong khi `restart` dừng và khởi động lại container service mà không áp dụng cấu hình/image mới.
5. Dùng `run --rm SERVICE COMMAND` cho tác vụ ngắn, nắm rõ mặc định **không publish service ports**, vẫn dùng network/volume/environment của service và có thể khởi động dependencies.
6. Phân biệt `run` với `exec`, `stop`, `down`, `create`, `build` và `pull`.
7. Quan sát container ID, environment, log, port và sự bền vững của named volume qua bài lab có thể lặp lại.
8. Xây quy trình vận hành an toàn với Compose, tránh restart sai sau khi đổi cấu hình, chạy migration nhiều lần hoặc xóa dữ liệu bằng `down -v`.

## 1. Trước hết: service không phải container

File `compose.yaml` mô tả **service**: image/build, command, environment, networks, volumes, ports, dependencies, healthcheck và các ràng buộc khác.

Ví dụ:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

Ở đây `web` là **tên service**. Nó không phải tên một container cụ thể có vòng đời bất biến.

Khi Compose triển khai project:

- Docker Engine có thể tạo **một hoặc nhiều container** tương ứng với service `web`.
- Container có **ID riêng**, state (`created`, `running`, `exited`...) và cấu hình lúc được tạo.
- Container tham chiếu đến một **image**. Image có thể được pull hoặc build trước, nhưng image không phải tiến trình đang chạy.
- Một **one-off container** do `docker compose run` tạo có thể dùng cấu hình service `web` mà **không phải** chính container service `web` đang chạy.

```mermaid
flowchart TD
    C["compose.yaml: định nghĩa service web"] --> U["docker compose up"]
    U --> S["Service container: web-1"]
    C --> R["docker compose run web ..."]
    R --> O["One-off container: command riêng"]
    S --> D["Named volume: data"]
    O --> D
    S --> N["Project network"]
    O --> N
```

**Khái niệm cốt lõi:** Compose có thể đọc cùng một định nghĩa service để tạo **các container khác nhau**. Các lệnh khác nhau ở việc chúng **sử dụng container hiện có** hay **tạo một container khác**, có cập nhật cấu hình hay không và có tổ chức vòng đời của toàn project hay không.

### Phạm vi project quan trọng không kém service

Compose nhóm tài nguyên vào một **project**, thường quyết định từ tên thư mục, top-level `name:`, biến `COMPOSE_PROJECT_NAME` hoặc tùy chọn `-p`. Hai lệnh chạy ở hai project khác nhau có thể điều khiển **hai bộ container, network và volume khác nhau** dù cùng file cấu hình.

Trước khi kết luận `start` không hoạt động hoặc `up` tạo trùng container, hãy xác nhận:

```bash
docker compose version
docker compose config --services
docker compose ps --all
docker compose ls
```

Kiểm tra đúng working directory, danh sách file `-f`, project name và nguồn biến nội suy nếu môi trường có nhiều bản triển khai.

## 2. Bảng so sánh nhanh bốn lệnh

| Tiêu chí | `docker compose up` | `docker compose start` | `docker compose restart` | `docker compose run` |
| --- | --- | --- | --- | --- |
| Mục đích chính | **Đưa services về trạng thái triển khai mong muốn** | **Khởi động các service containers đã tồn tại** | **Dừng/khởi động lại service containers hiện có** | **Chạy một command một lần trong container mới** |
| Có thể tạo service container nếu chưa tồn tại? | **Có** | **Không** | **Không** theo cơ chế chính | **Tạo one-off container**, không thay thế service container |
| Có thể recreate khi cấu hình/image đã thay đổi? | **Có**, theo phát hiện thay đổi và options | **Không** | **Không** | Tạo one-off từ model được đọc ở lần gọi đó; service container cũ không đổi |
| Có build image? | Có thể; dùng `--build` để yêu cầu build trước khi start | Không | Không | Có tùy chọn `--build` ở các phiên bản hỗ trợ; không phải rebuild toàn project mặc định |
| Có dùng cấu hình service hiện tại? | Có, để tạo/recreate theo model | Không cập nhật container cũ | Không cập nhật container cũ | Có, để tạo one-off container theo model hiện tại |
| Có chạy ở foreground? | **Có** nếu không dùng `-d`; thường attach logs | Chỉ ra lệnh start, trả về | Thực hiện restart, trả về | **Có**, attach vào command one-off trừ khi dùng option phù hợp |
| Service ports đã khai báo có được publish? | Có với service container theo cấu hình | Dùng lại ports của container cũ | Dùng lại ports của container cũ | **Mặc định không**; dùng `--service-ports` hoặc `-p` nếu thật sự cần |
| Dữ liệu named volume có thể được gắn? | Có | Đã gắn từ lúc container được tạo | Đã gắn từ lúc container được tạo | **Có**, theo cấu hình service; one-off có thể sửa cùng dữ liệu |
| Điển hình sử dụng | Deploy hoặc áp dụng thay đổi | Mở lại project/service đã stop | Khởi động lại process để xử lý lỗi tạm | Migration, diagnostic command, batch job, shell một lần |

**Tóm lại:** `up` hướng tới **mô hình triển khai**; `start` và `restart` tác động lên **container đã tồn tại**; `run` tạo **container one-off** để chạy command riêng.

### Cách nhớ bằng một câu

```text
up      = ensure services are up; create/recreate nếu cần
start   = start existing stopped service containers
restart = stop/start existing service containers
run     = create a new one-off container for a command
```

Các từ “nếu cần” và “existing” quyết định phần lớn khác biệt vận hành.

## 3. `docker compose up`: đảm bảo service được tạo và chạy

Một lệnh cơ bản:

```bash
docker compose up
```

Compose đọc model, chuẩn bị các tài nguyên được yêu cầu, tạo container nếu chưa tồn tại, khởi động service và **attach** log vào terminal theo cách dùng mặc định. Khi muốn terminal trả quyền điều khiển ngay và container tiếp tục chạy:

```bash
docker compose up -d
```

`-d`/`--detach` cho chế độ nền. Dùng:

```bash
docker compose ps
docker compose logs --tail 50
```

để xem trạng thái/log sau khi chạy detached.

### `up` khi project chưa có container

Lần đầu `docker compose up -d` thường phải:

1. Đọc và resolve Compose configuration.
2. Xác định images cần sử dụng; pull hoặc build khi cần theo chính sách/flags.
3. Chuẩn bị networks/volumes.
4. Tạo service containers với environment, command, mounts, network attachments và port mappings.
5. Khởi động containers, theo thứ tự/điều kiện dependencies mà Compose hỗ trợ.

Không phải mọi service đều đã **sẵn sàng nhận lưu lượng** ngay khi lệnh trả về. Một container `Up` chỉ chắc chắn rằng tiến trình chính đang chạy. Nếu cần đợi health, xem `up --wait` và `depends_on` ở phần sau.

### `up` khi container đã tồn tại

Nếu cấu hình và image tương ứng không đổi theo cách Compose phát hiện, `up` có thể chỉ bảo đảm container đang chạy mà không tạo mới. Nếu **định nghĩa service hoặc image đã thay đổi**, `up` có thể **dừng và recreate** service container để áp dụng cấu hình mới.

Điều này rất khác `start` hoặc `restart`: cả hai không tạo một container thay thế với cấu hình service được đọc lại.

Ví dụ:

```bash
# Build image nếu service có build: context trong Compose.
docker compose up -d --build

# Recreate container ngay cả khi Compose không thấy thay đổi.
docker compose up -d --force-recreate

# Nếu đã tồn tại thì không recreate, dù config có thay đổi.
docker compose up -d --no-recreate
```

Chỉ dùng `--force-recreate` khi biết rõ tác động: container cũ có thể bị dừng, kết nối đang hoạt động mất, process khởi tạo lại và có nguy cơ gây gián đoạn.

### `up --build` không đồng nghĩa xóa dữ liệu volume

Với service có `build:`, `up --build` yêu cầu build trước khi start. Khi Compose recreate service container, **named volumes đã gắn thường vẫn được giữ**, nên dữ liệu ứng dụng còn nếu được lưu ở volume tương ứng.

Tuy nhiên:

- Dữ liệu chỉ nằm trong **container writable layer** có thể mất khi container bị recreate.
- **Anonymous volumes** có quy tắc lưu/tái sử dụng riêng; tùy chọn như `--renew-anon-volumes` có thể làm mới chúng.
- Thay đổi mount path, volume name hoặc project name có thể khiến service gắn **một volume khác**, khiến dữ liệu cũ trông như “biến mất”.
- Image rebuild không tự nâng cấp database schema; migration phải được điều phối riêng.

## 4. `docker compose start`: chỉ khởi động container đã có

Lệnh:

```bash
docker compose start
```

được dùng khi các service containers **đã được tạo trước đó** nhưng đang dừng. Nó không tạo service containers mới từ đầu.

Ví dụ:

```bash
docker compose up -d
docker compose stop
docker compose start
```

Trong trường hợp bình thường, `start` khởi động lại **chính những container đã stop**: container ID giữ nguyên, cấu hình tạo container không bị thay thế và volumes vẫn gắn như trước.

### Vì sao `start` thất bại trên máy mới?

Nếu bạn vừa clone repository chỉ có `compose.yaml`, chưa từng chạy `up` hoặc `create` để tạo containers của project, lệnh:

```bash
docker compose start
```

**không phải** cách triển khai lần đầu. Nó không tự tạo một container `web` còn thiếu để đáp ứng Compose model. Muốn lần đầu khởi chạy, dùng `docker compose up`.

### Khi nào dùng `start` hợp lý?

- Bạn đã `docker compose stop` services để bảo trì ngắn.
- Container vẫn còn và bạn muốn mở lại **đúng phiên bản/cấu hình cũ**.
- Bạn không muốn Compose tự đánh giá và recreate dựa trên các thay đổi file ở thời điểm này.

Nếu đã chỉnh `compose.yaml`, đổi image tag, `environment`, mount hoặc port, **`start` không áp dụng những thay đổi ấy**. Dùng `up` để triển khai model mới.

### `start` và `up --no-start`

Compose có lệnh `create` hoặc tùy chọn `up --no-start` trong các phiên bản hỗ trợ để **tạo container mà chưa khởi động**:

```bash
docker compose create
docker compose start
```

Mẫu này có thể phù hợp trong quy trình chuẩn bị container trước khi chạy. Không dùng nó để thay thế logic chờ readiness của ứng dụng: `start` khởi động process, không tự bảo đảm service đã warm-up xong.

## 5. `docker compose restart`: khởi động lại, không triển khai cấu hình mới

Lệnh:

```bash
docker compose restart
```

dùng để restart các **service containers hiện có**. Bạn có thể chỉ định service:

```bash
docker compose restart web
```

Trong trường hợp container đang chạy, Docker/Compose thực hiện vòng **dừng tiến trình cũ và khởi động lại** trên cùng container. Container ID và cấu hình khi container được tạo vẫn giữ nguyên; thời điểm process khởi động có thể thay đổi.

### Tại sao sửa `environment` rồi `restart` không có tác dụng?

Một container đã được tạo mang theo environment và cấu hình runtime từ **thời điểm tạo container**. Giả sử Compose ban đầu có:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_MODE: "development"
```

Sau đó bạn sửa thành:

```yaml
environment:
  APP_MODE: "production"
```

và chạy:

```bash
docker compose restart api
```

Container cũ **không tự nhận** `APP_MODE=production` chỉ vì file YAML đã đổi. `restart` không tạo lại container để áp dụng cấu hình environment mới.

Cách triển khai model mới:

```bash
docker compose config
docker compose up -d api
```

Nếu Compose nhận biết cấu hình service thay đổi, `up` sẽ recreate container cần thiết. Với image build từ mã nguồn thay đổi, dùng thêm `--build`. Khi cần thay đổi nhưng Compose không phát hiện trong một hoàn cảnh cụ thể, cân nhắc `--force-recreate` sau khi kiểm tra tác động.

### `restart` có khắc phục healthcheck unhealthy không?

Không mặc nhiên. Docker Engine không restart container chỉ vì trạng thái `unhealthy`, và việc bạn chủ động restart chỉ hữu ích nếu nguyên nhân có thể khắc phục bằng khởi tạo lại process.

Nếu lỗi do DB không thể kết nối, quyền volume sai, thiếu secret hoặc cấu hình cũ, restart có thể lặp lại lỗi hoặc làm hệ thống tệ hơn. Hãy kiểm tra log, health history, resource limits và dependency trước.

### `restart` không phải update image

`docker compose pull` tải image mới về local store. `docker compose restart` **không chuyển container cũ sang image mới**. Để chạy image mới, Compose cần tạo container thay thế thông qua `up` (hoặc quy trình release tương đương).

## 6. `docker compose run`: tạo container cho tác vụ one-off

Lệnh:

```bash
docker compose run --rm SERVICE COMMAND [ARGS...]
```

tạo **một container mới** dựa trên cấu hình của service `SERVICE`, nhưng thay command mặc định bằng `COMMAND [ARGS...]`, chạy nó và kết thúc. `--rm` yêu cầu xóa one-off container sau khi command hoàn tất theo cách công cụ hỗ trợ.

Ví dụ phổ biến:

```bash
# Chạy migration một lần bằng image/service có chương trình hỗ trợ.
docker compose run --rm api ./app migrate

# In version của ứng dụng.
docker compose run --rm api ./app --version

# Mở shell one-off nếu image có shell.
docker compose run --rm api sh
```

Các lệnh trên **chỉ minh họa**: image `api` phải thật sự chứa `./app` và hỗ trợ các tham số ấy; không phải mọi image đều có shell hoặc công cụ migration.

### One-off khác gì service container?

Giả sử `web` đã chạy nhờ `docker compose up -d web`. Khi bạn gọi:

```bash
docker compose run --rm web sh -c 'echo hello'
```

Compose tạo **một container mới khác** chạy `sh -c 'echo hello'`. Nó không “đăng nhập” vào container web đang chạy để chạy lệnh bên trong.

One-off container có thể dùng:

- Image của service.
- Environment và build/runtime settings được áp dụng cho service ở lần gọi.
- Những network attachments theo cách Compose thực thi `run`.
- Named volumes, bind mounts, secrets/configs được khai báo phù hợp.

**Hệ quả quan trọng:** `run` là one-off về **vòng đời container**, không phải one-off về **tác động lên dữ liệu**. Nếu command sửa database hoặc ghi vào named volume, những thay đổi có thể tồn tại lâu sau khi `--rm` xóa container.

### `run` mặc định không publish service ports

Đây là điểm khác biệt nổi bật:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

`docker compose up -d web` sẽ publish cổng theo cấu hình của service. Nhưng:

```bash
docker compose run --rm web nginx -v
```

chỉ chạy command `nginx -v` trong container one-off; **không tự publish mapping `127.0.0.1:18080:80`** của service.

Nếu một tác vụ one-off thực sự cần publish cổng, có tùy chọn:

```bash
docker compose run --service-ports web
```

hoặc chỉ định port bằng `-p` theo cú pháp hỗ trợ.

**Cảnh báo:** nếu service container `web` đang giữ host port 18080, một one-off container cũng publish port ấy có thể bị **xung đột cổng**. Không bật `--service-ports` như cách sửa lỗi chung: đa số migration, diagnostic command và batch job **không cần** host port.

### Dependencies trong `run`

`docker compose run` có thể khởi động các service dependencies cần thiết theo cấu hình Compose nếu chúng chưa chạy. Nếu bạn muốn tránh khởi động dependencies trong một tác vụ one-off, xem:

```bash
docker compose run --rm --no-deps api ./app --version
```

Đừng dùng `--no-deps` cho migration thực sự cần database hoạt động nếu điều đó khiến job kết nối thất bại. Ngược lại, cũng không nên mặc định một lệnh diagnostic ngắn được phép khởi động toàn bộ stack production.

### Command và entrypoint

`run SERVICE COMMAND` **ghi đè command** của service, nhưng không mặc nhiên thay entrypoint được image/service cấu hình. Nếu entrypoint xử lý đối số đặc biệt, `COMMAND` có thể được truyền vào entrypoint thay vì chạy như bạn tưởng.

Trong môi trường cho phép, bạn có thể cần `--entrypoint` của `docker compose run` để chạy chương trình khác; cần kiểm tra options phiên bản Compose và hậu quả của việc bỏ qua bước init/privilege drop của entrypoint.

## 7. `run` và `exec`: hai mô hình tác vụ khác nhau

Câu hỏi vận hành rất thường gặp: “Tôi cần chạy một lệnh SQL hoặc kiểm tra file trong API đang chạy; dùng `run` hay `exec`?”

| Thuộc tính | `docker compose run --rm api COMMAND` | `docker compose exec api COMMAND` |
| --- | --- | --- |
| Tạo container mới? | **Có**, container one-off | **Không**, tạo process trong container đang chạy |
| Yêu cầu service container đã chạy? | Không nhất thiết | **Có**, phải có container service đang running |
| Container filesystem writable layer | **Riêng** cho one-off | Dùng lớp ghi của container hiện tại |
| Named volume/bind mount | Có thể dùng **cùng dữ liệu** theo service | Dùng mount của container hiện tại |
| Network endpoint/IP | Endpoint one-off riêng | Cùng network namespace của container hiện tại |
| Service ports | Không publish mặc định | Giữ nguyên ports của container hiện tại |
| Tác vụ an toàn điển hình | Migration/job có kế hoạch, test command trong môi trường gần giống service | Xem process, kiểm tra tệp, in version/runtime state |
| Rủi ro | Job có thể ghi dữ liệu lâu dài, start deps, cạnh tranh resources | Có thể thay trực tiếp trạng thái trong container sản xuất |

Ví dụ:

```bash
# Xem file bên trong container web ĐANG chạy.
docker compose exec web ls /data

# Chạy command bằng container mới từ định nghĩa web.
docker compose run --rm web ls /data
```

Hai kết quả có thể cùng thấy file trong named volume, nhưng **container ID, network endpoint và writable layer** không giống nhau.

### Chạy migration ở đâu?

Một migration nên là **tác vụ được điều phối có kiểm soát**, có backup, khóa đồng thời hoặc idempotency nếu cần. `docker compose run --rm api ./app migrate` là một cách gọi job, không tự bảo đảm chỉ chạy một lần trên toàn cluster hay migration thành công về mặt nghiệp vụ.

**Không chạy migration bằng `restart`**: restart chỉ chạy lại command mặc định, không thay command thành lệnh migration. Cũng không nên đưa migration biến đổi schema vào healthcheck.

## 8. Các lệnh liên quan: stop, down, create, build, pull và logs

Để chọn đúng một trong bốn lệnh, cần biết những lệnh thường được gọi trước/sau nó:

| Lệnh | Công dụng | Điều không nên nhầm |
| --- | --- | --- |
| `docker compose stop` | Dừng service containers nhưng **giữ** chúng | Không phải `down` |
| `docker compose start` | Khởi động containers đã tạo và bị dừng | Không tạo mới |
| `docker compose restart` | Restart service containers hiện có | Không cập nhật environment/image |
| `docker compose create` | Tạo containers nhưng chưa start | Không có process ứng dụng phục vụ traffic |
| `docker compose up` | Tạo/recreate/start services khi cần | Không đồng nghĩa mọi app đã ready |
| `docker compose down` | Dừng/xóa service containers và các network theo project | Không phải chỉ `stop` |
| `docker compose down -v` | Ngoài `down` còn xóa volumes thuộc phạm vi tùy chọn | **Có thể mất dữ liệu** |
| `docker compose build` | Build service images | Không tự tạo/chạy service containers |
| `docker compose pull` | Kéo service images | Không tự thay image của containers đang chạy |
| `docker compose run` | Tạo container one-off cho command | Không phải `exec` |
| `docker compose exec` | Chạy process trong service container đang chạy | Không tạo service container khác |
| `docker compose ps` | Xem service containers và trạng thái | Không bảo đảm runtime health nghiệp vụ |
| `docker compose logs` | Xem stdout/stderr logs được hỗ trợ | Không tự giới hạn retention log trên đĩa |

### `stop` và `down` khác nhau ra sao?

`stop` giữ lại container objects và cấu hình runtime cũ, nên sau đó `start` có thể mở lại chính container ấy. `down` xóa service containers, thường cả network do project tạo; sau `down`, `start` không có những container cũ để khởi động. Bạn cần `up` để tạo lại.

Với **named volume**, `down` thông thường **không xóa** dữ liệu; `down -v` có thể xóa named volumes khai báo trong project và anonymous volumes phù hợp. Không dùng `down -v` chỉ để “reset process” khi có database hoặc file người dùng.

### Vì sao `pull` xong phải dùng `up`?

Khi `pull` tải image mới, một container đang chạy **vẫn sử dụng image ID đã được gắn khi tạo**. Muốn chạy image mới, phải recreate container theo quy trình deploy. `restart` chỉ khởi động lại container cũ.

## 9. Healthcheck, dependencies và điều kiện chờ

Compose có thể điều phối thời điểm start service theo `depends_on`. Ví dụ:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: "example-only-not-for-production"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
```

Đây là cấu hình **minh họa logic dependencies**; image `example/api:1.0` phải có thật khi sử dụng. Không dùng mật khẩu demo trong production; production cần secret và storage/backup riêng.

Với `docker compose up`, Compose có thể đợi `db` báo `healthy` trước khi khởi động `api` theo `condition: service_healthy` trên phiên bản hỗ trợ.

Nhưng phải phân biệt:

- `depends_on` chủ yếu hỗ trợ **khởi động/điều phối bước đầu**, không đảm bảo dependency luôn healthy sau đó.
- `docker compose start` không recreate hay sửa healthcheck của container cũ.
- `docker compose restart` không tự biến thành cơ chế giữ API đợi DB ready sau mọi loại outage.
- `docker compose run` có thể khởi động dependencies, nhưng không tự bảo đảm command one-off có retry, giao dịch an toàn hoặc schema tương thích.
- Docker Engine không tự restart container chỉ vì health status chuyển `unhealthy`.

### `up --wait` dùng để làm gì?

Với phiên bản Docker Compose V2 hỗ trợ:

```bash
docker compose up -d --wait
```

Compose đợi các services đạt trạng thái **running hoặc healthy** theo healthcheck được khai báo, trong giới hạn timeout/các điều kiện được hỗ trợ. Nếu service không có healthcheck, trạng thái **running** không đồng nghĩa ứng dụng thực sự sẵn sàng nhận traffic.

Nếu cần chờ nghiệp vụ, hãy thiết kế healthcheck `/ready` đúng hợp đồng, hoặc dùng gateway/orchestrator có readiness gating. `up --wait` không tự làm những endpoint nghiệp vụ trở nên đúng.

### Tác vụ one-off cần tránh race

Nếu hai người đồng thời gọi:

```bash
docker compose run --rm api ./app migrate
```

Compose không tự khóa migration để chỉ một người được thực thi. Việc chia sẻ cùng DB/volume có thể tạo cạnh tranh hoặc thay đổi schema không đồng bộ. Hãy điều phối migration trong CI/release pipeline, bảo đảm idempotency/locking phù hợp và kiểm soát quyền.

## 10. Lab tự chứa: một HTTP service và named volume

Bài lab minh họa trực tiếp bốn lệnh bằng một service HTTP đơn giản. Dùng image `python:3.12-alpine` và Python standard library để tránh phụ thuộc việc một BusyBox applet có được bật hay không.

**Bạn cần:** Docker Engine hoặc Docker Desktop đang chạy Linux containers, Docker Compose V2, quyền tải image Python nếu chưa có và host port **18088** chưa được sử dụng. Các lệnh chính viết theo Bash/WSL; chú thích PowerShell nằm ở phần thay đổi environment.

**An toàn dữ liệu:** lab dùng project `compose-ops-lab` và named volume `data` thuộc project đó. Nếu máy đã có project/container/volume trùng tên do công việc khác, hãy đổi top-level `name` trong file Compose trước khi chạy. Không xóa dữ liệu của project không thuộc bài lab.

### 10.1. Tạo `compose.yaml`

Trong một thư mục thử nghiệm mới, tạo:

```yaml
name: compose-ops-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command:
      - sh
      - -c
      - |
        set -eu
        mkdir -p /www
        printf 'Hello from Compose\n' > /www/index.html
        exec python -m http.server 8080 --bind 0.0.0.0 --directory /www
    environment:
      APP_MODE: "${APP_MODE:-demo}"
    ports:
      - "127.0.0.1:18088:8080"
    volumes:
      - data:/data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=1).read()"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s

volumes:
  data:
```

Giải thích các dòng quyết định hành vi:

- Service có tên **`web`**, image Python Alpine.
- `command` tạo file HTML đơn giản rồi khởi chạy HTTP server ở cổng container 8080.
- Host port **18088** chỉ publish trên loopback của host daemon theo cách Docker backend hỗ trợ.
- `APP_MODE` được Compose nội suy từ biến shell hoặc nguồn dotenv, fallback `demo`.
- Named volume `data` gắn vào `/data`, phục vụ kiểm chứng rằng tác vụ one-off có thể để lại dữ liệu.
- Healthcheck kiểm tra HTTP bằng Python standard library, không cần thêm `curl`.

Nếu dùng remote Docker daemon, địa chỉ `127.0.0.1:18088` là loopback của **host chạy daemon**, không nhất thiết là laptop chạy Docker CLI.

### 10.2. Kiểm tra model trước khi tạo tài nguyên

```bash
docker compose version
docker compose config
docker compose config --services
docker compose ps --all
```

Nếu `docker compose ps --all` cho thấy service container nào thuộc project lab đã tồn tại, cần xác nhận đó là tài nguyên lab của bạn trước khi tiếp tục; không dọn hoặc recreate container của người khác.

`docker compose config` chỉ cho biết model được resolve; **chưa triển khai container**. Nếu Compose không tìm thấy file YAML, kiểm tra working directory và tên file `compose.yaml`.

### 10.3. `up` lần đầu: tạo và khởi động service

```bash
docker compose up -d web
docker compose ps
docker compose logs --tail 20 web
```

Kiểm tra HTTP từ chính máy mà published port có thể truy cập:

```bash
curl http://127.0.0.1:18088/
```

Kết quả mong đợi về nội dung:

```text
Hello from Compose
```

Trên Windows PowerShell, có thể dùng `curl.exe http://127.0.0.1:18088/` hoặc `Invoke-WebRequest` vì `curl` có thể là alias tùy phiên bản PowerShell.

Lấy container ID:

```bash
docker compose ps -q web
```

Ghi lại ID này. Nó giúp bạn phân biệt **restart cùng container** với **recreate bằng container mới**.

### 10.4. `stop` rồi `start`: container ID không đổi

Trong Bash/WSL:

```bash
BEFORE=$(docker compose ps -q web)

docker compose stop web
docker compose ps --all

docker compose start web
docker compose ps

AFTER=$(docker compose ps -q web)
test "$BEFORE" = "$AFTER" && echo "SAME_CONTAINER_AFTER_START"
```

Kết quả mong đợi:

```text
SAME_CONTAINER_AFTER_START
```

Lý do: `stop` chỉ dừng, `start` chỉ khởi động lại **container cũ**; chúng không cần tạo container mới.

**Quan sát:** nếu HTTP service cần thời gian mở cổng sau `start`, `curl` chạy ngay lập tức có thể thất bại ngắn hạn. `start` không tự chờ đầy đủ readiness. Kiểm tra `docker compose ps` và health status của container.

### 10.5. `restart`: process bắt đầu lại, container ID vẫn giữ

Tiếp tục khi container `web` đang chạy:

```bash
BEFORE=$(docker compose ps -q web)

docker compose restart web

AFTER=$(docker compose ps -q web)
test "$BEFORE" = "$AFTER" && echo "SAME_CONTAINER_AFTER_RESTART"

docker compose logs --tail 20 web
```

Bạn thường thấy `SAME_CONTAINER_AFTER_RESTART`. Process HTTP server được khởi động lại trong cùng container, không phải container mới.

Dùng `docker inspect` để xem thời điểm process/container chuyển trạng thái nếu muốn kiểm tra sâu hơn:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format 'id={{.Id}} started_at={{.State.StartedAt}} status={{.State.Status}}'
```

`StartedAt` thay đổi khi container restart; container ID vẫn giữ nguyên. Không dùng việc log có thêm dòng như một bằng chứng duy nhất của restart.

### 10.6. `run --rm`: container khác, nhưng chia sẻ volume

Chạy command one-off trong **container mới**, lấy cấu hình từ `web`:

```bash
docker compose run --rm web sh -c '
  printf "created by one-off\n" > /data/from-run.txt
  printf "one-off container wrote: "
  cat /data/from-run.txt
'
```

Output dự kiến:

```text
one-off container wrote: created by one-off
```

Lệnh `run` **không cần** port publish để chạy `sh`. Vì vậy nó vẫn có thể chạy khi service `web` đang giữ host port 18088.

Xem file từ **service container chính** đang chạy:

```bash
docker compose exec web sh -c 'cat /data/from-run.txt'
```

Kết quả:

```text
created by one-off
```

Tại sao? `run` tạo container khác, nhưng cả container one-off và web đang dùng **cùng named volume** gắn tại `/data`. Dữ liệu không biến mất khi `--rm` dọn one-off container.

**Giới hạn của thí nghiệm:** file được tạo là dữ liệu lab không nhạy cảm. Trong production, một command one-off có thể xóa hoặc thay đổi database, queue, filesystem dữ liệu thật; cần quyền, backup và audit tương xứng.

### 10.7. Đổi environment: `restart` không áp dụng, `up` mới có thể recreate

Lúc đầu, `APP_MODE` trong service container là `demo`:

```bash
docker compose exec web sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

Bây giờ mô phỏng thay đổi môi trường **chỉ tại lần gọi lệnh Compose**. Trong Bash/WSL:

```bash
APP_MODE=changed docker compose restart web

docker compose exec web sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

Kết quả vẫn thường là:

```text
APP_MODE=demo
```

Mặc dù `APP_MODE=changed` có trong môi trường CLI khi gọi `restart`, Compose **không tạo container mới** để áp dụng giá trị đó.

Cũng trong Bash/WSL:

```bash
BEFORE=$(docker compose ps -q web)

APP_MODE=changed docker compose up -d web

AFTER=$(docker compose ps -q web)
test "$BEFORE" != "$AFTER" && echo "RECREATED_BY_UP"

docker compose exec web sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

Kết quả mong đợi là `RECREATED_BY_UP` và `APP_MODE=changed` vì Compose phát hiện environment của service trong model đã đổi và **recreate** container.

Với PowerShell, trước lệnh `restart` hoặc `up` bạn có thể dùng:

```powershell
$env:APP_MODE = "changed"
docker compose up -d web
Remove-Item Env:APP_MODE
```

**Lưu ý thời điểm:** sau khi gỡ `APP_MODE` khỏi shell, cấu hình resolved mặc định lại là `demo`. Một lần `docker compose up -d web` tiếp theo có thể recreate container lần nữa để trở về `demo`; đây là hành vi đúng của Compose, không phải cache lỗi.

Kiểm chứng dữ liệu volume vẫn còn sau khi `up` recreate:

```bash
docker compose exec web cat /data/from-run.txt
```

File `from-run.txt` vẫn tồn tại vì nằm ở named volume, không phải writable layer của container cũ.

### 10.8. Dọn resources của đúng project

Dừng và xóa service containers cùng network của project lab:

```bash
docker compose down
```

Lệnh này thông thường **giữ named volume**. Xem:

```bash
docker volume ls
```

Bạn có thể thấy volume mang tên gần dạng `compose-ops-lab_data` (tên thực tế theo cơ chế Compose/project). Không xóa nếu còn dùng hoặc thuộc project khác.

Nếu muốn **xóa toàn bộ dữ liệu lab**, chỉ sau khi đã xác minh đúng project, container và volume, có thể cân nhắc:

```bash
# XÓA DỮ LIỆU volume của project; chỉ dùng cho project lab được xác minh.
docker compose down -v
```

Đây là ví dụ cảnh báo, **không phải bước bắt buộc** khi kết thúc bài học. Nếu đã chạy `down` trước đó, hành vi dọn volume còn phụ thuộc tài nguyên/project và cấu hình thực tế; hãy kiểm tra tên volume cụ thể trước mọi thao tác xóa.

## 11. Trạng thái container sau từng lệnh

Một cách quan sát có hệ thống là nhìn **trước/sau mỗi thao tác**:

```mermaid
flowchart TD
    F["Compose model"] --> U["up"]
    U --> R["Service container running"]
    R -->|"stop"| S["Service container stopped"]
    S -->|"start"| R
    R -->|"restart"| R
    F -->|"run SERVICE COMMAND"| O["One-off container"]
    O -->|"Command kết thúc + --rm"| X["One-off container bị xóa"]
    R -->|"up khi config/image đổi"| N["Service container mới (recreated)"]
    N --> R2["New running service container"]
    R -->|"down"| Z["Service container bị xóa"]
```

| Trước thao tác | Lệnh | Sau thao tác mong đợi |
| --- | --- | --- |
| Chưa có container service | `up -d` | Có service container mới đang chạy |
| Có container dừng | `start` | Container cũ chạy lại |
| Container đang chạy, config không đổi | `up -d` | Thường vẫn là container đó |
| Container đang chạy, Compose config đã đổi | `up -d` | Có thể recreate để áp dụng model |
| Container đang chạy | `restart` | Container cũ restart; image/env/mount config không đổi |
| Container đang chạy | `run --rm svc cmd` | Thêm container one-off chạy command, rồi bị xóa khi xong |
| Container đang chạy | `exec svc cmd` | Process mới chạy trong chính container hiện có |
| Containers đang chạy | `stop` | Containers dừng nhưng còn objects |
| Containers đã dừng | `down` | Service container objects bị xóa, volume thường còn |

**Đừng dùng container name làm bằng chứng duy nhất:** Compose có thể tạo lại container với tên hiển thị tương tự nhưng **container ID khác**. ID, `Created`, `StartedAt` và image ID từ inspect phản ánh vòng đời rõ hơn.

## 12. Chọn lệnh theo tình huống thực tế

### Tình huống A – Clone dự án trên laptop mới

Bạn chỉ có `compose.yaml`, images có thể chưa có, project chưa tạo container.

**Dùng:**

```bash
docker compose config
docker compose up -d
```

`start` không thể tạo những containers chưa tồn tại. `run` chỉ phù hợp nếu bạn muốn chạy một command one-off, không phải triển khai service chính.

### Tình huống B – Dừng để bảo trì, rồi mở lại cùng phiên bản

Bạn đã `stop` project và chưa thay đổi cấu hình/image mong muốn.

**Dùng:**

```bash
docker compose start
```

Việc này giảm nguy cơ vô tình recreate do config mới, nhưng cũng đồng nghĩa **không áp dụng thay đổi mới** nếu có.

### Tình huống C – Sửa `.env` hoặc `compose.yaml`, muốn service nhận giá trị mới

Bạn đổi `APP_MODE`, `ports`, volume, healthcheck hoặc command.

**Dùng:**

```bash
docker compose config
docker compose up -d SERVICE
```

Không dùng `restart` hoặc `start` để mong apply environment mới: chúng tác động lên containers cũ.

### Tình huống D – Đã sửa mã nguồn, cần build image mới

Với service có `build:`:

```bash
docker compose up -d --build SERVICE
```

Chú ý cache BuildKit và nội dung build context; nếu container không đổi có thể cần kiểm tra image ID, không mặc định mọi lần `up` tự build toàn bộ mã nguồn mới.

### Tình huống E – Tải image mới từ registry

```bash
docker compose pull SERVICE
docker compose up -d SERVICE
```

`pull` cập nhật local image, `up` đưa service container về model/image cần triển khai. Nếu cần bảo đảm phát hành chính xác, nên dùng **image digest đã xác minh**, không chỉ tag có thể thay đổi.

### Tình huống F – Chạy migration hoặc tác vụ CLI một lần

```bash
docker compose run --rm api ./app migrate
```

Cần biết command có tồn tại trong image, migration có quyền phù hợp, dữ liệu được backup và có cơ chế chống chạy đồng thời. Tránh `--service-ports` nếu job không nhận kết nối từ host.

### Tình huống G – Xem trạng thái trong container đang chạy

```bash
docker compose exec api ./app --version
```

`exec` tác động vào container đang chạy, không tạo one-off. Hãy kiểm tra shell, user, working directory, quyền và ảnh hưởng nếu command có thể sửa dữ liệu.

### Tình huống H – Process treo, đã chẩn đoán và cần khởi động lại

```bash
docker compose logs --tail 100 SERVICE
docker compose restart SERVICE
```

`restart` là một hành động vận hành có thể giúp process phục hồi, nhưng không phải giải pháp cho cấu hình sai, image cũ hoặc nguồn tài nguyên liên tục không sẵn sàng.

## 13. Tác động lên port, network, volume và tiến trình

Các lệnh tương tác với những lớp tài nguyên khác nhau:

| Tài nguyên | `up` | `start` | `restart` | `run` |
| --- | --- | --- | --- | --- |
| Container ID | Có thể đổi khi create/recreate | Giữ nguyên | Giữ nguyên | **ID mới cho one-off** |
| Container image ID | Áp dụng theo container mới khi create/recreate | Không đổi | Không đổi | Image theo model/runtime lần chạy |
| Environment của service container cũ | Có thể áp dụng khi recreate | Không đổi | Không đổi | One-off nhận environment theo model của lần chạy |
| Published ports | Theo service container được tạo | Dùng lại cấu hình cũ | Dùng lại cấu hình cũ | Không tự publish service ports |
| Docker networks | Đảm bảo theo service model | Dùng cấu hình endpoint cũ | Dùng cấu hình endpoint cũ | One-off có endpoint/network riêng theo service |
| Named volumes | Giữ/attach theo model, thường còn sau recreate | Giữ | Giữ | Có thể gắn **cùng named volume** |
| Writable layer | Mới khi recreate | Giữ lớp ghi cũ | Giữ lớp ghi cũ | Lớp ghi riêng, thường bị xóa với `--rm` |
| Healthcheck | Theo config container mới | Cấu hình cũ | Cấu hình cũ | Theo image/service phù hợp; không thay thế readiness |
| Logs | Container mới có vòng đời log riêng | Thêm log vào container cũ | Thêm log vào container cũ | Log từ one-off, thường gắn với vòng đời ngắn |

### Dữ liệu: cái gì sống lâu hơn container?

Một file ghi vào `/data` thuộc **named volume** có thể tồn tại qua `stop`, `start`, `restart` và cả `up` recreate. Nhưng một file ghi vào đường dẫn không được mount, nằm trong **writable layer**, thường mất khi container bị recreate hoặc `down`.

Khi tạo one-off với `run`, bạn phải xem mount thật của service. Một job có thể sửa dữ liệu DB volume hoặc bind mount trên host. `--rm` **không rollback filesystem changes**, transaction hoặc side effects với API bên ngoài.

### Cổng: vì sao `run` không giống `up`?

`up` tạo service container theo cấu hình `ports`. `run` được thiết kế cho one-off command nên **không tự bind service host ports**, tránh xung đột khi service chính đang chạy. Nếu cần lắng nghe từ host cho một job đặc biệt, phải yêu cầu rõ `--service-ports`/`-p` và kiểm tra host port trống.

### Network: one-off có thể truy cập dependencies nhưng không thay service chính

One-off container thường tham gia network theo service, có thể dùng DNS của services chung network. Nhưng nó có **endpoint/IP riêng**; không giả định mọi alias hoặc network identity của service container chính được dùng y hệt. Một số trường hợp cần `--use-aliases` của `run` theo phiên bản hỗ trợ; hãy xem `docker compose run --help` khi thực sự cần tính năng này.

## 14. Flags hữu ích và bẫy khi vận hành

### Flags của `up`

| Option | Ý nghĩa | Khi cần thận trọng |
| --- | --- | --- |
| `-d` / `--detach` | Chạy service ở nền | Không tự bảo đảm app ready |
| `--build` | Build images trước khi start | Có thể tạo image mới, tốn thời gian/cache |
| `--pull` | Điều khiển chính sách kéo image theo phiên bản Compose hỗ trợ | Tránh vô tình cập nhật tag mutable |
| `--no-build` | Không build image dù có build config | Có thể chạy image cũ |
| `--force-recreate` | Recreate kể cả khi không thấy thay đổi | Gây gián đoạn, mất writable layer |
| `--no-recreate` | Không recreate container đã có | Cấu hình mới có thể chưa được áp dụng |
| `--no-deps` | Không start dependencies của service được chọn | Service có thể không hoạt động nếu phụ thuộc chưa chạy |
| `--wait` | Đợi trạng thái running/healthy theo cơ chế hỗ trợ | Không thay readiness nghiệp vụ nếu healthcheck thiếu/sai |
| `--scale SERVICE=N` | Tăng số containers cho service phù hợp | Tránh cố định cùng host port cho nhiều replicas |
| `--remove-orphans` | Dọn service containers không còn nằm trong model hiện tại của cùng project | Cần xác minh project để tránh xóa sai |

Đừng đặt nhiều options vào script mà không giải thích mục đích. Ví dụ `--no-recreate` bảo toàn container cũ nhưng mâu thuẫn với kỳ vọng “sửa config xong phải áp dụng ngay”.

### Flags của `run`

| Option | Ý nghĩa |
| --- | --- |
| `--rm` | Xóa one-off container khi kết thúc, không rollback dữ liệu volume |
| `--no-deps` | Tránh tự khởi động dependencies theo cơ chế được hỗ trợ |
| `--service-ports` | Publish các ports khai báo của service; **không mặc định** |
| `-p` / `--publish` | Publish port riêng cho one-off |
| `-e` / `--env` | Truyền/override environment của one-off container |
| `--entrypoint` | Đổi entrypoint cho command one-off |
| `-T` | Tắt pseudo-TTY khi chạy automation hoặc không cần terminal |
| `--build` | Yêu cầu build image trước khi chạy one-off ở phiên bản hỗ trợ |
| `--use-aliases` | Cho phép dùng network aliases của service cho one-off ở phiên bản hỗ trợ |

Tự kiểm tra các options thực tế bằng:

```bash
docker compose up --help
docker compose run --help
docker compose restart --help
```

Với CI, ghi nhận phiên bản Compose để tránh giả định flags hiện đại đều tồn tại trong môi trường cũ.

## 15. CI/CD: phối hợp bốn lệnh mà không tạo drift

Một pipeline Compose thường có các bước tách biệt:

```mermaid
flowchart TD
    A["Checkout source + cấu hình đã duyệt"] --> B["docker compose config"]
    B --> C["Build hoặc pull image theo release"]
    C --> D["Chạy kiểm thử/migration one-off có kiểm soát"]
    D --> E["docker compose up -d services"]
    E --> F["Kiểm tra health/readiness và smoke test"]
    F --> G{"Đạt?"}
    G -->|"Có"| H["Ghi nhận release + giám sát"]
    G -->|"Không"| I["Điều tra/rollback theo kế hoạch"]
```

Trong ví dụ này, `run` có thể dùng cho lệnh migration **nếu thích hợp**, còn `up` triển khai service lâu dài. Không dùng `restart` như bước deploy image mới.

### Những rủi ro thường xảy ra trong automation

**Rủi ro 1 – Dùng `restart` sau khi thay image tag.** Container chạy image cũ vì không recreate.

**Rủi ro 2 – Dùng `run` cho web service để “đưa app lên”.** One-off có command/ports/vòng đời khác với service. Nó không thay việc vận hành stack bằng `up`.

**Rủi ro 3 – Dùng `up -d` rồi ngay lập tức chạy integration test.** Container có thể đang cold-start. Nên dùng `up --wait` khi healthcheck phù hợp, hoặc một readiness/smoke test thực sự.

**Rủi ro 4 – Chạy `run migrate` đồng thời trên nhiều runner.** Không có đảm bảo locking/idempotency; schema có thể bị cập nhật cạnh tranh.

**Rủi ro 5 – Dùng `down -v` để “reset deployment”.** Có thể xóa dữ liệu database và volumes cần giữ.

**Rủi ro 6 – Thay đổi project/context.** Cùng lệnh có thể tạo hoặc dừng tài nguyên của một project khác nếu `-p`/`COMPOSE_PROJECT_NAME`/working directory thay đổi. Luôn xác minh scope.

### Khả năng rollback

Nếu image được triển khai theo tag có thể thay đổi, `restart` không rollback image, còn `up` có thể pull/recreate theo tag đang trỏ đến bản khác. Dùng reference theo **digest đã phê duyệt**, ghi lại cấu hình và dữ liệu migration, rồi rollback bằng một **lần triển khai model rõ ràng**. Dữ liệu database có thể không tương thích với image cũ; rollback container không đồng nghĩa rollback dữ liệu.

## 16. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Bước kiểm tra |
| --- | --- | --- |
| `docker compose start` không khởi chạy trên máy mới | Chưa có service containers | `docker compose ps --all`, dùng `up` lần đầu |
| `restart` xong env vẫn cũ | Container không được recreate | `docker inspect`/`docker compose exec env`, rồi `up` sau khi kiểm tra model |
| `restart` xong image vẫn cũ | Pull/build không thay container cũ | `docker compose images` hoặc `docker inspect` image ID, triển khai bằng `up` |
| `up -d` không build code mới | Không có `--build` hoặc build context/cache khác dự kiến | `docker compose config`, `up --build`, kiểm tra image ID |
| `up` bất ngờ recreate và mất dữ liệu file | Config/image thay đổi; file nằm trong writable layer | Kiểm tra mounts, sao lưu, chuyển dữ liệu cần giữ vào volume |
| `run` chạy được nhưng không mở cổng host | One-off không publish service ports mặc định | Chỉ dùng `--service-ports` khi thực sự cần và port trống |
| `run --service-ports` lỗi bind port | Service chính đã chiếm host port | Không publish với job; hoặc đổi port có chủ đích |
| `run --rm` xong dữ liệu DB vẫn bị đổi | One-off gắn volume/database thật | Backup, transaction policy, phân quyền, không hiểu `--rm` là rollback |
| `exec` báo service không chạy | Không có running service container phù hợp | `docker compose ps`, `up/start` tùy tình huống |
| `up -d` xong request đầu bị 503 | Process running nhưng app chưa ready | Healthcheck, `up --wait`, readiness của gateway |
| `up --wait` vẫn chưa chứng minh app chạy đúng | Healthcheck thiếu hoặc kiểm tra quá nông | Thiết kế readiness/smoke test end-to-end |
| `restart` không khắc phục lỗi kết nối DB | Dependency/credential/network/volume vẫn sai | Logs, DB health, route, TLS/auth |
| `down` xong `start` không làm gì | `down` đã xóa container | Dùng `up` để tạo lại |
| `down -v` mất dữ liệu | Volumes đã bị xóa | Quy trình backup/restore; tránh dùng `-v` khi không cần |
| `up` tạo bộ containers khác dự kiến | Project name, `-f`, `.env`, working dir khác | `docker compose ls`, `config`, `ps --all` |
| Một lệnh `run` vô tình khởi động DB | Dependencies được Compose start theo cấu hình | Cân nhắc `--no-deps` cho job không cần deps |
| `run -e APP_MODE=x` không làm service chính đổi env | Override chỉ cho one-off | Thay source configuration, `up` recreate nếu muốn đổi service |
| Scale service lỗi port | Nhiều replicas cố publish cùng host port cố định | Thiết kế proxy/load balancer và ports phù hợp |
| Thay đổi service không được áp dụng vì `--no-recreate` | Đã cố ý chặn recreate | Bỏ option nếu muốn deploy thay đổi |
| Logs của container mới khác container cũ | Recreate tạo vòng đời container/log mới | Ghi lại container ID, tập trung logging và release metadata |

### Bộ lệnh chẩn đoán an toàn

```bash
docker context show
docker compose version
docker compose config
docker compose ps --all
docker compose logs --tail 100 SERVICE
docker compose images
docker compose ls
```

Với container đã chọn:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} created={{.Created}} started={{.State.StartedAt}}'

docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
```

Nếu container không có healthcheck, `.State.Health` có thể không tồn tại. Khi debug môi trường production, tránh in trực tiếp toàn bộ environment/secret từ `docker inspect` hoặc `docker compose config` lên log công khai.

## 17. Quy tắc ra quyết định

```mermaid
flowchart TD
    A["Bạn cần làm gì?"] --> B{"Chạy một command một lần?"}
    B -->|"Có"| R["run --rm SERVICE COMMAND"]
    B -->|"Không"| C{"Service container đã được tạo?"}
    C -->|"Chưa"| U["up -d"]
    C -->|"Rồi"| D{"Đã đổi config/image hoặc cần deploy?"}
    D -->|"Có"| UD["config + up -d (và --build/pull nếu cần)"]
    D -->|"Không"| E{"Container đang dừng?"}
    E -->|"Có"| S["start"]
    E -->|"Không"| F{"Cần restart process sau chẩn đoán?"}
    F -->|"Có"| RR["restart"]
    F -->|"Không"| G["Dùng ps/logs/exec để quan sát; không cần thay đổi"]
```

Dùng cây quyết định này như **gợi ý thao tác**, không phải chính sách production tự động. Trước khi tác động dịch vụ quan trọng, còn cần xác định project, quyền, backup, yêu cầu downtime, health/readiness và người chịu trách nhiệm.

## 18. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Máy mới.** Repository có `compose.yaml` nhưng `docker compose ps --all` chưa có container. Bạn chọn `start`, `restart`, `run` hay `up` để đưa cả API và database lên? Vì sao?

**Bài 2 – Env không đổi.** Service `api` đã chạy với `APP_MODE=dev`. Bạn sửa Compose thành `APP_MODE=prod` rồi gọi `restart`. Container vẫn báo `dev`. Đây có phải bug? Lệnh nào phù hợp để áp dụng giá trị mới?

**Bài 3 – So container ID.** Bạn chạy `stop web` → `start web` → `restart web`. Container ID dự kiến thay đổi hay giữ nguyên? `up -d web` khi định nghĩa service đổi thì sao?

**Bài 4 – One-off port.** Service `web` khai báo `ports: ["18088:8080"]`. Khi web chính đang chạy, `docker compose run --rm web sh -c 'echo test'` thành công nhưng request tới cổng host của one-off không thấy server riêng. Giải thích vì sao.

**Bài 5 – Run vs exec.** Bạn muốn xem file tạm `/tmp/runtime.txt` chỉ tồn tại trong writable layer của web service hiện đang chạy. Nên dùng `run web cat ...` hay `exec web cat ...`? Vì sao?

**Bài 6 – Dữ liệu volume.** One-off job tạo `/data/report.csv` với `/data` gắn named volume, rồi `--rm` xóa container. File còn không? Trường hợp nào nó có thể mất?

**Bài 7 – Cập nhật image.** CI chạy `docker compose pull api` rồi `docker compose restart api`. Có bảo đảm service đã chạy image mới không? Hãy đề xuất đúng thứ tự bước.

**Bài 8 – Stop vs down.** So sánh `stop`/`start` với `down`/`up` về container ID, writable layer và named volume.

**Bài 9 – Startup.** `docker compose up -d` trả kết quả thành công, nhưng client liên tục nhận HTTP 503 trong 20 giây. Điều đó cho biết gì về mức kiểm chứng của `up`? Nên bổ sung cơ chế nào?

**Bài 10 – Migration đồng thời.** Hai runner cùng gọi `docker compose run --rm api ./app migrate`. Việc dùng `--rm` có bảo vệ DB không? Cần chiến lược vận hành nào?

**Bài 11 – Project khác.** Hai terminal cùng checkout source nhưng một terminal dùng `-p prod`, terminal kia dùng `-p test`. Nếu bạn chạy `down` ở terminal thứ hai, nó tác động tới bộ service containers nào?

**Bài 12 – Flags.** Giải thích điểm khác nhau giữa `up --force-recreate`, `up --no-recreate` và `restart` khi cấu hình service đã thay đổi.

**Bài 13 – One-off environment.** Bạn chạy `docker compose run --rm -e LOG_LEVEL=debug api ./app check`. Service `api` chính đang chạy với `LOG_LEVEL=info`. Giá trị của service chính có đổi sau job không?

**Bài 14 – Chẩn đoán.** Sau `restart`, hệ thống vẫn lỗi `Permission denied` khi ghi vào named volume. Tại sao restart không phải giải pháp? Bạn nên kiểm tra gì?

### Đáp án định hướng

1. `up`: nó tạo và khởi chạy service containers khi project chưa có gì. `start` không có container cũ để start.
2. Không. `restart` không recreate với environment mới. Kiểm tra `docker compose config` rồi dùng `up -d api`; thêm build/pull khi cần.
3. `stop/start/restart` thường giữ container ID; `up` có thể recreate khi config/image đổi và khi đó ID thay.
4. `run` tạo one-off container riêng, không publish service ports mặc định; command `echo` cũng không có HTTP server đang nghe. `--service-ports` nếu thật sự cần có thể xung đột host port đang dùng.
5. `exec` vì nó chạy trong chính container hiện tại và đọc writable layer của container đó. `run` có writable layer khác.
6. File ở named volume thường còn sau `--rm`; sẽ mất nếu xóa volume, dùng nhầm volume/project hoặc command đã xóa file.
7. Không. `pull` không đổi image của container cũ; sau pull dùng `up -d api` để Compose áp dụng image mới và kiểm chứng image ID/digest.
8. `stop/start` giữ container và writable layer; `down/up` xóa/tạo container nên ID/layer đổi. Named volume thường giữ nếu không dùng `-v` hay xóa bằng lệnh riêng.
9. `up` chứng minh triển khai/process khởi động theo cơ chế Compose, không chứng minh nghiệp vụ ready. Dùng healthcheck có ý nghĩa, `up --wait` khi phù hợp và readiness/smoke test từ đường truy cập thật.
10. Không. `--rm` chỉ dọn one-off container. Cần locking, idempotency, backup và điều phối migration một lần theo release.
11. Tác động lên project `test` tương ứng command, không phải project `prod`, giả sử cấu hình project và scope đúng như nêu. Kiểm tra `docker compose ls`/`ps` trước khi dọn.
12. `--force-recreate` ép tạo container mới; `--no-recreate` giữ container hiện có dù config đã đổi; `restart` stop/start container cũ, không apply model mới.
13. Không. `-e` của `run` chỉ override environment container one-off. Muốn service chính đổi phải cập nhật cấu hình và recreate.
14. Quyền dữ liệu thuộc filesystem/volume, không đổi khi process restart. Kiểm tra UID/GID, owner/mode/ACL, mount read-only, SELinux và rootless/user namespace.

## Tài liệu tham khảo

- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/recreate/start, attach/detach và các flags triển khai.
- [Docker CLI – docker compose start](https://docs.docker.com/reference/cli/docker/compose/start/): khởi động service containers đã tạo.
- [Docker CLI – docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restart và giới hạn với thay đổi cấu hình.
- [Docker CLI – docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off commands, ports và options.
- [Docker CLI – docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): chạy process bên trong container đang chạy.
- [Docker CLI – docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): dọn project resources và phạm vi volumes.
- [Docker Docs – Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và healthcheck.
- [Docker Docs – Using Compose in production](https://docs.docker.com/compose/how-tos/production/): quản lý cấu hình, thay đổi và vận hành service.

## Kết luận

Bốn lệnh Compose không thể thay thế cho nhau:

- **`up`** đọc mô hình và bảo đảm service containers được tạo, chạy và có thể **recreate** khi cấu hình/image đổi.
- **`start`** khởi động **containers đã tồn tại** sau khi dừng, không tạo mới hoặc áp dụng cấu hình mới.
- **`restart`** stop/start **containers hiện có**, không cập nhật image/environment theo bản Compose mới.
- **`run`** tạo **container one-off** để thực thi một command; mặc định không publish service ports, nhưng vẫn có thể truy cập cùng networks/volumes và sửa dữ liệu bền vững.

Khi làm việc thật, hãy bắt đầu bằng `docker compose config`, `ps` và `logs`; chọn `up` cho triển khai hoặc cập nhật, `start` khi chỉ muốn mở lại containers cũ, `restart` sau khi đã xác định process cần khởi động lại và `run --rm` cho job một lần có kiểm soát. Phân biệt thêm `exec`, `stop` và `down` để không xóa nhầm container hay volume.

**Quản lý vòng đời đúng không chỉ giúp lệnh chạy thành công:** nó giữ môi trường có thể tái lập, giảm gián đoạn khi deploy, kiểm soát dữ liệu và giúp bạn biết chính xác service đang chạy container/image/cấu hình nào.
